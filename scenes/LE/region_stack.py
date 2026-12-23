"""AS-506 upper stack during first staging, from the S-II thrust shield to LES.

base builds and animates shared.saturn. This pass works on its isolated
STACK components, in metres from the first stage engine exits. Everything
rides on the factory datums. Only small ice fragments get additional keys.

At S3 f35 a metre spans about 29 pixels. The check on the retained skirt
is at (.69, .38), S-II at (.78, .30) and the shoulder near (.87, .23).
L11 is the Apollo 10 analogue for corrugation pitch. L23 and LOOK 03/04
are AS-506. The exact placement of small fittings is a reconstruction.
"""
import math
from math import sin, cos, pi, tau, radians
import random

import bpy
import base as b
import shared as sv

SEED = 50647
QUADRANTS = 4
BOOT_FOLDS = 5
TAPER_RIBS = 144             # pitch estimate from L11
IVB_RIBS = 152               # match shared.saturn aft and forward skirts
TAPER_SPLIT = 69.86          # upper edge of the broad carbon mask
PAIR_PITCH = radians(5)
CROWN_TARGETS = tuple(radians(45+90*k+d) for k in range(QUADRANTS) for d in (-30,30))
SII_R = b.RADIUS
IVB_R = sv.SV_III_DIAMETER / 2
SHOULDER = (b.TAPER_START, b.TAPER_END)
ICE_GRID = (320, 40)
ICE_BREAKS = ((15,.088),(42,.063),(103,.037))    # per rim, pitch count and depth
ICE_PATCHES = 6                                  # larger breaks per rim
ICE_TANKS = (('SII',SII_R,.0105),('SIVB',IVB_R,.0095))
STRIPES = ((49.12,.09),(64.603,.10),(74.67,.062),(81.96,.062))
DRAINAGE = ((-79.,64.52,1.25),(-98.,81.88,.93))
# b.IU_TOP is the factory adapter door pivot at 87.767, 2.070 m
# above the actual instrument unit. Leave the IU and the collar intact.
DOOR_RUN = b.SM - b.IU_TOP
ULLAGE_AZ = tuple(radians(a) for a in (-22.5,157.5))
BROAD_JOINS = (2, 6)
UNIT = 'STACK'


class Tools(sv._Kit):
    """Use the same metric primitives as the vehicle in all five scenes."""
    def __init__(self):
        super().__init__(UNIT)
        self.collection = b.collection(UNIT)
        self.source = b.owned(UNIT)
        self.ii = b.anchor('SII')
        self.ivb = b.anchor('SIVB')
        self.les = b.anchor('LES')
        # The first-stage tank names are omitted on S4. The tank suffix
        # changes, while the parent and the station coordinates persist.
        self.tank = next(o for o in self.find('Tank',self.ii)
                         if o.name.split('.')[0] == self._name('Tank'))
        self.ivb_tank = item('Hydrogen')

    def _name(self,name):
        return UNIT+'_'+name

    def find(self,prefix,par=None):
        return [o for o in self.source if o.name.startswith(self._name(prefix))
                and (par is None or o.parent==par)]


def mat(name):
    return bpy.data.materials[UNIT+'_'+name]


def item(name):
    return bpy.data.objects[UNIT+'_'+name]


def in_place(ob, finish, slot=0):
    ob.data.materials[slot]=finish


def surface(m, color, metal, rough, spread=.035, scale=1., coat=0.):
    """Thin enamel over conversion coat. At 5–29 px/m microtexture belongs
    in the width of the reflection."""
    m.diffuse_color=sv._rgba(color)
    m.metallic=metal
    m.roughness=rough
    nt=m.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Base Color'].default_value=m.diffuse_color
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Diffuse Roughness'].default_value=.39 if metal<.1 else .20
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.32
    for n in list(nt.nodes):
        if n.type=='BUMP':
            nt.nodes.remove(n)
        elif n.type=='TEX_NOISE':
            n.inputs['Scale'].default_value=scale
            n.inputs['Detail'].default_value=2.4
        elif n.type=='MAP_RANGE':
            n.inputs[3].default_value=rough-spread
            n.inputs[4].default_value=rough+spread
    return m


def aged(m, name, *args, **kwargs):
    finish=m.copy()
    finish.name=UNIT+'_'+name
    return surface(finish,*args,**kwargs)


def finishes(k):
    # Match the warmer forward flange, fixed collar and one door to
    # the cream paint on the lower part of the cable covers.
    white=surface(mat('Enamel'),sv.PORCELAIN,.006,.399,.108,.83,.145)
    surface(mat('Stringers'),'E2E1D9',.046,.48)
    warm=aged(white,'Cream topcoat','E7E1D0',.01,.49,.117,.92,.12)
    door = next(o for o in k.find('SLA panel') if o.parent.parent == item('Door4'))
    cloth=aged(white,'Adapter enamel','DEDCD2',.026,.47,.128,1.53,.061)
    for ob in k.find('SLA panel'):
        in_place(ob,cloth)
    for ob in (item('Flange'),item('Collar'),door):
        in_place(ob,warm)
    # Keep the cover seams resolvable at 10 px per metre. The original
    # thin raised joints sit on the bright sun-facing side of the cone.
    edging=aged(white,'Cork joint','BEB9AE',.02,.59,.12,2.3)
    for ob in k.find('CSM.Panel seam')+k.find('CSM.BPC seam'):
        in_place(ob,edging)
    sensor=aged(white,'Pressure instrument',sv.CARBON,.285,.375,.045,3.)
    for ob in (item('Pressure tip'),item('Q-ball')):
        in_place(ob,sensor)
    roll=surface(mat('Roll'),sv.CARBON,.018,.50,.073,1.37)
    in_place(item('Taper'),aged(roll,'Roll enamel',sv.CARBON,.013,.44,.055,1.15),1)
    in_place(item('Instrument unit'),aged(roll,'IU black',sv.CARBON,.012,.56,.08,.93))
    # Brushed SM sectors, anodised sheet and the interrupted white
    # radiator band with dull silver tube edges.
    surface(mat('CSM.Brushed shell'),'C6C9C6',.73,.350,.081,1.65)
    surface(mat('CSM.Anodized sheet'),'ABB0AE',.61,.396,.074,1.45)
    surface(mat('CSM.Glass cloth'),sv.WARM_WHITE,.006,.508,.126,2.6)
    surface(mat('CSM.Radiator'),'F1F1E8',.021,.52,.085,1.65,.044)
    satin=k.mat('Radiator alloy','8D938F',.56,.61,noise=1.4)
    for ob in k.find('CSM.Tube edge'):
        in_place(ob,satin)


def margins(k):
    """Only thin, patchy remnants survive the long flight through air.
    Keep the shared grid, original fracture detail and the keyed shed curve.
    Add broad areas of loss independent on each stage. The protected ice near
    the feed tunnels hangs on longer than the exposed ends of each belt.
    """
    import numpy as np
    rng=np.random.default_rng(SEED)
    n,rows=ICE_GRID
    ramp=np.linspace(0.,1.,rows+1)[:,None]
    along=np.arange(n)
    def uneven(nx,ny):
        # Periodic linear interpolation through the vehicle meridian.
        u=along*nx/n
        v=ramp*(ny-.00001)
        i,j=u.astype(int),v.astype(int)
        a,b=u-i,v-j
        data=rng.standard_normal((ny+1,nx))
        return ((1-b)*((1-a)*data[j,i]+a*data[j,(i+1)%nx])+
                    b*((1-a)*data[j+1,i]+a*data[j+1,(i+1)%nx]))

    chalk=k.mat('Broken rime','D1DFDF',.002,.84)
    for name,r,reach in ICE_TANKS:
        ice=item(name+'.Ice')
        me=ice.data
        verts=np.empty((rows+1,n,3),np.float32)
        me.vertices.foreach_get('co',verts.ravel())
        for w,d in ((1-ramp,1),(ramp,-1)):
            scallops=np.zeros(n)
            for count,depth in ICE_BREAKS:
                heights=rng.random(count)
                t=along*count/n
                scallops+=depth*np.interp(t,np.arange(count+1),np.r_[heights,heights[0]])
            for centre in rng.choice(n,ICE_PATCHES,replace=False):
                u=np.abs(along-centre)
                u=np.minimum(u,n-u)/rng.uniform(3.,7.)
                scallops+=rng.uniform(.13,.39)*np.exp(-.5*u*u)
            verts[:,:,2]+=d*w**1.65*np.minimum(scallops,.48)
        z=verts[:,:,2]
        z[1:-1]=.41*z[1:-1]+.295*(z[:-2]+z[2:])
        radius=np.linalg.norm(verts[:,:,:2],axis=2)
        # The mask edge should cast a short sharp shadow without pitting
        # the sunward face. Vary thickness over plates, not per vertex.
        plate=uneven(29 if name=='SII' else 22,4)
        grit=uneven(89,12)
        skin=reach+np.clip(plate*.00066+grit*.00034,-.0013,.0016)
        if name=='SII':
            # Bridge the rolled bead instead of intersecting the metal.
            # The thin plate carries a little of the bead's profile.
            skin+=.015*np.exp(-.5*((z-49.89)/.088)**2)
        verts[:,:,:2]*=((r+skin)/radius)[:,:,None]
        me.vertices.foreach_set('co',verts.ravel())
        me.materials.append(chalk)
        solid=ice.modifiers['BASE.Broken edges']
        # At 95 km a 32-bit ray parameter steps by ~8 mm.
        # Bury the solidify back by two steps to avoid peppered backfaces
        # in the thin sunlit layer. Visible relief stays under 13 mm.
        solid.thickness=reach+.0185
        solid.use_quality_normals=True
        solid.material_offset_rim=1
        # Low adhesion at the rims, broad tongues in the lee. Stagger the
        # two fracture fields even though both came from one factory seed.
        group=ice.vertex_groups[ice.modifiers['BASE.Shed'].vertex_group]
        old=np.array([v.groups[0].weight for v in me.vertices]).reshape(z.shape)
        if name=='SIVB':
            old=np.roll(old,91,axis=1)
        shelter=np.exp(-((along%(n//4)-n//8)/(4.1 if name=='SII' else 2.7))**2)
        field=(.56*(old-.5)+.56*plate+.14*grit+.21*uneven(15,2)
               -.39*(np.abs(2*ramp-1)**4)+.31*np.roll(shelter,n//8))
        # Aim for roughly two-fifths unbroken area at burnout on the
        # uninsulated skirt transitions. Retain all keyed threshold values.
        weight=np.clip(.40+.40*field,.003,.997)
        q=np.floor(weight.ravel()*256).astype(int)
        for i in np.unique(q):
            group.add(np.flatnonzero(q==i).tolist(),(i+.5)/256.,'REPLACE')
        me.update()
        # Flat fracture returns should not roll the outer faces.
        me.polygons.foreach_set('use_smooth',[False]*len(me.polygons))

    tree=mat('Rime').node_tree
    p=tree.nodes.get('Principled BSDF')
    p.inputs['Subsurface Weight'].default_value=.0
    p.inputs['Subsurface Scale'].default_value=.002
    p.inputs['Diffuse Roughness'].default_value=.23
    for node in tree.nodes:
        if node.type=='BUMP':
            fine=node.inputs['Distance'].default_value<.002
            node.inputs['Strength'].default_value=.035 if fine else .085
        elif node.type=='TEX_NOISE' and node.inputs['Scale'].default_value<30:
            node.inputs['Scale'].default_value=8.
            snow=tree.nodes.new('ShaderNodeMixRGB')
            snow.location=(-360,365)
            snow.label='Scoured ice'
            snow.inputs[1].default_value=sv._rgba('D5E3E9')
            snow.inputs[2].default_value=sv._rgba('F7FAF7')
            tree.links.new(node.outputs[0],snow.inputs[0])
            tree.links.new(snow.outputs[0],p.inputs['Base Color'])


def spall(k):
    """A few pieces break free of the edges of the aft S-II frost.
    Epochs, fragment sizes and effective drag in the boundary layer are
    estimates. The pieces inherit the launch velocity. Their lag behind
    the vehicle grows as the square of elapsed time. S2 and S3 use one
    sequence of releases, including the cut between the tracking sites.
    """
    if b.AFT:
        return
    import numpy as np
    rng=random.Random(SEED+801)
    bank=item('SII.Ice')
    icy=np.array([(*v.co,v.groups[0].weight) for v in bank.data.vertices])
    angle=np.arctan2(icy[:,1],icy[:,0])
    # Stay clear of all four feed tunnels and the raised tank band.
    free=(np.abs(np.sin(2*angle))>.275)&(np.abs(icy[:,2]-49.89)>.145)
    plate=mat('Rime')
    # Small broken sheets, broad face normal along local X.
    shapes=[]
    for i in range(9):
        n=rng.randint(6,10)
        outline=[]
        for j in range(n):
            a=tau*(j+rng.uniform(-.23,.23))/n
            d=rng.uniform(.35,.57)
            outline.append((d*cos(a),d*sin(a)))
        vv=[(x-y*y*.012,y,z) for x in (-.5,.5) for y,z in outline]
        ff=[(j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n)]
        ff.extend((tuple(range(n-1,-1,-1)),tuple(range(n,2*n))))
        shapes.append(k._geo('Ice plate %d'%i,vv,ff,plate,False))

    # Time, azimuth, launch station and number of fragments in each break.
    earlier=((132.851,-151,50.81,5),(133.975,-75,50.39,7),
             (134.318,26,51.04,4),(135.475,-154,50.5,7),
             (135.631,-111,50.146,4),(136.246,-27,51.02,6))
    staging=((162.333,-65,51.12,7),(162.398,-153,50.31,5),
             (163.283,26,51.0,5),(164.330,-123,50.51,4),
             (164.681,-74,50.12,4),(165.276,37,50.76,4),
             (165.435,-131,50.35,6),(165.764,-52,50.45,3),
             (166.112,-120,51.01,6),(166.247,38,50.98,4),
             (166.803,-143,50.33,3))
    available=free.copy()
    for t0,az,z0,number in (earlier if b.SID=='S1' else staging):
        for j in range(number):
            t=t0+rng.uniform(0,.155)
            # Start at a real, weakly attached edge of the keyed mask.
            target=radians(az+rng.uniform(-3.1,3.1))
            dist=(SII_R*(angle-target))**2+(icy[:,2]-z0-rng.uniform(-.17,.17))**2
            adhesion=icy[:,3]-sv.frost_loss(t)
            pick=available&(adhesion>=0.)&(adhesion<.185)
            i=np.argmin(np.where(pick,dist+8.*(adhesion-.023)**2,1e5))
            a=angle[i]
            z=icy[i,2]
            available[(SII_R*(angle-a))**2+(icy[:,2]-z)**2<.013]=False
            w=rng.uniform(.145,.218) if j==0 else rng.uniform(.041,.124)
            h=w*rng.uniform(.51,1.10)
            d=rng.uniform(.004,.008)
            o=k._obj('Spall',rng.choice(shapes),polar(SII_R+.013,a,z),(0,0,a),k.ii)
            o.scale=(d,w,h)
            o['release_T']=t
            vout=rng.uniform(1.36,2.20)
            side=rng.uniform(-.77,.77)
            off=rng.uniform(.03,.54)
            drag=rng.uniform(.6,1.31)*(.0055/d)
            acc=(476. if b.SID=='S1' else 34.)*drag
            wx=rng.uniform(-6.7,6.7)
            wy=rng.choice((-1,1))*rng.uniform(4.9,11.)
            wz=rng.uniform(-3.8,3.8)
            # Use seconds throughout and fractional frames at release.
            # Continue to the shutter handle on both sides of a cut.
            f=b.frame_at(t)
            # Skip an integer sample if Blender would merge it into
            # the release key. Otherwise its tiny first displacement
            # can extrapolate backwards through the preceding shot.
            frames=[f-1.,f]+list(range(max(0,math.ceil(f+.02)),b.N+2))
            for frame in sorted(set(frames)):
                age=max(0.,b.T(frame)-t)
                radial=SII_R+.013+age*vout
                lag=age*(off+age*.5*(acc+(16. if t<160 else 7.7)))
                o.location=(radial*cos(a)-age*side*sin(a),
                            radial*sin(a)+age*side*cos(a),z-lag)
                o.rotation_euler=(wx*age,wy*age,a+wz*age)
                for key in ('location','rotation_euler'):
                    o.keyframe_insert(key,frame=frame)
                if lag>435:
                    break
            for fc in o.animation_data.action.fcurves:
                for pt in fc.keyframe_points:
                    pt.interpolation='LINEAR'
                fc.extrapolation='LINEAR'


def receivers(k):
    # The umbilicals were thrown off to +Y at zero. Leave worn socket lands
    # around the two cryogenic connectors. Third (electrical) remains dark.
    _,y,z=sv.SV_PORTS[4]
    p=k.ii
    oxide=k.mat('Passivated plate','83857A',.50,.51,noise=5)
    wear=k.mat('Coupler land','D2CBBB',.83,.24,noise=3)
    receiver=min(k.find('Receiver',p),key=lambda o:abs(o.location.z-z))
    # Factory receivers are linked. Override just this instance.
    slot=receiver.material_slots[0]
    slot.link='OBJECT'
    slot.material=oxide
    for x in (-.31,0.):
        end=(x,y-.002,z)
        k.cyl('Rubbed flange',end,.137,.018,wear,p,(pi/2,0,0),32,.003)
        k.cyl('Coupling recess',(x,y+.008,z),.104,.005,mat('Seals'),p,(pi/2,0,0),32)
        k.cyl('Poppet',(x,y+.012,z),.069,.009,oxide,p,(pi/2,0,0),32,.003)


def normal_breaks(k):
    """The flat flange of a door and the 6.465 m cone must have different
    loop normals. Cycles can otherwise interpolate end-face normals across
    the entire trapezium. Match both sides of the break between doors."""
    from mathutils import Vector
    for o in k.find('SLA panel'):
        mesh=o.data
        n=len(mesh.vertices)//4-1
        slope=(IVB_R-sv.CSM_DIAMETER/2)/DOOR_RUN
        loops=[]
        for f in mesh.polygons:
            if f.index>=2*n:
                loops.extend([f.normal]*len(f.vertices))
                continue
            sign=1 if f.index<n else -1
            for v in f.vertices:
                x,y,_=mesh.vertices[v].co
                loops.append(Vector((x,y,math.hypot(x,y)*slope)).normalized()*sign)
        mesh.normals_split_custom_set(loops)
        mesh.update()
    # Preserve the distinction between smooth sides and flat caps on
    # simple machined cylinders when exporting normals. Skip the bevels.
    done=set()
    for ob in k.source:
        if ob.type!='MESH' or ob.data in done or ob.modifiers:
            continue
        mesh=ob.data
        done.add(mesh)
        count=len(mesh.polygons)-2
        if (count>8 and len(mesh.vertices)==2*count and
            len(mesh.polygons[-1].vertices)==count and mesh.polygons[0].use_smooth):
            mesh.normals_split_custom_set([n.vector[:] for n in mesh.corner_normals])
            mesh.update()


def height(ob):
    return sum(v.co.z for v in ob.data.vertices)/len(ob.data.vertices)


def axial_normals(mesh):
    """Cylindrical sides. Match the normals across a flush welded joint."""
    mesh.normals_split_custom_set_from_vertices(
        [(v.co.x/math.hypot(v.co.x,v.co.y),v.co.y/math.hypot(v.co.x,v.co.y),0.)
         for v in mesh.vertices])
    mesh.update()


def girths(k):
    """Weld lands in the two broad runs of insulation. Retain factory pitch
    and band meshes. Recess their edges into matching loop cuts in the wall.
    No second surface within the precision of a 95 km optical path."""
    for drum,p,r in ((k.tank,k.ii,SII_R), (k.ivb_tank,k.ivb,IVB_R)):
        body=drum.data
        lo=min(v.co.z for v in body.vertices)
        hi=max(v.co.z for v in body.vertices)
        n=len(body.vertices)//2
        circle=[(cos(tau*i/n),sin(tau*i/n)) for i in range(n)]
        belts=[o for o in k.find('Strake',p)
               if lo+.1 < height(o) < hi-.1 and
               abs(o.data.vertices[-1].co.z-o.data.vertices[0].co.z)<.048]
        edges=[lo]
        joins=[]
        rng=random.Random(SEED+n+int(lo))
        for i,o in enumerate(sorted(belts,key=height)):
            # Two more substantial bonded joins below the forward skirt.
            wide=(p==k.ii and i in BROAD_JOINS)
            z=height(o)
            half=.034 if wide else rng.uniform(.011,.020)
            joins.append((z,half,wide))
            edges.extend((z-half,z+half))
            skin=o.data
            for v in skin.vertices:
                j,t=divmod(v.index,n)
                rad=r+((.00165 if wide else .00065) if j in (1,2) else 0)
                x,y=circle[t]
                v.co=(rad*x,rad*y,z+half*(-1,-.57,.57,1)[j])
            skin.update()
            axial_normals(skin)
        edges.append(hi)
        coords=[(r*x,r*y,z) for z in edges for x,y in circle]
        faces=[(j+t,j+(t+1)%n,j+(t+1)%n+n,j+t+n)
               for j in range(0,len(coords),2*n) for t in range(n)]
        body.clear_geometry()
        body.from_pydata(coords,[],faces)
        body.polygons.foreach_set('use_smooth',[True]*len(faces))
        body.update()
        axial_normals(body)
        finish=tank_coating(drum==k.tank,r,lo,hi,joins)
        # One continuous application over the tank and all its weld lands.
        # Keep the two sides of the UV seam at exactly 0 and 1 respectively.
        for o in [drum]+belts:
            in_place(o,finish)
            me=o.data
            uv=me.uv_layers.new(name="STACK_Wall")
            arr=[]
            for poly in me.polygons:
                t=poly.index%n
                for vi,i in zip(poly.vertices,(t,t+1,t+1,t)):
                    arr.extend((i/n,(me.vertices[vi].co.z-lo)/(hi-lo)))
            uv.data.foreach_set('uv',arr)
            me.update()


def legends(k):
    """The 48 painted letters, following the shared column and letter pitch.
    L23 and L11 show a squarer S and D than the generic type. The centres,
    cap height and 14 mm numerical offset remain those of the factory ink.
    Lay out the stencil in millimetres in the local tangent plane.
    """
    from mathutils import Vector
    from mathutils.geometry import tessellate_polygon
    outlines={
        'U': [[(0,740),(101,740),(101,130),(132,99),(396,99),(427,130),(427,740),
               (528,740),(528,77),(449,0),(80,0),(0,77)]],
        'N': [[(0,0),(0,740),(102,740),(457,193),(457,740),(556,740),
               (556,0),(456,0),(99,552),(99,0)]],
        'I': [[(0,0),(0,740),(100,740),(100,0)]],
        'T': [[(0,740),(562,740),(562,641),(333,641),(333,0),(229,0),
               (229,641),(0,641)]],
        'E': [[(0,740),(489,740),(489,642),(100,642),(100,422),(442,422),
               (442,326),(100,326),(100,99),(489,99),(489,0),(0,0)]],
        'D': [[(0,740),(422,740),(541,627),(541,114),(423,0),(0,0)],
              [(102,641),(102,99),(377,99),(439,159),(439,581),(377,641)]],
        'S': [[(0,667),(72,740),(424,740),(495,670),(495,544),(396,544),
               (396,621),(375,643),(119,643),(98,621),(98,444),(120,422),
               (425,422),(498,350),(498,72),(425,0),(73,0),(0,72),
               (0,195),(99,195),(99,120),(121,98),(377,98),(398,120),
               (398,302),(376,324),(74,324),(0,397)]],
        'A': [[(0,0),(237,740),(358,740),(592,0),(483,0),(425,191),
               (167,191),(108,0)],[(194,286),(398,286),(295,627)]]
    }
    ink=surface(mat('Legend'),sv.LEGEND,.008,.53)
    nt=ink.node_tree
    p=nt.nodes.get('Principled BSDF')
    tc=nt.nodes.new('ShaderNodeTexCoord')
    tc.location=(-883,235)
    tc.object=k.ii
    pigment=nt.nodes.new('ShaderNodeTexNoise')
    pigment.location=(-675,235)
    pigment.inputs['Scale'].default_value=3.8
    pigment.inputs['Detail'].default_value=2.
    colour=nt.nodes.new('ShaderNodeMixRGB')
    colour.location=(-415,240)
    colour.inputs[1].default_value=sv._rgba(sv.LEGEND)
    colour.inputs[2].default_value=sv._rgba('B55343')
    nt.links.new(tc.outputs['Object'],pigment.inputs['Vector'])
    nt.links.new(pigment.outputs[0],colour.inputs[0])
    nt.links.new(colour.outputs[0],p.inputs['Base Color'])
    glyphs={}
    for ch,shape in outlines.items():
        mid=max(x for x,y in shape[0])*.5
        paths=[[Vector(((x-mid)*.001,(y-370)*.001+.043,0.)) for x,y in path]
               for path in shape]
        verts=[v for path in paths for v in path]
        faces=[]
        for i,j,h in tessellate_polygon(paths):
            u,v,w=(verts[q] for q in (i,j,h))
            faces.append((i,j,h) if (v-u).cross(w-u).z>0 else (h,j,i))
        glyphs[ch]=k._geo('Legend '+ch,verts,faces,ink,False)

    for old in k.find('Ink',k.ii):
        name=old.name
        ch=old.data.body
        # Follow the actual angular positions and the shared paint scale.
        letter=k._obj('Paint',glyphs[ch],old.location,old.rotation_euler,k.ii)
        letter['letter']=ch
        letter.visible_shadow=False
        k.source[k.source.index(old)]=letter
        bpy.data.objects.remove(old,do_unlink=True)
        letter.name=name


def polar(r,a,z):
    return r*cos(a),r*sin(a),z


def crown_radius(z):
    # Preserve shared.saturn's paint break at Z69.86, r4.148.
    first,last=SHOULDER
    if z<=TAPER_SPLIT:
        return SII_R+(4.148-SII_R)*(z-first)/(TAPER_SPLIT-first)
    return 4.148+(IVB_R-4.148)*(z-TAPER_SPLIT)/(last-TAPER_SPLIT)


def pressed_sheet(ob,count,profile,depth,tilt,zone):
    """Flutes rolled into the skin. Continuous through a change of paint.
    Compensate for the width of the pixel footprint across the folded ribs
    by rounding the normals. Retain the actual undercuts and cast shadow."""
    mesh=ob.data
    angles=(0.,.085,.19,.38,.485,.57)
    shape=(0.,.20,.95,.95,.20,0.)
    tangents=(-.038,-.17,-.09,.09,.17,.038)
    n=count*len(angles)
    xy=[(tau*(i+d)/count,h,v) for i in range(count)
        for d,h,v in zip(angles,shape,tangents)]
    coords=[]; normals=[]; faces=[]; slots=[]
    for j,(z,r) in enumerate(profile):
        for i,(a,h,v) in enumerate(xy):
            coords.append(polar(r+h*depth,a,z))
            normals.append(polar(1,a+v,tilt))
            if not j: continue
            t=(j-1)*n+i
            u=(j-1)*n+(i+1)%n
            faces.append((t,u,u+n,t+n))
            slots.append(zone(a,(z+profile[j-1][0])*.5))
    mesh.clear_geometry()
    mesh.from_pydata(coords,[],faces)
    mesh.polygons.foreach_set('material_index',slots)
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.update()
    norm=math.sqrt(1+tilt*tilt)
    mesh.normals_split_custom_set_from_vertices([(x/norm,y/norm,z/norm) for x,y,z in normals])
    mesh.update()


def fluting(k):
    # L11, L23: the taper continues under the edge of the black roll
    # pattern. Four angular stations, each with two small diagonal pairs
    # of black marks just below the upper joint. Reconstructed spacing.
    first,last=SHOULDER
    ob=item('Taper')
    crown=item('Taper crown')
    crown.data.materials.append(mat('Roll'))
    def checks(angle,z):
        return int(pi<=angle<7*pi/4)
    def pairs(angle,z):
        if last-.628 < z < last-.10:
            side=1 if z>last-.364 else -1
            a=angle+tau/TAPER_RIBS*.046
            for q in CROWN_TARGETS:
                if 0 < (q-a)*side < PAIR_PITCH:
                    return 1
        return 0
    tilt=(SII_R-IVB_R)/(last-first)
    for sheet,heights,paint in ((ob,(first,TAPER_SPLIT),checks),
            (crown,(TAPER_SPLIT,last-.628,last-.364,last-.10,last),pairs)):
        pressed_sheet(sheet,TAPER_RIBS,[(z,crown_radius(z)) for z in heights],.016,tilt,paint)
    # The roll stripe starts on the fluted skirt. The instrument unit
    # proper (a smooth, uninterrupted band) starts another 1.373 m up.
    pressed_sheet(item('Roll band'),IVB_RIBS,[(83.41,3.296),(b.IU_BASE,3.296)],
                  .021,0.,lambda a,z:0)
    # Soft shoulders on the finer factory flutes. There are almost two
    # pixels per pitch on the near side and many pitches across a pixel
    # at the horizon. Retain the physical .028 m depth and the dark roots.
    for label in ('Flange','Aft skirt','Crossbelt','Forward skirt'):
        for obj in k.find(label):
            me=obj.data
            normals=[]
            for v in me.vertices:
                tilt=(-.045,-.23,.23,.045)[v.index%4]
                a=math.atan2(v.co.y,v.co.x)+tilt
                normals.append((cos(a),sin(a),0.))
            me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
            me.normals_split_custom_set_from_vertices(normals)
            me.update()


def flute_roots(k):
    """Return less light from the sheltered flats of the flutes. The press
    marks stay regular even where the colour of the roll pattern changes."""
    roots={}
    for name,n in (('Flange',4),('Aft skirt',4),('Crossbelt',4),('Forward skirt',4),
                   ('Roll band',6),('Taper',6),('Taper crown',6)):
        for drum in k.source:
            if drum.name.split('.')[0]!=k._name(name):
                continue
            me=drum.data
            size=len(me.materials)
            for finish in list(me.materials):
                if finish not in roots:
                    dark=finish.diffuse_color[0]<.08
                    m=finish.copy()
                    m.name=finish.name+' in folds'
                    f=.76 if dark else .880
                    m.diffuse_color=tuple(v*f for v in finish.diffuse_color[:3])+(1.,)
                    bs=m.node_tree.nodes.get('Principled BSDF')
                    bs.inputs['Base Color'].default_value=m.diffuse_color
                    bs.inputs['Specular IOR Level'].default_value=.336 if dark else .413
                    bs.inputs['Coat Weight'].default_value*=.81
                    roots[finish]=m
                me.materials.append(roots[finish])
            for poly in me.polygons:
                if poly.index%n==n-1:
                    poly.material_index+=size
            me.update()


def roll_seats(k):
    """Under the four main flanges the rolled-in edges differ by a few mm.
    Close their backs against the drum and fit a dull grey sealing strip on
    the sheltered side. Let the strakes cast their own shadows."""
    seat=k.mat('Girth bedding','A7A59A',.09,.63)
    for i,(z,h) in enumerate(STRIPES):
        p,r=(k.ii,SII_R) if z<b.TAPER_START else (k.ivb,IVB_R)
        ob=min(k.find('Strake',p),key=lambda o:abs(height(o)-z))
        mesh=ob.data
        n=len(mesh.vertices)//4
        r1=mesh.vertices[n].co.x
        s=(.004,.011,.006,.009)[i]
        lip=(.012,.017,.009,.014)[i]
        profile=((r-.017,-h/2-s),(r1-lip,-h/2-.2*s),
                 (r1,-h/2+lip),(r1,h/2-lip),(r-.016,h/2))
        vertices=[polar(rad,tau*j/n,z+w) for rad,w in profile for j in range(n)]
        faces=[(m+j,m+(j+1)%n,m+(j+1)%n+n,m+j+n)
               for m in range(0,len(vertices)-n,n) for j in range(n)]
        mesh.clear_geometry()
        mesh.from_pydata(vertices,[],faces)
        mesh.materials.append(seat)
        for f in mesh.polygons:
            f.material_index=1 if f.index<n else 0
            f.use_smooth=True
        mesh.update()
        normals=[]
        for ang in (-1.24,-.97,-.27,.19,1.22):
            normals.extend(polar(cos(ang),tau*j/n,sin(ang)) for j in range(n))
        mesh.normals_split_custom_set_from_vertices(normals)
        mesh.update()


def lagging_map(is_ii,r,lo,hi,joins):
    """Build a packed, cylindrical coating map in physical coordinates.
    R is the value of the paint batch, G absorption by residue, B relief.
    The two broad laps are visible in L11. The finer joins are mostly lost
    through the tracking telescope. Runs start at the fittings or a joint.
    """
    import numpy as np
    width,height=(1536,800) if is_ii else (1024,400)
    rng=np.random.default_rng(SEED+width)
    length=tau*r
    along=(np.arange(width)+.5)/width
    z=lo+(hi-lo)*(np.arange(height)[:,None]+.5)/height
    data=np.ones((height,width,4),np.float32)
    value,soil,relief=(data[:,:,i] for i in range(3))
    value.fill(.5)
    soil.fill(0.)
    relief.fill(.42)
    def periodic(count):
        d=rng.standard_normal(count)
        return np.interp(along*count,np.arange(count+1),np.r_[d,d[0]])

    # Rectangular sheets with staggered longitudinal lap joints. The low
    # contrast leaves the full height and curve of the barrel legible.
    count=10 if is_ii else 7
    edges=[lo]+[j[0] for j in joins]+[hi]
    for i,(start,end) in enumerate(zip(edges,edges[1:])):
        mask=(z[:,0]>=start)&(z[:,0]<end)
        a=along*count+rng.uniform(-.24,.24)+.48*(i%2)
        shift=rng.uniform(-.028,.028,count)
        changed=rng.random(count)<.40
        shift[changed]+=rng.choice([-1.,1.],changed.sum())*rng.uniform(.053,.112,changed.sum())
        value[mask]+=shift[np.floor(a).astype(int)%count]
        line=np.abs(a-np.round(a))*length/count
        strength=rng.uniform(.05,.39,count)[np.round(a).astype(int)%count]
        lip=strength*np.exp(-.5*(line/.022)**2)
        relief[mask]+=lip*.55
        soil[mask]+=lip*.18
    for level,span,wide in joins:
        off=z-level-.003*periodic(110)
        contrast=np.clip(.65+.25*periodic(9)+.14*periodic(49),.16,1.33)
        lap=np.exp(-.5*(off/(.91*span))**2)*contrast
        edge=np.exp(-.5*((off+span)/.021)**2)*contrast
        relief+=lap*(.41 if wide else .17)
        value+=lap*(.20 if wide else .08)
        soil+=edge*(.31 if wide else .119)
    # L11 shows a step where an axial patch terminates on a broader
    # bonded lap. Use actual arc lengths on the barrel. It is the same
    # top coat, picked out at the folds by a shallow change of normal.
    if is_ii:
        for number,bearing,w,h in ((2,-42,.69,1.01),(6,-49,.55,1.18),
                                   (6,-103,.51,.53),(2,126,.71,.82),
                                   (6,157,.57,1.03)):
            level=joins[number][0]
            dx=((along-bearing/360.+.5)%1.-.5)*length
            xmask=np.abs(dx)<w*.5+.14
            edge=np.maximum(np.abs(dx[xmask])-.5*w,np.abs(z-level-h*.5)-.5*h)
            patch=np.clip(.5-edge/.049,0.,1.)
            rim=np.exp(-.5*(edge/.022)**2)
            value[:,xmask]+=patch*.071
            relief[:,xmask]+=patch*.233+rim*.297
            soil[:,xmask]+=rim*.164
        # The top and bottom edges of each scarf do not run all the way
        # round at the same strength. The shadow line ends at a butt joint.
        for number,bearing,l in ((2,-74,4.25),(6,-30,5.13)):
            level=joins[number][0]
            dx=((along-bearing/360.+.5)%1.-.5)*length
            span=np.clip((l*.5-np.abs(dx))/.065+.5,0,1)
            lip=span*np.exp(-.5*((z-level-.061)/.032)**2)
            relief+=.257*lip
            value+=.17*lip
            soil+=.135*span*np.exp(-.5*((z-level+.048)/.025)**2)
    # A sheltered shoulder retains discolouration just under the flanges.
    patina=np.clip(.88+.18*periodic(14)+.15*periodic(80),.25,1.4)
    soil+=patina*(.12*np.exp(-(hi-z)/.154)+.071*np.exp(-(z-lo)/.36))
    # Two distinct drains with small satellite trails. Elsewhere only a
    # few faint traces downstream of a seam or fairing. No random dirt.
    drain,_,drop=DRAINAGE[0 if is_ii else 1]
    def trace(deg,top,tail,sigma,strength):
        dx=((along-deg/360.+.5)%1.-.5)*length
        keep=np.abs(dx)<sigma*5+.1
        dz=top-z
        y=np.clip(dz/tail,0,1)
        run=(1-y)**1.6*np.clip(1+dz/.039,0.,1.)
        dx=dx[keep]+y*rng.uniform(-.034,.034)+rng.normal(0,.002,z.shape)
        w=sigma*(1.-y*.54)*np.clip(1+rng.normal(0.,.055,z.shape),.78,1.22)
        soil[:,keep]+=strength*run*np.exp(-.5*(dx/w)**2)
    trace(drain,hi,drop*1.78,.071,.34)
    trace(drain+.77,hi-.014,drop*1.29,.019,.18)
    trace(drain-.84,hi,drop*.81,.026,.135)
    for j in range(11 if is_ii else 6):
        az=rng.uniform(-180,180)
        start=hi if j%3 else rng.choice(edges[2:-1])
        for d in range(1+j%4):
            trace(az+rng.normal(0,1.22),start,rng.uniform(1.,3.87),
                  rng.uniform(.018,.066),rng.uniform(.088,.179))
    np.clip(data,0.,1.,out=data)
    name='STACK_'+('SII' if is_ii else 'SIVB')+' coating'
    image=bpy.data.images.new(name,width=width,height=height,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(data.ravel())
    image.update()
    image.pack()
    return image


def tank_coating(is_ii,r,lo,hi,joins):
    """Warm spray insulation on S-II. A cooler finish on the smaller drum.
    Let the light separate the raised laps from the very faint tape edges."""
    paint='Tank insulation' if is_ii else 'IVB insulation'
    color='EAE5D6' if is_ii else 'E5E8E7'
    m=aged(mat('Enamel'),paint,color,.012,.442 if is_ii else .397,.165,.93,.131)
    nt=m.node_tree
    def node(kind,name,x,y):
        v=nt.nodes.new('ShaderNode'+kind)
        v.name=v.label=name
        v.location=(x,y)
        return v
    link=nt.links.new
    bs=nt.nodes.get('Principled BSDF')
    xyz=next(n for n in nt.nodes if n.type=='TEX_COORD')
    xyz.location=(-1630,370)
    texture=next(n for n in nt.nodes if n.type=='TEX_NOISE')
    texture.location=(-1130,-220)
    rolled=node('VectorMath','Spray direction',-1380,-225)
    rolled.operation='MULTIPLY'
    rolled.inputs[1].default_value=(1.29,1.29,.49)
    link(xyz.outputs['Object'],rolled.inputs[0])
    link(rolled.outputs[0],texture.inputs['Vector'])
    for n in nt.nodes:
        if n.type=='MAP_RANGE':
            n.location=(-760,-96)
    sheet=node('TexImage','Applied insulation',-1360,596)
    sheet.image=lagging_map(is_ii,r,lo,hi,joins)
    sheet.extension='EXTEND'
    link(xyz.outputs['UV'],sheet.inputs[0])
    samples=node('SeparateColor','Paint, deposits, laps',-1000,570)
    link(sheet.outputs[0],samples.inputs[0])
    batch=node('Math','Spray overlaps',-821,710)
    batch.operation='MULTIPLY_ADD'
    batch.inputs[1].default_value=.52
    link(texture.outputs[0],batch.inputs[0])
    link(samples.outputs[0],batch.inputs[2])
    centre=node('Math','Batch tone',-625,717)
    centre.operation='SUBTRACT'
    centre.inputs[1].default_value=.26
    link(batch.outputs[0],centre.inputs[0])
    prime=node('MixRGB','Insulation seal coat',-414,647)
    prime.inputs[1].default_value=sv._rgba('D4CCBA' if is_ii else 'C7CFD1')
    prime.inputs[2].default_value=sv._rgba('FFF9EC' if is_ii else 'FCFFFD')
    link(centre.outputs[0],prime.inputs[0])
    tint=node('MixRGB','Pad runoff',-211,533)
    link(samples.outputs[1],tint.inputs[0])
    link(prime.outputs[0],tint.inputs[1])
    tint.inputs[2].default_value=sv._rgba('817766')
    link(tint.outputs[0],bs.inputs['Base Color'])
    height=node('Math','Paint and cloth',-596,-250)
    height.operation='MULTIPLY_ADD'
    height.inputs[1].default_value=.39
    link(texture.outputs[0],height.inputs[0])
    link(samples.outputs[2],height.inputs[2])
    bump=node('Bump','Lap relief',-305,-150)
    bump.inputs['Distance'].default_value=.0092
    bump.inputs['Strength'].default_value=.61
    link(height.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    brush=node('Tangent','Cylindrical brush',-305,-390)
    brush.direction_type='RADIAL'
    brush.axis='Z'
    link(brush.outputs[0],bs.inputs['Tangent'])
    bs.inputs['Anisotropic'].default_value=.814 if is_ii else .66
    bs.inputs['Anisotropic Rotation'].default_value=.25
    return m


def heads(k,p,sites,finish):
    """Shallow captive heads. The hex flats share one mounting face."""
    vv=[]; ff=[]
    for x,y,z,r,phase in sites:
        n=len(vv)
        for u,rad in ((-.006,r),(.006,.89*r)):
            vv.extend((x+u,y+rad*cos(phase+i*tau/6),z+rad*sin(phase+i*tau/6))
                      for i in range(6))
        for i in range(6):
            v=n+i
            w=n+(i+1)%6
            ff.append((v,w,w+6,v+6))
        ff.append(tuple(range(n+6,n+12)))
    k.mesh('Captive heads',vv,ff,finish,p)


def chase_cover(k):
    """Four fairings carry the insulated feed runs over the check.
    Fold the cover back over a thin fixing flange and lap two casings
    over one another at the equipment break. Local X points outward."""
    rng=random.Random(SEED)
    # Normalized width and depth. Foot and captive screws on the flat.
    crown=((-1.,.16),(-.94,.37),(-.79,.64),(-.47,.91),(0.,1.),
           (.47,.91),(.79,.64),(.94,.37),(1.,.16))
    warm=mat('Cream topcoat')
    seal=k.mat('Fairing hem','B1AB9D',.18,.49,noise=1.8)
    shoe=k.mat('Coupling saddle','8C9190',.57,.39,noise=4.2)
    satin=k.mat('Cover binding','CECABC',.25,.49,noise=2.2)
    alloy=k.mat('Quarter turns','858581',.50,.4)
    for c in k.find('Conduit',k.ii):
        # Leave the original receiver at station II clear.
        # Tuck the corners of the enclosed rectangular race behind the
        # curved cover at the two ends. Keep its station and its splice
        # fasteners. Otherwise its corners form a second forked nose.
        race=next(o for o in c.children if o.name.startswith('STACK_Fairing'))
        for v in race.data.vertices:
            v.co.y*=.55
            if v.co.x>0:
                v.co.x*=.74
        race.data.update()
        socket=c.location.y>5.
        w=rng.uniform(.985,1.015)
        profile=((47.75,.178,.071),(48.19,.184,.156),(48.73,.234,.166),
                 (49.03,.296,.190),(49.29,.394,.199),(50.37,.428,.205),
                 (51.32,.398,.202),(51.355,.400,.209),(51.407,.4,.208),
                 (51.428,.395,.199),(52.22,.327,.193),
                 (52.66,.282,.142 if socket else .18),
                 (53.34,.191,.137 if socket else .17),
                 (53.72,.148,.106),(53.89,.085,.051),(53.97,.028,.017))
        verts=[]; faces=[]; mats=[]
        def foot(side,width):
            size=min(1.,width/.17)
            return [(x,(width+d*size)*side)
                    for x,d in ((-.057,.087),(.008,.087),(.023,.072),(.023,.008))]
        for j,(z,width,h) in enumerate(profile):
            a=width*w
            cross=foot(-1,a)+[(f*h,a*u) for u,f in crown]+foot(1,a)[::-1]
            n=len(cross)
            for i,(x,y) in enumerate(cross):
                verts.append((x-y*y/(2*SII_R),y,z))
                if not j:continue
                l=(j-1)*n+i; t=(j-1)*n+(i+1)%n
                faces.append((l,t,t+n,l+n))
                if i in (0,1,3,12,14,15):
                    mats.append(2)
                elif j in (7,8,9) or i in (2,13):
                    mats.append(3)
                else:
                    mats.append(int(j<7))
        faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
        mats.extend([1,0])
        o=k.mesh('Feed tunnel cover',verts,faces,mat('Enamel'),c)
        for m in (warm,seal,satin):
            o.data.materials.append(m)
        for f,mi in zip(o.data.polygons,mats):
            f.use_smooth=f.index<len(faces)-2 and 4<=f.index%n<12
            f.material_index=mi
        o.data.update()
        o.data.normals_split_custom_set([n.vector[:] for n in o.data.corner_normals])
        seats=[]
        for j in range(24):
            z=48.011+j*.238
            lo,hi=next((a,b) for a,b in zip(profile,profile[1:]) if a[0]<=z<b[0])
            a=lo[1]+(hi[1]-lo[1])*(z-lo[0])/(hi[0]-lo[0])
            y=a*w+.043
            for sign in (-1,1):
                seats.append((.027-y*y/(2*SII_R),sign*y,z,.017,rng.random()))
        # An oval-corner inspection cap on the crown. Thin reveal and
        # six quarter turns hold the white cover down on its darker seat.
        k.box('Chase recess',(.193,0,50.47),(.044,.342,.554),seal,c,bevel=.021)
        k.box('Chase hatch',(.213,0,50.47),(.036,.29,.505),warm,c,bevel=.017)
        for side in (-1,1):
            for dz in (-.198,0,.198):
                seats.append((.234,.101*side,50.47+dz,.018,rng.random()))
        heads(k,c,seats,alloy)
        k.box('Break shoe',(.057,0,47.881),(.15,.42,.216),shoe,c,bevel=.026)
        k.box('Break tongue',(.133,0,47.885),(.037,.32,.183),satin,c,bevel=.014)
        for side in (-1,1):
            k.cyl('Catch',(.152,side*.104,47.885),.030,.013,alloy,c,(0,pi/2,0),8)


def cut_detail(k):
    """Seat a shadowed spline behind the rolled edge of the forward joint.
    Retain the flutes and dark transverse stripe. Keep the lower groove
    clear of the separate moving sleeve at the common cut station."""
    seat=k.mat('Cut face','77766D',.37,.55)
    low=min(k.find('Strake',k.ii),key=lambda o:abs(height(o)-47.69))
    me=low.data
    me.materials.append(seat)
    n=len(me.vertices)//4
    for v in me.vertices:
        j,i=divmod(v.index,n)
        v.co=polar((5.036,5.077,5.076,5.038)[j],tau*i/n,
                   (b.SEAM+.001,47.668,47.72,47.742)[j])
    for f in me.polygons:
        f.material_index=int(f.index<n)
        f.use_smooth=True
    normals=[polar(cos(rot),tau*i/n,sin(rot)) for rot in (-1.04,-.34,.15,1.03) for i in range(n)]
    me.update()
    me.normals_split_custom_set_from_vertices(normals)
    # A low rolled land sits under the residual ice. Fully seat the
    # underside so light cannot pass behind the raised strip.
    band=min(k.find('Strake',k.ii),key=lambda o:abs(height(o)-49.89))
    me=band.data
    n=len(me.vertices)//4
    for v in me.vertices:
        j,i=divmod(v.index,n)
        v.co=polar((5.024,5.044,5.044,5.023)[j],tau*i/n,
                   (49.853,49.876,49.904,49.926)[j])
    me.update()
    normals=[polar(cos(rot),tau*i/n,sin(rot)) for rot in (-.47,-.13,.1,.43) for i in range(n)]
    me.normals_split_custom_set_from_vertices(normals)
    # Keep the existing fastener heads flush on the shallower land.
    studs=min(k.find('Studs',k.ii),key=lambda o:abs(height(o)-49.89))
    for v in studs.data.vertices:
        v.co.x*=5.044/5.058
        v.co.y*=5.044/5.058
    studs.data.update()


def drain_tabs(k):
    """Two small service blanks recessed in a pressed channel at the head
    of each runoff trace. Their positions on the two skirts are inferred."""
    dull=mat('Passivated plate')
    for i,((angle,z,_),p,r) in enumerate(zip(DRAINAGE,(k.ii,k.ivb),(SII_R,IVB_R))):
        a=radians(angle)
        width=(.44,.29)[i]
        level=z+(.63,.52)[i]
        k.box('Skirt blank',polar(r+.024,a,level),(.085,width,.57),mat('Stringers'),p,(0,0,a),.025)
        k.box('Flush cap',polar(r+.070,a,level+.049),(.025,width*.72,.32),mat('Enamel'),p,(0,0,a),.012)
        k.rod('Drain',polar(r+.064,a,level-.141),polar(r+.082,a,level-.15),.055,dull,p,n=12)
        k.rod('Drain bore',polar(r+.08,a,level-.148),polar(r+.087,a,level-.151),.034,mat('Throat'),p,n=12)


def shoulder_hardware(k):
    """Clamps, blowout covers and tangent boots around the tapered stage
    adapter. The four retros are already in shared.saturn; nothing here
    fires in E. The dark diagonal fiducials belong to the same skin."""
    from mathutils import Vector
    shell=mat('Stringers')
    coat=mat('Enamel')
    dull=mat('Titanium')
    band=mat('Cover binding')
    gasket=mat('Fairing hem')
    pin=mat('Quarter turns')
    lean=math.atan((SII_R-IVB_R)/(SHOULDER[1]-SHOULDER[0]))
    for i in range(QUADRANTS):
        a=tau*i/QUADRANTS+pi/4
        p=Vector(polar(4.256,a,70.02))
        end=Vector(polar(3.597,a,72.197))
        direction=(end-p).normalized()
        for d in (.259,1.766):
            z=p.z+d*direction.z
            shoe=k.box('Retro saddle',polar(crown_radius(z)+.015,a,z),
                       (.093,.536,.218),band,k.ii,(0,-lean,a),.022)
            k.rod('Retro band',p+direction*(d-.038),p+direction*(d+.038),.194,dull,k.ii,n=20)
            for sign in (1.,-1.):
                k.box('Clamp heel',(.070,.182*sign,0.),(.086,.071,.090),gasket,shoe,bevel=.013)
                k.cyl('Clamp nut',(.054,.222*sign,0.),.024,.026,pin,shoe,(0,pi/2,0),8)

        k.rod('Retro foot',polar(crown_radius(69.64)+.016,a,69.64),
              p+direction*.018,.035,coat,k.ii,n=18,r2=.178)
        k.rod('Retro closure',polar(3.551,a,72.358),polar(3.548,a,72.369),
              .114,mat('Throat'),k.ii,n=18)
        # Raised covers bridging the paint break. White ears in the
        # reference lead toward paired black marks just below the cut.
        a-=pi/4
        low=TAPER_SPLIT-.847
        mid=TAPER_SPLIT-.156
        top=TAPER_SPLIT+.193
        # Folded flange at the base of each white teardrop.
        h=mid-.137
        k.box('Boot seat',polar(crown_radius(h)+.004,a,h),(.074,.265,.850),
              band,k.ii,(0,-lean,a),.035)
        k.rod('Conical boot',polar(crown_radius(low),a,low),
              polar(crown_radius(mid)+.106,a,mid),.057,coat,k.ii,n=16,r2=.149)
        k.rod('Boot shoulder',polar(crown_radius(mid)+.106,a,mid-.008),
              polar(crown_radius(top),a,top),.151,shell,k.ii,n=16,r2=.047)


def ivb_ullage(k):
    """Carried forward for second separation. FACTS 85, L11 as a guide
    to size, clocking and inclination on the S-IVB aft skirt. Inert here."""
    coat=mat('Enamel')
    alloy=mat('Titanium')
    for a in ULLAGE_AZ:
        p=k.empty('S-IVB ullage mount',polar(IVB_R,a,b.TAPER_END),(0,0,a),k.ivb)
        k.box('Case seat',(.070,0,.855),(.15,.297,1.158),mat('Stringers'),p,bevel=.028)
        k.rod('Ullage casing',(.253,0,.434),(.171,0,1.577),.128,coat,p,n=20)
        k.rod('Case dome',(.171,0,1.568),(.164,0,1.68),.129,coat,p,n=20,r2=.078)
        k.rod('Ullage skirt',(.340,0,.169),(.253,0,.453),.084,alloy,p,n=20,r2=.117)
        k.rod('Ullage nozzle',(.401,0,.047),(.34,0,.182),.134,mat('Stringers'),p,n=20,r2=.078)
        k.rod('Ullage cover',(.404,0,.041),(.40,0,.055),.099,mat('Nozzle'),p,n=20)
        for d in (.57,1.38):
            x=.253-(d-.434)*.072
            k.rod('Release strap',(x+.002,0,d-.03),(x-.002,0,d+.03),.143,alloy,p,n=16)


def aps(k):
    """The two box fairings on the silhouette are fixed auxiliary pods,
    wider and deeper than the unburnt cases that will release later."""
    alloy=mat('Titanium')
    panel=mat('Stringers')
    for p in k.find('Auxiliary unit',k.ivb):
        # Edge of a removable cover, returns on the flanks, two broad
        # attachment battens. Keep the existing jet outlets clear.
        for dz in (-.618,.608):
            k.box('APS foot',(.069,0,dz),(.198,.829,.094),alloy,p,bevel=.016)
        for side in (-1.,1.):
            k.box('APS gasket',(.239,.394*side,.318),(.278,.028,.578),alloy,p,bevel=.012)
            k.box('APS access',(.239,.410*side,.310),(.254,.023,.523),panel,p,bevel=.011)
            k.box('APS heel',(.252,.394*side,-.458),(.26,.029,.30),panel,p,bevel=.012)
        k.rod('Settling port',(.253,0,-1.063),(.253,0,-1.057),.080,mat('Throat'),p,n=16)


def upper_fittings(k):
    """Retain a solid black IU. Seat the eight aerial bases on the last
    fluted course of the forward skirt directly below it."""
    cover=mat('Cream topcoat')
    seal=mat('Coupling saddle')
    pin=mat('Quarter turns')
    # The liner is at 3.269. Keep its internal channel returns 18 mm
    # below the outside panel. At the old 1 mm clearance the back of the
    # hoop at 86.52 broke through the collar at telescope distances.
    for channel in k.find('Channel',k.ivb):
        if height(channel)<84.4:
            continue
        for v in channel.data.vertices:
            radius=math.hypot(v.co.x,v.co.y)
            if radius>3.29:
                v.co.x*=3.282/radius
                v.co.y*=3.282/radius
        channel.data.update()
    for i,base in enumerate(k.find('IU plate',k.ivb)):
        k.box('Aerial backing',(-.028,0,-.01),(.029,.378,.489),seal,base,bevel=.013)
        if i in (1,4,7):
            slot=base.material_slots[0]
            slot.link='OBJECT'
            slot.material=cover
        for side in (-1,1):
            k.cyl('Aerial screw',(.035,.11*side,.157),.020,.016,pin,base,(0,pi/2,0),8)
    for chase in k.find('Conduit',k.ivb):
        for j in (0,2,5):
            z=72.813+.90+1.8*j
            k.box('Race clamp',(.091,0,z),(.167,.247,.068),seal,chase,bevel=.013)
            k.box('Keeper',(.147,0,z),(.065,.173,.044),cover,chase,bevel=.009)
        k.box('Line cover',(.147,0,78.96),(.049,.161,.676),mat('Cover binding'),chase,bevel=.021)
        k.box('Line latch',(.175,0,79.204),(.018,.116,.086),pin,chase,bevel=.008)


def satin_service_module(k):
    """Brushed sheet (L11, LOOK 04) has an elongated, split reflection.
    Local radial tangent is independent of vehicle attitude. A second
    finish on a few panels slightly interrupts the grazing silver line."""
    for name,grain,direction in (('CSM.Brushed shell',.876,.132),
                                  ('CSM.Anodized sheet',.69,.207)):
        m=mat(name)
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.inputs['Anisotropic'].default_value=grain
        p.inputs['Anisotropic Rotation'].default_value=direction
        t=nt.nodes.new('ShaderNodeTangent')
        t.label='Drum grain'
        t.location=(-370,-215)
        t.direction_type='RADIAL'
        t.axis='Z'
        nt.links.new(t.outputs[0],p.inputs['Tangent'])


def sla_joints(k):
    """Service ends of four closed door seams. The eight factory beads are
    in coincident pairs. Separate each pair by the width of the seal."""
    satin=mat('Radiator alloy')
    alloy=mat('Titanium')
    lean=math.atan((IVB_R-sv.CSM_DIAMETER/2)/DOOR_RUN)
    for j in k.find('Joint'):
        side=1 if j.location.x>0 else -1
        j.location.x-=side*.016
        j.location.y-=.016
        # Narrow metallic seal over each pyrotechnic cut.
        j.material_slots[0].link='OBJECT'
        j.material_slots[0].material=satin if side>0 else mat('Stringers')
    for panel in k.find('Honeycomb'):
        for z in (.135,DOOR_RUN-.182):
            r=IVB_R-z*math.tan(lean)
            a=-pi/4
            tab=k.box('Door seam keeper',polar(r+.037,a,z),(.070,.159,.212),
                      alloy,panel,(0,-lean,a),.019)
            k.cyl('Keeper bolt',(.042,0,.034),.032,.029,mat('BrightMetal'),tab,(0,pi/2,0),n=8)


def launch_tower(k):
    """Seat the four truss legs on the boost cover and bridge their top
    ends under the aft skirt of the escape motor. All follow the LES."""
    from mathutils import Vector
    enamel=mat('Enamel')
    sleeve=mat('Stringers')
    alloy=mat('Titanium')
    for i in range(QUADRANTS):
        a=i*tau/QUADRANTS+pi/4
        def leg(z):
            return Vector(polar(1.03-(z-100.532)*.093,a,z))
        # Protective fairing around the base of each leg on the BPC.
        k.rod('Tower foot pad',leg(100.345),leg(100.592),.140,sleeve,k.les,n=16,r2=.112)
        k.rod('Tower shoe',leg(100.585),leg(100.676),.113,alloy,k.les,n=16,r2=.071)
        for z in (101.387,102.263):
            k.rod('Truss splice',leg(z-.065),leg(z+.075),.072,sleeve,k.les,n=12)
        k.rod('Top ferrule',leg(103.806),leg(103.965),.069,alloy,k.les,n=16,r2=.085)
        k.rod('Fairing anchor',leg(103.926),leg(103.998),.091,enamel,k.les,n=16)
    # One narrow outer cable cover and two folded canard covers. Flush
    # throughout this climb. Do not cover or lengthen the pressure probe.
    for a in (0.,pi):
        k.box('Stowed canard',polar(.321,a,109.069),(.067,.240,.66),sleeve,k.les,(0,0,a),.025)
    # Each band is shared geometry at an existing motor joint.
    for band in k.find('Strake',k.les):
        if height(band)>104.5:
            in_place(band,mat('Cover binding'))
    k.rod('Motor trunk',polar(.333,-pi/2,104.54),polar(.333,-pi/2,109.9),
          .027,sleeve,k.les,n=12)


def rough_scatter():
    """Broad cool return at grazing angles from the fibre-filled coatings.
    Use the same physical response on both lit and unlit sides of the rocket."""
    for label,weight,diffuse in (('Enamel',.215,.165),('Cream topcoat',.198,.21),
                                ('Adapter enamel',.138,.30),
                                ('Stringers',.185,.22),('CSM.Glass cloth',.275,.28),
                                ('Tank insulation',.142,.295),('IVB insulation',.18,.221)):
        m=mat(label)
        bs=m.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Sheen Weight'].default_value=weight
        bs.inputs['Sheen Roughness'].default_value=.48
        bs.inputs['Sheen Tint'].default_value=(.66,.82,1.,1.)
        bs.inputs['Diffuse Roughness'].default_value=diffuse


def thermal_boot(k):
    """Re-profile the factory's five linked heat curtains in place. The
    nozzle assemblies below them are separate, owned by BELLS. Fold pitch
    and self-shadow inside the base are inferred. Retain both clamp planes."""
    entries=k.find('Gimbal bellows',k.ii)
    for mesh in {o.data for o in entries}:
        lo=min(v.co.z for v in mesh.vertices)
        hi=max(v.co.z for v in mesh.vertices)
        n=len(mesh.vertices)//2
        radii=[math.hypot(mesh.vertices[i].co.x,mesh.vertices[i].co.y) for i in (0,n)]
        profile=[(lo,0.),(lo+.048,0.)]
        for i in range(BOOT_FOLDS):
            d=lo+.052+i*.069
            profile.extend(((d,-.024),(d+.028,.016),(d+.044,.018)))
        profile.extend(((hi-.049,-.019),(hi-.024,.0),(hi,0.)))
        vv=[]
        for z,rise in profile:
            r=radii[0]+rise+(radii[1]-radii[0])*(z-lo)/(hi-lo)
            vv.extend(polar(r,tau*j/n,z) for j in range(n))
        ff=[(v+j,v+(j+1)%n,v+(j+1)%n+n,v+j+n)
            for v in range(0,len(vv)-n,n) for j in range(n)]
        ff.extend([tuple(reversed(range(n))),tuple(range(len(vv)-n,len(vv)))])
        mesh.clear_geometry()
        mesh.from_pydata(vv,[],ff)
        mesh.polygons.foreach_set('use_smooth',[True]*(len(ff)-2)+[False,False])
        mesh.update()
        mesh.normals_split_custom_set([n.vector[:] for n in mesh.corner_normals])
        mesh.update()


def black_finish():
    # Retain the paint at the skirt seam. On the instrument unit and
    # taper, soft low-angle scatter gives the curved check a shoulder.
    for label,ior,coat,sheen in (('IU black',1.63,.226,.107),('Roll enamel',1.535,.117,.032)):
        p=mat(label).node_tree.nodes.get('Principled BSDF')
        p.inputs['IOR'].default_value=ior
        p.inputs['Coat Weight'].default_value=coat
        p.inputs['Coat Roughness'].default_value=.34
        p.inputs['Sheen Weight'].default_value=sheen
        p.inputs['Sheen Tint'].default_value=(.50,.60,.70,1.)
        p.inputs['Sheen Roughness'].default_value=.48


def build():
    k=Tools()
    finishes(k)
    normal_breaks(k)
    # Stage skins and retained engine mounts.
    margins(k)
    spall(k)
    girths(k)
    legends(k)
    fluting(k)
    flute_roots(k)
    roll_seats(k)
    cut_detail(k)
    thermal_boot(k)
    # Fittings at the S-II and S-IVB stations.
    receivers(k)
    chase_cover(k)
    drain_tabs(k)
    shoulder_hardware(k)
    ivb_ullage(k)
    aps(k)
    upper_fittings(k)
    # Columbia stays closed and the LES remains fitted.
    sla_joints(k)
    launch_tower(k)
    # Finishes follow their own parts through the flight.
    satin_service_module(k)
    rough_scatter()
    black_finish()
