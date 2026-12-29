"""Fourth port on 001, June 1973. Local +X aft with x=0 at the last crown.
The monitor has its own coordinates: right, into the case, up. The bench's
first leg runs in +X of the fold frame, and its second leg runs down -Z.
All transforms and the phase of the pressure scan are keyed on the F timeline.
"""
import math as m
import random
import bpy
from mathutils import Vector as V, Matrix
import base
import shared
import craft

PFX = 'ALAMOS_'
SEED = 73063041
TRACK_X = (-.296, .400)
PICKUPS = 4
LACE_GROUPS = 2
TEES = 3
PLUGS = 12
PANEL_SCREWS = 22
HANDLE_X = (-.293, .132)
KNOBS = ((-.231,.043),(-.167,.043),(-.231,-.022),(-.167,-.022),(-.165,-.091))
# Grip radius, depth, flutes, index setting and cap on each shaft.
KNOB_FIT = ((.0195,.033,8,2.045,'oldIvory'), (.016,.025,9,1.507,'satin'),
            (.019,.027,11,.68,'bakelite'), (.0147,.030,9,-.77,'oldIvory'),
            (.016,.025,7,-1.73,'dural'))
SCREEN_W, SCREEN_H = .176, .131
LEVEL = .16
FOLD = .300
LENS_AT = .149
FOCAL = 1.014
AIM = m.radians(132.)
TRIM_RATIO = 120.
TRIM_ZERO = -19.
PANEL_ANGLE = m.atan2(-.87,.49)
ORIGIN = V((base.LANL,0,0))
MIRROR = V(base.SERVO) - ORIGIN
SCREEN = V(base.CRT) - ORIGIN
FOCUS_Z = MIRROR.z - FOCAL + FOLD - LENS_AT
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
ZERO = V((0,0,0))
TAU = m.tau
# F frame, azimuth error in degrees, elevation error in degrees.
TRACK_ERRORS = ((-28,-.09,.06),(98,.071,-.12),(145,.147,-.155),(158,-.025,.052),
                  (179,.028,-.031),(287,.115,-.076),(343.3,.083,.032),(343.7,-.19,.054),
                  (473,.064,.084),(497,.026,.051),(520,.117,.177),
                  (531,-.027,-.039),(545,.008,.008),
                  (619,-.059,-.042),(701,-.012,.057),(859,.11,.097))
# F frame, pressure-induced phase offset in radians.
PRESSURE = ((-8,-1.67),(106,.25),(142,1.72),(179,2.49),(287,4.85),
                (343.3,6.3),(343.7,7.6),(451,8.31),(490,9.06),(519,10.42),
                (551,12.60),(577,14.01),(648,15.16),(857,20.46))


# Each patch route has extra length for strain relief. Values are relative to
# the tube face in mm. The two short patch cords arc above the long returns.
PATCH_ROUTES = (
    [(-280,-22,135),(-303,-25,130),(-315,-27,110),(-319,-27,72),
     (-326,-33,-21),(-334,-36,-170),(-341,-49,-275),(-336,-56,-337),
     (-321,-65,-373),(-297,-72,-380),(-275,-75,-356),(-270,-63,-330),(-272,-52,-316)],
    [(-162,-25,152),(-138,-43,147),(-116,-51,155),(-101,-52,201),(-94,-43,211)],
    [(-123,-25,170),(-139,-21,171),(-157,-19,148),(-204,-35,119),(-252,-33,95),
     (-273,-22,58),(-295,-24,31),(-302,-20,-10),(-287,-18,-47),
     (-274,-20,-90),(-265,-24,-164),(-255,-30,-231),(-252,-39,-304),
     (-249,-47,-430),(-217,-60,-500),(-181,-69,-488),(-171,-74,-432),
     (-192,-72,-380),(-212,-68,-342),(-222,-52,-317)],
    [(-34,-29,105),(-13,-39,103),(2,-51,124),(-15,-59,155),
     (-76,-68,154),(-146,-79,154),(-214,-70,166),(-259,-54,185),(-275,-46,207)],
    [(-9,-29,144),(-43,-48,123),(-100,-61,95),(-203,-65,77),(-254,-68,61),
     (-279,-64,37),(-282,-71,-66),(-271,-71,-108),(-239,-87,-202),(-215,-110,-288),
     (-161,-139,-371),(-121,-144,-412),(-86,-132,-425),(-58,-116,-411),
     (-51,-83,-362),(-57,-53,-309)],
    [(111,-27,140),(135,-27,135),(148,-27,115),(151,-29,58),(151,-27,-76),
     (148,-13,-163),(147,-10,-204),(146,-14,-236),(139,-37,-301),
     (123,-53,-358),(97,-76,-364),(80,-67,-344),(77,-53,-320)])
PATCH_JACKS = ((-.273,-.312),(-.092,.212),(-.224,-.315),
               (-.276,.209),(-.058,-.305),(.077,-.320))


def data_object(name, data, parent, loc=(0,0,0), turn=(0,0,0)):
    ob = bpy.data.objects.new(PFX+name, data)
    bpy.data.collections['ALAMOS'].objects.link(ob)
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = turn
    if data is None:
        ob.empty_display_size = .022
    return ob


def axis(name, parent, loc, turn=(0,0,0)):
    return data_object(name, None, parent, loc, turn)


def finish_animation(owner, name):
    base.sequence(owner)
    action = owner.animation_data.action
    action.name = PFX+name
    for fc in base.action_curves(action):
        for p in fc.keyframe_points:
            p.handle_left_type = p.handle_right_type = 'AUTO_CLAMPED'


def make_materials():
    mats = {key:shared.finish(key, PFX+'Frame') for key in
            ('rack','loom','ink','alloy','steel','rubber','gasket','dark','well','paper','glass')}
    # Slight mismatches between the monitor case, machined stock and drawer faces.
    for k,col,metal,rough in [
        ('dials','#9B988B',.31,.427),
        ('pewter','#85827A',.34,.49), ('dural','#B7ADA0',.55,.29), ('linen','#D9D4BF',.04,.58),
        ('satin','#B4B1A8',.33,.354), ('leadgrey','#696E69',.21,.46),
        ('flex','#A8A08D',.012,.317), ('card','#DBD1B9',0,.71),
        ('webbing','#9F8C6B',0,.63), ('ochrePVC','#C09047',.018,.34),
        ('warmed','#8E745C',.025,.38), ('bias','#B5B7AD',.05,.325), ('rules','#66594C',.04,.59), ('anodized','#565D62',.43,.34),
        ('shell','#68737A',.25,.43), ('panel','#797979',.26,.47),
        ('drawer','#787773',.20,.488), ('ceramic','#DED2B4',.00,.335),
        ('bakelite','#17191B',.055,.237), ('copper','#AC7756',.78,.346), ('boot','#8F1E36',.13,.31),
        ('handle','#9E9991',.79,.27), ('brushed','#A6A5A2',.80,.32), ('polish','#CDCBC4',.89,.24),
        ('nickel','#B9B2A3',.81,.245), ('key','#595B57',.65,.41),
        ('skim','#BCC0BD',.97,.085), ('felt','#353234',.018,.84),
        ('rolled','#5D5B59',.40,.38), ('retainer','#8C8577',.58,.35),
        ('zinc','#A8B2A8',.38,.406), ('pointer','#B9AC8A',.47,.393), ('seal','#775640',.42,.48), ('sage','#81917E',.28,.392),
        ('cadmium','#C69850',.42,.357), ('ochre','#DBA050',.05,.44),
        ('oldIvory','#D8CB9F',.015,.43), ('tarnish','#605141',.58,.46),
        ('hammertone','#363939',.32,.48), ('fold','#5F655F',.16,.39),
        ('cloth','#454044',.015,.781), ('seamYarn','#A79A81',.027,.626),
        ('peel','#C6BBA3',.54,.342), ('rimOxide','#827462',.34,.542),
        ('coax','#686866',.04,.395), ('sleeve','#BFB392',.02,.57),
        ('lead','#302F32',.06,.46), ('lacquer','#333B3E',.42,.32),
        ('tape','#C9C4B1',0,.66), ('thread','#D1CCC2',0,.7)]:
        mats[k] = base._mat(PFX+k,col,metal,rough)
    varied = ('rack','panel','drawer','brushed','shell','rubber','ceramic','handle',
              'tape','lacquer','nickel','satin','anodized','dural','pewter','leadgrey','hammertone','fold','sage','zinc','cadmium','flex','card','dials')
    for i,k in enumerate(varied):
        craft.vary(mats[k], hue=.009, value=.105, rough=.096, scale=11., seed=12+i)
    cap = craft.principled(mats['bakelite'])
    cap.inputs['Coat Weight'].default_value=.32
    cap.inputs['Coat Roughness'].default_value=.21
    mats['console'] = shared.finish('rack',PFX+'Display')
    body = craft.principled(mats['console'])
    body.inputs['Base Color'].default_value = shared._linear('#777C7B')
    body.inputs['Coat Weight'].default_value = .045
    panel_patina(mats['console'])
    tape_shadow(mats['panel'])
    rubbed_metal(mats['dural'],(.24,.24,2.),370.,.11)
    rubbed_metal(mats['handle'],(4.,4.,.12),160.,.16)
    rubbed_metal(mats['dials'],(.15,.18,2.3),82.,.159)
    rubbed_metal(mats['zinc'],(.2,1.,2.5),85.,.183)
    rubbed_metal(mats['brushed'],(1.,1.,.093),347.,.14)
    return mats


def rubbed_metal(mat,axis,scale,amount):
    """Long polishing strokes vary the finish more than the metal colour."""
    p = craft.principled(mat)
    t = mat.node_tree
    coord = t.nodes.new('ShaderNodeTexCoord')
    coord.location = (-1010,-670)
    vec = t.nodes.new('ShaderNodeVectorMath')
    vec.operation = 'MULTIPLY'
    vec.location = (-824,-670)
    vec.inputs[1].default_value = axis
    t.links.new(coord.outputs['Object'],vec.inputs[0])
    wear = t.nodes.new('ShaderNodeTexNoise')
    wear.location = (-625,-670)
    wear.inputs['Scale'].default_value = scale
    wear.inputs['Detail'].default_value = 2.
    t.links.new(vec.outputs[0],wear.inputs['Vector'])
    old = p.inputs['Roughness']
    low = t.nodes.new('ShaderNodeMath')
    low.location=(-424,-670)
    low.operation='MULTIPLY_ADD'
    low.inputs[1].default_value = 2*amount
    low.inputs[2].default_value = -amount
    t.links.new(wear.outputs[0],low.inputs[0])
    mix = t.nodes.new('ShaderNodeMath')
    mix.operation='ADD'
    mix.location=(-220,-670)
    t.links.new(low.outputs[0],mix.inputs[0])
    if old.is_linked:
        t.links.new(old.links[0].from_socket,mix.inputs[1])
    else:
        mix.inputs[1].default_value = old.default_value
    t.links.new(mix.outputs[0],old)


def panel_patina(mat):
    """Wear is concentrated along the handle rails going past the latches.
    Re-use the original paint as the base, vary it only around the hands."""
    p = craft.principled(mat)
    t = mat.node_tree
    co = t.nodes.new('ShaderNodeTexCoord')
    xy = t.nodes.new('ShaderNodeSeparateXYZ')
    t.links.new(co.outputs['Object'],xy.inputs[0])
    dist = craft._math(t,'ABSOLUTE',craft._math(t,'ADD',xy.outputs['X'],.0805))
    grip = craft._math(t,'ABSOLUTE',craft._math(t,'SUBTRACT',dist,.2125))
    z = craft._math(t,'ABSOLUTE',xy.outputs['Z'])
    smear = craft._noise(t,23.,detail=3.,seed=4).outputs['Fac']
    falloff = craft._math(t,'ADD',craft._math(t,'MULTIPLY',z,3.1),craft._math(t,'MULTIPLY',grip,10.1))
    mask = craft._math(t,'SUBTRACT',craft._math(t,'MULTIPLY',smear,1.76),falloff,True)
    color = craft._source(t,p.inputs['Base Color'])
    rubbed = craft._mix_color(t,craft._math(t,'MULTIPLY',mask,.71),color,shared._linear('#443E38'))
    rough = craft._math(t,'SUBTRACT',craft._source(t,p.inputs['Roughness'],'VALUE'),
                         craft._math(t,'MULTIPLY',mask,.132))
    t.links.new(rubbed,p.inputs['Base Color'])
    t.links.new(rough,p.inputs['Roughness'])


def tape_shadow(mat):
    """A torn-off tape legend on the power chassis. Duller gum at
    the edges, a little protected enamel still visible under the centre.
    Object coordinates keep the wear fixed under changes of framing.
    """
    graph=Shader(mat)
    p=craft.principled(mat)
    xyz=graph.add('TexCoord',0).outputs['Object']
    x,_,z=graph.add('SeparateXYZ',1,xyz).outputs
    def op(k,*args):return graph.calc(k,*args)
    def mult(a,b):return op('MULTIPLY',a,b)
    def shift(a,b,c):return op('MULTIPLY_ADD',a,b,c)
    def add(a,b):return op('ADD',a,b)
    dry=graph.noise(xyz,124.,3.4)
    wear=graph.noise(xyz,43.,2.9)
    u=add(x,.106)
    v=add(add(z,.183),mult(u,.086))
    edge=op('MAXIMUM',mult(op('ABSOLUTE',u),25.8),mult(op('ABSOLUTE',v),76.3))
    interrupted=add(edge,shift(dry,.78,-.38))
    footprint=graph.sat(shift(interrupted,-8.,8.6))
    clean=graph.sat(shift(interrupted,-4.7,3.81))
    torn=graph.sat(add(shift(u,19.,.40),shift(wear,2.55,-1.24)))
    strip=mult(mult(footprint,shift(wear,1.50,-.14)),shift(torn,.58,.21))
    gum=graph.sat(op('SUBTRACT',strip,mult(clean,.16)))
    base=craft._source(graph.tree,p.inputs['Base Color'])
    old=craft._mix_color(graph.tree,gum,base,shared._linear('#443933'))
    face=craft._mix_color(graph.tree,mult(clean,.21),old,shared._linear('#ACA191'))
    graph.link(face,p.inputs['Base Color'])
    r=craft._source(graph.tree,p.inputs['Roughness'],'VALUE')
    graph.link(add(r,mult(gum,.143)),p.inputs['Roughness'])


def basis(d):
    t = V(d).normalized()
    a = (Y if abs(t.y)<.91 else Z).cross(t).normalized()
    return a,t.cross(a)


def spline(points, steps=5):
    """Small-radius cable sweeps with specified strain relief tangents."""
    p = list(map(V,points))
    q = [p[0]*2-p[1]]+p+[p[-1]*2-p[-2]]
    out = []
    for a,b,c,d in zip(q,q[1:],q[2:],q[3:]):
        for j in range(steps):
            t = j/steps
            out.append(b+.5*t*((c-a)+t*((2*a-5*b+4*c-d)+t*(3*(b-c)+d-a))))
    return out+[p[-1]]


class Parts:
    """One mesh per serviceable assembly. No operators, linked data or state outside ALAMOS."""
    def __init__(self, name, parent, mats):
        self.name, self.parent, self.mats = name,parent,mats
        self.v, self.f, self.ix, self.sm, self.slots = [],[],[],[],{}

    def points(self, coords):
        start = len(self.v)
        self.v.extend(tuple(p) for p in coords)
        return list(range(start,len(self.v)))

    def face(self, loop, k, smooth=False):
        self.f.append(loop)
        self.ix.append(self.slots.setdefault(k,len(self.slots)))
        self.sm.append(smooth)

    def stitch(self, a, b, k, smooth=True):
        for i in range(len(a)):
            self.face((a[i-1],a[i],b[i],b[i-1]),k,smooth)

    def foil(self, contour, inward, k):
        # A chip of exposed stock or primer, bedded just through the paint.
        front = self.points(contour)
        back = self.points([V(pt)+inward for pt in contour])
        self.face(front,k)
        self.face(back[::-1],k)
        self.stitch(back,front,k,False)

    def box(self, pos, dim, k='rack', rot=None):
        p = V(pos)
        a,b,c = X,Y,Z
        if rot is not None:
            a,b,c = rot@X,rot@Y,rot@Z
        a,b,c = a*(dim[0]*.5), b*(dim[1]*.5), c*(dim[2]*.5)
        loops = [self.points([p-a-b+h,p+a-b+h,p+a+b+h,p-a+b+h]) for h in (-c,c)]
        self.face(loops[0][::-1],k)
        self.stitch(*loops,k,False)
        self.face(loops[-1],k)

    def turn(self, pos, normal, profile, k, n=24, closed=False, smooth=True):
        """Lathe. Stations are (distance along axle, radius[, surface from previous ring])."""
        p,t = V(pos),V(normal).normalized()
        a,b = basis(t)
        spokes = [a*m.cos(TAU*i/n)+b*m.sin(TAU*i/n) for i in range(n)]
        loops = [self.points([p+t*s[0]+r*s[1] for r in spokes]) for s in profile]
        for i in range(int(not closed),len(loops)):
            side = profile[i]
            self.stitch(loops[i-1],loops[i],side[2] if len(side)>2 else k,
                        smooth and abs(side[0]-profile[i-1][0])>1.e-6)
        if not closed:
            self.face(loops[0][::-1],k)
            self.face(loops[-1],k)

    def rod(self, p,q,r,k='alloy',n=16,r2=None):
        p,q = V(p),V(q)
        self.turn(p,q-p,[(0,r),((q-p).length,r if r2 is None else r2)],k,n,smooth=n>8)

    def pipe(self, path, r, k, n=9, rounded=0):
        pts = spline(path,rounded) if rounded else list(map(V,path))
        loops = []
        a = basis(pts[1]-pts[0])[0]
        for i,p in enumerate(pts):
            t = (pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            b = t.cross(a).normalized()
            a = b.cross(t)
            loops.append(self.points([p+r*(a*m.cos(TAU*j/n)+b*m.sin(TAU*j/n)) for j in range(n)]))
            if i: self.stitch(loops[-2],loops[-1],k)
        self.face(loops[0][::-1],k)
        self.face(loops[-1],k)

    def end(self, bevel=0, count=2):
        me = bpy.data.meshes.new(PFX+self.name)
        me.from_pydata(self.v,[],self.f)
        for k in self.slots:
            me.materials.append(self.mats[k])
        me.polygons.foreach_set('material_index',self.ix)
        me.polygons.foreach_set('use_smooth',self.sm)
        me.update()
        ob = data_object(self.name,me,self.parent)
        if bevel:
            mod = ob.modifiers.new(PFX+'Roundover','BEVEL')
            mod.width,mod.segments = bevel,count
            mod.limit_method = 'ANGLE'
            mod.harden_normals = True
            mod.use_clamp_overlap = True
        return ob


def feet(root,mats):
    b = Parts('AirframeShoes',root,mats)
    hard = Parts('ClampHardware',root,mats)
    f = base.FLOOR
    for x in TRACK_X:
        for y in base.TRACKS[1:3]:
            b.box((x,y,f+.007),(.144,.061,.014),'key')
            b.box((x,y,f+.021),(.114,.072,.017),'brushed')
            b.box((x,y,f+.032),(.075,.057,.01),'steel')
            for side in (-1,1):
                p = V((x+side*.046,y,f+.029))
                hard.rod(p,p+.003*Z,.011,'alloy')
                hard.rod(p+.002*Z,p+.011*Z,.008,'nickel',6)
        b.box((x,.046,f+.053),(.052,.838,.036),'alloy')
    b.end(.002)
    hard.end(.00055,1)


def rack(root,mats):
    feet(root,mats)
    f = base.FLOOR
    t = Parts('AngleFrame',root,mats)
    for y in (-.356,.445):
        for z in (f+.09,.608):
            t.box((.062,y,z),(.807,.035,.039),'rack')
        a = .041 if y<0 else -.330
        t.box(((a+.448)/2,y,.052),(.448-a,.035,.037),'rack')
        for x in (.056,.421):
            t.box((x,y,-.007),(.036,.045,1.230),'rack')
            t.box((x-.014,y-.019,-.007),(.03,.009,1.230),'alloy')
    for x in (.058,.422):
        for z in (f+.09,.052,.607):
            t.box((x,.044,z),(.041,.775,.037),'rack')
    t.box((.242,.042,.632),(.417,.831,.012),'shell')
    t.box((.254,.045,-.627),(.38,.766,.028),'shell')
    t.box((-.316,.445,-.003),(.035,.04,1.246),'rack')
    for z in (f+.09,.604):
        t.box((-.316,.045,z),(.037,.796,.027),'shell' if z>0 else 'alloy')
    t.box((-.316,.273,.052),(.037,.334,.035),'alloy')
    t.box((-.229,.119,.052),(.18,.026,.029),'key')
    # The azimuth plinth straddles two beams. Leave a passage for the amplifier cable.
    t.box((.022,0,.645),(.321,.27,.017),'brushed')
    for y in (-.102,.09):
        t.box((-.008,y,.622),(.279,.029,.032),'key')
    # Each riser couples the back of the optical extrusion to a flange on the rack.
    for z in (.604,.052):
        for x in (.237,.366):
            a = Matrix.Rotation(AIM,3,'Z')@V((x,-.155,z))
            t.box((a.x,(.449+a.y)*.5,z),(.028,.449-a.y,.029),'brushed')
    t.end(.0021)
    drawers(root,mats)
    frame_hardware(root,mats)


def drawers(root,mats):
    b = Parts('AmplifierRack',root,mats)
    # Four drawers are set into the rear half. Keep a large neutral field
    # in the view past the bench. Lighting in the S5 foreground is decisive.
    for z,h in ((.517,.155),(.253,.349),(-.072,.204),(-.391,.413)):
        b.box((.247,.029,z),(.316,.676,h),'lacquer')
        b.box((.084,.032,z),(.014,.693,h-.006),'shell' if z<0 else 'rack')
        for y in (-.295,.355):
            b.box((.072,y,z),(.012,.037,h-.008),'steel')
    b.box((.404,.03,-.003),(.018,.685,1.175),'key')
    b.box((.027,.044,-.63),(.046,.775,.029),'rack')
    b.end(.0017)
    b = Parts('AmplifierTrim',root,mats)
    for z in (.45,.015,-.197):
        b.box((.073,.020,z),(.014,.586,.008),'brushed')
    for z,n in ((.548,6),(.398,9),(-.267,7)):
        for j in range(n):
            b.box((.191,-.311,z-j*.011),(.154,.008,.006),'well')
        for x in (.107,.276):
            b.rod((x,-.308,z),(x,-.315,z),.0047,'brushed',8)
    b.end(.0009,1)
    # Receptacle for the azimuth lead. Its other end is built in beam coordinates.
    end = Matrix.Rotation(AIM,3,'Z')@V((-.115,.075,.534))
    o = V((.078,end.y,end.z))
    b = Parts('MotorSocket',root,mats)
    b.turn(o,-X,[(0,.023),(.007,.023),(.008,.019),(.019,.019),
                 (.021,.016,'brushed'),(.034,.016),(.035,.013,'key'),
                 (.044,.013),(.045,.009),(.058,.007,'lead')],'steel',20)
    b.end()


def frame_hardware(root,mats):
    b = Parts('ClipAngles',root,mats)
    h = Parts('FrameFixings',root,mats)
    def fixing(p,n):
        h.turn(p,n,[(0,.009),(.002,.009),(.002,.007),(.006,.007,'nickel')],'steel',8,False,False)
    for y in (-.356,.445):
        for z in (.604,-.628):
            if y>0 and z>0: continue
            b.box((-.340,y,z),(.009,.057,.044),'shell')
            for dy in (-.013,.013):
                fixing((-.344,y+dy,z),-X)
        for x in (.056,.421):
            s = -1 if y<0 else 1
            for z in (.597,.051,-.619):
                b.box((x,y+s*.023,z),(.065,.008,.065),'brushed')
                for dz in (-.018,.018):
                    fixing((x,y+s*.026,z+dz),Y*s)
    for z in (-.520,-.065,.232,.460):
        fixing((-.333,.444,z),-X)
    # Rolled lips, L stock and ends of the threaded tie rods.
    b.box((-.334,.058,.615),(.006,.724,.008),'brushed')
    b.box((-.334,.276,.039),(.005,.324,.009),'key')
    b.box((-.331,.424,.010),(.017,.008,1.192),'alloy')
    b.end(.00115)
    h.end()


def chassis(panel,mats):
    # Rotated nineteen-inch chassis in its own angle-iron cage, with one
    # slightly proud replacement drawer and dark reveals behind each lip.
    b = Parts('Chassis',panel,mats)
    b.box((-.086,.153,.014),(.430,.292,.427),'shell')
    for z,h,k,degrees in ((.025,.312,'console',0.),(.212,.054,'leadgrey',-.56),
                           (-.177,.080,'panel',.71)):
        b.box((-.086,.002,z),(.475,.011,h),k,Matrix.Rotation(m.radians(degrees),3,'Y'))
    for z in (.183,-.134):
        b.box((-.086,.006,z),(.470,.004,.014),'ink')
    b.box((-.086,.162,-.911),(.473,.312,.009),'brushed')
    for x in (-.313,.141):
        b.box((x,.028,-.334),(.018,.040,1.147),'alloy')
        b.box((x,.166,-.323),(.010,.277,1.164),'shell')
    for z,h,slide,k in ((-.32,.100,-.004,'drawer'),(-.476,.203,.001,'shell'),
                         (-.696,.225,0,'drawer'),(-.861,.09,.002,'rack')):
        b.box((-.086,.152+slide,z),(.432,.276,h),'lacquer')
        b.box((-.086,.009+slide,z),(.444,.012,h-.005),k)
    b.box((-.086,.160,-.213),(.435,.290,.030),'key')
    b.end(.0018)
    # Pair of return folds, shadow inside the louvres, differing face heights.
    b = Parts('DrawerReturns',panel,mats)
    b.box((-.086,.031,-.246),(.43,.012,.042),'well')
    for z,y in ((-.226,.005),(-.261,.007),(-.564,.002),(-.791,.004)):
        b.box((-.086,y,z),(.415,.009,.009),'key')
        b.box((-.086,y-.004,z+.003),(.414,.006,.002),'brushed')
    # Recess for the selectors. No protruding bezel beside the CRT throat.
    b.box((-.203,-.0045,-.025),(.141,.003,.203),'key')
    b.box((-.203,-.006,-.025),(.135,.002,.197),'dials')
    b.end(.0007)
    b = Parts('BottomVents',panel,mats)
    for row,z in enumerate((-.486,-.697)):
        for x in (-.286,.110):
            b.box((x,0,z),(.023,.013,.109),'key')
            for dz in (-.038,.038):
                b.rod((x,-.006,z+dz),(x,-.012,z+dz),.006,'nickel',8)
        for j in range(6):
            y = .002 if row==0 else .001
            x = -.089 if row==0 else -.18
            v = z+.066-j*.014
            wide = .296 if row==0 else .131
            b.box((x,y,v),(wide,.007,.007),'well')
    b.end(.00074,1)
    vent_pressings(panel,mats)


def vent_pressings(panel,mats):
    """Pressed louvers over the dark slots. Each end disappears
    back into the drawer face. Two adjacent lips have been dented.
    """
    b=Parts('VentLips',panel,mats)
    for row,(x0,y0,z0,span) in enumerate(((-.089,.004,-.420,.148),
                                          (-.180,.003,-.631,.0655))):
        for j in range(6):
            z=z0-.014*j
            corners=[-.005,-.0035,-.001, .005]
            stations=[-span+d for d in corners]+[-span+span*2*u/11 for u in range(1,11)]
            stations+=[span-d for d in reversed(corners)]
            for i,x in enumerate(stations):
                f=(.04,.4,.84,1.)[min(3,i,len(stations)-1-i)]
                dent=0.
                if row==0 and j in (3,4):
                    dent=max(0.,1.-abs(x-.073)/.043) * (.86 if j==3 else .41)
                reach=f*(1.-dent*.67)
                profile = ((.0005,.007),(-.001,.008),(-.006,.007),(-.010,.0043),
                           (-.011,.001),(-.0098,.0006),(-.0087,.0035),(-.004,.0058),
                           (.0005,.0057))
                ids=b.points([(x0+x, y0+d*reach, z+h+.003*dent) for d,h in profile])
                if i:
                    for r in range(len(ids)):
                        k='shell' if row==0 else 'drawer'
                        if r in (5,6): k='key'
                        if r==4 and j in (1,4) and not row:
                            k='brushed' if j==4 and x>.03 else 'zinc'
                        b.face((prev[r-1],prev[r],ids[r],ids[r-1]),k,r in (2,3,4))
                else: b.face(ids[::-1],'shell')
                prev=ids
            b.face(ids,'shell')
    b.end()
    b=Parts('DrawerKeepers',panel,mats)
    # Short flat latches, including the darker, wire-locked replacement.
    for i,(x,z,a) in enumerate(((-.286,-.486,-.11),(.11,-.486,.21),
                               (-.286,-.697,.01),(.11,-.697,-.04))):
        o=V((x,-.0062,z-.025))
        rot=Matrix.Rotation(a,3,'Y')
        b.turn(o,-Y,[(0,.009),(.006,.010),(.008,.007),(.012,.006)],
                    'steel' if i==1 else 'brushed',14)
        b.box(o+rot@(Z*.025-Y*.009),(.014,.006,.052),'lacquer' if i==1 else 'anodized',rot)
        b.box(o+rot@(Z*.053-Y*.014),(.018,.015,.013),'key' if i==1 else 'zinc',rot)
        b.box(o+rot@(Z*.052-Y*.020),(.011,.005,.009),'satin',rot)
        if i==1:
            b.pipe([o+Z*.064-Y*.005,o+Z*.055-Y*.022-X*.003,
                    o+Z*.024-Y*.018+X*.014,o+Z*.002-Y*.014+X*.015,
                    o-Z*.011-Y*.004],.00168,'sleeve',8,4)
    b.end(.0011)


def panel_screws(panel,mats):
    b = Parts('QuarterTurns',panel,mats)
    rng = random.Random(SEED)
    pos = [(x,z) for x in (-.310,.137) for z in (-.155,-.204,-.119,.010,.166,.212)]
    pos += [(x,z) for x in (-.115,.115) for z in (-.105,.012,.103)]
    pos += [(-.282,.170),(.056,.170),(-.293,-.311),(.121,-.311)]
    assert len(pos)==PANEL_SCREWS
    for i,(x,z) in enumerate(pos):
        p = V((x,-.00325 if z>-.22 else -.0009,z))
        d = .0043 if i<12 else .0037
        b.turn(p,-Y,[(0,d*1.37),(.0006,d*1.37),(.001,d*1.1),(.001,d,'key'),
                      (.0023,d),(.0033,d*.84)],'key' if i in (3,19) else 'nickel',12)
        a = rng.random()*m.pi
        b.box(p-Y*.00333,(1.55*d,.00023,.0011),'dark',Matrix.Rotation(a,3,'Y'))
        if i==3:
            b.box(p-Y*.00333,(1.55*d,.00023,.0011),'dark',Matrix.Rotation(a+1.571,3,'Y'))
    b.end()


def handles(panel,mats):
    b = Parts('GrabIrons',panel,mats)
    rng = random.Random(SEED+2)
    for i,x in enumerate(HANDLE_X):
        high,low = .108-i*.0018,-.095-i*.0031
        reach = .050+i*.002
        radius = .017-i*.002
        for z in (high,low):
            b.turn((x,-.003,z),-Y,[(0,.012),(.001,.012),(.001,.011),(.003,.011,'nickel'),
                   (.005,.009),(.005,.0071),(.011,.0071)],'key',24)
        path = [(x,-.009,high)]
        for j in range(8):
            a = j*m.pi/14
            path.append((x,radius-reach-radius*m.sin(a),high-radius+radius*m.cos(a)))
        for j in range(8):
            a = j*m.pi/14
            path.append((x,radius-reach-radius*m.cos(a),low+radius-radius*m.sin(a)))
        path.append((x,-.009,low))
        b.pipe(path,.0066,'handle',24)
        # On the outward curve chrome goes cloudy in the palm and is
        # scoured back to the nickel along a narrow strip. Give the two
        # rods different amounts of old plating on the thumb side.
        def plate(z,h,r=.00678):
            return V((x+r*m.sin(h),-reach-r*m.cos(h),z))
        for start,length,a,wide,surf in [
                 (.011-i*.042,.058-i*.012,-.16,.63,'brushed'),
                 (-.049+i*.103,.022,.13,.38,'tarnish'),
                 (-.057+i*.015,.031,.48,.28,'key'),
                 (.001+i*.022,.026,-.64,.31,'polish')]:
            for n in range(10):
                t=n/9
                z=start+length*t
                w=wide*(.048+m.sin(t*m.pi)**.66)*rng.uniform(.67,1.14)
                h=a+.13*m.sin(3.1*t)+rng.uniform(-.11,.11)
                ids=b.points([plate(z,h+w*j/3) for j in range(-3,4)]
                          +[plate(z,h+w*j/3,.00627) for j in range(3,-4,-1)])
                if n: b.stitch(old,ids,surf,True)
                else: b.face(ids[::-1],surf)
                old=ids
            b.face(ids,surf)
        # Longitudinal scuff tracks at thumb height and a few transverse
        # nicks below the crook. Keep them embedded in the bent rod.
        for j in range(10):
            a = rng.uniform(-1.43,1.28)
            z = rng.uniform(-.049,.057)
            pts=[]
            for t in range(5):
                h = a+rng.uniform(-.025,.025)+t*(.006 if j<7 else .052)
                pts.append((x+.00653*m.sin(h),-reach-.00653*m.cos(h),
                            z+t*(.0047 if j<7 else .00055)))
            b.pipe(pts,rng.uniform(.00017,.00041),'polish' if j%3 else 'key',5)
    b.end()


def selector_escutcheon(panel,mats):
    # A folded guard with turned lips around the shaft bushings. Leave
    # the lower corner open to reach the two insulated binding posts.
    b = Parts('SelectorGuard',panel,mats)
    b.box((-.202,-.0077,.074),(.129,.004,.0035),'brushed')
    for x,z,h in ((-.268,.008,.130),(-.136,-.025,.194)):
        b.box((x,-.009,z),(.005,.009,h),'anodized')
        b.box((x,-.014,z),(.004,.003,h),'satin')
    for x,z,w in ((-.202,-.056,.130),(-.164,-.124,.056)):
        b.box((x,-.010,z),(w,.007,.004),'anodized')
        b.box((x,-.014,z+.001),(w,.002,.003),'brushed')
    for x,z in ((-.263,.068),(-.145,-.115),(-.263,-.048),(-.145,.068)):
        b.rod((x,-.0067,z),(x,-.010,z),.0033,'key',8)
    b.end(.0009,2)


def selectors(panel,mats):
    selector_escutcheon(panel,mats)
    b = Parts('ScallopedSwitches',panel,mats)
    for i,(x,z) in enumerate(KNOBS):
        r,h,teeth,angle,cap = KNOB_FIT[i]
        k = ('oldIvory','ceramic','bakelite','sleeve','ceramic')[i]
        o = V((x,-.00695,z))
        skirt = r+.004
        b.turn(o,-Y,[(0,skirt),(.001,skirt),(.001,.012,'steel'),
                      (.004,.012,'nickel'),(.005,skirt),(.008,skirt),(.009,skirt-.001,'brushed')],
                      'lacquer',32)
        # Softly rounded flute shoulders. The gain control has a
        # moulded ivory top, the replacement has a longer white index.
        for j,(radius,y,scallop) in enumerate(((r*.93,.008,.085),(r,.011,.096),
                         (r,h-.004,.109),(r*.95,h-.001,.076),(r*.83,h,0.))):
            loop=[]
            for step in range(teeth*8):
                a = TAU*step/(teeth*8)
                rr = radius*(1.-scallop+scallop*m.cos(teeth*(a-angle)))
                loop.append(o+V((rr*m.cos(a),-y,rr*m.sin(a))))
            ids = b.points(loop)
            if j: b.stitch(prev,ids,k)
            else: b.face(ids[::-1],k)
            prev=ids
        b.face(ids,k)
        top = r*(.74 if i in (2,3) else .59)
        b.turn(o,-Y,[(h-.0003,top+.0004),(h+.0004,top,'key'),
              (h+.001,top-.0004),(h+.0017,top-.0011)],cap,26)
        d = V((m.sin(angle),0,m.cos(angle)))
        rot = Matrix.Rotation(angle,3,'Y')
        ink = 'linen' if i==2 else 'ink'
        b.box(o-.009*Y+d*(r+.0011),(.0035,.0005,.0037),'linen',rot)
        # The main gain switch has a tapered raised pointer moulded into
        # its cap. Leave polished metal caps on the fine controls.
        if i==0:
            pts = [o-(h+.00192)*Y+rot@V((u,0,v)) for u,v in
                   ((-.0045,-.008),(.0045,-.008),(.004,.003),
                    (.0013,.0155),(-.0013,.0155),(-.004,.003))]
            b.foil([p-.0025*Y for p in pts],.004*Y,'ceramic')
            b.box(o-(h+.00453)*Y+d*.008,(.0038,.0003,.015),'ink',rot)
        elif i==2:
            # Larger inlaid index on the newer black switch.
            b.box(o-(h+.0018)*Y+d*.004,(.0042,.00049,.017),'linen',rot)
            b.box(o-(h+.0012)*Y+d*.013,(.0046,.0027,.005),'satin',rot)
        elif i==3:
            b.box(o-(h+.00175)*Y+d*.0022,(.0036,.00038,.0139),'ink',rot)
        else:
            b.box(o-(h+.00175)*Y+d*(.47*top),(.0033,.00038,.91*top),ink,rot)
        spread = (13,9,7,9,11)[i]
        for j in range(-(spread//2),spread//2+1):
            a = j*4.18/(spread-1)
            b.box(o-.00017*Y+(skirt+.0037)*V((m.sin(a),0,m.cos(a))),
                  (.00165,.00028,.0052 if j%2==0 else .003),'ink',Matrix.Rotation(a,3,'Y'))
        if i in (0,3):
            # Two pen marks, running from the flat front of the skirt
            # across the engraved scale. Leave a gap at the shoulder and
            # a little feathering where the nib lifted off the metal.
            a = angle+(.13 if i==3 else -.065)
            d = V((m.sin(a),0,m.cos(a)))
            u = V((d.z,0,-d.x))
            def stroke(y,points):
                f = .001 if i==0 else -.001
                outline = [o+(skirt+.001*t)*d+f*q*u-y*Y for t,q in points]
                b.foil(outline if i==3 else outline[::-1],.00052*Y,'ink')
            stroke(.000465,[(.15,-2.3),(7,-2.16),(11,-1.45),(16,-1.92),
                            (17.6,-.46),(16.7,.04),(17.4,1.41),(11,2.07),
                            (4.1,2.91),(-.85,2.35)])
            stroke(.00916,[(-8,-2.33),(-2,-2.4),(-1.6,-1.46),
                           (-1.37,2.3),(-7.1,2.44),(-8.8,1.4)])
            if i==0:
                stroke(.000474,[(10.,-3.66),(12.,-4.47),(15.,3.16),(12.8,4.15)])
    b.end()


def red_sockets(panel,mats):
    b = Parts('InsulatedPosts',panel,mats)
    for i,x in enumerate((-.244,-.215)):
        o = V((x,-.0068,-.091+i*.0008))
        b.rod(o,o-.004*Y,.011,'nickel',8)
        b.turn(o,-Y,[(.003,.009),(.005,.011),(.009,.011),(.010,.009),
                   (.014,.009),(.016,.0116),(.024,.0116),(.026,.0105),
                   (.026,.0039),(.023,.0031)],'boot',24)
        b.rod(o-Y*.023,o-Y*.025,.0034,'well',14)
    b.end()


def cloth_label(panel,mats):
    # The tape tears along its weave, and the end nearest the hood starts
    # lifting. The hand-marked channel number is deliberately very small.
    b = Parts('ClothLabel',panel,mats)
    rng = random.Random(SEED+10)

    def surface(u,v,d=0):
        return (-.193+u,-.00394-max(u-.026,0)**2*59-d,.107+v+.088*u)
    for i in range(17):
        u = (i/16-.5)*.081
        loop = b.points([surface(u+(.0007*rng.random() if i in (0,16) else 0),
                                 (j/10-.5)*.022+rng.uniform(-.00064,.00064)) for j in range(11)])
        if i:
            for j in range(10): b.face((prev[j],loop[j],loop[j+1],prev[j+1]),'tape',True)
        prev=loop
    # Backing and torn edge of the half-millimetre cloth.
    front = list(b.v)
    offset = len(front)
    b.points([(x,y+.00052,z) for x,y,z in front])
    for face in list(b.f):
        b.face(tuple(j+offset for j in reversed(face)),'tape',True)
    outline = list(range(0,176,11))+list(range(176,186))+list(range(186,10,-11))+list(range(10,0,-1))
    b.stitch([i+offset for i in outline],outline,'tape',True)
    for path in [[(-.015,.004),(-.020,.0046),(-.022,-.004),(-.016,-.0043)],
                 [(-.012,.005),(-.013,-.004)], [(-.012,-.0004),(-.006,0)],
                 [(-.006,.004),(-.0065,-.0046)],
                 [(.008,.0025),(.012,.0047),(.0155,.0033),(.01,-.003),(.008,-.004)],[(.008,-.004),(.016,-.004)]]:
        b.pipe([surface(1.21*u,1.22*v,.00025) for u,v in path],.00081,'ink',5)
    b.end()


def control_banks(panel,mats):
    b = Parts('PassiveBanks',panel,mats)
    # Disconnected pilot sockets, unlit counters and swing toggles.
    for i,(z,x0) in enumerate(((.212,-.221),(-.176,-.016))):
        x = .053 if i==0 else -.203
        b.box((x,-.004,z),(.087,.006,.029),'key')
        b.box((x,-.008,z),(.079,.005,.022),'bakelite')
        b.box((x,-.011,z),(.059,.002,.016),'glass')
        for dx in (-.035,.035):
            b.rod((x+dx,-.011,z),(x+dx,-.013,z),.0022,'steel',10)
        for j in range(3 if i==0 else 2):
            xx = x0+.045*j
            o = V((xx,-.003,z))
            b.rod(o,o-Y*.003,.0107,'key',18)
            b.rod(o-Y*.002,o-Y*.007,.0085,'nickel',6)
            u = o-Y*.006
            v = o-Y*.028+Z*(.010 if j!=1 else -.010)
            b.rod(u,v,.0026,'nickel',10,.0039)
            b.rod(v+(u-v)*.39,v,.0041,'bakelite' if i==0 else 'nickel',12,.005)
            for s in (-1,1):
                b.box(o+Z*s*.0159-Y*.00072,(.013,.00045,.0022),'key')
        x = -.048 if i==0 else .093
        for dx in (-.014,.014):
            o = V((x+dx,-.002,z))
            b.turn(o,-Y,[(0,.008),(.007,.008),(.007,.006),(.010,.006,'ink'),(.011,.005,'ink')],'key',16)
    b.end(.00042,1)
    intake(panel,mats)


def intake(panel,mats):
    """The low stamped recess just below the bezel. The opening
    behind the dark blades is divided by one off-centre brace.
    """
    b=Parts('TubeVent',panel,mats)
    z=-.113
    for i,(w,h,y,k) in enumerate([
        (.178,.030,-.003,'rubber'),(.178,.030,-.005,'key'),
        (.177,.029,-.008,'brushed'),(.172,.028,-.010,'lacquer'),
        (.167,.027,-.011,'ink'),(.136,.023,-.011,'ink'),
        (.134,.022,-.009,'brushed'),(.131,.020,-.006,'key')]):
        ring=b.points([(x+.002,y,z+v+x*.009) for x,v in crt_boundary(w,h,4.4,60)])
        if i: b.stitch(prev,ring,k)
        else: b.face(ring[::-1],k)
        prev=ring
    b.face(ring,'well')
    for j in range(4):
        # A lip has been pushed in near one fastening.
        a=.44 if j!=2 else .13
        b.box((.002,-.0083,z-.007+j*.0048),(.129,.0058,.0024),
                  'anodized' if j==0 else 'lacquer',Matrix.Rotation(a,3,'X'))
    b.box((.031,-.0095,z),(.0049,.004,.021),'ink')
    for side in (-1,1):
        o=V((.002+side*.075,-.0106,z+.0009*side))
        b.turn(o,-Y,[(0,.006),(.001,.006),(.002,.0048),(.003,.0042),
                     (.003,.0028,'key')],'nickel' if side==1 else 'steel',14)
        b.rod(o-.002*Y,o-.0035*Y,.0023,'well',6)
    b.end()


# Inlaid contact legends. Single strokes in a 4 by 6 unit grid.
STROKES = {
    'A':('00 16 36 40','13 33'), 'B':('00 06 36 45 44 33 42 41 30 00','03 33'),
    'C':('45 36 16 05 01 10 30 41',), 'E':('40 00 06 46','03 33'),
    'F':('00 06 46','03 33'), 'G':('45 36 16 05 01 10 30 41 43 23',),
    'H':('00 06','40 46','03 43'), 'I':('06 46','26 20','00 40'),
    'L':('06 00 40',), 'N':('00 06 40 46',), 'O':('10 01 05 16 36 45 41 30 10',),
    'S':('45 36 16 05 04 13 33 42 41 30 10 01',), 'T':('06 46','26 20'),
    'U':('06 01 10 30 41 46',), 'V':('06 20 46',), 'X':('06 40','00 46'),
    'Y':('06 23 46','23 20'), '+':('03 43','21 25'), '-':('03 43',)}


def panel_marks(panel,mats):
    b = Parts('SwitchLegends',panel,mats)
    def legend(word,x,z,y=-.0035,h=.0048,reverse=False):
        unit = h/6
        if reverse:
            b.box((x,y-.0001,z),((len(word)*6+7)*unit,.00037,.009),'key')
            y-=.00033
        for i,ch in enumerate(word):
            for path in STROKES[ch]:
                pts = []
                for pos in path.split():
                    pts.append(V((x+(int(pos[0])+i*6-3*len(word)+1)*unit,
                                  y-.000075,z+(int(pos[1])-3)*unit)))
                for a,c in zip(pts,pts[1:]):
                    v = c-a
                    b.box((a+c)*.5,(unit*.86,.00024,v.length+.0003),
                          'drawer' if reverse else 'ink',Matrix.Rotation(m.atan2(v.x,v.z),3,'Y'))
    for i,word in ((0,'GAIN'),(1,'FOC'),(4,'V')):
        legend(word,KNOBS[i][0],-.117 if word=='V' else .014,y=-.007)
    legend('+',-.244,-.112,-.007,.0062)
    legend('-',-.215,-.112,-.007,.0062)
    legend('SYNC',.049,.12,reverse=True)
    legend('IN',-.276,.193)
    legend('EXT',-.092,.194)
    for i,word in ((0,'A'),(2,'B'),(4,'OUT'),(5,'SYNC')):
        legend(word,PATCH_JACKS[i][0],-.286,-.001,reverse=True)
    legend('TEST',-.017,-.202)
    legend('ON',.028,-.202)
    b.end()


def paint_wear(panel,mats):
    # Local spalls and rubs at drawer steps, screw runs and the latch side.
    b = Parts('HandledEdges',panel,mats)
    rng = random.Random(SEED+38)
    for x,z,span,angle in ((-.306,.2355,.018,.06),(-.261,-.129,.029,.02),
                           (.149,-.059,.037,m.pi*.49),(-.316,-.213,.022,.02),
                           (.082,-.130,.016,-.015),(-.111,-.209,.018,-.21)):
        d = V((m.cos(angle),0,m.sin(angle)))
        inside = V((-d.z,0,d.x))*(-1 if z>.20 else 1)
        for j in range(6):
            p = V((x,-.00364,z))+d*span*rng.random()+inside*.003*rng.random()
            width = rng.uniform(.00033,.0017)
            length = rng.uniform(.002,.008)
            arc = [(0.,.15),(.58,-.17),(1,0),(.87,.56),(.49,1),(.18,.74)]
            contour = [p+d*u*length+inside*w*width*rng.uniform(.53,1.44)
                       -Y*.000044*j for u,w in arc]
            b.foil(contour[::-1] if z>.20 else contour,.0007*Y,'alloy' if j%3==0 else 'key')
    for x,z in ((.138,.167),(-.309,-.12),(-.115,.10),(.135,-.203)):
        for i in range(6):
            a = rng.uniform(-1.2,.1)
            b.pipe([(x+.007*m.cos(a+j*.082),-.0036,z+.007*m.sin(a+j*.082))
                    for j in range(4)],.00017,'steel' if i%3 else 'alloy',5)
    b.end()


def controls(panel,mats):
    chassis(panel,mats)
    panel_screws(panel,mats)
    handles(panel,mats)
    selectors(panel,mats)
    red_sockets(panel,mats)
    cloth_label(panel,mats)
    control_banks(panel,mats)
    panel_marks(panel,mats)
    paint_wear(panel,mats)


def tee(b,x,z,tilt,throw):
    """BNC T with two arms on a common rotatable barrel."""
    o = V((x,-.0033,z))
    b.rod(o,o-Y*.0036,.010,'key',6)
    b.turn(o,-Y,[(.003,.007),(.006,.007),(.006,.008),(.014,.008,'satin'),
                  (.014,.006,'key'),(throw,.006)],'nickel',16)
    c = o-Y*throw
    d = V((m.cos(tilt),0,m.sin(tilt)))
    for s in (d,-d):
        b.turn(c,s,[(-.001,.006),(.008,.006),(.009,.007),
                    (.014,.007,'satin'),(.014,.005,'steel'),(.017,.005)],'polish',16)
    return [(c-.016*d,-d),(c+.016*d,d)]


def connector_shell(b,o,d):
    b.turn(o,d,[(0,.006),(.002,.0074),(.004,.0074),(.004,.007,'key'),
                (.011,.007,'satin'),(.011,.0079),(.014,.0079),(.015,.0069),(.016,.0045),
                (.019,.0045,'steel'),(.021,.004,'lead'),(.027,.0033,'lead')],'nickel',16)
    a,r = basis(d)
    for axis in (-a,a):
        b.rod(o+d*.007+axis*.006,o+d*.007+axis*.0073,.00136,'key',8)
    return o+d*.026


def patchbay(panel,mats):
    b = Parts('TeeAdapters',panel,mats)
    starts = []
    for x,z,a,length in ((-.219,.144,.14,.0187),(-.078,.138,-.65,.023),(.049,.143,-.04,.023)):
        starts += tee(b,x,z,a,length)
    assert len(starts)==TEES*2
    assert len(PATCH_JACKS)+len(starts)==PLUGS
    for i,((p,d),(x,z),middle) in enumerate(zip(starts,PATCH_JACKS,PATCH_ROUTES)):
        top = z>0
        q = V((x,-.0032 if top else -.0008,z))
        if not top:
            b.turn(q,-Y,[(0,.014),(.0016,.014),(.002,.012)],'key',24)
            b.rod(q-.0019*Y,q-.005*Y,.0105,'satin' if i!=2 else 'steel',6)
        else:
            b.rod(q,q-.002*Y,.0105,'key',6)
        b.rod(q-.001*Y,q-.009*Y,.006,'brushed',16)
        a = connector_shell(b,p,d)
        end = connector_shell(b,q-.007*Y,-Y)
        wp = [a]+[V(p)*.001 for p in middle]+[end]
        pts = spline(wp,5)
        line = Parts('Coax%02d'%(i+1),panel,mats)
        r = (.00291,.00248,.0032,.00255,.00327,.0025)[i]
        line.pipe(pts,r,('lead','warmed','gasket','bias','ochrePVC','lead')[i],10)
        if i==3:
            # A length of pale insulating sleeve is still on one adaptor.
            start = pts[0]
            n = (pts[4]-start).normalized()
            line.turn(start,n,[(-.001,.003),(.001,.0045),(.008,.0045),
                      (.009,.0041),(.012,.0034)],'sleeve',14)
        if i==2:
            # A pair of black rings over a faded identification sleeve at B.
            anchor = pts[-7]
            tangent = (pts[-5]-pts[-9]).normalized()
            line.turn(anchor,tangent,[(-.011,.003),(-.010,.0041),
                      (-.005,.0041),(-.003,.0041,'ink'),(.001,.0041),
                      (.003,.0041,'ink'),(.010,.0041),(.011,.003)],'tape',14)
        if i==4:
            # The sleeve goes over the worn bend where it rubbed on the return flange.
            mid = min(range(len(pts)),key=lambda j:abs(pts[j].z+.154))
            n = (pts[mid+1]-pts[mid-1]).normalized()
            a = pts[mid]
            line.turn(a,n,[(-.026,.0032),(-.025,.0053),(-.018,.0051),
                          (-.016,.0062),(-.010,.0057),(-.003,.0065),(.010,.0058),
                          (.015,.0061),(.021,.0051),(.023,.004),(.024,.0031)],'oldIvory',16)
            for low,high,r in ((-.017,-.011,.0064),(.010,.013,.00625)):
                line.rod(a+low*n,a+high*n,r,'lead',16)
            # Outer turn has started to lift away.
            u=(X-X.dot(n)*n).normalized()
            line.foil([a-.007*n-.006*Y,a-.004*n-.006*Y+.009*u,
                    a+.006*n-.011*Y+.014*u,a+.009*n-.006*Y],
                    .0006*Y,'sleeve')
        if i in (0,2,5):
            # Short shoulder of insulating tubing just behind the plug.
            p=pts[-1]
            t=(pts[-3]-p).normalized()
            line.turn(p,t,[(-.002,.003),(.001,.005),(.004,.0055),(.007,.005),
                    (.010,.0045),(.012,.0048),(.017,.0033)],'lead' if i else 'coax',12)
        cable=line.end()
        if i in (2,4): wire_flex(cable,i)
    b.end()


def wire_flex(cable,i):
    """Pin both plugs and retain the weight of the free loop. Two
    different lengths, hence two slightly different damped responses.
    """
    cable.shape_key_add(name=PFX+'Rest')
    key=cable.shape_key_add(name=PFX+'Bow',from_mix=False)
    owner=cable.data.shape_keys
    owner.name=PFX+'Flex'+str(i)
    key.slider_min=-1.
    def smooth(a,b,v):
        t=max(0,min(1,(v-a)/(b-a)))
        return t*t*(3-2*t)
    for pt in key.data:
        x,y,z=pt.co
        if i==2:
            w=smooth(.329,.502,-z)
            pt.co+=V((.0058,-.0048,.00053))*w
        else:
            w=smooth(.106,.345,-z)*smooth(.048,.101,-y)
            pt.co+=V((-.0057,-.0092,.0011))*w
    shift=i*.83
    for f in range(-25,868,4):
        q = f+shift
        pressure = (.46+.34*m.sin(q*.065)) * m.sin(q/(4.45 if i==2 else 6.41))
        key.value=pressure+.16*m.sin(q*.45+.9*i)
        key.keyframe_insert('value',frame=f)
    finish_animation(owner,'SuspendedLoop'+str(i))


def cord_clip(panel,mats):
    # One short return is secured to the bank's lower screw by a spring clip.
    b = Parts('CordClip',panel,mats)
    c = V((.147,-.010,-.204))
    d = V((-.021,0,-1)).normalized()
    b.turn(c,d,[(-.005,.004),(-.005,.0057),(.005,.0057),(.005,.004)],'steel',20,True)
    b.turn(c,d,[(-.0058,.0026),(-.0058,.0042),(.0058,.0042),(.0058,.0026)],'rubber',20,True)
    b.box((.138,-.004,-.204),(.018,.00135,.010),'brushed')
    b.box((.143,-.007,-.204),(.00135,.006,.010),'brushed')
    b.end(.00036,1)


def cable_lacing(panel,mats):
    # Lacquered cotton tied round compact bundles going into the rear chassis.
    # Two free tails are left at the last knots.
    for group in range(LACE_GROUPS):
        x = (-.261,-.166)[group]
        y = .055+group*.013
        b = Parts('LacedLoom%d'%group,panel,mats)
        if not group:
            path = [(x,y,.228),(x-.006,.042,.272),(x-.009,.047,.308),
                    (x-.011,.070,.329),(x-.008,.099,.319),(x-.006,.125,.293),
                    (x+.011,.158,.267),(x+.052,.224,.264),(x+.072,.266,.253),
                    (x+.072,.269,.217)]
        else:
            path = [(x,y,.228),(x-.004,.043,.252),(x-.001,.031,.281),
                    (x+.010,.040,.296),(x+.017,.069,.275),(x+.024,.117,.260),
                    (x+.043,.161,.264),(x+.057,.211,.254),(x+.071,.253,.248),
                    (x+.073,.258,.217)]
        centre=spline(path,5)
        for j in range(5):
            angle = j*TAU/5
            path = []
            for i,p in enumerate(centre):
                n = (centre[min(len(centre)-1,i+1)]-centre[max(0,i-1)]).normalized()
                u = n.cross(X).normalized()
                w = n.cross(u)
                phase = angle+i*.041-group*.7
                path.append(p+.00524*m.cos(phase)*u+.00524*m.sin(phase)*w)
            b.pipe(path,.00297,('loom','lead','tape','bias','gasket')[(j+group)%5],8)
        for pos in (centre[0],centre[-1]):
            o = V((pos.x,pos.y,.227))
            b.turn(o,Z,[(-.001,.014),(.003,.014),(.004,.011),(.008,.011),(.010,.008)],'key',12)
        for i in (4,10,16,23,30,40):
            d = (centre[i+1]-centre[i-1]).normalized()
            a,u = basis(d)
            ties=[]
            for j in range(25):
                t = TAU*j/12
                ties.append(centre[i]+(a*m.cos(t)+u*m.sin(t))*.00819+d*(j-12)*.000175)
            b.pipe(ties,.00108,'thread',6)
            if i==10:
                knot=centre[i]-.007*Y
                b.pipe([knot+.006*Y,knot-.006*Y+.002*Z,
                    knot-.012*Y-.004*Z-.002*X],.00189,'thread',7,4)
                tail=([(-.003,-.010,-.002),(-.018,-.030,-.003),
                      (-.025,-.049,-.022),(-.022,-.061,-.054),(-.013,-.067,-.076)]
                      if not group else [(-.003,-.010,-.002),(.005,-.022,-.009),
                      (.013,-.031,-.024),(.024,-.037,-.052)])
                b.pipe([knot+V(p) for p in tail],.00157,'thread',7,4)
        b.end()


def wiring(panel,mats):
    patchbay(panel,mats)
    cord_clip(panel,mats)
    cable_lacing(panel,mats)


class Shader:
    """Value graph laid out left to right, with a named keyable pressure trim."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.vert = {}

    def link(self,source,dest):
        if isinstance(source,(tuple,float,int)):
            dest.default_value = source
        else:
            self.tree.links.new(source,dest)

    def place(self,n,col):
        x = col*196
        y = self.vert.get(x,260)
        n.location = (x,y)
        self.vert[x] = y-(620 if n.type in ('TEX_NOISE','TEX_COORD') else 280)

    def add(self,kind,col,*args):
        n = self.tree.nodes.new('ShaderNode'+kind)
        self.place(n,col)
        for i,arg in enumerate(args):
            self.link(arg,n.inputs[i])
        return n

    def calc(self,op,*args):
        col = max(round(a.node.location.x/196) for a in args if not isinstance(a,(float,int)))+1
        n = self.add('Math',col,*args)
        n.operation = op
        return n.outputs[0]

    def sat(self,x):
        x.node.use_clamp = True
        return x

    def noise(self,co,scale,detail):
        n = self.add('TexNoise',1,co)
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']


def phosphor():
    # A pressure scan shifts the order of the fringes. Only a side of the field
    # is on this tube. The centre of curvature always stays well outside it.
    ma = base._mat(PFX+'EMIT_Fringes','#272D2C',.012,.255)
    ma.cycles.emission_sampling = 'NONE'
    g = Shader(ma)
    p = craft.principled(ma)
    p.inputs['Emission Strength'].default_value = LEVEL
    p.inputs['Specular IOR Level'].default_value = .105
    p.inputs['Coat Weight'].default_value = .031
    p.inputs['Coat Roughness'].default_value = .143
    co = g.add('TexCoord',0).outputs['Object']
    x,_,z = g.add('SeparateXYZ',1,co).outputs
    def plus(a,b): return g.calc('ADD',a,b)
    def times(a,b): return g.calc('MULTIPLY',a,b)
    def power(a,b): return g.calc('POWER',a,b)
    def shift(a,r,s): return g.calc('MULTIPLY_ADD',a,r,s)
    def sq(a): return times(a,a)
    # The lens and intensifier vignette the output. Taper a little more at
    # the foot and the right edge. No marks, graticule, or reticle.
    u = shift(x,2./SCREEN_W,.073)
    v = shift(z,2./SCREEN_H,-.063)
    mask = g.sat(shift(plus(power(sq(u),3.1),power(sq(v),3.1)),-1.79,1.165))
    bowl = g.sat(shift(plus(sq(u),sq(v)),-.42,1.04))
    stain = g.noise(co,24.,3.5)
    grain = g.noise(co,855.,2.)
    pool = g.sat(shift(stain,4.35,-1.68))
    field = times(mask,shift(bowl,.77,.23))
    # Uneven gain across the input field. Fixed grain and low-frequency haze
    # sit over the moving soft interference maxima.
    phase = g.add('Value',4)
    phase.name = 'Pressure'
    phase.label = 'Pressure scan / phase'
    for f,q in PRESSURE:
        phase.outputs[0].default_value = q
        phase.outputs[0].keyframe_insert('default_value',frame=f)
    # Slow, very slight fluctuation of the camera gain, independent
    # of scan and corrective slew. No pilot lamp or line strobe.
    signal = g.add('Value',4)
    signal.name='Vidicon'
    signal.label='Intensifier gain'
    for f in range(-31,868,3):
        signal.outputs[0].default_value=1.+.029*m.sin(.373*f+.57)+.016*m.sin(.607*f)
        signal.outputs[0].keyframe_insert('default_value',frame=f)
    # To first order, Fabry-Pérot phase varies with r squared.
    # A slight radial distortion in the raster. The smaller orders
    # run out through the upper left instead of completing a circle.
    warp = shift(plus(sq(u),sq(v)),.035,1.)
    radius_sq = plus(sq(plus(times(x,warp),.106)),sq(plus(times(z,warp),-.058)))
    phi = shift(radius_sq,503.,plus(phase.outputs[0],shift(stain,.76,4.72)))
    # Airy transmission through the etalon, 1/(1 + 13.4 sin²(phi/2)).
    # Low contrast near the edge of the photocathode.
    orders = g.calc('DIVIDE',1.,shift(g.calc('COSINE',phi),-6.7,7.7))
    haze = plus(shift(stain,.139,.087),times(grain,.115))
    gain = times(times(orders,shift(pool,.746,.114)),shift(grain,.36,.71))
    # A tracking error moves the illumination relative to the etalon.
    # Keep phase independent so the arc centres never follow a moving image.
    dx = g.add('Value',2)
    dz = g.add('Value',2)
    dx.name,dz.name = 'Cross field','Along field'
    for f,azimuth,elevation in TRACK_ERRORS:
        for n,d in ((dx,azimuth*2.64),(dz,-elevation*1.91)):
            n.outputs[0].default_value = d
            n.outputs[0].keyframe_insert('default_value',frame=f)
    # Patchy light reaching the photocathode shifts during the
    # correction. The two brighter patches never cover the entire field.
    a = plus(u,dx.outputs[0])
    b = plus(v,dz.outputs[0])
    def patch(x0,z0,w,h):
        r = plus(times(sq(plus(a,-x0)),1/(w*w)),times(sq(plus(b,-z0)),1/(h*h)))
        return g.sat(shift(r,-.90,1.17))
    weight = plus(patch(-.25,-.22,.79,.67),times(patch(.36,.30,.56,.654),.65))
    response = shift(weight,1.18,.18)
    brightness = plus(.019,times(signal.outputs[0],times(field,plus(haze,times(response,gain)))))
    tint = g.add('VectorMath',20)
    tint.operation = 'SCALE'
    tint.inputs[0].default_value = (.756,.813,.766)
    g.link(brightness,tint.inputs['Scale'])
    g.link(tint.outputs[0],p.inputs['Emission Color'])
    g.link(shift(stain,.121,.152),p.inputs['Roughness'])
    g.place(p,22)
    g.place(next(n for n in g.tree.nodes if n.type=='OUTPUT_MATERIAL'),24)
    finish_animation(g.tree,'PressureScan')
    return ma


def crt_boundary(w,h,p,n=88):
    for i in range(n):
        x,z = m.cos(TAU*i/n),m.sin(TAU*i/n)
        r = .5/(abs(x)**p+abs(z)**p)**(1/p)
        yield x*r*w,z*r*h


def glass_depth(x,z):
    # Seat the face down toward the operator and away from the side pane.
    return -.036+.073*x-.157*z+.74*x*x+1.03*z*z+16*(x*x+z*z)**2


def monitor(panel,mats):
    mats['glow'] = phosphor()
    b = Parts('Tube',panel,mats)
    centre = b.points([(0,glass_depth(0,0),0)])[0]
    for j in range(1,18):
        s = j/17
        loop = b.points([(x,glass_depth(x,z),z) for x,z in
                         crt_boundary((SCREEN_W+.005)*s,(SCREEN_H+.005)*s,5.7)])
        if j==1:
            for i in range(len(loop)):
                b.face((centre,loop[i-1],loop[i]),'glow',True)
        else:
            b.stitch(loop,prev,'glow')
        prev=loop
    aft = b.points([(x,.001,z) for x,z in crt_boundary(SCREEN_W+.005,SCREEN_H+.005,5.7)])
    b.stitch(aft,prev,'well')
    b.face(aft[::-1],'well')
    b.end()
    hood(panel,mats)


def hood(panel,mats):
    b = Parts('MonitorHood',panel,mats)
    # Profile stations are (outer width, height, depth, squareness,
    #                      fraction of glass sag, flare, finish).
    shape = [
        (.174,.128,-.021,5.7,1.,0,'rubber'),
        (.173,.127,-.0248,5.7,1.,0,'rubber'),
        (.175,.129,-.027,5.7,.94,0,'lacquer'),
        (.180,.134,-.030,5.8,.97,0,'retainer'),
        (.184,.138,-.031,5.9,.96,0,'rolled'),
        (.185,.140,-.036,6.2,.92,0,'rubber'),
        (.187,.142,-.039,6.3,.84,.035,'fold'),
        (.189,.144,-.042,6.4,.72,.12,'rolled'),
        (.190,.145,-.044,6.5,.64,.29,'ink'),
        (.209,.160,-.072,7.6,0,1,'felt'),
        (.212,.163,-.075,7.6,0,1,'rubber'),
        (.214,.165,-.0772,7.6,0,1,'rolled'),
        (.217,.168,-.0787,7.6,0,1,'fold'),
        (.220,.171,-.0775,7.6,0,1,'rolled'),
        (.222,.173,-.075,7.6,0,1,'fold'),
        (.222,.173,-.072,7.6,0,1,'rolled'),
        (.217,.166,-.0705,7.6,0,1,'rubber'),
        (.212,.161,-.058,7.2,0,.72,'hammertone'),
        (.204,.155,-.035,6.6,0,.22,'hammertone'),
        (.198,.149,-.023,6.4,0,0,'ink'),
        (.203,.154,-.021,6.4,0,0,'retainer'),
        (.208,.159,-.017,6.4,0,0,'ink'),
        (.208,.159,-.011,6.4,0,0,'ink'),
        (.210,.161,-.010,6.4,0,0,'brushed'),
        (.211,.162,-.007,6.4,0,0,'key'),
        (.211,.162,-.002,6.4,0,0,'rubber'),
        (.185,.137,-.002,5.8,0,0,'rubber')]
    # The flange is still true to the tube, but the deep drawn hood
    # twists slightly to port and the long rim bows above the glass.
    def hood_vertex(x,z,y,s,t):
        bow = .0028*m.sin(x*31+.24)*m.sin(27*z)
        depth = y+s*(glass_depth(x,z)+.024) - .17*z*t + bow*(1-s)
        tilt = Matrix.Rotation(-.053*t,3,'Y')
        return tilt@V((x,depth,z+t*(.0021*m.cos(27*x)-.0012)))
    rings = {}
    for i,(w,h,y,p,s,t,k) in enumerate(shape):
        ring = [hood_vertex(x,z,y,s,t) for x,z in crt_boundary(w,h,p)]
        if w in (.217,.214,.220) and y < -.076: rings[w] = ring
        loop = b.points(ring)
        if i: b.stitch(loop,prev,k)
        else: first=loop
        prev=loop
    b.stitch(first,prev,'rubber')
    b.end()
    # Flecks along the rolled lip and a longer scrape near the thumb.
    # Interpolate on the actual flats of the roll so the brass undercoat
    # doesn't lift off the surface at the tight corner.
    edge = Parts('HoodRubs',panel,mats)
    rng = random.Random(SEED+113)
    def row(w,x):
        j = m.floor(x)
        return rings[w][j%88].lerp(rings[w][(j+1)%88],x-j)
    for i,(a,span) in enumerate(((5.5,1.25),(7.3,.61),(12.6,1.42),(31.8,.66),
                          (35.4,2.55),(38.34,1.04),(44.2,.81),(56.5,.42),
                          (58.9,1.65),(61.,.6),(65.6,5.7),(75.2,.73))):
        for j in range(m.ceil(span*5)+1):
            h = j/m.ceil(span*5)
            x = a+h*span
            p = row(.217,x)-Y*.00019
            fac = (.52 if i==10 else 1.)*(.35+.63*m.sin(m.pi*h))
            inside = p.lerp(row(.214,x)-Y*.00018,fac*rng.uniform(.19,.64))
            outside = p.lerp(row(.220,x)-Y*.00018,fac*rng.uniform(.38,.93))
            ids = edge.points((inside,p,outside, outside+.00037*Y,p+.00037*Y,inside+.00037*Y))
            k = 'peel' if rng.random()>.35 else 'rimOxide'
            if j: edge.stitch(prev,ids,k,False)
            else: edge.face(ids[::-1],k)
            prev=ids
        edge.face(ids,k)
    edge.end()
    # Folded tape along the lower lip where the operator's sleeve
    # catches. A short stretch has pulled away between stitches.
    hem=Parts('HoodBinding',panel,mats)
    def binding(t):
        tangent=(row(.220,t+.14)-row(.220,t-.14)).normalized()
        n=tangent.cross(-Y).normalized()
        loose=max(0.,1.-((t-67.3)/5.9)**2)**1.9
        o=row(.220,t)+n*(.0008+.00062*m.sin(2.43*t))
        return o - Z*(.0087*loose) - Y*(.002*loose),n
    for i in range(90):
        t=47.2+i*.383
        o,n=binding(t)
        band=hem.points([o+n*u+Y*v for u,v in
                 ((-.0018,.0019),(-.0014,-.0014),(.001,-.0038),(.0031,-.0031),
                  (.0042,-.0005),(.0031,.0042),(.0016,.005),(-.0015,.0045))])
        if i: hem.stitch(prev,band,'cloth')
        else: hem.face(band[::-1],'cloth')
        prev=band
    hem.face(band,'cloth')
    for i in range(51):
        t=47.41+i*.657
        if 61.4<t<73.: continue
        p,n=binding(t)
        q,h=binding(t+rng.uniform(.32,.46))
        hem.rod(p+.0013*n-.0036*Y,q+.0013*h-.0036*Y,.00069,
                'seamYarn' if i%6 else 'webbing',6)
    hem.end()


def servo(bench,mats):
    az = axis('Azimuth',bench,(0,0,MIRROR.z))
    el = axis('Elevation',az,(0,0,0))
    for f,u,v in TRACK_ERRORS:
        az.rotation_euler.z = m.radians(u)
        el.rotation_euler.y = m.radians(45+v)
        az.keyframe_insert(data_path='rotation_euler',index=2,frame=f)
        el.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    finish_animation(az,'TrackAzimuth')
    finish_animation(el,'TrackElevation')
    servo_cell(el,mats)
    gimbal(az,mats)
    elevation_scale(az,mats)
    azimuth_drive(bench,mats)
    bearing_collars(bench,az,mats)


def bolts(b,centre,normal,radius,count,r=.004,phase=0):
    a,v = basis(normal)
    for j in range(count):
        t = phase+TAU*j/count
        o = V(centre)+radius*(a*m.cos(t)+v*m.sin(t))-.0004*normal
        b.rod(o,o+normal*r*.8,r,'nickel',8)
        b.rod(o+normal*r*.79,o+normal*r*.87,r*.45,'well',6)


def servo_cell(el,mats):
    # First reflective surface passes through the common pivot. A narrow
    # lip shows through the shade even when the mirror is nearly edge on.
    b = Parts('ServoSilver',el,mats)
    b.turn(ZERO,Z,[(-.042,.067),(-.039,.073),(-.030,.082),
        (-.028,.096,'brushed'),(-.026,.100),(-.023,.100,'brushed'),
        (-.022,.098),(-.009,.098),(-.008,.100),(-.005,.100,'alloy'),
        (-.004,.097,'nickel'),(-.004,.091,'satin')],'lacquer',56)
    b.turn(ZERO,Z,[(-.005,.093),(-.001,.093,'polish'),(0,.0918,'nickel')],'skim',72)
    # Stepped inner retaining ring, broken up by three locking dogs.
    b.turn(ZERO,Z,[(-.0045,.093),(-.0045,.098),(.001,.098,'brushed'),
                 (.0015,.096),(.0015,.0915,'satin'),(.0004,.0915)],'key',56,True)
    for i in range(3):
        t = .346+i*TAU/3
        q = V((m.cos(t),m.sin(t),0))
        b.box(.093*q+Z*.002,(.017,.022,.005),'alloy',Matrix.Rotation(t,3,'Z'))
        b.rod(.095*q+Z*.004,.095*q+Z*.0065,.004,'steel',10)
    # Shoulder bearings are concentric with the pitch axis. The pointer
    # on the outside of the gear cover follows the actual mirror angle.
    for sign in (-1,1):
        d = Y*sign
        b.turn(ZERO,d,[(.093,.018),(.102,.018),(.106,.015),(.159,.015),
                       (.162,.013)],'brushed',24)
    b.turn(ZERO,Y,[(.156,.018),(.160,.018),(.162,.017),(.162,.010,'satin'),
                   (.166,.010),(.167,.007,'nickel')],'steel',24)
    b.box((0,.16245,-.0135),(.004,.001,.007),'ceramic')
    b.end()


def elevation_scale(az,mats):
    """Reconstructed fine-drive indicator on the inside of the far cheek.
    The index rides the input shaft of a 120:1 trim drive. The mirror takes
    just a fraction of the motion. The port and optical cone remain clear.
    """
    b = Parts('ElevationScale',az,mats)
    def radial(a):
        return V((m.sin(a),0,m.cos(a)))
    def point(a,r,y):
        return radial(a)*r+y*Y
    # Rolled shoulder with the graduation face tipped up to the port.
    for j in range(28):
        a=m.radians(-47+2*j)
        loop=b.points([point(a,r,y) for r,y in
                       ((.078,-.149),(.094,-.149),(.094,-.144),
                        (.092,-.142),(.081,-.134),(.078,-.134))])
        if j:
            for i,k in enumerate(('key','ink','steel','brushed','anodized','steel')):
                b.face((loop[i-1],loop[i],prev[i],prev[i-1]),k)
        else:
            b.face(loop,'key')
        prev=loop
    b.face(loop[::-1],'key')
    for j in range(-9,2):
        a=m.radians(j*5)
        high=.092 if j%2==0 else .087
        b.rod(point(a,.081,-.134),point(a,high,-.134-(high-.081)*8/11),
              .0008 if j%2==0 else .00056,'satin',6)
    for phi in (-43,3):
        a=m.radians(phi)
        p=point(a,.054,-.141)
        b.box(p,(.010,.011,.054),'ink',Matrix.Rotation(a,3,'Y'))
        q=point(a,.079,-.135)
        b.rod(q,q+Y*.003,.0032,'nickel',10)
    b.end()
    spindle = axis('TrimShaft',az,ZERO)
    for f,_,elev in TRACK_ERRORS:
        spindle.rotation_euler.y=m.radians(TRIM_ZERO+TRIM_RATIO*elev)
        spindle.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    finish_animation(spindle,'FineTrim')
    b = Parts('PitchIndex',spindle,mats)
    b.turn(ZERO,-Y,[(.100,.0185),(.100,.021),(.105,.021),(.106,.0195),
                     (.1085,.0195),(.1085,.0164),(.106,.0164),(.102,.0185)],'key',24,True)
    b.box((0,-.103,.030),(.010,.005,.023),'ink')
    b.rod((0,-.103,.040),(0,-.129,.040),.0047,'steel',12)
    b.box((0,-.128,.056),(.009,.005,.037),'steel')
    b.rod((0,-.128,.070),(0,-.128,.090),.0044,'ceramic',10,.0011)
    b.end()
    trim_repeater(az, spindle, mats)
    resolver_loop(az,mats)


def trim_repeater(az,spindle,mats):
    """Aisle side of the pitch yoke. A reduction box carries the
    mechanical follower of the remote trim. Its movement is readable
    even when the flat itself is only a sliver under the crown.
    """
    bracket = Parts('TrimBracket',az,mats)
    # Tabs clamped to the moving trunnion frame.
    for x in (-.031,.031):
        bracket.box((x,.147,-.112),(.012,.038,.066),'brushed')
    bracket.box((-.0005,.147,-.067),(.082,.024,.057),'sage')
    bracket.box((.001,.154,-.096),(.094,.016,.029),'sage')
    bracket.box((0,.142,-.128),(.081,.016,.028),'zinc')
    bracket.box((-.036,.152,-.077),(.018,.026,.029),'sage')
    bracket.box((.031,.146,-.112),(.027,.009,.010),'alloy')
    bracket.end(.0016)
    b = Parts('TrimGearcase',az,mats)
    # Spun cover and cap screws around the square shoulder.
    b.turn(ZERO,Y,[(.144,.024),(.148,.034),(.151,.039,'brushed'),
               (.168,.039),(.171,.038),(.173,.035,'zinc'),(.173,.022),
               (.174,.021),(.174,.019,'nickel'),(.179,.017,'key'),
               (.180,.014,'steel')],'sage',32)
    bolts(b,Y*.1728,Y,.0283,4,.0045,.67)
    # Open-ended sector. The return at the foot is bare aluminium.
    def polar(a,r,y):
        return V((-m.sin(a)*r,y,-m.cos(a)*r))
    for j in range(33):
        a=m.radians(-48.+2*j)
        band=b.points([polar(a,r,y) for r,y in
                        ((.059,.156),(.098,.156),(.098,.168),(.096,.172),
                         (.092,.173),(.089,.174),(.071,.176),(.066,.175),(.059,.169))])
        if j:
            for i,k in enumerate(('sage','key','sage','zinc','brushed','alloy','lacquer','key','zinc')):
                b.face((band[i-1],band[i],prev[i],prev[i-1]),k,False)
        else: b.face(band,'sage')
        prev=band
    b.face(band[::-1],'sage')
    for j in range(-8,3):
        a = m.radians(j*5)
        b.rod(polar(a,.072,.176),polar(a,.091 if j%4==0 else .083,.175),
               .0014 if j%4==0 else .00085,'linen' if j==0 else 'pewter',6)
    for i in (-44,13):
        u=polar(m.radians(i),.078,.175)
        b.rod(u,u+.003*Y,.0046,'nickel',10)
        b.rod(u+.0029*Y,u+.0033*Y,.0022,'ink',6)
    # A narrow yellowed witness strip, with a split at the casting seam.
    for a,z,w in ((-.018,-.126,.026),(.002,-.125,.011)):
        b.box((a,.1501,z),(w,.0009,.011),'ochre',Matrix.Rotation(.048,3,'Y'))
    b.box((-.013,.151,-.126),(.003,.001,.011),'tarnish',Matrix.Rotation(.048,3,'Y'))
    # Small threaded plate and two peened heads.
    b.box((.023,.162,-.102),(.0305,.0015,.0152),'key')
    b.box((.023,.1629,-.103),(.016,.0005,.0032),'satin')
    for x in (.0105,.0355):
        b.rod((x,.162,-.102),(x,.164,-.102),.0014,'dural',9)
    # Paint scallops on the lower edge where the cover meets the bracket.
    for x in (-.032,-.019,.018):
        p = V((x,.1623,-.109))
        b.foil([p+dx*X+dz*Z for dx,dz in ((0,0),(.001,.002),(.005,.0035),
              (.004,.0022),(.006,.0016),(.011,.0022),(.012,.0005))],-.0008*Y,'alloy')
    b.end()
    # The pointer rides the same axis as the index on the opposite cheek.
    b = Parts('TrimRepeater',spindle,mats)
    b.turn(ZERO,Y,[(.175,.009),(.184,.009),(.185,.018),(.191,.018),
                  (.193,.015,'nickel'),(.193,.010),(.197,.009,'brushed'),
                  (.198,.008)],'key',26)
    b.rod((0,.197,0),(0,.202,0),.007,'brushed',6)
    b.rod((0,.201,0),(0,.2023,0),.0035,'steel',6)
    b.rod((0,.188,-.012),(0,.188,-.074),.0064,'brushed',14,.0046)
    b.rod((0,.188,-.054),(0,.188,-.071),.0061,'key',14,.0055)
    b.rod((0,.188,-.068),(0,.188,-.077),.0068,'cadmium',14)
    b.rod((0,.188,-.076),(0,.188,-.093),.0068,'ceramic',14,.0031)
    b.rod((0,.188,-.090),(0,.188,-.095),.0038,'oldIvory',12,.0019)
    # The shallow crease in the sheet catches a slip of side-window
    # light at the extremity of travel, then loses it on correction.
    def tab(x,z):
        return V((x,.199-.215*x+.342*(z+.070),z))
    baseplate = [tab(x,z) for x,z in ((-.009,-.058),(.009,-.058),(.009,-.071),
                          (.003,-.083),(-.003,-.083),(-.009,-.071))]
    b.foil(baseplate,-Y*.003,'pointer')
    for xx in (-.005,.005):
        b.rod((xx,.186,-.061),tab(xx,-.061)+Y*.00075,.002,'steel',10)
    b.box((0,.192,-.062),(.014,.011,.018),'cadmium')
    b.end()


def resolver_loop(az,mats):
    """Four conductors to the pickup, knurled plugs and a length of
    folded tape left at one tie. Nothing passes over the silver.
    """
    b = Parts('ResolverSockets',az,mats)
    b.box((-.046,.085,-.142),(.037,.036,.029),'sage')
    b.box((-.061,.085,-.142),(.010,.039,.029),'zinc')
    b.box((-.059,.095,-.146),(.017,.032,.012),'key')
    b.end(.0015)
    b = Parts('ClampCollars',az,mats)
    ends=[]
    for i,p in enumerate([V((-.044,.153,-.077)),V((-.065,.085,-.142))]):
        b.rod(p+X*.0004,p-X*.004,.0138,'nickel',6)
        b.turn(p,-X,[(.003,.010),(.007,.010),(.007,.0114),(.019,.0114),
                      (.021,.010),(.022,.009),(.025,.009,'key'),(.026,.0078),
                      (.031,.007),(.036,.0069,'rubber')],'dural' if i==0 else 'anodized',18)
        for j in range(18):
            a=j*TAU/18
            q=p+.01143*V((0,m.cos(a),m.sin(a)))
            b.rod(q-X*.008,q-X*.018,.00061,'polish' if i==0 else 'key',5)
        b.rod(p-.026*X,p-.032*X,.0077,'ochre' if i==0 else 'tape',16)
        ends.append(p-X*.034)
    b.end()
    c = spline([ends[0],(-.097,.156,-.079),(-.125,.159,-.086),(-.146,.150,-.106),
            (-.151,.133,-.130),(-.146,.110,-.147),(-.123,.091,-.148),ends[1]],5)
    b = Parts('ResolverLoom',az,mats)
    for j,k in enumerate(('loom','lead','oldIvory','coax')):
        path = []
        for i,p in enumerate(c):
            tangent = (c[min(i+1,len(c)-1)]-c[max(0,i-1)]).normalized()
            up = tangent.cross(Y).normalized()
            right = up.cross(tangent)
            a = j*TAU/4+.050*i
            path.append(p+.0036*(m.cos(a)*up + m.sin(a)*right))
        b.pipe(path,.00232,k,8)
    for i in (4,11,22,32):
        d=(c[i+1]-c[i-1]).normalized()
        b.turn(c[i],d,[(-.0023,.0056),(-.002,.0066),(.002,.0066),(.0024,.0055)],
                                 'tape' if i in (4,22) else 'lead',12,True)
    b.end()
    # Wrapped identifier hung from the outside loop, driven on the
    # F clock. Its slight delayed swing damps away after each correction.
    flag=axis('ResolverTag',az,c[22],(-.15,0,-.46))
    for f,deg in ((-18,4),(88,1),(111,3),(129,-.5),(145,2),(151,-2),(158,5.3),
                (165,-2.8),(174,3.7),(184,.8),(202,2.9),(277,2.3),(335,1),
                (440,-.8),(499,2.7),(514,.3),(523,2.4),(531,-3.7),(539,6.2),
                (548,-.3),(556,3.2),(566,1.4),(584,2.1),(615,1.7),(846,3.3)):
        flag.rotation_euler.y=m.radians(deg)
        flag.keyframe_insert(data_path='rotation_euler',index=1,frame=f)
    finish_animation(flag,'TagSwing')
    mark=Parts('ResolverFlag',flag,mats)
    mark.pipe([(0,0,-.001),(0,.006,-.007),(0,.005,-.019)],.002,'thread',7,3)
    # Crease at the fold, torn foot and old two-stripe cable code.
    profile = ((-.011,.004,.013),(-.019,.006,.018),(-.024,.007,.018),
               (-.028,.007,.018),(-.034,.006,.018),(-.036,.0058,.018),
               (-.048,.008,.018),(-.058,.008,.018))
    for i,(z,y,w) in enumerate(profile):
        s=.001*m.sin(80*z)
        ids=mark.points([(x+s,y+d,z+.08*x) for x,d in
                       ((-w/2,-.0006),(-w/2,.0006),(w/2,.0006),(w/2,-.0006))])
        if i: mark.stitch(prev,ids,'key' if i in (3,5) else 'sleeve',False)
        else: mark.face(ids[::-1],'sleeve')
        prev=ids
    mark.face(ids,'sleeve')
    mark.end()


def gimbal(az,mats):
    b = Parts('Rocker',az,mats)
    for s in (-1,1):
        y = s*.123
        # Two tapered cast cheeks carried by the rotating bridge.
        profile = [(-.054,-.144),(.050,-.144),(.032,-.115),(.027,-.012)]
        profile += [(.029*m.cos(i*m.pi/10),.029*m.sin(i*m.pi/10)) for i in range(11)]
        profile += [(-.029,-.038),(-.038,-.112)]
        low = b.points([(x,y+.011,z) for x,z in profile])
        high = b.points([(x,y-.011,z) for x,z in profile])
        b.stitch(low,high,'shell',False)
        b.face(low[::-1],'satin')
        b.face(high,'rack')
        b.box((-.023,y+s*.012,-.09),(.009,.01,.1),'rack',
              Matrix.Rotation(.129,3,'Y'))
        b.box((0,y,-.136),(.105,.034,.014),'key')
    b.box((0,0,-.151),(.106,.284,.017),'satin')
    b.box((0,.141,-.151),(.089,.004,.011),'brushed')
    b.box((0,0,-.138),(.080,.208,.010),'shell')
    b.end(.0024)
    b = Parts('ElevationDrive',az,mats)
    for s in (-1,1):
        d = Y*s
        b.turn(ZERO,d,[(.107,.017),(.107,.026),(.112,.029),(.134,.029),
                (.134,.034,'nickel'),(.141,.034),(.144,.032,'brushed'),(.144,.025,'satin'),
                (.148,.025,'key'),(.149,.024),(.149,.020,'satin'),(.153,.020),
                (.154,.018),(.154,.015)],'steel',32,True)
        bolts(b,d*.144,d,.0285,6,.0035,.33)
        for x in (-.037,.036):
            p = V((x,s*.123,-.1296))
            b.rod(p,p+.007*Z,.0056,'brushed',6)
    # Shielded torque motor on the far trunnion and its stepped end cap.
    b.turn(ZERO,-Y,[(.151,.023),(.163,.024),(.164,.030),(.167,.032),
          (.173,.032,'nickel'),(.173,.030),(.223,.030,'lacquer'),
          (.225,.029),(.229,.027),(.229,.019),(.235,.017)],'steel',28)
    bolts(b,-Y*.229,-Y,.023,4,.0036,.785)
    b.box((.004,-.190,-.032),(.035,.039,.018),'key')
    b.rod((.004,-.195,-.039),(.004,-.195,-.059),.008,'nickel',14)
    b.end()
    # A restrained service loop on the rotating assembly, led to its own socket.
    b = Parts('PitchHarness',az,mats)
    b.pipe([(.004,-.195,-.054),(.004,-.195,-.073),(-.019,-.183,-.101),
            (-.032,-.149,-.112),(-.038,-.095,-.116),(-.031,-.072,-.129),
            (-.022,-.070,-.148)],.0046,'lead',9,6)
    b.rod((-.022,-.07,-.142),(-.022,-.07,-.125),.008,'nickel',12)
    # The resolver lead follows the pitch cheek to its clamp.
    b.rod((.030,.149,-.015),(.051,.149,-.020),.008,'key',12)
    b.pipe([(.048,.149,-.019),(.066,.150,-.026),(.083,.156,-.042),
            (.089,.152,-.072),(.085,.151,-.1),(.065,.134,-.121),
            (.036,.085,-.121),(.022,.07,-.129),(.022,.07,-.147)],.00435,'sleeve',9,5)
    b.rod((.022,.07,-.142),(.022,.07,-.125),.009,'steel',12)
    b.end()


def bearing_collars(bench,az,mats):
    # The graduated drum rotates above the fixed bearing cover. The
    # lower edges are undercut, catching the slit of side glass.
    b = Parts('GraduationDrum',az,mats)
    b.turn(ZERO,Z,[
        (-.189,.061),(-.189,.068),(-.185,.072,'key'),(-.184,.074),
        (-.180,.076,'brushed'),(-.167,.076,'dural'),(-.166,.075,'nickel'),
        (-.166,.067),(-.158,.067),(-.158,.061)],'steel',56,True)
    for j in range(-10,13):
        t = j*.109
        p = V((m.sin(t),m.cos(t),0))
        h = .010 if j%5==0 else .006 if j%2==0 else .004
        b.box(p*.076+Z*(-.180+h*.5),(.002 if j%5==0 else .0011,.00048,h),
              'key',Matrix.Rotation(-t,3,'Z'))
    b.end()
    b = Parts('BearingCover',bench,mats)
    b.turn(ZERO,Z,[
        (.789,.073),(.796,.073),(.798,.068),(.802,.068),(.802,.072),
        (.805,.075,'key'),(.817,.078,'zinc'),(.828,.078,'satin'),(.831,.073,'nickel'),
        (.831,.071),(.836,.071),(.837,.075),(.844,.077,'zinc'),
        (.847,.077,'brushed'),(.848,.074),(.848,.062),(.852,.062)],
        'steel',56)
    for j in range(10):
        t = (j-.45)*TAU/10
        d = V((m.sin(t),m.cos(t),0))
        p = d*.0772+Z*.817
        b.rod(p,p+d*.004,.005,'key',12)
        b.rod(p+d*.003,p+d*.005,.0037,'steel',6)
    # Fixed index finger over the rotating band.
    t = .165
    rot = Matrix.Rotation(-t,3,'Z')
    d = rot@Y
    b.box(d*.079+Z*.825,(.019,.011,.039),'anodized',rot)
    b.box(d*.081+Z*.849,(.016,.006,.031),'lacquer',rot)
    b.box(d*.084+Z*.854,(.003,.001,.019),'ceramic',rot)
    b.rod(d*.083+Z*.816,d*.088+Z*.816,.0045,'nickel',8)
    b.end()


def azimuth_drive(bench,mats):
    b = Parts('ServoFoot',bench,mats)
    b.box((0,0,.661),(.194,.185,.017),'brushed')
    b.box((0,0,.721),(.145,.139,.120),'anodized')
    b.box((0,0,.784),(.163,.153,.011),'dural')
    b.box((0,.071,.725),(.129,.004,.091),'key')
    b.box((0,.074,.725),(.121,.004,.086),'satin')
    for x in (-.059,.059):
        b.box((x,-.07,.724),(.016,.014,.114),'lacquer')
    b.end(.0021)
    b = Parts('AzimuthBase',bench,mats)
    for i in (-1,1):
        for j in (-1,1):
            p = V((.084*i,.080*j,.669))
            b.rod(p,p+.008*Z,.008,'key',6)
            p = V((.050*i,.075,.726+.035*j))
            b.rod(p,p+.004*Y,.0045,'nickel',10)
    # Flexible lead from the amplifier drawer enters the foot on the aisle side.
    b.turn((-.018,.074,.722),Y,[(0,.013),(.008,.013),(.008,.011),(.014,.011,'nickel'),
                    (.015,.010),(.022,.010,'nickel'),(.022,.007),(.033,.006,'rubber')],'steel',14)
    b.turn((-.018,.108,.722),Y,[(-.003,.0065),(0,.0085),(.009,.0085),(.0095,.0075),
                               (.011,.0075,'ink'),(.017,.0076),(.018,.0057)],'linen',16)
    b.pipe([(-.018,.105,.722),(-.018,.129,.722),(-.029,.157,.709),
            (-.068,.177,.648),(-.099,.192,.578),(-.107,.177,.552),
            (-.115,.136,.541),(-.115,.075,.534)],.0058,'lead',10,6)
    b.end()


def backbone(bench,mats):
    b = Parts('Backbone',bench,mats)
    b.box((FOLD,-.154,.33),(.202,.025,1.552),'brushed')
    for side in (-1,1):
        x = FOLD+side*.096
        b.box((x,-.130,.331),(.021,.044,1.55),'alloy')
        b.box((x,-.107,.331),(.014,.007,1.546),'steel')
        b.box((x,-.103,.331),(.006,.002,1.537),'well')
        b.box((x-side*.033,-.137,.331),(.023,.012,1.535),'key')
    # Slides span two T slots. A little daylight between the head,
    # the column, the pressure tank and the intensifier.
    for z,d,h in ((1.038,.069,.060),(.754,.053,.031),(.316,.053,.024),
                  (FOCUS_Z,.052,.028),(.011,.067,.031),(-.278,.060,.039)):
        b.box((FOLD,-.095,z),(.187,.031,h+.030),'shell')
        b.box((FOLD,-.074,z),(.139,.019,h+.017),'rack')
        b.box((FOLD,-(.080+d)*.5,z),(.072,.098-d,h),'alloy')
    b.end(.00155)
    b = Parts('SlideLocks',bench,mats)
    for side in (-1,1):
        for z in (1.038,.754,.316,FOCUS_Z,.011,-.278):
            o = V((FOLD+side*.080,-.082,z))
            b.turn(o,Y,[(0,.010),(.005,.010),(.005,.006),(.011,.006)],
                      'steel',12)
            b.rod(o+Y*.010,o+Y*.013,.0034,'well',6)
    b.end()


def objective(bench,mats):
    # Incoming ray reflects through the horizontal barrel, 80 mm clear
    # diameter. Axial distances measured from the steering mirror.
    o = Z*MIRROR.z
    b = Parts('Objective80',bench,mats)
    b.turn(o+X*LENS_AT,X,[
        (-.048,.054),(-.047,.055),(-.041,.055,'brushed'),(-.040,.054),
        (-.033,.054),(-.031,.056,'key'),(-.024,.056,'brushed'),(-.023,.053),
        (.018,.053,'lacquer'),(.018,.051),(.043,.051,'key'),
        (.045,.053),(.058,.053,'lacquer'),(.059,.059),(.079,.059,'lacquer'),
        (.079,.043),(.022,.043,'well'),(.022,.040),(-.020,.040,'ink'),
        (-.020,.042),(-.038,.042,'felt'),(-.038,.046),(-.047,.046,'well')],'steel',40,True)
    b.turn(o+X*LENS_AT,X,[
        (-.008,.008),(-.0066,.020),(-.0044,.030),(-.001,.041),(.004,.041),
        (.007,.032),(.0092,.020),(.0105,.009)],'glass',40)
    b.turn(o,X,[(.171,.051),(.171,.054),(.174,.055),(.180,.055,'alloy'),
                (.183,.053),(.183,.051)],'steel',36,True)
    for j in range(28):
        a = j*TAU/28
        d = V((0,m.cos(a),m.sin(a)))
        b.box(o+.198*X+d*.053,(.007,.0013,.0028),'key',Matrix.Rotation(a,3,'X'))
    b.end()


def fold_head(bench,mats):
    # The second, fixed flat sends the beam down the bench. Keep both
    # through-bores open. The side inspection cover hides the folding flat.
    c = V((FOLD,0,MIRROR.z))
    b = Parts('FoldFlat',bench,mats)
    n = (-X-Z).normalized()
    b.turn(c,n,[(-.016,.068),(-.007,.068),(-.007,.064),(-.001,.064)],'key',36)
    b.rod(c-.003*n,c,.063,'skim',36)
    b.turn(c-X*.074,X,[(0,.066),(.012,.066),(.012,.045),(0,.045)],'ink',36,True)
    b.turn(c-Z*.074,Z,[(0,.067),(.011,.067),(.011,.044),(0,.044)],'ink',36,True)
    b.end()
    b = Parts('FoldEnclosure',bench,mats)
    profile = [(-.074,-.074),(.074,-.074),(.074,-.034),(-.034,.074),(-.074,.074)]
    for side in (-1,1):
        lo = b.points([c+V((x,.071*side+.004,z)) for x,z in profile])
        hi = b.points([c+V((x,.071*side-.004,z)) for x,z in profile])
        b.face(lo[::-1],'sage' if side>0 else 'shell')
        b.stitch(lo,hi,'brushed',False)
        b.face(hi,'shell')
    b.box(c+V((.0175,0,.0175)),(.155,.145,.008),'brushed',Matrix.Rotation(m.pi/4,3,'Y'))
    b.box(c+V((.070,0,-.054)),(.008,.145,.040),'ink')
    b.box(c+V((-.054,0,.070)),(.040,.145,.008),'ink')
    b.box(c+V((-.072,0,-.063)),(.013,.145,.022),'key')
    b.box(c+V((-.064,0,-.07)),(.015,.145,.009),'key')
    for s in (-1,1):
        b.box(c+V((-.070,s*.061,0)),(.009,.018,.138),'ink')
        b.box(c+V((0,s*.061,-.070)),(.138,.018,.009),'ink')
    b.end(.0015)
    b = Parts('FoldAdjusters',bench,mats)
    for x,z in ((-.061,-.061),(.061,-.061),(.059,-.036),(-.036,.060),(-.061,.061)):
        o = c+V((x,.0748,z))
        b.rod(o,o+.004*Y,.004,'brushed',8)
        b.rod(o+.004*Y,o+.0045*Y,.002,'rubber',6)
    # Recessed pin spanner holes in the threaded inspection plug.
    o = c+V((-.018,.0748,-.018))
    b.turn(o,Y,[(0,.029),(.002,.029),(.002,.026,'key'),
        (.006,.026,'brushed'),(.009,.024,'nickel'),(.009,.022),
        (.008,.021,'anodized'),(.008,.020,'brushed')],'panel',36)
    q = X*.014+Z*.003
    for off in (q,-q):
        b.rod(o+off+Y*.007,o+off+Y*.0086,.0035,'ink',10)
    for y in (-.041,.041):
        o = c+V((.020,y,.020))
        b.rod(o,o-.011*n,.010,'steel')
        b.rod(o-.009*n,o-.021*n,.006,'nickel',8)
    b.end()


def keeper(bench,mats):
    """Lapped inspection cover and safety wire from the clamping
    screw to the elbow. Only a thin reflected edge in the long view.
    """
    c=V((FOLD,0,MIRROR.z))
    b=Parts('ElbowKeeper',bench,mats)
    a=c+V((-.018,.075,-.018))
    b.turn(a,Y,[(-.002,.029),(-.001,.039),(.002,.039),(.003,.036,'satin'),
        (.005,.035,'zinc'),(.005,.030),(.002,.029,'anodized')],'brushed',32,True)
    for angle in (-.2,1.85,3.68,5.37):
        d=V((m.sin(angle),0,m.cos(angle)))
        p=a+d*.033
        b.rod(p+.004*Y,p+.006*Y,.0038,'key',10)
        b.rod(p+.005*Y,p+.0068*Y,.0019,'steel',6)
    # A broken stroke of sealing lacquer on the joint, one worn shoulder.
    b.box(a+.005*Y-X*.031-Z*.007,(.017,.0016,.0045),'seal',Matrix.Rotation(-.19,3,'Y'))
    b.box(a+.008*Y-X*.019-Z*.004,(.009,.0027,.005),'seal',Matrix.Rotation(-.19,3,'Y'))
    # Short lengths of extruded lip and a scallop for the spanner.
    for x,width in ((-.026,.095),(.060,.027)):
        ribs=[]
        for side in (-1,1):
            ribs.append(b.points([c+V((x+side*width/2,y,z))
                      for y,z in ((.071,-.073),(.074,-.074),(.081,-.073),
                                  (.083,-.064),(.082,-.062),(.074,-.062))]))
        b.face(ribs[0][::-1],'alloy')
        for i,k in enumerate(('ink','brushed','key','zinc','brushed','key')):
            b.face((ribs[0][i-1],ribs[0][i],ribs[1][i],ribs[1][i-1]),k)
        b.face(ribs[1],'alloy')
    b.box(c+V((.029,.077,-.010)),(.082,.006,.010),'key',Matrix.Rotation(m.pi/4,3,'Y'))
    b.box(c+V((.030,.081,-.008)),(.062,.0028,.006),'brushed',Matrix.Rotation(m.pi/4,3,'Y'))
    b.end(.00069,1)
    # Safety lanyard lies outside the beam. It doubles back on itself
    # under a compressed, untinned crimp near the nut.
    b=Parts('KeeperLock',bench,mats)
    p=c+V((-.060,.076,-.061))
    q=V((FOLD+.017,.061,.936))
    b.rod(p-Y*.001,p+.011*Y,.0059,'steel',8)
    b.rod(p+.008*Y,p+.012*Y,.0047,'nickel',8)
    path=[p+Y*.008,p+.016*Y-.009*Z,p+.012*Y-.031*Z,
        p+.008*Y-.046*Z+.012*X,p+.006*Y-.054*Z+.033*X,
        q-X*.012+Y*.014-Z*.010,q]
    b.pipe(path,.00176,'pewter',8,5)
    b.pipe([v-.003*X for v in path],.0014,'coax',7,5)
    b.rod(p+Y*.016-Z*.011,p+Y*.013-Z*.024,.0036,'cadmium',12)
    b.end()


def column(bench,mats):
    b = Parts('FoldColumn',bench,mats)
    o = V((FOLD,0,0))
    b.turn(o,Z,[(.223,.049),(.941,.049,'shell'),(.944,.056,'brushed'),(.966,.056),
                 (.968,.061),(.972,.061),(.972,.043),(.224,.036,'well')],'lacquer',44,True)
    # Clamping flange of the baffle tube against the elbow. A
    # single steel lug tightens the split near the inspection side.
    b.turn(o,Z,[(.922,.048),(.922,.053),(.932,.057,'zinc'),
                (.944,.057,'satin'),(.946,.061,'dural'),(.953,.061),
                (.955,.058),(.955,.048)],'steel',40,True)
    for side in (-1,1):
        b.box((FOLD+side*.008,.056,.936),(.012,.021,.016),'anodized')
    b.rod((FOLD-.016,.061,.936),(FOLD+.019,.061,.936),.0042,'nickel',10)
    b.rod((FOLD+.014,.061,.936),(FOLD+.020,.061,.936),.0065,'alloy',6)
    for z in (.251,.316,.754):
        h = .012 if z==.251 else .015
        b.turn(o+Z*z,Z,[(-h,.0485),(-h,.056),(-h+.002,.058),
                       (h-.002,.058,'alloy' if z in (.316,.754) else 'key'),
                       (h,.056),(h,.0485)],'steel',36,True)
        if z in (.316,.754):
            b.box(o+Z*z+Y*.057,(.036,.018,.021),'brushed')
            b.box(o+Z*z+Y*.066,(.005,.002,.021),'rubber')
            b.rod(o+Z*z+Y*.058-X*.022,o+Z*z+Y*.058+X*.021,.004,'steel',10)
            b.rod(o+Z*z+Y*.058+X*.016,o+Z*z+Y*.058+X*.022,.0062,'nickel',6)
    b.end()


def finder(bench,mats):
    b = Parts('Pickoff',bench,mats)
    c = V((FOLD,0,FOCUS_Z))
    b.box(c,(.139,.108,.112),'shell')
    b.box(c+Y*.056,(.131,.011,.107),'alloy')
    b.box(c+Y*.062,(.119,.004,.094),'satin')
    b.box(c-X*.072,(.014,.108,.078),'shell')
    b.end(.0021)
    b = Parts('Finder',bench,mats)
    b.turn(c,Y,[(.060,.019),(.068,.020),(.070,.017),(.101,.017),(.102,.018),
                (.107,.018,'brushed'),(.108,.016),(.111,.016)],'ink',24)
    b.turn(c,Y,[(.106,.017),(.109,.019),(.116,.018),(.122,.022),
             (.127,.022),(.127,.019),(.119,.016),(.108,.013)],'rubber',32,True)
    b.rod(c+Y*.110,c+Y*.112,.013,'glass',24)
    for s in (-1,1):
        for t in (-1,1):
            p = c+Y*.061+V((.054*s,0,.042*t))
            b.rod(p,p+Y*.005,.0038,'nickel',10)
    # Four pickup housings clocked at quarter turns around the eyepiece.
    for i in range(PICKUPS):
        a = TAU*i/PICKUPS
        p = c+V((.033*m.cos(a),.063,.033*m.sin(a)))
        b.turn(p,Y,[(0,.012),(.003,.012),(.004,.0095),(.011,.0095),
                 (.011,.011),(.017,.011,'lacquer'),(.020,.009),(.021,.009,'brushed'),
                 (.021,.0055),(.023,.005)],'nickel',16)
        b.rod(p+Y*.022,p+Y*.024,.004,'well',10)
    b.end()


def pressure_cell(bench,mats):
    c = V((FOLD,0,0))
    b = Parts('EtalonCell',bench,mats)
    # Filter cassette at the entrance to the pressure-scanned cell.
    b.turn(c,Z,[(.061,.052),(.084,.052),(.086,.056),(.104,.056,'ink'),
                 (.105,.052),(.107,.052),(.108,.044),(.124,.044,'key')],'lacquer',32)
    b.box(c+.095*Z+.055*Y,(.047,.022,.016),'ink')
    b.box(c+.095*Z+.066*Y,(.032,.004,.009),'brushed')
    b.turn(c,Z,[(-.123,.043),(-.105,.043),(-.104,.049),(-.099,.049,'steel'),
               (-.092,.067),(-.088,.070),(-.073,.070),(-.072,.065),
               (.047,.065,'satin'),(.048,.069),(.064,.069),(.066,.057)],'brushed',36)
    for z in (-.079,.056):
        b.turn(c+Z*z,Z,[(-.009,.067),(-.009,.077),(-.007,.079),
               (.007,.079,'key'),(.009,.077),(.009,.067)],'steel',36,True)
    for j in range(8):
        a = j*TAU/8+.15
        u = c+.071*V((m.cos(a),m.sin(a),0))
        b.rod(u-.097*Z,u+.071*Z,.0035,'steel',10)
        b.rod(u+.065*Z,u+.072*Z,.006,'nickel',6)
        b.rod(u-.095*Z,u-.088*Z,.006,'nickel',6)
    b.end()
    # Copper line of the gas feed, secured behind the moving carriage.
    b = Parts('PressureLine',bench,mats)
    u = c+Y*.061-.013*Z
    b.rod(u,u+.021*Y,.011,'nickel',6)
    b.rod(u+.018*Y,u+.032*Y,.007,'key',10)
    b.pipe([u+.027*Y,u+.044*Y,u+.055*Y-.012*Z,
            (.321,.117,-.062),(.361,.110,-.093),(.385,.075,-.11),
            (.388,.018,-.126),(.384,-.051,-.154),(.383,-.140,-.160)],
            .0035,'copper',10,5)
    b.rod((.383,-.150,-.16),(.383,-.112,-.16),.010,'nickel',8)
    b.end()


def vidicon(bench,mats):
    b = Parts('Vidicon',bench,mats)
    c = V((FOLD,0,0))
    b.turn(c,Z,[(-.448,.037),(-.444,.049),(-.428,.057),
               (-.414,.057,'steel'),(-.412,.065),(-.159,.065),
               (-.153,.069),(-.134,.069,'steel'),(-.13,.062),
               (-.12,.058),(-.118,.052)],'ink',36)
    for z in (-.397,-.277,-.178):
        b.turn(c+z*Z,Z,[(-.012,.064),(-.012,.068),(-.008,.070),
                        (.008,.070,'brushed' if z==-.277 else 'lacquer'),
                        (.012,.068),(.012,.064)],'steel',32,True)
    b.box(c+V((.067,-.008,-.34)),(.032,.079,.132),'key')
    b.box(c+V((.083,-.008,-.34)),(.006,.076,.125),'lacquer')
    for x in (-.017,.017):
        b.turn(c+V((x,0,-.447)),-Z,[(0,.012),(.007,.012),(.008,.010),
                   (.014,.010),(.014,.008),(.025,.006,'lead')],'nickel',14)
    b.end()


def vertical_bench(bench,mats):
    backbone(bench,mats)
    objective(bench,mats)
    fold_head(bench,mats)
    keeper(bench,mats)
    column(bench,mats)
    finder(bench,mats)
    pressure_cell(bench,mats)
    vidicon(bench,mats)


def couplings(root,mats):
    """Two saddle clamps secure the offset monitor to the head rail."""
    b = Parts('ConsoleClamps',root,mats)
    rot = Matrix.Rotation(PANEL_ANGLE,3,'Z')
    seats = [(SCREEN+rot@V((x,.214,.258))) for x in (-.313,.141)]
    for i,o in enumerate(seats):
        b.box(o+Z*.004,(.042,.051,.079),'key',rot)
        b.box(o-X*.022,(.009,.042,.036),'brushed')
        b.box(o-.032*Z,(.062,.071,.011),'rack',rot)
    b.end(.0015)
    b = Parts('ClampScrews',root,mats)
    for o in seats[1:]:
        b.rod(o-.021*X,o-.033*X,.0074,'steel',6)
    b.end()


def chipped_fittings(root,mats):
    """Three gusset plates with nicks through paint and primer on the exposed corner."""
    b = Parts('ShearedGussets',root,mats)
    fast = Parts('GussetPins',root,mats)
    rng = random.Random(SEED+90)
    # Outer, middle stile and head clamp. Different scars down to bare stock.
    for i,(x,y,z,flip) in enumerate(((-.346,.464,.624,1),(-.337,.464,.034,-1),
                                    (-.351,.014,.620,1))):
        k = ('leadgrey','rack','anodized')[i]
        length = (.112,.092,.075)[i]
        height = (.118,.092,.077)[i]
        def xyz(a,h,d=0): return (x-d,y-a,z-h*flip)
        chip = [(.000,.014),(.0025,.010),(.0029,.007),(.0037,.0072),
                (.0047,.0038),(.0069,.0039),(.0093,.0019),(.0138,0)]
        path = [(a*rng.uniform(.85,1.14),h*rng.uniform(.87,1.17)) for a,h in chip]
        path += [(length-.005,0),(length,.004),(length,.019),(.021,height),(.004,height),(0,height-.004)]
        if flip<0: path.reverse()
        face = b.points([xyz(*v) for v in path])
        back = b.points([xyz(*v,-(.018 if i==2 else .012)) for v in path])
        b.face(face[::-1],k)
        b.face(back,k)
        for j in range(len(face)):
            b.face((face[j-1],face[j],back[j],back[j-1]),
                   'brushed' if sum(path[j])<.022 else k)
        # The paint boundary is broader than the missing metal.
        rim = [v for v in path if sum(v)<.022]
        for step,mat in ((.0056,'tarnish'),(.0036,'zinc')):
            poly = [xyz(a,h,.00015 if mat=='tarnish' else .00025) for a,h in rim]
            for a,h in rim[::-1]:
                poly.append(xyz(a+step*rng.uniform(.21,1.03),h+step*rng.uniform(.26,1.21),
                                .00015 if mat=='tarnish' else .00025))
            fast.foil(poly[::-1],X*.00042,mat)
        for a,h in ((.019,.020),(.016,height-.018),(length-.019,.017)):
            p = V(xyz(a,h,-.0005))
            fast.rod(p,p-X*.002,.009,'key',12)
            fast.rod(p-.0018*X,p-.007*X,.0068,'nickel',6)
            fast.rod(p-.0068*X,p-.0074*X,.0032,'steel',8)
    b.end(.00045,1)
    fast.end()


def service_wiring(root,mats):
    """Two vidicon cables and the finder multicore drop into the rear drawers."""
    b = Parts('HeadFeed',root,mats)
    rot = Matrix.Rotation(AIM,3,'Z')
    for i,dx in enumerate((-.017,.017)):
        start = rot@V((FOLD+dx,0,-.470))
        dest = V((.078,.142+i*.051,-.365-i*.062))
        b.turn(dest,-X,[(0,.016),(.005,.016),(.006,.013),(.013,.013,'nickel'),
                  (.016,.010),(.028,.007,'lead')],'steel',14)
        b.pipe([start,start-Z*.026,start+X*.023-Z*(.057+.013*i),
                (-.116,.209+i*.019,-.545-i*.018),
                (-.027,.178+i*.031,-.502-i*.038),
                (.003,dest.y+.008,dest.z-.033),
                dest-X*.053,dest-X*.024],.0057,'loom' if i==1 else 'lead',10,6)
    d = rot@(-X)
    c = rot@V((FOLD-.078,0,FOCUS_Z))
    b.turn(c,d,[(-.002,.019),(.007,.019),(.008,.016),(.017,.016,'nickel'),
                 (.019,.014),(.026,.012,'lead')],'steel',16)
    dest = V((.078,.116,.249))
    b.turn(dest,-X,[(0,.021),(.008,.021),(.009,.017,'nickel'),(.027,.016),
              (.028,.012),(.039,.011,'lead')],'steel',18)
    centre = spline([c+d*.024,c+d*.055,(-.069,.081,.139),(-.031,.065,.134),
                     (-.003,.076,.172),(.004,.097,.221),(.021,.112,.244),
                     dest-.035*X],6)
    for i in range(4):
        pts = []
        for j,p in enumerate(centre):
            tangent = (centre[min(j+1,len(centre)-1)]-centre[max(j-1,0)]).normalized()
            e = tangent.cross(Y).normalized()
            f = e.cross(tangent)
            a = TAU*i/4+j*.035
            pts.append(p+.005*e*m.cos(a)+.005*f*m.sin(a))
        b.pipe(pts,.0032,'loom' if i==0 else 'lead',7)
    for i in (4,18,34):
        b.rod(centre[i-1],centre[i],.0091,'rubber',14)
    b.end()


def spare_flex(root,mats):
    """The spare is looped over the rail and strapped so its capped
    connectors can be found in the dark without fouling the column.
    """
    b = Parts('FlexClip',root,mats)
    y=.322
    b.box((-.341,y,.601),(.009,.046,.034),'key')
    b.box((-.346,y,.563),(.005,.022,.099),'brushed')
    b.box((-.374,y,.517),(.059,.023,.006),'zinc')
    b.box((-.402,y,.531),(.005,.022,.034),'brushed',Matrix.Rotation(.13,3,'Y'))
    b.end(.00145)
    b = Parts('SpareJumper',root,mats)
    for dy in (-.015,.015):
        u=V((-.344,y+dy,.606))
        b.rod(u,u-X*.006,.0055,'nickel',6)
    # A hand coil. Tangent blending into the unequal free tails.
    def flex(t):
        turn=(t/TAU+.25)
        w=.068+(.0027+.00195*turn)*m.cos(2*t-.32)
        h=.089-.0027*m.sin(1.77*t)
        return V((-.359-.01075*turn+.0027*m.sin(t+.4),
                  y+w*m.sin(t)-.006*m.sin(t*.25)-.004*m.sin(2*t-.2),
                  .447+h*m.cos(t)+.007*m.sin(t+.41)))
    strand=[flex(i*TAU/42) for i in range(-11,138)]
    strand=([V((-.361,.299,.319)),V((-.357,.288,.355)),
            V((-.355,.274,.381)),V((-.357,.262,.410))] + strand
            +[V((-.399,.391,.410)),V((-.397,.386,.375)),
              V((-.397,.376,.349)),V((-.391,.370,.323)),V((-.393,.368,.292))])
    b.pipe(strand,.00452,'flex',10)
    for i,(p,q) in enumerate(((strand[0],strand[1]),(strand[-1],strand[-2]))):
        t=(p-q).normalized()
        b.turn(p,t,[(-.010,.0049),(-.009,.0065),(-.002,.0065),(.003,.0077),
                  (.007,.0082),(.009,.010,'brushed'),(.022,.010,'satin'),
                  (.023,.009),(.027,.009,'key'),(.030,.010),(.039,.010,'rubber'),
                  (.041,.008)],'lacquer',16)
        b.rod(p-.008*t,p-.004*t,.0068,'oldIvory' if i==0 else 'webbing',14)
        b.rod(p-.021*t,p-.014*t,.0051,'key' if i==1 else 'ochre',14)
        b.rod(p+.013*t,p+.017*t,.0103,'steel',16)
    b.end()
    # Bindings follow the shape of each uneven bundle. A rectangular
    # cinch over the hook and a twisted tie across the foot of the loops.
    b = Parts('Cinch',root,mats)
    for i,t in enumerate((0.,3.48)):
        wraps=[flex(t+TAU*n) for n in range(4-i)]
        c=sum(wraps,V())/len(wraps)
        u = V((0,m.cos(t),-m.sin(t)))
        v = V((0,m.sin(t),m.cos(t)))
        w = (.0095,.0065)[i]
        for j in range(24):
            a=j*TAU/24
            s,h=m.sin(a),m.cos(a)
            r=1/(abs(s)**3.7+abs(h)**3.7)**(1/3.7)
            indices = b.points([c + (X*(.023-.0046*i+d)*s + v*(.0108+d)*h)*r + u*side
                     for side,d in ((-w,0),(-w,.0019),(w,.0019),(w,0))])
            if j: b.stitch(previous,indices,'webbing' if i==0 else 'sleeve')
            else: first=indices
            previous=indices
        b.stitch(indices,first,'webbing' if i==0 else 'sleeve')
        if i==0:
            b.box(c-X*.024,(.004,.018,.015),'key')
            b.box(c-X*.0261,(.0015,.012,.006),'satin')
        else:
            b.pipe([c-X*.018,c-X*.024-Z*.010,c-X*.019-Y*.004-Z*.020],
                     .0025,'sleeve',7,3)
    b.end()


def service_card(root,mats):
    """Small folded table clipped to the frame beside the pressure cell.
    Ragged tape, a ruled list of pencil readings and a creased lower flap.
    """
    b = Parts('CardClip',root,mats)
    b.box((-.338,.320,.053),(.0088,.147,.063),'anodized')
    b.box((-.342,.320,.084),(.004,.146,.004),'dural')
    for y in (.256,.385):
        b.rod((-.338,y,.074),(-.346,y,.074),.0032,'brushed',8)
    b.end(.00076)
    b = Parts('ScanCard',root,mats)
    def pos(s,t,delta=0):
        x = -.3444-max(0,t-.030)**1.37*.39-.017*s
        x += .0033*m.sin((s+.023)*43)*min(1.,max(0.,t-.02)*23.)
        x -= .0037*max(0.,1-abs(t-.048)*77.)
        return V((x-delta,.320-s-.024*t,.065-t+.037*s))
    rows=[0,.011,.027,.042,.048,.053,.069,.092]
    cols=[-.063,-.042,-.028,-.013,.016,.045,.063]
    for j,t in enumerate(rows):
        ids=b.points([pos(s,t) for s in cols])
        back=b.points([pos(s,t,-.00068) for s in cols])
        for i in range(1,len(cols)):
            if j:
                b.face((ids[i-1],ids[i],prev[i],prev[i-1]),'card',True)
                b.face((back[i],back[i-1],prevb[i-1],prevb[i]),'rules',True)
            if j in (0,len(rows)-1):
                edge=(ids[i-1],ids[i],back[i],back[i-1])
                b.face(edge if j==0 else edge[::-1],'rules')
        if j:
            for i in (0,-1):
                edge=(prev[i],ids[i],back[i],prevb[i])
                b.face(edge[::-1] if i==0 else edge,'rules')
        prev,prevb=ids,back
    # Double strip of masking tape laps the edge of the rail.
    for s,angle,h in ((-.045,-.12,.032),(.038,.082,.025)):
        for j,t in enumerate((-.016,-.007,.001,.012,h)):
            x = -.3428 if t<-.008 else -.3444
            pts=[pos(s+delta+angle*t,t,.0005) for delta in (-.008,.008)]
            if t<0:
                for pt in pts: pt.x=x
            ids=b.points(pts+[p+.00084*X for p in reversed(pts)])
            if j: b.stitch(prev,ids,'webbing',False)
            else: b.face(ids[::-1],'webbing')
            prev=ids
        b.face(ids,'webbing')
    # Faint ink. Vary pressure and length from line to line.
    rng=random.Random(SEED+221)
    for j in range(6):
        t=j*.0104+.024
        b.pipe([pos(s,t,.00055) for s in cols],.00034,'rules',5)
        if j==5: continue
        for s in (-.05,-.019,.021):
            w=rng.uniform(.012,.031)
            b.pipe([pos(s+w*i/8,t+.005+rng.uniform(-.002,.002),.00076)
                    for i in range(9)],rng.uniform(.00045,.00085),'key',5)
    b.pipe([pos(s,.014,.0007) for s in (-.025,-.012,.008,.018)],.00125,'key',6)
    b.end()


def build():
    col = bpy.data.collections.new('ALAMOS')
    bpy.context.scene.collection.children.link(col)
    mats = make_materials()
    rack_root = axis('Station',None,ORIGIN)
    panel = axis('Console',rack_root,SCREEN,(0,0,PANEL_ANGLE))
    bench = axis('BeamFrame',rack_root,(MIRROR.x,MIRROR.y,0),(0,0,AIM))
    rack(rack_root,mats)
    couplings(rack_root,mats)
    chipped_fittings(rack_root,mats)
    spare_flex(rack_root,mats)
    service_card(rack_root,mats)
    service_wiring(rack_root,mats)
    controls(panel,mats)
    monitor(panel,mats)
    wiring(panel,mats)
    servo(bench,mats)
    vertical_bench(bench,mats)
