"""The last bowl | common parts for Blender 4.5, metres, Z up.

Import creates nothing. Default locations are absolute. Give each call its own short
prefix. All rotations XYZ Euler radians. Geometry goes in the active collection
(or pass collection=). Move the returned root, never scale the scene. No operators,
no files on disk at render time. wonton() and stock() need the installed kit/craft.py.
Includes the two pendants and kitchen tube. Add atmosphere, liquids, motion
and the architecture around these parts. Material factories take prefix first.

Example for allocating the set across builders (call each once, only one team
member should own each prop). Collection defaults to bpy.context.collection.
    import shared as s
    frame = s.hatch(prefix='Front_')
    panel = s.sign(prefix='Menu_')     # animate Menu_pivot rotation_euler.x
    paving = s.street(prefix='Flags_')
    west = s.lamp(prefix='West_')
    east = s.lamp(prefix='East_', east=True)
    tube = s.task_light(prefix='Tube_')
    stands = [s.stove(), s.bench(), s.rack(), s.cupboard()]
    details = [s.steamer(), s.radio(), s.calendar()]
    big = s.pot()
    little = s.pot(prefix='Small_', small=True)
    for stack,(x,y,n) in enumerate(((1.26,2.92,6),(1.48,2.99,4))):
        for i in range(n):
            s.bowl((x,y,.94+s.STACK_RISE*i),(0,0,i*.44),f'China{stack}_{i}_')

A only, starting pattern for the food builder, local offsets in metres:
    import craft
    vessel = s.bowl()
    heads = [(-.023,-.012,4.12),(.005,-.028,5.74),(.031,-.009,1.57),
             (-.037,.015,1.87),(-.014,.026,-.30),(.008,.002,2.99)]
    folds=[]
    for i,(dx,dy,angle) in enumerate(heads):
        z=s.SOUP_Z-.001*[2,4,6,5,3,5][i]
        folds.append(s.wonton((.18+dx,-.29+dy,z),(0,-.21 if i%2==0 else -.09,angle),
                              f'Wet{i}_',seed=i+5))
    craft.tuck(folds,vessel)
    soup=craft.liquid('Gold',vessel,s.SOUP_Z,s.stock('GoldBroth_'),touching=folds)
    # Finish with scattered scallion, white pepper, moving oil, steam and rim drops.

B only:
    mark = s.wet_ring()
    clean = s.bowl(s.RINSED_POS)
    # Make your board at BOARD_POS and BOARD_SIZE, then six, e.g.
    first = s.wonton((1.23,2.34,.986),(0,0,1.85),'Dry0_',raw=True,seed=5)

"""
import math
from math import sin, cos, pi, tau
import random
import sys
import bpy

TWILIGHT, SLATE, TEA, BOTTLE = '#586989','#53595C','#835033','#236357'
RICE, SEAL, INK, SHOOT = '#F0E6CF','#B63526','#1C4886','#91B941'
PALETTE = dict(twilight=TWILIGHT,slate=SLATE,tea=TEA,bottle=BOTTLE,
               rice=RICE,seal=SEAL,ink=INK,shoot=SHOOT)
ZERO = (0.,0.,0.)
BOWL_D, BOWL_H, FOOT_D, STACK_RISE = .160,.062,.067,.01245
BOWL_POS, RINSED_POS, SOUP_Z = (.18,-.29,.91),(1.28,2.18,.94),.9565
SHEET, THICKNESS, FILL_D = .080,.0006,.022
OPENING, COUNTER, HOOD = (2.64,1.60),(3.10,.72,.06),(3.60,1.30)
SILL_POS = (0,-.16,.88)
SIGN_SIZE, SIGN_POS = (.32,.028,.76),(-1.44,-.96,2.04)
LAMP_D, BULB_D = .32,.06
WEST, EAST = (-.83,-.66,2.10),(.83,-.66,2.10)
KELVIN = dict(west=2700,east=2950,tube=4300,coal=1500,sky=9000)
LAMP_WATTS = (42.,36.)
PITCH = (.60,.32)
RANGE, RANGE_POS = (.78,.74,.71),(-.82,.58,.12)
POT_D, POT_H, SMALL_SCALE = .46,.40,.52
POT_POS, SMALL_POS = (-.82,.58,.83),(1.10,-.22,.91)
STOCK_Z, WATER_Z = 1.165,1.08

def linear(s):
    """sRGB hex to scene-linear RGB triple."""
    c = bytes.fromhex(s.lstrip('#'))
    return tuple(t/12.92 if t<=.04045 else ((t+.055)/1.055)**2.4 for t in (v/255 for v in c))

def _obj(name, data, pos, rot, parent, col):
    o=bpy.data.objects.new(name,data)
    (col if col is not None else bpy.context.collection).objects.link(o)
    o.parent=parent
    o.location=pos
    o.rotation_euler=rot
    if data is None: o.empty_display_size=.06
    return o

def _mesh(name,v,f,mat,pos=ZERO,rot=ZERO,parent=None,col=None,smooth=False):
    me=bpy.data.meshes.new(name)
    me.from_pydata(v,[],f)
    me.update()
    me.materials.append(mat)
    if smooth: me.polygons.foreach_set('use_smooth',[True]*len(f))
    return _obj(name,me,pos,rot,parent,col)

def _mat(name,h,rough=.45,metal=0.,grain=0.,depth=.0004,stretch=(1,1,1),
         wear=None,coat=0.,var=.28,emit=None):
    """Object-space mottling, small relief and optional patches of exposed substrate."""
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*linear(h),1)
    m.use_nodes=True
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=nt.links.new
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.13
    if emit:
        p.inputs['Emission Color'].default_value=(*emit[0],1)
        p.inputs['Emission Strength'].default_value=emit[1]
        m.cycles.emission_sampling='NONE'
    if grain:
        tc=node('TexCoord',-1250,120)
        coord=tc.outputs['Object']
        if stretch!=(1,1,1):
            mult=node('VectorMath',-1050,120)
            mult.operation='MULTIPLY'
            link(coord,mult.inputs[0])
            mult.inputs[1].default_value=stretch
            coord=mult.outputs[0]
        def noise(freq,y):
            n=node('TexNoise',-820,y)
            n.inputs['Scale'].default_value=freq
            n.inputs['Detail'].default_value=4.
            n.inputs['Roughness'].default_value=.62
            link(coord,n.inputs['Vector'])
            return n.outputs['Fac']
        cloudy=noise(grain,380)
        fine=noise(grain*8,-100)
        r=node('ValToRGB',-530,370)
        link(cloudy,r.inputs[0])
        e=r.color_ramp.elements
        e[0].position=.23
        e[0].color=tuple(x*(1-var) for x in linear(h))+(1.,)
        e[1].position=.74
        e[1].color=tuple(x*(1+var) for x in linear(h))+(1.,)
        if wear:
            e[0].color=(*linear(wear),1.)
            e[0].position=.334
            e.new(.36).color=tuple(x*(1-var) for x in linear(h))+(1.,)
        link(r.outputs[0],p.inputs['Base Color'])
        rr=node('MapRange',-500,60)
        link(cloudy,rr.inputs[0])
        spread=min(rough*.8,.22)
        rr.inputs['To Min'].default_value=rough-spread
        rr.inputs['To Max'].default_value=rough+spread
        link(rr.outputs[0],p.inputs['Roughness'])
        b=node('Bump',-300,-240)
        b.inputs['Strength'].default_value=.38
        b.inputs['Distance'].default_value=depth
        link(fine,b.inputs['Height'])
        link(b.outputs[0],p.inputs['Normal'])
        if coat: link(b.outputs[0],p.inputs['Coat Normal'])
    return m

_FACES=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
def _cuboid(pos,size):
    x,y,z=pos
    a,b,c=[s*.5 for s in size]
    return [(x+i*a,y+j*b,z+k*c) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]

def _bevel(o,r):
    if r:
        b=o.modifiers.new(o.name+' edge','BEVEL')
        b.width=r
        b.segments=3
        b.harden_normals=True
    return o

def _box(n,parent,mat,pos,size,r=.002,rot=ZERO):
    return _bevel(_mesh(n,_cuboid(ZERO,size),_FACES,mat,pos,rot,parent,parent.users_collection[0]),r)

def _wire(n,root,m,pts,r,cyclic=False):
    data=bpy.data.curves.new(n,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=r
    data.bevel_resolution=3
    data.use_fill_caps=True
    s=data.splines.new('POLY')
    s.points.add(len(pts)-1)
    for a,b in zip(s.points,pts): a.co=(*b,1)
    s.use_cyclic_u=cyclic
    data.materials.append(m)
    return _obj(n,data,ZERO,ZERO,root,root.users_collection[0])

def _turn(name,profile,mats,pos=ZERO,rot=ZERO,parent=None,col=None,N=96,warp=None):
    # Walk from underside centre out, then up and back in. Optional third
    # number of each sample is the material index for the NEXT strip.
    v,f,slots=[],[],[]
    prev=None
    for j,row in enumerate(profile):
        r,z=row[:2]
        ring=[]
        for i in range(N if r else 1):
            a=i*tau/N
            rr,zz=warp(r,z,a,j) if warp and r else (r,z)
            ring.append(len(v))
            v.append((rr*cos(a),rr*sin(a),zz))
        if prev is not None:
            for i in range(N):
                k=(i+1)%N
                if len(prev)==1: face=(prev[0],ring[k],ring[i])
                elif len(ring)==1: face=(prev[i],prev[k],ring[0])
                else: face=(prev[i],prev[k],ring[k],ring[i])
                f.append(face)
                slots.append(idx)
        prev=ring
        idx=row[2] if len(row)>2 else 0
    if parent is not None: col=parent.users_collection[0]
    o=_mesh(name,v,f,mats[0],pos,rot,parent,col,True)
    for m in mats[1:]: o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',slots)
    return o

def _disc(n,root,m,pos,r,h,rot=ZERO,N=36):
    a=h*.5
    d=min(a*.22,r*.16,.0018)
    return _turn(n,[(0,-a),(r-d,-a),(r,-a+d),(r,a-d),(r-d,a),(0,a)],[m],pos,rot,root,N=N)

def bowl(position=BOWL_POS, rotation=ZERO, prefix='Bowl_', collection=None):
    """Open, closed-wall vessel mesh. Foot centre at position. Use directly with craft.tuck/liquid."""
    p=prefix
    cream=_mat(p+'porcelain',RICE,.24,grain=125,depth=.000028,coat=.52,var=.06)
    blue=_mat(p+'underglaze',INK,.23,grain=300,depth=.000026,coat=.52,var=.55)
    clay=_mat(p+'biscuit','#B89770',.72,grain=480,depth=.00012,var=.45)
    # Profile in mm. Two hand-turned bands outside, one just inside the lip.
    section=[(0,5),(26,5),(28,4.8),(29,4),(29.4,1,2),(29.9,0,2),
             (32.9,0,2),(33.5,.8),(34,5.2),(34.8,6.3),(38,7.4),(42,8.7),
             (47,10.8),(52,13.5),(57,16.9),(62,21.1),(66,25.7),(69.3,30.7),
             (72.1,36),(74.3,41.5),(76.1,46.7),(76.8,49,1),(77.13,50.1),
             (77.8,52.5,1),(78.56,55.4),(79.3,58),(79.95,59.65),(80,60.45),
             (79.7,61.3),(79,61.85),(78.2,62),(77.4,61.8),(76.8,61.15),
             (76.45,60),(75.9,58,1),(75.45,56.25),(74.25,52),(72.1,45),
             (69.7,38.5),(67.1,33),(64,27.8),(60,23.3),(55,19.2),(50,16.3),
             (44,14.1),(38,12.5),(31,11.1),(24,10.3),(16,9.9),(0,9.7)]
    def warp(r,z,a,j):
        d=.00015*sin(5*a+.3)+.00008*sin(9*a+z*23)
        return r+d*min(1,z*80),z+(.00018*sin(3*a)+.00008*sin(11*a))*min(1,z*45)
    ob=_turn(p+'bowl',[(r*.001,z*.001,*k) for r,z,*k in section],
             [cream,blue,clay],position,rotation,None,collection,256,warp)
    # Brush strokes follow the wall. Curved stems with pointed cobalt leaves.
    v,f=[],[]
    def xyz(x,z,base):
        a=base+x/71
        k=next(i for i in range(10,23) if section[i+1][1]>=z)
        r0,z0=section[k][:2]
        r1,z1=section[k+1][:2]
        r=(r0+(r1-r0)*(z-z0)/(z1-z0))*.001
        r,h=warp(r,z*.001,a,k)
        return ((r+.000035)*cos(a),(r+.000035)*sin(a),h)
    for i in range(6):
        base=-pi/2+i*tau/6
        def stroke(x0,z0,x1,z1,bend,width):
            for j in range(37):
                t=j/36
                x=x0+(x1-x0)*t
                z=z0+(z1-z0)*t+bend*4*t*(1-t)
                dx,dz=x1-x0,z1-z0+bend*(4-8*t)
                s=(.045+width*sin(pi*t)**.8*(1.16-.45*t))/math.hypot(dx,dz)
                k=len(v)
                for lane in range(7):
                    side=lane/3-1
                    v.append(xyz(x-dz*s*side,z+dx*s*side,base))
                    if j and lane:
                        a=k+lane
                        f.append((a-8,a-1,a,a-7))
        stroke(-23,22,21,39,2,.63)
        stroke(-14,27,-22,39,2,1.95)
        stroke(-9,30,-6,44,2,2.2)
        stroke(-6,31,10,24,-3,2.55)
        stroke(0,34,13,45,2,2.3)
        stroke(6,35.6,25,33,-2,1.9)
    _mesh(p+'six sprays',v,f,blue,parent=ob,col=ob.users_collection[0],smooth=True)
    return ob

def wonton(position=(.18,-.29,.9525), rotation=ZERO, prefix='Fold_', raw=False, seed=1, collection=None):
    """Position is filling centre. At identity tilt put raw centres 0.010 m above board.
    Z rotation points loose tails, starting along +X. Change seed AND heading per fold."""
    import craft
    col=collection if collection is not None else bpy.context.collection
    m=craft.dough(prefix+'skin',color=linear(RICE) if raw else (.94,.82,.52),
                  wet_coat=.025 if raw else .58,see_through=.20 if raw else .31,
                  wrinkles=.45 if raw else .98,thickness_mm=.6,seed=seed)
    meat=_mat(prefix+'mince','#DD9984',.51,grain=185,depth=.00065,var=.58)
    bs=meat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Subsurface Weight'].default_value=.66
    bs.inputs['Subsurface Scale'].default_value=.0025
    ob=craft.wonton(prefix+'wonton',position,size=SHEET,seed=seed,dough_mat=m,
                    filling_mat=meat,collection=col,filling=FILL_D,sheet_mm=THICKNESS*1000,heading=rotation[2])
    ob.rotation_euler=rotation
    # Shape the filling and skin together. Small asymmetries from pinching,
    # corners puffed up when freshly folded or spreading and floating when boiled.
    rng=random.Random(seed*157+31)
    phase=rng.uniform(0,tau)
    width=rng.uniform(1.02,1.23)
    loft=rng.uniform(.006,.014) if raw else rng.uniform(.005,.009)
    for part in [ob,*ob.children]:
        for v in part.data.vertices:
            x,y,z=v.co
            t=max(0,min(1,(x-.0065)/.024))
            t=t*t*(3-2*t)
            crease=sin(420*y+phase+80*z)*sin(270*x+180*z-phase)
            broad=sin(195*y+phase+110*x)
            v.co.x=x*(1+.045*broad)+.0006*crease
            v.co.y=y*(width+.20*t+.051*crease)+.00046*sin(160*x+phase)
            h=z*(1+.085*broad)+.00046*crease+t*(loft+.0028*broad)
            if raw:
                h=max(-.00948,h*1.09-.0008)
            v.co.z=h
        part.data.update()
    for mod in ob.modifiers: mod.name=prefix+mod.name
    return ob

def pot(position=None, rotation=ZERO, prefix='Pot_', small=False, collection=None):
    """Bare open vessel as root. Use craft.liquid(prefix,root,STOCK_Z or WATER_Z,mat)."""
    if position is None: position=SMALL_POS if small else POT_POS
    p=prefix
    silver=_mat(p+'spun aluminium','#ADAFAE',.34,.88,7,.00024,(1,1,12),var=.27)
    burned=_mat(p+'patina','#564A3E',.55,.52,21,.00046,(1,1,3),'#302D2B',var=.68)
    soot=_mat(p+'soot','#302D2A',.73,.18,33,.00058,wear='#544334',var=.64)
    sheen=_mat(p+'polished edge','#CECBC0',.23,.93,68,.00011,(1,1,9))
    iron=_mat(p+'oxidised grips','#534941',.36,.76,50,.0003,wear='#AD9376')
    profile=[(0,0,2),(.197,0,2),(.207,.001,2),(.214,.004,2),(.218,.010,2),
             (.22,.019,2),(.22,.043,1),(.22,.071,1),(.2205,.083,0),(.221,.13),(.2212,.17),(.2213,.185),
             (.2214,.205),(.2215,.225),(.222,.288),(.222,.353),(.222,.367,3),(.2228,.370),
             (.2228,.389,3),(.225,.390,3),(.228,.391,3),(.230,.394,3),
             (.2295,.397,3),(.227,.3995,3),(.223,.400,3),(.220,.399,3),
             (.2185,.397,3),(.218,.393),(.218,.375),(.2175,.33),(.217,.288),(.2165,.205),(.216,.13),(.216,.083),(.216,.022),
             (.214,.015),(.211,.011),(.202,.007),(0,.007)]
    def dents(r,z,a,j):
        q=sin(3*a+z*7)+.3*sin(7*a-z*13)+.15*sin(19*a+z*25)
        dd=.0011*q-.006*math.exp(-((z-.186)/.049)**2-35*(1-cos(a+1.16)))
        return r+dd,z+.006*(sin(a*7)+.5*sin(a*15+1)+.4*sin(29*a)) if j in (6,7,8) else z
    ob=_turn(p+'stockpot',profile,[silver,burned,soot,sheen],position,rotation,None,collection,160,dents)
    for s in (-1,1):
        pts=[(s*.218,-.069,.303),(s*.251,-.069,.317)]
        pts.extend((s*(.251+.027*sin(a)),-.042-.027*cos(a),.317+.008*sin(a)) for a in [i*pi/24 for i in range(1,13)])
        pts.extend((s*(.251+.027*cos(a)),.042+.027*sin(a),.317+.008*cos(a)) for a in [i*pi/24 for i in range(13)])
        pts.append((s*.218,.069,.303))
        _wire(p+'ear',ob,iron,pts,.009)
        for side in (-1,1):
            _box(p+'lug',ob,sheen,(s*.212,side*.069,.303),(.009,.044,.085),.004,(0,0,s*side*.302))
            for z in (.278,.328):
                _disc(p+'rivet',ob,sheen,(s*.216,side*.069,z),.007,.008,(0,pi/2,s*side*.302))
    if small: ob.scale=(SMALL_SCALE,)*3
    return ob

def stove(position=RANGE_POS, rotation=ZERO, prefix='Coal_', collection=None):
    """Masonry stand with a recessed east-facing firebox. Animate the Coal_ember emission locally."""
    p=prefix
    root=_obj(p+'range',None,position,rotation,None,collection)
    mortar=_mat(p+'lime','#645D54',.88,grain=31,depth=.0025,wear='#383632')
    bricks=[_mat(p+'brick',h,.79,grain=9,depth=.003,wear='#493F37',var=.53)
            for h in ('#75493A','#67453B','#584239','#826052','#52423D')]
    steel=_mat(p+'iron','#353334',.45,.72,13,.0009,wear='#805437')
    ash=_mat(p+'ash','#242223',.82,grain=38,depth=.003)
    coal=_mat(p+'ember','#8D3819',.74,grain=29,depth=.003,emit=((1,.105,.008),3.2))
    _box(p+'heart',root,mortar,(-.05,0,.33),(.653,.704,.646),.012)
    _box(p+'flue',root,ash,(.305,0,.315),(.065,.33,.25),.004)
    rng=random.Random(32)
    for i in range(8):
        z=.042+i*.081
        for s in (-1,1):
            bounds=[-.39,-.13,.13,.39] if i%2 else [-.39,-.26,0,.26,.39]
            for a,b in zip(bounds,bounds[1:]):
                _box(p+'course',root,rng.choice(bricks),((a+b)/2,s*.335,z),
                     (b-a-.006,.07,.075),.005,(0,rng.uniform(-.007,.007),0))
            for k in (-1,1):
                _box(p+'jamb',root,rng.choice(bricks),(s*.355,k*.225,z),(.07,.144,.075),.0045)
            if s<0 or i not in (2,3,4):
                _box(p+'end',root,rng.choice(bricks),(s*.355,0,z),(.07,.295,.075),.005)
    _box(p+'cap',root,steel,(0,0,.668),(.78,.74,.04),.008)
    _disc(p+'hob',root,steel,(0,0,.699),.244,.022,N=96)
    for s in (-1,1):
        _box(p+'door stile',root,steel,(.384,s*.162,.286),(.022,.035,.288),.004)
        _box(p+'door rail',root,steel,(.384,0,.286+s*.127),(.022,.319,.034),.005)
    for j in range(3):
        for i in range(9):
            _box(p+'cinder',root,coal if rng.random()>.44 else ash,
                 (.351,rng.uniform(-.005,.005)+(i-4)*.031,.19+.032*j+rng.uniform(-.009,.009)),
                 (.031,.03,.03),.008,(rng.random(),rng.random(),rng.random()))
    for j in range(-3,4): _box(p+'grate',root,steel,(.386,.041*j,.283),(.016,.012,.22),.003)
    return root

def _hot_core(m,color,strength,bulb):
    # Hold detail in the lamp on camera and in wet reflections. Keep actual
    # painted enamel for diffuse bounce inside the shade.
    nt=m.node_tree
    n=nt.nodes.new
    link=nt.links.new
    out=nt.nodes.get('Material Output')
    out.location=(1020,100)
    glow=n('ShaderNodeEmission')
    glow.location=(410,-240)
    glow.inputs['Color'].default_value=(*color,1.)
    glow.inputs['Strength'].default_value=strength
    if bulb:
        edge=n('ShaderNodeLayerWeight')
        edge.location=(-100,-260)
        ramp=n('ShaderNodeMapRange')
        ramp.location=(150,-250)
        ramp.inputs['To Min'].default_value=strength*1.35
        ramp.inputs['To Max'].default_value=strength*.46
        link(edge.outputs['Facing'],ramp.inputs[0])
        link(ramp.outputs[0],glow.inputs['Strength'])
        link(glow.outputs[0],out.inputs[0])
    else:
        mix=n('ShaderNodeMixShader')
        mix.location=(780,100)
        paths=n('ShaderNodeLightPath')
        paths.location=(230,550)
        visible=n('ShaderNodeMath')
        visible.location=(500,500)
        visible.operation='MAXIMUM'
        link(paths.outputs['Is Camera Ray'],visible.inputs[0])
        link(paths.outputs['Is Glossy Ray'],visible.inputs[1])
        link(visible.outputs[0],mix.inputs[0])
        link(nt.nodes.get('Principled BSDF').outputs[0],mix.inputs[1])
        link(glow.outputs[0],mix.inputs[2])
        link(mix.outputs[0],out.inputs[0])
        m.cycles.emission_sampling='NONE'

def lamp(position=None, rotation=ZERO, prefix='Lamp_', east=False, collection=None):
    """Origin at bulb centre. Includes shadow-free visible opal bulb and ONE real point lamp."""
    p=prefix
    if position is None: position=EAST if east else WEST
    root=_obj(p+'drop',None,position,rotation,None,collection)
    green=_mat(p+'enamel',BOTTLE,.28,.23,34,.00013,wear='#3B3029',coat=.33)
    white=_mat(p+'reflector',RICE,.33,.12,53,.00014,wear='#86745E',coat=.22)
    edge=_mat(p+'lip','#3B352C',.42,.62,48,.00025,wear='#956440')
    bronze=_mat(p+'brass','#95673B',.33,.84,69,.0002,wear='#473527')
    cord=_mat(p+'rubber','#282420',.62,grain=88,depth=.00013)
    a=[(.024,.129),(.051,.126),(.056,.121),(.058,.117),(.06,.102),
       (.068,.092),(.107,.079),(.147,.054),(.156,.047,2),(.160,.043,2),(.160,.040,2),
       (.158,.038,2),(.155,.038,2),(.153,.041,1),(.153,.046,1),(.145,.052,1),
       (.105,.076,1),(.066,.089,1),(.057,.1,1),(.052,.119,1),(.023,.124,1),(.024,.129)]
    _turn(p+'shade',a,[green,white,edge],parent=root,N=144)
    _disc(p+'socket',root,cord,(0,0,.104),.027,.102)
    for j in range(4): _disc(p+'rib',root,bronze if not j else cord,(0,0,.064+j*.007),.029,.003)
    _disc(p+'locknut',root,bronze,(0,0,.147),.031,.012)
    _disc(p+'collar',root,cord,(0,0,.164),.013,.024)
    _wire(p+'flex',root,cord,[(.004*sin(pi*i/16),0,.17+.36*i/16) for i in range(17)],.0042)
    rgb=(1,.447,.169) if east else (1,.389,.105)
    opal=_mat(p+'EMIT_opal',RICE,.32,emit=(rgb,10. if east else 12.))
    prof=[(BULB_D*.5*sin(i*pi/32),-BULB_D*.5*cos(i*pi/32)) for i in range(23)]
    prof.extend([(.020,.029),(.016,.038),(.015,.058),(0,.059)])
    _hot_core(opal,rgb,12. if east else 15.,True)
    _hot_core(white,rgb,3.7 if east else 4.2,False)
    bulb=_turn(p+'pearl',prof,[opal],parent=root,N=72)
    bulb.visible_shadow=False
    light=bpy.data.lights.new(p+'LAMP_filament','POINT')
    light.energy=LAMP_WATTS[int(east)]
    light.color=rgb
    light.shadow_soft_size=.028
    _obj(p+'LAMP_filament',light,ZERO,ZERO,root,root.users_collection[0])
    return root

def sign(position=SIGN_POS, rotation=ZERO, prefix='Sign_', collection=None):
    """Two readable faces, no fonts. Root position = board centre. Swing the child 'pivot' about X."""
    p=prefix
    root=_obj(p+'board',None,position,rotation,None,collection)
    col=root.users_collection[0]
    pivot=_obj(p+'pivot',None,(0,0,.38),ZERO,root,col)
    red=_mat(p+'lacquer',SEAL,.48,grain=22,depth=.00038,stretch=(2,1,.24),wear='#976B47',coat=.12)
    white=_mat(p+'chalk',RICE,.59,grain=62,depth=.00019,wear='#BD7251',var=.17)
    gold=_mat(p+'ochre','#DBA758',.48,grain=42,depth=.00025,wear='#904D28')
    iron=_mat(p+'wire','#564637',.43,.72,38,.0003)
    _box(p+'panel',pivot,red,(0,0,-.38),SIGN_SIZE,.006)
    for s in (-1,1):
        _wire(p+'hanger',root,iron,[(s*.105,-.016,.34),(s*.105,-.016,.39),
                   (s*.105,0,.408),(s*.105,0,.57)],.004)
        _disc(p+'stud',pivot,iron,(s*.105,0,-.04),.008,.039,(pi/2,0,0))
        _wire(p+'keyline',pivot,gold,[(x,s*.014,z) for x,z in
              [(-.14,-.067),(-.12,-.022),(.12,-.022),(.14,-.067),(.14,-.693),
               (.12,-.738),(-.12,-.738),(-.14,-.693)]],.0023,True)
    # The two characters for "wonton" use tapered strokes in hundredths of a character cell.
    cloud=[[(19,16),(23,19),(77,14),(84,20),(79,24),(22,28)],
           [(5,42),(10,44),(86,38),(95,44),(91,48),(9,53)],
           [(43,47),(55,48),(29,80),(76,72),(79,79),(26,91),(15,82),(23,77)],
           [(61,61),(67,61),(85,77),(89,88),(82,93),(75,82)]]
    swallow=[[(11,14),(71,7),(77,4),(87,12),(79,15),(17,20)],
             [(5,32),(83,26),(89,24),(96,32),(91,35),(8,40)],
             [(43,16),(55,14),(50,33),(40,47),(24,58),(3,65),(1,61),(22,49),(36,36)],
             [(53,34),(62,32),(76,44),(98,55),(89,63),(71,52)],
             [(22,57),(32,59),(34,95),(25,96)],
             [(28,58),(69,55),(75,52),(83,59),(79,66),(76,94),(67,94),(69,64),(29,67)],
             [(31,85),(72,82),(73,90),(30,93)]]
    for side in (-1,1):
        v,f=[],[]
        for strokes,top in ((cloud,-.07),(swallow,-.407)):
            for j,poly in enumerate(strokes):
                ids=list(range(len(v),len(v)+len(poly)))
                v.extend([(-side*(x-50)*.00258,side*(.01415+j*.000035),top-z*.00268) for x,z in poly])
                f.append(tuple(reversed(ids)))
        _mesh(p+'brush',v,f,white,parent=pivot,col=col)
    return root

def hatch(position=ZERO, rotation=ZERO, prefix='Pass_', collection=None):
    """Service window, sill, panel below sill and rain hood. Origin at road datum on wall axis.
    Leave X +/-1.32 and Z .85..2.45 open in the wall. Front cladding expects wall front Y=-.09.
    """
    p=prefix
    root=_obj(p+'window',None,position,rotation,None,collection)
    col=root.users_collection[0]
    paint=_mat(p+'shutter paint',BOTTLE,.53,grain=13,depth=.00048,stretch=(2,1,.23),wear='#926943',var=.4)
    base=_mat(p+'lower boards','#274E47',.56,grain=9,depth=.00068,stretch=(3,1,.19),wear='#634F3D',var=.54)
    oak=_mat(p+'cut face',TEA,.39,grain=21,depth=.00025,stretch=(.39,4.8,4.8),wear='#A97A50',coat=.16,var=.53)
    end=_mat(p+'end rail','#5F3E2A',.48,grain=21,depth=.00058,stretch=(.25,2,2),wear='#BF9362',var=.5)
    brass=_mat(p+'tarnish','#AA8850',.37,.76,49,.00028,wear='#574829')
    metal=_mat(p+'galvanised',SLATE,.42,.68,12,.00058,(1,.36,1),'#815238',var=.68)
    iron=_mat(p+'angle iron','#3B3934',.47,.68,24,.0005,wear='#845436')
    for s in (-1,1):
        _box(p+'post',root,paint,(s*1.265,0,1.68),(.11,.22,1.54),.006)
        for t in (-1,1):
            _box(p+'fillet',root,paint,(s*1.22,t*.113,1.64),(.024,.018,1.46),.003)
            for z in (1.02,1.93,2.26):
                _disc(p+'bolt',root,brass,(s*1.272,t*.111,z),.009,.006,(pi/2,0,0))
        _box(p+'cantilever',root,end,(s*1.23,-.30,.79),(.09,.45,.12),.005)
        _box(p+'brace',root,end,(s*1.23,-.285,.62),(.065,.084,.46),.006,(.765,0,0))
        _box(p+'outrigger',root,iron,(s*1.61,-.644,2.565),(.043,1.114,.048),.004,(.145,0,0))
        _wire(p+'stay',root,iron,[(s*1.61,-.084,2.12),(s*1.61,-.72,2.535)],.014)
        _box(p+'wall plate',root,iron,(s*1.61,-.101,2.33),(.071,.027,.58),.005)
    _box(p+'lintel',root,paint,(0,0,2.397),(2.42,.218,.106),.004)
    _box(p+'runner',root,end,(0,-.12,2.405),(2.68,.034,.058),.004)
    for i in range(17):
        _box(p+'apron',root,base,((i-8)*.168,-.109,.439),(.166,.035,.818),.003)
    for z in (.108,.755):
        _box(p+'crossrail',root,paint,(0,-.14,z),(2.90,.044,.105),.005)
    # Single continuous top, with dowel plugs and a hand-worn bullnose.
    _box(p+'sill',root,oak,SILL_POS,COUNTER,.008)
    _box(p+'nosing',root,end,(0,-.519,.873),(3.07,.006,.023),.002)
    for x in (-1.465,-1.23,-.57,.57,1.23,1.465):
        for y in (-.47,.142):
            _disc(p+'plug',root,end,(x,y,.9098),.007,.0006)
            _disc(p+'nail',root,brass,(x,y,.91005),.0026,.00034,N=12)
    # A formed metal sheet with channels down the slope.
    v,f=[],[]
    for i in range(36*16+1):
        x=i*HOOD[0]/576-1.8
        rise=.013*cos(i*tau/16)
        v.extend([(x,-1.2,2.53+rise),(x,.10,2.72+rise)])
        if i:
            a=2*i
            f.append((a-2,a,a+1,a-1))
    roof=_mesh(p+'tin roof',v,f,metal,parent=root,col=col,smooth=True)
    roof.modifiers.new(p+'gauge','SOLIDIFY').thickness=.0028
    for y in (-1.139,-.66,-.16):
        z=2.53+(y+1.2)*.19/1.3
        _box(p+'batten',root,iron,(0,y,z-.035),(3.54,.044,.045),.004)
        for i in range(-8,9):
            _disc(p+'washer',root,iron,(i*.2,y,z+.014),.011,.005,(.145,0,0),12)
    for x in (-.83,.83): _disc(p+'cable rose',root,iron,(x,-.66,2.55),.043,.026)
    return root

def wet_stone(prefix='Road_', color=SLATE):
    """Saturated granite for the street or adjoining paving. No artificial water plane."""
    m=_mat(prefix+'wet stone',color,.38,.025,4.8,.0018,coat=.53,var=.62)
    nt=m.node_tree
    p=nt.nodes.get('Principled BSDF')
    p.inputs['Coat IOR'].default_value=1.333
    # Wet outer reflection follows broad undulations, not every pore.
    cloud=next(n for n in nt.nodes if n.type=='TEX_NOISE' and n.inputs['Scale'].default_value<10)
    b=nt.nodes.new('ShaderNodeBump')
    b.location=(-310,-510)
    b.inputs['Strength'].default_value=.48
    b.inputs['Distance'].default_value=.0022
    nt.links.new(cloud.outputs['Fac'],b.inputs['Height'])
    nt.links.new(b.outputs[0],p.inputs['Coat Normal'])
    r=nt.nodes.new('ShaderNodeMapRange')
    r.location=(-535,-495)
    r.inputs['From Min'].default_value=.31
    r.inputs['From Max'].default_value=.66
    r.inputs['To Min'].default_value=.046
    r.inputs['To Max'].default_value=.26
    nt.links.new(cloud.outputs['Fac'],r.inputs[0])
    nt.links.new(r.outputs[0],p.inputs['Coat Roughness'])
    return m

def street(position=ZERO, rotation=ZERO, prefix='Road_', collection=None):
    """Shared paving X +-12, Y -7.68..0. Extend lane north of Y=0 locally.
    Wet crowns at Z=0 +/-1.8 mm. Gutter water Z=-.012. Add broken puddles in the lows.
    """
    p=prefix
    root=_obj(p+'road',None,position,rotation,None,collection)
    stone=[wet_stone(p+str(i)+'_',h) for i,h in enumerate((SLATE,'#485052','#565D60','#64645E','#484949'))]
    bed=_mat(p+'mortar','#2B2925',.59,grain=27,depth=.003,coat=.23)
    water=_mat(p+'channel','#262E2E',.115,grain=8,depth=.00013,coat=.68)
    grate=_mat(p+'rust','#534438',.38,.65,21,.0007,wear='#332D27')
    rng=random.Random(918)
    v,f,idx=[],[],[]
    for j in range(24):
        y1=-j*.32-.003-(.06 if j==5 else 0)
        y0=-(j+1)*.32+.003+(.06 if j==4 else 0)
        for i in range(-20,20+j%2):
            x0=max(-12,i*.60-.30*(j%2))+.0035
            x1=min(12,(i+1)*.60-.30*(j%2))-.0035
            z=rng.uniform(-.0018,.0018)
            k=len(v)
            for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]:
                v.append((x+rng.uniform(-.0025,.0025),y+rng.uniform(-.002,.002),z-.065))
            v.extend((x,y,z) for x,y,_ in v[k:k+4])
            f.extend(tuple(k+n for n in face) for face in _FACES)
            idx.extend([rng.randrange(len(stone))]*6)
    ob=_mesh(p+'flags',v,f,stone[0],parent=root,col=root.users_collection[0])
    for m in stone[1:]: ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',idx)
    _bevel(ob,.007)
    _box(p+'bed',root,bed,(0,-3.84,-.067),(24,7.68,.09),.001)
    _box(p+'runoff',root,water,(0,-1.60,-.019),(24,.132,.014),.002)
    for i in range(11):
        _box(p+'bar',root,grate,(1.19+.043*i,-1.60,-.008),(.018,.134,.014),.002)
    return root

# Kitchen landmarks that read even through the steam in the opening.
BENCH_POS, BENCH_SIZE = (1.44,2.70,.12),(.72,3.00,.82)
STEAMER_POS, STEAMER_D, STEAMER_H = (-1.065,1.43,.87),.39,.321
TUBE_POS, TUBE_LEN = (1.26,2.47,2.31),1.20
TUBE_WATTS = 76.
BOARD_POS, BOARD_SIZE = (1.39,2.47,.958),(.46,.34,.036)
PLASTER = '#BBAE8E'

def plaster(prefix='Wall_', color=PLASTER):
    """Smoke-yellowed lime. Apply to real-metre walls and layer local damp, tiles and stains over it."""
    return _mat(prefix+'limewash',color,.86,grain=2.7,depth=.00155,stretch=(1,1,.77),
                wear='#928975',var=.24)

def bench(position=BENCH_POS, rotation=ZERO, prefix='Bench_', collection=None):
    """Common long table, three drawers and a low slatted shelf. Origin floor centre. Top at .94.
    Leave all food, bowl stacks, chopping board and loose kit to the local builders."""
    p=prefix
    root=_obj(p+'bench',None,position,rotation,None,collection)
    oak=_mat(p+'rails','#68412E',.6,grain=10,depth=.00055,stretch=(2,.29,2),wear='#957557',var=.43)
    legs=_mat(p+'uprights','#553F2C',.62,grain=13,depth=.00071,stretch=(2,2,.2),wear='#9A7452',var=.56)
    brass=_mat(p+'black brass','#7D6239',.36,.71,32,.00073,wear='#342E26')
    for i,h in enumerate(('#926544','#8A6341','#836144','#735439')):
        m=_mat(p+'scrubbed elm',h,.53,grain=16,depth=.00046,stretch=(5,.35,5),wear='#715439',var=.4)
        _box(p+'top',root,m,((i-1.5)*.18,0,.79),(.1794,3,.06),.00135)
    for y in (-1.428,0,1.428):
        for x in (-.29,.29):
            _box(p+'leg',root,legs,(x,y,.38),(.078,.078,.76),.0045)
            _box(p+'shoe',root,brass,(x,y,.038),(.079,.079,.042),.002)
            _disc(p+'plug',root,legs,(x,y,.8198),.009,.0006)
        _box(p+'stretcher',root,oak,(0,y,.146),(.52,.065,.071),.003)
        _box(p+'rail',root,oak,(0,y,.676),(.52,.076,.168),.004)
    for i in range(6): _box(p+'rack',root,oak,((i-2.5)*.083,0,.195),(.069,2.90,.028),.003)
    for x in (-.29,.29): _box(p+'skirt',root,oak,(x,0,.674),(.071,2.92,.17),.003)
    for i in range(-1,2):
        y=i*.942
        _box(p+'drawer',root,oak,(-.339,y,.68),(.026,.93,.137),.0035)
        for j in (-1,1):
            _disc(p+'escutcheon',root,brass,(-.354,y+j*.071,.691),.016,.006,(0,-pi/2,0))
        _wire(p+'pull',root,brass,[(-.353,y-.071,.691),(-.382,y-.071,.66),
               (-.386,y-.061,.655),(-.386,y+.061,.655),(-.382,y+.071,.66),(-.353,y+.071,.691)],.005)
    return root

def steamer(position=STEAMER_POS, rotation=ZERO, prefix='Bamboo_', collection=None):
    """Three nested baskets and a woven lid. Supply a west shelf at Z=.87. Lid seam Z=1.14."""
    p=prefix
    root=_obj(p+'stack',None,position,rotation,None,collection)
    col=root.users_collection[0]
    honey=[_mat(p+'cane',h,.49,grain=13,depth=.00032,stretch=(1,1,14),wear='#7D5132',var=.42)
           for h in ('#B47A46','#C89154','#A86938','#B77B4E')]
    binding=_mat(p+'willow','#E2BD7D',.57,grain=46,depth=.00016,var=.36)
    brown=_mat(p+'toasted edge','#6D4528',.52,grain=62,depth=.00024,var=.44)
    # Rounded overlapping bands, stepped at the joints to catch rim light.
    for j in range(4):
        h=.09 if j<3 else .051
        z=.09*j
        profile=[(.181,0,2),(.191,0,2),(.193,.001,0),(.194,.003,0),(.194,.009,1),
                 (.195,.010,1),(.195,.014,0),(.194,.015,0),(.194,h-.010,1),
                 (.195,h-.009,1),(.195,h-.004,2),(.193,h-.001,2),(.19,h,2),(.181,h,0),
                 (.179,h-.002,0),(.179,.003,0),(.181,0,0)]
        _turn(p+'hoop',profile,[honey[j],binding,brown],(0,0,z),parent=root,N=120)
        for k in range(8):
            a=k*pi/4+j*.29
            for delta in (-.017,.017):
                u=a+delta
                _wire(p+'lash',root,binding,[(r*cos(u),r*sin(u),z+b) for r,b in
                       ((.191,.002),(.196,.007),(.195,h*.49),(.196,h-.005),(.190,h-.001))],.0021)
        _disc(p+'tray',root,honey[j],(0,0,z+.007),.184,.008,N=88)
    # Interleaved split cane, opposite signs of lift at every crossing.
    v,f,idx=[],[],[]
    pitch=.011
    for side in (-1,1):
        for i in range(-16,17):
            w=i*pitch
            limit=math.sqrt(.184**2-w*w)
            start=len(v)
            steps=max(10,int(2*limit/pitch*5))
            for j in range(steps+1):
                l=limit*(j*2/steps-1)
                z=.314+.003*(1-(l*l+w*w)/.034)+side*.00115*cos(pi*l/pitch)*(-1)**i
                for d in (-.00495,.00495):
                    v.append((l,w+d,z) if side==1 else (w-d,l,z))
                k=start+2*j
                if j:
                    f.append((k-2,k,k+1,k-1))
                    idx.append((i*7+side)%4)
    weave=_mesh(p+'woven lid',v,f,honey[0],parent=root,col=col,smooth=True)
    for m in honey[1:]: weave.data.materials.append(m)
    weave.data.polygons.foreach_set('material_index',idx)
    weave.modifiers.new(p+'splits','SOLIDIFY').thickness=.00063
    for dx in (-.006,0,.006):
        _wire(p+'lid loop',root,binding,[(dx,.05*cos(i*pi/32),.313+.042*sin(i*pi/32)) for i in range(33)],.0039)
    return root

def task_light(position=TUBE_POS, rotation=ZERO, prefix='Tube_', collection=None):
    """Single 4300 K work light parallel to the east wall, with local area emitter."""
    p=prefix
    root=_obj(p+'fixture',None,position,rotation,None,collection)
    col=root.users_collection[0]
    paint=_mat(p+'porcelain',RICE,.39,.29,28,.00021,wear='#836748')
    rubber=_mat(p+'leads','#342F29',.57)
    c=(1,.78,.47)
    glass=_mat(p+'EMIT_tube',RICE,.37,emit=(c,6.5))
    _hot_core(glass,c,6.5,True)
    _box(p+'ballast',root,paint,(0,0,.056),(.102,1.248,.064),.005)
    for s in (-1,1):
        _box(p+'socket',root,paint,(0,s*.607,.017),(.06,.026,.073),.004)
        _box(p+'wing',root,paint,(s*.07,0,.026),(.062,1.244,.003),.001,(0,s*.38,0))
        _wire(p+'cable',root,rubber,[(0,s*.49,.083),(0,s*.49,.817)],.004)
    tube=_disc(p+'glass',root,glass,ZERO,.019,TUBE_LEN,(pi/2,0,0))
    tube.visible_shadow=False
    data=bpy.data.lights.new(p+'LAMP_task','AREA')
    data.shape='RECTANGLE'
    data.size=.062
    data.size_y=TUBE_LEN
    data.energy=TUBE_WATTS
    data.color=c
    _obj(p+'LAMP_task',data,(0,0,-.023),ZERO,root,col)
    return root

def wet_ring(position=BOWL_POS, rotation=ZERO, prefix='Trace_', collection=None):
    """B only. Broken foot print with a thin glossy edge on the pass."""
    m=_mat(prefix+'wet timber','#583222',.105,grain=22,depth=.000012,
           stretch=(.3,4,4),coat=.85,var=.33)
    v,f=[],[]
    for j in range(257):
        a=tau*j/256
        w=.0021+.00064*sin(9*a)+.0005*sin(19*a+.9)+.00035*cos(7*a)
        mid=.0316+.00035*sin(11*a)+.0002*sin(33*a+.2)
        for i in range(7):
            t=i/3-1
            r=mid+w*t
            v.append((r*cos(a),r*sin(a),.000018+.00024*(1-t*t)))
            if j and i and not(28<j<35 or 178<j<182 or 214<j<218):
                k=len(v)-1
                f.append((k-8,k-7,k,k-1))
    return _mesh(prefix+'ring',v,f,m,position,rotation,None,collection,True)

CUPBOARD_POS, CUPBOARD_SIZE = (1.44,3.52,1.64),(.69,.32,1.17)
RADIO_POS, RADIO_SIZE = (1.41,3.265,1.314),(.32,.106,.174)
CALENDAR_POS, CALENDAR_SIZE = (1.44,3.344,1.77),(.28,.032,.38)
RACK_POS, RACK_SIZE = (-1.30,2.39,.12),(1.,2.62,.75)

def rack(position=RACK_POS, rotation=ZERO, prefix='Rack_', collection=None):
    """West worktop, origin on floor. Leave lower shelf free to dress."""
    p=prefix
    root=_obj(p+'stand',None,position,rotation,None,collection)
    old=_mat(p+'dark teak','#61412A',.51,grain=23,depth=.00053,stretch=(4,.28,3),wear='#352923',var=.54)
    iron=_mat(p+'brackets','#443F38',.46,.67,grain=32,depth=.00042,wear='#8B5437')
    for i in range(5): _box(p+'planks',root,old,((i-2)*.2,0,.725),(.198,2.62,.05),.003)
    for x in (-.437,.437):
        _box(p+'apron',root,old,(x,0,.646),(.071,2.56,.11),.004)
        for y in (-1.23,0,1.23):
            _box(p+'post',root,iron,(x,y,.31),(.049,.049,.62),.003)
            _disc(p+'head',root,iron,(x+math.copysign(.036,x),y,.65),.012,.008,(0,pi/2,0),6)
    _box(p+'shelf',root,old,(0,0,.161),(.815,2.53,.034),.003)
    return root

def cupboard(position=CUPBOARD_POS, rotation=ZERO, prefix='Press_', collection=None):
    """Cabinet fastened to east wall. South return serves as the radio shelf and calendar back."""
    p=prefix
    root=_obj(p+'press',None,position,rotation,None,collection)
    elm=_mat(p+'stained wood','#71482F',.51,grain=13,depth=.00048,stretch=(3,2,.29),wear='#9A7145',var=.43)
    dark=_mat(p+'lip','#472F23',.54,grain=17,depth=.00039,stretch=(.32,2,2),wear='#7B502F')
    brass=_mat(p+'pulls','#9B7138',.36,.7,grain=50,depth=.0002)
    _box(p+'body',root,elm,ZERO,CUPBOARD_SIZE,.004)
    for z in (-.558,.558):
        _box(p+'moulding',root,dark,(0,0,z),(.706,.337,.046),.005)
    for j in range(3):
        z=-.34+j*.34
        _box(p+'door',root,elm,(-.352,0,z),(.024,.302,.334),.004)
        _disc(p+'latch',root,brass,(-.372,-.103,z),.016,.021,(0,pi/2,0))
    for x in (-.23,.23):
        _box(p+'cleat',root,dark,(x,-.219,-.402),(.032,.036,.155),.002,(-.75,0,0))
        _box(p+'mount',root,dark,(.353,.02,x*1.9),(.018,.21,.09),.002)
    _box(p+'radio shelf',root,elm,(0,-.243,-.339),(.621,.17,.026),.003)
    return root

def radio(position=RADIO_POS, rotation=ZERO, prefix='Radio_', collection=None):
    """Unbranded red-brown portable. Front -Y. Base origin. The little amber dial is emissive."""
    p=prefix
    root=_obj(p+'wireless',None,position,rotation,None,collection)
    col=root.users_collection[0]
    bak=_mat(p+'bakelite','#683327',.32,grain=44,depth=.00013,wear='#A06441',coat=.32)
    black=_mat(p+'rubber','#282120',.47,grain=80,depth=.0002)
    bronze=_mat(p+'edge','#B68C5B',.38,.67,grain=96,depth=.00013,wear='#806141')
    zinc=_mat(p+'zinc','#968A70',.42,.58,grain=103,depth=.00017,wear='#705439')
    glass=_mat(p+'station dial','#9C6B32',.19,coat=.65,emit=((1,.34,.085),.86))
    white=_mat(p+'ivory',RICE,.41,grain=125,depth=.00013)
    needle=_mat(p+'pointer',SEAL,.35)
    _box(p+'case',root,bak,(0,0,.09),(.32,.106,.168),.011)
    for x in (-.112,.112):
        _box(p+'pad',root,black,(x,0,.004),(.04,.07,.008),.002)
        _disc(p+'hinge',root,bronze,(math.copysign(.16,x),0,.133),.012,.006,(0,pi/2,0))
    _wire(p+'loop',root,black,[(-.163,0,.133),(-.163,.048,.179),(-.149,.057,.184),
                               (.149,.057,.184),(.163,.048,.179),(.163,0,.133)],.005)
    _box(p+'surround',root,bronze,(-.054,-.054,.09),(.188,.005,.142),.002)
    _box(p+'grille',root,black,(-.054,-.057,.09),(.18,.003,.136),.001)
    v,f=[],[]
    for axis,count,gap in [(0,60,.003),(1,34,.004)]:
        for i in range(count):
            d=(i-(count-1)*.5)*gap
            k=len(v)
            v.extend(_cuboid((-.054+(d if not axis else 0),-.059-axis*.0004,.09+(d if axis else 0)),
                    (.18,.0007,.0013) if axis else (.0012,.0007,.136)))
            f.extend(tuple(k+j for j in face) for face in _FACES)
    _bevel(_mesh(p+'mesh',v,f,zinc,parent=root,col=col),.00018)
    _box(p+'tuner',root,black,(.095,-.054,.126),(.098,.007,.064),.003)
    _box(p+'scale',root,glass,(.095,-.058,.126),(.091,.002,.052),.0008)
    for j in range(25):
        _box(p+'ticks',root,white,(.054+j*.0034,-.0593,.135),(.00054,.0004,.015 if j%4==0 else .007),0)
    for j in (0,1): _box(p+'scale line',root,white,(.095,-.0595,.108+.008*j),(.084,.0005,.0007),0)
    _box(p+'needle',root,needle,(.107,-.0598,.126),(.0016,.0005,.05),0)
    for x,r in ((.064,.012),(.116,.026)):
        for m,y,rad,h in [(bronze,-.056,r+.003,.006),(black,-.065,r,.014),(zinc,-.073,r*.81,.004)]:
            _disc(p+'knob',root,m,(x,y,.056),rad,h,(pi/2,0,0),48)
        _box(p+'index',root,white,(x,-.0753,.056+.51*r),(.0013,.0008,.47*r),0)
    return root

def calendar(position=CALENDAR_POS, rotation=ZERO, prefix='Day_', collection=None):
    """Tear-off calendar for 18 September 1986. Rotate the 'flap' child about its local X axis.
    Negative angles lift the paper towards -Y. All marks are geometry."""
    p=prefix
    root=_obj(p+'day block',None,position,rotation,None,collection)
    col=root.users_collection[0]
    red=_mat(p+'vermilion',SEAL,.75,grain=151,depth=.00007,var=.27)
    ink=_mat(p+'carbon','#31292A',.83,grain=129,depth=.00009)
    page=_mat(p+'newsprint',RICE,.79,grain=180,depth=.00004,var=.055)
    edge=_mat(p+'cut paper','#D5C6A4',.86,grain=106,depth=.0001,stretch=(.1,1,6))
    _box(p+'block',root,edge,ZERO,CALENDAR_SIZE,.0015)
    _box(p+'binding',root,red,(0,-.008,.172),(.286,.031,.038),.0015)
    _box(p+'sheet',root,page,(0,-.0166,-.001),(.279,.0008,.325),.00024)
    # Build the stencilled digits and the brush lettering for "month" in the XZ plane.
    def bar(x,z,w,h,mat,angle=0):
        # Offset crossing strokes to keep their front faces distinct at grazing angles.
        depth=.01722+(.00007 if w>h else 0)+(.00004 if angle else 0)
        _box(p+'print',root,mat,(x,-depth,z),(w,.00036,h),0,(0,angle,0))
    def number(d,x,z,h,mat):
        w=.54*h
        t=h*.095
        for key in {1:'bc',8:'abcdefg',9:'abcdfg',6:'acdefg'}[d]:
            if key in 'agd':
                bar(x,z+(.5*h-t*.5)*(1-'agd'.index(key)),w-t*.5,t,mat)
            else:
                bar(x+(w-t)*(.5 if key in 'bc' else -.5),z+h*(.25 if key in 'bf' else -.25),t,h*.449,mat)
    for j,d in enumerate((1,9,8,6)): number(d,-.106+.024*j,.109,.033,ink)
    number(9,.049,.109,.052,red)
    for z in (.132,.116,.10): bar(.095,z,.036,.004,red)
    bar(.111,.108,.005,.05,red)
    bar(.078,.108,.005,.05,red,.12)
    bar(.107,.085,.012,.004,red)
    bar(0,.066,.244,.002,red)
    # Slab serif 1 and two punched oval bowls of the 8.
    bar(-.063,-.042,.032,.171,red)
    bar(-.063,-.12,.081,.017,red)
    bar(-.084,.026,.053,.022,red,-.49)
    for z,rx,rz in ((-.001,.054,.05),(-.08,.061,.054)):
        v,f=[],[]
        for j in range(72):
            a=j*tau/72
            for w,h in ((rx,rz),(rx-.030,rz-.022)):
                v.append((.043+w*cos(a),-.0175-(.0001 if z<-.01 else 0),z+h*sin(a)))
            k=j*2
            f.append((k,(k+2)%144,(k+3)%144,k+1))
        _mesh(p+'numeral',v,f,red,parent=root,col=col)
    hinge=_obj(p+'flap',None,(0,-.0172,-.144),ZERO,root,col)
    v,f=[],[]
    for j in range(33):
        x=j/32
        v.extend([((x-.5)*.279,0,0),((x-.5)*.279,-.002-.011*x**6,-.045+.004*x**5)])
        k=j*2
        if j: f.append((k-2,k-1,k+1,k))
    leaf=_mesh(p+'loose page',v,f,page,parent=hinge,col=col,smooth=True)
    leaf.modifiers.new(p+'paper','SOLIDIFY').thickness=.00018
    return root

def stock(prefix='Stock_', blanch=False):
    """Common pale gold stock or clear blanching water. Use with craft.liquid.
    Set the scene to 24 fps first. Drift is stored on the shader node tree."""
    import craft
    m=craft.broth(prefix+'water' if blanch else prefix+'stock',
                  color=(.87,.72,.36),depth_tint=0 if blanch else 10,
                  ior=1.335,oil=0 if blanch else .30,ripple=.45 if blanch else .30,
                  drift_mm_s=1.5,seed=0)
    anim=m.node_tree.animation_data
    if anim and anim.action: anim.action.name=prefix+'surface drift'
    return m
