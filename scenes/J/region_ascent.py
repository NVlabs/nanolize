"""J, flight hardware above the interstage. All lengths in unrotated LM metres.

The named skins, booms, pressure hull and nozzles stay on the shared chassis.
Change mesh data on those objects only, never the shared material datablocks.
ASCENT_ additions follow the same ascent root through the I/J splice.

The build order at the end of the file is also a guide to the parts.
For S6 see aft_skins, aft_edges, aft_fittings, tank, jet_packs,
upper_side, lower_apron and louvers.
For S1, the shadow comes from radar_mount, reflectors and in_flight_aerials.
The Batch helper handles seams and groups of small parts. Kit.renew replaces
only the geometry on an existing assembly. Keep the LM_Core object names.
"""
import random
from math import pi, tau, cos, sin, exp
from collections import defaultdict

import bpy
from mathutils import Vector as V
import base as B
import shared as S

# Independent draws for separate assemblies, in the ship's local space.
SEED = 206917
QUAD_SEED, SLEEVE_SEED = SEED+2, SEED+8
SHOULDER_SEED, FORE_SEED, COAT_SEED = SEED+3, SEED+11, SEED+6
RIBS_PER_DISH = 9
JET_SIDES = 28
TARGET_LIFT = .098
ROLL_MAP, ROLL_SPAN = 'acg_metal011', 1.49
# The following counts match the supplied external hardpoints.
BAY_PANELS, CAP_PANELS, N_BLADES = 4, 2, 27
N_QUADS, BELLS_PER_QUAD, N_BANDS = 4, 4, 8
N_FEET, N_TABS = 12, 36
CURLS = (1, 7, 9, 12, 19, 22, 34)
# Tiny dished spots where the aluminium has been fitted. Width in fractions
# of a panel. Depth in m. No erosion, dust, lettering or oxidation here.
DENTS = ((0,.233,.29,.13,.066,.005), (0,.78,.87,.105,.094,.004),
         (1,.74,.70,.15,.065,.004), (2,.44,.12,.115,.061,.005),
         (3,.23,.47,.18,.078,.0035))
X,Y,Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
SPAN = B.AFT_SPAN
BAY = B.AFT_FACE_Y
FLOOR, TOP = B.AFT_Z
SPLIT = 5.094


class Kit(S._Kit):
    """A view of just Eagle's existing exterior above the separation plane."""
    def __init__(self):
        super().__init__('ASCENT')
        self.collection=bpy.data.collections.new(self.prefix)
        bpy.context.scene.collection.children.link(self.collection)
        self.A=B.ob(B.ASCENT)
        self.rng=random.Random(SEED)
        self.parts=defaultdict(list)
        for ob in sorted(self.A.children_recursive,key=lambda obj:obj.name):
            if ob.name.startswith('LM_Core.'):
                self.parts[ob.name.split('.')[1]].append(ob)
        self.group='Metal'
        self.feet=0
        self.tabs=0

    def _name(self,name):
        return 'ASCENT_'+self.group+'.'+name

    def renew(self,ob,points,faces,mat,smooth=False):
        """Keep the original name, transform, parent, visibility and object."""
        ob.data=self._geo(ob.name[8:],points,faces,mat,smooth)
        return ob

    def coat(self,ob,mat):
        data=ob.data.copy()
        data.name=self._name(ob.name[8:])
        data.materials.clear()
        data.materials.append(mat)
        ob.data=data
        return data

    def retire(self,*keys):
        # Only redundant small trim, replaced here on the same anchors.
        for key in keys:
            for ob in self.parts[key]:
                ob.hide_render=True
                ob.hide_set(True)

    def turn(self,ob,a,b,r=None):
        """Re-seat a shared cylindrical strut, retaining its section."""
        a,b=V(a),V(b)
        d=b-a
        ob.location=(a+b)*.5
        ob.rotation_mode='QUATERNION'
        ob.rotation_quaternion=d.to_track_quat('Z','Y')
        ob.scale.z=d.length/(max(v.co.z for v in ob.data.vertices)-min(v.co.z for v in ob.data.vertices))
        if r:ob.scale.x=ob.scale.y=r/max(v.co.x for v in ob.data.vertices)

    def pad(self,a,b,r=.059,mat=None,parent=None):
        """A ferrule over a flared, two-piece foot at the load end."""
        a,b=V(a),V(b)
        m=(b-a).normalized()
        p=parent or self.A
        self.feet+=1
        self.rod('Shoe',a-m*.017,a+m*.031,r,mat or self.alloy,p,n=12,r2=.87*r)
        self.rod('Collet',a+m*.027,a+m*.082,.74*r,self.dark,p,n=12,r2=.54*r)
        self.rod('Cinch',a+m*.064,a+m*.077,.65*r,self.bright,p,n=12)

    def lathe(self,name,profile,mat,par,segments=16,smooth=True):
        verts=[(r*cos(i*tau/segments),r*sin(i*tau/segments),z)
               for r,z in profile for i in range(segments)]
        return self.mesh(name,verts,grid(segments,len(profile)-1,wrap=True),mat,par,smooth)

    def cable(self,name,pts,r,mat,par,steps=6):
        """Tangent-continuous routing through fixed clips and strain reliefs."""
        pts=list(map(V,pts))
        q=[pts[0]]+pts+[pts[-1]]
        route=[]
        for p,a,b,e in zip(q,q[1:],q[2:],q[3:]):
            for i in range(steps):
                t=i/steps
                route.append(a.lerp(b,t*t*(3-2*t))+
                             ((b-p)*(1-t)-(e-a)*t)*(.5*t*(1-t)))
        return self.tube(name,route+[pts[-1]],r,mat,par,res=0)


def grid(w,h,wrap=False,reverse=False):
    """Rectangular patch with w by h faces. Optionally join meridians."""
    n=w if wrap else w+1
    result=[]
    for j in range(h):
        for i in range(w):
            a=j*n+i
            b=j*n+(i+1)%n
            face=(a,b,b+n,a+n)
            result.append(face[::-1] if reverse else face)
    return result


def finish_metals(k):
    # Silver surfaces each have a different width to the solar highlight.
    k.alloy=k.mat('2024 satin',S.DURAL,.77,.37,noise=16,bump=.00022)
    k.bright=k.mat('Rolled edge','DAD8C9',.89,.285,noise=35,bump=.00009)
    k.dark=k.mat('Parkerized fastener','363436',.56,.42,noise=50)
    k.carbon=k.mat('Pyromark patch',S.CARBON,.04,.626,noise=16,bump=.00038)
    k.carbon.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.25
    k.ebony=k.mat('Insulator','101113',.08,.64)
    k.straw=k.mat('Adhesive edge','B47B3D',.81,.36,noise=27)
    k.cool=k.mat('Heat shield','787A81',.79,.376,noise=22,bump=.00028)
    k.thermal=k.mat('Blackened alloy','282932',.35,.52,noise=18,bump=.00036)
    k.heatcoat=k.mat('Sprayed Inconel','24252A',.036,.665,noise=36,bump=.00045)
    k.heatcoat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.185
    k.bronze=k.mat('Inconel','786862',.85,.34,noise=31,bump=.00013)
    k.bay=[k.mat('Anodized '+str(i),c,m,r,noise=5,bump=.00063)
       for i,(c,m,r) in enumerate((('C3C6B0',.47,.44),('C7C5AB',.43,.445),
              ('CCCBB9',.49,.415),('BEC0AE',.43,.453)))]
    # Reuse the original photographed microfolds, easing the depth on the
    # bright sides. Long folds in the geometry carry most of the relief.
    k.nickel=bpy.data.materials['LM_Core.Nickel blanket'].copy()
    k.nickel.name=k._name('Fitted nickel')
    for n in k.nickel.node_tree.nodes:
        if n.type=='BSDF_PRINCIPLED':
            n.inputs['Base Color'].default_value=S._rgba('C1BCB4')
            n.inputs['Metallic'].default_value=.945
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.185
            n.inputs[4].default_value=.41
        if n.type=='BUMP':n.inputs['Distance'].default_value*=.55
    k.tan=k.mat('Bay oval','80582E',.42,.459,noise=22,bump=.00012)
    k.patch=k.mat('Amber rim','503D2B',.49,.464)
    k.fan=k.nickel.copy()
    k.fan.name=k._name('Stretched nickel')
    for n in k.fan.node_tree.nodes:
        if n.type=='BSDF_PRINCIPLED':
            n.inputs['Base Color'].default_value=S._rgba('706D69')
            n.inputs['Metallic'].default_value=.945
        if n.type=='BUMP':n.inputs['Distance'].default_value*=.64
        if n.type=='MAP_RANGE':
            n.inputs[3].default_value=.14
            n.inputs[4].default_value=.265
    # Black refractory screen above the polished silver wing, nearly
    # normal to the half-vector of the grazing Sun in the closing shot.
    k.web=k.mat('Refractory coat','1D1D21',.016,.721,noise=14,bump=.0007)
    k.web.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.123
    k.slats=k.mat('Radiator fins','CFB8AA',.452,.407,noise=29)
    k.soffit=k.mat('Louver backing','53474A',.46,.55,noise=18)


def bay_point(i,u,v):
    """Loose aluminium between cap screws and the three inner battens.
    The thin coaming bows in the span. Only one edge of each seam lifts.
    """
    w=SPAN/BAY_PANELS
    x=(i+u)*w-SPAN*.5+.0025*(1-2*u)
    z=FLOOR+.008+v*(SPLIT-FLOOR-.009)
    free=sin(pi*v)
    bend=sin(pi*u)*free
    y=BAY-.017+.011*v+(.019,-.011,.015,0)[i]*bend
    y+=.0029*sin((i+u)*5.3+v*.87)*sin(2*pi*v)
    y+=.0023*sin(12*v+5*u+i)*bend
    # Tension ripples beside the edge, long enough to show under the Sun.
    y+=.0042*sin(22*v+4*u+1.5*i)*sin(pi*u*2.0)*free*(1-u)**3
    # Different amounts of spring between the three sets of fasteners.
    # Keep the near seam depressed at the clips and loosen the free lip.
    if i:
        span=sin((v*3.04+.014*cos(7*v+i))*pi)**2
        hump=exp(-((v-(.62,.47,.76,.31)[i])/.25)**2)
        y+=((.004+.009*hump)*span-.003)*free*(1-u)**3
    if i<3:
        y-=(.004+.007*exp(-((v-.57)/.24)**2))*free*u**4
        x-=.0035*free*u**4
    if i in (0,3):
        y+=(.007 if i==3 else .006)*sin(pi*u)**1.5*v**5
        z-=(.011 if i==3 else .008)*sin(pi*u)**1.4*v**7
    for plane,a,b,wu,wv,d in DENTS:
        if i==plane:
            # Local shallow creases running out from each fitting.
            t=(u-a)/wu
            h=(v-b)/wv+.37*t
            y-=d*1.62*exp(-t*t-1.2*h*h)
            y+=d*.46*exp(-.5*t*t-4*(h-.95)**2)
    return V((x,y,z))


def roof_height(x):
    path=((-SPAN/2,5.15),(-.39,TOP),(.25,TOP),(.76,5.42),(SPAN/2,5.11))
    for (a,b),(c,d) in zip(path,path[1:]):
        if x<=c:return b+(d-b)*(x-a)/(c-a)
    return path[-1][1]


def cap_point(x,v):
    z=SPLIT+v*(roof_height(x)-SPLIT)
    y=BAY+.003-.011*v + .002*sin(x*11.5+v*.9)
    y+=.008*sin(v*pi)*cos(4*x-3*v)
    # Draw in the upper hem on each side of a fastening.
    y+=.0035*sin(14*x-3*v)*sin(v*pi)
    z+=.003*cos(13*x+v)*(1-v)
    # The two outer cap edges peel off a few millimetres above the skins.
    for at,rise in ((-.787,.021),(.768,.023)):
        spring=exp(-((x-at)/.173)**2)*(1-v)**2.5
        y+=rise*spring
        z+=.007*spring
    return V((x,y,z))


def lug(k,pt,ux,uz,kind):
    # Flattened die-cut patches over individual fasteners. Allow the fold
    # near the unbonded tip to catch one fleck of sunlight.
    rand=k.rng.uniform
    i=k.tabs
    k.tabs+=1
    w=rand(.014,.021)
    h=rand(.019,.032)
    a=w*rand(.5,.86)
    flap=rand(.011,.021) if i in CURLS else .0014
    outline=((-w,-.008),(w,-.008),(w,h*.6),(a,h),(-a,h*1.07),(-w,h*.75))
    mid=pt+Y*.0015
    pts=[mid+x*ux+z*uz+Y*(flap if j==3 else .0012) for j,(x,z) in enumerate(outline)]
    pts.append(mid+Y*.0025)
    k.mesh('Fold tab',pts,[(6,(j+1)%6,j) for j in range(6)],kind,k.A)
    k.rod('Pin',pt-Y*.004,pt+Y*.007,rand(.0085,.011),
          k.dark if i%5 in (1,3) else k.cool,k.A,n=8,r2=.007)


def aft_skins(k):
    k.group='Aft'
    a=k.A
    k.retire('Fasteners','Cap studs','Bay seam','Bay edge')
    bay=k.parts['Equipment bay'][0]
    k.coat(bay,k.bay[1])
    # Hide the cavities behind the two lifted hems with the real dark
    # inner surface of the bay, keeping it clear of the outer skins.
    bay.data.materials.append(k.soffit)
    for f in bay.data.polygons:
        if abs(f.normal.y)>.93 or f.normal.z<-.95:f.material_index=1
    w,h=24,38
    inner=k.mat('Inside of hem','615B58',.68,.46,noise=24)
    reveal=k.mat('Lap backing','90948C',.7,.39,noise=18)
    washer=k.mat('Alclad strip','9CA5A8',.83,.461,noise=22)
    fittings=Batch(k)
    for i,ob in enumerate(k.parts['Aft panel']):
        pts=[bay_point(i,u/w,v/h) for v in range(h+1) for u in range(w+1)]
        k.renew(ob,pts,grid(w,h,reverse=True),k.bay[i],True)
        edge=pts[-(w+1):]
        k.mesh('Turned hem',edge+[p-V((0,.005,.003)) for p in edge],
               grid(w,1),k.cool,a)
        # Lapped backing strip in the narrow reveal.
        strip=[]
        for j in range(h+1):
            p=bay_point(i,0,j/h)
            q=bay_point(i-1,1,j/h) if i else p-X*.013
            strip.extend((q-X*.006-Y*.002,p+X*.006-Y*.002))
        k.mesh('Reveal',strip,grid(1,h,reverse=True),reveal,a,True)
        # Small step where this sheet rolls down on its neighbour.
        if i:
            pts2=[]
            for j in range(h+1):
                p=bay_point(i,0,j/h)
                # The glint changes width as the hem relaxes.
                droop=.003*sin(j*.271+i*2.9)+.0016*sin(.448*j-i)
                pts2.extend((p+X*.017-Y*.003,p+X*.009+Y*.001,
                             p+X*.004+Y*(.006+droop),p-X*.002+Y*(.004+.63*droop),
                             p-X*.004-Y*.004))
            fittings.add(pts2,grid(4,h),k.alloy,True)
        # Bottom edge of the openwork radiator, seen from below.
        lower=pts[:w+1]
        fittings.add(lower+[p-Y*.008-Z*.006 for p in lower],grid(w,1),k.alloy)
        fittings.add([p-Y*.008-Z*.006 for p in lower]+[V((p.x,2.003,FLOOR)) for p in lower],
                     grid(w,1),inner)
        k.tube('Fold line',pts[::w+1],.0027,k.bright,a,res=0)
        for t in (.135,.72):
            lug(k,bay_point(i,t+k.rng.uniform(-.056,.075),0),X,Z,k.alloy)
        # The three inner seams are individually pinned.
        for t in (.022,.36,.66,.978):
            v=t+k.rng.uniform(-.018,.018)*sin(pi*t)*3.5
            lug(k,bay_point(i,.022,v),Z,X,k.cool if i%2 else washer)
    for t in (.013,.43,.77,.964):
        lug(k,bay_point(3,.98,t),Z,-X,k.bright)
    # Keep the two named caps on the exact polygonal roof line.
    for i,ob in enumerate(k.parts['Aft cap'][:CAP_PANELS]):
        xs=((-SPAN*.5,-.39,.188),(.192,.25,.76,SPAN*.5))[i]
        xx=[u+(v-u)*j/10 for u,v in zip(xs,xs[1:]) for j in range(10)]+[xs[-1]]
        pts=[cap_point(x,t/10) for t in range(11) for x in xx]
        k.renew(ob,pts,grid(len(xx)-1,10,reverse=True),k.bay[(2,1)[i]],True)
        edge=pts[-len(xx):]
        k.tube('Cap roll',edge,.005,k.bright,a,res=0)
        k.mesh('Top return',edge+[V((p.x,2.009,p.z-.004)) for p in edge],
               grid(len(edge)-1,1),k.alloy,a)
        edge=pts[:len(xx)]
        k.tube('Lapped cap',edge,.003,k.cool,a,res=0)
        # Rear channel visible beneath the two sprung ends. The rolled
        # edge leaves a dark irregular slit rather than an open cabinet.
        fittings.add(edge+[p-Y*.007+Z*.003 for p in edge],grid(len(edge)-1,1),reveal)
        rear=[V((x,2.023,SPLIT+.046)) for x in xx]
        fittings.add(rear+[p-Z*.080 for p in rear],grid(len(edge)-1,1),inner)
        for x in ((-.995,-.524,-.118),(.19,.546,.968))[i]:
            p=cap_point(x,0)
            fittings.add([p+X*a+Z*b+Y*c for a,b,c in
                        ((-.023,.016,.0005),(.024,.015,.001),(.016,-.013,.001),
                         (-.018,-.016,.002),(.009,-.034,-.006),(-.011,-.036,-.007))],
                         [(0,1,2,3),(3,2,4,5)],washer if x<.2 else k.alloy)
            fittings.bar(p-Y*.018,p+Y*.005,.009,k.cool,8,.007)
    fittings.emit('Clinch strips')
    for x in (-.867,-.649,-.412,-.173,.115,.429,.666,.889):
        p=cap_point(x,1)
        q=cap_point(x+.002,1)-p
        lug(k,p-Z*.009,q.normalized(),Y.cross(q.normalized()),k.bright)
    for sign in (-1,1):
        # Folded aluminium returns joining the sheets to the side curtains.
        x=sign*SPAN/2
        for j,(z0,z1) in enumerate(((FLOOR,4.64),(4.64,roof_height(x)))):
            edge=[V((x,BAY-.017+(z-FLOOR)*.009,z)) for z in (z0,z1)]
            pts=[]
            for t in range(11):
                p=edge[0].lerp(edge[1],t/10)
                p.y+=.0016*sin(t*1.33+sign)
                pts.extend([p,p+V((sign*.023,.004,0)),p+V((sign*.027,-.029,0))])
            k.mesh('Bright return',pts,grid(2,10),k.alloy if j else k.bright,a)
    k.retire('Lap strip')


def amber_oval(k):
    k.group='Aft'
    ob=k.parts['Aft pad'][0]
    # A low, capsule-shaped, tan blemish as on the near side of LOOK 17.
    ob.location=bay_point(3,.55,.188)-Y*.001
    ob.rotation_euler.y=.52
    ob.scale=(1,1,1)
    pts=[]
    for r,d in ((.044,-.0015),(.042,.003),(.032,.0035),(.029,.011),(.019,.016),(.002,.017)):
        for s in (1,-1):
            for i in range(11):
                a=pi*i/10
                pts.append((r*cos(a)*s,d,(.053+r*sin(a))*s))
    mesh=grid(22,5,wrap=True,reverse=True)
    k.renew(ob,pts,mesh+[tuple(range(131,109,-1))],k.tan,True)
    ob.data.materials.append(k.patch)
    # Thin amber perimeter, lighter moulded centre and the tiny fixing dots.
    ob.data.materials.append(k.mat('Tan centre','A5794E',.36,.439,noise=23))
    for f in ob.data.polygons:
        f.material_index=1 if f.index<44 else (2 if f.index>=88 else 0)
    dots=Batch(k,ob)
    for i in (1,5,9,12,16,20):
        p=V(pts[22+i]).lerp(V(pts[44+i]),.4)
        dots.bar(p-Y*.005,p+Y*.002,.0044,k.alloy,7,.0035)
    dots.emit('Oval clips')


def louvers(k):
    k.group='Soffit'
    a=k.A
    # The two louver banks have separate pivots. The shallow rolled ends face
    # the plain, while their upright heels see the warm blankets and deck.
    toe=k.mat('Spun louver edge','DFD3BA',.812,.419,noise=18)
    frame=k.mat('Reflecting battens','DBD7CC',.691,.38,noise=35)
    hub=Batch(k)
    spec=[(-.016,-.001),(-.013,-.012),(-.009,-.024),
          (-.004,-.026),(.004,-.026),(.012,-.020),
          (.013,-.018),(.001,-.011),(.009,-.004),(.015,-.001)]
    for i,ob in enumerate(k.parts['Louvers'][:N_BLADES]):
        y=1.052+.0363*i
        ob.location=(0,y,FLOOR)
        ob.rotation_mode='XYZ'
        ob.rotation_euler=(0,0,0)
        stock=Batch(k)
        for j,(x0,x1) in enumerate(((-1.049,.016),(.018,1.049))):
            tilt=(.007*sin(1.19*i)+(.037 if j else -.017))*(.8+.18*sin(.41*i))
            pts=[]
            for h in range(7):
                x=x0+(x1-x0)*h/6
                spring=sin(pi*h/6)*(.0011*cos(i*2.76+.54*j)-.0014)
                for d,z in spec:
                    pts.append((x,d-z*tilt,z+tilt*d+spring))
            faces=grid(len(spec)-1,6)
            stock.add(pts,faces,k.slats)
            for mat in (k.soffit,toe,frame):
                if mat not in stock.mats:stock.mats.append(mat)
            ids=(1,1,0,2,3,0,0,1,1)
            start=len(stock.ids)-len(faces)
            for m in range(len(faces)):
                stock.ids[start+m]=ids[m%len(ids)]
            stock.fan(pts[:len(spec)],frame)
            stock.fan(pts[-len(spec):][::-1],k.soffit)
        stock.emit(ob=ob)
        for x in (-1.049,.018,1.049):
            # Pivot ends are just visible behind the edge channel.
            p=V((x,y,FLOOR-.017))
            hub.bar(p-X*.016,p+X*.016,.0075,k.cool,8)
    for x in (-1.047,.017,1.047):
        k.box('Divider',(x,1.539,FLOOR-.014),(.019,1.031,.034),frame,a,bevel=.0015)
        for i,t in enumerate((1.076,1.562,1.93)):
            p=V((x,t,FLOOR-.032))
            hub.bar(p+Z*.007,p-Z*.004,.013,k.dark,8)
            hub.bar(p-Z*.004,p-Z*.008,.009,toe,6)
    hub.emit('Radiator pivots')
    k.box('Aft rail',(0,2.02,FLOOR-.005),(2.113,.031,.022),k.cool,a,bevel=.003)


def connector(k):
    k.group='Connector'
    a=k.A
    ob=k.parts['Aft connection'][0]
    co=ob.location
    for y,r,l,m in ((2.046,.085,.022,k.alloy),(2.073,.059,.033,k.dark),
                    (2.115,.068,.014,k.bright),(2.137,.045,.026,k.bronze),
                    (2.166,.037,.018,k.cool)):
        k.cyl('Lock ring',(co.x,y,co.z),r,l,m,a,(pi/2,0,0),n=20,bevel=.0018)
    for j in range(6):
        t=j*pi/3
        k.cyl('Keeper',(co.x+.054*cos(t),2.124,co.z+.054*sin(t)),.007,.011,k.dark,a,(pi/2,0,0),n=6)
    k.retire('Harness')
    for i,dx in enumerate((-.009,.009)):
        k.cable('Slack loom',[(-.894+dx,2.16,4.743),(-.896+dx,2.204,4.73),
                (-.936+dx,2.228+i*.021,4.664-i*.067),(-1.04,2.185+i*.008,4.67-i*.052),
                (-1.113,2.084,4.727-i*.038),(-1.114,1.963,4.784-i*.019),
                (-1.071,1.917,4.814-i*.012)],.008,k.ebony if i else k.bronze,a)
    k.rod('Strain relief',(-1.059,1.898,4.82),(-1.105,1.955,4.775),.033,k.dark,a)
    # Insulated two-eye clamp follows the tangents of the two loops.
    clamp=Batch(k)
    a0=V((-1.04,2.185,4.67))
    a1=V((-1.04,2.193,4.618))
    for p in (a0,a1):
        off=V((.010,.007,-.003))
        clamp.bar(p-off,p+off,.014,k.alloy,10)
    clamp.bar(a0,a1,.007,k.cool,8)
    clamp.emit('Loom binder')


def ends(ob):
    zz=[v.co.z for v in ob.data.vertices]
    return [ob.matrix_basis@V((0,0,z)) for z in (min(zz),max(zz))]


def sleeve(batch,a,b,r,mat,n=13,segments=10,wrinkle=.003):
    """A wrapped thermal sleeve bound at both ends."""
    a,b=V(a),V(b)
    d=(b-a).normalized()
    u=d.orthogonal().normalized()
    v=d.cross(u)
    pts=[]
    phase=batch.k.rng.uniform(0,tau)
    for j in range(segments+1):
        t=j/segments
        for i in range(n):
            phi=i*tau/n
            depth=(sin(6*phi+9*t+phase)+.45*sin(4*phi-31*t)+batch.k.rng.uniform(-.5,.49))*wrinkle
            depth*=sin(t*pi)**.48
            radial=u*cos(phi)+v*sin(phi)
            pts.append(a.lerp(b,t)+radial*(r+depth))
    batch.add(pts,grid(n,segments,wrap=True),mat,True)


def fork_guard(arms,a,b,sign):
    """Form the outer cheeks of the fork as in LOOK 15. The protective
    return runs along the outside of the yoke, away from the light slit.
    Thin reinforcement at both ends laps the lower and upper ferrules.
    """
    k=arms.k
    w=(b-a).normalized()
    side=sign*X
    back=w.cross(X).normalized()
    rows=((.028,.039,.022),(.117,.064,.041),(.347,.061,.038),
          (.807,.075,.032),(.921,.071,.031),(.987,.049,.022))
    pts=[]
    for t,reach,depth in rows:
        p=a.lerp(b,t)
        for dx,dy in ((.016,-.017),(.023,-depth),(.9*reach,-depth),
                       (reach,-depth*.76),(reach,depth),(.013,.74*depth)):
            pts.append(p+side*dx+back*dy)
    arms.add(pts,grid(5,len(rows)-1,reverse=sign<0),k.carbon)
    arms.fan(pts[:6],k.dark)
    arms.fan(pts[-6:],k.thermal)
    for j in (1,3,4):
        t,x,depth=rows[j]
        p=a.lerp(b,t)+side*x
        arms.bar(p-side*.014,p+side*.003,.009,k.alloy,8)
        if j==3:
            arms.bar(p+back*depth,p-back*depth,.006,k.bright,8)
    # One line down the outside with a short service bend at the top.
    line=[a.lerp(b,t)+side*reach+back*(depth*.82) for t,reach,depth in rows]
    line[3]+=side*.017
    k.cable('Yoke conduit',line,.009,k.bronze if sign>0 else k.ebony,k.A,4)

def radar_mount(k):
    k.group='Crown'
    par=k.A
    rr=k.parts['Rendezvous radar'][0]
    hinge=k.parts['Radar hinge'][0]
    # The canted dish in shared.eagle has its highest vertex 62 mm below
    # nominal. Seat the fork to the specified overall summit with no change
    # to dish diameter, elevation or shape.
    ztip=max((rr.matrix_basis @ child.matrix_basis @ v.co).z
             for child in rr.children if child.type=='MESH' for v in child.data.vertices)
    dz=B.LM_HEIGHT-ztip
    rr.location.z+=dz
    arms=Batch(k)
    # Keep the cross pin behind the apex. Bend both arms so they miss
    # the lower edge of the reflector and the dark fork has a clear centre.
    axis=rr.location+rr.rotation_euler.to_matrix() @ V((0,0,-.116))
    k.turn(hinge,axis-X*.235,axis+X*.235,.044)
    for i,s in enumerate((-1,1)):
        a=V((s*.311,-1.349,5.997))
        b=V((s*.261,-2.023,5.719))
        c=axis+X*(s*.222)
        joint=V((s*.254,-1.811,6.351))
        for key,p,t in (('Radar tripod',a,c),('Radar yoke',b,joint)):
            ob=k.parts[key][i]
            k.turn(ob,p,t,.027)
            k.pad(p,t,.057,k.dark)
            # Blankets stop at the machined collar instead of covering it.
            start=p.lerp(t,.128)
            end=p.lerp(t,.894)
            sleeve(arms,start,end,.032,k.carbon,14,17,.0028)
            for e in (.123,.66,.889):
                origin=p.lerp(t,e)
                d=(t-p).normalized()
                arms.bar(origin-d*.006,origin+d*.008,.0345,k.cool if e==.66 else k.alloy,12)
        fork_guard(arms,b,joint,s)
        # A pair of short gear forks. No part traverses the free space
        # under the dish. The aft member takes the overturning load.
        arms.bar(joint,c,.038,k.thermal,16)
        sleeve(arms,joint,c.lerp(joint,.15),.042,k.carbon,12,10)
        arms.bar(joint.lerp(b,.104),joint.lerp(c,.091),.046,k.dark,14)
        arms.bar(c-X*.027,c+X*.027,.069,k.thermal,20)
        arms.bar(c+s*X*.026,c+s*X*.037,.047,k.cool,20,.043)
        arms.bar(c+s*X*.036,c+s*X*.043,.021,k.dark,10)
        arms.bar(c-X*(.107*s),c-X*(.064*s),.063,k.bronze,16)
        # Routed round the pivot, secured to the fork. Narrow enough to
        # show as one soft edge in the window shadow.
        line=[a+Z*.021,a.lerp(c,.39)+X*(s*.035),a.lerp(c,.73)+X*(s*.038),
              c+V((s*.028,.062,-.061)),c+V((s*.03,.071,.039)),
              c+V((s*.008,.042,.085)),c+V((-s*.026,.013,.066)),c-X*(s*.034)]
        k.cable('Radar flex',line,.008,k.ebony if i==0 else k.bronze,par,5)
    arms.emit('Radar gear forks')


def in_flight_aerials(k):
    k.group='Aerials'
    # Dimensions of the shared antennae are unchanged. Fit bases over
    # the two differently sloped shoulder panels.
    for name in ('S-band mast','S-band brace','VHF mount','Omni stem'):
        for ob in k.parts[name]:
            ra={'S-band mast':.094,'S-band brace':.063,'VHF mount':.079,'Omni stem':.036}[name]
            start,end=ends(ob)
            near=start.x>0
            t={'S-band mast':.16,'S-band brace':.009,'VHF mount':.536 if near else .155,
               'Omni stem':.15 if near else .117}[name]
            k.pad(start.lerp(end,t),end,ra,k.dark if name=='Omni stem' else k.alloy)

    k.retire('Omni wire')  # thin loose ends are re-seated under the ferrule
    caps=Batch(k)
    tips=Batch(k)
    bead=k.mat('Tip caps','DCD9C6',.42,.331,noise=20)
    for i,ob in enumerate(k.parts['Omni stem']):
        a,b=ends(ob)
        d=(b-a).normalized()
        # Use the cage points as given so its conical outline is continuous.
        hoop=k.parts['Omni loop'][i]
        ring=[p.co.xyz for p in hoop.data.splines[0].points]
        center=sum(ring,V((0,0,0)))/len(ring)
        neck=b-d*.064
        k.coat(hoop,k.bronze)
        k.coat(ob,k.cool)
        for j,p in enumerate(ring[::2]):
            q=(p-center).normalized()
            tips.bar(p-q*.003,neck+q*.009,.0031,k.bronze if j in (1,3) else k.dark,6)
            tips.bar(p-d*.007,p+d*.011,.006,k.cool,6)
        tips.bar(neck-d*.023,neck+d*.018,.017,k.dark,10,r2=.011)
        tips.bar(neck+d*.018,b,.009,k.cool,8,r2=.006)
        # Metallic joints of the telescoping lower mast.
        m=a.lerp(b,.324)
        caps.bar(a.lerp(b,.15),m,.02,k.dark,12,.017)
        caps.bar(m-d*.009,m+d*.011,.022,k.bright,12)
        caps.bar(m+d*.014,m+d*.031,.016,k.bronze,10)
        k.coat(k.parts['Omni tip'][i],bead)
    # Fine neck and the thread of copper visible at each VHF pivot.
    for i,ob in enumerate(k.parts['VHF boom']):
        a,b=ends(ob)
        d=(b-a).normalized()
        k.coat(ob,k.bronze)
        k.coat(k.parts['VHF mount'][i],k.nickel)
        m=b-d*.028
        base=b-d*.164
        # Hoop pair above the crossed VHF elements. Small bright catches
        # at the bends interrupt the otherwise dark wire against the sky.
        u=Y
        v=d.cross(u)
        caps.bar(base-d*.064,base,.048,k.dark,12,r2=.059)
        sleeve(caps,a,base,.044,k.nickel,13,10,.004)
        for t in (.083,.71):
            p=a.lerp(base,t)
            caps.bar(p-d*.008,p+d*.011,.049,k.straw,12,.047)
        for j,(r,h,mat) in enumerate(((.06,.018,k.straw),(.053,.009,k.bright),(.045,.016,k.bronze))):
            p=base+d*(j*.019)
            caps.bar(p,p+d*h,r,mat,14)
        caps.bar(m-d*.029,m+d*.018,.037,k.alloy,12,.027)
        for q in (u,v):
            for sign in (-1,1):
                p=m+q*sign*.354
                caps.bar(m+q*(.018*sign),m+q*(.066*sign),.014,k.cool,10,r2=.008)
                tips.bar(p-q*(.026*sign),p+q*(.003*sign),.009,k.alloy,8)
            loop=[m+d*.026+q*(.094*cos(t*tau/24))+d*(.062*sin(t*tau/24)) for t in range(24)]
            k.tube('VHF loop',loop,.003,k.cool,k.A,True,res=0)
        # The insulating collar grips both loops at their crossing.
        tips.bar(m+d*.019,m+d*.091,.0065,k.dark,8,r2=.008)
        tips.bar(m+d*.079,m+d*.098,.012,k.bright,10)
    # Let the inclined rods carry a little of the ground return so that
    # the bright ends still read as attached at the wide focal length.
    for ob in k.parts['VHF crossed rod']:k.coat(ob,k.cool)
    for ob in k.parts['Aerial tip']:k.coat(ob,bead)
    caps.emit('Mast sleeves')
    tips.emit('Whip ferrules')


def reflectors(k):
    k.group='Reflector'
    # Lightly spun backing of both dishes. The narrow ribs stiffen each
    # open dish without closing the holes between the feed supports.
    for m,name in enumerate(('Rendezvous radar','Steerable S-band')):
        par=k.parts[name][0]
        r=(S.LM_RR_D if not m else S.LM_SBAND_D)*.5
        back=Batch(k,par)
        radome=k.mat('Radar rear','727474',.59,.442,noise=11,bump=.00019)
        dish=next(o for o in par.children if o.name.startswith('LM_Core.Reflector'))
        ring=next(o for o in par.children if o.name.startswith('LM_Core.Rim'))
        k.coat(ring,k.alloy)
        # Upgrade the existing open reflector with a second face *inside*
        # its rolled rim. Join both at the edge with a short return.
        reflector=Batch(k,par)
        size=72
        for j in (0,1):
            pts=[(r*t/16*cos(i*tau/size),r*t/16*sin(i*tau/size),.069*(t/16)**2-.005*j)
                 for t in range(1,17) for i in range(size)]
            mat=(k.bay[2] if not m else k.carbon) if not j else (radome if not m else k.thermal)
            reflector.add(pts,grid(size,15,True,reverse=(not j)),mat,True)
        # Roll the inner surface into the metal rim and close the edge.
        wrap=[(rr*cos(tau*i/size),rr*sin(tau*i/size),zz)
              for rr,zz in ((r,.064),(r+.001,.061),(r+.004,.062),(r+.002,.069),(r,.069))
              for i in range(size)]
        reflector.add(wrap,grid(size,4,True),k.alloy,True)
        reflector.emit(ob=dish)
        # Expose concentric ledges around the central drive and a dark seal.
        k.lathe('Drive flange',[(.112,-.128),(.125,-.119),(.125,-.091),(.117,-.085)],
                k.cool,par,32)
        k.lathe('Dish seal',[(.115,-.016),(.142,-.007),(.142,.008),(.118,.015)],k.dark,par,36)
        for i in range(RIBS_PER_DISH):
            ang=tau*i/RIBS_PER_DISH+pi/2
            u=V((cos(ang),sin(ang),0))
            v=Z.cross(u)
            pts=[]
            for idx in range(8):
                t=.423+idx*.079
                q=u*(r*t)+Z*(.069*t*t-.005)
                rise=.011*(1-.56*idx/7)
                pts.extend((q-v*.006,q-Z*rise,q+v*.006))
            back.add(pts,grid(2,7),k.cool if m else k.alloy,False)
            p=u*.15+Z*.011
            back.bar(p-Z*.01,p,.008,k.bright,8)
            if i%3==0:
                p=u*r*.85+Z*.049
                back.bar(p-Z*.006,p+Z*.011,.017,k.dark,10,r2=.013)
        back.emit('Stiffeners')
    # Cinches and end plates of the S-band gimbal. Preserve the shared
    # open triangular support and the equal pitch of all seven elbow bands.
    mast=k.parts['S-band mast'][0]
    k.coat(mast,k.nickel)
    a,b=ends(mast)
    cradle=Batch(k)
    for t in (.37,.74,.923):
        p=a.lerp(b,t)
        d=(b-a).normalized()
        cradle.bar(p-d*.011,p+d*.009,.068,k.cool,14)
    g=k.parts['S-band elbow'][0].location
    for side in (-1,1):
        c=g+Y*(.084*side)
        cradle.bar(c,c+Y*(side*.011),.101,k.dark,16,.083)
        cradle.bar(c+Y*(.011*side),c+Y*(side*.019),.053,k.cool,12,.042)
    cradle.emit('S-band yoke')


def membrane(corners,bow,n=8,phase=.0,hollow=.0):
    """Lightly crowned square or triangular 5056. Boundaries stay fixed."""
    pts=[]
    tri=len(corners)==3
    a,b,c=corners[:3]
    d=corners[-1]
    normal=(b-a).cross(d-a).normalized()
    faces=[]
    for j in range(n+1):
        v=j/n
        row=n-j if tri else n
        for i in range(row+1):
            u=i/n
            if tri:
                edge=27*u*v*(1-u-v)
                q=a+(b-a)*u+(c-a)*v
            else:
                edge=sin(u*pi)*sin(v*pi)
                q=a.lerp(b,u).lerp(d.lerp(c,u),v)
            ripple=.18*sin(7*u+phase+2*v)+.105*cos(11*v-4*u-phase)
            dimple=exp(-((u-.21)/.13)**2-((v-.23)/.138)**2)
            depth=edge*(bow*(1+ripple)-hollow*dimple)
            if i<row and j<n:
                p=len(pts)
                if tri:
                    faces.append((p,p+1,p+row+1))
                    if i+1<row:faces.append((p+1,p+row+2,p+row+1))
                else:
                    faces.append((p,p+1,p+n+2,p+n+1))
            pts.append(q+normal*depth)
    return pts,faces


class Batch:
    """One functional part cut from multiple pieces of sheet, tape or bar."""
    def __init__(self,k,par=None):
        self.k=k
        self.par=par or k.A
        self.verts=[]
        self.faces=[]
        self.mats=[]
        self.ids=[]
        self.smooth=[]

    def add(self,pts,fs,mat,smooth=False):
        if mat not in self.mats:self.mats.append(mat)
        start=len(self.verts)
        self.verts.extend(pts)
        self.faces.extend([tuple(start+i for i in f) for f in fs])
        self.ids.extend([self.mats.index(mat)]*len(fs))
        self.smooth.extend([smooth]*len(fs))

    def sheet(self,corners,mat,bow=.008,n=8,dent=.0):
        pts,fs=membrane(list(map(V,corners)),bow,n,self.k.rng.uniform(0,tau),dent)
        self.add(pts,fs,mat,True)

    def fan(self,pts,mat):
        self.add(pts,[tuple(range(len(pts)))],mat)

    def bar(self,a,b,r,m,n=8,r2=None,ends=True,smooth=True):
        a,b=V(a),V(b)
        w=(b-a).normalized()
        u=w.orthogonal().normalized()
        v=w.cross(u)
        radial=[u*cos(j*tau/n)+v*sin(j*tau/n) for j in range(n)]
        self.add([a+r*q for q in radial]+[b+(r if r2 is None else r2)*q for q in radial],
                 grid(n,1,wrap=True),m,smooth)
        if ends:
            self.faces.extend((tuple(range(len(self.verts)-n-1,len(self.verts)-2*n-1,-1)),
                               tuple(range(len(self.verts)-n,len(self.verts)))))
            self.ids.extend([self.mats.index(m)]*2)
            self.smooth.extend([False]*2)

    def studs(self,a,b,out,count,metal,offset=.018,r=.008):
        """Small swaged heads pressed along one side of a hem."""
        a,b=V(a),V(b)
        out=V(out).normalized()
        cross=out.cross((b-a).normalized()).normalized()
        for j in range(count):
            rng=self.k.rng.uniform
            p=a.lerp(b,(j+rng(.33,.68))/count)+cross*(offset+rng(-.001,.001))
            self.bar(p-.006*out,p+.004*out,r,metal,n=6,r2=.85*r,smooth=False)

    def emit(self,name=None,ob=None):
        if not self.faces:return
        if ob is None:
            ob=self.k.mesh(name,self.verts,self.faces,self.mats[0],self.par)
        else:
            self.k.renew(ob,self.verts,self.faces,self.mats[0])
        for m in self.mats[1:]:ob.data.materials.append(m)
        ob.data.polygons.foreach_set('material_index',self.ids)
        ob.data.polygons.foreach_set('use_smooth',self.smooth)
        return ob


# In YZ, counterclockwise from the aft flange. Outer plates are offset,
# with the rolled joint above the midline on the warmer of the two tanks.
SHOULDER = ((.782,.175),(.349,.747),(-.310,.737),(-.722,.365),
            (-.784,-.204),(-.361,-.703),(.312,-.743),(.721,-.38))
KNEES = ((.756,.117),(.285,.729),(-.266,.745),(-.705,.384),
         (-.749,-.205),(-.336,-.681),(.256,-.687),(.682,-.330))
CORNERS = ((.263,.308),(-.358,.350),(-.378,-.294),(.327,-.323))
CUTS = ((0,1,8),(1,2,9,8),(2,3,9),(3,4,10,9),(4,5,10),(5,6,11,10),
        (6,7,11),(7,0,8),(8,11,7),(8,9,10,11))


def folded_binding(batch,stock,edge,side,mat,width,seed):
    """Fold a strip over two adjacent shroud faces. The tape is pressed at
    both ends. Its edges follow the two sheets, including their lean.
    """
    ia,ib=edge
    a,b=stock[ia],stock[ib]
    d=(b-a).normalized()
    along=[]
    for u,v in ((ia,ib),(ib,ia)):
        turn=next(loop for loop in CUTS if u in loop and loop[(loop.index(u)+1)%len(loop)]==v)
        i,j=turn.index(ia),turn.index(ib)
        p=stock[turn[(i-1 if u==ia else i+1)%len(turn)]]
        q=stock[turn[(j+1 if u==ia else j-1)%len(turn)]]
        along.append((p-a,q-b))
    steps=max(9,round((a-b).length/.038))
    rng=random.Random(seed)
    phase=rng.uniform(-pi,pi)
    pts=[]
    for i in range(steps+1):
        t=i/steps
        left,right=(ds.lerp(dt,t) for ds,dt in along)
        left=(left-d*d.dot(left)).normalized()
        right=(right-d*d.dot(right)).normalized()
        n=d.cross(left-right).normalized()*side
        p=a.lerp(b,t)
        lift=.0022+sin(t*pi)*(.00235+.0019*sin(17*t+phase)+rng.uniform(-.0012,.0011))
        u=left*(width*rng.uniform(.86,1.13))
        v=right*(width*rng.uniform(.75,.95))
        pts.extend((p+u*1.16-n*.0025,p+u+n*.0015,p+n*lift,
                    p+v+n*.0018,p+v*1.18-n*.0025))
    batch.add(pts,grid(4,steps,reverse=side<0),mat)


def set_shield(stock, outline, j, batch, mat, bias, hollow):
    """Pinched alu screen over the near tank. Leave the twelve original
    corners and the straight lines under the tape seated. Between joints
    the sheet springs away from its backing, with shorter pulls beside pins.
    """
    points=[stock[i] for i in outline]
    a,b=points[:2]
    normal=(b-a).cross(points[-1]-a).normalized()
    tri=len(points)==3
    n=29 if j==9 else 23 if j in (0,1,5,6,7,8) else 11
    phase=batch.k.rng.uniform(0,tau)
    pts,fs=membrane(points,bias,n,phase,hollow)
    if n>11:
        # A shallow diagonal just beside the highest point, a second
        # behind the lower cleat. These relax before reaching the rim.
        pulls={
           0:((.16,.26,.7,.11,.18,-.005),),
           1:((.81,.7,-.36,.07,.24,.009),(.23,.41,.45,.12,.39,-.007)),
           5:((.68,.31,.6,.066,.26,.012),(.27,.84,.9,.061,.14,-.009)),
           6:((.58,.29,.22,.061,.19,.012),),
           7:((.35,.18,-.25,.09,.21,-.0068),(.175,.46,-.39,.056,.137,.007)),
           8:((.32,.53,.07,.106,.29,-.012),),
           9:((.151,.148,.51,.062,.24,-.006),(.845,.79,-.55,.061,.19,-.006),
              (.56,.09,.37,.138,.07,.0039),(.69,.84,.86,.149,.253,.0043))}
        r=0
        for row in range(n+1):
            v=row/n
            last=n-row if tri else n
            for col in range(last+1):
                u=col/n
                if row and row<n and col and col<last:
                    dist=min(v,u,1.-v,1.-u-v if tri else 1.-u)
                    # Hold a wrinkle to the stiffener, easing into the
                    # smooth middle. One pinch per two or three fixings.
                    f=sin(18*u+2*v+phase)*cos(v*14-u*5+phase)
                    f+=.62*sin(29*v+phase+u*11)*cos(9*u-2*v)
                    dz=.0037*f*exp(-dist*11)
                    for h,k,lean,du,dv,lift in pulls[j]:
                        p=(u-h+lean*(v-k))/du
                        q=(v-k)/dv
                        dz+=lift*exp(-p*p-q*q)
                    strength=.6 if j==9 else .8 if j in (7,8) else 1.
                    pts[r]+=normal*(dz*min(1.,dist*15.)*strength)
                r+=1
    batch.add(pts,fs,mat,True)


def shroud_clips(k,metal,stock):
    """Die-cut tape ends following the installed panels. Pin through the
    overlap and leave the free corner furled on the edge of the shield.
    """
    rng=random.Random(SEED+1007)
    # Shared corner, far end, t, face, tab reach and material.
    specs=((1,8,.086,1,.032,k.cool),(1,8,.806,0,.026,k.bright),
           (8,0,.102,0,.038,k.alloy),(8,0,.74,7,.026,k.cool),
           (8,7,.67,8,.034,k.cool),(11,8,.112,9,.032,k.alloy),
           (8,9,.08,9,.036,k.cool),(8,9,.507,1,.023,k.straw),
           (8,9,.93,1,.029,k.alloy),(9,10,.306,9,.025,k.cool),
           (10,11,.08,5,.033,k.straw),(10,11,.87,5,.037,k.bright),
           (11,7,.86,6,.05,k.straw),(7,6,.22,6,.035,k.cool),
           (7,6,.681,6,.042,k.alloy))
    for i,(a,b,t,j,reach,coat) in enumerate(specs):
        points=[stock[q] for q in CUTS[j]]
        n=(points[1]-points[0]).cross(points[-1]-points[0]).normalized()
        p=stock[a].lerp(stock[b],t)
        tangent=(stock[b]-stock[a]).normalized()
        inward=n.cross(tangent)
        if (sum(points,V())/len(points)-p).dot(inward)<0:
            inward.negate()
        w=rng.uniform(.009,.017)
        edge=rng.uniform(.002,.009)
        if i in (2,5,12):edge+=.006
        pts=[]
        for u,v,h in ((-1.,-.005,.003),(.96,-.005,.003),
                      (-1.,.009,.005),(1.,.011,.006),
                      (-.841,.78*reach,.003),(.92,.72*reach,.004),
                      (-.672,reach,.001),(.55,reach*.957,edge)):
            pts.append(p+tangent*w*u+inward*v+n*h)
        metal.add(pts,grid(1,3),coat)
        ctr=p+inward*.012
        metal.bar(ctr-n*.013,ctr+n*.009,.0075,k.dark if i%3==0 else k.alloy,7,.006)

def tank(k,ob,side):
    # Retain the unequal centres and reach of the two common shrouds.
    near=side>0
    x,z=(1.504,4.564) if near else (1.396,4.888)
    # Directional shield coats. Facing the ladder the warm pale plate is on
    # the commander's side with graphite shields on its aft and lower flanks.
    coal=k.mat('Shield enamel','20222A',.029,.611,noise=5,bump=.00031)
    grey=k.mat('Black thermal screen','222227',.039,.606,noise=9,bump=.00051)
    for mat in (coal,grey):
        mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.16
    beige=k.mat('Shoulder 5056','B2AD97',.64,.443,noise=6,bump=.00068)
    steel=k.mat('Nickel binding','A2978B',.71,.388,noise=16,bump=.00027)
    # Change the loading and the proportions of the small far tank.
    def ring(d,shape,sz=1):
        return [V((side*(x+(d[j] if isinstance(d,tuple) else d)),.021+y*sz,z+h*sz))
                for j,(y,h) in enumerate(shape)]
    foot=ring(-.51 if near else -.431,SHOULDER,.685)
    shoulder=ring(-.262 if near else -.176,SHOULDER)
    mid=ring((.165,.077,.161,.206,.240,.198,.193,.176),KNEES,1 if near else .974)
    cap=ring((.575,.58,.57,.565),CORNERS,1 if near else 1.073)
    panels=Batch(k)
    metal=Batch(k)
    tape=Batch(k)
    # Sheet edges on the shroud stand up slightly where the substrate
    # turns the corner. Not all the flats are faced with bright aluminium.
    def plate(pts,m,bow=.006,n=9,dent=.0):
        panels.sheet(pts if near else pts[::-1],m,bow,n,dent)
    def bind(p,q,mat,rad=.0055):
        tape.bar(p,q,rad,mat,7,ends=False)
    side_mats=(beige,beige,k.bay[2],k.carbon,coal,k.carbon,k.thermal,grey)
    far_mats=(k.bay[2],beige,k.bay[0],k.alloy,beige,k.thermal,k.carbon,k.bay[1])
    for j in range(8):
        i=(j+1)%8
        plate([foot[j],foot[i],shoulder[i],shoulder[j]],k.carbon if j>3 else beige,.007,n=5)
        pts=[shoulder[j],shoulder[i],mid[i],mid[j]]
        plate(pts,(side_mats if near else far_mats)[j],.007 if j%2 else -.0055,9,.004)
        n=(pts[1]-pts[0]).cross(pts[-1]-pts[0]).normalized()*side
        bind(shoulder[j],shoulder[i],k.cool)
        bind(shoulder[j],mid[j],steel if j in (0,2,4) else k.dark)
        bind(mid[j],mid[i],k.alloy if j<3 else steel,.005)
        metal.studs(shoulder[j],mid[j],n,4,k.cool if j>2 else k.dark,-.013*side,.009)
    # Absorbing optical black where the Sun reflects straight off the
    # triangular panel beside the midline into the aft quadrant.
    ink=k.mat('Matte shield','202126',.015,.668,noise=19,bump=.00054)
    ink.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.104
    # The downward panel catches warm bounce from the stage beneath.
    # Its unpainted portion returns rather more of the deck than Pyromark.
    belly=k.mat('Shield underside','62626B',.84,.371,noise=7,bump=.00046)
    outer_mats=(grey,coal,k.thermal,k.carbon,k.carbon,belly,
                k.carbon,grey,ink,beige)
    rear_mats=(k.thermal,k.bay[1],k.bay[0],k.bay[1],beige,
               k.carbon,grey,k.alloy,k.bay[2],beige)
    stock=mid+cap
    folds=set()
    for j,outline in enumerate(CUTS):
        pts=[stock[i] for i in outline]
        finish=(outer_mats if near else rear_mats)[j]
        if near:
            bias=(.0095,-.010,.007,.0065,.005,-.013,.007,.008,-.004,-.007)[j]
            set_shield(stock,outline,j,panels,finish,bias,.008 if j in (1,7) else .004)
        else:
            plate(pts,finish,(-.007 if j%4==1 else .0065),11,.009 if j in (1,7,9) else .003)
        n=(pts[1]-pts[0]).cross(pts[-1]-pts[0]).normalized()*side
        for aa,bb in zip(outline,outline[1:]+outline[:1]):
            if max(aa,bb)<8 or (min(aa,bb),max(aa,bb)) in folds:continue
            folds.add((min(aa,bb),max(aa,bb)))
            p,q=stock[aa],stock[bb]
            pale=(aa>=8 and bb>=8) or (aa,bb)==(8,0)
            # LOOK 20. The upper and outboard rims catch the most light.
            # The dark lower seam can be traced by the fastenings alone.
            tape_mat=k.bright if pale else steel
            width=.0092 if pale else .0064
            if near and {aa,bb}=={8,11}:
                tape_mat=k.cool
                width=.006
            if near and min(aa,bb)==7:
                tape_mat=k.heatcoat if max(aa,bb)==11 else k.dark
                width=.005
            folded_binding(tape,stock,(aa,bb),side,tape_mat,width,
                           SEED+side*(100+aa*12+bb))
            count=max(3,round((p-q).length/.129))
            metal.studs(p,q,n,count,k.alloy if j%3 else k.cool,side*.013,.0075)
    panels.emit(ob=ob)
    metal.emit('Hem pins')
    tape.emit('Edge extrusions')
    # Bent fastening tabs at three-way joins. Offset overlapping tape.
    clips=Batch(k)
    for j,t in enumerate((0,1,3,6,8,10,11)):
        p=stock[t]
        q=stock[(t+1)%8 if t<8 else (t+1)%4+8]
        d=(q-p).normalized()
        w=d.cross(n if t>7 else (p-V((side*x,0,z))).normalized()).normalized()
        clip=p+d*.033
        clips.fan((p-w*.014,clip-w*.018,clip+w*.011,p+w*.014),k.cool if j%2 else k.bright)
    if near:shroud_clips(k,clips,stock)
    clips.emit('Bend tabs')


def shrouds(k):
    k.group='Shrouds'
    # Replace the shared wires and fastener strips where they now pass
    # through the new facets. The two original shields carry the new meshes.
    k.retire('Shroud rim','Seam','Shroud pins','Bolt','Tank flange')
    for ob in k.parts['Tank shroud']:
        side=1 if ob.data.vertices[0].co.x>0 else -1
        tank(k,ob,side)
    for ob in k.parts['Shield tie']:
        s=1 if ob.location.x>0 else -1
        lo=V((s*1.19,.2,B.DECK_Z-.006))
        hi=V((1.682,.2134,3.889) if s>0 else (-1.848,.218,4.458))
        k.turn(ob,lo,hi,.021)
        d=(hi-lo).normalized()
        k.pad(lo+d*.042,hi,.063,k.bronze)
        k.cyl('Tie pad',lo+Z*.010,.069,.039,k.dark,k.A,n=12,r2=.049)
        k.cyl('Tie rim',lo+Z*.017,.059,.01,k.cool,k.A,n=16)
        k.rod('Upper clamp',hi-d*.119,hi,.045,k.dark,k.A)
        k.rod('Band',hi-d*.104,hi-d*.074,.048,k.bright,k.A)
    k.coat(k.parts['Pressure core'][0],k.bay[1])


def foil_quad(batch,corners,mat,depth,n=16,h=9):
    """Tensioned foil with ridges anchored to two alternate corners.
    Pressure at a tie collapses the ridges. Edges are shared with the tape.
    """
    a,b,c,d=map(V,corners)
    rng=batch.k.rng
    m=(b-a).cross(d-a).normalized()
    phi=rng.uniform(-1,1)
    pts=[]
    fs=[]
    for j in range(h+1):
        for i in range(n+1):
            u,v=i/n,j/h
            edge=i in (0,n) or j in (0,h)
            if not edge:
                u+=rng.uniform(-.35,.35)/n
                v+=rng.uniform(-.32,.32)/h
            p=a.lerp(b,u).lerp(d.lerp(c,u),v)
            if not edge:
                # Fold crests are sharper than the valleys. Draw the longer
                # ones across the span with the pinned edge pulling obliquely.
                phase=9*v-4.2*u+1.5*sin(u*9+v*6)+phi
                crest=abs(sin(phase))**.6
                pleat=.48*abs(sin(17*u+11*v+phi+1.7*cos(3*v+17*u)))
                pocket=.6*sin(10*u+2*v+phi)*sin(5*v+2*u)
                relief=(crest+pleat+pocket-.86+rng.uniform(-.315,.315))
                taper=min(1.,7*u*(1-u),8*v*(1-v))
                p+=m*depth*relief*taper
            pts.append(p)
            if i and j:
                q=len(pts)-1
                f=(q-n-2,q-n-1,q,q-1)
                if rng.random()<.5:f=f[1:]+f[:1]
                fs.extend((f[:3],(f[0],f[2],f[3])))
    batch.add(pts,fs,mat,True)


def seam_band(batch,p,q,width,into,mat,segments=14):
    """Folded strip returned over a corner. Use full points for long seams."""
    p,q=V(p),V(q)
    into=V(into).normalized()
    d=(q-p).normalized()
    cross=d.cross(into).normalized()
    rng=batch.k.rng
    pts=[]
    for i in range(segments+1):
        a=p.lerp(q,i/segments)
        a+=cross*rng.uniform(-.0015,.0015)
        cut=rng.uniform(.82,1.06)
        pts.extend((a+into*width*cut+cross*.002,a+cross*.004,a-cross*width*.66-into*.001))
    batch.add(pts,grid(2,segments),mat)


def wing_foil(batch,corners,mat,press):
    """Form the two compressed corners where the jets meet the aft web."""
    a,b,c,d=corners
    n,h=23,21
    normal=(b-a).cross(d-a).normalized()
    pts=[]
    fs=[]
    rng=batch.k.rng
    phase=rng.uniform(-.3,.3)
    for j in range(h+1):
        for i in range(n+1):
            edge=i in (0,n) or j in (0,h)
            u=i/n if edge else (i+rng.uniform(-.315,.315))/n
            v=j/h if edge else (j+rng.uniform(-.315,.315))/h
            p=a.lerp(b,u).lerp(d.lerp(c,u),v)
            if not edge:
                q=v if press==1 else 1-v
                pull=sin(pi*u)**.585*sin(pi*v)**.37
                ridge=abs(sin(13*q+9*u*q+2.4*u+phase+sin(12*u+5*q)))**.66
                ridge+=.66*abs(cos(13*q+4*u+10*u*u+phase))
                wrinkle=.59*sin(u*9+1.8*cos(q*4))+rng.uniform(-.46,.42)
                crimp=exp(-((1-u)/.231)**2-(q/.309)**2)
                p+=normal*pull*(.039*(ridge-1.062)+.018*wrinkle-.046*crimp)
            pts.append(p)
            if i and j:
                t=len(pts)-1
                face=(t-n-2,t-n-1,t,t-1)
                if rng.random()<.5:face=face[1:]+face[:1]
                fs.extend((face[:3],(face[0],face[2],face[3])))
    batch.add(pts,fs,mat,True)


def boom_shield(k,w,sx,sy):
    """Flared RCS jacket from the pressure shell to the jet block."""
    ob=next(o for o in w.children if o.name=='LM_Core.Thruster blanket' or
            o.name.startswith('LM_Core.Thruster blanket.'))
    # Replace the single rounded billet, preserving its relationship with J.
    ob.location=(0,0,0)
    ob.rotation_euler=(0,0,0)
    ob.modifiers.clear()
    fairing=Batch(k,w)
    edges=Batch(k,w)
    # From below, the lower oblique face supports most of the foil sparkle.
    # At the aft stations the web runs right into the nickel returns.
    aft=sy==1
    xi,ya,yb,z0,z1=(-.514,.419,-.407,-.737,.314) if aft else (-.449,.015,-.318,-.270,.228)
    def ring(x,outer,inner,lower,upper):
        return [V((x*sx,y*sy,z)) for y,z in
                ((outer,lower),(outer,(-.179 if aft and x==xi else -.007)),(outer,upper),
                 (inner,upper),(inner,.006),(inner,lower))]
    base=ring(xi,ya,yb,z0,z1)
    lip=ring(-.087,.14,-.142,-.15,.157)
    silver=k.fan
    for j,m in enumerate((silver,k.web,k.carbon,k.heatcoat,silver if aft else k.nickel,silver)):
        i=(j+1)%6
        points=[base[j],lip[j],lip[i],base[i]]
        if sx*sy>0:points.reverse()
        coarse=j in (0,4,5)
        # Long darts from the inboard corner are tensioned across the
        # irregular web. One blanket is cut to the jet, the next turns back.
        if j==0 and aft:
            wing_foil(fairing,points,m,1 if sx==1 else 2)
        else:
            foil_quad(fairing,points,m,(.025 if aft else .016) if coarse else .0075,
                      17 if aft else 13,(16 if j in (0,4) else 9) if aft else 7)
        # Pinched metal corners and tape strips, dark against the lower foil.
        edges.bar(base[j],lip[j],.0058,k.straw if j in (1,5) else k.cool,7,ends=False)
        edges.bar(base[j],base[i],.006,k.dark if coarse else k.bright,7,ends=False)
        if j in (0,1,2,4):
            d=(lip[i]-lip[j]).normalized()
            seam_band(edges,base[j],lip[j],.012,d,k.straw if j%2 else k.nickel)
        if j in (0,1,3):
            n=(points[1]-points[0]).cross(points[3]-points[0]).normalized()
            edges.studs(base[j],lip[j],n,4,k.bright,.011,.009)
    if aft:
        # The four visible corners of each dark apron are restrained by
        # short pieces of burnished tape, folded over the common crease.
        # Start at an actual edge so the clips stay seated after wrinkling.
        for j,t,span,mat in ((1,.065,.041,k.alloy),(1,.683,.035,k.cool),
                             (1,.865,.052,k.bright),(2,.124,.034,k.cool),
                             (2,.819,.044,k.alloy),(0,.296,.043,k.straw)):
            p=base[j].lerp(lip[j],t)
            u=(lip[j]-base[j]).normalized()
            v=base[j+1].lerp(lip[j+1],t)-p
            v=(v-u*v.dot(u)).normalized()
            n=v.cross(u).normalized()*sx
            pt=lambda x,z,h:p+u*x+v*z+n*h
            strip=[pt(-.017,-.017,-.006),pt(.018,-.016,-.008),
                   pt(-.018,0,.009),pt(.018,0,.009),
                   pt(-.016,.013,.007),pt(.014,.02,.004),
                   pt(-.011,span,.003),pt(.008,span,-.002)]
            edges.add(strip,grid(1,3),mat)
            edges.bar(pt(0,.012,-.011),pt(0,.012,.009),.008,k.dark,7,.006)
    fairing.emit(ob=ob)
    edges.emit('Bound boom edges')
    # Cables travel on the side facing the pressure hull so the outer jets
    # are completely clear. The saddles sit at different planes of the wing.
    a=base[4]
    b=lip[4]
    run=[a+V((0,sy*.015,0)),a+V((sx*.051,-sy*.034,-.031)),
         a.lerp(b,.34)+V((0,-sy*.049,-.11)),a.lerp(b,.61)+V((0,-sy*.058,-.082)),
         a.lerp(b,.84)+V((0,-sy*.028,-.042)),b+V((0,.013*sy,-.036))]
    k.cable('Propellant loom',run,.012,k.dark,w,4)
    for p in (run[2],run[4]):
        k.rod('Lacing',p+V((0,sy*.061,0)),p-V((0,sy*.01,0)),.009,k.bright,w,n=7)
        k.rod('Clip',p-X*.012,p+X*.012,.017,k.bronze,w,n=10)


def quad_wrap(k,w,sx,sy):
    """Holes in three different coatings expose the dark jet flanges."""
    pack=Batch(k,w)
    bolts=Batch(k,w)
    pads=sorted([o for o in w.children if o.name.startswith('LM_Core.Quad lap')],key=lambda o:o.name)
    block=next(o for o in w.children if o.name.startswith('LM_Core.Inconel housing'))
    block.scale=(.96,.962,.948)
    k.coat(block,k.dark)
    for face,d in enumerate((X*sx,Y*sy,Z,-Z)):
        # A square of blanket drawn around each boss. The aperture and
        # bevels at the corners are deliberately not co-circular.
        u=Y if face!=1 else X
        v=d.cross(u)
        flat=.131 if face<2 else .147
        h=.142 if face<2 else .132
        n=40
        sleeve=Batch(k,w) if face<2 else pack
        for section in range(2):
            pts=[]
            for j in range(6):
                f=(j+section*5)/10
                for i in range(n):
                    t=i*tau/n
                    across=u*cos(t)+v*sin(t)
                    # Radius of a slightly softened rectangle in this direction.
                    rim=(abs(cos(t)/.131)**8+abs(sin(t)/h)**8)**(-1/8)
                    radius=.069+(rim-.069)*f
                    crimp=k.rng.uniform(-.004,.005)*sin(f*pi) if f!=.5 else 0
                    lift=.003*sin(7*t+face*3+f)*sin(pi*f)+crimp
                    pts.append(across*radius+d*(flat+lift+.0019*f))
            # Short silver mask folded back on opposing corners.
            surface=(k.nickel if section==0 or face==3 else k.thermal)
            sleeve.add(pts,grid(n,5,wrap=True,reverse=True),surface,True)
        if face<2:sleeve.emit(ob=pads[face])
        # Concentric gaskets, clamp ring and nuts. Nothing crosses a throat.
        depth=.143 if face<2 else .151
        pack.bar(d*(flat-.023),d*flat,.091,k.bronze,n=20,r2=.084)
        pack.bar(d*flat,d*(depth-.003),.075,k.ebony,n=24,r2=.062)
        pack.bar(d*(depth-.003),d*depth,.061,k.cool,n=24,r2=.057)
        for j in range(8):
            t=(j+.5)*tau/8
            p=u*.082*cos(t)+v*.082*sin(t)
            bolts.bar(d*(flat-.008)+p,d*(flat+.007)+p,.0065,
                      k.cool if j%3 else k.bright,n=6,r2=.005)
        for j in range(4):
            t=(j+.5)*tau/4
            p=u*.141*cos(t)+v*.141*sin(t)+d*(flat+.001)
            bolts.bar(p-.005*d,p+.007*d,.008,k.alloy if j%2 else k.bright,n=6)
            # A few short tabs fasten the blanket without bridging the
            # curved joint around the inlet. One unpressed corner turns up.
            if face<2 and (j+face*2+sy*int(sx>0))%4 in (1,2):
                e=cos(t)*u+sin(t)*v
                h=d.cross(e)
                a=p+d*.002
                bolts.fan([a-e*.009-h*.014,a+e*.014-h*.011,a+e*.015+h*.012,
                           a-e*.015+h*.012,a-e*.016+d*.005],k.alloy if j%2 else k.cool)
    # The aft installation has nickel foil wrapped up from the lower
    # face. The dark fireproof coating stops just short of the corner.
    if sy==1:
        for side,d in enumerate((X*sx,Y*sy)):
            u=Y*sy if not side else X*sx
            verts=[]
            for j in range(9):
                t=j/8
                along=(t-.5)*.23
                end=.009*sin(10*t+.5*side)+.005*sin(22*t+side)
                for v,h,depth in ((0,-.151,.117),(.18,-.144,.132),(.47,-.132,.137),
                                  (.74,-.104,.139),(1.,-.092,.134)):
                    wrinkle=.0037*sin(34*t+v*7+side)+.002*sin(11*t+v*14)
                    verts.append(u*along+Z*(h+end*v)+d*(depth+wrinkle))
            bolts.add(verts,grid(4,8),k.nickel,True)
            for t in (.114,.69,.907):
                p=u*((t-.5)*.23)-Z*.103
                bolts.bar(p+d*.119,p+d*.144,.007,k.bronze,7)
    # A rounded inboard corner, and very short tension bands over the edge.
    for i in (-1,1):
        p=V((sx*.114,sy*.113,i*.13))
        bolts.bar(p-Z*.011,p+Z*.011,.015,k.straw,8)
        q=V((-.139*sx,.136*sy,i*.128))
        bolts.bar(q+V((sx*.012,-sy*.005,0)),p,.005,k.cool,8)
        # Hook the band through the two side flaps and turn it onto the cap.
        for face in (X*sx,Y*sy):
            bolts.bar(p+face*.023,p,.006,k.bronze,8)
            bolts.bar(p+face*.011,p+face*.012+Z*(.021*i),.006,k.cool,8)
    pack.emit('Blanket collars')
    bolts.emit('Housing clips')


def housing_flap(k,w,sx,sy):
    """Close the side of the pack opposite the fore/aft nozzle.
    A soft lower boot slips under a graphite top sheet, both folded back
    onto the X-facing blanket. The centre joint carries three short clips.
    """
    body=Batch(k,w)
    trim=Batch(k,w)
    def at(x,y,z):
        return V((sx*x,-sy*y,z))
    # Endpoints meet the inner lip of boom_shield on the inboard edge.
    bottom=(at(-.087,.142,-.15),at(.098,.138,-.141),at(.133,.104,-.131))
    join=(at(-.087,.142,.006),at(.107,.147,.014),at(.133,.109,.018))
    upper=(at(-.087,.142,.157),at(.112,.131,.14),at(.133,.093,.13))
    for rim,lip,m,dep in ((bottom,join,k.fan,.012),(join,upper,k.heatcoat,.004)):
        for i in (0,1):
            pts=[rim[i],rim[i+1],lip[i+1],lip[i]]
            if sx*sy<0:pts.reverse()
            foil_quad(body,pts,m,dep,9 if i==0 else 3,8)
            trim.bar(rim[i],rim[i+1],.004,k.straw if rim is join else k.dark,6)
            if lip is upper:trim.bar(lip[i],lip[i+1],.003,k.dark,6)
        trim.bar(rim[1],lip[1],.004,k.cool,7)
    for j,f in enumerate((.123,.725,.918)):
        p=join[0].lerp(join[1],f)
        p+=Z*(.018 if j!=1 else -.021)
        for d in (-1,1):
            a=p+Z*(d*.008)+at(-.008,-.002,0)
            b=a+at(.017,.0,.0)
            trim.bar(a,b,.005,k.bright if j==2 else k.cool,6)
        trim.bar(p+at(0,-.012,0),p+at(0,.006,0),.006,k.alloy,6)
    body.emit('Quad jacket')
    trim.emit('Lap clips')


def ringed_jets(k):
    # Retain the shared 8 raised bands on the nozzle. Separate the thin
    # darker inlet, pale clamping band, cobalt alloy and warmer mouth fillet.
    sleeve=k.mat('Cobalt alloy','898684',.94,.29,noise=42,bump=.00008)
    ring=k.mat('Spun ribs','484443',.94,.364,noise=36)
    inset=k.mat('Bore','342E2B',.81,.389,noise=25)
    film=k.mat('Tempered Inconel','73647B',.89,.321,noise=29)
    dark_mouth=k.mat('Dull flare','443E41',.913,.348,noise=45,bump=.00008)
    hot=k.mat('Throat heat tint','786054',.819,.338,noise=48)
    for ob in k.parts['Jet exit'][:N_QUADS*BELLS_PER_QUAD]:
        m=k.coat(ob,sleeve)
        for mat in (ring,k.cool,hot,inset,k.bright,film,dark_mouth):m.materials.append(mat)
        for f in m.polygons:
            row=f.index//JET_SIDES
            if row>=4+4*N_BANDS:idx=4
            elif row==3+4*N_BANDS:idx=5
            elif row<3:idx=3
            else:
                i,j=divmod(row-3,4)
                # A faint violet temper goes into straw at the skirt.
                idx=(7,1,3 if i<3 else 2,(3,3,6,6,0,0,0,0)[i])[j]
            f.material_index=idx
        # Keep the turned lands smooth around each bell but break the
        # normal across the inboard edge of each raised band. The narrow
        # ring casts a dark line across the solar glint on exposed bells.
        for edge in m.edges:
            i,j=edge.vertices
            row=i//JET_SIDES
            if row==j//JET_SIDES and row in (2,3,4,8,12,16,20,24,28,32,35,36):
                edge.use_edge_sharp=True
        m.update()
        k.lathe('Throat clamp',[(.046,.021),(.05,.024),(.05,.049),(.046,.052)],k.dark,ob.parent)
        k.lathe('Spun lip',[(.0725,.219),(.0733,.22),(.0733,.222),
                           (.0727,.2224),(.0689,.2224),(.0687,.22)],k.alloy,ob.parent,JET_SIDES)


def leg_of_quad(k,w,ob,sx,sy):
    # Keep the down nozzle and its line to the deflector completely open.
    # The load goes into an offset socket under the inward end of the jacket.
    # Tuck the whole shoe inside the deck edge. Keep the cap planes of
    # the flare and the smaller tube a couple of millimetres apart.
    anchor=V((sx*1.428,sy*1.437,B.DECK_Z-.004))
    boss=w.location+V((-sx*.19,-sy*.115,-.208 if sy<0 else -.304))
    k.turn(ob,anchor,boss,.0168)
    b=Batch(k)
    d=(boss-anchor).normalized()
    b.bar(anchor-d*.002,boss.lerp(anchor,.94),.037,k.dark,12,.026)
    b.bar(anchor+d*.031,anchor+d*.054,.041,k.bright,12)
    b.bar(boss-d*.092,boss+d*.034,.032,k.dark,12,.061)
    b.bar(boss-d*.074,boss-d*.05,.039,k.alloy,14)
    # A second, lighter diagonal attaches to the underside of the cabin.
    toe=V((sx*.868,sy*.869,B.DECK_Z+.161))
    b.bar(toe,boss,.013,k.cool,9)
    b.bar(toe,toe.lerp(boss,.05),.03,k.bronze,10,.018)
    b.emit('Boom socket')


def jet_packs(k):
    k.group='RCS'
    k.rng.seed(QUAD_SEED)
    k.retire('Quad tie','Quad hood')
    for ob in k.parts['Boom']:k.coat(ob,k.nickel)
    for w,brace in zip(k.parts['RCS quad'],k.parts['Low brace']):
        sx,sy=(1 if x>0 else -1 for x in w.location[:2])
        boom_shield(k,w,sx,sy)
        quad_wrap(k,w,sx,sy)
        leg_of_quad(k,w,brace,sx,sy)
    k.rng.seed(SLEEVE_SEED)
    for w in k.parts['RCS quad']:
        sx,sy=(1 if x>0 else -1 for x in w.location[:2])
        housing_flap(k,w,sx,sy)
    ringed_jets(k)


# +X side. LOOK 20 and AS11-44-6581 show three vertical bays, diagonal
# breaks at the forward and aft corners and a small stand-proud vent.
BAY_RIBS=(-1.115,-.412,.268,1.064)
CHEST=(4.155,5.485,5.934)


def upper_side(k):
    k.group='Shoulder'
    k.rng.seed(SHOULDER_SEED)
    # Keep the sloping covers on Aldrin's (opposite) side. On Armstrong's
    # side the covers turn across the shoulder before reaching the roof.
    old=[o for o in k.parts['Side cover'] if o.data.vertices[0].co.x>0]
    for name in ('Seam strip','Cover pins'):
        for ob in k.parts[name]:
            if ob.location.x>.5 or ob.data.vertices[0].co.x>.5:
                ob.hide_render=True
                ob.hide_set(True)
    clips=Batch(k)
    top=Batch(k)
    laps=Batch(k)
    side=k.mat('Forward shoulder','A39B84',.655,.408,noise=7,bump=.00027)
    neutral=k.mat('Rear shoulder','AEA893',.59,.428,noise=5,bump=.00032)
    matte=k.mat('Shadow screen','48484E',.37,.52,noise=21,bump=.00045)
    def pressed(part,plate,mat,bow,crease,n):
        # The aprons are stiff enough to hold their line between panels
        # but the shallow diagonal laps show the pull of the fastenings.
        pts,fs=membrane(plate,bow,n,k.rng.uniform(0,tau),.004)
        a,b=plate[:2]
        normal=(b-a).cross(plate[-1]-a).normalized()
        r=0
        for t in range(n+1):
            v=t/n
            last=n-t if len(plate)==3 else n
            for j in range(last+1):
                u=j/n
                if j and t and j<last and t<n:
                    dist=min(v,1-v,u,(last-j)/n)
                    slack=.0024*cos(11*u+27*v+crease)*sin(16*u-9*v+crease)
                    slack+=.0047*exp(-((v-.21+.34*(u-.3))/.082)**2-((u-.19)/.193)**2)
                    slack-=.0031*exp(-((v-.183+.53*(u-.27))/.069)**2-((u-.26)/.211)**2)
                    pts[r]+=normal*(slack*.55*min(1.,dist*19)*exp(-dist*5))
                r+=1
        part.add(pts,fs,mat,True)
    def node(i,j):
        off=(.0,.008,-.003,.001)[i]
        x=(1.263,1.359,1.454)[j]+off
        return V((x,BAY_RIBS[i]+(.0,.011,.009)[j], CHEST[j]+.75*off))
    # The lower skins continue unseen behind the projecting propellant shield.
    for i in range(3):
        part=Batch(k)
        for j in range(2):
            p,q,r,s=(node(i,j),node(i+1,j),node(i+1,j+1),node(i,j+1))
            mat=([side,neutral,k.bay[0]],[k.bay[3],k.bay[2],side])[j][i]
            if (j==1 and i in (0,2)) or (j==0 and i==2):
                diag=s if i==0 else p
                # Roll one sheet around a diagonal backing strip.
                if i==0:
                    pressed(part,[p,q,s],side,.009,1.21,22)
                    pressed(part,[q,r,s],k.bay[1],-.012,2.16,22)
                else:
                    pressed(part,[p,q,r],mat,.009,.93+i+j,23)
                    pressed(part,[p,r,s],neutral,-.0065,.082+i-j,23)
                laps.bar(diag,q if i==0 else r,.0038,k.alloy,6,ends=False)
            else:
                pressed(part,[p,q,r,s],mat,.008 if j else -.013,3*i,22)
            # Split folded flanges extend just beyond the faces. Keep the
            # pinned ends proud enough for a hairline shadow over the next lap.
            n=(q-p).cross(s-p).normalized()
            clip_mat=k.cool if j and i!=1 else k.alloy
            clips.studs(s,r,n,5 if j else 4,clip_mat,-.012,.008)
            clips.studs(p,s,n,4 if j else 7,k.cool,-.012,.008)
            for m,b in ((s,r),(p,s)):
                if (m-b).length<.1:continue
                d=(b-m).normalized()
                t=n.cross(d)*.008
                edge=[]
                for idx in range(11):
                    u=idx/10
                    lift=(.009 if j==0 and m==s else .004)*sin(pi*u)
                    pos=m.lerp(b,u)+n*(.003+lift*(.86+.76*sin(u*pi*3.3+i)))
                    edge.extend((pos-t-n*.021,pos-t*.7,pos+t,pos+t*1.08-n*.017))
                laps.add(edge,grid(3,10),k.bright if j else k.alloy)
            if i==2:laps.bar(q,r,.0075,k.bright,8,ends=False)
        part.emit(ob=old[i])
        roof0=V((.761,BAY_RIBS[i],6.05))
        roof1=V((.761,BAY_RIBS[i+1],6.05))
        top.sheet([roof0,node(i,2),node(i+1,2),roof1],
                  (k.alloy,k.bay[0],k.bay[2])[i],.005,10)
        laps.bar(roof0,node(i,2),.006,k.cool,8)
    # A returned end, top and lower bevel close the cover. Their crease
    # directions are those seen from below, behind the near quad.
    face=Batch(k)
    for i in (0,3):
        y=-1.216 if i==0 else 1.069
        r=V((.753,y,6.052))
        q=V((1.185,y,5.477))
        p=V((1.229,y,4.154))
        dst=face if i==3 else top
        mat=matte if i==3 else k.thermal
        dst.sheet([r,node(i,2),node(i,1),q],mat,.005,11)
        dst.sheet([q,node(i,1),node(i,0),p],matte,.008,8)
        if i==0:
            dst.sheet([r,node(i,2),V((.761,BAY_RIBS[0],6.05))],k.cool,.002,6)
        else:
            # There is a small dog-eared clip at the aft upper corner.
            t=V((1.426,y,5.89))
            face.fan([t,t-X*.075,t-X*.017-Z*.067],k.alloy)
            face.bar(t-X*.021-Z*.013-Y*.017,t-X*.021-Z*.013+Y*.013,.008,k.cool,6)
        for aa,bb in ((r,node(i,2)),(q,node(i,1)),(node(i,0),node(i,1))):
            laps.bar(aa,bb,.006,k.cool,7,ends=False)
        clips.studs(r,node(i,2),Y if i else -Y,5,k.bright,.015 if i else -.015,.009)
    face.emit(ob=old[3])
    top.emit('Folded shoulder')
    laps.emit('Head rails')
    clips.emit('Cover heads')

    # A single small screened cowling with flared sides and returned lips.
    hood=Batch(k)
    v=V((1.35,.12,5.383))
    def keep(t):
        return v+V(t)
    for d in (-1,1):
        hood.fan([keep((0,.055*d,.04)),keep((.075,.044*d,-.018)),
                  keep((.072,.044*d,-.039)),keep((-.017,.055*d,-.038))],k.cool)
    hood.sheet([keep((.075,-.044,-.018)),keep((.075,.044,-.018)),
                keep((-.01,.053,.046)),keep((-.01,-.053,.046))],k.alloy,.002,4)
    hood.sheet([keep((.071,-.044,-.039)),keep((.071,.044,-.039)),
                keep((.073,.044,-.018)),keep((.073,-.044,-.018))],k.ebony,.001,3)
    hood.bar(keep((.075,.048,-.019)),keep((.075,-.048,-.019)),.003,k.bright,6)
    hood.emit('Flared vent')
    # Cranked sheet stop and stud standing off the forward bay. Its
    # cast shadow gives the scale of the shoulder in the low light.
    pad=Batch(k)
    center=node(0,0).lerp(node(0,1),.858)+Y*.446-X*.005
    for y in (-.035,.035):
        pts=[center+V((x,y,z)) for x,z in ((-.028,-.021),(.057,.027),(.069,.043),(-.009,.038))]
        pad.fan(pts,k.cool if y<0 else k.alloy)
        pad.bar(center+V((-.018,y,.016)),center+V((.018,y,.016)),.011,k.dark,8)
    tab=lambda x,y,z:center+V((x,y,z))
    pad.sheet([tab(.048,-.041,.015),tab(.053,.042,.015),
               tab(.094,.014,.082),tab(.092,-.017,.079)],k.bright,.002,5)
    pad.bar(tab(.05,-.043,.022),tab(.05,.045,.022),.009,k.cool,10)
    pad.emit('Canted catch')
    # Bent catch (above the forward diagonal) and triangular corner doublers.
    q=Batch(k)
    for i,j in ((0,1),(1,1),(2,1),(3,1),(1,2)):
        p=node(i,j)+X*.007
        d=-1 if i in (1,3) else 1
        q.fan([p-Z*.042,p+Y*(d*.042),p+Y*(d*.008)+Z*.001],k.alloy)
        q.bar(p-X*.019-Z*.011,p+X*.009-Z*.011,.008,k.dark,6)
    t=node(1,2)-Y*.135-Z*.077-X*.015
    q.fan([t,t+Y*.023,t-Y*.022-Z*.078,t-Y*.038-Z*.075],k.bright)
    pt=t-Y*.008-Z*.041
    q.bar(pt+X*.006,pt-X*.025,.007,k.alloy)
    q.emit('Edge doublers')
    # Seal the small slope at the front corner against the original cowl.
    fore=Batch(k)
    x0=V((1.274,-1.205,5.455))
    x1=V((1.237,-1.191,4.132))
    fore.fan([x0,x1,node(0,0),node(0,1)],k.carbon)
    fore.bar(x0,node(0,1),.006,k.alloy)
    fore.bar(x1,node(0,0),.006,k.cool)
    fore.emit('Front joint')


def lower_apron(k,batch,joints,pts,i):
    """The short black blankets between the tank and the four separation
    fittings. Their lower edge is turned in and laced behind the hem.
    """
    a,c,d,b=pts
    N=(c-a).cross(b-a).normalized()
    U=(b-a).normalized()
    Vup=(c-a).normalized()
    dark=k.mat('Graphite facing','292931',.13,.612,noise=11,bump=.00059)
    flat=k.mat('Black skirt','1B191C',.06,.651,noise=13,bump=.00048)
    lap=k.mat('Apron binding','484749',.54,.485,noise=17,bump=.00046)
    mat=[k.thermal,dark,flat][i]
    phase=(1.7,-.35,2.8)[i]
    # Coordinates along the lower seam and up the side of the cabin.
    # Strap positions are also used to pull the material in at each stud.
    stops=((.081,.506,.94),(.041,.34,.64,.913),(.098,.751,.947))[i]
    def at(u,v):
        loc=a.lerp(b,u).lerp(c.lerp(d,u),v)
        pull=min(1.,6*v*(1-v),7*u*(1-u))
        relax=.72*sin(8*u-4*v+phase)+.53*cos(6*v+phase)
        fold=abs(sin(11*u+6*v+1.2*sin(4*v+phase)))**.64
        lift=.008+pull*(.007*relax+.014*(fold-.65))
        # A pressed diagonal on the sunward panel.
        if not i:
            pull*=min(1.,abs(v-u)*28)
            lift=lift*min(1.,abs(v-u)*14)
        crest=0.
        for t in stops:
            crest+=exp(-((u-t)/.062)**2)
            dx=u-t-.15*v*sin(phase+3*t)
            lift-=.013*exp(-(dx/.055)**2-(v/.225)**2)
            lift+=.0052*exp(-((dx-.05)/.046)**2-(v/.36)**2)
        lift+=.0065*pull*sin(21*u+4*v+phase)*cos(3*v+phase)
        lift+=.01*(1-crest)*exp(-(v/.06)**2)
        lo=-.009*(1.-crest)*(1-v)**10
        return loc+N*max(-.004,lift)+Vup*lo
    n,m=23,21
    stock=[at(u/n,v/m) for v in range(m+1) for u in range(n+1)]
    batch.add(stock,grid(n,m,reverse=True),mat,True)
    # Return to the structure under the sloping lower cheek.
    lower=stock[:n+1]
    batch.add(lower+[p-N*.022+Vup*.007 for p in lower],grid(n,1),lap)
    for u in (0.,1.):
        rail=[at(u,v/m) for v in range(m+1)]
        batch.add(rail+[p-N*.015 for p in rail],grid(m,1),lap if u==0 else flat)
    edge=[]
    for v in range(m+1):
        p=at(.006,v/m)
        edge.extend([p-U*.014-N*.013,p-U*.012+N*.003,
                     p+U*.007+N*.008,p+U*.012-N*.003])
    joints.add(edge,grid(3,m),lap if i else k.cool)
    for j,t in enumerate(stops):
        p=at(t,.021)
        strip=[]
        # Crumpled film at the foot of each clip, with the cut end at
        # a slight skew. Some copper shows under the silver.
        for y,h in ((-.021,-.016),(-.016,.009),(.005,.012),(.022,.008),(.038,-.002)):
            p1=p+Vup*y+N*h
            strip.extend([p1-U*.018,p1+U*.012+Vup*.007+N*(.003*cos(j*3+y*55))])
        joints.add(strip,grid(1,4),k.straw if (i+j)%3 else k.cool)
        joints.bar(p-N*.017,p+N*.014,.009,k.bright,7,.007)
    for j,v in enumerate((.076,.283,.64,.894)):
        p=at(.012,v+.014*sin(j*4+i))
        hold=k.alloy if j in (1,2) else k.cool
        joints.bar(p-N*.012,p+N*.011,.008,hold,7)
        if i==0 or j==2:
            tab=[p-U*.01+Vup*.017+N*.009,p-U*.011-Vup*.015+N*.008,
                 p+U*.039-Vup*.011+N*.004,p+U*.047+Vup*.013+N*.006]
            joints.fan(tab,hold)
    if i==0:
        # Mirror the diagonal fold with a thin rolled restraint sewn
        # to the two halves. The unsupported ends are darker.
        strip=[]
        for j in range(n+1):
            p=at(j/n,j/n)
            strip.extend([p-U*.015-N*.003,p-U*.01+N*.008,
                          p+U*.009+N*.007,p+U*.014-N*.003])
        joints.add(strip,grid(3,n),lap)
        for t in (.121,.31,.726,.909):
            p=at(t,t)
            joints.bar(p-N*.015,p+N*.012,.009,k.alloy,7,.006)
        joints.bar(at(.164,.164)+N*.009,at(.247,.247)+N*.009,.007,k.bright)

def belly_screens(k):
    k.group='Waist'
    for ob in k.parts['Underbody skirt']:
        s=1 if ob.data.vertices[0].co.x>0 else -1
        pts=[v.co.copy() for v in ob.data.vertices]
        p,q,r,t=pts
        blanket=Batch(k)
        joints=Batch(k)
        # Lapped black screens fold around the pressure hull at the joint.
        uv=(0,.319,.647,1)
        for i in range(3):
            a,b=p.lerp(t,uv[i]),p.lerp(t,uv[i+1])
            c,d=q.lerp(r,uv[i]),q.lerp(r,uv[i+1])
            mat=[k.thermal,k.carbon,k.ebony][i]
            pts=[a,c,d,b]
            if s<0:pts.reverse()
            if s>0:
                lower_apron(k,blanket,joints,pts,i)
                continue
            foil_quad(blanket,pts,mat,.009,9,10)
            joints.bar(a,c,.006,k.dark if i else k.alloy)
            if i:
                joints.studs(a,c,X*s,6,k.cool,.012*s,.007)
            if i==0:
                joints.bar(a,d,.005,k.cool,n=6)
                joints.bar(a.lerp(d,.18),a.lerp(d,.26),.009,k.bright,n=6)
        blanket.emit(ob=ob)
        joints.emit('Belly trim')
    # Bind the inherited film to the ascent skirt. Keep the separation
    # bolts, interconnect, deck and descent thermal foil clear.
    b=Batch(k)
    m=k.parts['Interstage wrap'][0]
    gold=bpy.data.materials['LM_Core.Kapton 5mil'].copy()
    gold.name=k._name('Interstage film')
    for n in gold.node_tree.nodes:
        if n.type=='BUMP':n.inputs['Distance'].default_value*=.6
        if n.type=='BSDF_PRINCIPLED':n.inputs['Base Color'].default_value=S._rgba('915735')
    shell=k.coat(m,gold)
    for v in shell.vertices:
        v.co.y=1.082+.58*(v.co.y-1.071)
    shell.update()
    for x in (-.91,.398,.943):
        b.bar((x,1.099,3.395),(x,1.099,3.949),.006,k.straw)
    b.bar((-1.104,1.082,3.408),(1.115,1.082,3.408),.012,k.bronze)
    # In the narrow view beneath the near screen a pleated return runs
    # to the underside of the pressure vessel, clear of the descent deck.
    for i,(y0,y1) in enumerate(((1.06,.339),(.339,-.402),(-.402,-1.20))):
        p=V((1.107,y0,3.39))
        q=V((1.107,y1,3.39))
        lower=V((-.159,0,-.06))
        foil_quad(b,[p,q,q+lower,p+lower],gold,.017,18,6)
        for t in ((.084,.121,.8) if i==0 else (.25,.84)):
            r=p.lerp(q,t)
            b.bar(r-Z*.005,r+lower,.007,k.bronze,7)
    b.emit('Lower bindings')


def mill_finish(k):
    """One shared CC0 roughness plate for the subtle handling marks and
    variation in mill finish visible in raking light on the anodized sheets.
    """
    k.group='Finish'
    k.rng.seed(COAT_SEED)
    surface={'Anodized':1.,'Forward shoulder':1.,'Rear shoulder':1.,
             'Shoulder 5056':1.1,'Black thermal screen':.67,'Shield enamel':.62,
             'Blackened alloy':.62,'Shadow screen':.72,'Matte shield':.62,'Shield underside':.72}
    image=None
    for mat in k.mats.values():
        suffix=mat.name.split('.')[-1]
        factor=next((v for name,v in surface.items() if suffix.startswith(name)),0.)
        if not factor:continue
        nd=mat.node_tree.nodes
        lk=mat.node_tree.links.new
        pos=next(n for n in nd if n.type=='TEX_COORD')
        coat=nd.get('Principled BSDF')
        add=nd.new('ShaderNodeVectorMath')
        add.operation='ADD'
        add.inputs[1].default_value=tuple(k.rng.uniform(0,4.) for _ in range(3))
        add.location=(-1130,-370)
        lk(pos.outputs['Object'],add.inputs[0])
        tex=S._detail_map(mat,'ASCENT_Sheet',ROLL_MAP,'rough.jpg',add.outputs[0],
                          ROLL_SPAN,(-721,-370),True)
        image=tex.node.image
        # On this particular stock the plate's median is about .48.
        rough=next(n for n in nd if n.type=='MAP_RANGE')
        rough.inputs[3].default_value=mat.roughness-.076
        rough.inputs[4].default_value=mat.roughness+.076
        mix=nd.new('ShaderNodeMath')
        mix.operation='MULTIPLY_ADD'
        mix.location=(-440,-440)
        mix.inputs[1].default_value=factor*1.03
        mix.inputs[2].default_value=-factor*.5
        lk(tex,mix.inputs[0])
        total=nd.new('ShaderNodeMath')
        total.operation='ADD'
        total.location=(-176,325)
        lk(rough.outputs[0],total.inputs[0])
        lk(mix.outputs[0],total.inputs[1])
        lk(total.outputs[0],coat.inputs['Roughness'])
        shade=nd.new('ShaderNodeValToRGB')
        shade.location=(-331,624)
        for end,val,bright in zip(shade.color_ramp.elements,(.325,.642),(.86,1.13)):
            end.position=val
            end.color=tuple(c*bright for c in mat.diffuse_color[:3])+(1,)
        lk(tex,shade.inputs[0])
        lk(shade.outputs[0],coat.inputs['Base Color'])
    if image and not image.packed_file:image.pack()
    # The four broad skins and caps are a paler, less yellow substrate.
    # Metallic response is higher than on the dull side shields. These get
    # the Sun close to normal incidence and must still show the lap seams.
    cladding=[]
    for m,delta in zip(k.bay,(.377,.391,.371,.343)):
        n=m.copy()
        n.name=k._name(m.name.split('.')[-1]+' skin')
        coat=n.node_tree.nodes['Principled BSDF']
        n.metallic=m.metallic+delta
        coat.inputs['Metallic'].default_value=n.metallic
        for element in next(a for a in n.node_tree.nodes if a.type=='VALTORGB').color_ramp.elements:
            element.color[0]*=.717
            element.color[1]*=.82
            element.color[2]*=.862
        cladding.append(n)
    for o in k.parts['Aft panel']+k.parts['Aft cap']:
        o.data.materials[0]=cladding[k.bay.index(o.data.materials[0])]


def pleated_edge(batch,corners):
    """Fold the narrow aft curtain between its two long strips of tape.
    The shorter wrinkles at the outer corner run into the longer creases
    before they reach the pressed seam. Keep both hems flat on the structure.
    """
    a,b,c,d=corners
    m,w=68,10
    n=(b-a).cross(d-a).normalized()
    rng=batch.k.rng
    angle=rng.uniform(0,tau)
    vs=[]
    fs=[]
    for j in range(m+1):
        for i in range(w+1):
            edge=i in {0,w} or j in {0,m}
            u=j/m if edge else (j+rng.uniform(-.24,.24))/m
            v=i/w if edge else (i+rng.uniform(-.22,.22))/w
            p=a.lerp(b,u).lerp(d.lerp(c,u),v)
            if not edge:
                tension=min(1.,19*u*(1-u))*sin(pi*v)**.584
                # Changes of pitch where the long dart pulls up against
                # the upper tab. The two ends of the lap sit differently.
                phi=25*u+1.39*v+1.32*cos(8.5*u+angle-2.24*v)+angle
                phi+=.58*cos(18*u+angle+2.2*v)
                raised=abs(sin(phi))**.555 - .712
                fold=sin(52*u-3*v+1.8*sin(phi))
                dart=(.45-v)*abs(sin(69*u-5*v+cos(28*u)))**.5
                step=.014*raised+.0048*fold+.012*dart+rng.uniform(-.0023,.0031)
                p+=n*tension*(step+.004)
            vs.append(p)
            if j and i:
                z=len(vs)-1
                f=z-w-2,z-1,z,z-w-1
                if rng.random()<.5:f=f[1:]+f[:1]
                fs.extend((f[:3],(f[0],f[2],f[3])))
    batch.add(vs,fs,batch.k.fan,True)


def aft_edges(k):
    """The narrow crumpled vertical strips visible either side of the box.
    At the widest point each receives the inboard edge of a flared RCS web.
    """
    k.group='Aft'
    bi=k.mat('Oxidized nickel','A49F94',.842,.36,noise=30,bump=.00032)
    for s,ob in zip((-1,1),k.parts['Thermal edge']):
        foil=Batch(k)
        tape=Batch(k)
        p=[V((s*x,y,z)) for x,y,z in (
            (1.073,2.033,FLOOR+.004),(1.074,2.044,4.056),
            (1.074,2.051,4.583),(1.076,2.052,5.097),
            (1.069,2.04,5.11 if s>0 else 5.145))]
        q=[V((s*x,y,z)) for x,y,z in (
            (1.085,1.97,FLOOR+.006),(1.151,1.979,4.048),
            (1.151,1.979,4.606),(1.151,1.979,5.099),
            (1.074,1.976,5.119 if s>0 else 5.149))]
        # Inner return behind the tapered plating and over the aft rib.
        inboard0=V((s*1.069,1.089,FLOOR+.002))
        inboard1=V((s*1.079,1.088,p[-1].z))
        foil_quad(foil,[p[0],q[0],inboard0,V((s*1.049,1.072,FLOOR))],bi,.005,6,9)
        for j in range(4):
            n=18 if j in (1,2) else 5
            ribbon=[p[j],p[j+1],q[j+1],q[j]]
            if s<0:ribbon.reverse()
            if j in (1,2):
                pleated_edge(foil,ribbon)
            else:
                foil_quad(foil,ribbon,k.fan,.015,n,6)
            z0,z1=q[j].z,q[j+1].z
            r=inboard0.lerp(inboard1,(z0-FLOOR)/(inboard1.z-FLOOR))
            t=inboard0.lerp(inboard1,(z1-FLOOR)/(inboard1.z-FLOOR))
            flap=[q[j],q[j+1],t,r]
            if s<0:flap.reverse()
            foil_quad(foil,flap,k.thermal if j==0 else k.nickel,.012,n,14)
            tape.bar(p[j],p[j+1],.0053,k.straw,n=7,ends=False)
            tape.bar(q[j],q[j+1],.0056,k.bronze,n=7,ends=False)
            if j in (1,2):
                for u in (.053,.537,.968):
                    a=p[j].lerp(p[j+1],u)
                    b=q[j].lerp(q[j+1],u)
                    c=a.lerp(b,k.rng.uniform(.16,.37))
                    tape.bar(a,c,.009,k.bright if j==1 else k.cool,n=6)
                tape.studs(p[j],p[j+1],V((.411*s,.91,0)),6,k.cool,s*.008,.006)
        # Returned lip against the corner of the bay. A pulled corner keeps
        # the outermost tab slightly out of line with the other fasteners.
        base=V((s*1.04,2.011,p[-1].z))
        foil.fan([p[-1],q[-1],base],k.nickel)
        tape.bar(base,q[-1],.008,k.straw)
        foil.emit(ob=ob)
        tape.emit('Edge tensioners')
    # A narrow metal reveal on the overlapping cap ends.
    for x in (.19,-.61,.76):
        p=cap_point(x,.008)
        d=cap_point(x,.068)
        k.rod('Lap keeper',p,d,.008,k.alloy,k.A,n=7)
    # In oblique view the end of the pressure vessel and the upper bevel
    # of the equipment hold are separate overlapping panels.
    braces=Batch(k)
    clips=Batch(k)
    rear=1.074
    for s in (-1,1):
        # Gasket at the shoulder where it meets the pressure vessel.
        p=V((s*.761,rear,6.05))
        r=V((s*1.219,rear,5.466))
        v=V((s*1.231,rear,5.135))
        clips.bar(p,r,.007,k.bright)
        clips.studs(p,r,Y,6,k.alloy,.013*s,.008)
        clips.bar(r,v,.005,k.cool)
        a=V((s*1.044,rear,5.111 if s==1 else 5.15))
        c=V((s*.411,rear,5.754))
        pts=[a,r,p,c]
        # The panel edge snakes behind the equipment hump on one side.
        braces.sheet(pts[::-1] if s>0 else pts,k.thermal,.007,10)
        clips.bar(p,c,.005,k.dark,8)
        clips.bar(c,a,.006,k.cool,8)
        # Dorsal gusset over the rear boom. The angled lips are rolled down
        # rather than left as the raw edge of a polygon.
        prof=[(1.05,5.11),(.76,5.42),(.25,TOP)] if s>0 else [(1.05,5.15),(.39,TOP)]
        for j,((x,z),(xx,zz)) in enumerate(zip(prof,prof[1:])):
            p=V((s*x,1.068,z))
            q=V((s*xx,1.068,zz))
            n=V((s*(zz-z),0,x-xx)).normalized()
            for t,u in ((0,.62),(.62,.953)):
                v=p+Y*t+n*.005
                w=q+Y*t+n*.005
                pts=[v,v+Y*(u-t),w+Y*(u-t),w]
                braces.sheet(pts if s>0 else pts[::-1],k.cool if j else k.thermal,.011,11)
                clips.bar(v,w,.004,k.alloy,n=6)
                clips.bar(v,v+Y*(u-t),.004,k.straw,n=6)
                if j==0:clips.studs(v,v+Y*(u-t),n,4,k.bright,.012*s,.008)
            q0=p+Y*.954+n*.002
            q1=q+Y*.954+n*.002
            clips.bar(q0,q1,.006,k.bronze)
            clips.bar(q0,q0+Y*.021,.007,k.cool)
    # Across the back of the upper hull, above the cap. A short line of
    # sheet joins picks up glints behind the nearer dark facets.
    clips.bar((-.764,rear,6.04),(.764,rear,6.04),.009,k.alloy)
    for x in (-.375,.331):
        clips.bar((x,rear,5.581),(x,rear,6.04),.0065,k.cool)
        clips.studs((x,rear,5.59),(x,rear,6.049),Y,4,k.bright,.014,.009)
        # Folded seam backing bridges the distance to the rear bulkhead.
        for z0,z1 in ((5.588,5.803),(5.803,6.04)):
            p=V((x,rear-.001,z0))
            cross=[p-Y*.018,p,p+X*.029,p+X*.029-Y*.017]
            clips.add(cross+[v+Z*(z1-z0) for v in cross],grid(3,1),k.cool)
    braces.emit('Aft bevels')
    clips.emit('Aft bevel fasteners')


def aft_fittings(k):
    """LOOK 20. A small rectangular shade is spaced off the upper return.
    Beneath the bay two slender stays meet behind the open interstage.
    """
    k.group='Aft'
    lip=Batch(k)
    # Narrow rim at the high edge of the equipment compartment.
    # Offset on the rail to leave the outboard whip clear in projection.
    for x in (.441,.638):
        p=V((x,1.068,6.018))
        top=p+V((0,.031,.074))
        lip.bar(p,top,.010,k.cool,8)
        lip.bar(p-X*.022,p+X*.022,.017,k.bronze,10)
        lip.bar(p+Z*.020,top+Y*.04-Z*.009,.008,k.alloy,8)
    a,b,c,d=[V(v) for v in ((.41,1.07,6.092),(.68,1.07,6.097),
                             (.684,1.151,6.076),(.415,1.154,6.073))]
    lip.sheet([a,b,c,d],k.alloy,.0015,5)
    lower=[p-Z*.004 for p in (a,b,c,d)]
    lip.fan(lower[::-1],k.cool)
    lip.add([a,b,c,d]+lower,grid(4,1,wrap=True),k.dark)
    lip.bar(d,c,.006,k.bright,8)
    lip.bar(a,d,.005,k.dark,8)
    lip.bar(b,c,.005,k.cool,8)
    # The outboard flange turns up on the slant behind the near jets.
    heel=V((1.34,1.071,5.654))
    lip.bar(heel-Y*.033,heel+Y*.036,.021,k.dark,8,.015)
    p=heel+V((.011,.027,-.02))
    lip.sheet([p-X*.031,p+X*.031,p+V((.053,.052,.066)),p+V((-.024,.053,.084))],
              k.alloy,.003,5)
    lip.bar(p+V((.053,.052,.066)),p+V((-.024,.053,.084)),.004,k.bright,8)
    lip.emit('Upper shade')
    # Tension wires terminate at a common three-way ferrule.
    wires=Batch(k)
    cleat=V((-.95,1.545,3.714))
    wires.bar(cleat-Y*.018,cleat+Y*.014,.012,k.bronze,8)
    for i,p in enumerate((V((-.842,1.062,3.52)),V((-1.047,1.934,3.951)),
                          V((.017,1.666,3.951)))):
        v=(cleat-p).normalized()
        wires.bar(p-v*.009,p+v*.031,.017,k.dark,9,.012)
        wires.bar(p+v*.026,p+v*.045,.011,k.alloy,7,.007)
        wires.bar(p+v*.041,cleat,.0041,k.cool if i!=1 else k.bronze,7)
    wires.emit('Underbay ties')

def docking_hardware(k):
    """Keep the central tunnel sealed. Seat the target on its shoulder stays."""
    k.group='Dock'
    a=k.A
    target=k.parts['Docking target'][0]
    # The asymmetric shoulder now rises under this plate. Raise the target
    # to its brackets without changing its aim or the 6.44 m mating lip.
    target.location.z+=TARGET_LIFT
    bearing=Batch(k,a)
    for ob in k.parts['Target truss']:
        cap,end=(v+target.location for v in ends(ob))
        foot=end-Z*TARGET_LIFT
        # Keep the support feet within their bulkhead and seat each stay at
        # both ends. The outer two also have a visible through-skin sleeve.
        cap+=Z*.014
        k.turn(ob,cap-target.location,foot-target.location)
        d=(cap-foot).normalized()
        bearing.bar(cap-d*.039,cap,.029,k.dark,12,.041)
        bearing.bar(cap-Z*.018,cap+Z*.003,.038,k.cool,14)
        if cap.x>1.39:
            t=(cap.x-1.426)/(cap.x-foot.x)
        else:t=(cap.z-5.982)/(cap.z-foot.z)
        pt=cap.lerp(foot,t)
        bearing.bar(pt-d*.046,pt+d*.014,.041,k.dark,12,.035)
        bearing.bar(pt+d*.013,pt+d*.028,.036,k.bright,14,.026)
        bearing.bar(pt+d*.032,pt+d*.05,.019,k.bronze,10)
    # Thin concentric backing ribs, and isolated brighter clips under the disk.
    k.lathe('Target lip',[(.25,-.015),(.262,-.008),(.268,-.006),(.269,-.002)],
            k.thermal,target,48)
    k.lathe('Back rib',[(.134,-.006),(.139,-.022),(.147,-.022),(.154,-.006)],
            k.dark,target,36)
    for j in range(8):
        d=V((cos(j*pi/4),sin(j*pi/4),0))
        p=target.location
        bearing.bar(p+d*.131-Z*.015,p+d*.254-Z*.011,.0058,k.bronze,7,ends=False)
        bearing.bar(p+d*.243-Z*.018,p+d*.243,.009,k.bright,6)
    bearing.emit('Target bearing')
    # The central cone ends just above an existing sunken closure.
    k.lathe('Capture seat',[(.075,6.045),(.084,6.046),(.093,6.048),(.092,6.054)],
            k.ebony,a,48)
    for j in range(6):
        phi=tau*(j+.25)/6
        d=V((cos(phi),sin(phi),0))
        k.box('Coupling cover',d*.487+Z*6.276,(.028,.087,.116),k.cool,a,
              (0,0,phi),bevel=.004)


def closed_hatch(k):
    """Re-seat the existing outer hardware on its thin seal and brow.
    No glass, new legends, emitters or changes to the inner hatch or panels.
    """
    k.group='Hatch'
    parts=Batch(k)
    for ob in k.parts['Hatch seal']:
        if abs(ob.location.y)<.01:
            ob.location.y=.006
    for ob in k.parts['Instruction strip']:
        ob.location.y+=.0009
    # Attach the original dark fasteners to the slightly sloped front plate.
    # The recessed tracking light remains untouched and off.
    for ob in k.parts['Beacon pin']:
        y=-2.12-(4.974-5)*.05
        ob.location.y=y-.018
    for ob in k.parts['Trim']:
        p=ob.location
        r=max(t.co.x for t in ob.data.vertices)
        parts.bar(p+Y*.009,p+Y*.026,.91*r,k.dark,24,1.07*r)
    for ob in k.parts['Hatch screws']:
        ob.location.y=-.012
    for ob in k.parts['Handhold']:
        for end in ends(ob):
            z=end.z
            y=-2.08-(z-4.56)*.046
            step=V((end.x*.841,y+.002,z))
            parts.bar(end-Z*.003,step,.014,k.bronze,n=10)
            parts.bar(step-Y*.018,step+Y*.009,.021,k.straw,n=12)
    parts.emit('Retainer')


def forebody(k):
    """Close the shoulders around the shared interior insert.

    The prefab rectangular head liner, knee boxes and floor overhang the
    backs of the flight shields. Turn these *same* shields at their edges.
    Preserve the entire original triangular glazing outline and its surrounds.
    There is no new shell in the glass and nothing parented to the cabin.
    """
    k.group='Forward'
    k.rng.seed(FORE_SEED)
    for i,s in enumerate((1,-1)):
        def p(x,y,z):
            return V((x*s,y,z))
        def fit(part,coords,mat,bow=.0026,n=7):
            part.sheet(coords if s>0 else coords[::-1],mat,bow,n)
        inside=[v.co.copy() for v in k.parts['Side shield'][i].data.vertices]
        U,T,r,_,brow=[v.co.copy() for v in k.parts['Upper arc'][i].data.vertices]
        bottom,W,_,step=inside
        q=p(1.085,-1.28,5.818)
        shoulder=p(1.23,-1.16,4.09)
        alloy=k.bay[3] if s>0 else k.bay[1]
        mask=alloy if s>0 else k.carbon
        folds=Batch(k)
        tabs=Batch(k)

        # A folded overhang returns to the upper rail of the window.
        e=p(.797,-2.158,5.715)
        f=p(1.114,-2.156,5.704)
        g=p(1.181,-2.063,5.735)
        h=p(1.25,-1.554,5.777)
        m=p(.85,-2.138,5.348)
        l=p(1.113,-2.151,5.495)
        j=p(1.178,-2.059,5.492)
        u=p(1.201,-1.773,5.394)
        shield=Batch(k)
        fit(shield,[U,m,e,brow],k.bay[1])
        fit(shield,[m,l,f,e],alloy)
        fit(shield,[l,j,g,f],k.alloy)
        fit(shield,[U,T,m],k.carbon)
        fit(shield,[m,T,l],k.thermal)
        fit(shield,[l,T,j],k.carbon)
        fit(shield,[j,T,u],k.heatcoat)
        fit(shield,[j,u,h,g],k.cool)
        fit(shield,[u,T,h],k.thermal)
        fit(shield,[T,r,h],k.heatcoat)
        fit(shield,[r,q,h],alloy)
        shield.emit(ob=k.parts['Upper arc'][i])
        cap=Batch(k)
        fore=p(0,-2.13,5.685)
        spine=p(0,-1.19,6.04)
        edge=p(.758,-1.207,6.04)
        fit(cap,[fore,brow,edge,spine],k.alloy)
        fit(cap,[brow,e,q,edge],k.bay[0])
        fit(cap,[e,f,h,q],alloy)
        fit(cap,[f,g,h],k.cool)
        cap.emit(ob=k.parts['Canopy'][i])
        for pa,pb in ((U,m),(m,l),(l,j),(j,u),(u,T),(h,g),(g,f),(f,e),(e,brow),(h,q)):
            folds.bar(pa,pb,.007,k.alloy if pa!=U else k.bright,n=8)
        tabs.studs(m,l,-Y,4,k.cool,.014*s,.008)
        tabs.studs(j,u,X*s,5,k.bright,.014*s,.009)
        tabs.studs(f,g,(g-f).cross(f-l)*s,2,k.bright,-.013*s,.009)
        top_studs=Batch(k)
        top_studs.studs(e,q,Z,8,k.cool,.01*s,.008)
        top_studs.emit(ob=k.parts['Face tabs'][i*4+3])
        # Small doubled triangular return on the forward side. It shadows
        # the end of the near cowl when the Sun is nearly tangent to it.
        base=j.lerp(g,.41)
        tabs.fan([base,p(1.235,-1.973,5.626),p(1.22,-1.89,5.568)],k.bright)
        tabs.fan([base,p(1.22,-1.89,5.568),p(1.186,-1.927,5.526)],k.dark)

        # Turn the lower cheek forward of the knee box, clear of the
        # instrument consoles and the lower field in the LMP window.
        f0=p(.489,-2.024,4.617)
        f1=p(.936,-2.025,4.617)
        f2=p(1.16,-1.811,4.555)
        m0=p(.499,-2.026,4.049)
        m1=p(.946,-2.031,4.049)
        m2=p(1.167,-1.803,4.091)
        p0=p(.505,-1.949,3.475)
        p1=p(.942,-1.953,3.475)
        p2=p(1.12,-1.881,3.473)
        # The hip turns under the floor and laps onto the belly screen.
        base0=p(0,-1.734,3.455)
        # Clear the inclined deflector brace while enclosing the liner.
        heel=p(1.101,-1.196,3.416)
        base1=p(0,-1.196,3.407)
        shield=Batch(k)
        fit(shield,[p0,p1,m1,m0],mask)
        fit(shield,[m0,m1,f1,f0],mask)
        fit(shield,[f0,f1,W,bottom],k.carbon)
        fit(shield,[bottom,step,p0,f0],k.heatcoat)
        fit(shield,[p1,p2,m2,m1],mask)
        fit(shield,[m1,m2,f2,f1],mask)
        fit(shield,[f1,f2,W],k.carbon)
        shield.emit(ob=k.parts['Side shield'][i])
        cheek=Batch(k)
        fit(cheek,[W,f2,u,T],k.heatcoat)
        fit(cheek,[f2,m2,shoulder,W],k.carbon)
        lateral=p(1.273,-1.16,5.505)
        fit(cheek,[W,shoulder,lateral,T],k.heatcoat)
        cheek.emit(ob=k.parts['Cheek'][3*i])
        rim=Batch(k)
        fit(rim,[q,r,lateral,edge],alloy)
        rim.emit(ob=k.parts['Cheek'][3*i+2])
        lower=Batch(k)
        fit(lower,[p2,heel,shoulder,m2],k.thermal)
        lower.emit(ob=k.parts['Cheek'][3*i+1])
        chin=Batch(k)
        j0=p(.505,-1.734,3.455)
        j1=p(.505,-1.196,3.416)
        fit(chin,[p0,p1,heel,j1],k.carbon)
        fit(chin,[p1,p2,heel],k.thermal)
        fit(chin,[j0,step,p0],k.thermal)
        chin.emit(ob=k.parts['Chin'][i])
        # Three folded strips through the narrow gap immediately under
        # the hatch. Keep the whole forward porch and the two rails clear.
        foundation=Batch(k)
        fit(foundation,[base0,base1,j1,j0],k.carbon)
        fit(foundation,[base0,j0,p(.491,-1.874,3.467),p(0,-1.874,3.467)],k.bronze)
        foundation.emit(ob=k.parts['Hatch base'][i])
        for pa,pb in ((f0,f1),(f1,f2),(p1,m1),(m1,f1),(m2,m1),(m2,f2),(f2,u)):
            folds.bar(pa,pb,.006,k.dark if pa==f2 else k.alloy,n=7)
        # Refit the existing shield seam and its capped port.
        k.turn(k.parts['Face seam'][i],m0,m1,.005)
        stud=Batch(k)
        stud.studs(m0,m1,-Y,7,k.cool,.011*s,.009)
        stud.emit(ob=k.parts['Face tabs'][i*4])
        k.parts['Shield fitting'][i].location.y=-2.011
        k.parts['Shield cap'][i].location.y=-2.06
        rail=k.parts['Lower rail'][i]
        rail.data=rail.data.copy()
        rail.data.name=k._name('Lower rail')
        for point,new in zip(rail.data.splines[0].points,(p0,p1,p2)):
            point.co=(*new,1.)
        folds.bar(p2,heel,.011,k.cool,n=9)
        folds.bar(p2,m2,.009,k.cool,n=9)
        # Fasteners and a couple of high-angle edges, no adjustment to the panes.
        tabs.studs(p1,p2,-Y,4,k.cool,r=.009)
        tabs.studs(f2,u,(W-f2).cross(u-f2)*s,7,k.cool,-.014*s,.008)
        folds.emit('Cowl lips')
        tabs.emit('Cowl clips')


def build():
    k=Kit()
    finish_metals(k)
    aft_skins(k)
    amber_oval(k)
    louvers(k)
    connector(k)
    radar_mount(k)
    shrouds(k)
    jet_packs(k)
    upper_side(k)
    belly_screens(k)
    aft_edges(k)
    aft_fittings(k)
    in_flight_aerials(k)
    reflectors(k)
    docking_hardware(k)
    closed_hatch(k)
    forebody(k)
    mill_finish(k)
    assert k.feet==N_FEET and k.tabs==N_TABS
