"""Four seconds • the engineer's work sheet, 001.
Page-local coordinates below are in mm. h=0 is the outer face, no separate
objects for pencil or print. The top and its return share one mesh.
region_log_print contains the column layout, numeral dies, handwriting,
pressure and map artwork. Look there to move the marks. Edit POSES here
to retime the draught, keeping the peak near frame 54 for the lift.
"""
from math import sin, cos, pi, radians
import numpy as np
import bpy
import base
import shared
import assets
import craft
import region_log_print as art

SEED=19730630
# Elevations of all layers are relative to the note. Distances here are mm.
# The extra vertices in these strips are for the turn, two old folds and
# cut edges. Keep a strip boundary at each limit of the contact patch.
W,H=base.LOG_W*1000,base.LOG_H*1000
TOP_GAUGE=.107
CLIP_AT=(58.,74.)
CHART_WH=art.CHART_WH
CARBON_WH=(214.83,153.)
COPY_WH=(218.4,154.65)
CHART_UNDERLEAVES=((-6.93,-6.48,4.05,.65),(-5.32,-6.95,3.55,.7))
RIVET_SEGMENTS=32
FLAKE_SIDES=8
FIBRE_SIDES=4
# Edge name, mm from the upper left, scattering radius, fibre count
FIBRES_AT=(('back',1.8,.82,7),('back',5.14,2.57,7),
           ('left',1.72,1.00,9),('left',8.91,2.77,5),('left',26.75,1.39,4),
           ('left',112.2,2.87,5),('left',145.3,1.8,8))
LIP_STEPS=10
RETURN_STEPS=31
SHEET_X_BANDS=((-101,19),(-63,70),(-35,20),(-24,58),(-23,1),(48,20),
               (52.5,5),(60.,22),(101,26),(W/2,10))
SHEET_Y_BANDS=((-69,14),(-41,19),(-30,39),(-24,5),(-12,9),(20,49),
               (33,18),(41,19),(58,16),(68,14),(H/2,24))
DESK=(base.DESK_Z-base.LOG_C.z)*1000
# Frame, turn in radians, unrolling width from corner, angle from page edge.
POSES=(
    (1,.381,22.6,40.3),(9,.308,22.4,40.),(15,.465,23.9,41.4),
    (20,.385,23.85,41.35),(24,.428,23.2,40.74),(29,.502,23.8,39.6),
    (33,.654,24.15,39.57),(36,.883,24.2,39.73),(39,1.313,22.8,39.32),
    (42,1.866,20.98,38.67),(44,2.158,20.73,37.57),(46,2.398,21.13,36.05),
    (48,2.681,23.26,34.37),(50,2.887,25.76,33.02),(52,3.108,28.11,32.19),
    (54,3.166,29.48,32.07),(56,3.077,27.54,33.31),(58,2.803,24.72,35.35),
    (60,2.378,22.21,37.74),(62,1.883,20.61,40.66),(64,1.32,20.52,42.14),
    (66,.718,21.,42.4),(68,.355,22.68,41.3),(70,.47,23.72,40.75),
    (72,.49,23.8,40.68),(77,.404,24.,41.))

# Centre of the low part of the little finger on the outer margin.
# Transfer the pressure to the same poses as the corner and loose fibres.
PAD_TRACK=((1,16.9),(9,9.8),(15,1.4),(20,-.38),(24,-6.53),
           (29,-17.1),(33,-19.5),(44,-20.2),(48,-19.93),(50,-19.47),
           (52,-18.37),(54,-16.8),(56,-14.7),(58,-12.3),(60,-10.))


def mesh(name,vs,fs,mat,uv=None,smooth=True):
    if any(min(face)<0 or max(face)>=len(vs) for face in fs):
        raise ValueError("Invalid vertex index in LOG_"+name)
    me=bpy.data.meshes.new('LOG_'+name)
    me.from_pydata((np.asarray(vs)*.001).tolist(),[],fs)
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype=bool))
    if uv is not None:
        layer=me.uv_layers.new(name="LOG_stock")
        indices=np.empty(len(me.loops),np.int32)
        me.loops.foreach_get('vertex_index',indices)
        layer.data.foreach_set('uv',np.asarray(uv,dtype='f')[indices].ravel())
    me.materials.append(mat)
    me.update()
    ob=bpy.data.objects.new(me.name,me)
    bpy.data.collections['LOG'].objects.link(ob)
    ob.location=base.sheet()
    ob.rotation_euler.z=base.LOG_A
    return ob


def box(name,pos,whd,material,bevel=0.,angle=0):
    vs=[(u*whd[0]/2,v*whd[1]/2,t*whd[2]/2) for t in (-1,1) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    faces=[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    ob=mesh(name,vs,faces,material,smooth=False)
    ob.location=base.sheet(*(c*.001 for c in pos))
    ob.rotation_euler.z+=radians(angle)
    if bevel:
        b=ob.modifiers.new('LOG_round','BEVEL')
        b.width=bevel*.001
        b.segments=3
        b.harden_normals=True
    return ob


def colour(name,col,rough,metal=0):
    m=bpy.data.materials.new('LOG_'+name)
    m.diffuse_color=(*col,1.)
    m.use_nodes=True
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    return m


def pulp():
    """Separate ID even if another region uses the same relief map."""
    im=bpy.data.images.get('LOG_Paper001 relief')
    if im is None:
        im=bpy.data.images.load(assets.path('acg_paper001','disp'),check_existing=False)
        im.name='LOG_Paper001 relief'
        im.colorspace_settings.name='Non-Color'
        im.pack()
    return im


def stock(name,ink=None,tint=(1,1,1),rich=False):
    """Ivory from the shared palette, with photographed cellulose tooth."""
    m=shared.finish('paper','LOG_'+name)
    p=craft.principled(m)
    nt=m.node_tree
    def node(kind,name,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.label=n.name='LOG_'+name
        n.location=x,y
        return n
    def connect(s,d):
        if isinstance(s,bpy.types.NodeSocket): nt.links.new(s,d)
        else: d.default_value=s
    def mix(name,f,a,b,x,y,op='MIX'):
        n=node('MixRGB',name,x,y)
        n.blend_type=op
        for i,v in enumerate((f,a,b)): connect(v,n.inputs[i])
        return n.outputs[0]
    def op(name,k,a,b,x,y):
        n=node('Math',name,x,y)
        n.operation=k
        connect(a,n.inputs[0])
        connect(b,n.inputs[1])
        return n.outputs[0]
    uv=node('TexCoord','Press bed',-1860,240).outputs['UV']
    col=tuple(a*b for a,b in zip(m.diffuse_color,tint))+(1,)
    if ink is not None:
        pic=node('TexImage','Form',-1590,250)
        pic.image=ink
        pic.extension='CLIP'
        connect(uv,pic.inputs['Vector'])
        sep=node('SeparateColor','Plates',-1250,245)
        connect(pic.outputs[0],sep.inputs[0])
        rules,type_m,lead=sep.outputs[:3]
        col=mix('Ruling',rules,col,(.082,.207,.268,1.),-1020,750)
        col=mix('Ribbon',type_m,col,(.036,.049,.134,1.) if rich else (.078,.085,.147,1),-800,640)
        col=mix('Carbon',lead,col,(.044,.055,.074,1.) if rich else (.298,.174,.111,1),-590,540)
    if rich:
        fibre=node('TexImage','Pulp',-1330,-415)
        fibre.image=pulp()
        fibre.interpolation='Cubic'
        # Use the uninterrupted part of the tooth. Keep the dark cut on
        # the source relief outside the sheet, and avoid repeats entirely.
        size=node('VectorMath','Grain scale',-1560,-350)
        size.operation='MULTIPLY_ADD'
        connect(uv,size.inputs[0])
        size.inputs[1].default_value=(.906,.962,1.)
        size.inputs[2].default_value=(.014,.017,0)
        connect(size.outputs[0],fibre.inputs[0])
        tooth=fibre.outputs[0]
        wear=node('TexImage','Handling',-1570,-811)
        wear.image=art.wear_plate()
        wear.extension='EXTEND'
        connect(uv,wear.inputs[0])
        faults=node('SeparateColor','Scuffs and creases',-1220,-813)
        connect(wear.outputs[0],faults.inputs[0])
        scuff,burnish,bruise=faults.outputs[:3]
        low=op('Sizing','MULTIPLY',tooth,.489,-984,385)
        fc=op('Opacity','ADD',low,.751,-756,374)
        col=mix('Fibre shade',1.,col,fc,-321,580,'MULTIPLY')
        col=mix('Discolouration',scuff,col,(.465,.396,.322,1),-87,580,'MULTIPLY')
        bump=node('Bump','Paper texture',-302,-595)
        bump.inputs['Strength'].default_value=.651
        bump.inputs['Distance'].default_value=.000075
        height=op('Paper pressure','ADD',tooth,bruise,-864,-627)
        rough=op('Sizing gloss','ADD',low,.448,-652,73)
        flake=op('Graphite sheen','MULTIPLY',lead,.21,-330,360)
        connect(flake,p.inputs['Metallic'])
        wax=op('Pencil wax','MULTIPLY',lead,.344,-975,-28)
        fingers=op('Hand oil','MULTIPLY',burnish,.41,-915,-262)
        gloss=op('Shine','MAXIMUM',wax,fingers,-669,-159)
        rough=op('Burnish','SUBTRACT',rough,gloss,-391,23)
        type_h=op('Key strikes','MULTIPLY',type_m,.157,-923,-429)
        press=op('Ink and graphite','ADD',wax,type_h,-706,-374)
        height=op('Pressure','SUBTRACT',height,press,-585,-644)
        connect(height,bump.inputs['Height'])
        connect(bump.outputs['Normal'],p.inputs['Normal'])
        connect(rough,p.inputs['Roughness'])
        trans=node('BsdfTranslucent','Thin bond',410,480)
        thin=node('MixShader','Through paper',655,350)
        connect(col,trans.inputs['Color'])
        connect(bump.outputs['Normal'],trans.inputs['Normal'])
        worn=node('Attribute','Thinner at the fold',182,726)
        worn.attribute_name='LOG_Sizing'
        connect(worn.outputs['Fac'],thin.inputs[0])
        connect(p.outputs[0],thin.inputs[1])
        connect(trans.outputs[0],thin.inputs[2])
        # Approximate forward scatter at low bounce limits. Let the thinned
        # edges pass a little warm light onto the paper beneath them.
        ray=node('LightPath','Through bent corner',420,-170)
        pass_light=op('Forward scatter','SUBTRACT',worn.outputs['Fac'],.12,450,-380)
        pass_light.node.use_clamp=True
        pass_light=op('Loose pulp','MULTIPLY',pass_light,.92,692,-360)
        shadow=op('Corner shadow','MULTIPLY',pass_light,ray.outputs['Is Shadow Ray'],900,-150)
        through=node('BsdfTransparent','Honey stock',904,84)
        through.inputs[0].default_value=(.831,.682,.462,1.)
        blend=node('MixShader','Transmitted light',1164,345)
        connect(shadow,blend.inputs[0])
        connect(thin.outputs[0],blend.inputs[1])
        connect(through.outputs[0],blend.inputs[2])
        out=nt.nodes['Material Output']
        out.location=(1412,350)
        connect(blend.outputs[0],out.inputs['Surface'])
        p.location=(148,240)
    connect(col,p.inputs['Base Color'])
    p.inputs['Specular IOR Level'].default_value=.274
    return m


def grid(xs,ys):
    x,y=np.meshgrid(xs,ys)
    return x.ravel(),y.ravel(),quads(len(xs),len(ys))


def quads(nx,ny):
    i=np.arange(nx*ny,dtype=int).reshape(ny,nx)[:-1,:-1].ravel()
    return np.stack((i,i+1,i+nx+1,i+nx),axis=1).tolist()


def skin(ob,gauge):
    s=ob.modifiers.new('LOG_stock thickness','SOLIDIFY')
    s.thickness=gauge*.001
    s.offset=-1.
    s.use_quality_normals=True


def ease(x):
    v=np.clip(x,0,1)
    return v*v*(3-2*v)


def strips(start,*ends):
    out=[start]
    for stop,n in ends:
        out.extend(np.linspace(out[-1],stop,n+1)[1:])
    return np.array(out)


def distort_edge(x,y):
    """Nicks from taking the log out of a folder. Keep the centre registered."""
    X,Y=x.copy(),y.copy()
    a=x+W/2
    b=H/2-y
    c=y+H/2
    # Rounding only on the very last millimetre. The upper corner is furred.
    X+=np.exp(-a*.37)*(.37*np.exp(-((c-34.6)/1.79)**2)-.12*np.exp(-((c-37.9)/4.2)**2)
                         +.19*np.exp(-((b-27.3)/1.31)**2))
    X+=np.exp(-a*.78)*(.04*np.sin(y*5)+.026*np.sin(y*7.7)+.048*np.cos(y*3.1)
        +.037*np.exp(-b*1.83)+.18*np.exp(-(b-2.06)**2*4)+.52*np.exp(-c*.83))
    Y-=np.exp(-b*.88)*(.04*np.sin(x*4.3)+.07*np.sin(x*1.76)+.016*np.exp(-a*1.54))
    # These corrections have one shared falloff so the parameterisation
    # stays monotone around the damaged point even at maximum flex.
    q=np.exp(-.415*(a+b))
    X+=.84*q
    Y-=.539*q
    X-=np.exp((x-W/2)*.9)*(.04*np.sin(y*3.66)+.12*np.exp(-b*3.2))
    # Six small bites in the exposed knife cut. Fibres tear along one
    # side and fold in towards the sheet, leaving a shallow scallop.
    for at,depth,width,lean in ((-39.12,.78,1.37,.68),(-20.9,.62,1.36,-.69),
            (11.3,.41,1.43,.26),(15.7,.79,1.62,-.53),(36.78,.69,2.06,.42),
            (60.49,.58,1.48,-.38)):
        d=y-at
        X+=depth*np.maximum(0.,1-abs(d)/(width*(1+.57*np.sign(d)*lean)))**1.24*np.exp(-.47*a)
    Y-=np.exp(-.55*b)*(.613*np.exp(-((x+55.2)/1.23)**2)+.447*np.exp(-((x-23.4)/1.56)**2))
    return X,Y


def buckle(x,y):
    """Rest shape, including compressed old folds. The rectangular land under
    the writing hand is level, even when the dog-ear moves."""
    edge=ease(np.maximum.reduce(((-23-x)/5,(x-48)/11,(-24-y)/9,(y-68)/5)))
    z=.067+.054*np.sin(x*.128+y*.078)+.027*np.cos(x*.062-y*.094)
    d=art.gutter(x,y)
    # A hand-set fold has different shoulders on each side of its channel.
    split=.55+.23*np.sin(.084*y+.72)+.12*np.cos(.173*y)+.084*np.sin(.61*y+.7)
    right=.56+.28*np.cos(.314*y)+.12*np.sin(.744*y)
    # The table was folded in a flight folder, then thumbed mostly flat.
    # The crushed channel stays closed along parts of its length. Where
    # it has sprung open the two sides have quite different slopes.
    thumb=.64*np.exp(-((y-22)/7.74)**2)+.76*np.exp(-((y+8.7)/8.63)**2)
    stress=.84-thumb-.38*np.exp(-((y-52.)/6.7)**2)
    stress*=.93+.174*np.sin(.291*y+.73)+.097*np.cos(.59*y+1.64)
    shoulder=.62+.33*np.sin(y*.36+.14)+.07*np.sin(y*1.27+.33)
    mouth=.316+.11*np.sin(.32*y)+.062*np.sin(.65*y-.84)
    z+=stress*(.29+split)*(.56*np.exp(-abs(d-right)*.518)
            +shoulder*.44*np.exp(-abs(d+.54)*.68)-.403*np.exp(-((d+.035)/mouth)**2))
    # The same fold was pinched twice with a small offset.
    z+=.235*np.exp(-((d+.7+.22*np.cos(y*.142))/.24)**2-((y-4.7)/8.1)**2)
    z+=.194*np.exp(-((d-1.28-.08*y)/.45)**2-((y-12.1)/5.6)**2)
    # Tension eases off the fold in short oblique flutes. Increase
    # in height at the junction, where it was pressed four layers thick.
    for y0,slope,amplitude,run in ((-56,1.34,.16,5.3),(-41,-.73,.25,6),
            (-35.8,.64,.235,7),(-32.3,-1.27,.173,6.5),(-5,.8,.096,3.8),
            (3.1,-1.36,.123,4.43),(6.8,-.71,.081,6.1),(22.3,.53,.07,4.7),
            (49.8,1.75,.16,5.),(57.1,-.8,.123,7.2),(67,-1.02,.146,5.6)):
        z+=amplitude*np.exp(-((y-y0-slope*d)/1.24)**2-(d/run)**2)
    # Little diagonal ridges fan out over the valleys between pinches.
    # Converge near the grit and at the intersection of the old folds.
    for y0,slope,bend,peak,span,width,side in (
            (29.,.62,-.067,.139,4.04,.82,-1),(25.,1.46,.178,.156,4.16,.52,1),
            (14.3,-.84,.102,.222,5.57,.76,-1),(12.1,-.43,-.23,.193,4.11,.48,1),
            (10.8,.75,.16,.246,6.75,.8,1),(6.1,-1.37,.18,.22,5.52,.74,1),
            (5.8,.8,.08,.161,4.35,.71,-1),(3.91,-.53,-.21,.175,4.4,.65,-1),
            (-6.8,-.42,.131,.187,4.35,.88,1),(-17.8,1.83,.12,.205,3.68,.69,-1),
            (-38.15,.78,-.033,.341,9.31,.64,-1),(-36.19,-.65,.078,.416,6.62,.63,1)):
        d1=(y-y0-slope*d-bend*d*d)/(width+.041*abs(d))
        z+=peak*.81*ease((d*side+.37)/1.49)*np.exp(-d1*d1-(d/span)**2)
    d=art.crossfold(x,y)
    stress=(.74+.23*np.cos(x*.074-1)+.16*np.sin(x*.34))
    stress*=1.-.63*np.exp(-((x-83.1)/8.4)**2)-.32*np.exp(-((x-98.9)/2.92)**2)
    mouth=.536+.065*np.sin(.139*x-.84)+.083*np.sin(.331*x+1.59)
    z+=stress*(.614*np.exp(-abs(d)*.259)-.403*np.exp(-(d/mouth)**2))
    # Shallow diagonal darts where the folded thickness was pressed
    # against the edge of the board.
    for tip,tilt,run,high in ((74.21,.72,4.7,.186),(76.31,-.85,4.1,.09),
            (95.82,-.67,6.2,.186),(96.37,.86,5.1,.122),(102.1,.29,4.,.236)):
        u=x-tip
        z+=high*np.exp(-((d-u*tilt-.037*u*u)/.814)**2-(u/run)**2)
    # An old turned-back edge at the working hand has been ironed flat
    # under the little finger. A different, shallower curl comes off the
    # left edge where the original was bent to go through the platen.
    d=art.return_fold(x,y)
    free=.72*ease((-y-12)/18)+.35*ease((y-26)/18)
    free*=1.-.69*np.exp(-((y+51.46)/5.26)**2)
    pinch=.48+.19*np.cos(y*.21)+.115*np.sin(y*.4)+.075*np.sin(y*1.164)
    pinch+=.23*np.exp(-((y+32.67)/3.68)**2)
    w=.376+.13*np.cos(y*.35+.27)
    z+=free*pinch*(.72*np.exp(-abs(d)*.377)-.511*np.exp(-((d+.154)/w)**2)
            +.13*np.exp(-((d-.86)/.88)**2))
    for spot,tilt,size in ((-54.,.55,.137),(-33.,-1.28,.167),(-32.46,1.48,.186),
            (-30.6,.31,.135),(-25.1,-.39,.056)):
        z+=size*np.exp(-((y-spot-tilt*d)/1.21)**2-(d/4.91)**2)
    d=art.platen(x,y)
    free=ease((-x-38)/35)
    z+=free*(.451+.23*np.cos(x*.16)+.094*np.sin(x*.44))*(
            .96*np.exp(-abs(d)*.32)-.591*np.exp(-((d-.07)/.51)**2))
    # Shallow flute at the cut edge and two crumpled corners.
    z+=np.exp(-(x+105)**2/46)*(.34+.29*np.sin(.113*y)+.109*np.cos(.381*y))*(1-.72*ease((y-32)/25))
    z+=np.exp(-(x-105)**2/55)*(.34+.27*np.cos(.17*y+1))
    z+=np.exp(-((y-74)/4.7)**2)*(.178+.14*np.sin(x*.156)+.034*np.cos(x*.61))*(1-.66*ease((-x-62)/25))
    a=x+105
    b=74-y
    c=y+74
    d=art.turnfold(x,y)
    z+=.18*np.exp(-(d*.71)**2)
    # The cut was caught in the file. A narrow part of the tip is
    # still bent and one edge puckers away from that diagonal.
    z+=.54*np.exp(-(.74*a+b)/5.7)*np.exp(-((.62*a+b-4.4)/.93)**2)
    z+=.22*np.exp(-(.41*a+b)/5.7)*np.exp(-((.95*a-.78*b+1.18)/.78)**2)
    z+=np.exp(-.055*(a*a+b*b))*(.091*np.sin(a*1.72-b)+.115*np.sin(.64*a+b*1.43))
    # Flattened spur of the diagonal crease running into the turned point.
    z+=.24*np.exp(-((a+.72*b-9.83-.04*b*b)/.82)**2-((b-3.13)/4.65)**2)
    z+=.53*np.exp(-((a+.75*c-8)/1.34)**2)*np.exp(-.038*c)
    z+=np.exp(-.022*(a*a+c*c))*(.5+.31*np.sin(.93*a+.7*c)+.12*np.sin(2.3*c-a))
    z+=.355*np.exp(-((y+74)/5.8)**2)*(.86+.29*np.cos(x*.076)+.19*np.cos(x*.133))
    # Waves between pressed points at the free edge. The thumb holds the
    # paper down at about -15 on the left. A little free span remains at
    # either side of the earlier fold.
    side=np.exp(-((x+105)/13.5)**2)
    f=art.crossfold(x,y)
    z+=side*(1.02*np.exp(-((f+4.6)/7.3)**2)+.63*np.exp(-((f-4.9)/5.7)**2))
    z+=side*.47*np.exp(-((y-14.7+.55*(x+105))/5.9)**2)
    # The exposed edge has caught on a folder twice, and its thin
    # unsupported area has sprung back between the pressure points.
    for at,tilt,high,wide,run in (
        (-39.3,.14,.845,1.91,11.8),(-37.,.22,.49,.83,5.21),
        (-21.25,-.61,.42,1.46,5.5),(11.4,.53,.29,.83,6.1),
        (15.66,.91,.62,1.24,9.67),(36.2,-.31,.44,1.72,7.9),(60.2,.46,.37,.79,3.9)):
        u=y-at-a*tilt+.014*a*a
        z+=high*np.exp(-(u/(wide+.05*a))**2-(a/run)**2)
    z+=side*(.95*np.exp(-((y+6.32)/8.65)**2)+.77*np.exp(-((y-28.4)/7.8)**2))
    z+=.71*np.exp(-((x+93)/18)**2-((y+61.84-.39*(x+104))/3.64)**2)
    z+=.23*np.exp(-((x+74)/13.6)**2-((y+47+.71*(x+78))/2.2)**2)
    z+=.54*np.exp(-((y+74)/8.7)**2)*(.7+.32*np.sin(x*.098+.67)
                  +.29*np.sin(x*.191)+.17*np.cos(x*.223+.98))
    z+=.28*np.exp(-((y+74)/4.3)**2-((x+32)/9.6)**2)
    z*=1.-.48*np.exp(-((x+95)/7.8)**2-((y+13.)/9.5)**2)
    # Several parts of the edge were pressed tightly, then sprang back
    # in between the fingertip marks. Preserve the crumple by the gutter.
    press=sum(q*np.exp(-((x-x0)/w)**2) for x0,w,q in
              ((-76.,9.,.62),(-46.,6.4,.57),(-10.5,8.2,.81),(19.,10.1,.67),
               (34.,5.8,.53),(66.1,10.6,.76),(96.,7.4,.57)))
    z*=1.-press*np.exp(-((y+74)/5.96)**2)
    # Spring grip sits on top of the stack near the back edge.
    z*=1-ease((x-32)/8)*ease((76-x)/8)*ease((y-54)/8)
    return edge*np.maximum(z,.0)


def turn_fan(theta,span):
    """Roll a sector around successive radii. In the basis of the crease,
    its in-plane perpendicular and the sheet normal, advance half an angular
    step either side of each small fold. Radii keep their lengths and so do
    the arcs between them, even when one side curls much tighter."""
    spoke,tangent,normal=np.eye(3)
    axes=np.empty((len(theta),2,3))
    axes[0]=spoke,normal
    a=span/(2*(len(theta)-1))
    c,s=cos(a),sin(a)
    for i,b in enumerate(np.diff(theta),1):
        spoke,tangent=c*spoke+s*tangent,c*tangent-s*spoke
        tangent,normal=cos(b)*tangent+sin(b)*normal,cos(b)*normal-sin(b)*tangent
        spoke,tangent=c*spoke+s*tangent,c*tangent-s*spoke
        axes[i]=spoke,normal
    return axes


def peel(x,y,h,pose,fibres=False):
    """Integrate the corner's tangent field in material distance. The moving
    surface keeps its arc length and the diagonal propagates across the sheet."""
    f,angle,depth,tilt=pose
    ex,ey=-cos(radians(tilt)),sin(radians(tilt))
    d=np.clip(depth+(x-1000*base.CURL[0])*ex+(y-1000*base.CURL[1])*ey,0,depth)
    # Cut fibres stick out below the front face as well as above it.
    # Only the turned-under leaf stays flat as the corner rises.
    front=(h>=0) | fibres
    d[~front]=0.0
    # A second, much lower ripple runs down the free edge. It follows
    # the loose point by a few frames. The turned-under leaf stays down.
    a=x+W/2
    t=f-54.7
    loose=ease((19-a)/18)*ease((y+14)/20)*front
    wave=np.exp(-((y-27+1.56*t+.38*a)/13.)**2-(t/10.4)**2)
    residual=np.exp(-((y-48-.12*a)/10.)**2-((f-16.8)/7.2)**2)
    h=h+loose*(1.29*wave+.41*residual)
    # The hem of the sheet compresses as the grip travels down the
    # right column. Spring back just after the shadow has separated.
    # Neither the contact patch beneath the lead nor the return moves.
    pad_y=np.interp(f,*zip(*PAD_TRACK))
    dy=y-pad_y+.143*(x-86.)
    side=ease((x-63.)/12.)*(h>=0)
    load=side*ease((20.-abs(dy))/10.)*(1-ease((f-57.)/5.))
    h-=np.maximum(0.,h-.024)*load
    h+=.28*side*np.exp(-((x-105.)/11.3)**2-((y+11.2)/14.3)**2-((f-62.)/2.11)**2)
    s=np.linspace(0,1,201)
    # The old diagonal straightens first. As the corner rolls back on it,
    # the outer few millimetres keep their own shallow bend. The lamp runs
    # along the reverse of this lip before the paper relaxes.
    rest=.74*s**2.36+.16*ease(s*5.-.92)+.10*s
    bent=.622*s+.403*ease(s*1.61-.33)-.025*ease(s*6.2-4.8)
    theta=angle*(rest+.889*ease((angle-.6)/2.3)*(bent-rest))
    # The long cut trails the short one. As the draught passes, the
    # tighter bend travels through the tip and unwinds from the back.
    radius=227.-131.*np.exp(-((f-46.)/6.9)**2)-131.*np.exp(-((f-58.)/5.2)**2)
    tx,ty=-ey,ex
    turn=d>0
    u=radius+(x[turn]-1000*base.CURL[0])*tx+(y[turn]-1000*base.CURL[1])*ty
    v=d[turn]
    span=np.arctan2(depth,radius)
    phi=np.arctan2(v,u)
    axes=turn_fan(theta,span)
    length=np.hypot(u,v)
    def coord(i):
        return (length*np.interp(phi,s*span,axes[:,0,i])+
                h[turn]*np.interp(phi,s*span,axes[:,1,i]))
    along,across=coord(0)-u,coord(1)-v
    result=np.column_stack((x,y,h))
    result[turn,0]+=tx*along+ex*across
    result[turn,1]+=ty*along+ey*across
    result[turn,2]=coord(2)
    return result


def folded_edge(x,y,h,nx):
    """Continue from the front lip through a semicircle to the underside,
    then shear the returning half of the same sheet a little off square."""
    low=-.33+.022*np.sin(.07*x[:nx])
    r=(h[:nx]-low)*.5
    # Ease the turned edge back in a few short buckles, where the
    # pressure of the old crossways fold tilted the return.
    u=x[:nx]
    setback=.085+.043*np.sin(.171*u)+.026*np.cos(u*.38)+.016*np.cos(.654*u)
    setback+=.48*np.exp(-((u+31.68)/3.1)**2)+.188*np.exp(-((u-26.65)/7.3)**2)
    cy=-H/2+r+setback
    y+=(np.tile(cy,len(x)//nx)-y[:nx].mean())*ease((-68-y)/4.8)
    # Keep the last row exactly tangent to the lip.
    y[:nx]=cy
    alpha=np.linspace(pi,0,LIP_STEPS+1)[:-1,None]
    sy=cy-r*np.sin(alpha)
    sz=h[:nx]-r*(1.-np.cos(alpha))
    sx=np.broadcast_to(x[:nx],sy.shape)
    # Resolve the exposed end of the return where it was pinched
    # along with the upper corner. Its cut runs just outside that one.
    t=strips(1.,(.98,6),(.915,6),(0.,RETURN_STEPS-12))[:-1,None]
    lx=x[:nx]-1.48*t+.07*t*np.sin(38*t)
    ly=cy+(74.45-cy-.009*x[:nx])*t
    lz=low+.027*np.sin(t*17.4+x[:nx]*.085)*ease(t*5.)
    # The return corner got pushed back when the clip was fitted.
    hit=np.exp(-.435*(lx+106.6)-.375*(75.47-ly))
    lx+=1.46*hit
    ly-=1.19*hit
    lz+=.151*hit
    lz+=np.exp(-((lx+106.6)/2.63)**2)*(.076+.063*np.sin(.19*ly)+.048*np.cos(.42*ly))*t
    nick=(lx+106.6)+.82*(75.47-ly)-8.21+.35*np.sin(.56*ly)
    bend=np.exp(-((ly-69.)/6.1)**2)
    lz+=bend*(.145*np.exp(-((nick+.72)/.96)**2)-.037*np.exp(-(nick/.63)**2))
    lz=np.minimum(lz,-.046)
    X=np.concatenate((lx,sx),axis=0).ravel()
    Y=np.concatenate((ly,sy),axis=0).ravel()
    Z=np.concatenate((lz,sz),axis=0).ravel()
    return np.r_[X,x],np.r_[Y,y],np.r_[Z,h],len(X)


def animate_corner(ob,x,y,h,shared_motion=None):
    """Cubic interpolation with *shared* velocities at the knots, so a
    shape reaching 100% does not make the page pause at each sample."""
    ob.shape_key_add(name='LOG_rest')
    keys=ob.data.shape_keys
    keys.name='LOG_Draught'
    times=[q[0] for q in POSES]
    for i,pose in enumerate(POSES[1:],1):
        k=ob.shape_key_add(name='LOG_roll %03d'%pose[0],from_mix=False)
        k.slider_min=-1.
        posed=peel(x,y,h,pose,fibres=shared_motion is not None)
        k.data.foreach_set('co',np.asarray(posed*.001,dtype='f').ravel())
        if shared_motion: continue
        span=range(max(0,i-2),min(i+3,len(times)))
        for j in span:
            k.value=float(j==i)
            k.keyframe_insert('value',frame=times[j])
        fc=keys.animation_data.action.fcurves.find(k.path_from_id("value"))
        for j,pt in zip(span,fc.keyframe_points):
            a,b,c=times[max(0,j-1)],times[j],times[min(len(times)-1,j+1)]
            v=(float(i==j+1)-float(i==j-1))/(c-a) if a<b<c else 0.
            pt.interpolation='BEZIER'
            pt.handle_left_type=pt.handle_right_type='FREE'
            pt.handle_left=(b-(b-a)/3,pt.co.y-v*(b-a)/3)
            pt.handle_right=(b+(c-b)/3,pt.co.y+v*(c-b)/3)
        fc.update()
    if shared_motion:
        # One action for the two objects keeps the edge attached on a retime.
        data=keys.animation_data_create()
        data.action=shared_motion.action
        data.action_slot=shared_motion.action_slot
    else:
        keys.animation_data.action.name='LOG_Release'
    return keys.animation_data


def edge_fibres(x,y,h,nx,motion):
    """Small splinters of exposed stock on the two bruised extremities.
    Each begins a fraction of a millimetre inside the actual cut line.
    Bend these in page space with exactly the same poses as the sheet.
    """
    rng=np.random.default_rng(SEED+304)
    co,fs=[],[]
    used=np.empty((0,3))
    for side,dist,run,count in FIBRES_AT:
        # Parameter on the sampled edge, measured from the top left.
        sl=slice(-nx,None) if side=='back' else slice(None,None,nx)
        station=x[sl]+W*.5 if side=='back' else H*.5-y[sl]
        a=np.array([x[sl],y[sl],h[sl]])
        if side=='left':
            station=station[::-1]
            a=a[:,::-1]
        d=np.array((0.,1.,0.)) if side=='back' else np.array((-1.,0.,0.))
        tang=np.array([d[1],-d[0],0.])
        for j in range(count):
            at=dist+run*rng.uniform(-1.,1.)
            anchor=np.array([np.interp(at,station,v) for v in a])
            # Layers of the cut split in the first few tenths of a mm.
            depth=rng.uniform(.012,.066)
            root=anchor-np.array((0.,0.,depth))
            c=len(co)
            length=rng.uniform(.13,.475) if j%5 else rng.uniform(.384,.7)
            angle=rng.uniform(-1.21,1.21)
            kink=rng.uniform(-.45,.46)
            lift=rng.uniform(-.024,.43)
            size=rng.uniform(.015,.03) if j%3 else rng.uniform(.024,.042)
            path=[]
            for f in (-.172,.04,.37,.75,1.):
                t=angle+kink*f
                pt=root+f*length*(cos(t)*d+sin(t)*tang)
                pt[2]+=lift*length*f*(.15+.85*f)
                path.append(pt)
            # Let tufts cluster, keeping a fibre width in between.
            test=np.linspace(path[:-1],path[1:],8).reshape(-1,3)
            if np.any(np.sum((used[:,None,:]-test[None,:,:])**2,axis=2)<.081**2):
                continue
            used=np.r_[used,test]
            for k,pt in enumerate(path):
                u=path[min(4,k+1)]-path[max(k-1,0)]
                u/=np.linalg.norm(u)
                b=np.array([-u[1],u[0],0])
                b/=np.linalg.norm(b)
                up=np.cross(u,b)
                rad=size*(1.,.94,.77,.45,.10)[k]
                for i in range(FIBRE_SIDES):
                    th=i*2*pi/FIBRE_SIDES+.23*k
                    co.append(pt+rad*(cos(th)*b+sin(th)*up*.52))
                    if k:
                        q=c+(k-1)*FIBRE_SIDES
                        r=q+i
                        s=q+(i+1)%FIBRE_SIDES
                        fs.append((r,s,s+FIBRE_SIDES,r+FIBRE_SIDES))
            fs.append(list(reversed(range(c,c+FIBRE_SIDES))))
            fs.append(list(range(len(co)-FIBRE_SIDES,len(co))))
    x,y,h=np.array(co).T
    m=colour('Bruised stock',(.856,.795,.677),.783)
    ob=mesh('Cut fibres',peel(x,y,h,POSES[0],fibres=True),fs,m)
    animate_corner(ob,x,y,h,motion)


def progress_sheet():
    xs=strips(-W/2,*SHEET_X_BANDS)
    ys=strips(-H/2+.4,*SHEET_Y_BANDS)
    x,y=distort_edge(*[u.ravel() for u in np.meshgrid(xs,ys)])
    h=buckle(x,y)
    x,y,h,n=folded_edge(x,y,h,len(xs))
    fs=quads(len(xs),len(x)//len(xs))
    uv=np.column_stack((x/W+.5,y/H+.5))
    mat=stock('Offsets',art.print_plate(),rich=True)
    ob=mesh('Progress • TU 10 50',peel(x,y,h,POSES[0]),fs,mat,uv)
    # More light through the bruised corner as its reverse meets the lamp.
    sizing=ob.data.attributes.new(name='LOG_Sizing',type='FLOAT',domain='POINT')
    falloff=.113+.31*ease((-art.turnfold(x,y)+12.9)/20.3)
    falloff+=.089*ease((-y-70.)/3.8)
    sizing.data.foreach_set('value',falloff.astype('f'))
    ob.data.materials.append(layer_finish(stock('Return',tint=(.89,.868,.84)),(W,H),transfer=True))
    # A little wax has printed off on the exposed back of the form.
    # It stays with that sheet when the dog-ear uncovers it.
    attr=ob.data.attributes.new(name='LOG_Wax',type='FLOAT',domain='POINT')
    wake=.276*np.exp(-((x+102.34+.375*(y-72.))/1.48)**2-((y-70.4)/5.68)**2)
    wake+=.146*np.exp(-((x+98.)/5.8)**2-((y-73.)/1.77)**2)
    wake+=.261*np.exp(-((x+105.451)/.735)**2)*(.53+.43*np.sin(y*.251))
    nick=(x+106.6)+.82*(75.47-y)-8.21+.35*np.sin(.56*y)
    wake+=.63*np.exp(-(nick/.69)**2-((y-69.1)/5.43)**2)*(.76+.24*np.sin(y*2.13))
    attr.data.foreach_set('value',wake.astype('f'))
    ids=np.zeros(len(fs),dtype=np.int32)
    ids[:RETURN_STEPS*(len(xs)-1)]=1
    ob.data.polygons.foreach_set('material_index',ids)
    # The back of the thin surface admits diffuse light. Keep the cut
    # edge at its real gauge without a second light-blocking surface.
    skin(ob,TOP_GAUGE)
    ob.modifiers[-1].use_rim_only=True
    ob.modifiers[-1].use_flat_faces=True
    ob.modifiers[-1].material_offset_rim=1
    motion=animate_corner(ob,x,y,h)
    edge_fibres(x[n:],y[n:],h[n:],len(xs),motion)
    return ob


def layer_finish(m,wh,sheen=.58,ink=False,transfer=False):
    """Tooth in the map, and the rubbed/waxy surface of a used carbon."""
    p=craft.principled(m)
    nt=m.node_tree
    def n(k,x,y):
        v=nt.nodes.new('ShaderNode'+k)
        v.location=x,y
        return v
    uv=n('TexCoord',-1550,-403)
    tex=n('TexImage',-1080,-415)
    size=n('VectorMath',-1320,-410)
    size.operation='MULTIPLY_ADD'
    size.inputs[1].default_value=(.91,wh[1]/wh[0]*1.12,1)
    size.inputs[2].default_value=(.022,.139,0)
    nt.links.new(uv.outputs['UV'],size.inputs[0])
    nt.links.new(size.outputs[0],tex.inputs[0])
    tex.image=pulp()
    br=n('Bump',-278,-490)
    br.inputs['Strength'].default_value=.49
    br.inputs['Distance'].default_value=.000057
    nt.links.new(tex.outputs[0],br.inputs['Height'])
    nt.links.new(br.outputs['Normal'],p.inputs['Normal'])
    r=n('MapRange',-278,-152)
    r.inputs['To Min'].default_value=sheen-.24
    r.inputs['To Max'].default_value=sheen+.22
    nt.links.new(tex.outputs[0],r.inputs[0])
    rough=r.outputs[0]
    if ink:
        r=n('ValToRGB',-734,-230)
        r.name='LOG_Rubbed wax'
        a,b=r.color_ramp.elements
        a.position=.125
        a.color=(.071,.047,.135,1.)
        b.position=.846
        b.color=(.178,.126,.271,1.)
        t=r.color_ramp.elements.new(.55)
        t.color=(.125,.082,.199,1.)
        nt.links.new(tex.outputs[0],r.inputs[0])
        # The duplicating wax has been rubbed thin in the old creases.
        wear=n('TexImage',-1348,277)
        wear.name='LOG_Used carbon'
        wear.image=art.carbon_plate(wh)
        wear.extension='EXTEND'
        nt.links.new(uv.outputs['UV'],wear.inputs[0])
        plates=n('SeparateColor',-1014,213)
        nt.links.new(wear.outputs[0],plates.inputs[0])
        fade=n('MixRGB',-240,289)
        nt.links.new(plates.outputs[0],fade.inputs[0])
        nt.links.new(r.outputs[0],fade.inputs[1])
        fade.inputs[2].default_value=(.489,.44,.488,1)
        nt.links.new(fade.outputs[0],p.inputs['Base Color'])
        streaks=n('Bump',-33,-556)
        streaks.inputs['Distance'].default_value=.000113
        streaks.inputs['Strength'].default_value=.68
        nt.links.new(plates.outputs[2],streaks.inputs['Height'])
        nt.links.new(br.outputs[0],streaks.inputs['Normal'])
        nt.links.new(streaks.outputs[0],p.inputs['Normal'])
        polish=n('Math',-123,-207)
        polish.operation='SUBTRACT'
        nt.links.new(rough,polish.inputs[0])
        nt.links.new(plates.outputs[1],polish.inputs[1])
        floor=n('Math',65,-207)
        floor.operation='MAXIMUM'
        floor.inputs[1].default_value=.238
        nt.links.new(polish.outputs[0],floor.inputs[0])
        rough=floor.outputs[0]
    else:
        texmix=n('MixRGB',-270,277)
        texmix.blend_type='MULTIPLY'
        texmix.inputs[0].default_value=.32
        socket=p.inputs['Base Color']
        if transfer:
            attr=n('Attribute',-697,457)
            attr.attribute_name='LOG_Wax'
            stain=n('MixRGB',-482,519)
            stain.inputs[1].default_value=socket.default_value
            stain.inputs[2].default_value=(.173,.128,.284,1.)
            nt.links.new(attr.outputs['Fac'],stain.inputs[0])
            nt.links.new(stain.outputs[0],texmix.inputs[1])
        elif socket.is_linked:
            nt.links.new(socket.links[0].from_socket,texmix.inputs[1])
        else:
            texmix.inputs[1].default_value=socket.default_value
        nt.links.new(tex.outputs[0],texmix.inputs[2])
        nt.links.new(texmix.outputs[0],socket)
    nt.links.new(rough,p.inputs['Roughness'])
    return m


def cut_paper(w,h,x0,y0,rot,extra=0):
    """Use extra stations at the edges where paper takes up a curl.
    Return table coords and the grain coords of the uncut sheet."""
    def axis(a):
        return strips(-a,(-a+2.4,11),(-a+12,11),(a-12,48+extra),(a-2.4,11),(a,9))
    if extra:
        # Both loose cuts are visible as strips about two millimetres
        # across. Put the points along the wavering outer edge.
        x,y,fs=grid(strips(-w/2,(-w/2+3.8,19),(-w/2+13,5),(w/2-13,28),
                    (w/2-3.,5),(w/2,10)),
                    strips(-h/2,(-h/2+3.,11),(-h/2+10,8),(h/2-10,108+extra),(h/2,14)))
    else:
        x,y,fs=grid(axis(w/2),axis(h/2))
    uv=np.column_stack((x/w+.5,y/h+.5))
    a=w/2-np.abs(x)
    b=h/2-np.abs(y)
    edge=.35+.43*np.sin(y0*1.6)
    x=x-np.exp(-a)*np.sign(x)*(.049*np.sin(y*2.45)+.034*np.sin(y*.92))
    x-=np.sign(x)*(.76+edge*.19)*np.exp(-.50*(a+b))
    y=y-np.exp(-b)*np.sign(y)*(.061*np.sin(x*2.0)+.024*np.cos(x*3.6))
    y-=np.sign(y)*(.49+edge*.16)*np.exp(-.50*(a+b))
    t=radians(rot)
    u=x0+x*cos(t)-y*sin(t)
    v=y0+y*cos(t)+x*sin(t)
    return u,v,a,b,fs,uv


def chart():
    w,h=CHART_WH
    x,y,a,b,fs,uv=cut_paper(w,h,-6.,-6.7,3.86)
    # Three folded thicknesses, a dogleg in the last crease near the flap.
    d=DESK+.397
    side=ease((-112.9-x)/7.1)
    front=ease((-78.-y)/6.)
    back=ease((y-78.85)/4.)
    z=d+side*(.19+.17*np.cos(y*.121)+.053*np.cos(x*.452))
    z+=np.exp(-a*.277)*side*(.495+.282*np.cos(y*.106+1.2))
    z+=np.exp(-b*.271)*(front+back)*(.22+.145*np.cos(x*.102+1.7))
    z+=(front+back)*(.186+.136*np.cos(x*.121))
    z+=np.exp(-np.abs(y-.024*x-19.)*.53)*.399*side
    z=np.maximum(z,d)
    m=stock('Navigation',art.chart_plate(),tint=art.CHART_TINT)
    ob=mesh('Folded chart',np.c_[x,y,z],fs,layer_finish(m,CHART_WH),uv)
    skin(ob,.135)
    ob.modifiers[-1].use_flat_faces=True
    for i,(a,b,angle,dark) in enumerate(CHART_UNDERLEAVES):
        m=stock('Map stock',tint=(dark,dark+.064,dark+.047))
        box('Chart • underleaf %d'%i,(a,b,DESK+.06475+i*.13),(w-.54,h-.5,.1295),m,.058,angle)


def backing_height(x,y):
    """The thin copy rests on the chart, up one steel thickness at the clip."""
    jaw=ease((x-44)/6)*ease((76-x)/6)*ease((y-56)/7)
    z=DESK+.507+.109*jaw
    z+=.018*(1.+np.sin(x*.102-y*.14))*(1.-jaw)
    z+=ease((-y-74)/4.6)*(.18+.144*np.sin(x*.168)+.031*np.sin(x*.39))
    z+=ease((-x-106.5)/4.65)*(.147+.11*np.cos(y*.178)+.035*np.sin(y*.4))
    return z


def carbon():
    w,h=CARBON_WH
    x,y,a,b,fs,uv=cut_paper(w,h,-1.63,-.15,-.55,12)
    # This edge was crimped near the cross-fold. The light catches in
    # the small ridges before it falls across the chalky copy below.
    left=ease((-x-106.55)/2.47)
    front=ease((-y-74.)/2.72)
    z=backing_height(x,y)+.12
    z+=front*(.295+.138*np.sin(x*.233)+.09*np.cos(x*.07)+.081*np.sin(x*.433))
    z+=left*(.273+.152*np.sin(y*.243)+.081*np.cos(y*.457)+.028*np.sin(y*.871))
    z+=left*(.515*np.exp(-((y+21.)/6)**2)+.646*np.exp(-((y-13.5)/7.)**2))
    z+=left*(.93*np.exp(-((y-72.)/5.1)**2)+.44*np.exp(-((y+43.)/3.2)**2))
    z+=.37*front*np.exp(-((x+32)/8.)**2)
    # The narrow overhang has fanned out around two pressure points.
    # Just inside it are the shiny wrinkles left by the coating.
    ridge=.11+.107*np.cos(.39*y+.63)
    for at,span,bow in ((-57,7.2,.222),(-41,3.5,.33),(-27.,4.8,.231),(-9.,6.4,.41),
                         (14.5,6.,.484),(32.,5.,.305),(56.,3.9,.19),(71.,5.,.32)):
        ridge+=bow*np.exp(-((y-at)/span)**2)
    z+=left*ridge*np.exp(-((a-.94-.174*np.cos(y*.26))/.73)**2)
    z+=front*(.19+.17*np.sin(x*.131-.35))*np.exp(-((b-.86)/.72)**2)
    # Shorten the free edge a little where the paper rises off the copy.
    x+=left*(.133+.121*np.sin(y*.243)+.19*np.exp(-((y-12.)/5.)**2))
    x+=left*(.27*np.exp(-((y+21.1)/4.3)**2)+.59*np.exp(-((y-71.)/3.)**2))
    x+=left*(.72*ridge**2+.075*np.sin(y*.89))
    # Scallops where the wax sheet has been lifted out of the back of
    # the pad. A nick at the thumb and a longer, shallower scuff at the fold.
    margin=np.exp(-.392*a)*ease((-x-105.21)/1.47)
    for pos,width,inset,lean in ((-54.3,2.03,.44,.41),(-39.6,5.6,.66,-.31),
            (-20.44,1.92,1.1,.54),(8.84,4.54,.48,.33),(13.3,2.65,.71,-.56),
            (34.42,3.14,.96,-.35),(54.65,2.57,.64,.43),(69.,1.57,.51,.39)):
        d=y-pos
        fold=np.maximum(0,1.-abs(d)/(width*(1.+lean*np.sign(d))))
        x+=margin*inset*fold
        z+=margin*inset*.67*np.exp(-((d-.51*a)/width)**2)
    z+=margin*(.07+.061*np.cos(2.51*y))
    y+=front*(.18+.19*np.cos(x*.094+.31)+.127*np.sin(x*.37-.94))
    y+=front*(.52*np.exp(-((x+30)/3.81)**2)+.22*np.exp(-((x-13.)/5.)**2))
    m=colour('Aniline',(.11,.074,.154),.49)
    ob=mesh('Violet • waxed paper',np.c_[x,y,z],fs,layer_finish(m,(w,h),.392,ink=True),uv)
    skin(ob,.077)
    ob.modifiers[-1].use_flat_faces=True


def flimsy():
    w,h=COPY_WH
    x,y,a,b,fs,uv=cut_paper(w,h,-.95,-1.47,.32,4)
    z=backing_height(x,y)
    margin=ease((-x-106.7)/1.93)*np.exp(-.49*a)
    z+=margin*(.137+.087*np.cos(.394*y+.65)+.05*np.sin(y*1.09))
    x+=margin*(.236*np.sin(.139*y)+.106*np.cos(.34*y+.412))
    for pos,depth,width in ((-37.71,.72,2.86),(-21.2,.38,2.13),
                            (12.7,.69,1.75),(42.,.81,2.48),(62.08,.52,1.86)):
        f=margin*np.exp(-((y-pos)/width)**2)
        x+=depth*f
        z+=.42*depth*f
    # A faint offset where the wax pressed onto the margin before
    # the two sheets slipped. Fade out between the old pressure points.
    m=stock('Flimsy',tint=(.923,.914,.867))
    ob=mesh('Flimsy • second copy',np.c_[x,y,z],fs,layer_finish(m,(w,h),transfer=True),uv)
    stain=ob.data.attributes.new(name='LOG_Wax',type='FLOAT',domain='POINT')
    fade=ease((-x-106.6)/1.67)*(np.exp(-((a-1.12)/.88)**2)+.33*np.exp(-a/1.41))
    patina=np.zeros_like(x)
    for pos,span,amount in ((-46,6.5,.35),(-13.6,3.7,.56),(13.6,9.,.57),(48.,5.,.28),(71.,6.,.45)):
        patina+=amount*np.exp(-((y-pos)/span)**2)
    stain.data.foreach_set('value',(fade*patina).astype('f'))
    skin(ob,.106)
    ob.modifiers[-1].use_flat_faces=True


def nickel():
    """Dull nickel on tempered steel. Repeated thumb contact on the crown."""
    m=colour('Oxidised nickel',(.243,.238,.219),.321,.699)
    nt=m.node_tree
    p=craft.principled(m)
    tc=nt.nodes.new('ShaderNodeTexCoord')
    tc.location=(-1430,-120)
    mul=nt.nodes.new('ShaderNodeVectorMath')
    mul.operation='MULTIPLY'
    mul.location=(-1240,-150)
    mul.inputs[1].default_value=(130.,1420.,470.)
    nt.links.new(tc.outputs['Object'],mul.inputs[0])
    scratch=nt.nodes.new('ShaderNodeTexNoise')
    scratch.location=(-986,-179)
    scratch.inputs['Scale'].default_value=3.34
    scratch.inputs['Detail'].default_value=2.
    nt.links.new(mul.outputs[0],scratch.inputs[0])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.location=(-385,-275)
    bump.inputs['Distance'].default_value=.000018
    bump.inputs['Strength'].default_value=.43
    nt.links.new(scratch.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])
    patina=nt.nodes.new('ShaderNodeTexNoise')
    patina.location=(-989,192)
    patina.inputs['Scale'].default_value=423.
    patina.inputs['Detail'].default_value=4.
    nt.links.new(tc.outputs['Object'],patina.inputs['Vector'])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-556,199)
    a,b=ramp.color_ramp.elements
    a.position=.374
    a.color=(.124,.129,.153,1)
    b.position=.64
    b.color=(.431,.455,.476,1)
    nt.links.new(patina.outputs[0],ramp.inputs[0])
    # The black finish has rubbed through on the tongue and each of
    # the two pressed ribs. The sides remain considerably darker.
    wear=nt.nodes.new('ShaderNodeAttribute')
    wear.attribute_name='LOG_Spring wear'
    wear.location=(-540,442)
    tone=nt.nodes.new('ShaderNodeMixRGB')
    tone.location=(-264,384)
    nt.links.new(wear.outputs['Fac'],tone.inputs[0])
    nt.links.new(ramp.outputs[0],tone.inputs[1])
    tone.inputs[2].default_value=(.676,.604,.499,1)
    nt.links.new(tone.outputs[0],p.inputs['Base Color'])
    rough=nt.nodes.new('ShaderNodeMapRange')
    rough.location=(-693,-58)
    rough.inputs['To Min'].default_value=.138
    rough.inputs['To Max'].default_value=.58
    nt.links.new(scratch.outputs[0],rough.inputs[0])
    smooth=nt.nodes.new('ShaderNodeMapRange')
    smooth.location=(-262,-32)
    smooth.inputs['To Min'].default_value=1.
    smooth.inputs['To Max'].default_value=.816
    nt.links.new(wear.outputs['Fac'],smooth.inputs[0])
    cut=nt.nodes.new('ShaderNodeMath')
    cut.operation='MULTIPLY'
    cut.location=(-59,-92)
    nt.links.new(smooth.outputs[0],cut.inputs[0])
    nt.links.new(rough.outputs[0],cut.inputs[1])
    nt.links.new(cut.outputs[0],p.inputs['Roughness'])
    return m


def clip_mount(grip,m):
    """A short heel reacts against the writing shelf behind the map.
    Its middle limb bears on the chart under the moving spring."""
    # Local millimetres about the sprung bow. Last segment turns down
    # beyond the back edge of the map to rest on the desk.
    contour=art.spline([(4.8,.85),(5.27,.85),(5.59,.49),(5.96,.19),
                        (6.63,.206),(8.54,.535),(10.77,.715),(12.78,.691),
                        (13.39,.48),(13.99,-.56),(14.39,-.945),
                        (15.2,-.99),(16.6,-.99),(18.05,-.99),(19.5,-.99),(20.8,-.99),(22.11,-.968)],4)
    xs=strips(-4.92,(-3.1,7),(3.1,4),(4.92,7))
    foot_floor=DESK+.21001
    vs=[]
    for y,z in contour:
        for x in xs:
            b=abs(x)
            end=ease((y-18.1)/3.98)
            u=x*(1.+.159*ease((y-14.2)/2.86))-.074*y
            v=y-1.44*ease((b-3.1)/1.82)*end
            vs.append((u,v,max(z,foot_floor)))
    fs=quads(len(xs),len(contour))
    ob=mesh('Retainer foot',vs,fs,m)
    ob.location=grip.location.copy()
    ob.rotation_euler=grip.rotation_euler.copy()
    skin(ob,.42)
    ob.modifiers[-1].offset=0
    ob.modifiers[-1].use_flat_faces=True
    b=ob.modifiers.new('LOG_stamped edge','BEVEL')
    b.width=.000056
    b.segments=2
    b.angle_limit=radians(42)
    b.harden_normals=True
    # Domed rivet with an oxidised ring in its seat.
    vs=[]
    fs=[]
    n=RIVET_SEGMENTS
    profile=((2.68,-.94),(2.76,-.8),(2.72,-.676),(2.26,-.627),
             (2.04,-.649),(1.96,-.55),(1.94,-.376),(1.76,-.189),
             (1.31,.011),(.84,.125),(.16,.156))
    for j,(r,h) in enumerate(profile):
        for i in range(n):
            a=2*pi*i/n
            vs.append((-1.31+r*cos(a),18.45+r*sin(a),h))
            if j:
                a=(j-1)*n+i
                b=(j-1)*n+(i+1)%n
                fs.append((a,b,b+n,a+n))
    fs.append(list(range(n*(len(profile)-1),n*len(profile))))
    ob=mesh('Retainer head',vs,fs,shared.finish('steel','LOG_Rivet'))
    ob.location=grip.location.copy()
    ob.rotation_euler=grip.rotation_euler.copy()


def clip():
    """One piece of 0.11 mm spring steel. Two bent fingers over a flat
    tongue. The map is the backing under the tongue."""
    width=13.6
    # Section from the fixed jaw up past the spring bow and down to the lip.
    rear=art.spline([(66.1,-.75),(68.6,-.75),(73.1,-.75),(76.8,-.75),
                     (77.74,-.696),(78.71,-.23),(79.12,.67),(79.06,1.744),
                     (78.43,2.65),(77.51,3.08),(76.91,3.104),(75.90,2.945)],5)
    front=art.spline([(75.90,2.945),(74.67,2.676),(73.4,2.37),
                      (71.27,1.69),(69.39,.849),(68.25,.278),
                      (67.60,.058),(67.08,.058),(66.4,.193),(65.74,.632)],5)
    # Open centre. Radius the corners at the two free ends.
    section=np.r_[rear[:-1],front]
    xs=strips(-width/2,(-5.74,7),(-4.5,3),(-2.71,6),(-1.62,7),
              (1.62,1),(2.71,7),(4.5,6),(5.74,3),(width/2,7))
    vs=[]
    worn=[]
    fs=[]
    n=len(xs)
    for j,(y,z) in enumerate(section):
        for i,x in enumerate(xs):
            u=abs(x)
            top=j>len(rear)-1
            yr=y
            if j<20:
                yr+=.93*np.exp(-(y-66.1)*.642)*np.exp((u-width/2)*1.38)
            if top:
                yr+=.63*np.exp(-(y-65.74)*.66)*np.exp(-1.32*min(abs(u-1.62),width/2-u))
            # Pressed ribs stiffen the two tines.
            zz=z
            if top:
                stiff=ease((y-68.)/1.57)*ease((75.9-y)/1.45)
                crown_height=.401 if x<0 else .352
                zz+=stiff*(crown_height*np.exp(-((u-4.50)/.52)**2)+.068*np.exp(-((u-4.5)/1.87)**2))
                zz+=.132*np.exp(-((y-66.18)/.32)**2)
            if top or (zz>2.2):
                lip=.93*ease((67.2-y)/1.34)
                crown=.4*np.exp(-((y-77.54)/.625)**2)
                rib=.846*np.exp(-((u-4.54)/.752)**2)*ease((y-68.53)/2.28)
                rim=.64*np.exp(-(min(abs(u-1.62),width/2-u)/.287)**2)
                wear=max(rib,lip,rim,crown)*(.867+.128*sin(3.19*x+1.64*y)+.08*cos(2.17*y))
            else:
                wear=0.
            worn.append(wear)
            vs.append((x,yr-74.,zz))
            # Cut out the middle of the jaw, leave the two pads.
            if i*j and not (top and -1.62 < (xs[i-1]+x)*.5 < 1.62):
                k=len(vs)-1
                fs.append((k-1,k,k-n,k-n-1))
    ob=mesh('Spring clasp',vs,fs,nickel())
    wear=ob.data.attributes.new(name='LOG_Spring wear',type='FLOAT',domain='POINT')
    wear.data.foreach_set('value',np.array(worn,dtype='f'))
    ob.location=base.sheet(CLIP_AT[0]*.001,CLIP_AT[1]*.001)
    ob.rotation_euler.z+=radians(-4.2)
    skin(ob,.109)
    ob.modifiers[-1].offset=0.
    ob.modifiers[-1].use_flat_faces=True
    b=ob.modifiers.new('LOG_rolled arris','BEVEL')
    b.limit_method='ANGLE'
    b.angle_limit=radians(43)
    b.width=.000033
    b.segments=2
    b.harden_normals=True
    clip_mount(ob,ob.data.materials[0])


def crumbs(ob):
    """Loose fragments lodged where the two sides of the fold meet."""
    m=colour('Graphite',(.054,.055,.068),.39,.18)
    rng=np.random.default_rng(SEED)
    dep=bpy.context.evaluated_depsgraph_get()
    sheet=ob.evaluated_get(dep)
    for i,(x,y,r) in enumerate(art.CRUMBS):
        vs=[]
        fs=[]
        n=FLAKE_SIDES
        radii=r*rng.uniform(.64,1.4,n)
        for j,(height,size) in enumerate(((-.39,.92),(.38,1.),(.56,.68))):
            for k in range(n):
                t=2*pi*(k+rng.uniform(-.21,.21))/n
                u=x+radii[k]*cos(t)*size
                v=y+radii[k]*sin(t)*.72*size
                _,pos,_,_=sheet.ray_cast((u*.001,v*.001,.004),(0,0,-1))
                vs.append((u,v,pos.z*1000+r*(height+rng.uniform(-.19,.13))))
                if j:
                    a=(j-1)*n+k
                    b=(j-1)*n+(k+1)%n
                    fs.append((a,b,b+n,a+n))
        fs.extend([list(reversed(range(n))),list(range(2*n,n*3))])
        mesh('Flake %d'%(i+1),vs,fs,m,smooth=False)


def split_sizing(ob):
    """Short splinters of the hard surface at the old fold. These stay
    in the stationary part of the sheet. Seat each root on its own bank
    of the crease and let the free end catch light above the gutter."""
    r=np.random.default_rng(SEED+69)
    page=ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    verts,faces,indices=[],[],[]
    for station,bias,count in ((41.61,.21,2),(23.81,-.21,4),(16.57,.4,3),
            (10.36,-.16,6),(7.31,.27,3),(4.12,-.59,4),(.18,.27,2),
            (-13.3,-.31,3),(-16.71,-.06,3),(-31.55,.19,4),(-36.46,.04,5)):
        for j in range(count):
            y=r.normal(station,.73)
            x=-art.gutter(0.,y)+r.normal(bias,.171)
            heading=r.normal(pi/2,.412)+pi*(j%2)
            length=r.uniform(.39,1.69)
            width=r.uniform(.047,.128)*(1.21 if j==0 else .81)
            rise=r.uniform(.064,.19)
            turn=r.uniform(-.92,.93)
            n=len(verts)
            start=len(faces)
            for k,t in enumerate((0.,.19,.42,.64,.83,1.)):
                a=heading+turn*t
                u,v=x+t*length*cos(a),y+t*length*sin(a)
                _,q,_,_=page.ray_cast((u*.001,v*.001,.004),(0,0,-1))
                z=q.z*1.e3+rise*sin(2.48*t)-.025
                radial=width*(.76,1.,.78,.63,.33,.072)[k]
                for i in range(4):
                    f=i*pi*.5+.37+turn*t
                    b=radial*cos(f)
                    verts.append((u-b*sin(a),v+b*cos(a),z+.4*radial*sin(f)))
                    if k:
                        h=n+(k-1)*4
                        p=h+i
                        other=h+(i+1)%4
                        faces.append((p,other,other+4,p+4))
            faces.extend([(n+3,n+2,n+1,n),(n+20,n+21,n+22,n+23)])
            indices.extend([r.choice((0,0,0,1,2))]*(len(faces)-start))
    m=colour('Lifted pulp',(.831,.744,.554),.857)
    raised=mesh('Split sizing',verts,faces,m)
    raised.data.materials.append(colour('Carbon in the split',(.322,.259,.205),.76))
    raised.data.materials.append(colour('Crease lint',(.598,.518,.42),.784))
    raised.data.polygons.foreach_set('material_index',np.array(indices,dtype='i'))


def build():
    coll=bpy.data.collections.new('LOG')
    bpy.context.scene.collection.children.link(coll)
    chart()
    flimsy()
    carbon()
    page=progress_sheet()
    clip()
    crumbs(page)
    split_sizing(page)
