"""Paint and panel wear on 001's flying surfaces, in aircraft metres.

The paint spans all three elevons and the bolted removable leading edge.
Project onto the plan and side of the parked machine before packing.
No light, world transform or camera goes into these data channels.
"""
import bpy
import numpy as np
import shared
from region_jet_skin import expfall, noise, ramp


def project(tag, obs, dims, channels, plan=False):
    u0,u1,v0,v1=dims
    h,w=channels[0].shape
    pixels=np.ones((h,w,4),'f')
    for k,a in enumerate(channels):
        pixels[:,:,k]=a
    image=bpy.data.images.new(tag,w,h,alpha=False,float_buffer=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(np.clip(pixels,0.,1.).ravel())
    image.update()
    image.pack()
    for ob in obs:
        me=ob.data
        v=np.empty((len(me.vertices),3),'f')
        me.vertices.foreach_get('co',v.ravel())
        v+=np.array(ob.location,'f')
        uv=np.empty((len(me.vertices),2),'f')
        uv[:,0]=(v[:,0]-u0)/(u1-u0)
        uv[:,1]=((np.abs(v[:,1]) if plan else v[:,2])-v0)/(v1-v0)
        layer=me.uv_layers.new(name=tag)
        idx=np.empty(len(me.loops),'i')
        me.loops.foreach_get('vertex_index',idx)
        layer.data.foreach_set('uv',uv[idx].ravel())
    return image


def sample(mat,image):
    from region_jet import node
    tree=mat.node_tree
    uv=node(tree,'UVMap',-1790,1132,uv_map=image.name)
    tex=node(tree,'TexImage',-1550,1132,image=image,extension='EXTEND')
    rgb=node(tree,'SeparateColor',-1170,1132)
    tree.links.new(uv.outputs[0],tex.inputs[0])
    tree.links.new(tex.outputs[0],rgb.inputs[0])
    return tuple(rgb.outputs)[:3]


def paint(mat,image,tint,depth,strength):
    """Pigment, clear coat ageing and soft draw along panel boundaries."""
    from region_jet import node,shader,range_node
    tree=mat.node_tree
    link=tree.links.new
    p=shader(mat)
    D,G,H=sample(mat,image)
    mix=node(tree,'MixRGB',-762,1330)
    mix.inputs[1].default_value=p.inputs['Base Color'].default_value
    mix.inputs[2].default_value=shared._linear(tint)
    link(D,mix.inputs[0])
    link(mix.outputs[0],p.inputs['Base Color'])
    for i,(key,delta) in enumerate((('Roughness',.193),('Coat Roughness',.218),
                                    ('Coat Weight',-.35))):
        # Keep the existing differences between the leading edge and
        # the wing box, and between blue and white.
        old=p.inputs[key]
        m=node(tree,'Math',-577+209*i,1140-i*89,operation='MULTIPLY_ADD',use_clamp=True)
        m.inputs[1].default_value=delta*strength
        link(range_node(tree,G,-951+i*192,682+i*38,0.,1.,-1.,1.),m.inputs[0])
        if old.is_linked:
            link(old.links[0].from_socket,m.inputs[2])
        else:
            m.inputs[2].default_value=old.default_value
        link(m.outputs[0],old)
    bump=node(tree,'Bump',-119,-805)
    bump.inputs['Distance'].default_value=depth
    bump.inputs['Strength'].default_value=.82
    link(H,bump.inputs['Height'])
    if p.inputs['Normal'].is_linked:
        link(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Coat Normal'])


def fin(b):
    from region_jet import get,shader
    w,h=1344,672
    dims=(41.,55.,.2,7.2)
    rng=np.random.default_rng(91073)
    x=41+(np.arange(w,dtype='f')[None,:]+.5)/96
    z=.2+(np.arange(h,dtype='f')[:,None]+.5)/96
    lead=np.array([shared._hermite(shared._FIN,q)[0] for q in z[:,0]],'f')[:,None]
    hinge=x-(52.054-.019*(z-5))
    cap=x-lead
    panels=np.searchsorted([1.614,2.381,3.973,5.431,6.194,6.441],z)
    renew=np.array([.067,.136,.069,.09,.021,.044,.121],'f')
    rear=ramp(hinge/.027)
    g=noise(rng,h,w,13,20)
    f=noise(rng,h,w,75,152)
    draw=noise(rng,h,w,12,39)
    trail=noise(rng,h,w,47,13)
    D=.055+.009*g+.007*f+.017*draw+.032*ramp((2.36-z)/1.27)
    D-=.039*expfall((cap-.136)/.159)
    D+=rear*(renew[panels]-.043)
    G=.52+.067*g+.036*f+.17*rear+.036*draw
    H=.50+.109*g+.047*draw
    # Hinge and ring fasteners, with sooty fans behind moving parts.
    for height in (1.23,1.614,2.381,3.973,5.431,6.194,6.441):
        edge=expfall((z-height)/.021)*rear
        D+=edge*(.083+.025*f)
        H-=.102*edge
    for height,length in ((1.302,1.026),(3.838,1.47),(4.082,.747),(6.121,1.05)):
        s=hinge/length
        arc=(z-height+.083*s+.012*g+.006*f)
        trace=ramp(1-s)*ramp(7*s+.1)*expfall(arc/(.056+.037*ramp(s)))
        D+=trace*(.305+.055*f+.067*trail)
        G+=trace*.31
    # Separate normal of the anti-erosion strip, much cleaner than the
    # skin just aft of it. Gentle press marks telegraph through the paint.
    H-=.143*expfall((cap-.28)/.061)
    D+=.072*expfall((cap-.288)/.037)+.067*expfall(hinge/.118)
    D+=.081*expfall((cap-.047)/.07)*(.87+.21*f)
    H-=.164*expfall((hinge-.02)/.133)
    D+=.128*expfall((x-51.432-.017*g)/.047)*expfall((z-6.53)/.44)
    H+=.022*np.cos(z*12.45)*np.minimum(1.,np.abs(g))
    # Lock the long vertical weathering to the direction of runoff. The
    # lower fairing is washed with the pressure tube, the upper panels
    # retain the dull film coming off the hinge and calibration fitting.
    fixed=1.-rear
    washed=ramp((z-1.44)/.88)
    ribs=np.array([.036,.094,.012,.039,.075,.018,.055],'f')[panels]
    D+=fixed*(.009*g+.58*ribs*washed)
    G+=fixed*(.019*draw+.34*ribs)*washed
    for level in (2.381,3.973,5.431,6.194):
        gap=z-level
        depth=expfall(gap/.048)*fixed*ramp((cap-.27)/.059)
        D+=depth*(.055+.021*draw)
        H-=depth*(.121+.036*g)
    for u,v,l in ((51.405,6.555,.75),(52.026,6.115,.64),
                  (51.962,3.954,1.6),(52.13,2.373,.49)):
        run=(v-z)/l
        trail=expfall((x-u-.064*run+.012*g+.005*f)/.044)
        D+=trail*ramp(1-run)*ramp(run*9)*(.318+.037*draw+.067*g)
    # Unequal polishing of the rolled nose cap on either side of each
    # joint. The narrow strip itself keeps the three blue paint bands.
    D-=expfall((cap-.127)/.141)*(.038+ribs)
    G-=expfall((cap-.126)/.119)*(.23+.071*g)
    # A joint where the removable head meets the instrument tip.
    D+=expfall((z-6.884)/.021)*(.111+.031*f)
    H-=.141*expfall((z-6.884)/.061)
    ob=get('Vertical.stabilizer')
    image=project('JET_Rudder',[ob],dims,(D,G,H))
    for index,key,coat,other in ((0,'white',.35,'#594B41'),(1,'navy',.27,'#33333C')):
        mat=b.finish('Fin.'+key,key)
        shader(mat).inputs['Coat Weight'].default_value=coat
        shader(mat).inputs['Coat Roughness'].default_value=.172
        paint(mat,image,other,.0081,.75)
        ob.data.materials[index]=mat


def wing(b):
    from region_jet import get,LE_PANELS,SKIN_X,SKIN_Y
    surfaces=[get(side+'.'+tag) for side in ('Port','Starboard')
              for tag in ('Ogive','Tip','Elevon1','Elevon2','Elevon3')]
    w,h=2112,832
    x=15+(np.arange(w,dtype='f')[None,:]+.5)/64
    y=(np.arange(h,dtype='f')[:,None]+.5)/64
    rng=np.random.default_rng(103073)
    g=noise(rng,h,w,18,43)
    f=noise(rng,h,w,62,188)
    draw=noise(rng,h,w,23,18)
    le=x-np.array([shared._wing_le(q) for q in y[:,0]],'f')[:,None]
    nose=ramp((.61-le)/.07)
    # Integrate the seams in the coating rather than drawing lines across
    # the reflection at the leading edge.
    j=np.searchsorted(LE_PANELS,y)
    spares=rng.uniform(.019,.19,len(LE_PANELS)+1).astype('f')
    spares[[5,13,18]]=.004
    a=np.searchsorted(SKIN_X,x)
    c=np.searchsorted(SKIN_Y,y)
    age=rng.uniform(.017,.137,(len(SKIN_X)+1,len(SKIN_Y)+1)).astype('f')[a,c]
    tone=age+(spares[j]-age)*nose
    D=tone+.023*g+.011*f+.009*draw
    G=.541+.044*g+.059*draw+.74*(tone-.066)
    H=.5+.038*g+.052*draw+.032*f
    for i,station in enumerate(LE_PANELS):
        row=np.s_[max(0,int(64*station)-9):int(64*station)+10,:]
        dy=y[row]-station
        seam=expfall(dy/.021)*nose[row]
        D[row]+=seam*(.148+.023*f[row])
        G[row]+=seam*.177
        H[row]-=expfall(dy/.046)*(.109+.028*draw[row])*nose[row]
    for v in SKIN_X[:-1]:
        dist=x-v
        D+=expfall(dist/.021)*(.091+.028*g)*(1-nose)
        H-=expfall(dist/.083)*(.156+.059*draw)*(1-nose)
    # Press marks around the two parallel lines of screws. At low
    # incidence a slight draw in the sheet reads before the fasteners do.
    aft=ramp((le-.555)/.235)*ramp((44.705-x)/.21)
    for v in SKIN_Y:
        row=slice(int(64*v)-23,int(64*v)+24)
        dist=y[row]-v
        edge=expfall(dist/.035)*aft[row]
        D[row]+=(.171+.063*g[row])*edge
        G[row]+=(.23+.081*draw[row])*expfall(dist/.089)*aft[row]
        H[row]-=(.162+.056*g[row])*expfall(dist/.106)*aft[row]
    # The inspection caps are already in the shared skin. Trace their
    # seats, the occasional fresh coat and smudges from pulling the lids.
    for v in (1.96,3.47,5.07,6.76,8.43,9.98):
        for j in range(25):
            u=20.3+j*.975
            if u>43.8 or u<shared._wing_le(v)+1.1:
                continue
            r=.11 if j%3 else .147
            a,c=int((u-15)*64),int(v*64)
            box=np.s_[c-22:c+23,a-22:a+23]
            dx=x[:,box[1]]-u
            dy=y[box[0]]-v
            dist=np.hypot(dx,dy)-r
            seat=expfall(dist/.032)
            wipe=expfall((dist-.05)/.091)
            change=rng.uniform(-.29,.109)
            lid=ramp(-dist/.044)
            load=rng.uniform(.32,1.18)
            D[box]+=load*((.194+.057*f[box])*seat+.039*wipe)+.29*change*lid
            G[box]+=change*lid+.174*seat-(.064+.23*dx-.105*dy)*wipe
            H[box]-=load*(.193*expfall(dist/.065)+.047*lid)
    # A few edges have been cleaned right up to the old film. Make
    # the broad variation follow the actual panels of the sprung skin.
    G+=.76*(age-.074)*aft+.069*draw*age
    H+=.106*draw*aft
    # Fine streamwise scouring of the nose skin. Heat darkens the last
    # sections either side of the grilles, falling off outboard.
    D+=expfall((le-.574)/.027)*(.154+.037*g)
    H-=.138*expfall((le-.587)/.078)
    G+=expfall((le-.037)/.21)*(.125+.087*f)
    for yc in (4.9,6.3):
        w=ramp((x-43.94)/2.94)*expfall((y-yc)/.83)
        D+=w*(.488+.065*draw+.049*f)
        G+=w*.217
    image=project('JET_Ogive',surfaces,(15.,48.,0.,13.),(D,G,H),True)
    paint(b.mat('Wing.finish'),image,'#55463B',.0069,.89)


def casings(b):
    """Straw heat tint around the cold pipe, rain under the access slots
    and a different, much longer, trace behind the slatted relief vent.
    The shared structure contains both the throats and the outer casing.
    Keep dark internals and the separate original petal edge material.
    """
    from region_jet import get,shader,node,range_node
    w,h=1664,256
    x=35.+(np.arange(w,dtype='f')[None,:]+.5)/128
    z=-2.625+(np.arange(h,dtype='f')[:,None]+.5)/128
    rng=np.random.default_rng(739733)
    g=noise(rng,h,w,17,31)
    f=noise(rng,h,w,68,215)
    brushed=noise(rng,h,w,112,21)
    streak=noise(rng,h,w,19,143)
    stations=(37.203,38.036,39.219,39.53,39.655,40.326,41.94,
              43.97,44.636,45.28,46.271,46.704,46.858)
    panels=np.searchsorted(stations,x+.05*(x<39.46)*(-1.082-z))
    film=(.066,.163,.02,.141,.046,.128,.08,.034,.053,.13,.105,.18,.31,.21)
    D=np.array(film,'f')[panels]+.023*f+.021*brushed+.021*g+.017*streak
    G=.433+.052*g+.066*brushed+.036*f
    H=.5+.061*g+.028*brushed+.045*streak
    # Rain and oil collect on the locks and the folded lower sill.
    for i,(u,v,reach) in enumerate(((36.69,-2.134,.15),(37.558,-2.134,.19),
                 (38.575,-2.134,.21),(38.41,-1.748,.574),(38.819,-1.748,.526),
                 (40.669,-1.761,.44),(41.042,-1.759,.542),(42.54,-1.761,.406),
                 (43.891,-1.916,.36),(44.402,-1.751,.52))):
        s=(v-z)/reach
        line=x-u-(.059+.009*i)*s+.005*f+.007*streak
        mark=expfall(line/(.022+.008*(i%3)))+.35*expfall(line/.091)
        mark*=ramp(1-s)*ramp((s+.17)*6.)
        D+=mark*(.387+.076*f+.07*streak)
        G-=.299*mark
    sill=z+2.214-.012*(x-37.2)+.011*g
    D+=expfall(sill/.043)*ramp((40-x)/.548)*(.413+.091*brushed)
    for u,v in ((38.613,-1.58),(40.86,-1.62),(42.72,-1.62),(44.20,-1.62)):
        s=(x-u)/1.54
        trail=expfall((z-v+.05*s-.009*g)/(.186+.043*ramp(s)))
        mark=trail*ramp(1-s)*ramp((s+.212)*8)
        D+=mark*(.395+.083*g+.109*brushed+.043*f)
        G+=mark*.242
        if u>40:
            # Rolled lip on the inspection plate. The centre of the
            # plate is wiped each time it comes off the hot cowl.
            rim=np.maximum(np.abs(x-u)-.218,np.abs(z-v)-.144)
            D-=.27*ramp(-rim/.083)
            D+=.37*expfall(rim/.017)
            H+=.23*expfall((rim+.032)/.023)
            G-=.11*ramp(-rim/.04)
    # Depressions and grime along the lower piano hinge, clear metal
    # around the spring latches. Runs aft from the cams rather than
    # vertically on panels that were still hot after flight.
    hot=ramp((x-39.48)/.14)*ramp((46.56-x)/.49)
    seat=z+1.958-.013*np.sin(.84*x)
    D+=hot*(.251+.072*g+.037*f)*expfall(seat/.035)
    H+=hot*(.223*expfall((seat+.041)/.043)-.148*expfall(seat/.023))
    for j,u in enumerate((39.77,40.376,41.89,43.894,44.711,46.19)):
        q=(x-u)/(.51+.27*(j%3))
        trail=expfall((z+1.99+.035*q+.009*brushed)/.042)*ramp(q*9)*ramp(1-q)
        rub=expfall((x-u+.018*g)/.092)*expfall((z+1.994)/.081)
        D+=trail*(.375+.091*brushed)-.177*rub
        G-=.266*rub
    # Oxidation travels along the sheet from the lower fold.
    heat=hot*expfall((z+1.94+.045*g+.017*brushed)/.37)
    G+=.193*heat
    D+=hot*(.054*brushed+.061*g+.086*expfall((z+2.18)/.174))
    for u in stations:
        q=x-u+(.05*(-1.082-z) if u<39.4 else 0.)
        D+=expfall(q/.025)*(.127+.053*brushed)
        H-=expfall(q/.043)*(.151+.041*g)
    carbon=ramp((x-44.46+.11*g+.08*brushed)/2.11)
    D+=carbon*(.594+.107*g+.076*brushed+.036*f)
    G+=.284*carbon
    pods=[get(tag+'.OlympusPair') for tag in ('Port','Starboard')]
    img=project('JET_PipeSkin',pods,(35.,48.,-2.625,-.625),(D,G,H))
    paint(b.finish('Pod.enamel','white'),img,'#46382F',.0052,.77)
    # Slightly different oxidation of hot steel and titanium. Retain the
    # four local burn patterns set up on the original meshes in exhaust().
    for key,col,weight in (('Oxide','#9E948B',.79),('Hot.end','#A19B95',.52)):
        mat=b.mat(key)
        p=shader(mat)
        t=mat.node_tree
        a,c,H=sample(mat,img)
        base=p.inputs['Base Color']
        steel=node(t,'MixRGB',-942,755)
        t.links.new(base.links[0].from_socket,steel.inputs[1])
        steel.inputs[2].default_value=shared._linear(col)
        t.links.new(range_node(t,c,-1112,502,.16,.81,weight+.175,weight-.19),steel.inputs[0])
        burnt=node(t,'MixRGB',-619,799)
        t.links.new(a,burnt.inputs[0])
        t.links.new(steel.outputs[0],burnt.inputs[1])
        burnt.inputs[2].default_value=shared._linear('#282120')
        t.links.new(burnt.outputs[0],base)
        t.links.new(range_node(t,a,-612,1074,.08,.85,.48,.193),p.inputs['Metallic'])
        # The mirror component changes with soot and local abrasion.
        t.links.new(range_node(t,c,-725,322,.13,.91,.246,.638),p.inputs['Roughness'])
        wave=node(t,'Bump',-644,-446)
        wave.inputs['Distance'].default_value=.008
        wave.inputs['Strength'].default_value=.84
        t.links.new(H,wave.inputs['Height'])
        t.links.new(wave.outputs[0],p.inputs['Normal'])
    # Three variations of heat scale on the external petal leaves. The
    # inboard gas path and last annulus retain the unlit shared finishes.
    for i,col in enumerate(('#796C61','#897865','#645B58')):
        b.finish('Petal.'+str(i),'steel',col,.381+.037*i,.61)
    b.finish('Petal.link','steel','#97938A',.338,.69)
    for side,ob in enumerate(pods):
        me=ob.data
        for index,mat in enumerate(me.materials):
            if mat==b.mat('white'):
                me.materials[index]=b.mat('Pod.enamel')
        start=len(me.materials)
        for suffix in ('0','1','2','link'):
            me.materials.append(b.mat('Petal.'+suffix))
        for face in me.polygons:
            x,y,z=face.center
            if x<46.868:
                continue
            key=me.materials[face.material_index]
            u=abs(y)
            i=int(u>5.6)
            yc=(4.90,6.30)[i]
            dy,dz=u-yc,z+1.494+.032*(yc-4.90)
            r=(dy*dy+dz*dz)**.5
            # Alcoves behind the petals remain sooted.
            if key==b.mat('Oxide') and 47.1<x<47.35 and r>.639:
                j=int(round(np.arctan2(dz,dy)*10./np.pi))%20
                face.material_index=start+(j*7+j//4+i+side)%3
            if key==b.mat('steel') and r>.605:
                face.material_index=start+3
