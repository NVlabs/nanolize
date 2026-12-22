"""Six folds. A creeping dolly, a low reflection, a last breath of air."""
import bpy
import craft
import filmlook
from mathutils import Vector

def camera(sc):
    cam = sc.camera
    lens = cam.data
    cam.animation_data_clear()
    lens.animation_data_clear()
    lens.lens = 52.
    lens.dof.focus_object = None
    lens.dof.aperture_blades = 9
    # Start with the kit's tightest ordinary stop. At this magnification
    # that gives only about 20 mm of depth, less than one folded wrapper.
    # The effective macro stops are keyed below, independently of exposure.
    filmlook.dof(cam, 'close', fstop=11.)
    for f,pos,aim in [
        (1, (.943,2.196,1.177), (1.265,2.305,.989)),
        (120,(.965,2.227,1.169), (1.274,2.312,.984))]:
        cam.location = pos
        cam.rotation_euler = (Vector(aim)-cam.location).to_track_quat('-Z','Y').to_euler()
        cam.keyframe_insert('location',frame=f)
        cam.keyframe_insert('rotation_euler',frame=f)
    for fc in cam.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='LINEAR'
    sc.frame_set(1)
    craft.sway(cam, 'rotation_euler', 0, amplitude=.00056, frames_per_swing=39,seed=4)
    craft.sway(cam, 'rotation_euler', 2, amplitude=.00071, frames_per_swing=47,seed=22)
    # Deep macro stop for the depth of the raking view. Pull through the
    # nearest shoulder as the corner lifts, then follow the air up the row.
    for f,dist,stop in [(1,.339,38.), (28,.342,44.), (60,.383,58.),
                        (101,.441,54.), (120,.465,50.)]:
        lens.dof.focus_distance = dist
        lens.dof.aperture_fstop = stop
        lens.dof.keyframe_insert('focus_distance',frame=f)
        lens.dof.keyframe_insert('aperture_fstop',frame=f)
    sc.frame_set(1)

def strip(sc,name,pos,aim,w,h,energy,color,spread):
    from math import radians
    lamp = bpy.data.lights.new('S3_'+name, 'AREA')
    lamp.shape='RECTANGLE'
    lamp.size, lamp.size_y = w,h
    lamp.spread=radians(spread)
    lamp.color, lamp.energy = color,energy
    lamp.cycles.max_bounces=1
    ob = bpy.data.objects.new(lamp.name,lamp)
    sc.collection.objects.link(ob)
    ob.location=pos
    ob.rotation_euler=(Vector(aim)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob

def light(sc):
    for key,gain in [('LOOK_Starch',.91), ('LOOK_Tile return',1.59),
                     ('LOOK_Glaze',1.12), ('ELM_LAMP_tube',.62),
                     ('ELM_LAMP_task',.62)]:
        ob = bpy.data.objects.get(key)
        if ob and ob.type=='LIGHT':
            ob.data.energy *= gain
    sc.view_settings.exposure -= .15
    # A sliver of cool return crosses the scored corner as the draught
    # reaches the hanging cloth. Keep its contribution low on glazed surfaces.
    skim=strip(sc,'Flour',(1.33,2.56,1.041),(1.224,2.329,.986),
               .067,.014,.023,(.75,.88,1.),37.)
    skim.visible_glossy=False
    for f,x,power in [(1,1.337,.018),(27,1.31,.032),(52,1.32,.027),
                      (74,1.337,.016),(101,1.303,.026),(120,1.321,.021)]:
        skim.location.x=x
        skim.keyframe_insert('location',index=0,frame=f)
        skim.data.energy=power
        skim.data.keyframe_insert('energy',frame=f)
    strip(sc,'Water', (1.200,2.237,1.033), (1.242,2.241,.984),.006,.028,.0028,(.78,.93,1.),47.)
    strip(sc,'Elm glint',(1.253,2.276,.948),(1.245,2.237,.97),.021,.006,.0042,(1.,.80,.52),52.)

def draught(sc):
    for ob in sc.objects:
        if ob.name.startswith(('LIFE_shard ', 'LIFE_starch ')):
            # Lift against the similarly coloured flour on the slab.
            ob.delta_scale = (1.68 if "shard" in ob.name else 2.1,)*3
    for mat in bpy.data.materials:
        if mat.name.startswith(('LIFE_EMIT_dusting flour','LIFE_EMIT_suspended starch')) and mat.use_nodes:
            for nd in mat.node_tree.nodes:
                if nd.type=='EMISSION' and not nd.inputs[0].is_linked:
                    nd.inputs[0].default_value=(2.3,1.97,1.54,1)

def scallion(sc):
    """Bits caught on the wet heel of the knife. Positions in mm on the slab."""
    from math import cos, sin, pi, exp
    import shared
    import base
    col = bpy.data.collections.new('S3_trimmings')
    sc.collection.children.link(col)
    corner=Vector((base.BOARD_X[0],base.BOARD_Y[0],base.BOARD_TOP))
    def flesh(name,color,rough,sss):
        mat=shared._mat('S3_'+name,color,rough,grain=1100,depth=.000046,
                        var=.48,coat=.16,stretch=(1.,1.,.13))
        bs=mat.node_tree.nodes.get('Principled BSDF')
        bs.inputs['Subsurface Weight'].default_value=.4
        bs.inputs['Subsurface Scale'].default_value=sss*.001
        return mat
    skin=flesh('wax','#517B27',.335,.19)
    inner=flesh('pith','#ADCB65',.425,.27)
    cross=flesh('knife cut','#8FAE45',.295,.29)
    dark=flesh('leaf','#23551F',.34,.13)
    # Fluted skin round a collapsed tube. Independent sloping cuts, dry notch.
    def cut(i,x,y,yaw,r,wall,h,span,ratio):
        verts,faces,mats=[],[],[]
        angle=span*2*pi
        n=int(125*span)+12
        profile=((.02,0,0),(0,.14,0),(0,.88,0),(.035,.98,0),
                 (.12,1,2),(.49,1.02,2),(.82,1,1),(.965,.97,1),
                 (1,.83,1),(1,.11,1),(.93,.01,1),(.61,0,2))
        stride=len(profile)
        ph=i*11.47
        for j in range(n+1):
            t=j/n
            a=angle*t
            nick=exp(-((t-.51)/.018)**2)
            bent=r*(1+.087*cos(3*a+ph)-.024*sin(5*a))
            rib=.025*sin(23*a)+.022*cos(37*a+ph)
            height=h*(.88+.19*sin(a-.65)+.093*cos(4*a)+.025*sin(17*a)-.23*nick)
            rise=.07*(1+sin(2*a+ph))+.09*cos(a)+.6*t**6
            for k,(rad,z,m) in enumerate(profile):
                A=a+.052*z*cos(2*a)+.064*z+.02*sin(11*a)*rad
                R=bent-wall*rad*(1+.15*sin(3*a))+rib*(1-rad)+.07*sin(3.4*z+2*a)
                X=R*cos(A)+.25*z
                Y=R*sin(A)*ratio+.31*z*sin(a+ph)
                Z=height*z+rise+.016*sin(a*41+rad*1.3)
                verts.append((X*.001,Y*.001,Z*.001))
                if j:
                    start=(j-1)*stride
                    u=start+k
                    v=start+(k+1)%stride
                    faces.append((u,u+stride,v+stride,v))
                    mats.append(m)
        faces.extend([tuple(range(stride)),tuple(reversed(range(n*stride,(n+1)*stride)))])
        mats.extend([2,2])
        ob=shared._mesh('S3_shoot '+str(i),verts,faces,dark if i in (1,4) else skin,
                        corner+Vector((x,y,0))*.001,(0,0,yaw),col=col,smooth=True)
        ob.data.materials.append(inner)
        ob.data.materials.append(cross)
        ob.data.polygons.foreach_set('material_index',mats)
        ob.data.polygons[-1].use_smooth=False
        ob.data.polygons[-2].use_smooth=False
        sub=ob.modifiers.new('Soft tissue','SUBSURF')
        sub.render_levels=sub.levels=1
    for i,entry in enumerate([
         (22.4,77.,1.04,3.52,.88,2.18,.91,.71),
         (26.5,84.,-1.5,2.48,.65,1.55,.53,.75),
         (15.,63.,.51,1.92,.54,.81,.24,.79),
         (195.,155.,-1.8,3.35,.92,1.91,.87,.63),
         (206.,158.,.73,2.45,.8,2.24,.36,.84),
         (178.,172.,1.12,2.8,.59,1.44,.28,.68)]):
        cut(i,*entry)
    # A sliver split along the leaf, damp end adhering to the cut surface.
    v,faces,flex=[],[],[]
    for j in range(71):
        t=j/70
        for k in range(7):
            s=k/3-1
            w=(.62+.12*sin(t*17))*(1-t**4)+.06
            x=-7.9*t+2.15*t*t+s*w*sin(t*2.4)
            y=5.1*t*t+sin(4*t)*.34+s*w*cos(t*2.4)
            z=.079+.096*s*s+.21*t+2.14*t**3+.46*s*t*sin(t*6)
            v.append(Vector((x,y,z))*.001)
            flex.append(Vector((.75*t,-1.67,1.38+s*.45))*(.001*t**2))
            if k and j:
                u=len(v)-1
                faces.append((u-8,u-7,u,u-1))
    ob=shared._mesh('S3_filament',v,faces,skin,corner+Vector((.0205,.0796,0)),col=col,smooth=True)
    ob.shape_key_add(name='S3_pressed')
    key=ob.shape_key_add(name='S3_curl')
    for a,b,c in zip(key.data,v,flex):
        a.co=b+c
    for f,amt in [(1,.17),(11,.03),(21,.69),(27,.42),(31,.92),(40,.28),(48,.51),
                  (56,.04),(73,.14),(87,.48),(92,.41),(98,.73),(106,.16),(120,.05)]:
        key.value=amt
        key.keyframe_insert('value',frame=f)
    ob.modifiers.new('Green skin','SOLIDIFY').thickness=.000094


def powder(sc):
    """A trace of starch lets go as the first point folds back.
    Read the animated corner at build time and store independent flight keys.
    The large crumbs tumble. Fine flakes bank and settle more slowly.
    """
    from math import cos, sin, tau, exp
    import random
    import base
    import shared
    rng=random.Random(431)
    rand=rng.uniform
    col=bpy.data.collections.new('S3_sifting')
    sc.collection.children.link(col)
    origin=Vector((base.BOARD_X[0],base.BOARD_Y[0],base.BOARD_TOP))
    mat=shared._mat('S3_screened flour','#F8F0D7',.78,emit=((1.,.81,.65),.15))
    # Vertices in millimetres. Cluster small clods on the damp cutting marks.
    def clod(v,p,rflat):
        start=len(v)
        v.extend([(.12,.08,-rflat),(-.21,.02,rflat)])
        for j in range(8):
            a=tau*(j+rand(-.27,.27))/8
            v.append((rand(.82,1.25)*cos(a),rand(.62,.92)*sin(a),rflat*rand(-.38,.39)))
            x,y=j+start+2,(j+1)%8+start+2
            p.extend([(start,y,x),(start+1,x,y)])
    v,p=[],[]
    for x,y,n in [(22.,77.,58),(27.,84.,18),(18.,68.2,26),(35.,57.,42)]:
        for i in range(n):
            j=len(v)
            clod(v,p,rand(.58,.91))
            a=rand(0,tau)
            r=rand(.04,.133)*(.82 if i else 1.96)
            d=rand(1.1,6.1) if x>30 else rand(2.4,5.4)
            loc=Vector((x+d*cos(a),y+d*sin(a),r*.28))
            v[j:]=[(Vector(pt)*r+loc)*.001 for pt in v[j:]]
    shared._mesh('S3_heel starch',v,p,mat,origin,col=col,smooth=True)

    pastry=bpy.data.objects.get('FOLDS_1_wonton')
    if not pastry or pastry.type!='MESH' or not pastry.data.shape_keys:
        return
    keys=pastry.data.shape_keys
    if not keys.animation_data or not keys.animation_data.action:
        return
    curves={k:keys.animation_data.action.fcurves.find(k.path_from_id('value'))
            for k in list(keys.key_blocks)[1:]}
    # Select the moving rim on the north side. Ignore the opposite low tail.
    def point(i,f):
        p=keys.reference_key.data[i].co
        q=p.copy()
        for k,fc in curves.items():
            if fc:
                q+=(k.data[i].co-p)*fc.evaluate(f)
        return (pastry.matrix_world @ q - origin)*1000
    n=len(pastry.data.vertices)
    lip=[i for i in range(max(0,n-128),n)
         if point(i,32).z>20 and point(i,1).y>43 and point(i,32).z-point(i,1).z>3.]
    if not lip:
        return
    lip.sort(key=lambda i:point(i,34).y,reverse=True)
    for j in range(13):
        i=rng.choice(lip[:4])
        v,p=[],[]
        clod(v,p,rand(.32,.71))
        r=rand(.085,.184) if j else .255
        ob=shared._mesh('S3_release %02d'%j,[Vector(a)*(.001*r) for a in v],p,mat,col=col,smooth=True)
        off=Vector((rand(-.18,.08),rand(.03,.23),rand(-.44,.48)))
        release=rng.choice([34,35,36,37,38,41,47])+rand(-.35,.35)
        src=point(i,release)+off
        length=rand(13.,28.) if r<.137 else rand(6.,13.)
        if not j:
            length=4.9
        a=rand(0,tau)
        run=Vector((rand(-9.,2.),rand(12.,24.),0))
        if length<10:
            run*=.73
        # Never strike the leaf below the high edge. Fine flakes follow
        # the eddy across the scraper tracks after clearing the lower lip.
        run.y=max(run.y,57.-src.y)
        for f in [*range(0,int(release),2),release]:
            ob.location=origin+(point(i,f)+off)*.001
            ob.keyframe_insert('location',frame=f)
        for k in range(17):
            t=k/16
            drift=t*(1.6-.6*t)
            q=src+run*drift
            q.z=r*.29+(src.z-r*.29)*(1-t*(1-.75*(exp(-6*t)-exp(-6))))
            q.x+=t*1.4*sin(7*t+a)
            q.y+=1.1*sin(5*t)*sin(t*6+a)
            ob.location=origin+q*.001
            ob.rotation_euler=(a+t*5,t*6,-a+t*7)
            for path in ('location','rotation_euler'):
                ob.keyframe_insert(path,frame=release+t*length)


def apply():
    sc = bpy.context.scene
    camera(sc)
    light(sc)
    draught(sc)
    eddies()
    pastry()
    plank()
    rinse()
    sc.frame_set(1)
    scallion(sc)
    powder(sc)
    blade()
    skitter()
    # Preserve the scene cap and the shaped shutter from the shared look.
    cap=sc.cycles.samples
    filmlook.quality(sc,'close')
    sc.cycles.samples=cap
    if not sc.render.use_motion_blur:
        filmlook.motion_blur(sc)

def eddies():
    """Two thin streams of the LIFE flour on the updraft. The darker board
    behind the left shoulders lets us read the turns of the larger flakes."""
    import random
    from math import sin,cos
    rng=random.Random(705)
    u=rng.uniform
    col=bpy.data.collections.get('LIFE')
    if not col:return
    for i in range(66):
        flake=i%5==0
        src=bpy.data.objects.get('LIFE_'+('shard %02d'%(i%11) if flake else 'starch %02d'%(11+i%27)))
        if not src:continue
        ob=bpy.data.objects.new('LIFE_flour eddy %02d'%i,src.data)
        col.objects.link(ob)
        ob.visible_shadow=False
        phase=u(0,6.28)
        radius=u(.29,.56) if flake else u(.086,.256)
        ob.scale=(.001*radius,)*3
        fr=u(-15,142)
        if i%3:
            x,y,z=u(1.175,1.246),u(2.349,2.403),u(1.017,1.036)
        else:
            x,y,z=u(1.18,1.31),u(2.28,2.294),u(.993,1.036)
        vx,fall,spin=u(.024,.054),u(.009,.016),u(2.,5.)
        for f in range(-4,126,5):
            t=(f-fr)/24
            a=phase+spin*t
            Z=z-fall*t+.005*cos(a)
            ob.location=(x+t*vx+.005*sin(a),y+.005*sin(a*.7)+t*.003,Z)
            ob.rotation_euler=(a,phase+.64*a,1.3*a)
            ob.color[3]=max(0.,min(.85,(Z-(1.012 if i%3 else .985))/.009,(1.076-Z)/.012,(2.45-abs(t))*.89))
            ob.keyframe_insert('color',index=3,frame=f)
            ob.keyframe_insert('rotation_euler',frame=f)
            ob.keyframe_insert('location',frame=f)

def pastry():
    """Apply a continuous bend to the pinches and to their attached flour
    in local mm. Separate the resting drape from the gust displacements."""
    import numpy as np
    import region_folds as folds
    def bend(p,j):
        x,y,z=p.T
        w=folds.smooth((x-3)/13)
        d=np.hypot(x-10,y)
        lip=folds.smooth((d-5)/15)*w
        twist=w*[.11,.57,-.17,-.59,.22,-.24][j]
        Y=y*np.cos(twist)-z*np.sin(twist)
        Z=y*np.sin(twist)+z*np.cos(twist)
        Y*=1-w*[.07,.18,.12,.28,.12,.21][j]
        Y+=w*[.3,-2.1,2.3,3.2,-1.4,-1.3][j]+lip*1.45*np.sin(x*.55+j)
        X=x-lip*(1.6+1.6*np.sin(.34*y+j))
        # Downward curl on the longest corners. Roll those already touching
        # the board back in rather than sending them through the wood.
        drop=lip*[5.9,4.4,3.1,6.1,5.3,4.0][j]
        Z+=w*[.6,2.,-.5,1.7,.15,-.7][j]-drop+lip*1.15*np.sin(y*.44-.23*x+j)
        X-=lip*np.maximum(0,-8-Z)*.43
        Z+=w*.9*np.logaddexp(0,(-9.36-Z)/.9)
        # Uneven pressure of the thumb just above the belly.
        ridge=np.exp(-((x-8.)/5.8)**2-((y+[2,1,4,-2,0,2][j]-.36*x)/2.0)**2)
        Z-=ridge*folds.smooth((z-1)/5)*[1.1,1.3,.7,1.6,.6,.8][j]
        return np.column_stack((X,Y,Z))
    def points(block):
        p=np.empty((len(block),3),np.float32)
        block.foreach_get('co',p.ravel())
        return p*1000
    def write(block,p):
        block.foreach_set('co',np.ascontiguousarray(p*.001,np.float32).ravel())
    for j in range(6):
        ob=bpy.data.objects.get('FOLDS_%d_wonton'%(j+1))
        if not ob:continue
        for part in [ob,*ob.children]:
            if part.type!='MESH':continue
            m=part.data
            orig=points(m.vertices)
            posed=bend(orig,j)
            if m.shape_keys:
                for k in m.shape_keys.key_blocks:
                    shift=points(k.data)-orig
                    write(k.data,posed+shift*[1.56,1,1.83,1,1.51,1.68][j])
            write(m.vertices,posed)
            m.update()
        ob.rotation_euler.z += [0.,-.16,.27,.75,.17,.37][j]
        if j==4: ob.location.y+=.005
        if j==2: ob.location.x+=.004
        # Flatten the base of the two larger portions under their weight.
        squeeze=[.96,1.,.91,.96,.89,.97][j]
        ob.scale.z*=squeeze
        ob.location.z-=.00946*(1-squeeze)*ob.scale.x
        ob.scale.y*=squeeze**(-.56)
        solid=next(m for m in ob.modifiers if m.type=='SOLIDIFY')
        g=ob.vertex_groups.new(name='Pinched margin')
        # Keep the body at 0.60 mm. A rolled lip on the outermost few mm.
        g.add(range(len(ob.data.vertices)),0.,'REPLACE')
        for k in range(6):
            end=len(ob.data.vertices)-128*k
            g.add(range(end-128,end),1.-k/6,'REPLACE')
        solid.vertex_group=g.name
        solid.thickness_vertex_group=.75
        solid.thickness=.0008
        m=ob.active_material
        bs=craft.principled(m)
        bs.inputs['Subsurface Scale'].default_value=.00172
        bs.inputs['Subsurface Radius'].default_value=(1.12,.78,.55)
        # A gentler transition from stretched paste to filling.
        for nd in m.node_tree.nodes:
            if nd.type=='MAP_RANGE':
                lo,hi=nd.inputs[3],nd.inputs[4]
                if abs(lo.default_value-.20)<.001 and abs(hi.default_value-.74)<.001:
                    lo.default_value,hi.default_value=.26,.57
                if abs(lo.default_value-.25)<.001 and abs(hi.default_value-.50)<.001:
                    lo.default_value,hi.default_value=.22,.46
                if abs(lo.default_value-.42)<.001 and abs(hi.default_value-1)<.001:
                    lo.default_value=.69
            if nd.type=='BUMP' and nd.inputs['Distance'].default_value>.0006:
                nd.inputs['Distance'].default_value=.00049

def plank():
    from math import exp
    ob=bpy.data.objects.get('FOLDS_elm')
    if not ob:return
    m=ob.active_material
    # Suppress the regular rings and warp along the vertical face.
    for n in m.node_tree.nodes:
        if n.type=='TEX_WAVE':
            n.inputs['Distortion'].default_value=.4
            n.inputs['Scale'].default_value=24.
        if n.type=='VECT_MATH' and n.operation=='MULTIPLY':
            v=n.inputs[1].default_value
            if abs(v[1]-.016)<.00001:
                v[1]=.006
                v[2]=.0026
    attr=ob.data.attributes['FOLDS_checking'].data
    for i,v in enumerate(ob.data.vertices):
        x,y,z=v.co*1000
        if y>-166 or abs(x)>217:continue
        depth=18-z
        dent=sum(h*exp(-((x-c)/r)**2-((depth-b)/s)**2)
                 for c,r,b,s,h in [(-184,2,7,4,.65),(-151,3,12,2,.48),(-97,2.4,4.7,2.4,.84),(-42,4,17,4,.5)])
        w=min(1,max(0,(depth-1.3)/2.7))
        v.co.y+=.001*(dent-w*.8*(y+169.78)) if depth<29 else 0.
        attr[i].value=min(1,attr[i].value+.37*dent+w*.29)
    # Ease the light across the rounded arris, retaining the larger cuts.
    import numpy as np
    co=np.empty((len(ob.data.vertices),3),np.float32)
    ob.data.vertices.foreach_get('co',co.ravel())
    avg=sum(np.roll(co,k,axis=0) for k in range(-5,6))/11.
    s=(co[:,1]<-.165)&(np.abs(co[:,0])<.211)&(co[:,2]>.013)
    co[s,1:]=co[s,1:]*.27+avg[s,1:]*.73
    ob.data.vertices.foreach_set('co',co.ravel())
    ob.data.update()

def rinse():
    import numpy as np
    m=bpy.data.materials.get('RINSE_clear rinse')
    if m:
        b=craft.principled(m)
        b.inputs['Specular IOR Level'].default_value=.5
        b.inputs['Coat Weight'].default_value=.025
        b.inputs['Roughness'].default_value=.047
        m.node_tree.nodes['RINSE_soft reflection'].inputs['Color'].default_value=(.029,.033,.036,1)
    for name,fac in [('late drip',1.47),('slip',1.36),('inside tear',1.45),('pinned meniscus',1.35),('drip heel',1.27)]:
        ob=bpy.data.objects.get('RINSE_'+name)
        if not ob:continue
        for key in ob.data.shape_keys.key_blocks:
            p=np.empty((len(key.data),3),np.float32)
            key.data.foreach_get('co',p.ravel())
            if name=='late drip':
                c=p.mean(axis=0)
                p[:,:2]=c[:2]+(p[:,:2]-c[:2])*fac
                p[:,2]+=(p[:,2]-c[2])*.22
            elif name in ('slip','inside tear','pinned meniscus'):
                a=p.reshape((-1,41 if name=='slip' else 21,3))
                left=a[:,0:1].copy()
                right=a[:,-1:].copy()
                mid=(left+right)/2
                axis=right-left
                axis/=np.maximum(1.e-9,np.linalg.norm(axis,axis=-1,keepdims=True))
                along=np.sum((a-mid)*axis,axis=-1,keepdims=True)*axis
                a[:]=mid+along*fac+(a-mid-along)*(.81 if name=='slip' else 1.15)
            else:
                p[:,:2]+=(p[:,:2]-p[:,:2].mean(axis=0))*(fac-1)
            key.data.foreach_set('co',p.ravel())
    # Rest the paddle across the near side of the saucer.
    for name in ['nicked spatula','paddle score and remnants','filling on blade']:
        ob=bpy.data.objects.get('RINSE_'+name)
        if ob:
            ob.rotation_euler.z=.46
            ob.location.y+=.024

def blade():
    """A worn slicing cleaver. Its heel and handle run out of the frame.
    The light returns from a narrow ground bevel, interrupted by nicks."""
    import shared, region_folds as folds
    from math import sin,cos,pi,exp
    def steel(name,polish):
        a=folds.Surface(bpy.data.materials.new('S3_'+name))
        a.m.diffuse_color=(.23,.22,.21,1)
        grind=a.noise(1860,2,a.scale(a.coord,(.14,1,.76)),dist=.15)
        pits=a.noise(876,2)
        touch=a.noise(76,3.7,dist=.39)
        patina=a.ramp(a.add(touch,a.mul(.38,pits)),.56,.87)
        color=a.mix(patina,'#908F86','#4A4743')
        color=a.mix(a.ramp(pits,.61,.72),color,'#3C2D23')
        color=a.mix(polish,color,'#C2BCB0')
        a.put('Base Color',color)
        a.put('Metallic',.85)
        a.put('Roughness',a.add(a.ramp(grind,.31,.73,.29,.51),a.mul(.23,patina)))
        a.put('Normal',a.bump(a.add(grind,a.mul(.4,pits)),.000068,.46))
        return a.m
    face=steel('forged steel',.04)
    edge=steel('honed edge',.72)
    v,f,mats=[],[],[]
    section=[(0,.11),(.22,.31),(1.12,.67),(7.45,1.32),(16,1.75),
             (62,3.24),(68,3.3),(68.3,3.1),(68.3,.22),(68,.04),(7,.03)]
    n=len(section)
    for j in range(195):
        y=j*.93
        bow=1.45*(1-y/183)**4
        nick=.34*exp(-((y-12.4)/.93)**2)+.21*exp(-((y-27.)/.94)**2)
        for k,(d,h) in enumerate(section):
            inset=(bow+nick+.067*sin(y*2.7))*(1-d/68)**4
            toe=2.1*(1-d/68)**5+.46*sin(.193*d)
            run=y+toe*(1-y/181)**6
            x=-d-inset
            z=h+.035*sin(y*.36+d*.8)
            v.append((x*.001,run*.001,z*.001))
            if j:
                a=n*(j-1)+k
                b=n*(j-1)+(k+1)%n
                f.append((a,a+n,b+n,b))
                mats.append(int(k<3))
    f.extend([tuple(range(n)),tuple(reversed(range(len(v)-n,len(v))))])
    mats.extend([0,0])
    ob=shared._mesh('S3_slicing blade',v,f,face,(1.233,2.398,.976),(0,0,.12))
    ob.data.materials.append(edge)
    ob.data.polygons.foreach_set('material_index',mats)
    mod=ob.modifiers.new('Worn corners','BEVEL')
    mod.width=.00011
    mod.segments=3
    mod.limit_method='ANGLE'
    mod.angle_limit=.46
    ob.modifiers.new('Hammered flats','WEIGHTED_NORMAL')
    # Caked traces on the steel just above the grind.
    import random
    rnd=random.Random(891)
    grains=folds.Dust(rnd)
    for i in range(258):
        if i%17==0:
            u=rnd.uniform(8.5,46)
            v=rnd.uniform(4,17)
        x=max(8,rnd.gauss(u,1.7))
        y=max(2,rnd.gauss(v,1.05))
        h=1.32+.43*(x-7.45)/8.55 if x<16 else 1.75+1.49*(x-16)/46
        r=rnd.uniform(.045,.145)
        grains.particle((-x+1.45*(1-y/183)**4*(1-x/68)**4,y,h+.26*r),r)
    import numpy as np
    chalk=shared._mat('S3_blade dust','#EADDC7',.69)
    shared._mesh('S3_scrapings',np.asarray(grains.vertices)*.001,grains.faces,
                 chalk,ob.location,ob.rotation_euler,smooth=True)

def skitter():
    """Crumbled cake of loose flour. Separate drifts scud along the board
    on the first gust and settle in broken rows against the grain."""
    import random,shared,math
    import numpy as np
    col=bpy.data.collections.get('LIFE')
    if not col:return
    rng=random.Random(237)
    u=rng.uniform
    mat=shared._mat('LIFE_loose meal','#E8D7B9',.76,var=.21)
    # Drop and rebound are in mm, timed with the three lifting tails.
    for j,(cx,cy,l,w,yaw,count,fr) in enumerate([
            (37,84,24,4,.33,870,16),(49,63,32,3,-.27,670,22),
            (75,54,37,2.,1.47,700,33),(112,64,32,2.7,.36,520,48),
            (150,102,31,3.,-.84,615,70),(195,92,27,4,.17,480,86),
            (134,18,27,2.,.27,540,42),(31,41,22,2.9,-.34,410,16),
            (83,100,28,2.1,-.6,570,39),(152,56,41,1.7,-.13,545,63),
            (76,27,25,1.8,1.51,416,35)]):
        verts=[]; faces=[];drift=[];hop=[]
        for i in range(count):
            if not i%23:
                base=u(-l*.5,l*.5)
                side=rng.gauss(0,w*.78)
                clod=u(.59,1.25)
            a=base+rng.gauss(0,2.1)
            b=side+rng.gauss(0,w*.51)
            x=cx+a*math.cos(yaw)-b*math.sin(yaw)
            y=cy+a*math.sin(yaw)+b*math.cos(yaw)
            if x<4 or y<4 or (x<78 and y>87+x*.12):continue
            r=u(.067,.302)*clod
            if not i%23:r*=1.92
            h=u(.36,.89)*r
            idx=len(verts)
            verts.extend([(x,y,r*.28-h),(x+r*.13,y+r*.18,r*.28+h)])
            for k in range(5):
                angle=k*1.2566+u(-.33,.33)
                verts.append((x+math.cos(angle)*r*u(.8,1.38),y+math.sin(angle)*r*u(.8,1.16),r*u(-.1,.46)))
                d=idx+2+k
                e=idx+2+(k+1)%5
                faces.extend([(idx,e,d),(idx+1,d,e)])
            travel=(.22/max(.109,r))**1.65*u(.02,.51)
            if i%17==0:travel*=5.4
            drift.extend([(travel*1.4,travel*u(-.29,.68),0)]*7)
            hop.extend([(0,0,travel*u(.11,1.39))]*7)
        p=np.array(verts)
        ob=shared._mesh('LIFE_flour drift '+str(j),p*.001,faces,mat,(1.16,2.30,.976),col=col,smooth=True)
        ob.shape_key_add(name='settled')
        for name,delta,keys in [('drift',drift,[(0,0),(5,.28),(11,.84),(19,1)]),
                                ('lift',hop,[(0,0),(4,.41),(7,1),(10,.13),(13,.28),(17,0)])]:
            k=ob.shape_key_add(name=name)
            k.data.foreach_set('co',np.ascontiguousarray((p+delta)*.001,np.float32).ravel())
            for t,amt in keys:
                k.value=amt
                k.keyframe_insert('value',frame=fr+t)
