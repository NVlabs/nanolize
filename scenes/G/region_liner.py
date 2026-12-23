"""LM-5 cabin liner • passive optical set, in metres.

The lead's shared cabin cut keeps all mechanical and optical datums. New
surfaces live on that cut. Neither the work lights nor the transparent window
assemblies are owned here. Seen chiefly across the top of S2. The upper
hatch edge also peeks out behind the keyboard in S4.
"""
import bpy
from math import sin, cos, pi, exp, tau, hypot
from mathutils import Vector, Quaternion
from random import Random
import base, shared, craft

SEED = 690720
SIDES = (1, -1)                         # +X is CDR, on screen left
BREAKER_ROWS = {1:5, -1:4}
BREAKERS_ACROSS = 15
LAMPS = ('Brow', 'Recess')
HATCH_HINGES = (3.740, 4.316)
FLOOR = base.FLOOR
STEP_Y, STEP_Z = base.MIDSTEP
TOP = base.LINER_TOP
HATCH = Vector(base.HATCH_FACE)
FRONT = (-pi/2, 0, 0)                  # local +Z toward an observer inside
DATUM = 'LINER_LM.'
BINDINGS = 4
BUNDLES = 3
TABS = 6
DIMPLES = 5
SCREWS_WORN = 4
GASKET_SQUEEZE = (-.293, -.188, .241)


PAD_WIDTH=.735
HOLES_ACROSS=80
PAD_STEP=PAD_WIDTH/HOLES_ACROSS
PAD_FASTENERS={1:((.095,.037),(.58,.038),(.928,.044)),
              -1:((.149,.046),(.697,.039))}
PAD_BANKS=((4,19),(21,39),(42,61),(63,76))

# Open breakers are a representative selection for visual scale.
OPEN_CB={1:((0,4),(0,10),(1,3),(2,6),(2,7),(4,9),(4,13)),
        -1:((0,10),(1,6),(1,8),(2,2),(3,4),(3,5),(3,11))}

WIRES_PER_BUNDLE=7
TIE_TAILS={(0,3),(1,0)}
KEEPS=((3,7),(3,6),(3,6))
LACE_STOPS=((.171,.365,.439,.593,.782,.838),
            (.225,.339,.467,.55,.703,.792,.917),(.235,.334,.49,.593,.675,.818))

# Local elastic displacement during throttle-up, measured in LM metres.
# A short inertial overshoot, first counterpulse and the new loaded rest.
# Flight timing from base, deflection a small reconstruction.
TAKE_UP=((-4,0.),(-.35,0.),(1,.32),(3,1.0),(5,.24),(7,.69),
         (9,.43),(11,.58),(14,.49),(18,.54),(23,.525),
         (32,.52),(35,.61),(37,.76),(40,.43),(43,.56),(47,.506),(53,.52))
FLEX=(Vector((.00035,.00115,-.00384)),Vector((.0007,.0024,-.00508)))


def materials(k):
    m = {key:bpy.data.materials[DATUM+name] for key,name in (
        ('wall','Frame'), ('enamel','Enamel'), ('shell','Liner'), ('black','Black'))}
    for name,color,metal,rough,scale,relief in (
        ('pad','B8AE9D',.02,.68,440,.00026), ('twill','C4BBA6',.01,.73,790,.00015),
        ('welt','ADA18B',.01,.75,550,.000132), ('tape','858989',.23,.401,359,.000073),
        ('lace','B4A68D',0,.61,620,.00011), ('wire','B47841',.19,.33,148,.000036),
        ('jacket','A3957C',.028,.58,710,.000067), ('shade','373C3A',.07,.735,497,.00006),
        ('loam','8B5432',.12,.4,169,.00003), ('coax','555954',0,.425,315,.000055),
        ('ink',shared.CARBON,.04,.73,320,.0001), ('rubber','323533',0,.68,350,.00014),
        ('rub','514F47',.03,.43,238,.00008), ('satin',shared.DURAL,.83,.34,218,.000045),
        ('grey','656964',.26,.51,155,.000074), ('tin','8C928F',.73,.42,167,.000049),
        ('hook','555954',.02,.86,1069,.00055), ('retainer','999E96',.39,.48,232,.000049),
        ('pearl',shared.PORCELAIN,.03,.64,225,.000061), ('duct','393E3D',.28,.59,160,.000049),
        ('oxidized','5B5950',.73,.5,236,.00009)):
        m[name] = k.mat(name,color,metal,rough,noise=scale,bump=relief)
    for i,key in enumerate(('shell','wall','twill','pad','enamel','tin','grey','tape','wire','coax')):
        craft.vary(m[key],hue=.007,value=.057,rough=.088,scale=10+i*.77,seed=7+i)
    stock_materials(m)
    # One cast of ivory, aged only where the cushions have been handled.
    # Stored on the cut mesh so bore walls inherit the same fade as the face.
    pad=m['pad'].node_tree
    P=pad.nodes.get('Principled BSDF')
    rub=pad.nodes.new('ShaderNodeAttribute')
    rub.attribute_name='LINER_Handling'
    rub.location=(-760,720)
    wear=pad.nodes.new('ShaderNodeMixRGB')
    wear.location=(-370,710)
    wear.blend_type='MULTIPLY'
    wear.inputs[2].default_value=(.74,.68,.61,1)
    pad.links.new(rub.outputs['Fac'],wear.inputs[0])
    pad.links.new(P.inputs[0].links[0].from_socket,wear.inputs[1])
    pad.links.new(wear.outputs[0],P.inputs[0])
    polish=pad.nodes.new('ShaderNodeMath')
    polish.location=(-355,495)
    polish.operation='MULTIPLY_ADD'
    polish.inputs[1].default_value=-.16
    pad.links.new(rub.outputs['Fac'],polish.inputs[0])
    pad.links.new(P.inputs['Roughness'].links[0].from_socket,polish.inputs[2])
    pad.links.new(polish.outputs[0],P.inputs['Roughness'])
    return m

def stock_materials(m):
    """Add the very shallow cross-grain of tape and the formed cover skins.
    The maps affect relief and the amount of light scattered at grazing angles.
    Keep their photographs' original colours out of the cabin.
    """
    import assets
    images={}
    def grain(mat,stock,patch,depth,amount,uv=False,stretch=(1,1,1),offset=(0,0,0)):
        data=mat.node_tree
        P=data.nodes.get('Principled BSDF')
        def node(t,x):
            n=data.nodes.new(t)
            n.location=(x,-1710-len(data.nodes)*5)
            return n
        lk=data.links.new
        tex=node('ShaderNodeTexCoord',-1380)
        mp=node('ShaderNodeMapping',-1150)
        mp.inputs['Scale'].default_value=tuple(v/patch for v in stretch)
        mp.inputs['Location'].default_value=offset
        lk(tex.outputs['UV' if uv else 'Object'],mp.inputs[0])
        im=node('ShaderNodeTexImage',-913)
        if stock not in images:
            imfile=bpy.data.images.load(assets.path(stock,'disp'),check_existing=False)
            imfile.name='LINER_Finish.'+stock
            imfile.colorspace_settings.name='Non-Color'
            imfile.pack()
            images[stock]=imfile
        im.image=images[stock]
        if not uv:
            im.projection='BOX'
            im.projection_blend=.13
        lk(mp.outputs[0],im.inputs[0])
        # Photo embossing added to the coarser pressed shape.
        b=node('ShaderNodeBump',-363)
        b.inputs['Distance'].default_value=depth
        b.inputs['Strength'].default_value=.7
        lk(im.outputs[0],b.inputs['Height'])
        lk(P.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
        lk(b.outputs[0],P.inputs['Normal'])
        v=node('ShaderNodeMapRange',-587)
        v.inputs[3].default_value=1.-amount
        v.inputs[4].default_value=1.+amount
        lk(im.outputs[0],v.inputs[0])
        tint=node('ShaderNodeMixRGB',-327)
        tint.blend_type='MULTIPLY'
        tint.inputs[0].default_value=1.
        lk(P.inputs['Base Color'].links[0].from_socket,tint.inputs[1])
        lk(v.outputs[0],tint.inputs[2])
        lk(tint.outputs[0],P.inputs['Base Color'])
    grain(m['tape'],'acg_foil002',.112,.00041,.207,True,(1.35,1,1),(.352,.13,0))
    grain(m['tape'],'acg_fabric004',.022,.00015,.11,True,(1,1.16,1))
    grain(m['twill'],'acg_fabric004',.026,.00033,.17,False,(1.18,1,1))
    grain(m['pad'],'acg_fabric004',.022,.000118,.086,False,(.86,1,1))

def surface(k,p,name,rows,mat,flip=False,smooth=True,thick=0,uv=None):
    """Grid of measured sections. Row stride in U, advancing rows in V."""
    n=len(rows[0])
    faces=[(a,a+1,a+n+1,a+n) for j in range(len(rows)-1)
           for a in range(n*j,n*j+n-1)]
    if flip: faces=[face[::-1] for face in faces]
    o=k.mesh(name,[v for row in rows for v in row],faces,mat,p,smooth)
    if uv:
        layer=o.data.uv_layers.new(name='LINER_Cut')
        layer.data.foreach_set('uv',[q for face in faces for a in face for q in uv[a]])
    if thick:
        mod=o.modifiers.new('LINER_Fold thickness','SOLIDIFY')
        mod.thickness=thick
        mod.offset=-1
    return o

def flashing(k,p,name,corners,mat,thickness=.002):
    o=k.mesh(name,corners,[tuple(range(len(corners)))],mat,p)
    mod=o.modifiers.new('LINER_Folded sheet','SOLIDIFY')
    mod.thickness=thickness
    mod.offset=0
    return o

def round_path(w,h,r,n=6):
    return [(sx*(w/2-r)+r*cos(a),sy*(h/2-r)+r*sin(a))
            for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for a in (pi/2*(i+j/n) for j in range(n+1))]

def screw(k,p,m,center,r=.0043,axis=(0,1,0),phase=0,used=False):
    """Driver cut into the crown. The tiny peened lip is on one slot edge."""
    q=Vector(axis).to_track_quat('Z','Y') @ Quaternion((0,0,1),phase)
    ctr=Vector(center)
    k.cyl('Dished washer',ctr,r*1.34,r*.21,m['oxidized'],p,q,16)
    k.cyl('Driver bed',ctr+q@Vector((0,0,r*.18)),r,r*.27,m['ink'],p,q,20)
    v=[]; f=[]
    for side in (1,-1):
        foot=len(v)
        for level,rad in ((.28,1),(.52,.975),(.65,.91),(.705,.82)):
            for j in range(13):
                angle=.123+(pi-2*.123)*j/12
                t=side*rad*sin(angle)
                if used and side>0 and j==0 and level>.32:t+=.122*(level/.705)
                v.append(ctr+q@Vector((side*r*rad*cos(angle),r*t,r*level)))
        for i in range(3):
            for j in range(13):
                a=foot+13*i+j; b=foot+13*i+(j+1)%13
                f.append((a,b,b+13,a+13))
        f.append(tuple(range(foot+39,foot+52)))
    k.mesh('Worn slotted cap' if used else 'Slot cap',v,f,m['satin'] if used else m['tin'],p)

def clipped_slab(o,foot,z0,z1,bevel):
    """Refit one of the rectangular seed plates to its pressure-shell contour."""
    # Work with actual mesh scale everywhere, including the bevel.
    n=len(foot)
    if sum(x0*y1-y0*x1 for (x0,y0),(x1,y1) in zip(foot,foot[1:]+foot[:1]))<0:
        foot=foot[::-1]
    verts=[(x,y,z) for z in (z0,z1) for x,y in foot]
    faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    faces.extend((i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n))
    o.location=(0,0,0)
    o.data.clear_geometry()
    o.data.from_pydata(verts,[],faces)
    o.data.update()
    if bevel:o.modifiers[0].width=bevel

def reshape(o,loc,dimensions):
    # Avoid affecting linked copies, and keep the shader coordinate in metres.
    if o.data.users>1:o.data=o.data.copy()
    o.location=loc
    for v in o.data.vertices:
        v.co=[d*.5*(1 if a>0 else -1) for d,a in zip(dimensions,v.co)]
    o.data.update()

def block(k,p,name,lo,hi,mat,r=.002):
    a,b=Vector(lo),Vector(hi)
    return k.box(name,(a+b)/2,b-a,mat,p,bevel=r)

def seeded(p,name):
    key=DATUM+name
    return sorted((o for o in p.children if o.name==key or o.name.startswith(key+'.')),key=lambda o:o.name)

def pressure_wall(k,p,m):
    # The 42 inch long standing bay has a low chord at the floor. Follow
    # its actual shoulder around both consoles, then step up to the midsection.
    sole=seeded(p,'Floor')[0]
    roof=seeded(p,'Head liner')[0]
    def mirror(contour):
        return [(-x,y) for x,y in reversed(contour)]+list(contour)
    clipped_slab(sole,mirror([(.538,-1.947),(.690,-1.922),(.821,-1.706),(.821,-.742)]),FLOOR-.047,FLOOR-.003,.005)
    clipped_slab(roof,mirror([(.331,-2.093),(.674,-1.924),(.972,-1.686),
                   (1.124,-1.542),(1.124,-.666)]),TOP,TOP+.03,.007)
    block(k,p,'Midstep',(-1.012,STEP_Y,FLOOR), (1.012,.381,STEP_Z),m['wall'],.011)
    block(k,p,'Aft pressure wall',(-1.13,.343,3.953),(1.13,.422,TOP+.02),m['shell'],.012)
    block(k,p,'Aft ceiling',(-1.117,-.7,TOP+.005),(1.117,.398,TOP+.038),m['shell'],.009)
    k.box('Nosing',(0,STEP_Y+.022,STEP_Z-.016),(1.962,.055,.032),m['tin'],p,bevel=.003)
    block(k,p,'Threshold',(-.479,-1.889,3.543),(.479,-1.821,3.59),m['wall'],.004)
    block(k,p,'Riser seat',(-.849,-.814,FLOOR-.015),(.849,-.743,FLOOR+.035),m['grey'],.005)
    block(k,p,'Sill bed',(-.466,base.LM_HATCH[1]+.013,3.562),
          (.466,-1.898,4.373),m['wall'],.003)
    # A low, broad closing sheet behind the keyed guidance chassis.
    block(k,p,'Pressure lintel',(-.396,-2.028,4.266),(.396,-2.009,4.613),m['wall'],.004)
    block(k,p,'Lintel fold',(-.396,-2.018,4.278),(.396,-1.903,4.292),m['wall'],.002)
    for s in SIDES:
        k.box('Lintel riser',(s*.393,-1.969,4.408),(.021,.136,.254),m['duct'],p,bevel=.003)
        # Swept across circumferential stiffeners to the aft wall.
        # z, radius at that chord, y of forward intersection, x of knee corner.
        chords=((3.545,.806,-1.644,.465),(3.752,.883,-1.589,.454),
                (4.013,1.031,-1.514,.427),(4.217,1.091,-1.506,.421),
                (4.389,1.114,-1.61,.408))
        rows=[]
        for z,r,y,xi in chords:
            rows.append([(s*.399,-1.905,z),(s*xi,-1.931,z),
                         (s*(.491 if z<3.6 else .523),-1.93,z),
                         (s*(r-.143),(-1.86 if z<4.0 else -1.914),z),
                         (s*r,y,z),(s*r,.37,z)])
        surface(k,p,'Curved lower shell',rows,m['wall'],s<0,False,thick=.015)
        surface(k,p,'Cylinder skin',[[(s*1.114,y,z) for y in (-1.612,.382)]
                    for z in (4.37,5.564)],m['shell'],s>0,thick=.013)
        def barrel(a,y):
            return (s*(.713+.403*sin(a)),y,TOP-.363*(1-cos(a)))
        surface(k,p,'Flank lining',[[barrel(i*pi/48,y) for i in range(25)]
                    for y in (-1.606,.37)],m['shell'],s>0,thick=.009)
        # Offset the first and third rib joints. A third mismatch sits
        # between the two halves of the cover above panels one and two.
        for y in (-1.418-.113*s,-1.095,-.693+.042*s,.13):
            k.tube('Frame return',[barrel(i*pi/48,y) for i in range(25)],.009,m['welt'],p)
        k.box('Aft stiffener',(.80*s,.33,4.779),(.077,.072,1.478),m['enamel'],p,bevel=.013)
        k.box('Aft insulation',(.391*s,.341,4.752),(.747,.093,1.416),m['shell'],p,bevel=.038)
        k.box('Facing curve',(1.082*s,-.29,4.729),(.08,1.31,1.40),m['enamel'],p,bevel=.026)
        k.box('Aft seam cap',(s*1.093,-.28,TOP-.012),(.067,1.298,.084),m['welt'],p,bevel=.008)

def boot_rub(mat,x,y):
    """Pressed nap where each pair of boots has shuffled over the hook cloth.
    Position in the pile panel's own XY, with one heel ahead of the other.
    This stays on the actual floor and changes the nap, gloss and colour.
    """
    mat=mat.copy()
    mat.name='LINER_Fit.Worn pile'
    nt=mat.node_tree
    lk=nt.links.new
    def node(t,a,b):
        k=nt.nodes.new(t)
        k.location=(a,b)
        return k
    p=nt.nodes['Principled BSDF']
    uv=node('ShaderNodeTexCoord',-1850,-80)
    texture=node('ShaderNodeTexNoise',-1510,-760)
    lk(uv.outputs['Object'],texture.inputs[0])
    texture.inputs['Scale'].default_value=88
    texture.inputs['Detail'].default_value=5.5
    masks=[]
    for i,s in enumerate(SIDES):
        off=node('ShaderNodeMapping',-1550,710-690*i)
        lk(uv.outputs['Object'],off.inputs[0])
        off.inputs['Rotation'].default_value=(0,0,.092*s-.097*x)
        # Mapping applies scale before rotation, so use a second node for the ellipse.
        off.inputs['Location'].default_value=(-x*.35-.078*s,-y+.046*s*x,0)
        mul=node('ShaderNodeVectorMath',-1340,710-690*i)
        mul.operation='MULTIPLY'
        lk(off.outputs[0],mul.inputs[0])
        mul.inputs[1].default_value=(13.6,5.58,0)
        d=node('ShaderNodeVectorMath',-1140,710-690*i)
        d.operation='LENGTH'
        lk(mul.outputs[0],d.inputs[0])
        masks.append(d.outputs[1])
    near=node('ShaderNodeMath',-911,400)
    near.operation='MINIMUM'
    lk(masks[0],near.inputs[0]);lk(masks[1],near.inputs[1])
    wear=node('ShaderNodeMath',-700,400)
    wear.operation='ADD'
    lk(near.outputs[0],wear.inputs[0]);lk(texture.outputs[0],wear.inputs[1])
    edge=node('ShaderNodeMapRange',-456,453)
    edge.interpolation_type='SMOOTHERSTEP'
    for i,t in enumerate((.935,1.75,1.,0.)):edge.inputs[1+i].default_value=t
    lk(wear.outputs[0],edge.inputs[0])
    tint=node('ShaderNodeMixRGB',-240,498)
    tint.inputs[1].default_value=tuple(p.inputs['Base Color'].default_value)
    tint.inputs[2].default_value=shared._rgba('393D3B')
    lk(edge.outputs[0],tint.inputs[0]);lk(tint.outputs[0],p.inputs['Base Color'])
    flatten=node('ShaderNodeMath',-236,172)
    flatten.operation='MULTIPLY_ADD'
    flatten.inputs[1].default_value=-.31
    lk(edge.outputs[0],flatten.inputs[0])
    lk(p.inputs['Roughness'].links[0].from_socket,flatten.inputs[2])
    lk(flatten.outputs[0],p.inputs['Roughness'])
    return mat

def floor(k,p,m):
    for x,y,z in base.STATIONS:
        worn=boot_rub(m['hook'],x,-.106)
        k.box('Boot pile',(x*.645,y+.106,z-.002),(.701,.737,.004),worn,p,bevel=.0011)
        for dy in (-.251,.477):
            k.box('Grip channel',(x*.64,y+dy,z),(.705,.016,.006),m['tin'],p,bevel=.001)
            for dx in (-.316,-.09,.286):
                k.cyl('Deck rivet',(x*.64+dx,y+dy,z+.00309),.004,.0011,m['grey'],p,n=12)
        # Hook tape teeth only at the exposed transverse edge.
        rows=[]
        for j in range(3):
            a=(j-1)*.0016
            rows.append([(x*.64+.00255*i-.313,y+.435+a,z-.00007+
                          (.00153 if j==1 else .0000)*(.82+sin(i*.73)*.18))
                         for i in range(244)])
        surface(k,p,'Pile edge',rows,m['hook'],False,True)

def returns(k,p,m):
    # Keep the 4 shared masks on each side, seated around the WINDOW castings.
    # Move the opening perimeter out into that frame by 10-16 mm to keep all
    # sheet edges clear of both panes and the engraved LPD.
    masks=seeded(p,'Mask')
    reshape(seeded(p,'Wall behind fascia')[0],(0,-2.048,4.914),(.79,.073,1.303))
    for j,s in enumerate(SIDES):
        pane=base.PANE_L if s>0 else base.PANE_R
        a,b,c=[Vector(pt) for pt in pane]
        ctr=(a+b+c)/3
        n=(b-a).cross(c-a).normalized()
        if n.y<0:n=-n
        a,b,c=[ctr+(pt-ctr)*1.076+n*.013 for pt in (a,b,c)]
        h1=(s*.396,-2.036,TOP+.015)
        h2=(s*.404,-1.934,4.385)
        h3=(s*1.117,-1.595,4.382)
        h4=(s*1.115,-1.555,TOP+.012)
        # Shoulder folds behind the raised CDR switch console.
        bp=(s*.405,-1.911,4.625)
        if s>0: reveal_trim(k,p,m,a,b,Vector(bp))
        cp=(s*.818,-1.901,4.622)
        toe=(s*.889,-1.895,4.385)
        for i,(v,f) in enumerate((
                ([a,b,bp,h2,h1],[(0,1,2),(0,2,4),(2,3,4)]),
                ([b,c,h3,toe,h2,bp,cp],[(0,1,6),(0,6,5),(6,1,2),(6,2,3),(6,3,4,5)]),
                ([c,a,h1,h4],[(0,1,2),(0,2,3)]),
                ([c,h4,h3],[(0,1,2)]))):
            o=masks[4*j+i]
            o.data.clear_geometry()
            o.data.from_pydata(v,[],f)
            o.data.update()
            mod=o.modifiers.new('LINER_Pressure flange','SOLIDIFY')
            mod.thickness=.005
            mod.offset=0
            if i==0:o.data.materials[0]=m['duct']
            # Matte anti-glare paint on the reveal between pane and crown.
            if i==2:o.data.materials[0]=m['shade']
        flashing(k,p,'Upper return',[h1,h4,(s*1.11,-1.51,TOP+.019),(s*.32,-2.024,TOP+.019)],m['wall'],.016)
        flashing(k,p,'Lower return',[h2,toe,h3,(s*1.113,-1.551,4.327),(s*1.01,-1.832,4.326),
                                     (s*.898,-1.914,4.31),(s*.37,-1.93,4.317)],m['wall'],.017)
        flashing(k,p,'Spandrel',[h2,h1,(s*.38,-2.058,5.539),(s*.38,-2.043,4.318)],m['wall'],.014)
        k.box('Brow landing',(s*.399,-1.975,5.188),(.05,.107,.633),m['duct'],p,bevel=.007)
        # Trim and kick plates are beneath panel 3. Keep clear of the flight
        # director balls and the cast cases of both control handles.
        reshape(seeded(p,'Gusset')[j],(s*.294,-2.005,4.684),(.227,.033,.583))
        reshape(seeded(p,'Trim')[j],(s*.488,-1.894,4.120),(.109,.044,.432))
        # Shared cabin builds these two from separate sign loops.
        knee=seeded(p,'Knee panel')[j]
        reshape(knee,(s*.645,-1.848,4.15),(.377,.092,.369))
        side=seeded(p,'Sidewall')[j]
        reshape(side,(s*1.094,-1.267,4.631),(.084,.77,1.319))
        k.box('Knee break',(s*.82,-1.739,4.127),(.113,.142,.313),
              m['grey'],p,(.213,0,s*.31),.012)
    for num in (1,2,3,4):
        ctr,tilt,w,h=base.PANEL[num]
        root=k.empty('Fascia return '+str(num),ctr,(-tilt,0,pi),p)
        if num==4:
            for s in SIDES:k.box('Keypad rail',(s*.139,.082,0),(.052,.06,.186),m['duct'],root,bevel=.004)
        else:
            k.box('End frame',(0,.086,0),(w-.01,.063,h-.046),m['duct'],root,bevel=.003)
    k.box('Header',(0,-1.987,5.477),(.748,.089,.128),m['grey'],p,bevel=.006)

def reveal_trim(k,p,m,a,b,corner):
    """A narrow folded reinforcement on the triangular cheek below the
    commander's window. Stop behind the gasket, clear of the ruled glass.
    """
    across,up=corner-b,a-b
    n=across.cross(up).normalized()
    def place(u,v,rise=0):
        return b+u*up+v*across+(.00244+rise)*n
    # Two unequal strips meet along the folded edge. The lower one tucks
    # behind panel 3. Most of the vertical leg is in the fence shadow.
    lands=(((.017,.31),(.015,.884),.0124,(.071,.32,.61,.89)),
           ((.038,.345),(.546,.333),.0103,(.1,.29,.462,.693,.891)))
    for j,((u,v),(a1,b1),w,rivets) in enumerate(lands):
        start=place(u,v)
        end=place(a1,b1)
        axis=(end-start).normalized()
        side=axis.cross(n).normalized()
        stock=[]
        for f in (0,.009,.031,.19,.45,.72,.964,.992,1.):
            pt=start.lerp(end,f)
            width=w*(.66 if f in (0,1) else .94 if f in (.009,.992) else 1)
            row=[]
            for offset,height in ((-.61,-.8),(-.545,.91),(-.46,1.53),(.11,1.46),
                                  (.36,1.57),(.45,2.32),(.5,3.01),(.58,2.24),(.63,-.71)):
                row.append(pt+side*(width*offset)+n*(height*.001))
            stock.append(row)
        # Folded rim closes into the painted wall.
        surface(k,p,'Reveal angle',stock,m['shade'] if j else m['grey'])
        k.tube('Rubbed lip',[row[6] for row in stock],.00044,m['grey'] if j else m['tin'],p,res=0)
        for i,f in enumerate(rivets):
            pt=start.lerp(end,f)+n*.00153-side*(w*.081+.00044*sin(15*f))
            if i!=2:
                k.cyl('Reveal rivet',pt+n*.00036,.00271,.0017,m['tin' if i==1 else 'grey'],
                      p,n.to_track_quat('Z','Y'),14,.00064,r2=.00214)
            else:
                screw(k,p,m,pt,.00332,n,1.07+1.13*j,used=not j)

def breaker_banks(k,p,m):
    """Retain each of the 135 discrete breaker plungers from the cut.
    Two joined collar meshes, with rolled caps, shallow stamped nuts and
    selective pale rings at the shanks on the few pulled breakers.
    """
    rng=Random(SEED+28)
    plungers=seeded(p,'Breaker')
    assert len(plungers)==sum(BREAKER_ROWS.values())*BREAKERS_ACROSS
    for s in SIDES:
        first_y=-1.544
        center_y=first_y+.290
        height=BREAKER_ROWS[s]*.039+.028
        mid_z=5.169-(BREAKER_ROWS[s]-1)*.0195
        k.box('Power panel',(s*1.054,center_y,mid_z),(.022,.644,height),m['wall'],p,bevel=.005)
        for j in range(BREAKER_ROWS[s]):
            k.box('Breaker channel',(s*1.044,center_y,5.169-j*.039),(.009,.620,.036),m['grey'],p,bevel=.0012)
        verts=[]; faces=[]; slots=[]
        def ring(x,y,z,r,n,turn):
            start=len(verts)
            for i in range(n):
                a=tau*i/n+turn
                verts.append((s*x,y+r*cos(a),z-s*r*sin(a)))
            return list(range(start,start+n))
        def lathe(y,z,profile,n,turn=.0,closed=False):
            prev=None
            for x,r,slot in profile:
                row=ring(x,y,z,r,n,turn)
                if prev:
                    for i in range(n):
                        j=(i+1)%n
                        faces.append((prev[i],prev[j],row[j],row[i]))
                        slots.append(slot)
                prev=row
            if closed:
                faces.append(tuple(row))
                slots.append(profile[-1][2])
        for ob in (o for o in plungers if o.location.x*s>0):
            x,y,z=ob.location
            yy=round((y+1.609)/.041)
            zz=round((5.169-z)/.039)
            y=first_y+yy*.041+rng.uniform(-.00038,.00038)
            z+=rng.uniform(-.00031,.00031)
            pulled=(zz,yy) in OPEN_CB[s]
            front=(1.0108 if pulled else 1.0179)+rng.uniform(-.00033,.00037)
            ob.location=(s*(front+.012),y,z)
            ob.scale=(.793,.793,.798)
            ob.rotation_euler.z=rng.uniform(-.011,.011)
            lathe(y,z,((1.040,.0129,0),(1.036,.0129,0),(1.035,.0116,1)),
                  6,rng.uniform(0,pi),True)
            lathe(y,z,((1.035,.0096,2),(1.033,.0098,2),
                  (1.032,.0086,2),(front+.0116,.00863,4 if pulled else 2),
                  (front+.011,.0098,3),(front+.0014,.0098,3),
                  (front,.0084,2),(front+.00028,.0068,3)),12,0,True)
        bank=k.mesh('Breaker collars',verts,faces,m['oxidized'],p)
        for mat in ('tin','rubber','black','pearl'):bank.data.materials.append(m[mat])
        bank.data.polygons.foreach_set('material_index',slots)
        # Faded silk-screen grouping strokes by each fuse family.
        lines=[];f=[]
        for j in range(BREAKER_ROWS[s]):
            start=0
            while start<BREAKERS_ACROSS:
                end=min(BREAKERS_ACROSS,start+rng.choice((2,3,3,4,5)))
                ya=first_y+.041*start-.014
                yb=first_y+.041*(end-1)+.014
                h=5.169-j*.039+.0155
                xx=s*1.039465
                for a,b,c,d in ((ya,yb,h,h+.00083),(ya,ya+.00085,h-.005,h),(yb-.00085,yb,h-.005,h)):
                    n=len(lines)
                    lines.extend(((xx,a,c),(xx,b,c),(xx,b,d),(xx,a,d)))
                    f.append((n,n+1,n+2,n+3))
                start=end
        k.mesh('Grouping strokes',lines,f,m['retainer'],p)
        for u in (first_y-.024,center_y+.039*s,first_y+.60):
            for h in (mid_z-height/2+.0064,mid_z+height/2-.0064):
                k.cyl('Bus stud',(s*1.042,u,h),.0044,.0039,m['tin'],p,(0,pi/2,0),12,.0007)
        # Three stacked sections as seen along the top of each shoulder.
        for i,(zc,h) in enumerate(((4.870,.196),(4.445,.638))):
            zc-=.012*s
            k.box('Inboard panel',(s*1.054,-1.312,zc),(.025,.670,h),
                  m['grey'] if i else m['wall'],p,bevel=.003)
            for d in SIDES:
                k.box('Edge angle',(s*1.044,-1.31+.327*d,zc),(.013,.01,h-.003),
                      m['wall'],p,bevel=.0012)
                k.box('Channel edge',(s*1.042,-1.31,zc+(h*.5-.006)*d),(.006,.641,.008),
                      m['wall'],p,bevel=.0011)
                for v in (-1.61,-1.012):
                    k.cyl('Keeper stud',(s*1.04,v,zc+d*(h*.5-.016)),.0044,.005,
                          m['tin'],p,(0,pi/2,0),10,.0006)

def armrests(k,p,m):
    rng=Random(SEED+10)
    for s in SIDES:
        cx=s*.937
        support=k.empty('Rest bracket',(0,-1.243,4.452),parent=p)
        k.box('Armrest slide',(s*1.037,0,-.022),(.047,.088,.369),m['duct'],support,bevel=.007)
        for side in SIDES:
            k.box('Tube rail',(s*1.009,side*.03,-.022),(.021,.016,.343),m['tin'],support,bevel=.002)
        for j in range(9):
            k.cyl('Slide detent',(s*1.013,0,(j-5)*.031),.005,.004,m['ink'],support,(0,pi/2,0),10)
        pad=k.empty('Elbow height',(0,0,.009 if s==1 else -.024),(.058*s,0,0),support)
        k.rod('Armrest pivot',(s*1.03,0,0),(cx,0,0),.033,m['tin'],pad,n=16)
        k.box('Pad backing',(cx,-.127,.004),(.093,.275,.014),m['grey'],pad,bevel=.006)
        k.box('Elbow pad',(cx,-.122,.032),(.104,.277,.058),m['rubber'],pad,bevel=.021)
        endcap=k.box('Scuffed end',(cx,-.252,.036),(.101,.052,.052),m['rub'],pad,bevel=.018)
        endcap.modifiers[0].segments=6
        # Shallow rubs from the suit at the free end of the pad. Only the
        # upper edge of the end cap is burnished.
        for j in range(6):
            base_x=cx+rng.uniform(-.029,.013)
            length=rng.uniform(.007,.024)
            a=rng.uniform(.08,.96)
            k.tube('Cuff scuff',[(base_x+length*t,-.260-.018*sin(a+.16*t),
                    .044+.018*cos(a+.16*t)) for t in (0,.19,.67,1.)],
                    rng.uniform(.00025,.00048),m['grey'],pad,res=0)
        k.tube('Welt',[(cx+x,-.125+y,.017) for x,y in round_path(.099,.28,.023)],
               .0014,m['black'],pad,True)
        k.cyl('Adjustment lock',(cx-s*.028,0,-.004),.019,.027,m['wall'],pad,(0,pi/2,0),12,.002)
        k.cyl('Spring pin',(cx-s*.047,0,-.004),.009,.018,m['satin'],pad,(0,pi/2,0),16,.001)

def relieve(ob,tool):
    """Bake a local pocket into the liner. No rendering-time booleans."""
    mod=ob.modifiers.new('LINER_Mill pocket','BOOLEAN')
    mod.object=tool
    mod.solver='EXACT'
    mod.operation='DIFFERENCE'
    dep=bpy.context.evaluated_depsgraph_get()
    old=ob.data
    data=bpy.data.meshes.new_from_object(ob.evaluated_get(dep))
    ob.modifiers.clear()
    ob.data=data
    if old.users==0:bpy.data.meshes.remove(old)
    data.name=ob.name

def hatch(k,p,m):
    x,y,z=HATCH
    lid=seeded(p,'Forward hatch')[0]
    packing=seeded(p,'Hatch gasket')[0]
    lid.modifiers[0].segments=7
    packing.modifiers[0].segments=4
    # The chassis steps back under panel four. Mill the concealed relief
    # into both leaves, then soften its edges to match the cast corners.
    cutter=k.box('Mill',(0,-1.889,4.419),(.237,.241,.188),None,p,bevel=.006)
    for o in (lid,packing):relieve(o,cutter)
    erase(cutter)
    cutter=k.box('Corner relief',(.461,-1.85,4.423),(.115,.16,.172),None,p,bevel=.004)
    relieve(packing,cutter)
    erase(cutter)
    for h in HATCH_HINGES:
        k.box('Hinge leaf',(-.407,y-.002,h),(.137,.017,.088),m['grey'],p,bevel=.003)
        k.box('Hinge backing',(-.452,y-.028,h),(.055,.061,.099),m['wall'],p,bevel=.004)
        k.cyl('Hinge',(-.411,y+.014,h),.013,.119,m['satin'],p,n=24,bevel=.001)
        for side in SIDES:
            k.cyl('Knuckle',(-.411,y+.014,h+side*.038),.018,.035,m['tin'],p,n=20,bevel=.0012)
            k.box('Tongue',(-.411,y+.009,h+side*.038),(.028,.023,.034),m['tin'],p,bevel=.001)
            for u in (-.458,-.361):
                k.cyl('Hinge rivet',(u,y+.006,h+side*.026),.005,.005,m['satin'],p,FRONT,12,.001)
    for i,dx in enumerate((-.284,.284)):
        rad=(.072,.091)[i]
        cutter=k.cyl('Pocket tool',(dx,y+.001,4.095),rad,.043,None,p,FRONT,64)
        relieve(lid,cutter)
        erase(cutter)
        k.cyl(('Latch recess','Pressure valve')[i],(dx,y-.019,4.095),rad-.0004,.004,m['ink'],p,FRONT,48,.001)
        k.cyl('Well',(dx,y-.017,4.095),rad-.005,.004,m['grey'],p,FRONT,48,.001)
        k.cyl('Recess hub',(dx,y-.01,4.095),(.041,.058)[i],.013,m['tin'],p,FRONT,36,.002)
        k.cyl('Hub axle',(dx,y-.002,4.095),.022,.013,m['satin'],p,FRONT,8,.001)
        k.box('Paddle',(dx,y+.013,4.095),(.03,.023,.104),m['wall'],p,(0,.23+i*1.2,0),.006)
        for j in range(6):
            ang=j*tau/6
            k.cyl('Hub bolt',(dx+(rad-.012)*cos(ang),y-.012,4.095+(rad-.012)*sin(ang)),.0045,.007,m['tin'],p,FRONT,6)
        if i:
            for j in range(8):
                k.box('Return vane',(dx,y-.001,4.095),(.106,.003,.002),m['duct'],p,(0,j*pi/8,0))
    k._bevel(lid,.00145)
    # Keep the long rounded return smooth without averaging across the bore.
    for poly in lid.data.polygons:
        n=poly.normal
        if .02<abs(n.y)<.999:
            poly.use_smooth=True
    k._bevel(packing,.002)
    # A continuous hollow section seal around the shut hatch. The rubber
    # bulges at the sides in the three places the top channel compresses it.
    section=round_path(.820,.826,.064,14)
    pts=[]
    for (ax,az),(bx,bz) in zip(section,section[1:]+section[:1]):
        n=max(1,int(hypot(bx-ax,bz-az)/(.006 if az>.40 else .024)))
        for j in range(n):
            xx=ax+(bx-ax)*j/n
            zz=az+(bz-az)*j/n
            if zz>.04:
                # Ease down the shoulder over the length of the seal.
                # A vertical step here turns the gasket back on itself.
                zz-=base.smooth((zz-.04)/.214)*(
                        .102*(1-base.smooth((abs(xx)-.128)/.041))+
                        .104*base.smooth((xx-.345)/.065))
            pts.append(Vector((xx,y-.021,z+zz)))
    rows=[]
    for j,pt in enumerate(pts):
        weight=sum(exp(-((pt.x-u)/.019)**4) for u in GASKET_SQUEEZE) if pt.z>4.35 else 0
        normal=(pts[(j+1)%len(pts)]-pts[j-1]).normalized().cross(Vector((0,1,0)))
        rows.append([pt+Vector((0,.009*(1-weight*.33)*cos(t),0))+
                      normal*(.0093*(1+weight*.19)*sin(t)) for t in [tau*i/10 for i in range(10)]])
    def ring(j,i):return 10*(j%len(rows))+(i%10)
    faces=[(ring(j,i),ring(j+1,i),ring(j+1,i+1),ring(j,i+1))
           for i in range(10) for j in range(len(rows))]
    k.mesh('Pressure bead',[v for row in rows for v in row],faces,m['rubber'],p,True)
    for i in range(SCREWS_WORN):
        screw(k,p,m,((1 if i%2 else -1)*(.209+.127*(i//2)),y,z+.382),.0046,phase=.15+2.122*i,used=True)

def lower_returns(k,p,m):
    """Shadowed frame behind the instrument wings. The cast return stops
    short of the computer case in all three axes. No switches or controls.
    """
    for s in SIDES:
        # From the lip over the hatch to behind panel 3.
        sections=((4.398,-1.916),(4.417,-1.916),(4.429,-1.901),
                  (4.432,-1.887),(4.435,-1.883),(4.443,-1.881),
                  (4.484,-1.884),(4.589,-1.924),(4.666,-1.965))
        rows=[[(s*x,y,z) for x in (.166,.386)] for z,y in sections]
        o=surface(k,p,'Instrument support',rows,m['wall'],s>0,False,.006)
        k._bevel(o,.0013)
        # Dissimilar cast cheeks stand on the rolled ledge. Higher curved
        # rib on the right leaves a bevel in the edge of the hand insert.
        angle=.267 if s<0 else .299
        cheek=k.empty('Offset gusset',(s*.275,-1.892,4.529),(angle,0,0),p)
        k.box('Backing plate',(0,0,0),(.208,.023,.154),m['grey'],cheek,bevel=.006)
        k.box('Backing angle',(0,.010,-.069),(.198,.011,.009),m['tin'],cheek,bevel=.00175)
        k.box('Cable trough',(s*.037,.011,.014),(.053,.008,.122),m['duct'],cheek,bevel=.003)
        for t in SIDES:
            # Keep the rib inside the back fold. A higher land broke through
            # the face of the instrument support after the seat was inclined.
            k.box('Folded rib',(s*.037+t*.028,.0095,.014),(.006,.011,.116),m['wall'],cheek,bevel=.0016)
            k.cyl('Flush rivet',(s*.071,.012,t*.051),.004,.003,m['tin'],cheek,FRONT,14,.00065)
        for x in (-.079,-.017,.053):
            screw(k,cheek,m,(s*x,.01433,-.0689),.0038,phase=s*x*57)
        # Quiet matte cross-section on the concealed side of the mount.
        k.box('Case cheek',(-s*.095,.010,.0),(.013,.072,.158),m['duct'],cheek,bevel=.005)

def wing_loom(k,p,m):
    """Return between the right panel-4 web and the angled backing.
    The local frame is the keyboard datum. The web ends at Y=74.2 mm.
    Close both ends of the short service loop into the existing pressing.
    """
    fit=k.empty('Starboard wireway',base.DSKY_POS,base.DSKY_ROT,p)
    # Compute the landing directly from the two flats of the support.
    def back(x,z):
        if z<.001314:y=.102617+(.001314-z)*.56856
        else:y=.102617-(z-.001314)*.22994
        return Vector((x,y,z))
    n=Vector((0,-1,-.22994)).normalized()
    # Shallow bead stiffening the cover directly behind the existing web.
    k.box('Wireway return',back(.29,.0612)+n*.00042,
               (.162,.0039,.0173),m['grey'],fit,(.22602,0,0),.00159)
    k.box('Return lip',back(.290,.0698)+n*.00164,
          (.163,.0042,.0032),m['retainer'],fit,(.22602,0,0),.00104)
    for j,x in enumerate((.218,.2445,.308,.363)):
        a=back(x,.0613+.00032*sin(j*7))+n*.00229
        screw(k,fit,m,a,.00305,n,.46+1.65*j,used=j==1)
    # Six thin jackets, nut to nut. The two pressed shoes straddle the
    # service loop. All the support hardware stays aft of the moving hand.
    path=((.220,.112,-.012),(.221,.096,-.012),(.228,.089,-.0075),
          (.247,.087,-.003),(.276,.086,.002),(.301,.085,.010),
          (.328,.085,.022),(.351,.084,.029),(.363,.087,.029),
          (.366,.098,.030))
    for x,z in ((.220,-.012),(.366,.030)):
        normal=n if z>0 else Vector((0,-1,-.56856)).normalized()
        a=back(x,z)
        rot=normal.to_track_quat('Z','Y')
        k.cyl('Wireway washer',a,.0104,.003,m['rubber'],fit,rot,18,.00061)
        k.cyl('Cable bush',a+normal*.0023,.0086,.00316,m['tin'],fit,rot,8,.00052)
        k.cyl('Gland insulator',a+normal*.00466,.00688,.00387,m['coax'],fit,rot,18,.00048)
    # Smooth frames along the tight returns.
    steps=45
    ts=[i/steps for i in range(steps+1)]
    route=[curve(path,t) for t in ts]
    A=Vector((0,0,1))
    bases=[]
    for i,t in enumerate(ts):
        T=axes(path,t)[0]
        if i:A=last.rotation_difference(T)@A
        B=T.cross(A).normalized()
        A=B.cross(T)
        bases.append((A,B))
        last=T
    shades=('ink','coax','jacket','loam','wire','grey')
    for i in range(6):
        verts=[]
        for t,pt,(a,b) in zip(ts,route,bases):
            angle=i*tau/5+.39*sin(6.7*t)+.3
            rad=.00271 if i else 0.
            draw=.00256*exp(-((t-.56)/.064)**2) if i==3 else 0.
            verts.append(pt+(rad+draw)*(a*cos(angle)+b*sin(angle)))
        k.tube('Wing conductor',verts,.00142+.00009*sin(4.7*i),m[shades[i]],fit,res=1)
    for i,t in enumerate((.252,.358,.477,.645,.738)):
        pt=curve(path,t)
        T,V,W=axes(path,t)
        if i in (1,3):
            # Formed saddle, one screw above the cable, packed heel below.
            width=(.0113 if i==1 else .0092)
            depth=back(pt.x,pt.z).y-pt.y
            rows=[]
            for angle in [pi*q/12 for q in range(13)]:
                rows.append([pt+T*(width*j)+.00527*(-sin(angle)*V+cos(angle)*W) for j in (-.5,.5)])
            rows.insert(0,[point+Vector((0,depth-.0019,.0015)) for point in rows[0]])
            rows.append([point+Vector((0,depth+.003,-.0028)) for point in rows[-1]])
            surface(k,fit,'Cable bridge',rows,m['tin' if i==1 else 'retainer'],False,True,.00089)
            # A compressed insulating grommet between the metal and the
            # wire jackets. Two short lips retain it on the pressed strap.
            rim=[]
            for side in (-1,1):
                for off,rad in ((-.72,3.92),(.56,3.93),(1.32,4.23),
                                (1.45,5.71),(1.18,6.18),(.45,6.21),
                                (.09,5.96),(-.10,5.36)):
                    rim.append((side*(width*.5+.001*off),rad*.001))
            rim[8:]=reversed(rim[8:])
            verts=[]
            faces=[]
            for j in range(20):
                a=tau*j/20
                for d,r in rim:
                    verts.append(pt+d*T+r*(-sin(a)*V+cos(a)*W))
            for j in range(20):
                for h in range(len(rim)):
                    u=j*len(rim)
                    v=((j+1)%20)*len(rim)
                    end=(h+1)%len(rim)
                    faces.append((u+h,v+h,v+end,u+end))
            k.mesh('Cable cushion',verts,faces,m['rubber'],fit,True)
            foot=back(pt.x-(.00289 if i==1 else .0058),pt.z+(.0128 if i==1 else .0115))
            k.box('Saddle foot',foot+n*.0011,(.013,.0036,.017),m['grey'],fit,(.22602,0,-.032),.001)
            screw(k,fit,m,foot+n*.00278,.00336,n,-.24+i*.43)
        else:
            turns=[]
            for j in range(27):
                a=tau*j/13+pi
                turns.append(pt+.00419*(cos(a)*V+sin(a)*W)+T*(.000114*(j-13)+.00051*cos(a+i)))
            k.tube('Waxed twine',turns,.00068,m['twill'],fit,res=0)
            k.ball('Lace knot',turns[-1],.00145,m['lace'],fit,n=8)
            if i==4:
                start=turns[-1]
                pts=[start,start+Vector((.001,-.001,0)),start+Vector((.005,-.0014,-.004)),
                     start+Vector((.006,-.0014,-.011)),start+Vector((.011,-.002,-.015))]
                tail=k.tube('Clipped end',[curve(pts,h/10) for h in range(11)],.00073,m['lace'],fit,res=0)
                # A few millimetres of the cut tail flex with the pod.
                # Do not shake the closed panel or its optical displays.
                travel=Vector((-.00176,-.00072,-.00093))
                keyset=((209,0),(217,.35),(229,.18),(239,.67),(252,.22),
                        (269,.56),(279,.4),(298,.72),(312,.19),(324,.61),
                        (340,.34),(389,.36))
                bend_tail(tail,[(h/10)**2 for h in range(11)],travel,
                          [(g-base.FULL,value) for g,value in keyset])

def hatch_finish(k,p,m):
    """Folded perimeter reinforcement, dim fasteners and local abrasions.
    The round lip and the right hand fastenings may show in the S4 margins.
    """
    x,y,z=HATCH
    for s in SIDES:
        x0=.271*s
        k.box('Hatch edging',(x0,y+.00065,z+.351),(.196,.0034,.037),m['welt'],p,
              (0,.0016*s,0),.0013)
        k.tube('Doubled seam',[(s*(.165+.01*i), y+.001, z+.372-.0095*base.smooth((i-18)/3)+.00045*sin(.33*i+s))
                for i in range(22)],.00171,m['twill'],p)
        k.tube('Corner seam',[(s*(.369+.012*sin(t)),y+.0007,z+.33+.026*cos(t))
                for t in (0,.28,.5,.73,1.,1.22,1.45,1.57)]+[(s*.381,y+.0007,z+.22)],
                .00166,m['welt'],p)
        for j,u in enumerate((.187,.271,.347)):
            k.cyl('Inset',(s*u,y+.00275,z+.353),.0067,.0015,m['grey'],p,FRONT,20,.00056)
            screw(k,p,m,(s*u,y+.00378,z+.353),.00434,phase=2.448*j+s*.77)
        # Trim line stopping short where the centre box is relieved.
        pts=[(s*(.167+.01*j),y-.00275,z+.394+.00051*sin(j*.53+s)) for j in range(22)]
        k.tube('Top binding',pts,.00182,m['welt'],p)
        for h in (-.251,-.055,.077,.184):
            k.cyl('Hatch stud',(s*.371,y+.0004,z+h),.0054,.0029,m['tin'],p,FRONT,14,.0007)
    for u in (-.15,.15):
        k.tube('Hatch facing',[(u,y+.00014,z+.320),(u-.012,y+.00014,z+.302),
                             (u-.012,y+.00014,z-.331)],.00131,m['twill'],p)

def housings(k,p,m):
    # Geometry behind each area emitter, never in front of it. No emissive materials.
    for tag in LAMPS:
        ob=bpy.data.objects['BASE_LAMP_'+tag]
        lamp=k.empty(tag+' fitting',ob.location,ob.rotation_euler.copy(),p)
        a,b=ob.data.size,ob.data.size_y
        k.box('Louver pan',(0,0,.024),(a+.029,b+.027,.035),m['duct'],lamp,bevel=.006)
        k.box('Frosted cover',(0,0,.006),(a+.002,b+.001,.005),m['retainer'],lamp,bevel=.0013)
        for j in range(11):
            u=(j-5)*a/11.5
            k.box('Diffuser rib',(u,0,.00336),(.0014,b,.0015),m['grey'],lamp,bevel=.00033)
        for s in SIDES:
            k.box('Lamp end',(s*(a*.5+.007),0,.008),(.012,b+.021,.014),m['grey'],lamp,bevel=.002)
            k.box('Shade lip',(0,s*(b*.5+.0055),.007),(a+.008,.009,.011),m['wall'],lamp,bevel=.0018)
            k.cyl('Trim screw',(s*(a*.5+.007),.017,.00115),.00325,.0017,m['tin'],lamp,n=12,bevel=.00035)
            k.cyl('Lamp support',(s*.075,0,.058),.012,.055,m['grey'],lamp,n=16,bevel=.001)
        if tag=='Brow':lamp_latches(k,lamp,m,a,b)
    x,y,z=base.LEAD_CLIP
    k.box('Clip recess',(x,y,TOP-.006),(.059,.039,.016),m['wall'],p,bevel=.004)
    k.cyl('Lead socket',(x,y,TOP-.018),.014,.013,m['tin'],p,n=16,bevel=.001)

def lamp_latches(k,lamp,m,a,b):
    """Two spring catches hold the diffuser against the CDR pan. The crew
    sees their lower folded edges. Leave the optical opening clear."""
    land=-.5*(b+.027)
    k.box('Diffuser seal',(0,land-.00022,.010),
          (a+.016,.00105,.00335),m['ink'],lamp,bevel=.00045)
    for j,x in enumerate((-.065,.0705)):
        # The spring stock turns under the existing shade lip.
        width=(.0104 if j else .0094)
        section=((.004,.033),(-.001,.033),(-.003,.030),
                 (-.003,.019),(-.0045,.015),(-.0072,.0114),
                 (-.0063,.008),(-.0036,.006),(.0039,.0059))
        rows=[]
        for y,z in section:
            rows.append([(x+dx*width,land+y,z+.00054*dx*(1-2*j)) for dx in (-1.,1.)])
        spring=surface(k,lamp,'Lens spring',rows,m['retainer' if j else 'tin'],True,True,.00115)
        k._bevel(spring,.00036)
        k.cyl('Spring rivet',(x,land-.00346,.0256),.00369,.00211,m['oxidized'],lamp,FRONT,18,.00055)
        k.rod('Latch pin',(x-width-.002,land-.00575,.0104),
              (x+width+.002,land-.00575,.0104),.0022,m['grey'],lamp,16)

# ----- Brow pad thermally formed around a return radius -----
def punched_ivory(m):
    """Metre UV, matte blind holes through the face to a dark liner beneath.
    The rolled margins use the ordinary unperforated version of the material.
    """
    mat=m['pad'].copy()
    mat.name='LINER_Fit.Screened ivory'
    tr=mat.node_tree
    P=tr.nodes['Principled BSDF']
    def node(t,x,y):
        n=tr.nodes.new(t)
        n.location=(x,y)
        return n
    link=tr.links.new
    uv=node('ShaderNodeTexCoord',-1240,-1070)
    a=node('ShaderNodeVectorMath',-1030,-1070)
    a.operation='SCALE'
    a.inputs['Scale'].default_value=1/PAD_STEP
    link(uv.outputs['UV'],a.inputs[0])
    fract=node('ShaderNodeVectorMath',-821,-1070)
    fract.operation='FRACTION'
    link(a.outputs[0],fract.inputs[0])
    d=node('ShaderNodeVectorMath',-622,-1070)
    d.operation='DISTANCE'
    d.inputs[1].default_value=(.5,.5,0)
    link(fract.outputs[0],d.inputs[0])
    mask=node('ShaderNodeMapRange',-425,-1070)
    mask.interpolation_type='SMOOTHSTEP'
    mask.inputs[1].default_value=.138
    mask.inputs[2].default_value=.191
    link(d.outputs[1],mask.inputs[0])
    mix=node('ShaderNodeMixRGB',-200,-1060)
    mix.inputs[1].default_value=shared._rgba('4A443A')
    link(mask.outputs[0],mix.inputs[0])
    link(P.inputs[0].links[0].from_socket,mix.inputs[2])
    link(mix.outputs[0],P.inputs[0])
    bump=node('ShaderNodeBump',-153,-1320)
    bump.inputs['Strength'].default_value=.65
    bump.inputs['Distance'].default_value=.00065
    link(mask.outputs[0],bump.inputs['Height'])
    link(P.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],P.inputs['Normal'])
    return mat

def erase(o):
    mesh=o.data
    bpy.data.objects.remove(o,do_unlink=True)
    if mesh and not mesh.users:bpy.data.meshes.remove(mesh)

def pad_length(u):
    return .501-.221*u**2

def pad_point(s,u,d,lift=0):
    # d follows the fold in metres, u runs radially out from the panel.
    # Corners tucked into the side return and under the overhead fitting.
    x=.313+PAD_WIDTH*u
    length=pad_length(u)
    bend=1.232
    r=.039
    v=min(d,.104)
    arc=min(bend,max(0,(d-.104)/r))
    y=-1.524-v*cos(bend)-r*(sin(bend)-sin(bend-arc))-max(0,d-.104-bend*r)
    h=v*sin(bend)+r*(cos(bend-arc)-cos(bend))
    a=bend-arc
    x+=.115*base.smooth((d-.208)/.135)*(1-u)
    h+=(.110*(x-.417)+.104*(x-.431)**2)*base.smooth(d/.165)
    y+=.042*u*u +.008*s
    # Compression through the bend and into the end seams
    inner=exp(-u*29)
    outer=exp(-(1-u)*32)
    hem=exp(-(length-d)/.016)
    tuck=exp(-((d-.11-.071*u)/.035)**2)*inner
    puff=.0028*sin(7.8*u+2*s)*sin(d*19.2)+.0013*sin(27*u+12*d+s)
    puff+=.0022*cos(59*d-18*u)*inner+.0032*cos(82*d+14*u)*outer
    puff-=.010*inner+.009*outer+.007*hem+.012*tuck
    puff+=.0026*exp(-((u-.79)/.18)**2)*sin(37*u+63*d)
    # Hand-fitted pad pinches beneath the backup washers, relaxes very quickly.
    for c,e in PAD_FASTENERS[s]:
        du=(u-c)*PAD_WIDTH
        dv=d-e
        if abs(du)<.08 and abs(dv)<.08:
            dist=du**2+dv**2
            puff-=.0045*exp(-dist/.000232)+.0015*exp(-dist/.000804)
            puff+=.00073*exp(-dist/.00064)*sin(187*du-96*dv)*cos(53*dv+34*du)
    puff+=.0004*sin(69*u+24*d+s)*sin(33*u+38*d)
    # The fabric pulls in a shallow fan from the fastener to the turned
    # margin. The terminal roll is tucked under its own piping, leaving
    # a crease on either side of the cusp rather than a machined radius.
    side=exp(-(u/.106)**2)
    ridge=d-.140+u*.375+.005*sin(32*u+s)
    puff+=side*(.0034*exp(-((ridge-.011)/.012)**2)
             -.0046*exp(-(ridge/.009)**2)+.0026*exp(-((ridge+.016)/.008)**2))
    x+=side*(.0027*sin(79*d+s)+.00136*cos(161*d-12*u))
    puff-=.0025*exp(-((d-.115)/.017)**2)*(.58+.42*sin(45*u-1))
    puff+=.00116*sin(41*u+35*d+s)*sin(29*u-64*d)
    puff+=.00067*cos(63*u+55*d-1.3)*sin(101*u-22*d)
    # Two running creases down from the edge of the repair.
    if s>0:
        for v,n in ((.296,-1),(.358,1)):
            crease=(u-v-.084*n*(d-.095))/.018
            puff+=.00254*exp(-((d-.119)/.062)**2)*(exp(-2.8*(crease-n)**2)-exp(-3.7*crease*crease))
    # A pinch in the radius on the outboard end of the CDR tape.
    if s>0:
        puff-=.00194*exp(-((u-.33)/.049)**2)*exp(-((d-.123)/.075)**2)
    h+=.0008*s
    z=TOP+.020-h
    return Vector((s*x,y+sin(a)*(puff+lift),z-cos(a)*(puff+lift)))

def pad_axis(s,u,d):
    a=pad_point(s,u+.002,d)-pad_point(s,u-.002,d)
    b=pad_point(s,u,d+.001)-pad_point(s,u,d-.001)
    return s*a.cross(b).normalized()

def within_bank(s,i,j):
    if not any(l<=i<r for l,r in PAD_BANKS):return False
    # Keep the sheet clear around the fasteners, one softly clipped bank corner.
    if (i,j) in ((4,4),(18,4),(75,10)):return False
    if s>0:
        # Punch before forming, with a setback beside the inboard binding
        # and the cut of the two small keeper strips.
        if i<7 and j>=9-(i-4):return False
        if (i,j) in ((17,10),(18,9),(18,10),(21,4),(21,5),
                     (21,6),(22,4),(38,4),(38,5),(39,5)):return False
    for c,e in PAD_FASTENERS[s]:
        if hypot(((i+.5)/HOLES_ACROSS-c)*PAD_WIDTH,(j+.5)*PAD_STEP-e)<.016:return False
    return True

def pad_face(k,p,m,s,punched):
    """Actual formed apertures along the visible face. Inside dark backing at
    2.1 mm. The rear face and returns are separate fitted sections.
    """
    if s<0:
        # The matching face above Aldrin rolls away past the top of the
        # gate. Keep the hand-pressed contour and use the same metre UV
        # drill as the underside. Reserve the deep bores for the near side.
        rows=[]; uv=[]
        for j in range(12):
            rows.append([pad_point(s,i/HOLES_ACROSS,j*PAD_STEP)
                         for i in range(HOLES_ACROSS+1)])
            uv.extend((i*PAD_STEP,j*PAD_STEP) for i in range(HOLES_ACROSS+1))
        o=surface(k,p,'Punched face',rows,m['pad'],True,True,0,uv)
        o.data.materials.append(punched)
        for face in o.data.polygons:
            j,i=divmod(face.index,HOLES_ACROSS)
            if j>=4 and within_bank(s,i,j):face.material_index=1
        return
    verts=[];faces=[];indices=[]
    cache={}
    def vertex(up,d,lift=0):
        a=len(verts)
        verts.append(pad_point(s,up/PAD_WIDTH,d,lift))
        return a
    def grid(a,b):
        key=(a,b)
        if key not in cache:cache[key]=vertex(a*.5*PAD_STEP,b*.5*PAD_STEP)
        return cache[key]
    def face(f,mat=0):
        faces.append(f if s>0 else f[::-1])
        indices.append(mat)
    def link(a,b,slot):
        for j in range(8):
            h=(j+1)%8
            face((a[j],a[h],b[h],b[j]),slot)
    for j in range(11):
        for i in range(HOLES_ACROSS):
            cx,cy=i*2+1,j*2+1
            corners=[grid(cx+dx,cy+dy) for dx,dy in (
                    (1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))]
            if j<2:
                face(corners)
                continue
            if j<4 or not within_bank(s,i,j):
                center=grid(cx,cy)
                for h in range(0,8,2):
                    face((center,corners[h],corners[h+1],corners[(h+2)%8]))
                continue
            # Soft crimp around each opening, 2.8 mm nominal clear diameter.
            ring=corners
            draw=1+.045*sin(.938*i+1.5*j)+.027*sin(2.8*i+.701*j)
            for rad,lift,slot in ((.00185,0,0),(.0014,-.00042,0),(.00138,-.00215,1)):
                rad*=draw
                inner=[vertex((i+.5)*PAD_STEP+rad*cos(t),(j+.5)*PAD_STEP+rad*sin(t),lift)
                       for t in [tau*q/8 for q in range(8)]]
                link(ring,inner,slot)
                ring=inner
            face(tuple(ring),2)
    o=k.mesh('Punched face',verts,faces,m['pad'],p,True)
    o.data.materials.append(m['welt'])
    o.data.materials.append(m['ink'])
    o.data.polygons.foreach_set('material_index',indices)
    # Delimit just the hole barrels, leave the pad curvature continuous.
    for poly,slot in zip(o.data.polygons,indices):
        if slot==2:poly.use_smooth=False

def hem(k,p,m,s,u):
    """Sheet wrapped over the end return, with a rolled, lapped hem and cording."""
    pts=[]
    sign=1 if u==0 else -1
    for j in range(89):
        d=pad_length(u)*j/88
        w=.0115+.0014*sin(d*38+s)+.00082*sin(d*104+u)+.00063*sin(217*d+s*29)
        tuck=exp(-((d-.122-.018*s)/.026)**2)
        w+=.0041*tuck
        row=[]
        for inset,drop in ((.94,-.009),(-.12,-.0065),(-.28,-.003),
                           (-.29,.0004),(-.13,.0024),(.14,.0036),(.73,.0031),(1,.0022),(1.05,-.0008)):
            scrunch=.00276*tuck*sin(183*d+inset*1.91)+.00068*sin(127*d+1.7*inset)
            row.append(pad_point(s,u+sign*w*inset/PAD_WIDTH,d,drop+scrunch))
        pts.append(row)
    surface(k,p,'Lapped binding',pts,m['twill'],s*sign<0)
    k.tube('Lock thread',[r[6] for r in pts],.00049,m['welt'],p,res=0)
    # Close the narrow edge behind the rolled seam. The wall follows the
    # same radius and steps behind the piping instead of floating as a block.
    rows=[]
    for j in range(90):
        d=pad_length(u)*j/89
        a=pad_point(s,u,d,-.004)
        b=Vector((a.x+sign*s*.017,a.y-.012,TOP+.012))
        width=exp(-((d-.16)/.057)**2)
        a.x+=sign*s*.004
        b.x+=sign*s*.027*width
        tuck=.0065*width*sin(67*d+.61*s)+.00196*cos(107*d+s)
        rows.append([a.lerp(b,t)+Vector((sign*s*(-.004+tuck)*sin(t*pi),
                      .0034*sin(46*d+4*t)*width*sin(t*pi),0))
                     for t in (0,.13,.36,.73,1)])
    surface(k,p,'Pad return',rows,m['welt'],s*sign>0,True,.00078)
    k.tube('End piping',[r[1] for r in rows],.0018,m['twill'],p,res=0)

def underside(k,p,m,s,start,punched):
    """True pitch on the exposed blank. Absorb the changing length and
    width of the sheet in the unpunched margins round the two cut-outs.
    """
    nu,nv=HOLES_ACROSS,36
    def shoulder(d):return .115*base.smooth((d-.208)/.135)
    def width(i,d):
        a=shoulder(d)
        edge=int(a/PAD_STEP)+3
        x=max(edge,i)*PAD_STEP
        return (x-a)/(PAD_WIDTH-a)*min(1,i/edge)
    rows=[]; uv=[]; cells=set()
    ends=[]
    for i in range(nu+1):
        d=pad_length(i/nu)
        for step in range(6):d=pad_length(width(i,d))
        ends.append(d)
    for j in range(nv+1):
        row=[]
        for i,end in enumerate(ends):
            finish=int((end-start)/PAD_STEP)-3
            d=start+PAD_STEP*min(j,finish)
            if j>finish:d+=(end-d)*(j-finish)/(nv-finish)
            u=width(i,d)
            row.append(pad_point(s,u,d))
            uv.append((PAD_STEP*i,PAD_STEP*j))
            # Outside the margins only whole cells are punched.
            if j<=finish and i*PAD_STEP>shoulder(d)+.027:
                cells.add((j,i))
        rows.append(row)
    o=surface(k,p,'Perforated pad',rows,m['pad'],s<0,True,0,uv)
    o.data.materials.append(punched)
    for a in o.data.polygons:
        j,i=divmod(a.index,nu)
        if j in (19,20) or not any(l<=i<r for l,r in PAD_BANKS):continue
        if all((j+y,i+x) in cells for x in (0,1) for y in (0,1)):
            a.material_index=1
    surface(k,p,'Pad liner',[rows[-1],[Vector((x,y-.009,TOP+.006)) for x,y,z in rows[-1]]],m['welt'],s<0)

def pads(k,p,m):
    for o in seeded(p,'Crown'):erase(o)
    punched=punched_ivory(m)
    assert len(SIDES)*2==BINDINGS and sum(map(len,PAD_FASTENERS.values()))==DIMPLES
    for s in SIDES:
        pad_face(k,p,m,s,punched)
        nu=HOLES_ACROSS
        # Narrow curved transition. Match every second vertex along both lips.
        start=11*PAD_STEP
        end=19*PAD_STEP
        row=[[pad_point(s,i/(nu*2),start+(end-start)*j/17) for i in range(2*nu+1)]
              for j in range(18)]
        surface(k,p,'Pressed radius',row,m['pad'],s<0)
        underside(k,p,m,s,end,punched)
        for u in (0,1):hem(k,p,m,s,u)
        for d,r in ((.022,.0027),(.115,.0017)):
            k.tube('Turn cord',[pad_point(s,i/nu,d,.0003) for i in range(nu+1)],r,m['welt'],p)
        for u,d in PAD_FASTENERS[s]:
            axis=pad_axis(s,u,d)
            q=axis.to_track_quat('Z','Y')
            point=pad_point(s,u,d)
            k.cyl('Cloth dimple',point+axis*.001,.009,.004,m['welt'],p,q,24,.00055,r2=.007)
            screw(k,p,m,point+axis*.0031,.00465,axis=axis,phase=u*9,used=s>0)
    header(k,p,m)

def punched_header(k,p,m,s,rows):
    """Smaller matching perforations seen square-on through the loom.
    From the four corners of each cell, turn into a stamped lip and throat.
    Rolls on all four edges carry the cover back to its dark gasket.
    """
    verts=[Vector(a) for r in rows for a in r]
    faces=[]; slots=[]
    def face(indices,slot=0):
        faces.append(indices if s<0 else indices[::-1])
        slots.append(slot)
    n=len(rows[0])
    rims={}
    for j in range(len(rows)-1):
        for i in range(n-1):
            a=j*n+i
            cell=(a,a+1,a+1+n,a+n)
            if not (4<=i<20 and 3<=j<9 and not(i==4 and j>6)):
                face(cell)
                continue
            center=sum((verts[h] for h in cell),Vector())*.25
            ex=(verts[cell[1]]-verts[a]).normalized()
            ez=(verts[cell[-1]]-verts[a]).normalized()
            ey=ez.cross(ex)*s
            for ring,(r,deep) in enumerate(((.00188,0),(.00146,.00034),(.00143,.00203))):
                start=len(verts)
                for h in range(8):
                    ang=pi*.25*(h-3)
                    verts.append(center+r*(cos(ang)*ex+sin(ang)*ez)-ey*deep)
                if ring==0:
                    for h in range(8):rims[start+h]=tuple(ey)
                    for h in range(4):
                        face((cell[h],cell[(h+1)%4],start+(2*h+2)%8,start+2*h+1,start+2*h))
                else:
                    for h in range(8):
                        a=start+h; b=start+(h+1)%8
                        face((a-8,b-8,b,a),ring-1)
            face(tuple(range(start,start+8)),2)
    # At the corners the folds meet and roll under the trim.
    h=len(rows)-1
    path=list(range(n-1))+[j*n+n-1 for j in range(h)]+list(range(h*n+n-1,h*n,-1))+[n*j for j in range(h,0,-1)]
    start=len(verts)
    for a in path:
        x,y,z=verts[a]
        verts.append(Vector((x,-1.939,z)))
    for i,a in enumerate(path):
        j=(i+1)%len(path)
        face((path[j],a,start+i,start+j),1)
    o=k.mesh('Fascia cowl',verts,faces,m['pad'],p,True)
    for slot in ('welt','ink'):o.data.materials.append(m[slot])
    o.data.polygons.foreach_set('material_index',slots)
    for poly in o.data.polygons:
        if poly.material_index>0:poly.use_smooth=False
    # The flat before the crimp should not carry a starburst from each bore.
    o.data.normals_split_custom_set_from_vertices([rims.get(i,(0.,0.,0.)) for i in range(len(verts))])

def header(k,p,m):
    """Formed return over panels one and two. A narrow access strip between
    the two covers is in shadow behind the wiring loom.
    """
    k.box('Gap behind cover',(0,-1.943,5.474),(.72,.010,.113),m['duct'],p,bevel=.003)
    for s,inner,outer in ((1,.024,.365),(-1,.052,.371)):
        x=s*(inner+outer)*.5
        h=.104-.003*s
        z=5.474+.0018*s
        wide=outer-inner
        k.box('Header seam',(x,-1.948,z),(wide+.005,.022,h+.006),m['rubber'],p,bevel=.008)
        # Head cover below and behind the loom with perforations.
        # The fabric turns away behind the stamping on all four edges.
        rows=[]
        nu=36
        for j in range(12):
            v=j/11
            row=[]
            for i in range(nu+1):
                t=i/nu
                fold=exp(-27*min(t,1-t))+.99*exp(-9*min(v,1-v))
                xx=x+s*wide*(t-.5)
                yy=-1.93+.009*fold-.0012*sin(6.9*t+s)*sin(v*3.14)
                pinch=sum(exp(-((t-.056)/.06)**2-((v-e)/.162)**2)
                          for e in (1/11,9/11))
                yy+=.00158*sin(15*t+s*3+v*3)*sin(v*5.4+1.1*t)
                yy+=.0007*cos(33*t+v*7+s)-.00432*pinch
                yy+=.0014*fold*sin(18*t+2*v-s)+.00066*sin(44*t+6*v)*fold
                xx+=.0014*sin(5*v+.7*s)*fold
                zz=z+h*(v-.5)-.0022*s*(1-t)**2+.0011*cos(17*t-4*v+s)*fold
                row.append((xx,yy,zz))
            rows.append(row)
        punched_header(k,p,m,s,rows)
        for row in (rows[1],rows[-2]):
            k.tube('Cowl piping',row,.00161,m['welt'],p)
        for j in (.18,.78):
            a=rows[round(11*j)][2]
            k.cyl('Cowl washer',a,.0072,.00245,m['welt'],p,FRONT,16,.00065)
            screw(k,p,m,Vector(a)+Vector((0,.00134,0)),.0037,phase=4.47*j+s*.271,used=(j==.18))
    k.box('Access strip',(-.014,-1.935,5.472),(.059,.017,.113),m['grey'],p,bevel=.005)
    k.box('Recess',(-.015,-1.9264,5.482),(.043,.002,.066),m['duct'],p,bevel=.00084)
    for d in SIDES:
        screw(k,p,m,(-.015,-1.92665,5.472+.047*d),.0041,phase=1.71+.559*d)
    # Land the fixed lead clip in a curled socket underneath its mounting plate.
    lx,ly,lz=base.LEAD_CLIP
    for d in SIDES:
        axis=(0,0,-1)
        screw(k,p,m,(lx+d*.021,ly,TOP-.014),.0034,axis=axis,phase=2.9-d)
    k.cyl('Lead ferrule',(lx,ly,TOP-.026),.0123,.0056,m['oxidized'],p,n=20,bevel=.00072)

def hand_marks(k,p,m):
    """Localized rubs around attachment points. The backs stay clean."""
    import numpy as np
    rubs=[(pad_point(side,u,d),w,h,amount) for side,u,d,w,h,amount in (
        (1,.111,.059,.031,.025,.67),(1,.025,.133,.041,.023,.86),
        (1,.263,.123,.043,.018,.86),(1,.310,.224,.047,.022,.51),
        (1,.404,.149,.042,.021,.65),(1,.176,.180,.082,.040,.71),
        (-1,.173,.186,.038,.064,.43),(-1,.034,.132,.028,.021,.87))]
    for side in SIDES:
        rubs.extend((pad_point(side,u,d),.017,.017,1.) for u,d in PAD_FASTENERS[side])
    rubs.extend(((Vector((.237,-1.929,5.480)),.037,.024,.99),
                 (Vector((-.257,-1.927,5.496)),.020,.026,.79),
                 (Vector((.052,-1.925,5.472)),.028,.049,.66)))
    for obj in p.children:
        if obj.type!='MESH' or obj.active_material!=m['pad']:continue
        mesh=obj.data
        coords=np.empty(3*len(mesh.vertices),dtype='f')
        mesh.vertices.foreach_get('co',coords)
        x,y,z=coords.reshape(-1,3).T
        f=np.zeros_like(x)
        for (x0,y0,z0),width,height,strength in rubs:
            dx=(x-x0+.31*(z-z0)-.2*(y-y0))/width
            d2=((y-y0)**2+(z-z0)**2)/(height*height)
            f+=strength*np.exp(-dx*dx-d2)
        f*=.97+.18*np.sin(226*x+177*z)*np.cos(152*y-83*x)+.14*np.cos(241*y+411*z)
        f=np.clip(f,0,1)
        mesh.attributes.new('LINER_Handling','FLOAT','POINT').data.foreach_set('value',f)

def keepers(k,p,m):
    """Three short hook-and-loop landing patches as on the headliner of
    LOOK 26. Irregular cut ends and a slightly larger adhesive footprint.
    """
    for n,(s,u,d,w,h,angle,colour) in enumerate((
        (1,.193,.066,.052,.020,-.134,'AC906A'),
        (1,.506,.209,.058,.021,.076,'A68D70'),
        (-1,.136,.192,.048,.019,-.134,'AD946B'))):
        pile=k.mat('Loop pile '+str(n),colour,0,.92,noise=670,bump=.00052)
        craft.principled(pile).inputs['Sheen Weight'].default_value=.22
        rows=[]
        for v,lift in ((-.55,-.0003),(-.56,.00065),(-.491,.0011),
                        (-.486,.00214),(-.432,.00257),(-.26,.0021),
                        (.0,.00267),(.28,.00228),(.44,.00258),(.49,.00189),
                        (.5,.0011),(.54,.00065),(.54,-.00039)):
            row=[]
            for j in range(17):
                t=j/16-.5
                a=t*(w-.0046*abs(v*2)**6)+.00043*sin(21*v+n+t)
                b=v*h+.00032*cos(t*10+v*4)
                x=a*cos(angle)-b*sin(angle)
                y=a*sin(angle)+b*cos(angle)
                z=lift+.00029*sin(v*9+7*t)+.00029*sin(17*t+n)
                row.append(pad_point(s,u+x/PAD_WIDTH,d+y,z))
            rows.append(row)
        ob=surface(k,p,'Landing strip',rows,pile,s<0)
        ob.data.materials.append(m['lace'])
        for poly in ob.data.polygons:
            if poly.index//16 in (0,1,10,11):poly.material_index=1
        for j in (0,-1):
            a=[r[j] for r in rows]
            b=[pt-pad_axis(s,u,d)*.0031 for pt in a]
            surface(k,p,'Selvage cut',[a,b],m['lace'],j==0)
        # Stitch emerges through the crushed rim before the loops start.
        for j in (4,8):
            k.tube('Lockstitch',rows[j],.00061,m['twill'],p,res=0)
    crown_join(k,p,m)

def crown_join(k,p,m):
    """Joined liner above the cowl, held under dished press studs.
    Offset sections overlap, and the less loaded edge rises between snaps."""
    for number,(x0,y0,dx,dy,bias) in enumerate((
        (.234,-1.957,-.005,.299,.004),
        (.213,-1.665,-.012,.373,.009),
        (.314,-1.506,.295,.004,-.005))):
        direction=Vector((dx,dy,0)).normalized()
        across=Vector((direction.y,-direction.x,0))
        rows=[]
        for j in range(43):
            t=j/42
            a=Vector((x0+t*dx,y0+t*dy,TOP))
            a+=across*(.0019*sin(7*t+number)+.00074*sin(14*t+2))
            row=[]
            for width,z in ((-.015,-.001),(-.014,.001),(-.009,.0038),(.000,.003),
                            (.005,.0048),(.012,.0039),(.014,.0012),(.016,-.001)):
                pt=a+across*(width+bias*sin(3*t)*.5)
                puff=sin(14*t+width*194)*.00071+.00053*sin(31*t+number)
                pt.z-=(z+puff)*(.41+.59*sin(pi*t)**.58)
                row.append(pt)
            rows.append(row)
        surface(k,p,'Crown lap',rows,m['twill'],True)
        k.tube('Pressed seam',[r[5] for r in rows],.00103,m['welt'],p,res=0)
        k.tube('Crown piping',[r[1] for r in rows],.00182,m['lace'],p,res=0)
        for j in ((8,34),(3,35),(17,40))[number]:
            pt=rows[j][3]
            k.cyl('Snap backing',pt,.0105,.0041,m['welt'],p,n=16,bevel=.0014)
            k.cyl('Snap ring',pt-Vector((0,0,.0021)),.0073,.003,m['tin'],p,n=18,bevel=.0007)
            k.cyl('Snap centre',pt-Vector((0,0,.0036)),.0037,.00091,m['oxidized'],p,n=12)
    # Narrow overlap between the two unequal joints.
    k.box('Crown overlap',(.223,-1.664,TOP-.0015),(.041,.036,.007),m['twill'],p,(.0,.0,.07),.00286)

def binding_shoe(k,p,m):
    """An aluminium shoe over the inboard binding. Bent lips let the changing
    ground return graze the underside without a reflection card or lamp."""
    # Dull anodising on the broad face. Only the upset lip, screw heads
    # and the rounded edges of the two pressed flutes flash in the roll.
    alloy=k.mat('Pressed satin','848A84',.68,.376,noise=216,bump=.00007)
    craft.vary(alloy,hue=.004,value=.08,rough=.12,scale=48,seed=16)
    # Cross-section over the bottom of the armoured bend.
    form=((.163,.0004),(.174,.002),(.176,.0034),(.179,.0046),(.183,.0047),
          (.187,.0052),(.190,.006),(.196,.0082),(.210,.0142),(.218,.0173),
          (.222,.0179),(.224,.0177),(.226,.016),(.227,.012),(.231,.004),(.236,.0001))
    def press(t,d,h):
        inset=.00040+.00059*sin(pi*t*2.1)
        inset-=.00148*exp(-(min(t,1-t)/.024)**2)
        toe=base.smooth((d-.188)/.005)*base.smooth((.222-d)/.006)
        # Two shallow dies lead across the bend, trapping a dark
        # reflection along each shoulder of the pressed sheet.
        inset+=toe*(.00146*exp(-((t-.127)/.032)**2)+
                    .00127*exp(-((t-.871)/.035)**2))
        inset+=.00056*sin(7.3*t+d*29)*sin((d-.168)*48)
        return pad_point(1,.082+.159*t,d,h+inset)
    rows=[[press(i/54,d,h) for i in range(55)] for d,h in form]
    surface(k,p,'Binding shoe',rows,alloy,False,True,.0012)
    # Short folded rubber chafe strip on the leading edge.
    surface(k,p,'Shoe edge',[[press(.18+.641*i/20,d,h+.00143) for i in range(21)]
                  for d,h in form[8:14]],m['rubber'],False,True,.001)
    for i in (0,-1):
        edge=[r[i] for r in rows]
        u=.082 if i==0 else .241
        inside=[pad_point(1,u,d,-.001) for d,h in form]
        surface(k,p,'Shoe cheek',[edge,inside],m['grey'],i==0,False,.00087)
    lip=[press(.014+.972*j/42,.190,.00614) for j in range(43)]
    k.tube('Formed bead',lip,.00129,m['tin'],p,res=1)
    for j,t in enumerate((.119,.881)):
        point=press(t,.182,.00465)
        axis=(pad_axis(1,.082+.159*t,.182)+Vector((0,.097,0))).normalized()
        screw(k,p,m,point,.00364,axis,phase=.61+j*1.227,used=True)


# The loose repair corner responds a little faster than the harness.
# G timing, with a much smaller second kick at the start of the roll.
CORNER_KEYS=((-4,0.),(-.6,0.),(.84,.76),(2.1,.28),(3.6,.95),(5.1,.21),
            (6.9,.61),(8.45,.30),(10,.51),(12,.34),(15,.42),(20,.38),
            (28,.38),(34,.36),(36,.58),(38,.28),(40,.44),(43,.36),(48,.38))

def bend_tail(ob,weights,delta,keys=CORNER_KEYS):
    """Weights follow a free length, exactly zero at the fixing."""
    ob.shape_key_add(name='At rest')
    key=ob.shape_key_add(name='Free end under load')
    assert len(weights)==len(key.data)
    for v,w in zip(key.data,weights):
        if w:v.co+=delta*w
    for dt,amt in keys:
        key.value=amt
        key.keyframe_insert(data_path='value',frame=base.FULL+dt)

def tape(k,p,m):
    """One grey cloth-backed repair. Relief is concentrated at the change of
    direction, with a folded corner on the hand-torn trailing edge."""
    folds=[(-.014,.038,-.36,.0042,.038,.0038),(.006,.059,.48,.005,.023,.0028),
           (.007,.087,-.90,.0036,.020,.00205),(.008,.14,.62,.004,.022,.0027),
           (-.007,.144,-.49,.005,.029,.0026),(-.015,.127,.28,.002,.021,.0013),
           (.017,.167,-.25,.007,.02,.0018),(.012,.184,-.12,.002,.019,.0015),
           (-.003,.087,.24,.0019,.012,.0014),(.019,.071,-.34,.0023,.013,.00122),
           (.016,.085,.38,.0018,.011,.00127),(-.008,.108,-.61,.0036,.017,.0013),
           (-.018,.046,-.11,.00142,.009,.00092),(.013,.057,.37,.0026,.022,.00111)]
    rows=[]; uv=[]; flex=[]
    nx,ny=36,118
    rng=Random(SEED+2)
    grain=[rng.uniform(-.00072,.00072) for i in range(nx+1)]
    for j in range(ny+1):
        v=j/ny
        row=[]
        for i in range(nx+1):
            t=i/nx
            x=(t-.5)*.048
            # A torn edge exposes a narrow buff selvedge. One corner
            # lifted away from the crown, pressed flat at the other end.
            cut=(grain[i]+.00174*sin(8*t+.2)+.00104*cos(17*t)-.0038*exp(-((t-.29)/.073)**2))
            d=.016+.21*v+.0019*t+cut*v**8
            peel=base.smooth((t-.15)/.5)
            length=max(0.,d-.2075-.0037*sin(5*t+.6))
            theta=length/.0176
            d-=peel*(length-.0176*sin(theta))
            flex.append(peel*base.smooth(length/.026))
            rise=.00086+.00040*sin(x*185+1.04)*sin(v*6.7)**2
            rise+=.00181*exp(-((d-.115)/.005)**2)
            rise+=.00254*exp(-((d-.022)/.004)**2)
            for x0,d0,slope,width,length,height in folds:
                # The fold drifts slightly at each pull in the adhesive.
                waviness=.00089*sin(252*d+x0*62)+.00056*cos(121*d+412*d0)
                h=(x-x0-(d-d0)*slope+waviness)/width
                rise+=height*exp(-((d-d0)/length)**2)*(exp(-h*h*3.7)-.2*exp(-((h-.84)**2)*2.2))
            rise+=.000145*(cos(721*x+82*d)*sin(229*d)+.6*cos(413*x-d*224))
            rise+=.0176*peel*(1.-cos(theta))
            rise+=.00227*exp(-((x+.014-.24*(d-.215))/.0037)**2-((d-.207)/.020)**2)
            rise+=.0016*exp(-((x-.003+.54*(d-.213))/.0026)**2-((d-.213)/.017)**2)
            rise+=.00044*sin(19*t+6*v)**2*v**16
            x+=.00046*sin(13*v-.56)+.00031*cos(v*42+t*5)
            if d<.03 or .104<d<.126:
                rise=max(rise, .00378*exp(-((d-.022)/.0042)**2),
                         .00329*exp(-((d-.115)/.0058)**2))
            u=.339+(x-.016*v+.0025*sin(5*v+.6))/PAD_WIDTH
            row.append(pad_point(1,u,d,max(.00035,rise)))
            uv.append((x,d))
        rows.append(row)
    patch=surface(k,p,'Grey cloth repair',rows,m['tape'],False,True,.00042,uv)
    patch.data.materials.append(m['jacket'])
    solid=patch.modifiers[-1]
    solid.material_offset=1
    solid.material_offset_rim=1
    hem=k.tube('Torn tape edge',rows[-1],.00039,m['jacket'],p,res=0)
    delta=Vector((.00038,.00094,-.00327))
    bend_tail(patch,flex,delta)
    bend_tail(hem,flex[-nx-1:],delta)
    for i in (6,9,11,26,29):
        a=rows[-1][i]
        b=Vector((.00059*sin(i),-.00092-.00019*(i%7),-.001-.00017*(i%6)))
        yarn=k.tube('Pulled thread',[a,a+b*.56,a+b+Vector((.00033,0,.00071))],
                    .00021,m['twill'],p,res=0)
        bend_tail(yarn,[flex[i-nx-1]]*3,delta)

# ----- Cabin wiring. All three bundles are tied down, no free cut ends. -----
# Listed points are the centrelines of the cable cores. Unequal lacing pitches
# and offsets are intentional, the bundle laid across the centre has more slack.
ROUTES=(
    ((-.341,-1.963,5.475),(-.341,-1.921,5.475),(-.316,-1.906,5.472),
     (-.257,-1.915,5.467),(-.118,-1.893,5.449),(.035,-1.901,5.452),
     (.175,-1.912,5.463),(.238,-1.915,5.463),(.303,-1.913,5.454),
     (.327,-1.924,5.456),(.331,-1.962,5.459)),
    ((.470,-1.796,5.454),(.471,-1.794,5.390),(.488,-1.782,5.358),
     (.548,-1.759,5.357),(.650,-1.717,5.333),(.746,-1.677,5.319),
     (.833,-1.635,5.305),(.946,-1.609,5.267),(1.007,-1.591,5.238),
     (1.013,-1.591,5.215),(1.091,-1.597,5.217)),
    ((-.555,-1.821,5.436),(-.561,-1.821,5.363),(-.589,-1.795,5.334),
     (-.656,-1.757,5.333),(-.743,-1.707,5.303),(-.818,-1.656,5.284),
     (-.904,-1.601,5.272),(-1.014,-1.566,5.219),(-1.089,-1.546,5.211)))

def span_weight(num,t):
    if num>=len(FLEX):return 0.
    lo,hi=(i/(len(ROUTES[num])-1) for i in KEEPS[num])
    if lo<t<hi:
        u=(t-lo)/(hi-lo)
        return sin(pi*u)**2*(1.+(.32 if num else .11)*cos(pi*u))
    return 0.

def wire_keys(o,num):
    # Deform the whole run together, with zero slope and displacement
    # at the two fixed girth straps. The plug and first tie stay put.
    n=len(o.data.splines[0].points)-1
    bend_tail(o,[span_weight(num,j/n) for j in range(n+1)],FLEX[num],TAKE_UP)

def knot_parent(k,p,num,t):
    # Move the tied turns with the same deformed centreline as the conductors.
    weight=span_weight(num,t)
    if not weight:return p
    knot=k.empty('Tied harness',parent=p)
    for dt,value in TAKE_UP:
        knot.location=FLEX[num]*(weight*value)
        knot.keyframe_insert(data_path='location',frame=base.FULL+dt)
    return knot

def curve(pts,t):
    """Through all given seats, including each retaining tab."""
    v=max(0,min(1,t))*(len(pts)-1)
    i=min(len(pts)-2,int(v))
    f=v-i
    a,b,c,d=[Vector(pts[max(0,min(len(pts)-1,i+j))]) for j in (-1,0,1,2)]
    return b+.5*f*(c-a+f*(2*a-5*b+4*c-d+f*(3*b-a-3*c+d)))

def axes(pts,t):
    tangent=(curve(pts,t+.0008)-curve(pts,t-.0008)).normalized()
    n=Vector((0,1,0))
    if abs(n.dot(tangent))>.98:n=Vector((0,0,1))
    cross=tangent.cross(n).normalized()
    return tangent,cross.cross(tangent),cross

def pad_contact(s,x,y):
    # Invert pad_point on the lower flat, for the two end glands and ties.
    lo,hi=.12,.498
    for step in range(16):
        d=(lo+hi)*.5
        a=.115*base.smooth((d-.208)/.135)
        u=(abs(x)-.313-a)/(PAD_WIDTH-a)
        pt=pad_point(s,u,d)
        if pt.y<y:hi=d
        else:lo=d
    return pt,pad_axis(s,u,d)

def gland(k,p,m,name,pt,axis,r=.014):
    seat=k.empty(name,pt,Vector(axis).normalized().to_track_quat('Z','Y'),p)
    # Rubber sleeve and nut in a backed washer. The visible cable continues
    # through the centre, with the last 10 mm hidden in the sleeve.
    for n,z,depth,scale,mat,sides in (
            ('Fibre seat',.0007,.0028,1.35,'rubber',20),('Flanged nut',.003,.0042,1.19,'tin',8),
            ('Ferrule',.007,.0058,.97,'grey',20),('Gland seal',.010,.0023,1.03,'oxidized',22),
            ('Sleeve',.015,.009,.842,'ink',20),('Sleeve ring',.0195,.0021,.867,'rubber',20)):
        k.cyl(n,(0,0,z),scale*r,depth,m[mat],seat,n=sides,bevel=.00046)

def marker_sleeve(k,p,m,num,t,length):
    """Two curled cable markers. The little ink bands are winding marks,
    with no wording. One of the laps is lifting on the outer curve."""
    route=ROUTES[num]
    owner=knot_parent(k,p,num,t)
    eps=.0003
    speed=(curve(route,t+eps)-curve(route,t-eps)).length/(2*eps)
    T,V,W=axes(route,t)
    rows=[]
    for f in (-.5,-.444,-.343,-.294,-.218,.237,.306,.347,.428,.50):
        row=[]
        for i in range(17):
            a=tau*i/15+.92+.6*num
            dt=(length*f+(.0014+.00031*sin(3*a+num))*sin(a+.37))/speed
            pos=curve(route,t+dt)
            rad=.00983+.00027*cos(3*a+f)+.00036*sin(5*a+12*f)
            rad+=.00115*base.smooth((i-14)/2)
            if abs(f)>.47:rad+=.00018
            row.append(pos+rad*(cos(a)*V+sin(a)*W))
        rows.append(row)
    ob=surface(k,owner,'Harness marker',rows,m['jacket'] if num else m['twill'],False,True,.00052)
    ob.data.materials.append(m['loam'] if num else m['coax'])
    for poly in ob.data.polygons:
        if poly.index//16 in ((1,6) if num else (2,)):poly.material_index=1

def bundle(k,p,m,num,route):
    # A centre conductor with six around it. Parallel transport the frame
    # along the loom, then add a slight cable lay and vary the free spans.
    rng=Random(SEED+num)
    n=(len(route)-1)*8
    samples=[curve(route,j/n) for j in range(n+1)]
    tangents=[axes(route,j/n)[0] for j in range(n+1)]
    a=axes(route,0)[1]
    bases=[]
    for j,T in enumerate(tangents):
        if j:a=tangents[j-1].rotation_difference(T)@a
        bases.append((a,T.cross(a)))
    wire_mat=('coax','loam','wire','wire','jacket','coax','wire') if num else (
              'wire','loam','coax','wire','jacket','coax','loam')
    stops=sorted(list(LACE_STOPS[num])+[0.,1.]+[q/(len(route)-1) for q in KEEPS[num]])
    for i in range(WIRES_PER_BUNDLE):
        strand=[]
        r=.00251+rng.uniform(-.00014,.00014)
        for j,(ctr,(a,b)) in enumerate(zip(samples,bases)):
            t=j/n
            k0=next(l for l in range(len(stops)-1) if t<=stops[l+1])
            ease=sin(pi*(t-stops[k0])/(stops[k0+1]-stops[k0]))**2
            ph=i*pi/3+.82*sin(6.12*t+num)+.25*sin(13*t)+.097*sin(31*t+i*1.6)*ease
            rad=.00524+ease*(.0002+.00126*(.5+.5*sin(21*t+4*i)))
            if i==0:rad=0
            pos=ctr+rad*(a*cos(ph)+b*sin(ph))
            # The loom has been opened and relaced. Leave service length
            # in one jacket, then draw it back into the next knot.
            if num==1 and i==4 and .339<t<.467:
                pos+=Vector((.0007,.0028,-.0108))*ease
            if num==1 and i==1 and .225<t<.30:
                pos+=Vector((0,.0007,.0057))*ease
            if num==0 and i==3 and .439<t<.593:
                pos+=Vector((0,.0039,-.00935))*ease
            if num==0 and i==6 and .365<t<.439:
                pos+=Vector((0,.0007,.0039))*ease
            strand.append(pos)
        lead=k.tube('Laced wire',strand,r,m[wire_mat[i]],p,res=1)
        if num<2:wire_keys(lead,num)
    if num==0:marker_sleeve(k,p,m,num,.632,.024)
    if num==1:marker_sleeve(k,p,m,num,.151,.020)
    for j,t in enumerate(LACE_STOPS[num]):
        o=curve(route,t)
        T,V,W=axes(route,t)
        # A doubled loop with a square knot off the visible centre line.
        start=.53*sin(j+1.6)+.13*sin(num+3*j)
        turns=[]
        for l in range(29):
            a=l*pi/7+start
            turns.append(o+T*(.000145*l-.00206+.00132*sin(a+num+j*.79))+
                         (.00808+.00034*cos(3*a))*(cos(a)*V+sin(a)*W))
        carrier=knot_parent(k,p,num,t)
        k.tube('Harness lacing',turns,.00086,m['lace'],carrier,res=0)
        k.ball('Lashing knot',o+.0086*(cos(start)*V+sin(start)*W),
               .00184,m['lace'],carrier,(1.3,1,.86),n=8)
        if (num,j) in TIE_TAILS:
            a=turns[-1]
            route_end=[a,a+.0019*V-.0017*W,
                       a+.0044*V-.0067*W+.001*T,
                       a+.0052*V-.0125*W+.004*T,
                       a+.0043*V-(.020 if num else .017)*W+.012*T]
            loose=k.tube('Tie tail',[curve(route_end,h/10) for h in range(11)],
                         .0011,m['twill'],carrier)
            bend_tail(loose,[(h/10)**2 for h in range(11)],
                      Vector((.0029,-.00064,-.0021)))
    if num==0:
        for i in (0,-1):
            x,y,z=route[i]
            gland(k,p,m,'Header gland',(x,-1.93,z),(0,1,0),.013)
    else:
        x,y,z=route[0]
        pos,axis=pad_contact(1 if x>0 else -1,x,y)
        gland(k,p,m,'Under-brow gland',pos,axis)
        x,y,z=route[-1]
        gland(k,p,m,'Breaker plug',(1.052 if x>0 else -1.045,y,z),(-x,0,0),.0126)

TAB_SWING=Vector((.0065,.00474,-.0041))
TAB_KEYS=((-4,0.),(-.3,0.),(1,.16),(3.6,.97),(6.4,.08),(9,.64),(13,.26),
          (16,.51),(19,.35),(24,.445),(30,.40),(34,.38),(36,.63),(39,.22),
          (42,.48),(46,.37),(50,.39))

def tab_return(k,p,m,rows,uv,width):
    """Extra folded length on the CDR side of the centre release, cf. the
    soft return of the harness in LOOK 27. Its hem catches a little light.
    """
    guide=[(0,0,0),(.00035,.00173,.0029),(.00153,.0054,.00232),
           (.0041,.0094,-.0023),(.0096,.0120,-.0099),
           (.0163,.0251,-.0198),(.022,.028,-.034),(.028,.028,-.041),
           (.031,.026,-.051),(.032,.0275,-.056)]
    top=rows[-1]
    length=uv[-1][1]
    for j in range(1,29):
        t=j/28
        shift=curve(guide,t)
        length+=(shift-curve(guide,t-1/28)).length
        row=[]
        for i,tail in enumerate(top):
            u=i/8-.5
            e=base.smooth(t/.63)
            turn=.91*t-.83*t*t+.075*sin(22*t)
            flap=Vector(tail)+shift
            flap.x-=.0012*u*e
            flap.y+=e*(width*u*turn+.00135*sin(10*t-4*u)+.00058*sin(24*t+6*u))
            flap.z+=e*(width*.48*u-.0022*cos(3.8*u))
            flap.z+=base.smooth((t-.86)/.14)*.00033*cos(35*u)
            row.append(tuple(flap))
            uv.append((width*i/8,length))
        rows.append(row)
    # A hollow snap in the free end. Follow the displacement of the
    # woven tab at the eye, clear of the main wire run behind it.
    j=len(rows)-8
    xaxis=Vector(rows[j][7])-Vector(rows[j][1])
    down=Vector(rows[j+1][4])-Vector(rows[j-1][4])
    normal=xaxis.cross(down).normalized()
    if normal.y<0:normal.negate()
    root=k.empty('Tape release',parent=p)
    for dt,amount in TAB_KEYS:
        root.location=TAB_SWING*(((28-7)/28)**2*amount)
        root.keyframe_insert(data_path='location',frame=base.FULL+dt)
    rot=normal.to_track_quat('Z','Y')
    pt=Vector(rows[j][4])
    for z,r,h,material in ((.0001,.0061,.0029,'jacket'),(.0014,.0047,.0026,'tin'),
                           (.00274,.0030,.0004,'ink'),(.00292,.00162,.00043,'oxidized')):
        k.cyl('Release snap',pt+normal*z,r,h,m[material],root,rot,20,.00047 if h>.001 else 0)
    # A pressed double seam, no readable marks on the fabric.
    for n in (2,4):
        row=rows[-n]
        rib=k.tube('Turned hem',[(x,y+.00026,z) for x,y,z in row],.00056,m['jacket'],p,res=0)
        bend_tail(rib,[((29-n)/28)**2]*9,TAB_SWING,TAB_KEYS)
    tip=k.tube('Woven end',rows[-1],.00084,m['jacket'],p,res=0)
    bend_tail(tip,[1.]*9,TAB_SWING,TAB_KEYS)

def webbing(k,p,m,num,idx):
    """A small doubled tab, snapped to a folded landing. The tape curves
    over the conductors and its corners kick out slightly near the button.
    """
    route=ROUTES[num]
    x,y,z=route[idx]
    left=idx==3
    s=1 if x>0 else -1
    o=Vector((x,y,z))
    tilt=(.16 if left else -.12) * (1 if num!=2 else -1)
    mid=idx/(len(route)-1)
    T,V,W=axes(route,mid)
    if T.x<0:T.negate();W.negate()
    outside=(.0092 if num==0 else .0095)
    # section in the plane of the tab, offsets from centre of bundle
    if num==0:
        yy=-1.93-y
        foot=Vector((x+.030*tilt,-1.9288,z+.030))
        section=[(yy+.002,.041),(yy+.002,.028),(yy+.003,.020),(yy+.005,.012)]
    else:
        anchor,axis=pad_contact(s,x,y)
        dz=anchor.z-z
        foot=o+Vector(((dz-.014)*tilt,.0007,dz-.015))
        k.box('Tab anchor',(x+(dz-.013)*tilt,y-.007,z+dz*.5+.016),
              (.024,.011,max(.022,dz-.015)),m['grey'],p,(0,tilt,0),.0025)
        k.box('Anchor foot',anchor+Vector((0,0,-.0014)),(.039,.031,.007),m['welt'],p,bevel=.003)
        section=[(.001,dz-.003),(.001,dz-.014),(-.001,dz-.023),(-.004,.014)]
    section.extend([(-.0092,.004),(-.0077,-.0055),(-.003,-.0093),(.003,-.0097),
                    (.0081,-.0057),(outside,.0003),(.0090,.0077)])
    if num==0:
        section.extend([(.007,.016),(yy+.008,.025),(yy+.0051,.030),(yy+.0059,.040)])
    else:
        section.extend([(.009,.014),(.0057,.024),(.0038,dz-.021),(.0037,dz-.014),(.006,dz-.004)])
    rows=[];uv=[]
    width=(.0204 if left else .0231)
    samples=(len(section)-1)*3
    l=0.
    for j in range(samples+1):
        v=j/samples
        a,b,c=curve([(y0,z0,0) for y0,z0 in section],v)
        if j:l+=hypot(a-prev_a,b-prev_b)
        prev_a,prev_b=a,b
        row=[]
        for i in range(9):
            u=i/8-.5
            dx=width*u+tilt*b+.00123*sin(v*6.4)
            dy=a+.00116*sin(12*u+7*v-.53)*sin(v*pi)**2+.00071*cos(25*v+u*4)
            dz=b+.00084*sin(14*v+2*u)+.00074*u
            if v>.955:dz+=.0025*cos(u*3.8)
            # At the bend the tape follows the wire axis. Ease it
            # back into the square landing beside the snap. Keep a
            # small compression allowance inside the two turned edges.
            fit=base.smooth((.023-b)/.013)
            if fit>0:
                r=hypot(dy,dz)
                radius=.00845+(.00063 if num==2 and left else 0.)+max(0.,r-.0090)*.76+.00029*sin(17*v+u)
                radius+=.00059*abs(u*2)**4
                # Seat the bight against the insulation. The three runs
                # have different lays, so each pair takes up a little
                # differently on the underside. Leave the shoulders open.
                pinch=((.00110,.00115),(.00116,.00121),(.00082,.00064))
                radius-=pinch[num][0 if left else 1]*base.smooth((.0019-dz)/.0070)
                aligned=dx*T + (dy*V+dz*W)*(radius/max(.001,r))
                plain=Vector((dx,dy,dz))
                dx,dy,dz=plain.lerp(aligned,fit)
            row.append((x+dx,y+dy,z+dz))
            uv.append((width*i/8,l))
        rows.append(row)
    loose=(num==0 and idx==7)
    if loose:tab_return(k,p,m,rows,uv,width)
    tab=surface(k,p,'Cloth retaining tab',rows,m['twill'],False,True,.00125,uv)
    if loose:
        weights=[0.]*(samples+1)+[(j/28)**2 for j in range(1,29)]
        bend_tail(tab,[w for w in weights for i in range(9)],TAB_SWING,TAB_KEYS)
    for i in (0,8):
        cord=k.tube('Web selvage',[r[i] for r in rows],.00071,m['lace'],p,res=0)
        if loose:bend_tail(cord,weights,TAB_SWING,TAB_KEYS)
    if num==1 and left:
        # The visible side is the outside of the solidified web.
        # A doubled return peeks out from under the CDR press stud.
        def facing(j,i,extra):
            across=Vector(rows[j][min(8,i+1)])-Vector(rows[j][max(0,i-1)])
            rise=Vector(rows[j+1][i])-Vector(rows[j-1][i])
            return Vector(rows[j][i])+rise.cross(across).normalized()*(.00125+extra)
        keeper=[[facing(j,i,.00019+.00024*cos((i-4)*.82)) for i in range(9)]
                for j in range(samples-8,samples-4)]
        surface(k,p,'Web fold',keeper,m['jacket'],False,True,.00079)
        for j in (samples-8,samples-6):
            k.tube('Web tack',[facing(j,i,.00104+.00013*sin(i*5.74))
                   for i in range(9)],.00051,m['twill'],p,res=0)
    k.cyl('Snap seat',foot+Vector((0,.0012,0)),.0051,.0076,m['oxidized'],p,FRONT,20,.0005)
    k.cyl('Snap button',foot+Vector((0,.0051,0)),.00575,.0025,m['tin'],p,FRONT,24,.001)
    k.cyl('Snap dimple',foot+Vector((0,.00639,0)),.0012,.00018,m['duct'],p,FRONT,12)

def lacing(k,p,m):
    assert len(ROUTES)==BUNDLES and sum(map(len,KEEPS))==TABS
    for j,route in enumerate(ROUTES):
        bundle(k,p,m,j,route)
        for idx in KEEPS[j]:
            webbing(k,p,m,j,idx)
    tape(k,p,m)

def cutaway(p):
    """Use the reverse of the exterior cutaway for the interior pressure insert.

    On the S1 side ASCENT owns the opaque outer hatch, underside and cheeks.
    Visibility keys only, switched between the two shutters.
    Apertures here are always open. WINDOW stays independent.
    """
    obs=[o for o in p.children_recursive if o.type in ('MESH','CURVE')]
    master=obs[0]
    for frame,state in ((base.START['S2']-1,True),(base.START['S2']-.5,False)):
        master.hide_render=state
        master.keyframe_insert(data_path='hide_render',frame=frame)
    act=master.animation_data.action
    act.name='LINER_Exterior cutaway'
    for fc in act.fcurves:
        for pt in fc.keyframe_points:pt.interpolation='CONSTANT'
    for o in obs[1:]:
        # Keep actions independent for the motion pass.
        anim=o.animation_data_create()
        anim.action=act.copy()
        anim.action_slot=anim.action.slots[0]

def build():
    with base.package('LINER') as col:
        p=base.seed('LINER')
        # Drop orphan slots for shared indicators that belong to other cuts.
        for mat in tuple(bpy.data.materials):
            if mat.name.startswith(DATUM) and not mat.users:
                bpy.data.materials.remove(mat)
        k=shared._Kit('LINER_Fit')
        k.collection=col
        m=materials(k)
        for build_part in (pressure_wall, floor, returns, breaker_banks,
                           armrests, hatch, lower_returns, wing_loom, hatch_finish, housings,
                           pads, hand_marks, keepers, binding_shoe, lacing):
            build_part(k,p,m)
        for o in p.children_recursive:
            if o.name.split('.')[1] in ('Keeper stud','Hinge rivet','Bus stud','Hatch stud'):
                for b in o.modifiers:
                    if b.type=='BEVEL':b.segments=1
            # Keep the roll on hand-sized parts. Half-millimetre edge
            # breaks on the small nuts and sleeves need only one facet.
            for mod in o.modifiers:
                if mod.type=='BEVEL' and mod.width<=.00050:mod.segments=1
        cutaway(p)
