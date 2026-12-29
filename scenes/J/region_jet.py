"""J • F-WTSS on its wheels at Fort-Lamy.

The airframe is base.parked(). The fittings below belong to our own parked
copy. All distances are in metres in its local coordinates, nose to tail.
No frame dependency. Both cameras see the port (negative y) side.

For a different look, tune gloss in lifting_surfaces() and the material
wiring at the bottom of region_jet_skin.py. The latter also holds the
wear artwork calculated on the developed airframe. The silhouettes and
attachments depend on the supplied version of shared.py.
"""
from math import cos, sin, pi, tau, radians, sqrt, exp
from bisect import bisect_left
import random
import numpy as np
import bpy
from mathutils import Vector, Matrix
import base
import shared

PREFIX = base.JET_PREFIX
FACE_BUDGET = 620000
SEED = 19730630
SIDES = (-1, 1)
LEGS = ('N','P','S')
# Dust picked up by the ten individual wheels. Less at the front than
# on the braking wheels. One clean replacement on the port rear axle.
DEPOSIT = {'N.P':.53, 'N.S':.66,
           'P.F.O':.93, 'P.F.I':.84, 'P.A.O':.41, 'P.A.I':.72,
           'S.F.O':.67, 'S.F.I':.78, 'S.A.O':.81, 'S.A.I':.91}
PORTS = ('QMC','IR','IAP','LANL')
TAPS = ((4.809,.635),(3.41,1.402))
VALVE_COVERS = (9.81,9.907)
GRILLE_VANES = 6
SLIDE_FASTENERS = 19
ARM_SAMPLES = 32
KEEL_STRIPS = 6
HAZIER_ACRYLIC = (5,18,31)
# Shared prototype has one overwing escape hatch to port, two to starboard.
EXIT_FRAMES = ((-1,29,''),(1,29,'.001'),(1,36,'.002'))
# Short return marks flanking the first blank and a second pair near the
# wing root in look_nose_low. Locations estimated from the window pitch.
TURNLOCKS = ((0,.746,-1),(0,-.310,1),(9,-.183,1))
DOOR_MOUNTS = (-1.14,.69)
# Boundaries of removable leading sections, skin joints and elevons on 001.
LE_PANELS = (1.75,2.065,2.38,2.69,3.,3.32,3.64,3.98,4.35,4.77,
             5.23,5.71,6.21,6.74,7.30,7.88,8.49,9.08,9.68,10.28,10.88,
             11.41,11.87,12.27,12.60)
SKIN_X = (27.50,31.73,35.90,40.05,43.28,shared._WING_HINGE)
SKIN_Y = (2.48,3.95,7.95,8.04,10.75,11.72)
# x, z and dimensions of the three covers. Use the latch seats on 001.
COVERS = ((9.57,-.94,.396,.155), (10.70,-.863,.340,.146), (11.47,-.972,.328,.143))
GLASS = {
    'Windscreen': ((5.63,.040),(6.38,.033),(6.415,.684),(5.73,1.034)),
    'SlidingLight': ((6.542,.731),(7.132,.748),(7.05,1.126),(6.294,1.141)),
    'AftLight': ((7.274,.754),(7.54,.776),(7.93,1.095),(7.184,1.124)),
}
PIVOT = Vector((shared.NOSE_JOINT,0,-1.30))
BOW = Matrix.Rotation(-radians(base.NOSE_DOWN),3,'Y')


def get(tag):
    return bpy.data.objects[PREFIX+'.'+tag]


def shader(mat):
    return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def polar(x,a,d=0.,nose=False):
    """Station angle from top, + towards starboard. d is outward reveal."""
    w,k,t = shared._hermite(shared._LOW,x)
    p = Vector((x,(w+d)*sin(a), (t+k)/2+((t-k)/2+d)*cos(a)))
    return PIVOT + BOW @ (p-PIVOT) if nose else p


def side(x,z,s=-1,d=0.):
    w,k,t = shared._hermite(shared._LOW,x)
    return Vector((x,s*(d+w*sqrt(max(0.,1.-((2*z-k-t)/(t-k))**2))),z))


def axis(x):
    return PIVOT + BOW @ (Vector((x,0,-.911))-PIVOT)


def outside(fn,u,v):
    p = fn(u,v,0)
    n = (fn(u+.001,v,0)-p).cross(fn(u,v+.001,0)-p).normalized()
    return n if n.dot(fn(u,v,.01)-p)>0 else -n


class Parts(shared._Build):
    """Share the parked finishes and mesh helpers without a second root."""
    def __init__(self,root):
        self.prefix,self.root,self.lights = PREFIX,root,False
        self.materials = {m.name[len(PREFIX)+1:]:m for m in bpy.data.materials
                          if m.name.startswith(PREFIX+'.')}

    def finish(self,key,source,tint=None,rough=None,metal=None):
        if key in self.materials:
            return self.materials[key]
        mat = self.mat(source).copy()
        mat.name = PREFIX+'.'+key
        p = shader(mat)
        if tint:
            mat.diffuse_color = shared._linear(tint)
            p.inputs['Base Color'].default_value = mat.diffuse_color
        if metal is not None:
            p.inputs['Metallic'].default_value = metal
        if rough is not None:
            r = p.inputs['Roughness']
            if r.is_linked:
                m = r.links[0].from_node
                m.inputs['To Min'].default_value = rough-.072
                m.inputs['To Max'].default_value = rough+.072
            else:
                r.default_value = rough
        self.materials[key] = mat
        return mat

    def roll(self,name,fn,rings,mat):
        # Nested perimeters in a local chart. A dished seat is smoother than
        # a flat face spanning the curvature of the pressure shell.
        verts,faces,ids = [],[],[]
        start = None
        for j,(w,h,r,d) in enumerate(rings):
            pts = shared._perimeter(0,0,w,h,r,10)
            a = len(verts)
            verts.extend(fn(u,v,d) for u,v in pts)
            if start is not None:
                for i in range(len(pts)):
                    k=(i+1)%len(pts)
                    faces.append((start+i,start+k,a+k,a+i))
                    ids.append(j-1)
            start = a
        # Close the bowl. The grille in particular must never see enamel
        # through the very last ring between two louvers.
        faces.append(tuple(range(start,len(verts))))
        ids.append(len(mat)-1)
        ob = self.mesh(name,verts,faces,mat[0],True)
        for key in mat[1:]:
            ob.data.materials.append(self.mat(key))
        ob.data.polygons.foreach_set('material_index',ids)
        return ob

    def ferrule(self,tag,p,n,profile):
        # radial sections and two dark seals for a threaded fitting
        for (a,r,_),(b,t,m) in zip(profile,profile[1:]):
            self.rod(tag, p+a*n,p+b*n,r,m,20,t)


# Deck glass, wipers and forward fittings

def glass(s,u,v,d=0.,key='Windscreen'):
    """The original screen chart, also used to place the shoes and seals."""
    a,b,c,e = GLASS[key]
    x = (1-v)*((1-u)*a[0]+u*b[0])+v*((1-u)*e[0]+u*c[0])
    if key=='Windscreen':
        t = (1-v)*((1-u)*a[1]+u*b[1])+v*((1-u)*e[1]+u*c[1])
        return polar(x,s*t,d)
    lower = .196+.020*(x-6.294)
    top = .545+.072*(x-6.294)
    return side(x,lower+(top-lower)*(1-v),s,d)


def blade(t):
    return .117+.786*t, .852-.022*t+.016*sin(pi*t)


def wipers(b):
    """Two folded low on the bare front triplex. Spindles on the outboard sill."""
    b.finish('Parker','steel','#434348',.36,.68)
    b.finish('Spring','steel','#A5A49E',.266,.71)
    b.finish('Wiper.enamel','steel','#66686A',.268,.42)
    for s in SIDES:
        def at(u,v,h):
            return glass(s,u,v,.007+h)
        def shoe(t,h=0.):
            u,v=blade(t)
            return at(u,v,h)
        p=at(.984,.954,0)
        n=outside(at,.984,.954)
        b.ferrule('Wiper.post',p,n,((-.012,.034,None),(.012,.033,'gasket'),
                   (.019,.026,'alloy'),(.045,.017,'Parker'),(.055,.016,'steel')))
        b.rod('Wiper.nut',p+.053*n,p+.064*n,.013,'alloy',6)
        # Pressed metal twin bows, the neck and a foot at either end.
        b.line('Wiper.blade',[shoe(i/ARM_SAMPLES,.006) for i in range(ARM_SAMPLES+1)],.0095,'rubber')
        b.line('Wiper.spline',[shoe(i/ARM_SAMPLES,.015) for i in range(ARM_SAMPLES+1)],.0048,'Spring')
        for t in (.23,.77):
            b.line('Wiper.yoke',[shoe(t+q,.016+.018*(1-(q/.19)**2)) for q in
                                  (-.19,-.16,-.117,-.072,0,.072,.117,.16,.19)],.0058,'Parker')
            b.rod('Wiper.link',shoe(t,.028),shoe(t,.043),.009,'steel')
        b.line('Wiper.bridge',[shoe(t,.038+.015*sin(i*pi/8)) for i,t in
                              enumerate(np.linspace(.23,.77,9))],.008,'Parker')
        # A pressed channel folds over the return spring. Twin narrow
        # bevels have lost the dark paint where the arm is lifted by hand.
        poses=((.984,.954,.040,.026),(.937,.921,.047,.023),
               (.91,.902,.049,.021),(.864,.883,.053,.020),
               (.774,.865,.057,.017),(.62,.857,.060,.013),
               (*blade(.48),.059,.014))
        section=((-1.,-.55),(-.984,.436),(-.867,.758),(-.618,.937),
                 (.651,.937),(.884,.736),(.994,.417),(1.,-.55),
                 (.827,-.55),(.767,.448),(-.764,.448),(-.815,-.55))
        verts,faces=[],[]
        centres=[at(u,v,d) for u,v,d,r in poses]
        k=len(section)
        for i,(u,v,d,r) in enumerate(poses):
            along=(centres[min(i+1,len(poses)-1)]-centres[max(0,i-1)]).normalized()
            across=outside(at,u,v).cross(along).normalized()
            if i==2:
                pivot_axis=across
            normal=along.cross(across)
            verts.extend(centres[i]+across*(r*a)+normal*(.013*h) for a,h in section)
            if i:
                for j in range(k):
                    m=i*k+j
                    t=i*k+(j+1)%k
                    faces.append((m-k,m,t,t-k))
        faces.extend((tuple(range(k)),tuple(range(len(verts)-1,len(verts)-k-1,-1))))
        arm=b.mesh('Wiper.arm',verts,faces,'Wiper.enamel')
        arm.data.materials.append(b.mat('Spring'))
        arm.data.materials.append(b.mat('Parker'))
        for f in arm.data.polygons[:-2]:
            if f.index%k in (2,4) and f.index>=k*2:
                f.material_index=1
            elif f.index%k>=7:
                f.material_index=2
        b.rod('Wiper.hinge',centres[2]-.028*pivot_axis,centres[2]+.028*pivot_axis,
              .0105,'Spring',12)
        b.rod('Wiper.hub',shoe(.48,.034),shoe(.48,.074),.018,'Spring',16,.014)
        b.rod('Wiper.rivet',shoe(.48,.071),shoe(.48,.077),.010,'alloy',10,.009)


def access_covers(b):
    """Recessed dark pockets around the three existing handles on the port cheek."""
    b.finish('Pocket','well','#85817B',.445,.11)
    b.finish('Pocket.clean','well','#9A9690',.381,.17)
    b.finish('Fastener','steel','#777776',.40)
    b.finish('Service.lip','alloy','#D3CDC3',.291,.49)
    b.finish('Service.pin','steel','#BCBDBB',.286,.46)
    b.finish('Service.burnished','alloy','#DAD7CF',.239,.62)
    heads=[]
    for j,(x,z,w,h) in enumerate(COVERS):
        # Retain the original curve as a guide, replaced optically by the dished lip.
        latch=get('Latch.%03d'%(j+1))
        latch.hide_render=True
        latch.hide_viewport=True
        tab=get('Latch.tab.%03d'%(j+1))
        tab.data.materials[0]=b.mat('Service.pin')
        tab.location.y+=.004
        def fn(u,v,d):
            return side(x+u,z+v,-1,d)
        pocket='Pocket.clean' if j==1 else 'Pocket'
        cup=b.roll('Service.cup',fn,
           ((w,h,h*.48,.0007), (w-.009,h-.009,h*.45,.0042),
            (w-.024,h-.024,(h-.024)*.49,.0105), (w-.035,h-.035,(h-.035)*.49,.0098),
            (w*.69,h*.53,h*.24,.0033),(w*.26,.025,.012,.0028),(.001,.001,.0004,.0028)),
           ('seam','Service.lip','Fastener',pocket,pocket,pocket))
        # Polish follows the lower lip where the tool sits. A larger
        # contact area keeps the aft socket comparatively free of grime.
        cup.data.materials.append(b.mat('Service.burnished'))
        for f in cup.data.polygons:
            if f.material_index in (2,3):
                dx=f.center.x-x
                if f.center.z-z<-.028 and abs(dx-(.032,-.025,-.016)[j])<(.086,.059,.122)[j]:
                    f.material_index=len(cup.data.materials)-1
        # Narrow collars where the ends of each pull bear against the stops.
        for sign in SIDES:
            b.rod('Service.collar',fn(sign*.055,0,.015),fn(sign*.077,0,.015),
                  .0205,'Service.burnished' if j!=1 else 'Fastener',16,.018)
        for r in (-1,1):
            u=r*(w*.5-.039)
            heads.append((fn(u,0,.0087),outside(fn,u,0),.0096))
            b.rod('Service.stop',fn(r*.068,-.021,.009),fn(r*.068,.021,.009),
                  .009,'Fastener',10)
    shared._flush_heads(b,'Service.cup',heads,'alloy')


def entry(b):
    """Escutcheon, lift tab and the ends of the two hinge straps."""
    b.finish('Nickel','alloy','#A9A69F',.37)
    b.finish('Nickel.handled','alloy','#C1C3BE',.226,.63)
    b.finish('Hinge','white','#D7D7CF',.335)
    # Keep the heavy outer seal of the forward door distinct from the
    # finer starboard line and the polished edge inside it.
    get('Entry').data.bevel_depth=.0107
    get('Entry.lip').data.bevel_depth=.0039
    get('Entry.lip').data.materials[0]=b.mat('Nickel')
    get('Entry.handle').data.materials[0]=b.mat('Nickel.handled')
    for suffix,col in (('','#AC393F'),('.001','#9F2733')):
        get('Entry.tab'+suffix).data.materials[0]=b.finish('Entry.red'+suffix,'red',col,.395,.034)
    def boss(u,v,d):
        return side(11.502+u,.219+v,-1,d)
    b.roll('Entry.socket',boss,
        ((.32,.173,.081,.0013),(.309,.162,.08,.0033),(.294,.147,.072,.0042),
         (.274,.128,.062,.0021),(.16,.062,.026,.0018),(.014,.013,.005,.002)),
        ('seam','Nickel','gasket','Hinge','Hinge'))
    b.rod('Entry.button',side(11.451,.234,-1,.029),side(11.451,.234,-1,.038),
          .034,'Nickel.handled',20,.031)
    b.rod('Entry.pull',side(11.57,.195,-1,.025),side(11.615,.182,-1,.022),
          .022,'Nickel.handled',20,.016)
    screws=[]
    for z in (-.322,.784):
        def hinge(u,v,d):
            return side(11.976+u,z+v,-1,d)
        b.roll('Entry.knuckle',hinge,
            ((.124,.082,.016,.002),(.116,.077,.011,.003),(.097,.067,.008,.006),
             (.027,.016,.004,.009),(.001,.001,.0004,.009)),
            ('seam','Hinge','Hinge','Hinge'))
        b.rod('Entry.pin',hinge(0,-.036,.019),hinge(0,.036,.019),
                  .011,'steel',16)
        for t in (-1,1):
            b.rod('Entry.bearing',hinge(0,t*.019,.014),hinge(0,t*.039,.014),
                  .016,'Hinge',16,.014)
        for u in (-.038,.038):
            screws.append((hinge(u,0,.007),outside(hinge,u,0),.0068))
    for u in (-.111,.107):
        screws.append((boss(u,.034,.004),outside(boss,u,.034),.0078))
    shared._flush_heads(b,'Entry',screws,'steel')


def probe(b):
    b.finish('Probe.root','steel','#8F908F',.44,.71)
    get('Probe').data.materials[0] = b.mat('Probe.root')
    for x,l,a,r,m in ((.054,.033,.029,.023,'Probe.root'),(.021,.014,.025,.025,'steel'),
                      (-.067,.013,.018,.018,'chrome'),(-.515,.028,.013,.015,'steel'),
                      (-.553,.036,.017,.0165,'alloy'),(-.646,.019,.014,.011,'chrome')):
        b.rod('Probe.ferrule',axis(x),axis(x-l),a,m,22,r)
    # Radome pressure pickups, two on each side. No remove-before-flight tabs.
    for s in SIDES:
        for x,t in TAPS:
            p=polar(x,s*t,0,True)
            n=outside(lambda x,a,d:polar(x,a,d,True),x,s*t)
            b.ferrule('Tap.seat',p,n,((-.004,.052,None),(.003,.051,'seam'),
                       (.0045,.040,'Probe.root'),(.006,.025,'steel')))
            b.rod('Tap.bore',p+.020*n,p+.020*n+BOW@Vector((-.074,0,-.002)),
                  .011,'steel',14,.007)
    # A short drain, reconstructed from the two period port views.
    p=polar(3.72,-pi+.046,0,True)
    n=BOW@Vector((0,0,-1))
    b.ferrule('Drain',p,n,((-.005,.032,None),(.007,.026,'seam'),
                           (.012,.016,'steel'),(.087,.009,'alloy')))


# Material utilities

def node(t,kind,x,y,**opts):
    ob=t.nodes.new('ShaderNode'+kind)
    ob.location=(x,y)
    for key,value in opts.items():
        setattr(ob,key,value)
    return ob


def range_node(tree,f,x,y,in0,in1,out0,out1):
    q=node(tree,'MapRange',x,y)
    tree.links.new(f,q.inputs[0])
    for i,value in enumerate((in0,in1,out0,out1),1):
        q.inputs[i].default_value=value
    return q.outputs[0]


def wear_mix(mat,mask,dust,rough,coat=None):
    """Only physical paint and roughness changes. The sky makes all the reflections."""
    p=shader(mat)
    t=mat.node_tree
    C=node(t,'MixRGB',-245,520)
    C.inputs[1].default_value=p.inputs['Base Color'].default_value
    C.inputs[2].default_value=shared._linear(dust)
    t.links.new(mask,C.inputs[0])
    t.links.new(C.outputs[0],p.inputs['Base Color'])
    for i,(socket,stop) in enumerate((('Roughness',rough),('Coat Roughness',coat))):
        if stop is None:
            continue
        r=p.inputs[socket]
        m=node(t,'MapRange',-240,200-i*300)
        m.inputs[3].default_value=r.default_value
        if r.links:
            t.links.new(r.links[0].from_socket,m.inputs[3])
        m.inputs[4].default_value=stop
        t.links.new(mask,m.inputs[0])
        t.links.new(m.outputs[0],r)


def paint_attr(ob,key,values):
    a=ob.data.attributes.new(key,'FLOAT','POINT')
    a.data.foreach_set('value',np.asarray(values,dtype=np.float32))


def glass_finish(b):
    """Uneven residue outside the swept arcs and dead black neoprene at the edges."""
    triplex=b.finish('Triplex','glass','#243443',.068,.12)
    p=shader(triplex)
    p.inputs['Coat Roughness'].default_value=.048
    p.inputs['Coat Weight'].default_value=.67
    t=triplex.node_tree
    mask=node(t,'Attribute',-885,385,attribute_name='JET_Dust').outputs['Fac']
    wear_mix(triplex,mask,'#979183',.354,.241)
    for si,s in enumerate(SIDES):
        suffix='' if s<0 else '.001'
        for key in GLASS:
            ob=get(key+suffix)
            ob.data.materials[0]=triplex
            film,normals,edge_depth=[],[],[]
            mean=sum((v.normal for v in ob.data.vertices),Vector()).normalized()
            for i,v in enumerate(ob.data.vertices):
                u,q=(i%19)/18,(i//19)/24
                border=max(0,1.-min(q,u,1-q,1-u)*7)**2
                # v.normal already includes shared's flattening. Start with
                # the actual tangent of the shell before setting the glass.
                geom=outside(lambda a,c,d:glass(s,a,c,.007+d,key),u,q)
                if key=='Windscreen':
                    # Use actual distance to drive spindle, sweeping in a fan.
                    r=(v.co-glass(s,.984,.954,.007)).length
                    radial=sin(58*r+.7*si)*.4+cos(31*r)*.37+sin(73*r+si)*.18
                    edge=.703+.006*sin(14*q+si)
                    unswept=max(0,min(1,(r-edge)*24,(1-u)*20))
                    halfmoon=max(0,1-abs(r-edge)*47)
                    lower=max(0,min(1,(q-.84+u*.03)*21))
                    film.append(.017+.018*radial+.14*border+
                           (.32+.11*radial)*max(unswept,lower)+.21*halfmoon)
                    roll=.31+.23*border
                else:
                    film.append(.004+.014*(key=='AftLight')+.013*q**4+.093*border+
                           .005*sin(28*u+si)*sin(26*q))
                    roll=.395+.28*border
                    # Recessed dark inner seal behind the transparent outer
                    # ply. Its reveal is narrower on the sliding pane.
                    # The thicker aft laminate has a deeper reveal. Account
                    # for the rake of the side bar at the narrow end.
                    width=(.27+.48*q) if key=='AftLight' else (.59+.16*q)
                    edge_depth.append(min(1.,width*19*(1-u),width*30*u,6*q,10*(1-q)))
                # Each nearly flat pane is seated at its own incidence.
                n=mean.lerp(geom,roll)
                if key=='Windscreen':
                    n.z+=.025*sin(pi*u)*sin(pi*q)
                    n.x+=.012*sin(tau*u-.63*q)+.029*(2*u-1)**3
                    n.y+=s*(.032*sin(pi*q-.7*u)-.043*(1-q)**3)
                else:
                    # Nearly planar thick laminate. Edge roll is confined
                    # to the last centimetres at the glazing bars.
                    rear=key=='AftLight'
                    n.x+=.036*(u**12-(1-u)**12)
                    n.x+=(.067 if rear else -.047)+.017*(q-.4)
                    n.z-=.066 if rear else .077
                    n.z+=.102*(u-.5) if rear else .135*(.5-u)
                    n.z+=.061*(1-q)**9-.021*sin(pi*u)*sin(pi*q)
                    n.z-=q**10*(.056 if rear else .103)
                    n.x-=(1-u)**7*(.074 if rear else .029)
                normals.append(n.normalized())
            ob.data.normals_split_custom_set_from_vertices(normals)
            paint_attr(ob,'JET_Dust',film)
            if edge_depth:
                paint_attr(ob,'JET_Reveal',edge_depth)
            seal=get(key+'.seal'+suffix)
            seal.data.bevel_depth=.011 if key=='Windscreen' else .0075
            seal.data.materials[0]=b.mat('gasket')
            # Conform even the long portions of the reveal to the compound curve.
            rim=get(key+'.rim'+suffix)
            rim.data.splines.clear()
            rim.data.bevel_depth=.0036
            pts=shared._perimeter(.5,.5,1.070,1.094,.111,9)
            vv=[]
            for j,(a,c) in enumerate(pts):
                h,k=pts[(j+1)%len(pts)]
                count=1+int(32*max(abs(h-a),abs(k-c)))
                for i in range(count):
                    vv.append(glass(s,a+(h-a)*i/count,c+(k-c)*i/count,.006,key))
            spline=rim.data.splines.new('POLY')
            spline.points.add(len(vv)-1)
            for p,loc in zip(spline.points,vv):
                p.co=(*loc,1.)
            spline.use_cyclic_u=True
    # Only one centre mullion between the port and starboard halves.
    get('Glass.bar.001').hide_render=True
    get('Glass.bar.001').hide_viewport=True


def exhaust(b):
    """Heat scale on the rear panels of each of the four cold engines."""
    scorched=b.finish('Oxide','scorch')
    t=scorched.node_tree
    p=shader(scorched)
    old=p.inputs['Base Color'].links[0].from_socket
    flame=node(t,'Attribute',-1040,-50,attribute_name='JET_HotZone')
    noise=next(n for n in t.nodes if n.type=='TEX_NOISE')
    strength=range_node(t,noise.outputs['Fac'],-766,-28,.22,.70,.87,.16)
    m=node(t,'Math',-510,-110,operation='MULTIPLY')
    t.links.new(strength,m.inputs[0])
    t.links.new(flame.outputs['Fac'],m.inputs[1])
    mix=node(t,'MixRGB',-255,333)
    t.links.new(m.outputs[0],mix.inputs[0])
    t.links.new(old,mix.inputs[1])
    mix.inputs[2].default_value=shared._linear('#25242C')
    t.links.new(mix.outputs[0],p.inputs['Base Color'])
    t.links.new(range_node(t,m.outputs[0],-239,-60,0,.8,.48,.71),p.inputs['Roughness'])
    for tag in ('Port.','Starboard.'):
        pod=get(tag+'OlympusPair')
        weights=[]
        for v in pod.data.vertices:
            x,y,z=v.co
            index=int(abs(y)>5.6)
            phase=(index+3*int(y>0))*2.72
            w=max(0,min(1,(x-43.54+.16*sin(21*z+phase))/2.87))
            streaks=.64+.17*sin(z*17+phase)+.15*cos(y*21+phase)+.09*sin(x*2+z*12)
            weights.append(w*streaks)
        paint_attr(pod,'JET_HotZone',weights)
        for k,mat in enumerate(pod.data.materials):
            if mat==b.mat('scorch'):
                pod.data.materials[k]=scorched


def gland_seals(b):
    """Film on the fixed gland where the exposed bright oleo disappears."""
    b.finish('Honed','steel','#767475',.31,.84)
    b.finish('Grease','steel','#342B26',.224,.27)
    for key in LEGS:
        h,r=(-2.82,.079) if key=='N' else (-2.753,.119)
        parent=get('Gear.'+key)
        for a,z0,z1,m in ((1.22,.015,-.009,'Honed'),(1.112,-.007,-.025,'dark'),
                          (1.034,-.024,-.044,'Grease')):
            b.rod('Gland.'+key,(0,0,h+z0),(0,0,h+z1),r*a,m,28,parent=parent)
        beads=[]
        for j in range(72):
            angle=tau*j/72
            z=h-.039+.003*cos(5*angle+h)-.004*sin(angle*3)-.002*cos(11*angle)
            beads.append((1.011*r*sin(angle),1.011*r*cos(angle),z))
        b.line('Packing.'+key,beads,.0048,'Grease',True,parent)


def optics(b):
    """Keep all four shared arc shaders. Hand wiping started at different points."""
    for idx,tag in enumerate(PORTS):
        m=get(tag+'.Pane').active_material
        if tag=='LANL':
            m=m.copy()
            m.name=PREFIX+'.LANL.silica'
            get(tag+'.Pane').active_material=m
        shift=next(n for n in m.node_tree.nodes if n.type=='VECT_MATH' and n.operation=='ADD')
        shift.inputs[1].default_value=((.112,-.079,0),(-.057,.063,0),
                                      (.081,.088,0),(-.093,-.047,0))[idx]


def aerials(b):
    """A tapered section inside each existing swept blade outline. The
    lower one has an older, darker moulding. Each root has a weather seal
    and an oval base faired against the local curvature of the tube.
    """
    b.finish('Aerial.insulator','gasket','#655F59',.57,.064)
    b.finish('Aerial.sheath','white','#DBD8CD',.311,.031)
    b.finish('Aerial.resin','white','#B4ADA2',.378,.044)
    b.finish('Aerial.strip','alloy','#C5C5BA',.324,.442)
    screws=[]
    for index,(x,s) in enumerate(((16.,1),(23.,1),(23.,-1))):
        ob=get('Blade'+('.%03d'%index if index else ''))
        def seat(u,v,d):
            a=x+.113+u
            w,lo,hi=shared._hermite(shared._LOW,a)
            z=(lo+hi)*.5+s*((hi-lo)*.5*sqrt(1.-(v/w)**2)+d)
            return Vector((a,s*v,z))
        b.roll('Aerial.foot',seat,
            ((.629,.161,.075,.0005),(.619,.155,.074,.006),(.61,.148,.072,.012),
             (.566,.096,.045,.019),(.527,.064,.031,.021)),
            ('Aerial.insulator','Aerial.strip','Hinge','Hinge'))
        for u in (-.216,.194):
            for v in (-.049,.049):
                screws.append((seat(u,v,.0175),outside(seat,u,v),.0108))
        # A blunt nose, a tapered trailing edge and a narrow mould parting
        # line at the top where the upper cap is sealed against moisture.
        verts,faces,ids=[],[],[]
        levels=(.004,.123,.145,.198,.33,.61,.82,.884,.913,.967,.993,1.)
        for i,t in enumerate(levels):
            start=len(verts)
            a=-.175+.442*t
            c=.357+.099*t
            r=.027*(1.-.35*t)*(.45 if t==1. else (.905 if t>.99 else 1.))
            edge=max(0.,t-.974)*.109
            for j in range(32):
                q=j*tau/32
                dx=.5-.5*cos(q)
                y=r*sin(q)*(1.25-.69*dx)
                verts.append((x+a+edge+dx*(c-a-2*edge),-s*y,s*(1.417+.306*t)))
                if i:
                    k=start+(j+1)%32
                    faces.append((start+j-32,k-32,k,start+j))
                    ids.append(3 if j in (31,0) and i<11 else
                               1 if i<3 else 2 if i==8 else 0)
        faces.append(tuple(range(32))[::-1])
        faces.append(tuple(range(start,start+32)))
        ids.extend([1,0])
        ob.modifiers.clear()
        me=ob.data
        me.clear_geometry()
        me.from_pydata(verts,[],faces)
        me.materials[0]=b.mat(('Aerial.sheath','white','Aerial.resin')[index])
        for code in ('Hinge','Aerial.resin','Aerial.strip'):
            me.materials.append(b.mat(code))
        me.polygons.foreach_set('material_index',ids)
        me.polygons.foreach_set('use_smooth',[True]*(len(ids)-2)+[False]*2)
        me.update()
    shared._flush_heads(b,'Aerial',screws,'Nickel')


def strakes(b):
    """Round the nose of each ledge, thin the lip, fair it back into the cheek.
    Retain the four shared span stations and the same root incidence.
    """
    plan=((5.89,.002),(6.45,.115),(7.22,.213),(7.92,.229))
    # Burnished folds are narrowest at the nose of the section. The
    # small exposed radius can return sky even from below the blade.
    rolled=b.finish('Strake.rolled','white','#E5E4DF',.211,.24)
    shader(rolled).inputs['Coat Weight'].default_value=.84
    underside=b.finish('Strake.base','white','#DEDBD5',.376,.032)
    nx=47
    for s,tag in zip(SIDES,('Strake','Strake.001')):
        blade=get(tag)
        verts,faces=[],[]
        for i in range(nx):
            x=plan[0][0]+(plan[-1][0]-plan[0][0])*i/(nx-1)
            a=shared._hermite(plan,x)[0]
            depth=.20+.80*min(1,a/.097)**.63
            lip=-.027*min(1,a/.13)
            z=-.343+.014*(x-6)
            # Section runs from a blended root down to the rolled leading edge.
            ring=((-.024,.064*depth),(-.009,.052*depth),(.001,.044*depth),
                  (.026*a,.036*depth),(.090*a,.026*depth),(.24*a,.013*depth+.18*lip),
                  (.67*a,.009*depth+.63*lip),(.966*a,.007*depth+.97*lip),
                  (a,.005*depth+lip),(a+.0036*depth,lip),(a,-.005*depth+lip),
                  (.966*a,-.007*depth+.97*lip),(.53*a,-.011*depth+.54*lip),
                  (.21*a,-.021*depth+.20*lip),(.081*a,-.029*depth),
                  (.014*a,-.037*depth),(-.003,-.046*depth),(-.021,-.058*depth))
            n=len(ring)
            start=len(verts)
            verts.extend(side(x,z+h,s,d) for d,h in ring)
            if i:
                for k in range(n):
                    a0,c=start+k,start+(k+1)%n
                    faces.append((a0-n,a0,c,c-n)[::s])
        faces.extend([tuple(range(n))[::s],tuple(range(start,start+n))[::-s]])
        blade.modifiers.clear()
        m=blade.data
        m.clear_geometry()
        m.from_pydata(verts,[],faces)
        m.materials.append(rolled)
        m.materials.append(underside)
        for f in m.polygons[:-2]:
            part=f.index%n
            if 7<=part<=10:
                f.material_index=1
            elif part>=11:
                f.material_index=2
        m.polygons.foreach_set('use_smooth',[True]*(len(faces)-2)+[False,False])
        m.update()
        # The short dark line is a recessed joint at the fillet's bottom lip.
        b.line('Strake.foot',[side(x,-.343+.014*(x-6)-.045,s,.0005)
                  for x in np.linspace(6.31,7.91,40)],.0034,'seam')


def cabin_windows(b):
    """In the stripe, vary the seat angles and ageing of the acrylic outer sheets."""
    rng=random.Random(SEED+4)
    pane=b.finish('Cabin.shell','glass','#1F272F',.108,.09)
    t=pane.node_tree
    p=shader(pane)
    p.inputs['IOR'].default_value=1.49
    coat=node(t,'Attribute',-786,481,attribute_name='JET_Acrylic').outputs['Fac']
    clear=node(t,'Attribute',-1156,51,attribute_name='JET_Surface').outputs['Fac']
    # The outer sheet is changed at overhaul. Some still have a crisp
    # specular return, others have a muted warm cast and fine crazing.
    for i,(key,a,c) in enumerate((('Coat Weight',.19,.84),
                          ('Specular IOR Level',.31,.67),('Coat Roughness',.195,.057),
                          ('Coat IOR',1.42,1.53))):
        t.links.new(range_node(t,clear,-850,102-230*i,.0,1.,a,c),p.inputs[key])
    wear_mix(pane,coat,'#A29C89',.233,.223)
    b.finish('Bead','alloy','#979791',.391,.66)
    for s,tag in zip(SIDES,('Windows','Windows.001')):
        gl=get(tag)
        me=gl.data
        gl.data.materials[0]=pane
        n=len(me.vertices)//len(shared.WINDOW_X)
        age,finish,normals=[],[],[]
        lips,faces=[],[]
        for j,x in enumerate(shared.WINDOW_X):
            # Each bolted sheet has a slight set, the edge curving into a
            # compression seal. Blanked stations keep the original red coat.
            wt=rng.uniform(.003,.25)**1.2+(.39 if j in HAZIER_ACRYLIC else 0)
            ax,az=rng.uniform(-.067,.071),rng.uniform(-.083,.081)
            polish=rng.uniform(.15,.94)**1.68
            if j in (4,10,17,24,29,38):
                polish=.90
                # A second batch of outer sheets, flatter near the sill.
                az-=.046
                ax+=.072
            if j in HAZIER_ACRYLIC:
                polish=.20
            roll=rng.uniform(.021,.135)
            squeeze=rng.uniform(-.03,.023)
            for k in range(j*n,(j+1)*n):
                v=me.vertices[k]
                dx=(v.co.x-x)/(.5*shared.WINDOW_W)
                dz=(v.co.z-shared.WINDOW_Z)/(.5*shared.WINDOW_H)
                r2=dx*dx+dz*dz
                film=wt*(1.-.87*r2**3)*(1.-.62*dz+.29*dx)
                age.append(max(.0,film))
                finish.append(max(0.,polish*(1.-.79*r2**3)))
                vn=v.normal.copy()
                if j not in shared.PLUGS:
                    # Slight convexity, rolling in to the securing ring.
                    vn.x+=ax+.053*dx*r2+squeeze*dz
                    vn.z+=az+roll*dz*r2+squeeze*dx-.069*(max(0,-dz)**4)
                normals.append(vn.normalized())
            if j in shared.PLUGS:
                continue
            start=len(lips)
            # Brushed metal edge outside the existing rubber seal.
            for clear,d in ((.012,.0092),(.019,.0125),(.028,.004)):
                ring=shared._perimeter(x,shared.WINDOW_Z,shared.WINDOW_W+clear,
                      shared.WINDOW_H+clear,shared.WINDOW_R+.50*clear,8)
                lips.extend(side(u,v,s,d) for u,v in ring)
            for i in range(2):
                a=start+len(ring)*i
                for k in range(len(ring)):
                    c=a+(k+1)%len(ring)
                    faces.append((a+k,a+k+len(ring),c+len(ring),c)[::-s])
        me.normals_split_custom_set_from_vertices(normals)
        paint_attr(gl,'JET_Acrylic',age)
        paint_attr(gl,'JET_Surface',finish)
        b.mesh('Window.retainer',lips,faces,'Bead',True)


def escape_hatches(b):
    """Seat the shared exit gasket outside the rolled edge of the cover.
    Its head clears the stripe, as on the parked prototype.
    """
    b.finish('Hatch.seal','gasket','#27252C',.51,.03)
    b.finish('Hatch.lip','white','#C1BEAF',.39,.04)
    for s,k,suffix in EXIT_FRAMES:
        x=13.885+k*.533
        for tag,depth,radius,finish in (('Exit',.009,.0128,'Hatch.seal'),
                                        ('Exit.lip',.005,.0054,'Hatch.lip')):
            cv=get(tag+suffix).data
            cv.materials[0]=b.mat(finish)
            cv.bevel_depth=radius
            # Keep the original jambs and lower corners. Sweep the head
            # above the paint and tuck the narrow inner lip under the seal.
            for p in cv.splines[0].points:
                u,y,z,_=p.co
                if tag=='Exit.lip':
                    u=x+.956*(u-x)
                    z=.031+.981*(z-.031)
                z+=.113*base._ease(.045,.474,z)
                p.co=(*side(u,z,s,depth),1.)


def window_fittings(b):
    """Paired indexed fasteners above and below the forebody band."""
    b.finish('Index','red','#93293D',.397,.10)
    for s in SIDES:
        for j,z,h in TURNLOCKS:
            for sign in SIDES:
                x=shared.WINDOW_X[j]+sign*.223
                p=side(x,z,s,.0009)
                n=outside(lambda u,v,d:side(u,v,s,d),x,z)
                b.rod('Quarterturn',p-.002*n,p+.002*n,.026,'Nickel',16,.023)
                b.rod('Quarterturn.cam',p+.002*n,p+.006*n,.012,'Honed',6)
                # L-shaped indexing mark around the cam in the test paint.
                def mark(u,v):
                    return side(x+sign*u,z-h*v,s,.00085)
                for a,c,w,f in ((.017,.036,-.039,.051),(-.043,.017,.030,.051)):
                    shared._tesspatch(b,'Lock.index',lambda u,v:mark(a+(c-a)*u,w+(f-w)*v),
                                      1,4,'Index',s*sign*h)
        # Small flush inspection panel between the antenna and hatch.
        x=shared.WINDOW_X[17]
        ring=shared._perimeter(x,-.124,.296,.236,.078,6)
        b.line('Band.access',[side(u,v,s,.0012) for u,v in ring],.0036,'Keel.edge',True)
        shared._tesspatch(b,'Band.index',
             lambda u,v:side(x+.088*(u-.5),-.066+.025*v,s,.0018),2,2,'Index',-s)
        b.rod('Band.catch',side(x-.032,-.083,s,.002),side(x+.031,-.083,s,.002),
              .0075,'Nickel',10)


def visor_sill(b):
    """The low lip where the shield slides away below the fixed windscreen."""
    # Leave the silhouette of the radome at its shared five degrees.
    # Run a metal reveal only within the short wedge aft of this line.
    for s in SIDES:
        guide=[]
        def pt(a,u,h):
            t=s*a
            f=polar(5.5,t,h,True)
            g=polar(5.502,t,h)
            return f.lerp(g,u)
        for j in range(61):
            a=.018+1.066*j/60
            guide.append(pt(a,.51,.0028))
        b.line('Visor.throat',guide,.0065,'gasket')
        for i in (0,1):
            def reveal(u,v):
                f=(.21,.60)[i]
                return pt(.016+1.06*u,f+v*.20,.002+.002*sin(v*pi))
            shared._tesspatch(b,'Visor.welt',reveal,58,5,'Hinge' if i==0 else 'seam',-s)
    # Short access return behind the droop hinge. It joins the transverse
    # line at the lower cheek, beneath the blade in the arrival photograph.
    def frame(u,v,d=0):
        x=5.517+.565*u
        z=-.921+.014*u-.009*sin(pi*u)+(.119-.061*u)*v
        return side(x,z,-1,d)
    def plate(u,v):
        return frame(u,v,.0017+.0012*sin(pi*v))
    shared._tesspatch(b,'Visor.hinge-cover',plate,24,5,'Hinge')
    b.line('Visor.return',[frame(u,0,.0018) for u in np.linspace(0,1,25)],.0056,'seam')
    b.line('Visor.end',[frame(1,v,.0018) for v in np.linspace(0,1,6)],.0036,'Fastener')
    heads=[(frame(u,.38,.003),outside(frame,u,.38),.0078) for u in (.098,.347,.602,.914)]
    shared._flush_heads(b,'Visor.hinge',heads,'Fastener')


def entry_fittings(b):
    """Threshold scuff strip, fasteners around the frame and the handle release."""
    # Outline of an inset stainless kick plate, nearly flush with the door.
    def seat(u,v,d):
        return side(11.50+u,-.581+v,-1,d)
    b.roll('Entry.sill',seat,
        ((.747,.079,.034,.001),(.738,.068,.03,.0031),(.69,.045,.020,.0033),
         (.47,.019,.009,.0025),(.18,.007,.003,.0025)),
        ('seam','Nickel','Hinge','Hinge'))
    screws=[]
    for x in (10.984,12.016):
        for z in np.linspace(-.476,.926,15):
            if x>12 and min(abs(z+.322),abs(z-.784))<.077:
                continue
            screws.append((side(x,z,-1,.0009),outside(side_port,x,z),.006))
    for x in np.linspace(11.20,11.80,8):
        screws.append((side(x,-.705,-1,.0009),outside(side_port,x,-.705),.0066))
    for x in (11.29,11.71):
        for t in (-1,1):
            screws.append((side(x+.109*t,.54,-1,.006),outside(side_port,x+.109*t,.54),.0054))
    shared._flush_heads(b,'Entry.frame',screws,'Fastener')
    # The painted arc is the travel of the release pivot.
    b.line('Entry.release',[side(11.45+.112*cos(a),.234+.112*sin(a),-1,.002)
           for a in np.linspace(.82,3.65,31)],.005,'red')
    b.rod('Entry.trigger',side(11.45,.234,-1,.036),side(11.45,.234,-1,.039),.016,'dark',14,.013)
    b.rod('Entry.catch',side(11.44,.235,-1,.0395),side(11.46,.234,-1,.0395),.004,'chrome',8)


def side_port(x,z,d):
    return side(x,z,-1,d)


def cheek_points(b):
    """The smaller sockets below the strake, paired narrow vents in the keel."""
    for s in SIDES:
        def hatch(u,v,d):
            return side(7.63-s*u,-.82+v,s,d)
        b.roll('Latch.pocket',hatch,
              ((.265,.098,.041,.002),(.25,.087,.038,.005),(.199,.052,.02,.003),
               (.063,.019,.009,.003)),
              ('steel','Fastener','Fastener'))
        for x in VALVE_COVERS:
            b.line('Intake.slot',[polar(x,s*a,.0017) for a in np.linspace(2.58,2.78,18)],
                   .012 if x<9.9 else .0095,'gasket')
        pt=side(6.517,-.883,s,.0005)
        n=outside(lambda x,z,d:side(x,z,s,d),6.517,-.883)
        b.ferrule('Inspection.lock',pt,n,((-.006,.066,None),(.003,.066,'seam'),
                   (.005,.054,'Fastener'),(.006,.044,'dark')))
        b.rod('Inspection.tab',pt+.011*n-Vector((.03,0,0)),pt+.011*n+Vector((.03,0,0)),
              .008,'Fastener',10)


# Undercarriage

def fairings(b):
    """Folded edges over a slight crown. The lower margins sit in brake dust."""
    material=b.finish('Fairings','white')
    tree=material.node_tree
    mask=node(tree,'Attribute',-618,-96,attribute_name='JET_RampDust').outputs['Fac']
    wear_mix(material,mask,'#574735',.617,.369)
    rng=random.Random(SEED+22)
    for main in (False,True):
        w,h=(1.15,2.76) if main else (.67,.687)
        for s,suffix in zip(SIDES,('','.001')):
            ob=get(('Leg.fairing' if main else 'Nose.panel')+suffix)
            center=ob.location.copy()
            def panel(u,v,d=0):
                # Outer face, the back remains where the original liner attaches.
                bow=(.029 if main else .014)*(1-(u*2/w)**2)
                if main:
                    bow+=.0042*exp(-((abs(u)-.426)/.066)**2)
                    bow+=.0027*exp(-((v+.456)/.064)**2)
                return Vector((u,s*(.0277+d+bow),v))
            verts,faces,dirt=[],[],[]
            W,H=(48,68) if main else (28,26)
            n=W+1
            for j in range(H+1):
                v=j/H-.5
                # Radius at the lower corners leaves the original toggles clear.
                r=.079 if main else .046
                edge=max(0,r-h*min(j/H,1-j/H))
                half=w*.5-r+sqrt(max(0,r*r-edge*edge))
                for k in range(n):
                    u=(2*k/W-1)*half
                    verts.append(panel(u,v*h))
                    lip=(1-j/H)**5
                    line=(1-abs(2*k/W-1))**2
                    # Brake residue works up from below. Rain and washing
                    # carry a little of it off the mounting studs.
                    grime=.026+.342*lip+.029*line+.068*(1-2*u/w)**2*lip
                    grime+=.095*exp(-((abs(u)-w*.5+.06)/.023)**2)
                    for z in (DOOR_MOUNTS if main else (.046,)):
                        dz=z-v*h
                        dx=abs(u+.018*dz)-(.096 if main else .25)
                        grime+=.283*exp(-(dx/.045)**2-(dz/.065)**2)
                        grime+=.314*exp(-(dx/.021)**2-(dz/.372)**2)*base._ease(0,.05,dz)
                    if main:
                        grime+=.093*exp(-((v*h+.448)/.042)**2)
                        # Old grime at the folded leading return and a
                        # wiped strip on the replaceable bottom plate.
                        grime+=.152*exp(-((u+.475)/.068)**2)
                        grime+=.080*base._ease(-.46,-.448,v*h)
                        grime+=.128*exp(-((u-.091+.036*v)/.058)**2-((v+.326)/.137)**2)
                    else:
                        grime+=.19*exp(-((u+.279)/.042)**2-((v+.25)/.231)**2)
                    dirt.append(min(.79,grime*rng.uniform(.65,1.35)))
                    c=len(verts)-1
                    if k and j:
                        faces.append((c-n-1,c-n,c,c-1)[::-s])
            ob.modifiers.clear()
            m=ob.data
            m.clear_geometry()
            m.from_pydata(verts,[],faces)
            m.polygons.foreach_set('use_smooth',[True]*len(faces))
            m.update()
            m.materials[0]=material
            paint_attr(ob,'JET_RampDust',dirt)
            ob.modifiers.new('Rolled sheet','SOLIDIFY').thickness=.054
            bevel=ob.modifiers.new('Lower return','BEVEL')
            bevel.width=.008
            bevel.segments=3
            bevel.harden_normals=True
            # Rim scuffed on its outward fold and the two countersunk strips.
            def point(u,v,d):
                return panel(u,v,d)+center
            b.line('Gear.return',[point(u,-h/2+.006,.0003) for u in
                         np.linspace(-w*.5+r,w*.5-r,31)],.004,'Nickel',parent=ob.parent)
            if main:
                b.line('Gear.joggle',[point(u,-.434,.0014) for u in
                         np.linspace(-w*.5+.02,w*.5-.02,31)],.0054,'Fastener',parent=ob.parent)
            heads=[]
            for z in np.linspace(-h*.5+.065,h*.5-.145,15 if main else 6):
                for sign in SIDES:
                    u=sign*(w*.5-.061)
                    heads.append((point(u,z,.001),outside(panel,u,z),.009 if main else .0075))
            if main:
                for z in DOOR_MOUNTS:
                    edge=shared._perimeter(0,z,.309,.113,.047,6)
                    b.line('Gear.flange',[point(u,v,.0016) for u,v in edge],
                           .0035,'seam',True,parent=ob.parent)
                    for u in (-.096,.096):
                        heads.append((point(u,z,.001),outside(panel,u,z),.018))
            else:
                for u in (-.25,.25):
                    # Bring the pin from the existing brace through the bowed face.
                    b.rod('Panel.cap',point(u,.046,-.009),point(u,.046,.006),
                          .024,'steel',16,.017,parent=ob.parent)
            tag=('Main.' if main else 'Nose.')+('P' if s<0 else 'S')+'.Turnlock'
            shared._flush_heads(b,tag,heads,'Fastener')
            for part in ('.Heads','.Slots'):
                get(tag+part).parent=ob.parent


def fair_curve(points,samples=8):
    """Cubic hose run with a tangent through each clip."""
    pts=[Vector(x) for x in points]
    extended=[2*pts[0]-pts[1]]+pts+[2*pts[-1]-pts[-2]]
    line=[]
    for before,a,c,after in zip(extended,extended[1:],extended[2:],extended[3:]):
        ta=.5*(c-before)
        tb=.5*(after-a)
        for j in range(samples):
            t=j/samples
            line.append(a.lerp(c,t*t*(3-2*t))+t*(1-t)*((1-t)*ta-t*tb))
    return line+[pts[-1]]


def steering(b):
    """Steering feed, return and steering jack ends on the nose leg."""
    leg=get('Gear.N')
    axle=get('Axle.N')
    b.finish('Braided','rubber','#2D2B2A',.55,.14)
    b.finish('Plating','alloy','#8D8575',.36,.73)
    for s in SIDES:
        def rod(a,c,r,m,n=18,r2=None,parent=leg):
            return b.rod('Steering.'+m,a,c,r,m,n,r2,parent)
        def p(x,y,z):
            return (x,s*y,z)
        # Steering pipes leave the fixed column at a pair of saddles.
        path=[p(-.111,.082,-.49),p(-.123,.119,-1.16),p(-.091,.161,-1.456),
              p(-.074,.113,-1.718),p(-.067,.101,-1.937),p(-.067,.101,-2.26),
              p(-.103,.13,-2.38),p(-.091,.183,-2.445),p(-.06,.199,-2.472)]
        b.line('Steer.feed',fair_curve(path),.013,'Braided',parent=leg)
        for h,r in ((1.725,.119),(2.252,.113)):
            b.box('Steer.clip',p(-.064,r-.016,-h),(.073,.060,.026),'steel',.004,leg)
            rod(p(-.064,r,-h),p(-.064,r+.023,-h),.011,'alloy',6)
        rod(p(-.06,.2,-2.46),p(-.06,.2,-2.537),.022,'Plating',6)
        rod(p(-.06,.2,-2.526),p(-.024,.2,-2.613),.038,'Honed')
        # Actuator lugs, fork pins, and a short free loop to absorb the travel.
        rod(p(.054,.144,-2.568),p(.139,.129,-2.275),.038,'alloy')
        rod(p(.135,.13,-2.314),p(.15,.128,-2.273),.047,'steel')
        rod(p(.145,.127,-2.30),p(.21,.1,-2.088),.024,'chrome')
        rod(p(.21,.034,-2.088),p(.21,.15,-2.088),.036,'steel')
        rod(p(.21,.146,-2.088),p(.21,.16,-2.088),.023,'alloy',6)
        hose=[p(.074,.217,-2.617),p(.162,.195,-2.73),p(.192,.145,-2.845),
              p(.173,.129,-2.963),p(.119,.101,-3.071),p(.072,.063,-3.19)]
        b.line('Steer.loop',fair_curve(hose),.0115,'Braided',parent=leg)
        for u,z,r in ((.31,.57,.047),(.058,.781,.036),(.049,.19,.035)):
            rod(p(u,.017,z),p(u,.106,z),r,'steel',20,None,axle)
            rod(p(u,.103,z),p(u,.121,z),r*.69,'Plating',6,None,axle)
        rod(p(.31,.076,.57),p(.067,.07,.775),.020,'Honed',14,None,axle)
        rod(p(.31,.076,.57),p(.056,.071,.18),.020,'steel',14,None,axle)
    # A small connection and the two rolled edges at the aft drag brace.
    for x,h,u in ((.61,-1.075,.121),(-.107,-1.48,.168)):
        for s in SIDES:
            b.rod('Drag.nut',(x,s*u,h),(x,s*(u+.032),h),.048,'alloy',6,parent=leg)
            b.rod('Drag.split',(x,s*(u+.031),h),(x,s*(u+.039),h),.021,'dark',14,parent=leg)
    b.rod('Drag.clamp',(.291,0,-1.895),(.305,0,-1.861),.059,'alloy',16,parent=leg)
    b.rod('Drag.race',(.524,0,-1.307),(.596,0,-1.113),.063,'Honed',20,parent=leg)


def wheel_finish(b):
    """Faded sidewall rubber, mineral dust in the recess of each spun wheel."""
    rng=random.Random(SEED+866)
    wheel=b.finish('Wheel.casting','alloy','#A9A79D',.429,.60)
    flange=b.finish('Wheel.flange','alloy','#BEBCB4',.311,.674)
    tree=wheel.node_tree
    coord=next(n for n in tree.nodes if n.type=='TEX_COORD')
    # A little brake dust stays inside the lip and around the bolt circles.
    mask=node(tree,'Attribute',-733,-175,attribute_name='JET_BrakeDust').outputs['Fac']
    n=node(tree,'TexNoise',-1140,-143)
    tree.links.new(coord.outputs['Object'],n.inputs[0])
    n.inputs['Scale'].default_value=19.64
    n.inputs['Detail'].default_value=3.
    amount=node(tree,'Math',-481,-134,operation='MULTIPLY')
    tree.links.new(mask,amount.inputs[0])
    tree.links.new(range_node(tree,n.outputs['Fac'],-931,-180,.18,.82,.53,1.55),amount.inputs[1])
    load=node(tree,'Attribute',-844,-532,attribute_name='JET_Deposit',attribute_type='OBJECT')
    factor=node(tree,'Math',-388,-450,operation='MULTIPLY',use_clamp=True)
    tree.links.new(amount.outputs[0],factor.inputs[0])
    tree.links.new(load.outputs['Fac'],factor.inputs[1])
    wear_mix(wheel,factor.outputs[0],'#392F26',.64)
    for suffix,load in DEPOSIT.items():
        tyre=next(o for o in get('Wheel.'+suffix).children if o.type=='MESH')
        tyre['JET_Deposit']=load
    for tag,radius in (('N',.1778),('M',.2667)):
        tyre=get('Tyre.'+tag)
        tyre.data.materials[1]=wheel
        # The spun outside flange is abraded by tyre changes and stays
        # clear of the dust deposited in the recessed drum.
        lip=len(tyre.data.materials)
        tyre.data.materials.append(flange)
        for f in tyre.data.polygons:
            if f.material_index==1:
                x,y,z=f.center
                if x*x+z*z>(1.055*radius)**2:
                    f.material_index=lip
        ds,rubber=[],[]
        rolling=shared.NOSE_RADIUS if tag=='N' else shared.MAIN_RADIUS
        for v in tyre.data.vertices:
            x,y,z=v.co
            r=sqrt(x*x+z*z)/radius
            dl=.83-.74*min(1,max(0,(r-.835)/.162))
            ds.append(dl*rng.uniform(.81,1.09))
            # Mineral film around the bead and on the shoulder. The high
            # part of the tread has been scuffed clean on the runway.
            rho=r*radius/rolling
            shoulder=base._ease(.657,.841,rho)*(1-base._ease(.91,.998,rho))
            bead=1-base._ease(.55,.641,rho)
            # Wheel rotations already differ. A patch of pale clay runs
            # around a fraction of each tyre, stopping short of the tread.
            arc=base._ease(-.62,.53,(x+.52*z)/rolling)
            dust=.082+(.365+.334*arc)*shoulder+.236*bead
            dust+=.168*exp(-((rho-.749)/.017)**2)
            rubber.append(dust)
        paint_attr(tyre,'JET_BrakeDust',ds)
        paint_attr(tyre,'JET_Clay',rubber)
    # A few traces of clay on the hot tread, still dark under load.
    tyre=get('Tyre.M').data.materials[0]
    t=tyre.node_tree
    old=next(n for n in t.nodes if n.type=='VALTORGB')
    old.color_ramp.elements[0].color=shared._linear('#202127')
    old.color_ramp.elements[1].color=shared._linear('#4A403A')
    p=shader(tyre)
    geo=node(t,'NewGeometry',-1158,1121)
    height=node(t,'SeparateXYZ',-900,1116)
    t.links.new(geo.outputs['Position'],height.inputs[0])
    contact=range_node(t,height.outputs['Z'],-683,1060,.012,.159,.76,.0)
    load=node(t,'Attribute',-1193,1544,attribute_name='JET_Deposit',attribute_type='OBJECT')
    zone=node(t,'Attribute',-1185,1338,attribute_name='JET_Clay')
    scales=node(t,'Math',-859,1462,operation='MULTIPLY')
    t.links.new(zone.outputs['Fac'],scales.inputs[0])
    t.links.new(load.outputs['Fac'],scales.inputs[1])
    lifted=range_node(t,height.outputs['Z'],-676,1772,.068,.54,.163,.0)
    pickup=node(t,'Math',-486,1582,operation='ADD')
    t.links.new(scales.outputs[0],pickup.inputs[0])
    t.links.new(lifted,pickup.inputs[1])
    powder=node(t,'Math',-451,1290,operation='MULTIPLY',use_clamp=True)
    t.links.new(pickup.outputs[0],powder.inputs[0])
    mottling=old.inputs[0].links[0].from_socket
    t.links.new(range_node(t,mottling,-670,1337,.31,.701,.19,1.21),powder.inputs[1])
    dust=node(t,'MixRGB',-205,1203)
    t.links.new(powder.outputs[0],dust.inputs[0])
    t.links.new(old.outputs[0],dust.inputs[1])
    dust.inputs[2].default_value=shared._linear('#AC8D6A')
    dark=node(t,'MixRGB',-135,790)
    t.links.new(contact,dark.inputs[0])
    t.links.new(dust.outputs[0],dark.inputs[1])
    dark.inputs[2].default_value=shared._linear('#201E20')
    t.links.new(dark.outputs[0],p.inputs['Base Color'])
    t.links.new(range_node(t,contact,-432,1052,0,.76,.37,.19),p.inputs['Specular IOR Level'])


def brake_dust(b):
    """Low dust thrown on the fixed fittings and axle forks during taxi.
    Leave the chrome piston and its lubricated gland alone.
    """
    cast={}
    for code in ('steel','Honed','alloy','Plating'):
        mat=b.finish('Taxi.'+code,code)
        t=mat.node_tree
        geo=node(t,'NewGeometry',-1313,8)
        z=node(t,'SeparateXYZ',-1030,-114)
        t.links.new(geo.outputs['Position'],z.inputs[0])
        low=range_node(t,z.outputs[2],-778,-270,.266,1.481,.56,0.)
        n=node(t,'TexNoise',-1030,-504)
        t.links.new(geo.outputs['Position'],n.inputs[0])
        n.inputs['Scale'].default_value=9.5
        n.inputs['Detail'].default_value=2.
        strength=node(t,'Math',-486,-380,operation='MULTIPLY',use_clamp=True)
        t.links.new(low,strength.inputs[0])
        t.links.new(range_node(t,n.outputs[0],-764,-668,.228,.76,.37,1.38),strength.inputs[1])
        wear_mix(mat,strength.outputs[0],'#99836B',.576)
        p=shader(mat)
        t.links.new(range_node(t,strength.outputs[0],-242,-546,0,1,
                               p.inputs['Metallic'].default_value,.06),p.inputs['Metallic'])
        cast[b.mat(code)]=mat
    bits=('Truck.','Torque.link','Steerer','Steering.','Gear.fittings.',
          'Scissor','Crosspin','Main.piston','Brake.','Line.nut')
    for ob in bpy.data.objects:
        if not ob.name.startswith(PREFIX+'.') or ob.type!='MESH':
            continue
        if ob.name[len(PREFIX)+1:].startswith(bits):
            for j,m in enumerate(ob.data.materials):
                if m in cast:
                    ob.data.materials[j]=cast[m]


# Engine pairs, wing, fin and stowed controls

def intake_grilles(b):
    """A narrow, louvred vent in each outer inlet cheek, behind the ram lip."""
    b.finish('Intake.edge','alloy','#999995',.429,.74)
    b.finish('Intake.deep','well','#25272B',.58,.16)
    fasteners=[]
    # Outer wall of each common inlet box ends at |y|=7.000.
    x,z=38.613,-1.58
    for s in SIDES:
        def pt(a,h,d):
            return Vector((a,s*(7+d),h))
        def shape(u,v,d):
            return pt(x-s*u,z+v,d)
        b.roll('Pod.frame',shape,
            ((.564,.374,.046,.0007),(.544,.358,.036,.005),
             (.50,.312,.022,.013),(.485,.297,.015,.002),(.44,.26,.014,.0017),
             (.072,.037,.014,.002)),
            ('seam','Intake.edge','steel','Intake.deep','Intake.deep'))
        for j in range(GRILLE_VANES):
            ob=b.box('Pod.vane',pt(x,z-.1125+j*.045,.009),(.481,.027,.014),
                     'Intake.edge',.0035)
            ob.rotation_euler.x=-.52*s
        for a in (-.08,.08):
            b.box('Pod.stay',pt(x+a,z,.018),(.011,.016,.299),'steel',.002)
        for dx in (-.242,0,.242):
            for dz in (-.17,.17):
                fasteners.append((pt(x+dx,z+dz,.006),(0,s,0),.0079))
        # Dismountable forward panels. Keep the stencilled shared ramp intact.
        for u in (37.203,38.036,39.219):
            lo=-2.178 if u<37.5 else -2.232
            b.line('Pod.joint',[pt(u,-1.082,.001),pt(u-.054,lo,.001)],.0046,'seam')
            for j in range(8):
                fasteners.append((pt(u+.017-.05*j/7,-1.19-.13*j,.0007),(0,s,0),.0075))
        for u in (36.69,37.558,38.575):
            b.box('Pod.catch',pt(u,-2.134,.003),(.109,.011,.051),'seam',.005)
            b.box('Pod.spring',pt(u,-2.134,.010),(.068,.009,.026),'steel',.004)
        b.line('Pod.tray',[pt(36.492,-2.096,.001),pt(37.45,-2.207,.001),pt(39.43,-2.173,.001)],
               .006,'seam')
        # A sill folds under the inlet, never into the dark throat.
        b.line('Pod.rub',[pt(36.56,-2.23,.001),pt(37.45,-2.302,.001),pt(39.53,-2.27,.001)],
               .012,'Intake.edge')
        for i in range(12):
            fasteners.append((pt(35.362+i*.101,-1.157-i*.077,.0006),(0,s,0),.0088))
    shared._flush_heads(b,'Pod',fasteners,'Fastener')


def heat_shields(b):
    """Satin stainless doors on the transition to the dark rear casings."""
    steel=b.finish('Hot.end','steel','#838286',.415,.686)
    b.finish('Cowl.lock','alloy','#B4AA9A',.298,.64)
    b.finish('Cowl.roll','steel','#7D7975',.377,.51)
    countersinks=[]
    t=steel.node_tree
    coord=next(n for n in t.nodes if n.type=='TEX_COORD')
    scale=node(t,'VectorMath',-1296,-371,operation='MULTIPLY')
    t.links.new(coord.outputs['Object'],scale.inputs[0])
    scale.inputs[1].default_value=(1.3,7.4,7.8)
    tex=node(t,'TexNoise',-1037,-235)
    t.links.new(scale.outputs[0],tex.inputs[0])
    tex.inputs['Scale'].default_value=2.44
    tex.inputs['Detail'].default_value=4.8
    fac=range_node(t,tex.outputs[0],-483,-241,.264,.74,.071,.491)
    wear_mix(steel,fac,'#443C37',.541)
    for s,tag in zip(SIDES,('Port.','Starboard.')):
        pod=get(tag+'OlympusPair')
        me=pod.data
        index=me.materials.find(PREFIX+'.steel')
        hot=len(me.materials)
        me.materials.append(steel)
        for p in me.polygons:
            if p.material_index==index and 39.46<p.center.x<46.706:
                p.material_index=hot
        # The locks sit on the turned rectangular-to-round side panel.
        for x in (39.77,40.376,41.89,43.894,44.711,46.19):
            for z in (-1.101,-1.994):
                b.box('Pod.latch',(x,7.003*s,z),(.082,.012,.047),'Honed',.004)
                b.rod('Pod.toggle',(x-.025,7.008*s,z),(x+.023,7.008*s,z),
                      .012,'Cowl.lock',10)
        # The three existing inspection covers have four captive bolts
        # each. Set the screw heads on the raised square pads of the lid.
        for x in (40.86,42.72,44.20):
            for dx in (-.195,.195):
                for dz in (-.121,.121):
                    countersinks.append(((x+dx,7.016*s,-1.62+dz),(0,s,0),.014))
            b.rod('Pod.lid.return',(x-.201,7.008*s,-1.474),
                  (x+.201,7.008*s,-1.474),.009,'Cowl.roll',10)
        # Folded returns along the demountable panels. Stop on the flat
        # portion of the cheek, before the corners turn under the engine.
        for x in (40.306,41.922,43.954):
            b.rod('Pod.flange',(x,6.998*s,-2.049),(x,6.998*s,-1.13),.009,'Cowl.roll',10)
        for z in (-1.958,-1.128):
            b.line('Pod.engagement',[(x,7.001*s,z+.013*sin(.84*x))
                   for x in np.linspace(39.70,46.275,69)],.0056,'gasket')
    shared._flush_heads(b,'Pod.lid',countersinks,'Cowl.lock')


def elevon_hinges(b):
    """Recessed control edges see little polishing or sun inside the slot."""
    protected=b.finish('Hinge.cove','seam','#605D5B',.49,.51)
    for tag in ('Port.','Starboard.'):
        for part in ('Ogive','Elevon1','Elevon2','Elevon3'):
            ob=get(tag+part)
            split=ob.modifiers.new('Folded edge','EDGE_SPLIT')
            split.split_angle=radians(49)
            k=len(ob.data.materials)
            ob.data.materials.append(protected)
            edge=shared._WING_HINGE+(-.010 if part=='Ogive' else .010)
            for f in ob.data.polygons:
                if f.use_smooth:
                    continue
                if abs(f.center.x+ob.location.x-edge)<.001:
                    f.material_index=k


def fin_flare(b):
    """Tangential fillets over the existing fin/body intersection, tapering
    away before the leading edge and hinge. No change to the dorsal outline."""
    def thickness(x,z):
        first,last,t=shared._hermite(shared._FIN,z)
        u=(x-first)/(last-first)
        return t*(.051+1.16*sqrt(max(0.,4*u*(1-u)))*(1.24-.70*u))
    rows,cols=158,18
    left,right=42.95,54.53
    verts,faces=[],[]
    for j in range(rows+1):
        x=left+(right-left)*j/rows
        w,a,c=shared._hermite(shared._LOW,x)
        def height(y):
            return (c+a)*.5+(c-a)*.5*sqrt(max(0.,1.-(y/w)**2))
        lo,hi=(a+c)/2,c
        for i in range(16):
            mid=(lo+hi)/2
            if height(thickness(x,mid))>mid:
                lo=mid
            else:
                hi=mid
        z=lo
        y=thickness(x,z)
        r=.141*min(1.,(x-left)*.544,(right-x)*.366)
        r*=min(1.,(w-y)/.34)
        # Meet each skin 1.4 mm below its tangent.
        A=Vector((x,thickness(x,z+r)-.0014,z+r))
        B=Vector((x,y,z))
        C=Vector((x,y+r,height(y+r)-.0014))
        for k in range(cols+1):
            t=k/cols
            verts.append(A*(1-t)**2+2*t*(1-t)*B+C*t*t)
            end=len(verts)-1
            if k and j:
                faces.append((end-cols-2,end-1,end,end-cols-1))
    for s in SIDES:
        b.mesh('Fin.blend',[(x,s*y,z) for x,y,z in verts],
               [f[::s] for f in faces],'white',True)


def airbrakes(b):
    """Stowed twin plates. Shut lips cover the part of the hoop crossing the brake."""
    b.finish('Airbrake.lacquer','white','#EBEBE6',.252)
    def shaped(u,v):
        # Round the four corners of this pressure patch.
        h=.515*(v-.5)
        r=.047
        a=max(0,abs(h)-(.515/2-r))
        w=.600-r+sqrt(max(0.,r*r-a*a))
        return (48.5+(u*2-1)*w,.052+h)
    heads=[]
    for s in SIDES:
        def cover(u,v):
            x,z=shaped(u,v)
            return side(x,z,s,.006)
        shared._tesspatch(b,'Airbrake.skin',cover,24,32,'Airbrake.lacquer',-s)
        for x in (47.991,48.98):
            for z in (-.128,.227):
                n=outside(lambda u,v,d:side(u,v,s,d),x,z)
                heads.append((side(x,z,s,.0066),n,.0105))
        for z in (-.092,.173):
            p=side(47.89,z,s,.011)
            b.rod('Airbrake.flange',p-Vector((0,0,.047)),p+Vector((0,0,.047)),
                  .012,'Intake.edge',12)
    shared._flush_heads(b,'Airbrake',heads,'alloy')


# Skin seams and glazing bedding

def skin_joints(b,joints):
    """Turn the common round seam guides into shallow flush bands so their
    undersides don't collect pinpoints of sunset light. Retain the guides
    for editing with their original names and exact station coordinates.
    """
    layup=((5.491,.017,True,'gasket'),(2.16,.0065,True,'seam'),
           (5.512,.008,False,'steel'))
    layup+=tuple((x,.0054,False,'seam') for x in joints)
    group={}
    for j,(x,w,nose,material) in enumerate(layup):
        ob=get('Frame'+('.%03d'%j if j else ''))
        ob.hide_render=True
        ob.hide_viewport=True
        points=ob.data.splines[0].points
        n=len(points)
        # Station and section alignment with the shared triangulation. The
        # small height above the mesh is the lip of the compressed seal.
        verts,faces=group.setdefault(material,([],[]))
        start=len(verts)
        for i in range(n):
            angle=i*tau/n
            for u,h in ((-.5,.00075),(-.31,.0011),(.31,.0011),(.5,.00075)):
                verts.append(polar(x+w*u,angle,h,nose))
            index=start+4*i
            nxt=start+(i+1)%n*4
            for k in range(3):
                faces.append((index+k,index+k+1,nxt+k+1,nxt+k))
    for key,(verts,faces) in group.items():
        b.mesh('Frame.band.'+key,verts,faces,key,True)
    # Lower-contrast joins along the keel beneath the access pockets.
    b.finish('Keel.edge','seam','#B9B6AF',.438,.11)
    for i in range(KEEL_STRIPS):
        line=get('Keel.joint'+('.%03d'%i if i else ''))
        line.data.materials[0]=b.mat('Keel.edge')
        line.data.bevel_depth=.0031


def visor_fasteners(b):
    """Retainer strips fastened to the inclined nose, clear of the slide."""
    heads=[]
    for s in SIDES:
        for i in range(SLIDE_FASTENERS):
            x=2.625+.15*i
            t=s*(1.117+.077*(x-2.54)/2.96)
            n=outside(lambda x,t,d:polar(x,t,d,True),x,t)
            heads.append((polar(x,t,.0008,True),n,.0058))
        for x,t in reversed(TAPS):
            for i in range(4):
                a=tau*(i+.5)/4
                u=x+.044*cos(a)
                v=s*t+.051*sin(a)
                n=outside(lambda x,t,d:polar(x,t,d,True),u,v)
                heads.append((polar(u,v,.0016,True),n,.0064))
    shared._flush_heads(b,'Nose.slide',heads,'seam')


def windscreen_edges(b):
    """Tapered bedding compound on the inside of each pressure seal.
    The side sliding pane and fixed quarter light have separate coatings.
    """
    m=b.mat('Triplex')
    p=shader(m)
    p.inputs['IOR'].default_value=1.56
    p.inputs['Coat IOR'].default_value=1.68
    # The electrically heated front sheets have the most visible film.
    for key,tint,ior in (('SlidingLight','#1D292C',1.52),('AftLight','#4E4136',1.57)):
        glass_mat=m.copy()
        glass_mat.name=PREFIX+'.'+key+'.glass'
        p=shader(glass_mat)
        p.inputs['IOR'].default_value=ior
        p.inputs['Coat IOR'].default_value=1.79 if key=='SlidingLight' else 1.60
        mixer=p.inputs['Base Color'].links[0].from_node
        glass_mat.diffuse_color=shared._linear(tint)
        tree=glass_mat.node_tree
        edge=node(tree,'Attribute',-1160,750,attribute_name='JET_Reveal').outputs['Fac']
        inside=range_node(tree,edge,-892,740,.61,.74,.0,1.)
        inset=node(tree,'MixRGB',-525,740)
        inset.inputs[1].default_value=shared._linear('#111514')
        inset.inputs[2].default_value=glass_mat.diffuse_color
        tree.links.new(inside,inset.inputs[0])
        tree.links.new(inset.outputs[0],mixer.inputs[1])
        tree.links.new(range_node(tree,inside,-584,-302,0,1,.015,.105),p.inputs['Metallic'])
        # A recessed step where the edge of the laminate beds into the
        # frame. Both layers reflect the actual sky at different angles.
        step=node(tree,'Bump',-155,-420)
        step.inputs['Distance'].default_value=.0031
        step.inputs['Strength'].default_value=.82
        tree.links.new(inside,step.inputs['Height'])
        tree.links.new(step.outputs[0],p.inputs['Normal'])
        tree.links.new(range_node(tree,inside,-524,-536,0,1,.19,.73),p.inputs['Specular IOR Level'])
        tree.links.new(range_node(tree,inside,-739,-672,0,1,.57,.96),p.inputs['Coat Weight'])
        p.inputs['Coat Tint'].default_value=shared._linear('#E1F0ED' if key=='SlidingLight' else '#FAEFD9')
        for suffix in ('','.001'):
            get(key+suffix).data.materials[0]=glass_mat
    b.finish('Mastic','gasket','#29272A',.469,.06)
    b.finish('Glazing.trim','alloy','#C1BAAC',.246,.63)
    for s in SIDES:
        for key in GLASS:
            # A return wrapping just inside the pressure pane. Keep the
            # corners of the seal rounded like the shared laminated sheet.
            verts,faces=[],[]
            for k,(w,h,d) in enumerate(((1.003,1.018,.0090),(.975,.955,.0125),
                                        (.958,.933,.0096),(.947,.922,.0076))):
                ring=[]
                for i in range(32):
                    ring.append((i/32,0))
                ring.extend((1,j/32) for j in range(32))
                ring.extend((1-i/32,1) for i in range(32))
                ring.extend((0,1-j/32) for j in range(32))
                for u,v in ring:
                    if v<.1 or v>.9:
                        c=.06*(1-sqrt(max(0,1-((abs(v-.5)-.4)*10)**2)))
                        u=c+(1-2*c)*u
                    verts.append(glass(s,(u-.5)*w+.5,(v-.5)*h+.5,d,key))
                if k:
                    n=len(ring)
                    for index in range(n):
                        a=n*k+index
                        c=n*k+(index+1)%n
                        faces.append((a-n,c-n,c,a)[::s])
            bed=b.mesh('Glazing.bedding',verts,faces,'Mastic',True)
            # Crimped inner lip against the neoprene. The wiper clears
            # this raised edge even at the end of the blade.
            bed.data.materials.append(b.mat('Glazing.trim'))
            for f in bed.data.polygons:
                if n <= f.index < 2*n:
                    f.material_index=1
            # Protective trim around the outside of the windscreen frame.
            # The glazing clamps overlap it at the corner by the spindle.
            if key=='Windscreen':
                frame=get(key+'.rim'+('' if s<0 else '.001'))
                frame.data.materials[0]=b.mat('Hinge')
                frame.data.bevel_depth=.0074
        # The sliding window rides between shoes at the sill.
        def at(u,v,d):
            return glass(s,u,v,d,'SlidingLight')
        b.line('Sliding.rail',[at(u,1.055,.008) for u in np.linspace(.107,.922,31)],
               .0067,'Honed')
        for u in (.117,.881):
            b.line('Sliding.shoe',[at(u+a,1.055,.010) for a in (-.043,0,.043)],
                   .0108,'Glazing.trim')
        # Hinged fastener for the sliding lite at the aft lower sill.
        pt=side(7.074,.157,s,.004)
        n=outside(lambda u,v,d:side(u,v,s,d),7.074,.157)
        b.ferrule('Sliding.lock',pt,n,((-.006,.017,None),(.004,.015,'Nickel'),
                   (.007,.010,'Honed')))


# Finishing the backlit surfaces

def lifting_surfaces(b):
    """Lightly burnished removable leading sections in front of older lacquer.
    Do not move the hinge or any part of the flying surface.
    """
    wing=b.finish('Wing.finish','white')
    tree=wing.node_tree
    p=shader(wing)
    attr=node(tree,'Attribute',-912,-255,attribute_name='JET_Matt').outputs['Fac']
    noise=next(n for n in tree.nodes if n.type=='TEX_NOISE')
    remap=range_node(tree,noise.outputs[0],-613,-159,.18,.82,-.061,.089)
    wear=node(tree,'Math',-423,-190,operation='ADD')
    tree.links.new(attr,wear.inputs[0])
    tree.links.new(remap,wear.inputs[1])
    p.inputs['Metallic'].default_value=.013
    for j,(slot,low,high) in enumerate((('Coat Weight',.56,.062),('Coat Roughness',.048,.409),
                                       ('Roughness',.207,.591))):
        v=range_node(tree,wear.outputs[0],-222,295-293*j,0,1,low,high)
        tree.links.new(v,p.inputs[slot])
    # RR58 surface between stiffeners. A few tenths of a millimetre of
    # broad deflection. Reference one origin across the control breaks.
    xyz=node(tree,'TexCoord',-1520,-653,object=b.root)
    size=node(tree,'VectorMath',-1287,-614,operation='MULTIPLY')
    size.inputs[1].default_value=(1.93,1.18,1.18)
    tree.links.new(xyz.outputs['Object'],size.inputs[0])
    relief=node(tree,'TexNoise',-1039,-637)
    relief.inputs['Scale'].default_value=.88
    relief.inputs['Detail'].default_value=2.02
    relief.inputs['Roughness'].default_value=.409
    tree.links.new(size.outputs[0],relief.inputs[0])
    texture=node(tree,'Bump',-328,-599)
    texture.inputs['Strength'].default_value=.67
    texture.inputs['Distance'].default_value=.008
    tree.links.new(relief.outputs['Fac'],texture.inputs['Height'])
    tree.links.new(texture.outputs[0],p.inputs['Normal'])
    tree.links.new(texture.outputs[0],p.inputs['Coat Normal'])
    for s,key in zip(SIDES,('Port.','Starboard.')):
        rng=random.Random(SEED+15*s)
        sections=[rng.uniform(.04,.34) for _ in range(len(LE_PANELS)+1)]
        # An overhauled skin section retains more gloss than the ones
        # alongside it. Locate the change on the shared structural seams.
        bays=[[rng.uniform(.654,.922) for _ in range(len(SKIN_Y)+1)]
              for _ in range(len(SKIN_X)+1)]
        for part in ('Ogive','Tip','Elevon1','Elevon2','Elevon3'):
            ob=get(key+part)
            ob.data.materials[0]=wing
            attr=[]
            strip=[]
            for vert in ob.data.vertices:
                x,y,z=vert.co+ob.location
                run=x-shared._wing_le(abs(y))
                first=sections[bisect_left(LE_PANELS,abs(y))]
                age=bays[bisect_left(SKIN_X,x)][bisect_left(SKIN_Y,abs(y))]
                age+=.037*sin(1.35*y+.35*x)+.022*sin(.57*x-.17*y+.6)
                old=min(1.,max(0.,(run-.44)/.27))
                attr.append(first+(age-first)*old)
                # Localised edge erosion on three removable pieces. Keep
                # the solid white field between them and on the elevons.
                exposed=0.
                if run<.147:
                    for station,width in ((2.82,.107),(5.46,.181),(9.97,.195)):
                        dist=(abs(y)-station)/width
                        fade=base._ease(0.,1.,1-dist*dist)
                        exposed+=fade*(1-base._ease(.016,.117,run))
                strip.append(exposed)
            paint_attr(ob,'JET_Matt',attr)
            paint_attr(ob,'JET_Exposed',strip)
    exposed=node(tree,'Attribute',-1351,889,attribute_name='JET_Exposed')
    scoured=node(tree,'Math',-822,794,operation='MULTIPLY',use_clamp=True)
    tree.links.new(exposed.outputs['Fac'],scoured.inputs[0])
    tree.links.new(range_node(tree,noise.outputs[0],-1101,799,.23,.72,.126,1.14),scoured.inputs[1])
    tree.links.new(range_node(tree,scoured.outputs[0],-538,791,0.,1.,.013,.836),
                   p.inputs['Metallic'])


def fin_details(b):
    """Roll the collar of the rudder, separate the thin leading cap and
    the pressed panels of the two control surfaces. Respect both colour breaks.
    """
    def place(x,z,s,d):
        first,last,t=shared._hermite(shared._FIN,z)
        u=(x-first)/(last-first)
        width=t*(.051+1.16*sqrt(max(.0,4*u*(1-u)))*(1.24-.70*u))
        return Vector((x,s*(width+d),z))
    # Fin lacquer runs over the joints. Keep the change in reflectance small.
    b.finish('Tail.joint','seam','#A4A39F',.407,.13)
    for s in SIDES:
        def xz(fn):
            def surface(u,v):
                x,z=fn(u,v)
                return place(x,z,s,.0016)
            return surface
        def sweep(u,v):
            z=2.449+4.328*v
            first,last,t=shared._hermite(shared._FIN,z)
            return first+.28+.006*u,z
        shared._tesspatch(b,'Fin.leading',xz(sweep),1,75,'Tail.joint',-s)
        for level in (1.614,2.381,5.431,6.441):
            hinge=52.054-.019*(level-5)
            end=shared._hermite(shared._FIN,level)[1]
            def seam(u,v):
                return hinge+.068+u*(end-hinge-.12),level+v*.0045
            shared._tesspatch(b,'Rudder.joint',xz(seam),25,1,'Tail.joint',-s)
        # Keep the hand of the metalwork beside the tracking target.
        x,z=51.417,6.553
        p=place(x,z,s,.108)
        b.rod('Target.lock',p,p+Vector((0,s*.033,0)),.031,'Honed',6)
        for i in range(4):
            a=i*tau/4
            # Thin dark recess behind the instrument head.
            dx,dz=.059*cos(a),.059*sin(a)
            pt=place(x+dx,z+dz,s,.002)
            b.rod('Target.screw',pt,pt+Vector((0,s*.004,0)),.0068,'alloy',12)
        # Hinge knuckles sit at the ends of the existing vertical gap.
        for h in (1.302,3.838,4.082,6.121):
            x=52.054-.019*(h-5.)
            m='navy' if 3.<h<4.56 else 'Hinge'
            b.rod('Rudder.pin',place(x,h-.059,s,.003),place(x,h+.059,s,.003),.015,m,14)
    fin=get('Vertical.stabilizer')
    split=fin.modifiers.new('Cap edge','EDGE_SPLIT')
    split.split_angle=radians(54)


def skid_shoe(b):
    mount=get('TailSkid')
    # The shoe is steel, worn bright on the bottom face. No tail wheels.
    b.rod('Skid.ferrule',(.984,0,-.831),(1.023,0,-.992),.073,'Plating',16,parent=mount)
    b.rod('Skid.bearing',(.949,0,-1.055),(1.025,0,-1.141),.104,'Honed',20,parent=mount)
    b.box('Skid.face',(1.138,0,-1.365),(.514,.136,.012),'Nickel',.005,mount)
    for s in SIDES:
        b.rod('Skid.nut',(1.122,.118*s,-1.233),(1.122,.14*s,-1.233),.052,'Plating',6,parent=mount)
        b.rod('Skid.shaft',(1.122,.14*s,-1.233),(1.122,.149*s,-1.233),.027,'steel',12,parent=mount)
        for x in (.964,1.324):
            b.rod('Skid.bolt',(x,.080*s,-1.314),(x,.086*s,-1.314),.014,'alloy',12,parent=mount)


def build():
    """Use a fresh shared assembly and move only our new objects to JET."""
    import region_jet_skin
    import region_jet_gear
    import region_jet_panels

    col = bpy.data.collections.new('JET')
    bpy.context.scene.collection.children.link(col)
    sources = ('objects','meshes','curves','node_groups','materials','actions','images')
    old = {key:set(getattr(bpy.data,key)) for key in sources}
    root = base.parked(prefix=PREFIX)
    b = Parts(root)

    # S1. The datum, five-degree pivot and all glass outlines stay common.
    wipers(b)
    access_covers(b)
    entry(b)
    probe(b)
    glass_finish(b)
    strakes(b)
    visor_sill(b)
    cabin_windows(b)
    entry_fittings(b)
    cheek_points(b)
    exhaust(b)
    gland_seals(b)
    fairings(b)
    steering(b)
    region_jet_gear.nose(b,get,fair_curve)
    region_jet_gear.mains(b,get,fair_curve)
    wheel_finish(b)
    brake_dust(b)

    # S2. Only the sky moves over the aircraft.
    intake_grilles(b)
    heat_shields(b)
    elevon_hinges(b)
    fin_flare(b)
    airbrakes(b)
    windscreen_edges(b)
    lifting_surfaces(b)
    fin_details(b)
    skid_shoe(b)
    optics(b)
    aerials(b)
    skin_joints(b,region_jet_skin.JOINTS)
    escape_hatches(b)
    window_fittings(b)
    visor_fasteners(b)
    region_jet_panels.wing(b)
    region_jet_panels.fin(b)
    region_jet_panels.casings(b)
    # Apply last, once all copies of enamel have been made.
    region_jet_skin.apply(b,get('Monocoque'),COVERS,EXIT_FRAMES,TURNLOCKS)

    for key in sources:
        for block in sorted(set(getattr(bpy.data,key)) - old[key],key=lambda o:o.name):
            if not block.name.startswith('JET_'):
                block.name = PREFIX + '.' + block.name
            if key == 'objects':
                for src in list(block.users_collection):
                    src.objects.unlink(block)
                col.objects.link(block)
    return root
