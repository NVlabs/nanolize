"""Where it lands. Drift with the bulb, across the little basin."""
import sys
import bpy
from mathutils import Vector
import craft, filmlook

def track(camera):
    camera.animation_data_clear()
    data = camera.data
    data.animation_data_clear()
    data.lens = 60.5
    for f, pos, aim in [
        (1, (1.490,-4.097,1.087), (1.259,-3.651,.652)),
        (120,(1.478,-4.110,1.085), (1.261,-3.652,.652))]:
        camera.location = pos
        delta = Vector(aim) - Vector(pos)
        camera.rotation_euler = delta.to_track_quat('-Z','Y').to_euler()
        camera.keyframe_insert('location',frame=f)
        camera.keyframe_insert('rotation_euler',frame=f)
        data.dof.focus_distance = delta.length - .007
        data.keyframe_insert('dof.focus_distance',frame=f)
    # A slight tremor on a braced camera.
    craft.sway(camera,'rotation_euler',0,.00046,37,310,120)
    craft.sway(camera,'rotation_euler',2,.00055,29,312,120)
    for ob in (camera,data):
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points: k.interpolation='LINEAR'
    filmlook.dof(camera,'close',11)
    # Stop down two more stops for macro, keeping flower, splash and print together.
    data.dof.aperture_fstop = 22
    data.dof.aperture_blades = 9

def strip(name, pos, aim, color, watts, w, h):
    light=bpy.data.lights.new('S3_'+name,'AREA')
    ob=bpy.data.objects.new(light.name,light)
    bpy.context.scene.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    light.color=color
    light.energy=watts
    light.shape='RECTANGLE'
    light.size=w
    light.size_y=h
    light.cycles.max_bounces = 1
    return ob

def lighting(scene):
    scene.view_settings.exposure -= .20
    pear=bpy.data.objects.get("FRAME_LAMP_Pear")
    if pear and pear.type=='LIGHT':
        pear.data.exposure -= .57
        pear.data.shadow_soft_size = .023
        pear.data.color=(1.,.385,.122)
    # Side light from the opening at the end of the canvas.
    strip('Rain light',(1.84,-3.409,.852),(1.32,-3.63,.657),(.48,.71,1.),2.3,.025,.16)
    strip('Hot edge',(.899,-3.57,.81),(1.23,-3.63,.658),(1.,.577,.31),1.4,.023,.101)
    strip("Notch",(1.174,-3.228,.751),(1.347,-3.653,.709),(.71,.89,1.),1.4,.101,.031)

    # A sliver of cool sky through a second gap in the awning.
    sky=strip("Sky seam",(1.215,-2.994,1.105),(1.34,-3.565,.655),
          (.535,.79,1.),.043,.041,.053)
    sky.data.shape='ELLIPSE'
    sky.rotation_euler.rotate_axis('Z',.58)

    # A narrow patch of the warm overhead light through the leaf.
    strip("Petal",(1.294,-3.437,.901),(1.246,-3.631,.658),
          (1.,.63,.335),.071,.012,.064).data.spread=.58
    # Upward glints from the surface just either side of the column of
    # falling water. Flags keep those off the calm surface and enamel.
    strip("Amber bounce",(1.241,-3.567,.664),(1.343,-3.651,.719),
          (1.,.69,.355),.118,.057,.008).data.spread=.85
    strip("Sky bounce",(1.416,-3.586,.662),(1.343,-3.651,.697),
          (.54,.81,1.),.056,.035,.005).data.spread=.88

def apply():
    scene = bpy.context.scene
    track(scene.camera)
    arrival()
    miller(scene)
    lighting(scene)
    surface()
    fold_sprig()
    filmlook.quality(scene,'close',threshold=.034)
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 6
    # About 1/229 s at 24 fps. Retain individual points on the crown.
    filmlook.motion_blur(scene, .105)

# A miller has come down from the lamp. Local coordinates in mm,
# head along X, origin on the crest of the enamel roll.
def miller(scene):
    from math import sin, cos, exp, pi, tau, sqrt
    from random import Random
    rng = Random(642)
    def place(name, data, parent, at):
        ob=bpy.data.objects.new('S3_'+name,data)
        scene.collection.objects.link(ob)
        ob.parent=parent
        ob.location=at
        return ob
    angle=3.525
    pivot=place('Miller',None,None,(1.30+.1763*cos(angle),-3.63+.1763*sin(angle),.68-.00021*sin(angle*4)))
    heading=-.195
    pivot.rotation_euler.z=heading
    pivot.scale=(.00109,)*3

    def surface(label,c,r=.61):
        m=bpy.data.materials.new('S3_'+label)
        m.use_nodes=True
        p=craft.principled(m)
        p.inputs['Base Color'].default_value=(*c,1.)
        p.inputs['Roughness'].default_value=r
        return m
    wing=surface("Mealy silk",(.63,.43,.21))
    nt=wing.node_tree
    p=craft.principled(wing)
    c=nt.nodes.new('ShaderNodeVertexColor')
    c.layer_name='Ochre dust'
    nt.links.new(c.outputs[0],p.inputs['Base Color'])
    p.inputs['Sheen Weight'].default_value=.18
    noise=craft._noise(nt,9,2)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.000022
    bump.inputs['Strength'].default_value=.38
    nt.links.new(noise.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    dark=surface('Walnut',(.059,.022,.012))
    umber=surface('Burnished thorax',(.267,.113,.031),.48)
    eye=surface('Lamp in eyes',(.018,.008,.004),.185)
    gold=surface('Collar',(.66,.396,.123))
    flour=surface('Fine down',(.83,.681,.40))
    dew=surface('Wing beads',(.97,.994,1.),.058)
    glass=craft.principled(dew)
    glass.inputs['Transmission Weight'].default_value=1
    glass.inputs['IOR'].default_value=1.333

    def body(name,parent,at,scale,mat):
        n,m=16,12
        vs=[]; fs=[]
        for j in range(m+1):
            t=pi*(j+.001)/(m+.002)
            for i in range(n):
                a=tau*i/n
                vs.append((scale[0]*sin(t)*cos(a),scale[1]*sin(t)*sin(a),scale[2]*cos(t)))
                if j:
                    h=j*n+i; b=j*n+(i+1)%n
                    fs.append((h,b,b-n,h-n))
        return geo(name,vs,fs,mat,parent,at)
    def geo(name,vs,fs,mat,parent,at):
        me=bpy.data.meshes.new('S3_'+name)
        me.from_pydata(vs,[],fs)
        me.materials.append(mat)
        for poly in me.polygons: poly.use_smooth=True
        me.update()
        return place(name,me,parent,at)
    def wires(name,parts,mat,parent,at=(0,0,0)):
        cr=bpy.data.curves.new('S3_'+name,'CURVE')
        cr.dimensions='3D'
        cr.bevel_depth=1
        cr.bevel_resolution=1
        cr.materials.append(mat)
        for chain in parts:
            s=cr.splines.new('POLY')
            s.points.add(len(chain)-1)
            for p,(x,y,z,r) in zip(s.points,chain):
                p.co=(x,y,z,1.)
                p.radius=r
        return place(name,cr,parent,at)

    # Wing bands and spots follow the fan of veins.
    def panel(side,rear):
        at=(.08,side*.55,3.56) if rear else (1.42,side*.56,4.31)
        def edge(t):
            if rear:
                x,y=-6.1-7*sin(t*1.88),12.7*(1-t**1.52)
            else:
                x,y=1.05-14.55*t**.79,17.7-1.51*t-11.7*t**2.84
            n=1+.011*cos(t*tau*9)-.004*cos(t*tau*18)+.0026*sin(113*t+side)
            if side<0 and not rear:
                n-=.063*exp(-((t-.231)/.022)**2)
            return x*n,y*n
        def xyz(t,u):
            x,y=edge(t)
            rip=.16*sin(pi*t*18+.18*sin(29*u))
            return ((x+.63*(1-u))*u,side*(y*u+.56*sin(pi*u)),(.66+u*rip)*sin(2.9*u)-.022*u*y-.076*u*u*y+.08*sin(u*6.2+t*2.3))
        def pattern(t,u):
            # Wavy double postmedian band, eye spots, powdery margin.
            q=u+.043*sin(8.9*t)+.013*cos(55*t+2*u)+.007*sin(80*t-11*u)+rng.uniform(-.011,.011)
            vein=(t*9+.028*sin(u*9))%1
            tone=.77+.063*cos(54*t)+rng.uniform(-.27,.24)
            col=(.68,.41,.164)
            if rear: col=(.55,.219,.066)
            if q<.20: col=(.28,.114,.031)
            if .31<q<.356 or .39<q<.409: col=(.31,.129,.048)
            if .65<q<.73: col=(.134,.046,.019)
            if .73<=q<.79: col=(.93,.77,.46)
            if .79<=q<.814: col=(.29,.118,.052)
            if q>.84: col=(.439,.196,.069)
            if vein<.067: tone*=.64
            if vein>.92: tone*=1.22
            if u>.953: col=(.91,.715,.387) if vein>.28 else (.34,.13,.049)
            if ((vein-.52)/.245)**2+((u-.916)/.029)**2<1: col=(.064,.018,.013)
            if not rear:
                rad=((t-.237)/.096)**2+((u-.546+.049*sin(9*t))/.082)**2
                if rad<1.58: col=(.90,.662,.324)
                if rad<1.13: col=(.039,.009,.004)
                if rad<.47: col=(.309,.096,.026)
                if rad<.19: col=(.922,.846,.718)
                if t<.041 and sin(u*71)>0: col=(.103,.051,.022)
            if rng.random()<.051: tone*=.39
            return (*(min(1,v*tone) for v in col),1.)
        vs=[]; fs=[]; cs=[]
        n,m=(66,54) if rear else (114,106)
        for i in range(n+1):
            for j in range(m+1):
                t=i/n; u=.019+.981*j/m
                vs.append(xyz(t,u)); cs.extend(pattern(t,u))
                if i*j:
                    b=i*(m+1)+j
                    face=(b-m-2,b-m-1,b,b-1)
                    fs.append(face if side>0 else face[::-1])
        ob=geo('Underwing' if rear else 'Forewing',vs,fs,wing,pivot,at)
        ob.data.color_attributes.new('Ochre dust','FLOAT_COLOR','POINT').data.foreach_set('color',cs)
        # Split fringe, and raised costa.
        fringe=[]
        for i in range(185):
            t=(i+rng.random())/185
            fringe.append([(*xyz(t,1),.040),(*xyz(t,1+rng.uniform(.009,.034)),.009)])
        wires('Fringe',fringe,flour if rear else gold,ob)
        if not rear:
            wires('Leading edge',[[(*xyz(0,u/32),.078-.044*u/32) for u in range(33)]],gold,ob)
            # A few pinhead beads cling to the water-repellent scales.
            beads=Random(821+side)
            for index in range(12):
                u=beads.uniform(.25,.94)
                t=beads.uniform(.045,.92)
                r=.065+.235*beads.random()**2
                x,y,z=xyz(t,u)
                body('Pinhead',ob,(x,y,z+r*.56),(r,r,.89*r),dew)
        for f,lift in [(1,0),(9,.016),(12,.12),(15,.021),(30,.034),(42,.0),
                       (48,.035),(50,.63),(51,.184),(53,.45),(56,.091),(62,.049),
                       (73,.01),(92,.0),(106,.026),(109,.208),(112,.063),(120,.025)]:
            ob.rotation_euler.x=side*(lift*(.84 if rear else 1.)+.042*side-.078+.023*sin(.48*f))
            ob.keyframe_insert('rotation_euler',index=0,frame=f+(.32 if side<0 else 0))
        return ob

    thorax=body('Velvet',pivot,(0,0,3.56),(2.74,1.73,1.63),umber)
    head=body('Head',pivot,(2.78,0,3.35),(1.28,1.4,1.27),dark)
    abdomen=place('Abdomen',None,pivot,(-1.65,0,3.51))
    for j in range(8):
        a=1.31-.018*j*j
        body('Segment',abdomen,(-j*1.19,0,-j*.073),(1.18,a,a),[dark,umber,umber,gold][j%4])
    craft.sway(abdomen,'rotation_euler',1,.081,9,450)
    for side in [-1,1]:
        panel(side,True)
        panel(side,False)
        body('Eye',head,(.41,1.11*side,.07),(.73,.59,.74),eye)
        palp=body('Palp',head,(1.15,.37*side,-.42),(.762,.251,.306),umber)
        palp.rotation_euler.y=-.36
        # Tapered scales at the tips of the palps.
        tufts=[]
        for tick in range(27):
            a=tau*tick/27
            u=.5+.13*sin(a*7)
            tufts.append([(.21,.21*cos(a),.25*sin(a),.056),
                          (u,.23*cos(a),.28*sin(a),.041),
                          (u+.39,.187*cos(a),.219*sin(a)+.063,.006)])
        wires('Palp scales',tufts,gold,palp)
        feeler=[]
        for i in range(28):
            t=i/27
            feeler.append((8.11*t,side*(5.5*t+.681*sin(t*5)),2.39*sin(t*2.55),.113-.083*t))
        antenna=wires('Antenna',[feeler],dark,head,(.85,.64*side,.77))
        filaments=[]
        for i,(x,y,z,rad) in enumerate(feeler[2:-2]):
            size=.47*sin(pi*(i+1)/24)**.74
            for j in (1,-1):
                filaments.append([(x,y,z,.04),(x+.21,y+side*j*size,z+.12,.014)])
        wires('Comb',filaments,umber,antenna)
        wires('Feeler bands',[[(x,y,z,r+.004) for x,y,z,r in feeler[i:i+2]] for i in range(1,26,3)],gold,antenna)
        craft.sway(antenna,'rotation_euler',1,.31,8,523+side)
        craft.sway(antenna,'rotation_euler',2,.24,11,511-side)
        legs=[]
        for j,(x,y) in enumerate([(4.1,2.05),(.42,3.36),(-4.39,2.41)]):
            x+=rng.uniform(-.3,.3)
            y*=side
            # Tarsi curl around the rounded crest of the rim.
            r=176.3+x*cos(heading-angle)-y*sin(heading-angle)
            z=-.115-.085*max(0,abs(r-176.8)-1.57)**2
            legs.append([(1.2-j*1.27,side*.96,3.19,.22),(.86*x,1.12*y,3.17,.175),
                        (.92*x,1.08*y,2.71,.14),(x,y,z+.24,.085),(x+.19,y,z,.082),
                        (x+.79,y*.91,z-.055,.034)])
        wires('Gripping feet',legs,dark,pivot)
    # Individual tufts silhouette against the pale wings.
    fuzz=[]
    for i in range(640):
        x=rng.uniform(-1,1)
        a=rng.uniform(0,pi)
        y=cos(a)*sqrt(1-x*x); z=sin(a)*sqrt(1-x*x)
        q=rng.uniform(.18,.68)
        fuzz.append([(2.6*x,1.61*y,1.5*z,.063),
                     (2.75*x-.46*q,1.77*y,1.68*z,.046),
                     (2.72*x-q,y*(1.76+.35*q),z*(1.81+.4*q),.008)])
    wires('Down',fuzz[:400],gold,thorax)
    wires('Stripe',fuzz[400:510],flour,thorax)
    wires('Dark tips',fuzz[510:],dark,thorax)
    crown=[]
    for i in range(132):
        a=rng.uniform(-1.25,1.25)
        b=rng.uniform(-.55,.53)
        x,y,z=sin(a),sin(b),cos(a)*cos(b)
        crown.append([(1.12*x,1.26*y,1.13*z,.072),
                      (1.33*x-.11,1.49*y,1.43*z,.05),
                      (1.47*x-.23,1.53*y,1.52*z,.007)])
    wires('Nape',crown[:92],umber,head)
    wires('Tuft',crown[92:],gold,head)
    craft.sway(head,'rotation_euler',2,.26,13,423)

def arrival():
    """Vary the phase of the fall within the frame immediately before each note.
    Leave the actual contact, rebound and wave keys locked to the sound."""
    import base
    lead_mm = (36,20,41,28,34)
    for j,(hit,lead) in enumerate(zip(base.IMPACTS,lead_mm)):
        drop=bpy.data.objects.get('BASIN_Runoff %d_0' % j)
        if not (drop and drop.animation_data and drop.animation_data.action):
            continue
        for channel in drop.animation_data.action.fcurves:
            if channel.data_path!='location' or channel.array_index!=2: continue
            # Model uses millimetres. Ease in the lead over the last third of flight.
            for key in channel.keyframe_points:
                age=round(hit-key.co.x,4)
                if 1<=age<=5 and key.co.y>99:
                    key.co.y -= (6-age)*lead/5
            channel.update()


def surface():
    """Cross the outward wave with a weak train from the near side of the bowl."""
    import numpy as np
    ob = bpy.data.objects.get('BASIN_Water table')
    if not ob:
        return
    me=ob.data
    ng=ob.modifiers['Surface tension'].node_group
    nt=me.materials[0].node_tree
    for node in nt.nodes:
        if node.bl_idname=='ShaderNodeBsdfAnisotropic':
            node.inputs['Roughness'].default_value=.056
        if node.type=='MIX_SHADER' and not node.inputs[0].is_linked:
            node.inputs[0].default_value=.083
        if node.type=='BUMP':
            node.inputs['Distance'].default_value=.000235
    for node in ng.nodes:
        if node.type=='MAP_RANGE':
            # Keep the pond skater's dimples intact.
            if abs(node.inputs['From Max'].default_value-3.61)<.01:
                node.inputs['To Min'].default_value=.82
            if abs(node.inputs['From Max'].default_value-7.9)<.01:
                node.inputs['To Min'].default_value=-.216

    count=len(me.vertices)
    xyz=np.empty((count,3),'f')
    me.vertices.foreach_get('co',xyz.ravel())
    import base
    u,v=[(a-b)*1000 for a,b in zip(base.HIT[:2],base.STOOL)]
    x=xyz[:,0]-u
    y=xyz[:,1]-v
    a=np.arctan2(y,x)
    r=np.hypot(x,y)

    # Weight the lip in sectors, leaving the centre and rebound jet alone.
    # Both keyed phase components see the same bias.
    weight=1+.30*np.sin(3*a+.32)*np.cos(2*a-.41)+.11*np.sin(7*a+1.71)
    offset=.58*np.cos(a*3+1.17)+.29*np.sin(4*a-.68)
    for tag,bias in [('flute',-.74),('scallop',-.92)]:
        att=me.attributes['BASIN_'+tag]
        z=np.empty(count,'f')
        att.data.foreach_get('value',z)
        att.data.foreach_set('value',(weight*z+bias*offset).astype('f'))

    # Splay the crest unevenly into the wind. Radial only carries
    # displacement during the first three frames after contact.
    radial=me.attributes['BASIN_radial']
    axis=np.empty_like(xyz)
    radial.data.foreach_get('vector',axis.ravel())
    az=a+.24*np.sin(4*a+.22)+.12*np.cos(7*a+.48)
    reach=1.24+.37*np.sin(3*a+.73)+.17*np.cos(6*a-1.29)
    axis[:,0]=np.cos(az)*reach
    axis[:,1]=np.sin(az)*reach
    radial.data.foreach_set('vector',axis.ravel())

    # A little phase shear where the ripples run through the previous
    # swell. Taper in from the impact so the spray still hits the lip.
    d=me.attributes['BASIN_out']
    phase=np.empty(count,'f')
    d.data.foreach_get('value',phase)
    shear=1.56*np.sin(x*.079+y*.063)+.79*np.sin(.12*y-.077*x+1.5)+.38*np.cos(.233*x+.058*y)
    phase+=5*shear*np.clip((r-26)/52,0,1)*(phase>0)
    d.data.foreach_set('value',phase)

    # Reuse the interpolated, animated waveguide. Channel Y contains
    # 54% of the wave train with no cavity, jet or splash.
    distance=np.hypot(x+96,y+72)
    attr=me.attributes.new('S3_return','FLOAT','POINT')
    attr.data.foreach_set('value',(5*distance).astype('f'))
    me.update()
    link=ng.links.new
    def node(kind,x,y):
        n=ng.nodes.new(kind)
        n.location=(x,y)
        return n
    info=next(n for n in ng.nodes if n.bl_idname=='GeometryNodeObjectInfo'
              and n.inputs['Object'].default_value.name=='BASIN_Radial function')
    pos=next(n for n in ng.nodes if n.bl_idname=='GeometryNodeInputPosition')
    taper=next(n for n in ng.nodes if n.bl_idname=='GeometryNodeInputNamedAttribute'
               and n.inputs['Name'].default_value=='BASIN_taper')
    height=taper.outputs['Attribute'].links[0].to_node.inputs[0]
    original=height.links[0].from_socket
    ref=node('GeometryNodeInputNamedAttribute',-1330,1830)
    ref.data_type='FLOAT'
    ref.inputs['Name'].default_value='S3_return'
    def math(op,v,w,x,y):
        m=node('ShaderNodeMath',x,y)
        m.operation=op
        link(v,m.inputs[0])
        if isinstance(w,float): m.inputs[1].default_value=w
        elif w is not None: link(w,m.inputs[1])
        return m.outputs[0]
    ix=ref.outputs['Attribute']
    low=math('FLOOR',ix,None,-1100,1710)
    high=math('ADD',low,1.,-922,1510)
    mix=node('ShaderNodeMix',-420,1820)
    link(math('FRACT',ix,None,-1000,1970),mix.inputs[0])
    for i,index in enumerate((low,high)):
        n=node('GeometryNodeSampleIndex',-710,1760-260*i)
        n.data_type='FLOAT_VECTOR'
        n.domain='POINT'
        link(info.outputs['Geometry'],n.inputs['Geometry'])
        link(pos.outputs[0],n.inputs['Value'])
        link(index,n.inputs['Index'])
        split=node('ShaderNodeSeparateXYZ',-529,1530-220*i)
        link(n.outputs['Value'],split.inputs[0])
        link(split.outputs[1],mix.inputs[i+2])
    echo=math('MULTIPLY',mix.outputs[0],.15/.54,-210,1780)
    link(math('ADD',original,echo,123,1610),height)


def fold_sprig():
    """Roll the wet bracts about the veins. Units here are millimetres."""
    import numpy as np
    from math import sin,cos
    def xyz(data):
        a=np.empty((len(data),3),'f')
        data.foreach_get('co',a.ravel())
        return a
    def suffix(i):
        return '.%03d'%i if i else ''
    # The same displacement goes on both keys of each attached mesh.
    # Use the actual curved midrib as a reference to keep the dew seated.
    for i,angle in [(0,.66),(1,2.50),(2,4.65),(4,0),(5,0),(6,0)]:
        tissue=bpy.data.objects.get(('BASIN_Foliage' if i==6 else 'BASIN_Paper rose')+str(i))
        if not tissue: continue
        cols=35
        sheet=xyz(tissue.data.vertices)
        nv=len(sheet)//2
        mid=sheet[:nv].reshape((-1,cols,3))[:,cols//2,:]
        along=np.array([cos(angle),sin(angle),0.])
        across=np.array([-sin(angle),cos(angle),0.])
        spine=mid@along
        width=(12.65,13.48,11.85,0,10.6,9,9.51)[i]
        def roll(points):
            x=points@along
            y=points@across-np.interp(x,spine,mid@across)
            t=np.clip((x-spine[0])/(spine[-1]-spine[0]),0,1)
            # Lift one edge higher. Turn the final millimetre back in
            # on the petal so its underside shows at grazing angles.
            q=np.clip(y/width,-1.08,1.08)
            h=np.abs(q)
            favoured=(1 if i in (0,2,4) else -1)*q
            fold=(.77+.28*favoured+.16*np.sin(11*t+i))
            curl=(2.85 if i!=6 else 1.17)*fold*h**2.8
            tuck=1.02*fold*np.sign(q)*h**4.4
            tip=np.sin(t*np.pi*.75)*t*t*(1.7 if i in (0,1,5) else .78)
            return (curl+tip),tuck
        for tag in ('Venation','Nectar and rain','blade'):
            ob=tissue if tag=='blade' else bpy.data.objects['BASIN_'+tag+suffix(i)]
            me=ob.data
            coords=xyz(me.shape_keys.key_blocks[0].data)
            dz,side=roll(coords)
            displacement=-side[:,None]*across
            displacement[:,2]+=dz
            if tag=='blade' and i!=6:
                displacement[nv:,2]-=.091
            if tag=='Venation':
                displacement[:,2]+=.042
            for data in [me.vertices]+[k.data for k in me.shape_keys.key_blocks]:
                data.foreach_set('co',(xyz(data)+displacement).astype('f').ravel())
            me.update()
        if i in (0,1,4):
            slide=bpy.data.objects['BASIN_Slipping dew'+suffix({0:0,1:1,4:3}[i])]
            channels=sorted([fc for fc in slide.animation_data.action.fcurves if fc.data_path=='location'],
                            key=lambda fc:fc.array_index)
            for keys in zip(*(fc.keyframe_points for fc in channels)):
                height,side=roll(np.array([k.co.y for k in keys]))
                for k,d in zip(keys,(-side*across[0],-side*across[1],height)):
                    k.co.y+=d
            for fc in channels: fc.update()

    for name in ('Camellia','Mulberry','Raspberry','Bleached by rain','Withering'):
        mat=bpy.data.materials.get('BASIN_'+name)
        if not mat: continue
        nt=mat.node_tree
        leaf=name=='Withering'
        p=craft.principled(mat)
        for n in nt.nodes:
            if n.type=='MIX_SHADER' and not n.inputs[0].is_linked and not leaf:
                n.inputs[0].default_value=.41
            if n.type=='BUMP':
                n.inputs['Distance'].default_value=.000066
                n.inputs['Strength'].default_value=.53
        # Darker, smooth patches where film is still clinging, rougher
        # along the dry folds. Keep the existing pigment and fine venation.
        noise=craft._noise(nt,.131,3.1,seed=89).outputs[0]
        wet=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',noise,.51),10.,clamp=True)
        base=p.inputs['Base Color'].links[0].from_socket
        tone=nt.nodes.new('ShaderNodeHueSaturation')
        nt.links.new(base,tone.inputs['Color'])
        tone.inputs['Saturation'].default_value=1.08
        nt.links.new(craft._math(nt,'SUBTRACT',1.,craft._math(nt,'MULTIPLY',wet,.55 if leaf else .32)),
                     tone.inputs['Value'])
        nt.links.new(tone.outputs[0],p.inputs['Base Color'])
        nt.links.new(craft._math(nt,'ADD',.16,craft._math(nt,'MULTIPLY',wet,.75)),
                     p.inputs['Coat Weight'])
        nt.links.new(craft._math(nt,'SUBTRACT',.26,craft._math(nt,'MULTIPLY',wet,.19)),
                     p.inputs['Coat Roughness'])
    for name,color in [('Vein',(.90,.177,.247,1)),('Rose midrib',(.974,.233,.23,1))]:
        mat=bpy.data.materials.get('BASIN_'+name)
        if mat:
            craft.principled(mat).inputs['Base Color'].default_value=color
