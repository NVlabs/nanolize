"""Eagle in flight, in the co-moving LM frame of scene I.

All motion, including the travel of the projected shadow, is supplied by
BASE_SITE and its Sun. Stay rigid through the I844 / J1 splice.

HULL_E is the shared spacecraft. HULL_I names the fitting work for
these interior views. LEFT and RIGHT supply the complete optical inserts.
The visible lip in S3 and S6 is in _spines. S5 sees _porch and _ladder.
"""
import bpy
import bmesh
import random
from math import pi, sin, cos
from mathutils import Vector, Matrix
import base
import shared

PREFIX = "HULL_E"
HULL_SEED = 19690720
FILM_PIECES = ((4.584,4.691),(4.679,4.856),(4.849,5.106))
BEZEL_HEADS = (4.617,4.739,4.888,5.015)
PORCH_CLIPS = (-3.008,-2.788,-2.478,-2.137)
HEATER_TAPS = ((1,.273),(-1,.204))
GUARD_RIPPLE = (.0031,.0017,.0042,.0023)
LEG_FACES = (('Front',1), ('Left',-1), ('Aft',-1), ('Right',1))
LIP_ROWS = 92
PORCH_ROWS = 118
GUARD_COLS = 17              # number of nodes across the factory sector
WINDOW_PARTS = ("Window seal", "Heater bus", "Glazing clips", "Window fillet")
INNER_SEAMS = ("Inboard brace", "Face seam", "Face tabs", "Lower rail")
SIDE_FACES = ("Window velvet", "Side shield", "Cheek",
              "Front cowl", "Upper arc")

# The fixed two-glass insert seats inboard of the matte outer skin.
GLAZING_SETBACK = 1.058       # along the eye rays (about 20 mm)
FOLD = ( .474, -1.902, 4.39 )
CHINE = (1.228, -1.786, 4.56)
RAKE = (1.257, -1.547, 4.56)
TOE = ( .504, -1.961, 3.515 )
HEEL = ( .980, -1.912, 3.824 )


def _label(ob):
    return ob.name[len(PREFIX)+1:].split('.')[0]


def _remove(objects):
    # Only data produced here, not shared with the other inserts.
    data = {ob.data for ob in objects if ob.data}
    if objects:
        bpy.data.batch_remove(ids=objects)
    unused = [d for d in data if not d.users]
    if unused:
        bpy.data.batch_remove(ids=unused)


def _signed(point, s):
    x,y,z=point
    return Vector((s*x,y,z))


def _sweep(k, name, parent, material, rows, closed=False, smooth=True):
    """Sweep a section. Rows run along a fold or extrusion."""
    n=len(rows[0])
    quads=[]
    for j in range(len(rows)-1):
        for i in range(n if closed else n-1):
            a,b=j*n+i,j*n+(i+1)%n
            quads.append((a,b,b+n,a+n))
    return k.mesh(name,[v for row in rows for v in row],quads,material,parent,smooth=smooth)


def _aperture(s):
    eye=_signed(base.LM_EYE,s)
    return [eye.lerp(_signed(p,s),GLAZING_SETBACK) for p in base.LM_WINDOW]


def _clear_console(lander):
    """Fold the skin out behind the switches and the short P5 box.
    Keep the aperture on the same rays as both inserts. lm_window owns
    the two panes, soft seal, heater bus bars and inboard frame.
    """
    discard = []
    corners = (((.474,-1.622,4.39),FOLD), (RAKE,CHINE),
               ((.504,-1.754,3.515),TOE), ((.98,-1.4,3.824),HEEL),
               *zip(base.LM_WINDOW,_aperture(1)))
    for ob in lander.children_recursive:
        part = _label(ob)
        if part in WINDOW_PARTS+INNER_SEAMS+("Reflector studs","Handhold","Spine"):
            discard.append(ob)
        elif part == "Cabin wall":
            # base.hull_open hides the entire object. Exclude shadow
            # rays as well for coverage tests using the evaluated mesh.
            ob.visible_shadow=False
        elif part == "Brow base":
            for v in ob.data.vertices:
                if v.co.y > -1.91:
                    v.co.y, v.co.z = -2.018, 4.49
            ob.data.update()
        elif part in SIDE_FACES:
            vs=ob.data.vertices
            if (part=="Window velvet" and len(vs)==4 and
                abs(vs[0].co.z-base.LM_WINDOW[1][2])<.0001):
                discard.append(ob)    # replace with a folded sill
                continue
            # Preserve the upper outer corner against the Sun. Fold
            # only the lower two panels around the pressure housing.
            top=any(abs(v.co.z-5.290)<.0001 for v in vs)
            for v in vs:
                sign=1 if v.co.x>=0 else -1
                for old,new in corners:
                    if top and old==RAKE:continue
                    if (_signed(old,sign)-v.co).length < .0001:
                        v.co=_signed(new,sign)
                        break
            ob.data.update()
        elif part == 'Chine':
            # Keep the outboard rolled edge. Crop both of its returns
            # short of the sidewall and retain the bevel at the corner.
            pts=ob.data.splines[0].points
            for end,corner in ((0,1),(3,2)):
                pts[end].co=pts[corner].co.lerp(pts[end].co,.061)
        elif part in ('Shield cap','Shield fitting'):
            ob.location.y -= .292
        elif part == 'Brow edge':
            ob.data.bevel_depth = .0064
            ob.data.materials[0]=bpy.data.materials[PREFIX+'.Skin 2024']
            ob.data.bevel_resolution = 7
        elif part == 'Boom' and ob.parent.location.y<0:
            # Terminate the RCS attachment at the frame, outside the side breakers.
            for v in ob.data.vertices:
                x=v.co.x
                excess=max(0.,abs(x)-.373)
                v.co.x=x+(.53 if x<0 else -.53)*excess
            ob.data.update()
    _remove(discard)


def _fold_floor(lander):
    """Return the outer skin under the 3.56 m cabin floor. A flat span
    from the hatch toe to the tank shoulder would cut the corner of
    the commander's knee panel in S4.
    """
    for ob in lander.children_recursive:
        part=_label(ob)
        if part not in ('Chin','Hatch base','Cheek'):
            continue
        m=ob.data
        if part=='Cheek' and len(m.vertices)!=3:
            continue
        sign=1 if m.vertices[0].co.x>0 else -1
        bend=(1.158,-1.852,3.917)
        shoulder=(1.23,-1.16,4.09)
        bottom=(1.122,-1.17,3.405)
        corner=(1.112,-1.936,3.440)
        if part=='Cheek':
            pts=(CHINE,shoulder,bend,HEEL)
            faces=[(0,1,2),(0,2,3)]
        elif part=='Chin':
            pts=(TOE,HEEL,bend,shoulder,bottom,corner)
            faces=[(0,1,5),(1,2,5),(5,2,4),(4,2,3)]
        else:
            pts=(TOE,corner,bottom,(0,-1.17,3.405),(0,-1.908,3.436),
                 (0,TOE[1],TOE[2]),(TOE[0],-1.908,3.436))
            faces=[(0,1,6),(1,2,6),(6,2,3,4),(4,5,0,6)]
        m.clear_geometry()
        m.from_pydata([_signed(pt,sign) for pt in pts],[],faces)
        m.update()


def _front_braces(k,ascent):
    """Tie each forward quad back to the sill via a lug on the cheek.
    The two pressure boxes have different depths. Leave space behind
    each fairing for the box, including the return on the switch panel.
    """
    dural=bpy.data.materials[PREFIX+'.Skin 2024']
    alloy=bpy.data.materials[PREFIX+'.Jet alloy']
    braces=[ob for ob in ascent.children if _label(ob)=='Front brace']
    for ob in braces:
        s=1 if ob.location.x>0 else -1
        toe=_signed(TOE,s)
        pad=_signed((.493,-1.978 if s>0 else -2.047,3.490),s)
        lug=_signed((1.111,-1.926 if s>0 else -2.039,4.260),s)
        # Hold the exposed end of the strut exactly on the factory
        # centre line. Put the two new joints inboard of the silhouette.
        top=_signed((1.535,-1.48,4.782),s)
        aft=top.lerp(_signed((.49,-1.80,3.47),s),.27)
        ob.scale.z=.27
        ob.location=(aft+top)/2
        # The factory strut ends just below the insulated boom. Seat
        # its end on a tapered boss let into the lower face of the hood.
        k.rod('Stay boss',top-.007*(top-aft).normalized(),
              top+Vector((-.007*s,-.009,.041)),.009,alloy,ascent,n=12,r2=.015)
        k.rod('Sill shoe',toe,pad,.028,alloy,ascent,n=16,r2=.022)
        k.rod('Quad stay',lug,aft,.018,dural,ascent)
        k.rod('Lower stay',lug,pad,.018,dural,ascent)
        k.rod('Stay knuckle',aft-Vector((0,.029,0)),aft+Vector((0,.029,0)),
              .026,alloy,ascent,n=12)
        k.rod('Cheek socket',lug+Vector((0,.153 if s>0 else .267,0)),
              lug-Vector((0,.019,0)),.043,alloy,ascent,n=16,r2=.028)
        k.rod('Socket pin',lug-Vector((0,.026,0)),lug,.014,dural,ascent,n=6)


def _hatch(lander, k):
    """Relieve only the hidden top centre of the hatch surround.
    The guidance chassis is 175 mm deep and angles down behind the keys.
    """
    lining = k.mat('Anti-glare','242324',.06,.69,noise=430,bump=.000052)
    for ob in lander.children_recursive:
        part=_label(ob)
        if part not in ('Hatch frame','Hatch','Hatch seal'):
            continue
        m=ob.data
        if len(m.vertices)==8:
            # Retain the 0.81 m square face in front elevation. This return
            # follows the back plane of panel 4 with a small clearance.
            bm=bmesh.new()
            bm.from_mesh(m)
            gap=base.DSKY_SIZE[0]*.5+.017
            for axis,dist in ((2,4.29-ob.location.z),(0,-.196),(0,-gap),(0,gap),(0,.196)):
                n=Vector((0,0,0))
                n[axis]=1.
                bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                    plane_co=n*dist, plane_no=n, dist=.000001)
            for v in bm.verts:
                if part=='Hatch frame' and v.co.y>0:
                    # Three millimetres of compression into the cabin gasket.
                    v.co.y=-.0015
                if abs(v.co.x)<gap+.0001:
                    v.co.y-=.64*max(0,v.co.z+ob.location.z-4.29)
            if part=='Hatch frame':
                ob.modifiers[0].width=.009
                ob.modifiers[0].segments=4
                m.materials.append(lining)
                for f in bm.faces:
                    if f.normal.y>0 or f.normal.z>0:f.material_index=1
            bmesh.ops.connect_verts_nonplanar(bm,faces=list(bm.faces),angle_limit=.012)
            bm.normal_update()
            bm.to_mesh(m)
            bm.free()
        else:
            # The tiny upper seal heads follow the cover as a group.
            for v in m.vertices:
                if v.co.z>4.42 and abs(v.co.x)<.12:
                    v.co.y-=.64*(4.458-4.29)
        m.update()


def _sills(k, ascent):
    dark=bpy.data.materials[PREFIX+'.Pyromark']
    # The switch box is on the left only. A bent return under each pane
    # stays beneath the steep sightline to the forward pad.
    for s in (1,-1):
        a,b,c=_aperture(s)
        lip=_signed((.478,base.SWITCH_BOX[1]-.004,4.602),s)
        step=_signed((.476,base.SWITCH_BOX[1]-.048,4.564),s)
        out=_signed((1.137,-1.711,4.78),s)
        q=_signed((1.194,-1.757,4.676),s)
        v,w=_signed(FOLD,s),_signed(CHINE,s)
        _sweep(k,'Black sill',ascent,dark,
               [(b,c),(lip,out),(step,q),(v,w)],smooth=False)
        # Small triangular gussets close the ends.
        k.mesh('Sill start',(b,lip,step,v),[(0,1,2),(0,2,3)],dark,ascent)
        k.mesh('Sill end',(c,out,q,w),[(0,1,2),(0,2,3)],dark,ascent)
        # Narrow outer closure from the stepped sill back to the cowl.
        k.mesh('Sill return',(c,w,_signed(RAKE,s),_signed((1.23,-1.16,4.09),s)),
               [(0,1,2),(2,1,3)],dark,ascent)


# Coordinates on the outside of the narrow shoulder of the hatch box.
# z is elevation in LM frame. b is at the trapezoidal reflector. c is
# the same height on the inner edge of the triangular window mask.
def _shoulder(z):
    if z>=4.56:
        b=Vector((.490,-2.080,4.56)).lerp(Vector((.329,-2.132,5.685)),(z-4.56)/1.125)
    elif z>=4.49:
        b=Vector((.490,-2.018,4.49)).lerp(Vector((.490,-2.080,4.56)),(z-4.49)/.07)
    elif z>=4.39:
        b=Vector((.491,-1.946,4.39)).lerp(Vector((.490,-2.018,4.49)),(z-4.39)/.1)
    else:
        b=Vector((.491,-1.931,3.515)).lerp(Vector((.491,-1.946,4.39)),(z-3.515)/.875)
    if z>=5.396:
        c=Vector((.372,-2.100,5.396)).lerp(Vector((.333,-2.130,5.685)),(z-5.396)/.289)
    elif z>=4.39:
        c=Vector(FOLD).lerp(Vector((.372,-2.100,5.396)),(z-4.39)/1.006)
    else:
        c=Vector(TOE).lerp(Vector(FOLD),(z-3.515)/.875)
    return b,c


def _outer(s,z,width,lift=0):
    b,c=_shoulder(z)
    d=(c-b).normalized()
    n=Vector((d.y,-d.x,0))
    return _signed(b+width*d+lift*n,s)


def _spines(k,ascent):
    # Use ruled panels, not a single non-planar polygon spanning three
    # corners of the hatch. The old panel crossed the lip of the brow.
    dark=bpy.data.materials[PREFIX+'.Black blanket']
    for s in (1,-1):
        levels=[3.515,4.39,4.49,4.56,4.77,5.06,5.396,5.685]
        rows=[[_signed(pt,s) for pt in _shoulder(z)] for z in levels]
        _sweep(k,'Return shield',ascent,dark,rows,smooth=False)
        # Close the outside of the two cheeks at the top of the hatch.
        x=.491*s
        k.mesh('Hatch jamb',[(x,-1.931,3.515),(x,-1.946,4.39),(x,-2.018,4.49),
               (.426*s,-2.018,4.49),(.426*s,-1.937,4.39),(.426*s,-1.922,3.515)],
               [(0,1,4,5),(1,2,3,4)],dark,ascent)
        # A turned-down, very narrow aluminium hem runs behind the rolled lip.
        # The metal is darkened towards the window. The fold casts its
        # own narrow shadow over the edge of the film.
        rows=[]
        for j in range(LIP_ROWS):
            z=4.562+.7098*j/(LIP_ROWS-1)
            press=.00024*sin(86*z+s*.61)+.00016*cos(128*z+sin(z*18))
            profile=[(.0028,.0044),(.0046,.0050),(.007,.00465),
                     (.009,.0041),(.0104,.0036),(.0108,.0029),
                     (.0107,.0021),(.0099,.0014),(.0083,.00125)]
            rows.append([_outer(s,z,w+press,l) for w,l in profile])
        _sweep(k,'Folded lip',ascent,k.mat('Smoked alloy','89877F' if s>0 else '726F68',.79,.41,
               noise=240,bump=.000019),rows)
        _cover_film(k,ascent,s)
        _heads(k,ascent,s)


def _cover_film(k,ascent,s):
    """Fine burnt-amber join beneath the narrow side of the reflector.
    Each lap runs a little over the last, with pressure wrinkles rising
    clear of the clamp in the few millimetres before a tucked edge.
    """
    film=bpy.data.materials[PREFIX+'.Kapton 5mil']
    if s>0:
        # This narrow strip is pressed down much tighter than the large
        # stage blankets. Keep the same measured foil microstructure.
        film=film.copy()
        film.name='HULL_I.Compressed Kapton'
        for nd in film.node_tree.nodes:
            if nd.type=='BUMP':
                nd.inputs['Distance'].default_value*=.31
            if nd.type=='VECT_MATH' and nd.operation=='SCALE' and nd.inputs['Scale'].default_value>1:
                nd.inputs['Scale'].default_value=2.65
    for i,(lo,hi) in enumerate(FILM_PIECES):
        # Shear the lap slightly differently on the two sides.
        off=-.016*s+i*.0037
        n=int((hi-lo)/.004)
        rows=[]
        for j in range(n+1):
            t=j/n
            line=[]
            for u,h in ((0,-.0003),(.064,.0010),(.21,.0011),(.37,.0012),
                        (.61,.0012),(.84,.0013),(.95,.0010),(1,-.0007)):
                z=lo+t*(hi-lo)+off+.0018*(u-.5)*sin(t*3+i+s)
                w=.008+u*(.0187+.0011*sin(68*z+.21*s)+.00045*sin(218*z+s))
                h+=sin(pi*u)*(.00032*sin(z*274+u*3)+.00025*cos(z*117-6*u+i))
                h+=.0008*max(0,1-t*7)
                line.append(_outer(s,z,w,h))
            rows.append(line)
        _sweep(k,'Lapped film',ascent,film,rows)
    # Two short overlapping strips of securing tape turn down at the ends.
    tape=k.mat('Seal tape','995333',.56,.47,noise=182,bump=.000044)
    for h,slant in ((4.676,-.0021),(4.689,.0016)):
        rows=[]
        for j in range(15):
            w=.006+.026*j/14
            z=h-.014*s+slant*j/14
            height=.00215+.00018*cos(w*445)+(.00047 if slant>0 else 0)
            if j>11:height-=.00098*(j-11)
            rows.append([_outer(s,z+t,w,height+dh) for t,dh in (
                (-.008,-.0006),(-.0077,0),(.0074,.00005),(.008,-.0005))])
        _sweep(k,'Seam tape',ascent,tape,rows)


def _pressed_return(k,ascent):
    """A pinched overlap on the commander's side of the hatch shield.
    Tuck the two long margins below the existing strip and the black return.
    The pleats open into the corner, but die at each fastening.
    """
    paint=k.mat('Graphite facing','393939',.29,.51,noise=348,bump=.000029)
    lining=k.mat('Crimp lining','8D887D',.67,.36,noise=496,bump=.000018)
    # A rolled edge, two cross creases and a pressed down land. Height in mm.
    stations=((21,-.4),(24,.6),(26.6,.82),(27.4,1.04),(28.7,1.75),
              (29.7,1.85),(30.7,1.3),(30.8,.52),(32,.38),(33.2,.56),
              (35.7,.68),(40,.82),(44,1.15),(51,.97),(60,.82),(71,.31),(74,-1.5))
    rows=[]
    for j in range(147):
        z=4.565+.356*j/146
        run=sin(z*91)+.37*cos(z*133+.4)+.23*sin(z*288)
        taper=min(1.,j/6,(146-j)/6)
        row=[]
        for w,h in stations:
            u=(w-21.)/53.
            crease=sin(z*190-5.3*u+.9*sin(z*96+6*u))
            crest=(abs(crease)**.54-.65)*sin(pi*u)
            # Finger-width distortions radiate from the compressed join.
            bulge=.56*run+.68*cos(z*73+u*5)+1.25*crest
            d=.001*(w+.33*run+.37*sin(49*z+u))
            height=.001*((h+bulge*(.15+.73*sin(pi*u)))*taper-1.4*(1-taper))
            row.append(_outer(1,z,d,height))
        rows.append(row)
    facing=_sweep(k,'Pinched margin',ascent,paint,rows)
    facing.data.materials.append(lining)
    # An intermittent hairline of bare stock at the bend in the black finish.
    for f in facing.data.polygons:
        j,i=divmod(f.index,len(stations)-1)
        if i==5 and (18<j<33 or 62<j<67 or 93<j<109):
            f.material_index=1
    # Small folds in the black packing behind the retaining channel. Run
    # the bead back into the film at its two ends, clear of the sight line.
    bead=k.mat('Bedding compound','252425',.04,.41,noise=305,bump=.000057)
    rows=[]
    for j in range(123):
        t=j/122
        z=4.566+.324*t
        excess=.00023*sin(z*132)+.00009*cos(z*358+.65)
        r=.00168+excess
        h=.00183-.003*max(0.,1-46*min(t,1-t))
        rows.append([_outer(1,z,.0110+.54*excess+r*cos(i*pi/5),h+r*sin(i*pi/5))
                     for i in range(10)])
    _sweep(k,'Packing bead',ascent,bead,rows,closed=True)


def _folded_tab(k,ascent):
    """The short free turn of the upper piece of securing tape.
    One end stays captive in the lap. The fold takes a slight set under
    acceleration. It never crosses the rolled guard or the window sightline.
    """
    copper=k.mat('Seal backing','C28853',.73,.31,noise=385,bump=.000031)
    face=bpy.data.materials['HULL_I.Seal tape']
    rows=[]
    weights=[]
    # Standing fold, underside visible near the very end.
    for j in range(19):
        t=j/18
        row=[]
        for i in range(11):
            u=i/10
            z=4.6688+.0147*u+t*(.0014+.00038*sin(13*u))
            w=.022+.019*t+.00067*u
            h=.00206+.00062*sin(t*pi)+t*t*(.00211+.00043*sin(9*u+2*t))
            if t>.78:
                h+=.00115*((t-.78)/.22)**1.8
                w-=.00112*((t-.78)/.22)**2
            h+=.00013*cos(15*u+4*t)
            row.append(_outer(1,z,w,h))
            weights.append((t*t*(.84+.16*u),_outer(1,z,w,h+.001)-row[-1]))
        rows.append(row)
    tab=_sweep(k,'Fold in securing tape',ascent,face,rows)
    tab.data.materials.append(copper)
    shell=tab.modifiers.new('HULL_Laminate','SOLIDIFY')
    shell.thickness=.00018
    shell.offset=0.
    shell.material_offset=1
    shell.material_offset_rim=1
    tab.shape_key_add(name='HULL_Rest')
    tab.data.shape_keys.name='HULL_I.Seal response'
    bend=tab.shape_key_add(name='HULL_Flex')
    bend.slider_min=-1
    for p,(a,v) in zip(bend.data,weights):
        p.co+=v*(.77*a)
    # A fraction of a millimetre, damped into the clamped end. No motion
    # of the rigid shell. Store the impulses on the shared flight clock.
    for start,amp in ((259,.67),(294,.53),(326,.75),(351,.46),
                      (467,.58),(502,.73),(540,.96),(566,.41)):
        for dt,val in ((0,0),(3,.96),(6,-.52),(9,.38),(12,-.21),(16,.08),(20,0)):
            bend.value=amp*val
            bend.keyframe_insert(data_path='value',frame=start+dt)
    tab.data.shape_keys.animation_data.action.name='HULL_I.Flex on powered descent'
    base.clock(tab.data.shape_keys)


def _roof_edge(k,ascent):
    """In S5 the inside of the small roof flange catches a pool of light
    just above the corner radius. A rolled lip on that metal only. The
    complete felt, bus bar and window frame still belong to the insert.
    """
    alloy=k.mat('Anodized edge','98988C',.54,.46,noise=372,bump=.000028)
    pin=k.mat('Dished head','B9BBB7',.54,.34,noise=318,bump=.000017)
    dark=k.mat('Roof joint','353633',.31,.59,noise=365,bump=.000047)
    a,t,_,_,top=[v.co.copy() for v in bpy.data.objects[PREFIX+'.Upper arc'].data.vertices]
    u=(t-a).normalized()
    n=(top-a).cross(u).normalized()
    v=u.cross(n)
    def roof(x,h,lift):
        return a+x*u+h*v+lift*n
    rows=[]
    for i in range(65):
        x=.0009+.272*i/64
        ripple=.00018*sin(83*x)+.00007*cos(159*x+.5)
        depth=.00013*cos(177*x)+.0001*sin(52*x)
        shape=[(-.001, .0004),(-.0006,.0011),(.0004,.00186),
               (.0016,.00211),(.0037,.00203),(.005,.00142),
               (.0058,.00066),(.00592,-.0006)]
        rows.append([roof(x,h+ripple,z+depth) for h,z in shape])
    _sweep(k,'Rolled roof edge',ascent,alloy,rows)
    # Opaque underfold covers the inner edge of the bare sheet.
    rows=[[roof(x,h,z) for h,z in ((.001,.0014),(-.001,.0015),
           (-.003,.00072),(-.005,-.001),(-.007,-.006))] for x in (.0001,.273)]
    _sweep(k,'Underfold',ascent,dark,rows)
    # Keep the cabin-facing black skins close in value where the folded
    # insert comes through. Strong contrast here makes a false pointed gap.
    flock=k.mat('Flocked edge','2A2D2C',.08,.68,noise=446,bump=.000068)
    for suffix in ('Window velvet','Window velvet.002'):
        ob=bpy.data.objects[PREFIX+'.'+suffix]
        ob.data.materials[0]=flock
    axis=n.to_track_quat('Z','Y')
    for j,x in enumerate((.0418,.1264,.2182)):
        p=roof(x,.0142+sin(x*206)*.00052,.00015)
        k.cyl('Roof seat',p,.0053,.0008,dark,ascent,axis,n=28,bevel=.00028)
        # A burnished lip and a real recessed hex. Carry the rim through
        # to the inner wall to get a different glint on each driver flat.
        turn=.91*j+.18
        U=u*cos(turn)+v*sin(turn)
        V=v*cos(turn)-u*sin(turn)
        vectors=[U*cos(i*pi/12)+V*sin(i*pi/12) for i in range(24)]
        hexagon=vectors[::4]
        flat=[hexagon[i//4].lerp(hexagon[(i//4+1)%6],(i%4)/4) for i in range(24)]
        profile=((.0039,.00015),(.00448,.00037),(.00448,.00067),(.00426,.00107),
                 (.00388,.00135),(.00256,.00153),(.00178,.00154))
        rings=[[p+vec*r+n*h for vec in vectors] for r,h in profile]
        rings.extend([[p+vec*r+n*h for vec in flat] for r,h in
                      ((.0015,.00149),(.00132,.00131),(.00132,.00061))])
        _sweep(k,'Roof stud',ascent,pin,rings,closed=True)
        k.mesh('Recess',rings[-1],[tuple(range(24))],dark,ascent)
    # Pinched binding at the angle where the two black skins fold together.
    # Its two flanges lie on the actual planes, wherever the liner overlaps.
    corner=_aperture(1)[0]
    joint=(corner-a).normalized()
    width=(t-a)-joint.dot(t-a)*joint
    width.normalize()
    foot=Vector(FOLD)-a
    down=(foot-foot.dot(joint)*joint).normalized()
    mid=(width+down).normalized()
    rows=[]
    for j in range(31):
        x=.003+j*.0043
        p=a+x*joint
        wave=.00011*sin(136*x)+.000045*cos(355*x)
        rows.append([p+width*(.008+wave)-mid*.00048,p+width*.006+mid*.00071,
                     p+width*.0026+mid*.00114,p+mid*(.00220+wave),
                     p+down*.0027+mid*.00124,p+down*.0065+mid*.00058,
                     p+down*(.0078-wave)-mid*.0006])
    _sweep(k,'Corner binding',ascent,dark,rows)


def _inner_folds(k,ascent):
    """Light trap beneath Panel 4 and the narrow black overlap visible
    from above the left sill. Neither carries instrument markings.
    """
    graphite=k.mat('Backing flange','555551',.35,.52,noise=467,bump=.000047)
    seal=k.mat('Fabric binding','38383A',.09,.64,noise=525,bump=.000073)
    pin=k.mat('Blackened rivet','787872',.51,.38,noise=405,bump=.000032)
    # Follow the slope at the back of the guidance chassis.
    z=4.3465
    root=Vector((-.089,-1.8935-.64*(z-4.29),z))
    normal=Vector((0,1,.64)).normalized()
    across=Vector((1,0,0))
    down=normal.cross(across)
    rows=[]
    for i in range(27):
        x=-.026+.002*i
        wave=.00011*sin(i*.51)+.00006*cos(i*1.3)
        rows.append([root+x*across+down*(d+wave)+h*normal for d,h in [
            (-.014,-.00024),(-.013,.00043),(-.0043,.00057),(-.0035,.00086),
            (-.0029,.00139),(-.0024,.00155),(-.001,.00138),(0,.00047),
            (.00018,-.00037)]])
    _sweep(k,'Hatch overlap',ascent,graphite,rows)
    p=root-.0084*down+.0008*normal
    k.cyl('Overlap rivet',p,.00335,.0013,pin,ascent,normal.to_track_quat('Z','Y'),
          n=24,bevel=.00055)
    # The return at the lower left is behind the bolted frame. A small
    # compressed welt rather than another exposed set of mounting bolts.
    b=_aperture(1)[2]
    d=Vector((1.137,-1.711,4.78))
    c=Vector((.478,base.SWITCH_BOX[1]-.004,4.602))
    n=(d-b).cross(c-b).normalized()
    U=(d-c).normalized()
    V=U.cross(n).normalized()
    rows=[]
    for j in range(95):
        t=.436+j*.0057
        p=c.lerp(d,t)
        wobble=.00057*cos(44*t)+.00036*sin(116*t)
        fold=.00036*sin(82*t+.25)
        rows.append([p+V*(.041+wobble+w)+n*(h+fold) for w,h in [
            (-.009,-.001),(-.008,.00082),(-.005,.00163),(-.002,.0018),
            (.0002,.0030),(.0017,.00324),(.0031,.00250),(.004,.0005),(.0043,-.001)]])
    _sweep(k,'Sill overlap',ascent,seal,rows)


def _heads(k,ascent,s):
    """Low flush heads, set back from the outline. No spikes over the rulings."""
    metal=k.mat('Passivated heads','625E59',.70,.38,noise=435,bump=.000016)
    seal=bpy.data.materials[PREFIX+'.Pyromark']
    rng=random.Random(HULL_SEED+s)
    if s>0:
        metal=k.mat('Cadmium fastener','ABA79D',.59,.34,noise=397,bump=.000022)
        bezel=k.mat('Retainer ring','908A7F',.72,.38,noise=488,bump=.000023)
    for h in BEZEL_HEADS:
        z=h+rng.uniform(-.0008,.0008)
        w=.0185+rng.uniform(-.00068,.00032)
        p=_outer(s,z,w,.00123)
        xx=(_outer(s,z,w+.01)-_outer(s,z,w)).normalized()
        zz=(_outer(s,z,w,.01123)-p).normalized()
        yy=zz.cross(xx)
        angle=rng.uniform(0,pi)
        u=cos(angle)*xx+sin(angle)*yy
        v=zz.cross(u)
        rot=Matrix((u,v,zz)).transposed().to_quaternion()
        k.cyl('Collar',p,.0042,.00128,seal,ascent,rot,n=18,bevel=.00034)
        if s>0:
            k.cyl('Pressed washer',p+zz*.00044,.00432,.00069,bezel,ascent,rot,
                  n=28,bevel=.00019)
        k.cyl('Cap',p+zz*.00084,.00336,.00155,metal,ascent,rot,n=20,bevel=.00062)
        k.box('Drive',p+zz*.00163,(.0047,.00065,.00006),seal,ascent,rot)


# Top of the little platform and one ladder rail are seen between the
# edge of the hatch and the last few marks of the LPD in S5.
def _treads(k,descent):
    """One folded section shared by all the corrugations."""
    ribs=[ob for ob in descent.children if _label(ob)=='Corrugation']
    m=ribs[0].data
    metal=k.mat('Tread alloy','C0C1B9',.67,.38,noise=258,bump=.000024)
    # Two small anti-slip beads above the web. The roll at each shoulder
    # returns some light from the soil, even in the shade of the cabin.
    half=[(.0132,-.0056),(.0122,-.005),(.0109,-.0042),
          (.0098,-.0030),(.0095,.0019),(.00875,.0037),
          (.0075,.0046),(.0064,.0054),(.0050,.0056),
          (.0045,.00532),(.0041,.00485),(.0036,.00474),(.0028,.00491),
          (.0018,.00542)]
    profile=[(-y,z) for y,z in half]+[(0,.0056)]+half[::-1]
    profile.extend([(.0132,-.0062),(-.0132,-.0062)])
    rows=[[(x,y,z) for y,z in profile] for x in (-.403,.403)]
    n=len(profile)
    # Lateral extrusion, positive normals on the upward faces.
    faces=[(i,i+n,((i+1)%n)+n,(i+1)%n) for i in range(n)]
    faces.extend([tuple(range(n)),tuple(reversed(range(n,n*2)))])
    m.clear_geometry()
    m.from_pydata(rows[0]+rows[1],[],faces)
    m.materials[0]=metal
    for face in m.polygons[:n-3]: face.use_smooth=True
    m.update()
    for j,ob in enumerate(sorted(ribs,key=lambda o:o.location.y)):
        ob.location.z+=.00008*sin(j*.61+2.1)
    for ob in descent.children:
        if _label(ob) in ('Porch edge','Porch nosing'):
            ob.data.materials[0]=bpy.data.materials[PREFIX+'.Skin 2024']


def _porch(k,descent):
    _treads(k,descent)
    band=bpy.data.materials[PREFIX+'.Nickel blanket']
    fast=bpy.data.materials[PREFIX+'.Skin 2024']
    basefilm=bpy.data.materials[PREFIX+'.Kapton 5mil']
    oxide=k.mat('Angle clips','77756D',.71,.38,noise=412,bump=.000026)
    gasket=bpy.data.materials[PREFIX+'.Pyromark']
    for s in (1,-1):
        # One turned edge has lifted at the entry end, restrained by the
        # corner clip. The copper foil only just clears the angle below it.
        rows=[]
        for j in range(PORCH_ROWS):
            t=j/(PORCH_ROWS-1)
            y=-3.048+1.118*t
            crease=abs(sin(71*t+sin(t*29+s)+s))-.62
            bent=(.0047 if s>0 else .00105)*max(0,1-abs(t-.094)/.054)**1.7
            dx=.00115*crease+.00038*sin(139*t+s)+bent*.54
            dz=.00158*sin(63*t+.27+s)+.00051*sin(139*t)+bent
            stations=((.404,3.431,.0),(.410,3.432,.1),(.412,3.428,.33),
                      (.413,3.409,.91),(.4162,3.394,1.),(.4165,3.383,1.),
                      (.4145,3.378,.88),(.411,3.375,.5),(.402,3.373,.1))
            rows.append([(s*(x+a*dx),y,z+a*dz) for x,z,a in stations])
        _sweep(k,'Turned porch wrap',descent,basefilm,rows)
        # Folded saddle clips wrap the round edge and lap the rib ends.
        for i,y in enumerate(PORCH_CLIPS):
            w=.028 if i==0 else .018
            arc=[(.398+.0174*cos(i*pi/16),3.45+.0174*sin(i*pi/16)) for i in range(17)]
            arc=[(.413,3.398),(.4156,3.414)]+arc+[(.377,3.455),(.346,3.4573),(.343,3.454)]
            rows=[]
            for offset in (-w*.5,-w*.5+.0015,w*.5-.0015,w*.5):
                dh=.00055 if abs(offset)<w*.5 else -.0006
                rows.append([(s*x,y+offset,z+dh) for x,z in arc])
            ob=_sweep(k,'Saddle',descent,oxide,rows)
            m=ob.modifiers.new('HULL_stock','SOLIDIFY')
            m.thickness=.0012
            m.offset=0.
            k.cyl('Tread washer',(s*.359,y,3.4586),.0077,.0018,gasket,descent,n=16)
            k.cyl('Tread head',(s*.359,y,3.4600),.0058,.0026,fast,descent,n=12,bevel=.0008)
            k.box('Tool slot',(s*.359,y,3.46134),(.008,.00138,.00017),gasket,
                  descent,(0,0,1.11*s+i*.734))
            k.rod('Apron pin',(s*.411,y,3.416),(s*.419,y,3.416),.0055,fast,descent,n=12)
        k.cyl('End closure',(s*.398,-3.050,3.45),.01635,.004,fast,descent,
              (pi/2,0,0),n=24,bevel=.0011)
        k.cyl('Roll pin',(s*.398,-3.052,3.450),.0063,.001,gasket,descent,
              (pi/2,0,0),n=12)
        # Nickel corners where the nosing has been swaged on.
        k.rod('Nosing lap',(s*.355,-3.052,3.45),(s*.384,-3.052,3.45),.0149,band,descent,n=24)


def _porch_corner(k,descent):
    """Swaged trim where the commander's side rail meets the first tread.
    The glancing view shows the rolled seam, the heel of the corner shoe and
    the gap between the shoe and the first saddle.
    """
    skin=k.mat('Porch trim','B7B9B3',.86,.27,noise=368,bump=.000022)
    dark=k.mat('Anchor recess','4B4640',.44,.48,noise=307,bump=.00003)
    # The short radiused cornerpiece turns from the side onto the nosing.
    # Keep the small radius under the strip to avoid a sharp square tooth.
    path=[(.398,-3.026,0.),(.398,-3.027,0.),(.398,-3.035,0.)]
    for i in range(15):
        a=i*pi/28
        path.append((.382+.016*cos(a),-3.036-.016*sin(a),a))
    path.extend([(.375,-3.052,pi/2),(.371,-3.052,pi/2),(.370,-3.052,pi/2)])
    rows=[]
    for j,(x,y,a) in enumerate(path):
        f=j/(len(path)-1)
        row=[]
        for i in range(29):
            angle=-1.04+i*.119
            r=.0175+.00031*cos(46*f+angle*3)+.00023*sin(18*f-9*angle)
            r+=.0012*max(0.,1-abs(i-13)*.48)
            if j in (0,len(path)-1):
                r-=.0013
            row.append((x+r*cos(angle)*cos(a),y-r*cos(angle)*sin(a),
                        3.450+r*sin(angle)))
        rows.append(row)
    shoe=_sweep(k,'Porch corner shoe',descent,skin,rows)
    m=shoe.modifiers.new('HULL_Folded sheet','SOLIDIFY')
    m.thickness=.00064
    m.offset=0.
    # A folded end of the amber wrap lies against the outer wall. Placed
    # under compression just inboard of the first apron pin.
    rows=[]
    for j in range(44):
        t=j/43
        y=-3.042+.145*t
        offset=.00107*sin(33*t+.8*sin(11*t))+.00033*cos(76*t)
        press=min(1.,10*t,(1-t)*10,abs(y+3.008)*150)
        row=[]
        for x,z,w in ((.411,3.424,0),(.416,3.426,.6),(.418,3.424,1.),
                      (.4186,3.420,1.),(.4172,3.416,.77),(.416,3.412,.42),(.412,3.410,0)):
            row.append((x+w*(offset*press-.0028*(1-press)),y,z+w*offset*.42))
        rows.append(row)
    _sweep(k,'Bent tape end',descent,bpy.data.materials[PREFIX+'.Kapton 2mil'],rows)
    # A dark compressed insert captures the rolled tube under the shoe.
    k.rod('Nose liner',(.382,-3.035,3.449),(.397,-3.050,3.449),
          .0143,dark,descent,n=20)


def _ladder(k):
    """Rung attachments and short return on the formed channels."""
    front=bpy.data.objects[PREFIX+'.Front primary']
    dark=bpy.data.materials[PREFIX+'.Jet alloy']
    metal=bpy.data.materials[PREFIX+'.Skin 2024']
    for rail in (ob for ob in front.children if _label(ob)=='Ladder rail'):
        x=rail.location.x
        s=1 if x>0 else -1
        k.box('Rail fold',(x+s*.012,-.214,-1.256),(.005,.019,1.913),
              dark,front,bevel=.002)
        z0=rail.location.z-.9635
        k.box('Rail end',(x,-.201,z0+.021),(.031,.048,.041),metal,front,bevel=.0035)
        k.box('Channel end',(x,-.201,z0),(.019,.034,.0017),dark,front,bevel=.0007)
        for ob in front.children:
            if _label(ob)!='Rung': continue
            y,z=ob.location.yz
            k.rod('Rung bezel',(x+s*.013,y,z),(x+s*.0155,y,z),.0123,dark,front,n=18)
            k.rod('Peened rivet',(x+s*.015,y,z),(x+s*.018,y,z),.0084,metal,front,n=12,r2=.0070)


def _heater_returns(k,ascent):
    """A short folded contact tab at each lower edge, not another bus bar.
    The tab disappears under the external shoe at the end of the bevel.
    Pick up the installed heater at the *outside* pane.
    """
    silver=k.mat('Tinned return','B7B6AB',.84,.35,noise=265,bump=.000016)
    carbon=bpy.data.materials[PREFIX+'.Pyromark']
    for s,t in HEATER_TAPS:
        a,b,c=(_signed(v,s) for v in base.LM_WINDOW)
        normal=s*(b-a).cross(c-a).normalized()
        edge=(c-b).normalized()
        down=edge.cross(normal)*s
        p=b.lerp(c,t)
        q=_aperture(s)[1].lerp(_aperture(s)[2],t)
        foot=_signed((.478,base.SWITCH_BOX[1]-.004,4.602),s).lerp(
            _signed((1.137,-1.711,4.78),s),t)
        dest=q.lerp(foot,.095)
        # Folded around the lip, slight dog-leg, crimped to the terminal.
        path=[p+normal*.00305+down*.00162,
              p+normal*.0059+down*.0022, p+normal*.012+down*.0033,
              q.lerp(p,.21)+down*.00096+edge*.0009*s,
              q+normal*.0006+edge*.0015*s, dest+normal*.00075+edge*.0021*s]
        rows=[]
        for j,pt in enumerate(path):
            w=.00365+.00022*sin(s*.89+j*1.2)
            rows.append([pt+edge*di+normal*dj for di,dj in (
                (-w,.00011),(-w+.00055,0),(w-.00051,0),(w,.00008),
                (w,-.00032),(-w,-.00032))])
        _sweep(k,'Heater return',ascent,silver,rows,closed=True,smooth=False)
        seat=dest+edge*.0021*s
        k.rod('Insulator',seat-.0015*normal,seat+.00056*normal,.0054,carbon,ascent,n=16)
        k.rod('Eyelet',seat+.00035*normal,seat+.00143*normal,.0025,silver,ascent,n=16)


def _dull_spot():
    """A thumb-sized dull patch in the finish under the hatch lip.
    Local coordinates in the bezel. No separate decal in the shadow.
    """
    m=bpy.data.materials['HULL_I.Anti-glare']
    tree=m.node_tree
    nodes=tree.nodes
    link=tree.links.new
    coord=next(n for n in nodes if n.type=='TEX_COORD').outputs['Object']
    pr=nodes['Principled BSDF']
    rough=pr.inputs['Roughness'].links[0].from_socket
    def node(kind,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    dv=node('VectorMath',-1120,-430)
    dv.operation='SUBTRACT'
    dv.inputs[1].default_value=(.252,-.0015,.434)
    link(coord,dv.inputs[0])
    shape=node('VectorMath',-932,-420)
    shape.operation='MULTIPLY'
    shape.inputs[1].default_value=(29.,78.,68.)
    link(dv.outputs[0],shape.inputs[0])
    length=node('VectorMath',-745,-420)
    length.operation='LENGTH'
    link(shape.outputs[0],length.inputs[0])
    noise=node('TexNoise',-910,-775)
    noise.inputs['Scale'].default_value=133
    noise.inputs['Detail'].default_value=3
    link(coord,noise.inputs[0])
    add=node('Math',-550,-440)
    add.operation='ADD'
    link(noise.outputs[0],add.inputs[0])
    link(length.outputs['Value'],add.inputs[1])
    mask=node('MapRange',-346,-447)
    mask.interpolation_type='SMOOTHSTEP'
    mask.inputs[1].default_value=.84
    mask.inputs[2].default_value=1.63
    mask.inputs[3].default_value=1.
    mask.inputs[4].default_value=0.
    link(add.outputs[0],mask.inputs[0])
    mix=node('MixRGB',-116,-408)
    mix.inputs[2].default_value=(.93,.93,.93,1.)
    link(mask.outputs[0],mix.inputs[0])
    link(rough,mix.inputs[1])
    link(mix.outputs[0],pr.inputs['Roughness'])


def _deflectors(descent):
    """A slight buckle shared by the black face and the bright backing.
    Keep the 47-degree edges pinned to the four original support frames.
    """
    frames=[o for o in descent.children if _label(o)=='Deflector']
    for frame,amp in zip(frames,GUARD_RIPPLE):
        guards=[o for o in frame.children if _label(o)=='Plume guard']
        inner,outer=sorted(guards,key=lambda o:len(o.data.vertices))
        wide=GUARD_COLS
        nrows=len(outer.data.vertices)//wide
        def buckle(row,col):
            u,v=col/(wide-1),row/(nrows-1)
            taper=sin(pi*u)*sin(pi*v)
            return amp*taper*(sin(35*u+23*v+sin(v*8))+.47*cos(38*v-16*u))
        vv=[]
        ff=[]
        for row in range(nrows):
            h=2*row/(nrows-1)
            a=min(int(h),1)
            for col in range(wide):
                idx=wide*row+col
                p0=inner.data.vertices[a*wide+col].co
                p1=inner.data.vertices[(a+1)*wide+col].co
                p=p0.lerp(p1,h-a)
                dx=buckle(row,col)
                p.x+=dx
                outer.data.vertices[idx].co.x+=dx
                vv.append(p)
                if row and col:
                    ff.append((idx-wide-1,idx-wide,idx,idx-1))
        m=inner.data
        m.clear_geometry()
        m.from_pydata(vv,[],ff)
        m.polygons.foreach_set('use_smooth',[True]*len(ff))
        m.update()
        outer.data.update()


def _gear_fittings(k):
    """Offset locks at the hinge pins. Stay within the hinge sweep and
    leave the large open triangles at each truss completely clear.
    """
    alloy=bpy.data.materials[PREFIX+'.Skin 2024']
    steel=bpy.data.materials[PREFIX+'.Jet alloy']
    nickel=bpy.data.materials[PREFIX+'.Nickel blanket']
    pivot=Vector(shared.LM_HINGE)
    for label,s in LEG_FACES:
        group=bpy.data.objects[PREFIX+'.'+label+' gear']
        p=pivot+Vector((s*.137,0,0))
        end=p+Vector((-.006*s,.055,.059))
        k.rod('Retaining lug',p,end,.021,nickel,group,n=12,r2=.012)
        k.rod('Keeper pin',end-Vector((.026*s,0,0)),end+Vector((.014*s,0,0)),
              .0105,alloy,group,n=12)
        k.rod('Lock nut',end+Vector((.008*s,0,0)),end+Vector((.016*s,0,0)),
              .0131,steel,group,n=6)
        # Captive hairpin, wrapped against the lug so the leg can fold.
        k.tube('Lock wire',[end+Vector((.014*s,.005,.004)),
                            end+Vector((.014*s,-.003,.011)),
                            end+Vector((.015*s,-.012,.001)),
                            p+Vector((.013*s,.003,.029)),
                            p+Vector((.014*s,-.002,.020))],.00135,alloy,group)


def build():
    with base.collection("HULL"):
        lander = shared.eagle(PREFIX, folded=False, landed=False, glass=False)
        base.hull_open(lander)
        k=shared._Kit("HULL_I")
        ascent=bpy.data.objects[PREFIX+'.Ascent']
        descent=bpy.data.objects[PREFIX+'.Descent']
        _clear_console(lander)
        _fold_floor(lander)
        _front_braces(k,ascent)
        _hatch(lander,k)
        _sills(k,ascent)
        _spines(k,ascent)
        _pressed_return(k,ascent)
        _folded_tab(k,ascent)
        _roof_edge(k,ascent)
        _inner_folds(k,ascent)
        _porch(k,descent)
        _porch_corner(k,descent)
        _ladder(k)
        _heater_returns(k,ascent)
        _dull_spot()
        _deflectors(descent)
        _gear_fittings(k)
        # Pack the one shared foil height scan with the hardware.
        scan=bpy.data.images.get(PREFIX+'.acg_foil002.disp.jpg')
        if scan and not scan.packed_file:
            scan.pack()
