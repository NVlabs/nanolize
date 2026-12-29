"""London • Queen Mary College, 001. Front elevation looks along +Y.
Dimensions in the workshop drawings below are millimetres from the station
centre QMC. Mesh vertices and object transforms are stored in metres.
F, B, T and GROUND are the front, back, cabinet roof and deck levels.
S and D locate the scanner and dewar. All small offsets below are local.
The eccentric and slide use F keys. Three wire lengths flex and a tag sways.

For shot work:
 * scanner pose: FLAT_ANGLE, FLAT_TIP, reflected_stay() and flat()
 * reflection balance: first_surface(), cryo_finish() and acrylic()
 * optical carriage: optic_stack(), carriage(), crank() and scan_keys()
 * contact details: panel_rubs(), handling(), lead_saddle() and wiring()
 * repeated fasteners and stock shapes share data within the package
 * shell, upper end and moving bench can each be read from build() at end

Only Blender-native geometry, nodes and actions leave this file. No handlers.
"""
import bpy
from math import sin, cos, pi, tau, radians, sqrt, atan2, asin
from mathutils import Vector as V, Quaternion
from mathutils.geometry import tessellate_polygon
import random
import base, shared, craft

SEED = 300673
PANEL_SCREWS, OPTIC_SCREWS = 44, 16
N_PIPES, N_CABLES, N_TERMINALS = 4, 7, 9
N_CLIPS, N_VANES, N_PILLARS = 3, 4, 4
HALF_DIVISIONS, SCALE_PITCH, INDEX_OFFSET = 35, 1., -13
REPLACEMENTS = (6,32)
SHAFT_R = 5.25
CRANK_R = 500*base.SCAN_STROKE
FLAT_ANGLE = -57.0
FLAT_TIP = -2.2
PREFIX = 'LONDON_'
Z,Y,X,P = (0,0,1),(0,1,0),(1,0,0),(0,-1,0)
def dx(x): return round(1000*(x-base.QMC),5)
def xyz(p): return (dx(p[0]),p[1]*1000,p[2]*1000)

L,R=map(dx,base.L_X)
F,B,T,GROUND=[1000*x for x in (base.FRONT,base.BACK,base.L_TOP,base.FLOOR)]
GL,GR=map(dx,base.GUARD_X)
GY=1000*base.GUARD_Y
GB,GT=[1000*x for x in base.GUARD_Z]
PL,PR=map(dx,base.PANEL_X)
PB,PT=[1000*x for x in base.PANEL_Z]
TL,TR=map(dx,base.TAPE_X)
TB,TT=[1000*x for x in base.TAPE_Z]
LOWER_FIXINGS=(-317,-188,-130,dx(base.PLOT_X[1])+13)
S=xyz(base.SCAN)
D=xyz(base.CRYO)

# --- Finishes and local signs of use ---------------------------------------

def make_finishes():
    global M
    M={k:shared.finish(k,'LONDON_Shop') for k in
       ('rack','white','alloy','steel','ink','rubber','gasket','loom','testlead','red')}
    for key,hx,metal,rough in [
        ('Ivory','#D5D0BE',.12,.425),('Shadow','#292727',.24,.59),
        ('Dural','#B2B2AA',.78,.36),('Zinc','#9C9B90',.77,.38),
        ('Nickel','#D4D5CB',.89,.204),('Iron','#5A5350',.82,.34),
        ('BlackOxide','#38383A',.68,.39),('Woodruff','#B39564',.8,.275),
        ('Gunmetal','#424249',.5,.355),('Tool','#CACAC6',.82,.292),
        ('Green','#365F40',.095,.35),('Bottle','#274939',.19,.4),
        ('Dewar','#DA9D50',.80,.308),('Brass','#EBC074',.88,.26),
        ('Gilt','#EBB95D',.84,.20),('Braze','#B77849',.74,.35),
        ('Copper','#B16D46',.78,.29),('Crimp','#903527',.15,.37),
        ('Flex','#1F1D1E',.014,.355),('Seal','#343734',.04,.55),
        ('Mirror','#F1F4F6',.995,.028),('GlassEdge','#99B1A7',.48,.227),
        ('Bakelite','#40191C',.04,.218),('Paper','#C9BF9C',.06,.61),
        ('Oil','#90734F',.65,.212),('Ochre','#D1A354',.1,.5),
        ('Alumina','#DDDACE',.44,.265),('Lead','#4E4844',.34,.46)]:
        M[key]=base._mat(PREFIX+key,hx,metal,rough)
    for i,k in enumerate(('Ivory','rack','Green','Bottle','Dural','Nickel','Zinc',
                          'Iron','Brass','Dewar','Gunmetal','Tool','BlackOxide')):
        craft.vary(M[k],.007,.092,.068,15+i*.54,seed=.1+i*.31)


# Mill texture is only used to vary the finish of the metal. Cleaned optics
# don't inherit either texture. "Contact" is isolated to a few worked areas.
class Wear:
    def __init__(self,key,source=None):
        if source:
            M[key]=M[source].copy()
            M[key].name=PREFIX+key
        self.t=M[key].node_tree
        self.p=craft.principled(M[key])
        self.link=self.t.links.new
        self.co=self.t.nodes.new('ShaderNodeTexCoord').outputs['Object']
        axis=self.t.nodes.new('ShaderNodeSeparateXYZ')
        self.link(self.co,axis.inputs[0])
        self.x,self.y,self.z=axis.outputs[:]
    def op(self,op,a,b=None):return craft._math(self.t,op,a,b)
    def add(self,a,b):return self.op('ADD',a,b)
    def mul(self,a,b):return self.op('MULTIPLY',a,b)
    def sub(self,a,b):return self.op('SUBTRACT',a,b)
    def peak(self,a,b):return self.op('MAXIMUM',a,b)
    def offset(self,p,scale=(1,1,1)):
        n=self.t.nodes.new('ShaderNodeVectorMath');n.operation='SUBTRACT'
        self.link(self.co,n.inputs[0]);n.inputs[1].default_value=p
        v=self.t.nodes.new('ShaderNodeVectorMath');v.operation='MULTIPLY'
        self.link(n.outputs[0],v.inputs[0]);v.inputs[1].default_value=scale
        return v.outputs[0]
    def norm(self,p):
        n=self.t.nodes.new('ShaderNodeVectorMath');n.operation='LENGTH'
        self.link(p,n.inputs[0]);return n.outputs['Value']
    def map(self,a,x,y,u,v):
        n=self.t.nodes.new('ShaderNodeMapRange')
        for sock,val in zip(('From Min','From Max','To Min','To Max'),(x,y,u,v)):
            n.inputs[sock].default_value=val
        self.link(a,n.inputs[0]);return n.outputs[0]
    def spot(self,pos,radii,power=1):
        d=self.norm(self.offset([v*.001 for v in pos],[1000/v for v in radii]))
        return self.map(d,.1,1,power,0)
    def grain(self,scale,detail=3,direction=None):
        co=self.offset((0,0,0),direction) if direction else self.co
        return craft._noise(self.t,scale,detail,coords=co).outputs[0]
    def get(self,key):return craft._source(self.t,self.p.inputs[key],'RGBA' if key=='Base Color' else 'VALUE')
    def set(self,key,sock):self.link(sock,self.p.inputs[key])
    def rough(self,delta):
        self.set('Roughness',self.add(self.get('Roughness'),delta))
    def tint(self,fac,hx):
        self.set('Base Color',craft._mix_color(self.t,fac,self.get('Base Color'),shared._linear(hx)))
    def bump(self,sock,distance,strength):
        n=self.t.nodes.new('ShaderNodeBump')
        n.inputs['Distance'].default_value=.001*distance
        n.inputs['Strength'].default_value=strength
        self.link(sock,n.inputs['Height']);self.set('Normal',n.outputs['Normal'])
    def photo(self,k,scale,off,angle=(0,0,0)):
        import assets
        mp=self.t.nodes.new('ShaderNodeMapping')
        self.link(self.co,mp.inputs[0])
        mp.inputs['Scale'].default_value=(1/scale,)*3
        mp.inputs['Location'].default_value=off
        mp.inputs['Rotation'].default_value=angle
        im=self.t.nodes.new('ShaderNodeTexImage')
        key='rough' if k in ('acg_metal009','acg_paintedmetal004') else 'opacity'
        # Do not borrow or rename another package's datablock.
        name=PREFIX+k
        img=bpy.data.images.get(name)
        if not img:
            img=bpy.data.images.load(assets.path(k,key),check_existing=False)
            img.name=name
            img.colorspace_settings.name='Non-Color'
        im.image=img
        im.projection='BOX';im.projection_blend=.16
        self.link(mp.outputs[0],im.inputs[0])
        return im.outputs[0]

def green_enamel():
    w=Wear('Cell_paint','Green')
    cast=w.grain(745,4)
    cloud=w.grain(43,4)
    w.p.inputs['Coat Weight'].default_value=.215
    w.p.inputs['Coat Roughness'].default_value=.255
    # Hammer-finish stove enamel. The flake gathers round shallow dimples,
    # less pronounced where the green has been rubbed down at assembly.
    n=w.t.nodes.new('ShaderNodeTexVoronoi')
    n.feature='SMOOTH_F1'
    n.inputs['Scale'].default_value=495
    n.inputs['Smoothness'].default_value=.32
    w.link(w.co,n.inputs['Vector'])
    pit=w.add(n.outputs['Distance'],w.mul(w.sub(cast,.5),.59))
    powder=w.map(pit,.29,.81,.039,.204)
    w.tint(w.map(cloud,.31,.71,.008,.241),'#859B57')
    w.tint(w.mul(powder,.694),'#79A881')
    w.tint(w.map(w.z,.044,-.055,0,.209),'#214230')
    # The annulus protected by the old seat edge and the debris caught
    # by the washers stay dark when the high spots are wiped.
    def radial(x,z):
        return w.norm(w.offset((x*.001,0,z*.001),(1,0,1)))
    fast=0
    for x in (-45,45):
        for z in (-45,45):
            fast=w.peak(fast,w.map(radial(x,z),.0064,.0091,1,0))
    seat=w.map(radial(0,0),.048,.0506,1,0)
    grime=w.mul(w.peak(fast,seat),w.map(w.add(cast,cloud),.54,1.43,.16,.97))
    w.tint(grime,'#29261B')
    # Bright chips just where the cell has been lifted by the corners.
    # The side blow went across the rolled edge, flaking the outer
    # colour on one side and scraping through to metal on the other.
    torn=w.grain(1041,3,(1.1,1,.46))
    damage=w.peak(w.spot((54.89,-8.58,31.5),(1.35,1.89,3.29)),
                  w.spot((55.11,-7.73,32.51),(.96,2.43,1.34)))
    damage=w.peak(damage,w.spot((54.41,-8.99,29.26),(1.1,1.26,2.72),.82))
    damage=w.mul(damage,w.map(torn,.26,.64,.18,1.32))
    for loc,r in [((-31,-8.7,55.1),(6.6,4.3,2.0)),((43,-8.4,-55.4),(8,4,2.65))]:
        damage=w.peak(w.spot(loc,r),damage)
    dist=w.peak(w.op('ABSOLUTE',w.x),w.op('ABSOLUTE',w.z))
    edge=w.mul(w.map(dist,.05375,.0555,0,.392),w.map(w.op('ABSOLUTE',w.y),.005,.008,0,1))
    # Desaturate and scuff one edge where the cell comes out of the rig.
    # Use a patch of the CC0 painted metal roughness only around the tools.
    scuff=w.photo('acg_paintedmetal004',.176,(.55,.44,.62),(0,.217,0))
    touch=w.peak(w.spot((45,-8,36),(21,7,28)),w.spot((-37,-8,51),(25,9,12)))
    touch=w.peak(touch,w.spot((48,-9,-49),(36,6,16)))
    rub=w.mul(touch,w.map(scuff,.145,.585,0,1))
    w.tint(w.mul(rub,.36),'#9B9464')
    mask=w.add(w.add(w.peak(edge,damage),w.mul(w.sub(cast,.48),1.108)),w.mul(rub,.62))
    bruise=w.map(mask,.485,.627,0,1)
    chip=w.map(mask,.635,.692,0,1)
    w.tint(bruise,'#897E54')
    w.tint(chip,'#C2C3B9')
    w.set('Metallic',w.add(w.get('Metallic'),w.mul(chip,.61)))
    w.rough(w.sub(w.map(cast,.21,.77,-.127,.129),w.mul(chip,.10)))
    basecoat=w.add(cast,w.add(w.mul(cloud,1.15),w.mul(pit,1.16)))
    w.bump(w.sub(basecoat,w.mul(bruise,3)),.059,.38)
    w.set('Coat Normal',w.get('Normal'))

def mill_marks():
    # Subtle differences in rolled, turned and handled metal.
    for k,scale,offset in [('Tool',.219,(.74,.3,.45)),('Dural',.319,(.34,.8,.83)),
                            ('Zinc',.23,(.51,.34,.66)),('Dewar',.373,(.71,.61,.9)),
                            ('Iron',.208,(.33,.08,.61))]:
        w=Wear(k)
        tooth=w.photo('acg_metal009',scale,offset,(0,0,0))
        mask=w.map(tooth,.35,.61,0,.088)
        w.tint(mask,'#50483F' if k!='Dewar' else '#824B2A')
        w.rough(w.map(tooth,.316,.631,-.054,.052))
        w.bump(tooth,.012,.41)
    for k,rough,scale in [('Nickel',.066,690),('Brass',.098,1600),('Gilt',.09,1200),
                           ('Alumina',.065,1920),('BlackOxide',.13,1370)]:
        w=Wear(k)
        grain=w.grain(scale,2,(.093,.093,1))
        w.rough(w.map(grain,.23,.78,-rough*.52,rough*.58))
        w.bump(grain,.007,.21)
    w=Wear('Pull_finish','Dural')
    # Origin of each bent pull is at the bottom retaining screw.
    touches=w.peak(w.spot((2,-51,57),(14,23,39)),w.spot((-2,-52,132),(13,30,49)))
    wear=w.mul(touches,w.add(.45,w.grain(194,3,(1,1,.35))))
    w.tint(wear,'#E4E4DA')
    w.rough(w.mul(wear,-.23))
    w.rough(w.mul(touches,w.mul(.18,w.photo('acg_fingerprints009',.127,(.17,.54,.31),(0,0,0)))))
    w=Wear('Handled','Tool')
    # Exposed folded side is visible in profile before we see the flat.
    # A pale etched face between bright, polished returns.
    w.p.inputs['Metallic'].default_value=.39
    w.tint(.38,'#E8E5D9')
    w.rough(.066)
    hold=w.photo('acg_fingerprints009',.151,(.41,.47,.88),(0,0,0))
    w.rough(w.mul(.122,hold))
    # Cross-grain, starting on bare metal beside the two adjusters.
    polish=w.photo('acg_metal009',.086,(.42,.75,.14))
    bosses=w.map(w.op('ABSOLUTE',w.sub(w.op('ABSOLUTE',w.z),.019)),.0032,.0082,1,0)
    w.tint(w.map(polish,.27,.70,0,.213),'#554638')
    w.tint(w.mul(bosses,w.map(polish,.35,.59,.01,.47)),'#594337')
    w.rough(w.map(polish,.265,.675,-.063,.109))

def cryo_finish():
    w=Wear('Tank','Dewar')
    # This body is the one broad area frequently seen both directly and
    # reflected. Preserve the rolled sheen. Residue sits by the two clamps.
    seam=w.peak(w.map(w.z,.046,.082,0,1),w.map(w.z,-.066,-.108,0,1))
    clouds=w.grain(32,5)
    drift=w.grain(120,3,(.27,.27,1.4))
    mask=w.mul(seam,w.add(w.mul(drift,.67),w.mul(clouds,.48)))
    w.tint(w.mul(mask,.73),'#996733')
    w.rough(w.mul(mask,.097))
    w.rough(w.map(drift,.2,.8,-.036,.046))
    w.p.inputs['Metallic'].default_value=.847
    # The hand contact on the spun cone has a soft print inside it. Keep
    # the upright side of the flask much cleaner and more reflective.
    prints=w.photo('acg_fingerprints009',.256,(.662,.328,.03),(0,.22,0))
    fingers=w.peak(w.spot((29,-61,155),(49,46,35)),
                   w.spot((0,-98,58),(56,29,38)))
    oil=w.mul(fingers,w.add(w.map(clouds,.37,.682,.04,.61),w.mul(prints,.83)))
    w.tint(w.mul(oil,.78),'#915C29')
    w.rough(w.mul(oil,.168))
    toned=w.map(w.op('ABSOLUTE',w.sub(w.z,.134)),.002,.016,1,0)
    tinned=w.mul(toned,w.map(w.add(drift,clouds),.627,1.36,.19,.74))
    w.tint(tinned,'#7E492C')
    w.rough(w.mul(tinned,.13))
    w=Wear('Jacket_brass','Brass')
    stain=w.photo('acg_surfaceimperfections003',.263,(.64,.48,.34),(.1,.23,-.67))
    slip=w.photo('acg_metal009',.254,(.17,.7,.55))
    struck=w.spot((-6,-102,41),(28,12,24))
    scuff=w.peak(struck,w.map(w.z,.018,.001,0,.41))
    cast=w.grain(83,4)
    tide=w.mul(w.add(w.mul(stain,1.25),w.mul(slip,.8)),w.add(.26,scuff))
    w.tint(w.mul(tide,.86),'#8C5224')
    w.tint(w.mul(w.map(cast,.4,.74,.04,.39),w.map(slip,.23,.61,.08,.95)),'#845B29')
    w.rough(w.map(slip,.22,.645,-.095,.107))
    w.rough(w.mul(tide,.12))
    w.bump(slip,.028,.29)
    w=Wear('Dull_case','Dural')
    w.tint(.35,'#75746D')
    w.rough(.036)
    w=Wear('Mill_white','Tool')
    # Pickled face of the detector housing. Keep a bright shoulder only
    # on the turned insert so the plate falls back in the oblique view.
    w.tint(.49,'#6C6D63')
    w.p.inputs['Metallic'].default_value=.68
    w.rough(.183)
    w=Wear('Spun_disk','Dural')
    w.rough(.056)
    w=Wear('Signal_lead','Flex')
    w.p.inputs['Coat Weight'].default_value=.105
    w.p.inputs['Coat Roughness'].default_value=.27
    w.rough(w.map(w.grain(233),.21,.7,-.067,.052))
    w.bump(w.grain(921,3),.035,.38)

def bulkhead():
    # A short elbow returns the pickup to a plug on the inside of the
    # outboard return, clear of the two lower drum pillars.
    x,y,z=-403,-202,365
    box('Terminal_block',(-416,y,z),(12,43,59),'Gunmetal',2)
    cyl('Socket_nut',(-411,y,z),X,14,8,'Zinc',6,1)
    cyl('Bushing',(-409,y,z),X,10.8,12,'Iron',24)
    cyl('Elbow',(x,y,z),Z,9,17,'Woodruff',28,.68)
    cyl('Swivel',(x,y,z-12),Z,8,16,'Zinc',8,.81)
    cyl('Return_elbow',(x,y,z-29),Z,6.5,19,'BlackOxide',24,.68)
    for i in (-1,1):
        screw('Panel_socket',(-410,y,z+22*i),3,X,mat='Iron')
    # Low-contrast lacing bands, deliberately separated.
    for a,b in [((-392,-225,283),(-399,-209,316)),((-265.48,-314,262.5),(-267,-314,252.32))]:
        n=(V(b)-V(a)).normalized()
        for t in (.0,2.27,4.3):
            cyl('Lace',V(a)+t*n,n,4.64,1.9,'Paper' if a[0]<-350 else 'Lead',16,.42)
    # Short bakelite insulators and a functioning clamp around the return.
    box('Plug_base',(-292,-282,296),(15,7,17),'BlackOxide',2.1)
    cyl('Connector',(-292,-283,296),P,7.2,8,'Tool',20,.71)
    cyl('Cable_seal',(-292,-290,296),P,5.13,5.6,'Iron',20,.7)
    for a,b in [((-256,-305,331),(-256,-320,326)),((-377,-213,436),(-377,-224,435))]:
        n=(V(b)-V(a)).normalized()
        for t in (0,1.93,3.85,5.81):
            ring('Strain_relief',V(a)+t*n,n,6.23,3.1,1.51,'Flex',20,.33)

def cabinet_finish():
    w=Wear('Panel_finish','Ivory')
    # Local origin of the cream fascia is at the panel midpoint, z -125.
    # Skin dirt is concentrated by the grip, the chart clips and the pulls.
    x,y,z=xyz(base.GRIP)
    z-=.5*(TT+1.3+1.1)
    grip=w.spot((x,-4,z),(87,14,92))
    handles=w.map(w.op('ABSOLUTE',w.x),.383,.436,0,1)
    worn=w.peak(grip,handles)
    grain=w.grain(30,4)
    fine=w.grain(847,4)
    skin=w.photo('acg_fingerprints009',.151,(.41,.22,.05),(0,0,0))
    use=w.add(w.mul(.63,skin),w.mul(.52,grain))
    w.tint(w.mul(worn,use),'#998364')
    w.tint(w.map(fine,.29,.73,0,.081),'#524735')
    w.rough(w.sub(w.map(grain,.34,.72,-.06,.083),w.mul(worn,w.mul(.28,use))))
    w.bump(fine,.062,.4)
    panel_rubs(w,x,z,fine)
    handling(w)
    fastening_stains(w)

def first_surface():
    # A fine grey bloom along the bevel, away from the clear diameter.
    # The central silver carries only what the actual optical path sends it.
    w=Wear('Moving_silver','Mirror')
    rad=w.norm(w.offset((0,0,0),(1,1,0)))
    fine=w.grain(1123,3)
    dust=w.grain(253,5)
    irregular=w.add(w.mul(fine,.00064),w.mul(w.grain(74,3),.0022))
    edge=w.map(w.add(rad,irregular),.04305,.04492,0,1)
    haze=w.mul(w.mul(w.mul(edge,edge),dust),.41)
    w.rough(haze)
    w.tint(w.mul(haze,.65),'#7F9076')
    w.set('Metallic',w.sub(w.get('Metallic'),w.mul(haze,1.72)))

def handling(w):
    """No applied labels. After the trolley tests the cream enamel retains
    some dull gum and thumb rub alongside the handle, away from the chart."""
    skin=w.photo('acg_fingerprints009',.284,(.62,.23,.55))
    broad=w.grain(32,4,(.94,1,1.77))
    tooth=w.grain(238,3,(.56,1,1))
    near=w.peak(w.spot((-207,-4,28),(179,39,79)), w.spot((-39,-4,41),(67,45,64)))
    press=w.mul(near,w.add(w.mul(skin,.28),w.map(broad,.25,.74,0,.215)))
    w.tint(press,'#776856')
    w.rough(w.mul(press,-.284))
    # Only the shaded lower part of a peeled strip retains a little gum.
    dx=w.add(w.x,.248)
    dy=w.sub(w.z,.021)
    a=w.op('ABSOLUTE',w.add(dx,w.mul(dy,-.095)))
    b=w.op('ABSOLUTE',w.add(dy,w.mul(dx,.095)))
    da=w.add(w.sub(a,.033),w.mul(w.sub(tooth,.5),.013))
    db=w.add(w.sub(b,.0087),w.mul(w.sub(tooth,.5),.0037))
    dist=w.peak(da,db)
    gum=w.map(dist,-.0011,.0007,1,0)
    edge=w.map(w.op('ABSOLUTE',dist),.0002,.002,1,0)
    calm=w.mul(w.map(broad,.22,.69,.02,.417),w.map(dx,-.035,.029,1,.12))
    w.tint(w.mul(calm,w.add(gum,w.mul(.6,edge))),'#9B793E')
    w.rough(w.mul(w.mul(calm,gum),.34))
    # Wipe around the lower row of screws, shadows under old washers.
    spill=w.map(w.z,-.089,-.126,0,1)
    w.tint(w.mul(spill,w.map(tooth,.31,.82,.04,.25)),'#7F786A')
    spots=0
    for x in LOWER_FIXINGS:
        spots=w.peak(spots,w.spot((x,-4,-111.7),(13,14,13)))
    w.tint(w.mul(spots,w.map(broad,.16,.75,.31,.79)),'#655B48')
    w.rough(w.mul(spots,-.155))

def fastening_stains(w):
    """The cream access face from the installation photo. A cleaner
    rectangle where a note was, then a faint thumb sweep off the fastener.
    Only colour and roughness change behind the hand controls."""
    cotton=w.photo('acg_surfaceimperfections003',.376,(.13,.64,.27),(.22,.1,-.13))
    scum=w.grain(46,4)
    grain=w.grain(391,4,(.33,1,1))
    rub=w.map(w.add(scum,w.mul(cotton,.76)),.39,.88,.012,.5)
    grime=w.peak(w.spot((-242,-4,22),(87,15,46)),w.spot((-96,-4,26),(31,12,40)))
    dark=w.mul(rub,grime)
    w.tint(dark,'#826C4C')
    w.rough(w.mul(dark,-.238))
    j=w.add(w.x,.239)
    k=w.sub(w.z,.012)
    d=w.norm(w.offset((-.239,0,.012),(1,0,1)))
    ring=w.map(w.op('ABSOLUTE',w.sub(d,.0111)),.0001,.0026,.61,.02)
    pad=w.map(d,.008,.023,.91,0)
    w.tint(w.mul(w.peak(ring,pad),w.map(grain,.22,.71,.38,1.19)),'#6A4B30')
    # A ragged shadow left by the original marking tape. Slightly
    # off-square. The periphery catches more than the middle.
    X=w.op('ABSOLUTE',w.add(w.sub(j,.061),w.mul(k,.055)))
    Z=w.op('ABSOLUTE',w.sub(w.sub(k,.014),w.mul(j,.055)))
    sd=w.peak(w.sub(X,.032),w.sub(Z,.0161))
    sd=w.add(sd,w.mul(w.sub(grain,.5),.0027))
    field=w.map(sd,.0018,-.0012,0,.278)
    rim=w.map(w.op('ABSOLUTE',sd),0,.00166,.632,0)
    edge=w.mul(w.map(scum,.35,.67,.016,.634),rim)
    w.tint(field,'#EEE8D3')
    w.tint(edge,'#725631')
    w.rough(w.add(w.mul(field,-.331),w.mul(edge,.29)))
    # Discoloured enamel around the two fasteners directly above TAPE.
    for xx in (-.188,-.13):
        dist=w.norm(w.offset((xx,0,-.1117),(1,0,1)))
        edge=w.map(w.op('ABSOLUTE',w.sub(dist,.00561 if xx<-.18 else .0071)),.0002,.00187,.97,0)
        w.tint(w.mul(edge,w.map(scum,.22,.73,.23,.91)),'#53422B')
        slip=w.spot((1000*xx+2,-4,-118.2),(9,6,15))
        dust=w.mul(slip,w.map(cotton,.01,.26,.113,.82))
        w.tint(dust,'#877458')
    # The top surface is dry. Along the lower return the cuff has
    # abraded the front of the fold down to grey primer in two places.
    edge=w.map(w.z,-.12,-.1258,0,1)
    near=w.peak(w.spot((-165,-4,-124),(63,12,7)),w.spot((31,-4,-124),(34,14,9)))
    strip=w.mul(edge,near)
    w.tint(w.mul(strip,w.map(grain,.35,.71,.064,1.04)),'#6B6156')
    w.rough(w.mul(strip,-.189))

def access_face():
    # All small fittings on this surface sit in the shadow of the rack
    # valance. The port-side installation photograph shows two strips of
    # dark blue marking tape by a single quarter-turn fastener.
    p='Operator_panel_'
    M['Indigo']=base._mat(PREFIX+'Indigo','#606B73',.033,.453)
    M['Gum']=base._mat(PREFIX+'Gum','#A69061',.046,.523)
    w=Wear('Indigo')
    spot=w.photo('acg_metal009',.107,(.755,.462,.078))
    w.rough(w.map(spot,.22,.668,-.177,.195))
    w.tint(w.map(spot,.22,.67,.026,.212),'#AEAD97')
    w=Wear('Worn_pin','Zinc')
    w.tint(.29,'#634F35')
    w.rough(.049)
    x,z=-239,-113.3
    turn(p+'Seat',(x,F+.17,z),P,[(0,9.58),(.31,9.58),(.86,8.98),(1.16,8.03),
          (1.16,6.77),(.5,6.05),(.35,4.5)],'Worn_pin',40,hollow=True)
    cyl(p+'Fibre',(x,F-.043,z),P,6.56,.686,'Lead',28,.26)
    pin=screw(p+'Lock',(x,F-.563,z),4.39,P,mat='Tool')
    pose(pin,P,.467)
    # Kept out of the actuator footprint and well clear of the chart.
    back=[(-1.04,-5.7),(42,-5.77),(42.74,-5),(41.8,-3.42),
          (43.68,-2.39),(43.62,-.59),(42.31,.71),(-.96,.28)]
    points=[(.55,-5.48),(38,-5.4),(40.16,-4.27),(38.31,-1.47),
            (38.63,.32),(2,.19),(.56,-.28)]
    a=plate(p+'Old_gum',(-257,F-.069,-91.17),back,.19,'Gum',.046)
    a.rotation_euler.y=-.052
    a=plate(p+'Locator',(-257,F-.207,-91.17),points,.238,'Indigo',.068)
    a.rotation_euler.y=-.052
    band=[(-4.89,-34.71),(-3.81,-33.93),(-1.77,-34.41),(-.98,-33.91),(.21,-33.1),
          (.14,.01),(-4.88,.26)]
    a=plate(p+'Return',(-252,F-.116,-97.07),band,.31,'Indigo',.077)
    a.rotation_euler.y=.012
    for j,(u,h,l) in enumerate(((8.28,-3.94,3.2),(10.2,-3.93,1.51),(33,-1.51,2.18))):
        fine_scar(p+'Scuff',(-257+u,F-.356,-91.17+h+.05*u),
             (-257+u+l,F-.355,-90.86+h+.05*u),P,.52,'Gum',seed=j+37)
    # A short graphite reference mark on the creamy enamel. Do not fill
    # the frame with lettering. The watch and chart carry the figures.
    line(p+'Stroke',[(-234.11,F-.093,-102.85),(-231.85,F-.056,-100.14),
                      (-228.4,F-.037,-96.51)],.37,'Lead',7,4)
    # Small screw holes flaked to the primer and the highlights of
    # screwdriver scratches by the slot. No fasteners protrude into TAPE.
    patches=[]
    rnd=random.Random(SEED+489)
    for xc,zc,r,ma in ((-188,-237,5.11,3.9),(-130,-237,5.9,5.55),(-239,-113,10.3,2.94)):
        for d in (.87,1.19,3.36,3.81,4.49):
            a=d+.51*ma
            patches.append((xc+r*cos(a),zc+r*sin(a),rnd.uniform(.74,3.37),
                            rnd.uniform(.52,1.28),a+1.47))
    for xc in (-179,-176,-165,-164,-153,-111,9,27,29,32,47):
        patches.append((xc,-249.96+rnd.uniform(-.6,.47),rnd.uniform(1.4,6.3),
                        rnd.uniform(.55,1.3),rnd.uniform(-.21,.3)))
    broken_finish(p+'Flake',patches,F,'Zinc','Gum',seed=59)
    for j,(u,h,w,a,sz) in enumerate((
        (-173,-248.94,32.4,.031,.78),(-171,-248.21,18.37,.045,.46),
        (-152,-246.4,22,.026,.49),(-122,-238.74,17.36,-.08,.419),
        (-186,-232.31,15,.682,.47),(-190,-231.84,14,.643,.31),
        (-243,-122.21,9.51,-2.11,.61),(-231,-118.74,21,.372,.49),
        (-229,-117.41,12.6,.307,.4),(-99,-93.24,5,.307,.35),
        (-115,-93.46,21,.211,.55),(-115,-94.51,16,.223,.26),
        (-143,-82.52,28,.185,.39),(-212,-57.39,24,.254,.36),
        (-277,-147.48,45,.087,.49),(-280,-149.07,27,.056,.41))):
        fine_scar(p+'Slip',(u,F-.046,h),(u+w*cos(a),F-.039,h+w*sin(a)),
                  P,sz,'Iron' if j in (0,4,7,8,13) else 'Worn_pin',seed=45+j)


def panel_rubs(w,x,z,fine):
    # An old washer has travelled round the shaft. Only the enamel changes,
    # leaving the planned footprint of the hand controls unconstrained.
    r=base.GRIP_R*1.43
    delta=w.offset((x*.001,-.004,z*.001),(1,0,1))
    d=w.norm(delta)
    skin_arc=w.spot((x-14,-4,z+36),(65,12,40))
    soft=w.map(w.op('ABSOLUTE',w.sub(d,r)),.0003,.0065,.49,0)
    scrape=w.mul(soft,w.mul(skin_arc,w.add(.22,fine)))
    w.tint(scrape,'#695546')
    w.rough(w.mul(scrape,-.17))
    # Flecks of exposed undercoat where sleeves catch the bottom edge.
    near_lower=w.map(w.z,-.116,-.126,0,1)
    grain=w.grain(305,3,(.19,1,1))
    scar=w.map(w.add(w.mul(near_lower,.35),w.add(w.mul(fine,.49),w.mul(grain,.51))),
                .96,1.04,0,.92)
    w.tint(scar,'#716861')
    w.set('Metallic',w.add(w.get('Metallic'),w.mul(scar,.562)))

def shaft_finish():
    # The porous bronze bushes push a thin, uneven bead towards the ends of
    # the stroke. Darker oil collects below, principally along the near rail.
    w=Wear('Track','Nickel')
    r=w.grain(2810,2,(1,1,.025))
    ripple=w.grain(454,3,(1.35,1.35,.48))
    crest=w.add(w.z,w.mul(w.sub(ripple,.5),.0021))
    travel=w.mul(w.map(crest,.037,.041,0,1),w.map(crest,.161,.166,1,0))
    grease=w.peak(w.map(crest,.029,.042,.82,0),w.map(crest,.158,.168,0,.68))
    w.tint(w.mul(grease,r),'#927452')
    w.rough(w.mul(travel,-.046))
    w.rough(w.map(r,.21,.79,-.073,.085))
    w.bump(r,.008,.23)
    # The rear of the pair has a duller finish, with a broken near-dry
    # smear just outside the point the wiper reverses.
    w=Wear('Rear_track','Track')
    smudge=w.grain(362,3,(.33,1,1.13))
    stain=w.mul(w.map(w.op('ABSOLUTE',w.sub(w.z,.035)),.001,.014,1,0),
                w.map(smudge,.24,.76,0,.147))
    w.rough(w.add(.035,w.mul(stain,.102)))
    w.tint(stain,'#665739')
    w=Wear('Track_oil','Oil')
    w.p.inputs['Coat Weight'].default_value=.61
    w.p.inputs['Coat Roughness'].default_value=.092
    w.p.inputs['Metallic'].default_value=.69
    w.p.inputs['Roughness'].default_value=.216
    w.tint(w.map(w.grain(498),.23,.62,.49,.94),'#754522')
    # Sliding film left on the yoke. Strongest near the roller slot and
    # the passages where the two felt-faced slipper plates are fixed.
    w=Wear('Follower','Dural')
    d=w.op('ABSOLUTE',w.x)
    turn=w.map(d,.0072,.011,1,0)
    dark=w.map(w.op('ABSOLUTE',w.z),.029,.035,1,0)
    drawn=w.grain(642,4,(2.4,1,.175))
    greasy=w.mul(w.mul(dark,turn),w.map(drawn,.26,.71,.14,.83))
    w.tint(greasy,'#635138')
    cres=w.norm(w.offset((0,0,.02816),(1,0,1)))
    edge=w.map(w.op('ABSOLUTE',w.sub(cres,.00741)),.0001,.004,.82,0)
    w.tint(w.mul(edge,w.map(drawn,.31,.745,.28,1.08)),'#664422')
    w.rough(w.mul(edge,-.113))
    # The bearing throws a little oil up at the closed end.
    lip=w.spot((1,-5,33.5),(13,5,6))
    clings=w.mul(lip,w.map(w.grain(352,3),.21,.62,.114,1.19))
    w.tint(clings,'#786033')
    w.rough(w.mul(clings,-.123))
    w.rough(w.mul(greasy,-.17))
    grind=w.grain(2420,3,(.09,1,1))
    w.rough(w.map(grind,.22,.75,-.087,.086))
    w.bump(grind,.009,.32)
    w=Wear('Slider_shoe','Bottle')
    w.tint(.117,'#59673C')
    near=w.norm(w.offset((0,0,0),(1,0,1)))
    seat=w.mul(w.map(near,.00326,.00531,.799,0),w.add(w.grain(292),.42))
    w.tint(seat,'#312918')
    w.rough(w.mul(seat,-.163))
    w.rough(w.map(w.grain(82),.33,.68,-.095,.063))
    # An impact on the left shoe carries on from the ding in the
    # supporting plate. Its mate still has the original enamel.
    w=Wear('Nicked_shoe','Slider_shoe')
    edge=w.spot((-4.21,-3.51,5.27),(1.43,1.21,2.21))
    chip=w.mul(edge,w.map(w.grain(1572),.215,.677,0,1.41))
    w.tint(w.map(chip,.174,.587,0,.838),'#958466')

def polished_guides():
    """Thin bands visible at grazing incidence. A dry brown front at each
    reversal, a polished run, and a couple of score lines in the return rod.
    """
    for k in ('Track','Rear_track','Rod_finish'):
        w=Wear(k,'Nickel' if k=='Rod_finish' else None)
        # Rod axes along local Z. The oil is drawn along the direction of
        # travel. Separate fine scoring from the wider grease smears.
        direction=(1,1,.028)
        line=w.grain(1512,3,direction)
        shine=w.grain(721,3,(1,1,.039))
        drag=w.map(line,.54,.74,0,.68)
        w.tint(w.mul(drag,w.add(.16,shine)),'#645334')
        w.rough(w.map(shine,.28,.71,.061,-.053))
        w.bump(line,.019,.395)
        if k=='Rod_finish':
            border=w.op('ABSOLUTE',w.sub(w.z,.042))
            collars=w.map(w.op('ABSOLUTE',w.sub(border,.023)),.002,.009,.78,0)
            w.tint(w.mul(collars,shine),'#595036')
            w.tint(.11,'#9F997F')
        else:
            # The films end together but have dried differently. The
            # rear rail shows an older tide, broken by longitudinal cuts.
            rear=k=='Rear_track'
            ridge=w.add(w.z,w.mul(w.sub(w.grain(373 if rear else 507),.52),
                                    .00439 if rear else .00237))
            ends=w.peak(w.map(ridge,.031,.041,.79,0),w.map(ridge,.162,.17,0,.82))
            slick=w.mul(ends,w.map(shine,.35,.74,.49,1.11))
            w.tint(slick,'#705435' if rear else '#5C4426')
            w.rough(w.mul(slick,-.037 if rear else -.091))
            tide=w.op('ABSOLUTE',w.sub(ridge,.03701 if rear else .03912))
            veil=w.map(tide,.00051 if rear else .00091,.00311 if rear else .00273,1,0)
            amount=w.map(w.grain(755 if rear else 519),.26,.61,.136,.716 if rear else 1.01)
            w.tint(w.mul(veil,amount),'#54331D' if rear else '#3B2D18')
            if rear:
                clear=w.map(w.grain(447,3,(1,1,.11)),.27,.54,.86,0)
                w.tint(w.mul(veil,clear),'#A99772')
    w=Wear('Grease','Oil')
    w.p.inputs['Coat Weight'].default_value=.407
    w.p.inputs['Coat Roughness'].default_value=.14
    w.p.inputs['Metallic'].default_value=.392
    w.tint(w.map(w.grain(502),.24,.687,.61,1),'#322612')
    w.rough(w.map(w.grain(655),.2,.73,-.096,.17))
    w=Wear('Slipper_top','Dural')
    rub=w.photo('acg_metal009',.16,(.21,.43,.69))
    shield=w.map(w.op('ABSOLUTE',w.x),.026,.036,.54,0)
    radius=w.norm(w.offset((.001,-.019,0),(1,1,0)))
    oily=w.map(w.op('ABSOLUTE',w.sub(radius,.032)),.002,.008,.26,0)
    w.tint(w.mul(shield,w.map(rub,.27,.54,.11,.89)),'#6A5C44')
    w.tint(w.mul(w.add(.18,rub),oily),'#6E4723')
    # Old grease around the set screws.
    holes=w.norm(w.offset((.03081,-.018,0),(1,1,0)))
    opp=w.norm(w.offset((-.03081,-.018,0),(1,1,0)))
    tint=w.peak(w.map(holes,.0035,.008,.8,0),w.map(opp,.0036,.009,.92,0))
    w.tint(w.mul(tint,w.add(.26,rub)),'#513B2B')
    w.rough(w.map(rub,.24,.74,-.078,.104))
    w.rough(w.mul(tint,-.16))
    # Two dents from a steel tool on the forward chamfer of the slide.
    # Break the straight specular at their edges without widening the plate.
    edge=w.peak(w.spot((-27.75,-51.69,2.69),(3.11,.88,1.24)),
                w.spot((-24.54,-51.75,2.67),(1.23,.73,1.14)))
    edge=w.peak(edge,w.spot((23.08,-51.77,2.57),(1.72,1.59,1.03)))
    tool=w.grain(1275)
    cuts=w.map(w.mul(edge,w.add(.45,tool)),.19,.54,0,1)
    w.tint(w.mul(cuts,w.map(tool,.25,.76,.81,.045)),'#543E26')
    w.rough(w.mul(cuts,-.136))
    w.bump(w.sub(rub,w.mul(cuts,2.19)),.083,.379)
    w=Wear('Fork_face','Tool')
    grind=w.grain(811,3,(.13,1,1))
    rings=w.norm(w.offset((-.00727,-.00572,0),(1,1,0)))
    right=w.norm(w.offset((.00727,-.00572,0),(1,1,0)))
    shadow=w.peak(w.map(rings,.0032,.0076,.94,0),w.map(right,.0032,.0059,.76,0))
    w.tint(w.mul(shadow,w.add(grind,.285)),'#493D32')
    w.tint(w.map(grind,.25,.74,.03,.29),'#988977')
    w.rough(w.map(grind,.21,.74,-.094,.175))
    w.bump(grind,.021,.44)
    w=Wear('Bed_stop','Green')
    pat=w.photo('acg_paintedmetal004',.15,(.41,.75,.82))
    near=w.peak(w.map(w.op('ABSOLUTE',w.x),.0058,.0079,0,1),
                w.map(w.z,.049,.0515,0,1))
    plate=w.map(w.add(w.mul(w.grain(482),.79),w.mul(pat,.61)),.565,.761,0,.85)
    w.tint(w.mul(near,plate),'#AA9C81')
    w.rough(w.map(pat,.155,.573,-.088,.118))
    w.tint(w.mul(w.spot((0,-14,51),(9,12,5)),.66),'#66533B')

def wiper_tracks(car):
    # Scoring in the steel itself. The patches are under the oil meniscus.
    x,y,z=S
    for j,(k,t0,t1,a,thickness) in enumerate((
             (-14,48,163,.26,.298),(-14,52,152,.36,.148),
             (-14,69,158,-.21,.279),(56,42,163,.46,.21),(56,40,139,.38,.38))):
        normal=V((0,-cos(a),sin(a)))
        origin=V((0,y+k,z-79))+normal*(SHAFT_R+.027)
        fine_scar('Scored',origin+V(X)*t0,origin+V(X)*t1,normal,thickness,
                  'Iron' if j in (0,3) else 'Woodruff',seed=j+79)
    # Most of the bead is carried round with the bronze bush. Its head
    # follows the wiper and merges into the thicker film at reversal.
    for k in (-14,56):
        for s in (-1,1):
            profile=[(-.34,5.43),(-.06,5.86),(.28,5.59),(.68,5.46),
                     (1.28,5.34),(1.96,5.27),(2.23,5.25),(2.13,5.249),(-.21,5.249)]
            if s==1:
                # The eastern stop is very close to the wiper. Only a lip
                # of oil forms here, below the chamfer of the oil seal.
                profile=[(p*.285 if p>0 else p,r) for p,r in profile]
            turn('Bushing_grease',(s*33.59,k,-79),(s,0,0),profile,'Grease',32,car,True)
    # A dry strip crossing the end of the fork. The red paint belongs
    # to the plate and is stationary with respect to the two screw heads.
    for j,(a,b,w) in enumerate([((-32,-25,-61.96),(-23,-22,-61.96),.62),
                       ((-33,-23.9,-61.96),(-29,-23,-61.96),.3),
                       ((-11.84,-47.9,-60.06),(-8,-45,-60.06),.31)]):
        fine_scar('Tool_scrape',a,b,Z,w,'Woodruff' if not j else 'Zinc',car,17+j)
    # The edge of a slipped tool is almost level with the moving plate.
    # It continues from the top down onto the vertical face.
    for j,(x,z,dx,dz,m) in enumerate(((-28.03,-62.83,-2.47,-2.61,'Woodruff'),
                  (-27.75,-62.91,-1.54,-1.97,'Iron'),(23.1,-63.03,3.31,-1.74,'Zinc'))):
        fine_scar('Slide_ding',(x,-31.041,z),(x+dx,-31.038,z+dz),
                  P,.318 if j==0 else .179,m,car,83+j)
    for j,(x,z,w) in enumerate(((-24.24,-71.11,.365),(-23.67,-71.18,.207))):
        fine_scar('Knock',(x-1.24,-32.446,z+1.07),(x-3,-32.444,z+2.57),
                  P,w,'Zinc' if j==0 else 'Undercoat',car,89+j)
    # Bearing oil collects where the roller rests at each end of the travel.
    for d in (-1,1):
        path=[(d*7.53,-59.16,z) for z in (-123,-99,-80,-76)]
        path.extend([(d*6.95,-59.21,-73),(d*6.14,-59.15,-71.56),
                     (d*3.33,-59.07,-69.16),(d*.17,-59.047,-68.41)])
        line('Bow',path,.203,'Grease',6,3,car)
        for j,z in enumerate((-79,-84.26,-111.4)):
            fine_scar('Flushed',(d*7.64,-59.286,z),
                  (d*7.79,-59.283,z-3.25-j*3.62),P,.29,'Brass',car,27+j)
    line('Fork_stroke',[(-8,-46.05,-61.06),(-6.16,-45.23,-60.64),
                        (-4.36,-44.45,-60.13),(-3.18,-44.1,-60.067)],.329,'Crimp',7,2,car)

def cam_details(cam):
    """Face-drilled wheel. Main balance mass is opposite the roller.
    One index in the upper quadrant lets the eye read a partial rotation."""
    for j,a in enumerate((.61,.904,1.18)):
        r=2.61 if j==0 else 2
        p=V((28*cos(a),-5.98,28*sin(a)))
        turn('Oil_way',p,P,[(0,r),(.166,r-.12),(.23,r-.34),(.08,r-.58),
               (.0,r-.62)],'Iron' if j!=2 else 'Woodruff',28,cam,True)
        cyl('Well',p,P,r-.501,.096,'Shadow',26,.05,cam)
    # Machined face of the eccentric carries dark witness arcs, and a
    # scribed line paired with a worn-out timing dash on the turned rim.
    for j,(a,b,r,d) in enumerate(((.41,2.68,23.27,.153),(-.61,1.14,23.71,.09),
                                  (.732,1.51,32.87,.15))):
        points=[(r*cos(t),-5.971,r*sin(t)) for t in (a+(b-a)*k/44 for k in range(45))]
        line('Timing_scribe',points,d,'Gunmetal' if j!=2 else 'Woodruff',5,1,cam)
    for j,(z,w) in enumerate(((6.1,.52),(7.1,.21))):
        fine_scar('Timing_index',(11.13,-7.65,34.28+(z-6.84)*.23),(12.02,-7.651,34.81+(z-6.84)*.23),
                  P,w,'Ochre',cam,97+j)
    # Bronze oil seat and a small dash of locking paint on the pin.
    ring('Bearing_shoulder',(0,-24.45,CRANK_R),P,5.47,4.95,.445,'Grease',44,.17,cam)
    line('Axle_mark',[(1.87,-26.985,CRANK_R+.68),(2.86,-26.73,CRANK_R+.97),
              (3.59,-25.85,CRANK_R+.97),(4.26,-25.42,CRANK_R+1.29),
              (4.88,-24.807,CRANK_R+1.48)],.359,'Crimp',8,3,cam)


def oil_lips():
    # The two wipers leave a narrow meniscus of grease near the working
    # ends of each rail. The shaft passes through both wipers.
    x,y,z=S
    for n,yy in enumerate((y-14,y+56)):
        for a,s in ((50.57,-1),(176.73,1)):
            rr=SHAFT_R
            prof=[(-.10,rr-.075),(.05,rr+.051),(.31,rr+.149),(.93,rr+.113),
                  (1.43,rr+.052),(2.17,rr-.024)]
            if n:
                prof=[(u*.782,rr+(v-rr)*.64) for u,v in prof]
            ring_obj=turn('Oil_line',(a,yy,z-79),(s,0,0),prof,'Track_oil',48,hollow=True)
            for v in ring_obj.data.vertices:
                theta=atan2(v.co.y,v.co.x)
                lobe=theta+n*1.2+s*.9
                w=.88+.33*sin(3*theta+n)+.23*cos(5*lobe)+.21*sin(lobe-.25)
                v.co.z=v.co.z*w*(.256 if s>0 else 1)+.00022*(sin(lobe)+cos(4*theta)+.37*sin(6*lobe))
                dr=.000041*(cos(2*lobe)+sin(theta+n*.75))
                v.co.x+=dr*cos(theta)
                v.co.y+=dr*sin(theta)
            ring_obj.data.update()

def fine_scar(name,p0,p1,normal,width,mat,parent=None,seed=0):
    # Ribbon of abraded surface. The cut is tapered and broken.
    rng=random.Random(SEED+seed)
    v=V(p1)-V(p0)
    u=v.cross(V(normal)).normalized()
    pts=[]; faces=[]
    for i in range(17):
        t=i/16
        w=width*(.14+rng.random()*.35)*max(.08,sin(pi*t))**.45
        p=v*t-V(normal)*(.09 if i in (0,16) else 0)+u*(width*(.27*sin(pi*t*1.9)+rng.uniform(-.15,.15)))
        pts.extend([p-u*w,p+u*w])
        a=2*i
        if i:faces.append((a-2,a-1,a+1,a))
    # Sink the edges back into the casting. Keep the polygonal scuffs
    # separate from the green enamel so they catch quite different light.
    layers=len(pts)
    pts.extend([v-.104*V(normal) for v in pts])
    faces.extend([tuple(j+layers for j in f[::-1]) for f in faces])
    for a in range(0,layers-2,2):
        faces.extend([(a,a+2,a+layers+2,a+layers),(a+1,a+layers+1,a+layers+3,a+3)])
    faces.extend([(0,layers,layers+1,1),(layers-1,2*layers-1,2*layers-2,layers-2)])
    return mesh(name,p0,pts,faces,mat,parent)

def tool_slips(frame):
    # Mate the scratches to the actual head and the direction of the tool.
    for i,(p,q,r,mat) in enumerate([
        ((-40.6,-1.839,43.1),(-35.2,-1.839,40.47),.41,'Zinc'),
        ((-38.51,-1.838,42.54),(-32.6,-1.838,39.63),.21,'Woodruff'),
        ((-39.65,-1.841,45.18),(-37.51,-1.841,44.3),.36,'Dural'),
        ((49.82,-1.836,42.69),(51.57,-1.836,48.03),.45,'Woodruff'),
        ((-50.8,-1.841,-39.41),(-51.18,-1.841,-42.4),.32,'Zinc'),
        ((-38.88,-1.833,-44.72),(-36.19,-1.833,-45.03),.37,'Woodruff')]):
        fine_scar('Nick',p,q,P,r,mat,frame,71+i)
    for i,(u,v,d) in enumerate(((2.8,-34.7,1),(2.4,22,1),(3.9,-19.8,.59),(2.6,-31.5,.79))):
        fine_scar('Rub',(57.792,u,v),(57.792,u+5*d,v+4.68*d),X,
                  .19 if i else .36,'Zinc',frame,i+2)

# --- Construction primitives. Local millimetres, unit object scale --------

def obj(name,pos=(0,0,0),parent=None,me=None):
    ob=bpy.data.objects.new(PREFIX+name,me)
    C.objects.link(ob)
    ob.parent=parent if parent else ROOT
    ob.location=V(pos)*.001
    if me is None: ob.empty_display_size=.015
    return ob

def mesh(name,pos,verts,faces,mat,parent=None,bevel=0,smooth=False):
    me=bpy.data.meshes.new(PREFIX+name)
    me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in verts],[],faces)
    me.materials.append(M[mat])
    me.update()
    o=obj(name,pos,parent,me)
    if bevel: craft.bevel(o,bevel*.001,3 if bevel>1 else 2)
    elif smooth: me.polygons.foreach_set('use_smooth',[True]*len(faces))
    return o

def box(name,pos,d,mat,b=1,parent=None):
    tag=('block',name,tuple(d),mat,b)
    if tag in BITS:
        o=obj(name,pos,parent,BITS[tag])
        if b: craft.bevel(o,b*.001,3 if b>1 else 2)
        return o
    v=[(x*d[0]/2,y*d[1]/2,z*d[2]/2) for z in (-1,1)
       for x,y in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    o=mesh(name,pos,v,f,mat,parent,b)
    BITS[tag]=o.data
    return o

def slab(name,x0,x1,y0,y1,z0,z1,mat,b=1,parent=None):
    return box(name,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),
               (x1-x0,y1-y0,z1-z0),mat,b,parent)

def plate(name,pos,shape,depth,mat,b=.5,parent=None,holes=()):
    """Contours in XZ, front at -depth/2, outer CCW. True apertures."""
    paths=[shape]+[loop[::-1] for loop in holes]
    rings=[[V((x,z,0)) for x,z in path] for path in paths]
    tri=tessellate_polygon(rings)
    verts=[(x,y,z) for y in (-depth/2,depth/2) for path in paths for x,z in path]
    m=len(verts)//2
    faces=list(tri)+[tuple(i+m for i in reversed(t)) for t in tri]
    start=0
    for path in paths:
        for j in range(len(path)):
            a=start+j; d=start+(j+1)%len(path)
            faces.append((a,a+m,d+m,d))
        start+=len(path)
    return mesh(name,pos,verts,faces,mat,parent,b)

def rounded(w,h,r,n=6):
    return [(i*(w/2-r)+r*cos((k+j/n)*pi/2),s*(h/2-r)+r*sin((k+j/n)*pi/2))
            for k,(i,s) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for j in range(n+1)]
def circle(r,n=80): return [(r*cos(tau*j/n),r*sin(tau*j/n)) for j in range(n)]

def pose(o,axis,roll=0):
    q=V(Z).rotation_difference(V(axis).normalized())
    if roll:q=q@Quaternion(Z,roll)
    o.rotation_euler=q.to_euler()
    return o

def turn(name,pos,axis,profile,mat,n=36,parent=None,hollow=False,angle=0):
    """Lathe a list of (station, radius) pairs. Follow OD toward +axis,
    return on ID. Face rings and turned sides have separate normals."""
    # Only as-turned stock shares geometry. Each upset flange and grease
    # bead will have its own vertices shaped after turning.
    tag=('lathe',name,tuple(profile),mat,n,hollow)
    stock=name not in ('Oil_line','Clamping_band')
    if stock and tag in BITS:
        return pose(obj(name,pos,parent,BITS[tag]),axis,angle)
    v=[(r*cos(tau*i/n),r*sin(tau*i/n),z) for z,r in profile for i in range(n)]
    q=len(profile)
    faces=[]; smooth=[]
    for j in range(q if hollow else q-1):
        s=(j+1)%q
        a,b=j*n,s*n
        axial=abs(profile[s][0]-profile[j][0])>.00001
        for i in range(n):
            k=(i+1)%n
            faces.append((a+i,a+k,b+k,b+i))
            smooth.append(axial and n>=12)
    if not hollow:
        faces.extend([tuple(reversed(range(n))),tuple(range(n*(q-1),n*q))])
        smooth.extend((False,False))
    o=mesh(name,pos,v,faces,mat,parent)
    o.data.polygons.foreach_set('use_smooth',smooth)
    if n>=12 and len(profile)>2:
        o.data.set_sharp_from_angle(angle=radians(38))
    if stock:BITS[tag]=o.data
    return pose(o,axis,angle)

def cyl(name,pos,axis,r,length,mat,n=32,b=.35,parent=None):
    """Start at pos, extrude along axis."""
    w=min(b,.45*length,.33*r)
    prof=[(0,r-w),(w,r),(length-w,r),(length,r-w)] if w else [(0,r),(length,r)]
    return turn(name,pos,axis,prof,mat,n,parent)

def rod(name,start,end,r,mat,n=20,b=.35,parent=None):
    axis=V(end)-V(start)
    return cyl(name,start,axis,r,axis.length,mat,n,b,parent)

def ring(name,pos,axis,r,ri,d,mat,n=48,b=.3,parent=None):
    w=min(b,.45*d,(r-ri)*.45)
    path=[(0,r-w),(w,r),(d-w,r),(d,r-w),(d,ri+w),(d-w,ri),(0,ri)] if w else [(0,r),(d,r),(d,ri),(0,ri)]
    return turn(name,pos,axis,path,mat,n,parent,True)

def line(name,path,r,mat,n=10,res=6,parent=None):
    """Interpolating cord with transported section. res=1 for straight edges."""
    pts=[V(p) for p in path]
    curve=[]
    for k,(b,c) in enumerate(zip(pts,pts[1:])):
        a=pts[k-1] if k>0 else 2*b-c
        d=pts[k+2] if k+2<len(pts) else 2*c-b
        u=(c-a).normalized()*min((c-b).length,1.8*(b-a).length)
        v=(d-b).normalized()*min((c-b).length,1.8*(d-c).length)
        for i in range(res):
            t=i/res
            curve.append(b+(c-b)*(t*t*(3-2*t))+t*(1-t)*((1-t)*u-t*v))
    curve.append(pts[-1])
    verts=[]; faces=[]
    for k,p in enumerate(curve):
        tangent=(curve[min(k+1,len(curve)-1)]-curve[max(0,k-1)]).normalized()
        if k==0: x=tangent.orthogonal().normalized()
        else:x=prev.rotation_difference(tangent) @ x
        y=tangent.cross(x)
        verts.extend([p-pts[0]+r*(x*cos(tau*i/n)+y*sin(tau*i/n)) for i in range(n)])
        if k:
            for i in range(n):
                a=(k-1)*n+i; b=(k-1)*n+(i+1)%n
                faces.append((a,b,b+n,a+n))
        prev=tangent
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    o=mesh(name,pts[0],verts,faces,mat,parent,smooth=True)
    for p in o.data.polygons[-2:]: p.use_smooth=False
    return o

def bolt(name,pos,r=4,axis=P,mat='Nickel',parent=None):
    o=turn(name,pos,axis,[(-.3,r*1.28),(.5,r*1.34),(.68,r*1.28),(.68,r),
                          (1,r),(1+r*.86,r), (1+r,r*.83)],mat,6,parent,angle=randoms.random()*tau)
    return o

def screw(name,pos,r=4,axis=P,parent=None,mat='Tool',recess=False):
    """Counterbored six-point socket or a cheese head with a milled slot."""
    tag=('screw',r,mat,recess)
    if tag in BITS: return pose(obj(name,pos,parent,BITS[tag]),axis,randoms.random()*tau)
    v=[]; faces=[]; ids=[]; sm=[]
    def face(f,slot=0,smooth=False):
        faces.append(f); ids.append(slot); sm.append(smooth)
    def span(a,b,n,m=0,s=False):
        for i in range(n):
            j=(i+1)%n; face((a+i,a+j,b+j,b+i),m,s)
    def loop(z,rad,n=24):
        a=len(v)
        v.extend([(r*x,r*y,z*r) for x,y in circle(rad,n)])
        return a
    n=24
    # Seating washer
    w=loop(-.10,1.33)
    w1=loop(.068,1.33);w2=loop(.11,1.292)
    w3=loop(.135,1.23);w4=loop(.135,1.06);w5=loop(.088,1.01)
    span(w,w1,n,1,True);span(w1,w2,n,1);span(w2,w3,n,1)
    span(w3,w4,n,1);span(w4,w5,n,2)
    face(tuple(reversed(range(n))),1);face(tuple(range(w5,w5+n)),2)
    prev=loop(.068,.92)
    face(tuple(reversed(range(prev,prev+n))))
    for z,rad in [(.158,.964),(.189,1),(.43,1),(.515,.95),(.568,.83)]:
        a=loop(z,rad);span(prev,a,n,0,rad==1 and z==.43);prev=a
    if recess:
        a=len(v)
        corners=circle(.49,6)
        for i in range(n):
            t=(i%4)/4
            p=V(corners[i//4]).lerp(V(corners[(i//4+1)%6]),t)
            v.append((r*p.x,r*p.y,r*.568))
        span(prev,a,n)
        b=len(v)
        v.extend([(x*.912,y*.912,r*.52) for x,y,z in v[a:b]])
        c=len(v)
        v.extend([(x*.91,y*.91,r*.224) for x,y,z in v[a:b]])
        span(a,b,n);span(b,c,n,2);face(tuple(range(c,c+n)),2)
    else:
        face(tuple(range(prev,prev+n)),2)
        for side in (0,pi):
            start=len(v); m=13
            for z,rad in [(.534,.834),(.65,.77),(.704,.61)]:
                u=asin((.174 if z>.7 else .145)/rad)
                for i in range(m):
                    t=side+u+(pi-2*u)*i/(m-1)
                    v.append((r*rad*cos(t),r*rad*sin(t),r*z))
            face(tuple(reversed(range(start,start+m))),2)
            span(start,start+m,m);span(start+m,start+2*m,m)
            face(tuple(range(start+2*m,start+3*m)))
    o=mesh(name,pos,v,faces,mat,parent)
    o.data.materials.append(M['Iron' if recess else 'Zinc']);o.data.materials.append(M['Shadow'])
    o.data.polygons.foreach_set('material_index',ids)
    o.data.polygons.foreach_set('use_smooth',sm)
    BITS[tag]=o.data
    return pose(o,axis,randoms.random()*tau)

# --- Bolted cabinet, instrument bays and guard -----------------------------

def feet():
    for x,s in ((L+76,-1),(R-76,1)):
        for t in base.TRACKS[1:3]:
            y=t*1000
            box('Sole',(x,y,GROUND+5),(149,84,10),'Iron',1.8)
            box('Angle',(x+26*s,y,GROUND+28),(10,82,51),'Dural',1)
            box('Snubber',(x+51.5*s,y,GROUND+27),(47,61,36),'Seal',3)
            for yy in (y-32,y+32):
                plate('Knee',(x,yy,GROUND+10),[(s*21,0),(s*21,41),(-s*26,0)][::s],5,'Zinc',1)
            bolt('Rail_clamp',(x-52*s,y,GROUND+9.9),8,Z)
            cyl('Shoe_bolt',(x+51.5*s,y,GROUND+10),Z,7.31,36,'Tool',12,.8)
            box('Landing',(x-8*s,y,GROUND+44),(69,87,9),'Zinc',1.1)

def chassis():
    feet()
    slab('Footing',L+8,R-8,F+26,B-16,GROUND+43,TB-12,'rack',3)
    slab('Shelf',L,R,F+1,B,TB-15,TB-.6,'Dural',1.7)
    slab('Lower_face',L+20,R-20,F,F+31,GROUND+42,TB-17,'Ivory',1.15)
    slab('Cassette_stop',L+15,R-15,143,B-14,TB-2,TT+3,'Shadow',1)
    for a,b in ((L+6,TL-.8),(TR+.8,R-6)):
        slab('Column',a,b,F+4,146,TB-.5,TT+1,'rack',2.2)
        slab('Cheek',a+.7,b-.7,F,F+12,TB+.4,TT-.1,'rack',1)
    slab('Worktop',L+6,R-6,F+6,B,TT+.4,PB-.4,'rack',2)
    slab('Panel_joint',L+22,R-22,F+1.5,F+12,TT+.3,4,'Seal',1.5)
    slab('Operator_panel',L+24,R-24,F,F+8,TT+1.3,1.1,'Panel_finish',1.22)
    slab('Apron',L,R,F,F+22,3,PB-1,'Dural',1.7)
    slab('Table',L+20,PL-.9,F+10,B-2,PB-1,GB,'Gunmetal',.65)
    slab('Instruments_back',L+7,R-7,B-49,B,PB,PT+6,'rack',2.4)
    for a,b in ((L+6,GL-.2),(PR+.6,R-6)):
        slab('Case_return',a,b,F+8,B,PB,PT,'rack',1.8)
    for x in (L+10,R-10):
        box('Corner_extrusion',(x,F+9,(T+GROUND+25)/2),(20,19,T-GROUND-25),'Dural',3.2)
        box('Return_bead',(x,F-.62,(GROUND+T+25)/2),(12,2.7,T-GROUND-31),'alloy',1.3)
        box('Aft_rail',(x,B-10,(T+GROUND+27)/2),(20,20,T-GROUND-27),'Zinc',2.5)
    slab('Lintel',L,R,F+2,B,PT+1,T,'rack',3.6)
    slab('Header',L+7,R-7,F-1,F+8,PT+1,T-2,'Dural',2.3)
    # Service joints on the leading and trailing sides.
    for x,s in ((L+5,-1),(R-5,1)):
        for z0,z1 in ((GROUND+27,TB-17),(TB,TT-1),(TT+2,PB-3),(PB+3,PT-4)):
            slab('Side_panel',x-1,x+1,F+22,B-24,z0,z1,'rack',.6)
            for y in (F+44,B-52):
                for z in (z0+14,z1-14): screw('Side_fastener',(x+s,y,z),3.25,(s,0,0))
    handles()
    panel_screws()
    access_face()
    side_seams()

def side_seams():
    # Aft cheek seen at a grazing angle during the first move. Small
    # demountable test cover. The instruments on the front remain PANEL's.
    w=Wear('Service','rack')
    tooth=w.photo('acg_metal009',.524,(.22,.81,.16))
    w.tint(w.map(tooth,.22,.79,.06,.29),'#837E71')
    w.rough(w.map(tooth,.22,.64,-.094,.092))
    joint=w.map(w.op('ABSOLUTE',w.x),.151,.169,0,.21)
    w.tint(joint,'#625649')
    for x,d in ((R-6.2,1),(L+6.2,-1)):
        # Backing batten closes the gap between skin and extrusion.
        slab('Batten',x-3.1,x+3.1,F+14,F+27,GROUND+31,T-2.4,'Zinc',1.1)
        box('Upright_lip',(x+d*2.9,F+23,34),(1.84,6,1397),'Dural',.8)
        for z in (218,488):
            screw('Rivet',(x+d*2.16,F+43,z),3.34,(d,0,0),mat='Dural')
        slab('Rear_batten',x-2.9,x+2.9,B-27,B-14,GROUND+31,T-3,'Zinc',1)
    blank=plate('Flange_packing',(R-4,-89,351),rounded(341,412,13),1.24,'Seal',.49)
    blank.rotation_euler.z=pi/2
    cover=plate('Inspection_cover',(R-3.49,-89,351),rounded(338,409,10),1.75,'Service',.62)
    cover.rotation_euler.z=pi/2
    for z in (159,329,542):
        for y in (-243,62):
            screw('Cover_socket',(R-2.68,y,z),4.3,X,mat='Zinc' if y<0 else 'Tool',recess=True)
    # Slightly cleaner edge under the two formed returns.
    for z in (147,555):
        box('Pressed_edge',(R-3.2,-89,z),(1.83,311,2.27),'rack',.88)

def handles():
    for x in (L+31,R-31):
        path=[(x,F+1,-219),(x,-380,-219),(x,-396,-214),(x,-401,-201),
              (x,-401,-137),(x,-401,-63),(x,-396,-51),(x,-382,-46),(x,F+1,-46)]
        line('Pull',path,7.8,'Pull_finish',24,5)
        for z in (-219,-46):
            cyl('Ferrule',(x,F,z),P,10.2,6,'Zinc',24,.7)
            cyl('Ferrule',(x,F-5.5,z),P,9,4,'Nickel',24,.55)

def panel_screws():
    positions=[]
    for x in (L+64,R-63):
        positions.extend((x,F,z) for z in (-233,-157,-88,-18,-648,-592,-412,-507,-282))
    for x in (-319,-226,-56,81,342):positions.append((x,F-1,721))
    for x in (-402,-282,-100,50,200,398): positions.append((x,F,13))
    for x in (-329,-208,-133,-67,29):positions.append((x,F,-16))
    for x in LOWER_FIXINGS: positions.append((x,F,-237))
    for x in (-377,-132,96,378):positions.append((x,F+1,TB-8))
    for x in (-204,293):positions.append((x,F,-665))
    assert len(positions)==PANEL_SCREWS
    for i,p in enumerate(positions):
        # The socket on the lower row is a later repair. A slightly
        # broader washer covers the old countersink.
        if p[0]==-130 and p[2]==-237:
            ring('Operator_panel_Shakeproof',p,P,6.24,3.31,.784,'Iron',28,.231)
            screw('Panel_fastener',(p[0],p[1]-.59,p[2]),4.02,P,mat='Zinc',recess=True)
            continue
        new=i in REPLACEMENTS
        screw_ob=screw('Panel_fastener',p,3.9 if new else 3.48,mat='Brass' if new else 'Tool')
        if p[0]==-188 and p[2]==-237:
            # The lower pair falls into the tape shot with shallow focus.
            pose(screw_ob,(.019,-1,.021),.325)

def wipe_film(w,dist,tracks,wipe):
    """A single cloth stroke, partly dried at the edges. Small changes
    in wrist angle and pressure should break up the concentric marks."""
    swing=w.grain(9,3,(1,.01,1))
    mid=w.grain(55,3,(1,.1,1))
    tiny=w.grain(724,2,(1,.1,1))
    wobble=w.add(w.mul(w.sub(swing,.5),.0074),w.mul(w.sub(mid,.5),.00125))
    radius=w.add(dist,wobble)
    w.link(radius,tracks.inputs['W'])
    # Variable width, low in the cleaned centre and a few individual
    # strands of residue near the path of greatest pressure.
    pressure=w.map(w.add(swing,w.mul(mid,.95)),.604,1.428,.24,1.49)
    sheen=w.mul(w.mul(tracks.outputs[0],pressure),wipe)
    scratches=0
    for r,gain,b in ((.4468,.44,.00042),(.4495,.67,.00077),(.4541,.41,.00038),(.5021,.55,.0006)):
        shift=w.mul(w.sub(swing,.5),r-.45 if r<.49 else .004)
        delta=w.op('ABSOLUTE',w.sub(w.add(radius,shift),r))
        scratches=w.peak(w.map(delta,b*.07,b,gain,0),scratches)
    glaze=w.mul(scratches,w.map(w.add(tiny,mid),.92,1.51,0,1))
    w.bump(w.add(w.mul(glaze,1.11),w.mul(tiny,.018)),.018,.23)
    return w.add(w.mul(sheen,.095),w.mul(glaze,.34))

def guard_wear(w,dist,edge,rub,prints):
    """Residue on the last part of the wipe, and two short arcs where
    the sprung retaining tab has been turned to release the screen."""
    # A wipe runs out against the bead. Most of the scatter is in the
    # patches the cloth missed. Scale the streaks to the width of a hand.
    film=w.photo('acg_surfaceimperfections003',.198,(.311,.59,.24),(0,.25,0))
    rim=w.map(w.x,.239,.301,0,1)
    reach=w.add(dist,w.mul(w.sub(rub,.5),.009))
    fade=w.map(w.op('ABSOLUTE',w.sub(reach,.544)),.002,.028,1,0)
    band=w.mul(rim,fade)
    marks=0
    for r,b in ((.5332,.0012),(.5368,.0021),(.5384,.00051),(.5481,.00078)):
        marks=w.peak(marks,w.map(w.op('ABSOLUTE',w.sub(reach,r)),0,b,1,0))
    dry=w.mul(w.add(w.mul(marks,.71),.24),w.add(.115,w.mul(film,2.8)))
    lifted=w.mul(w.mul(band,dry),w.add(.42,prints))
    # The recess immediately under the tab takes a greasy thumb, but
    # the rest of the screen is almost clear over the moving optics.
    screw=(.001*((GR-GL)/2-.64),0,.001*(456-(GB+GT)*.5))
    radius=w.norm(w.offset(screw,(1,0,1)))
    arc=w.peak(w.map(w.op('ABSOLUTE',w.sub(radius,.01145)),.00011,.0006,.69,0),
               w.map(w.op('ABSOLUTE',w.sub(radius,.01243)),.00008,.0009,.48,0))
    arc=w.mul(arc,w.map(w.z,.088,.082,1,0))
    arc=w.mul(arc,w.map(rub,.27,.62,.34,1.15))
    press=w.spot((286,-1.8,79),(22,9,32))
    grip=w.mul(press,w.add(w.mul(prints,1.16),w.mul(film,1.19)))
    grime=w.mul(edge,w.map(film,.03,.41,.015,.725))
    return w.add(w.add(lifted,grime),w.add(grip,arc))

def perspex_reflection(w,haze):
    # The reflections belong to the outside of the instrument. Both
    # faces of this 3.6 mm sheet see the same cabin, slightly displaced.
    # Keep the second image weak. Avoid a caustic path to the moving flat.
    t=w.t
    geom=t.nodes.new('ShaderNodeNewGeometry')
    dot=t.nodes.new('ShaderNodeVectorMath')
    dot.operation='DOT_PRODUCT'
    w.link(geom.outputs['Incoming'],dot.inputs[0])
    w.link(geom.outputs['Normal'],dot.inputs[1])
    angle=w.sub(1,w.op('ABSOLUTE',dot.outputs['Value']))
    reflected=w.add(w.map(haze,0,.86,.0028,.007),w.mul(w.op('POWER',angle,5),.052))
    gloss=t.nodes.new('ShaderNodeBsdfAnisotropic')
    gloss.inputs['Color'].default_value=(.91,.952,.98,1)
    w.link(w.map(haze,0,.77,.198,.303),gloss.inputs['Roughness'])
    w.link(w.get('Normal'),gloss.inputs['Normal'])
    mix=t.nodes.new('ShaderNodeMixShader')
    w.link(reflected,mix.inputs[0])
    w.link(w.p.outputs[0],mix.inputs[1])
    w.link(gloss.outputs[0],mix.inputs[2])
    w.link(mix.outputs[0],t.nodes['Material Output'].inputs[0])

def acrylic():
    """A nearly colourless wipe over the carriage, greasy translucent edges.
    Thin transmission prevents caustic losses through the screen."""
    m=base._mat(PREFIX+'Perspex','#ACBFC7',.195,.213)
    t=m.node_tree
    p=t.nodes['Principled BSDF']
    link=t.links.new
    def number(op,a,b=None): return craft._math(t,op,a,b)
    def remap(a,x,y,u,v):
        n=t.nodes.new('ShaderNodeMapRange')
        for sock,val in zip(('From Min','From Max','To Min','To Max'),(x,y,u,v)):
            n.inputs[sock].default_value=val
        link(a,n.inputs[0]);return n.outputs[0]
    coord=t.nodes.new('ShaderNodeTexCoord').outputs['Object']
    sep=t.nodes.new('ShaderNodeSeparateXYZ');link(coord,sep.inputs[0])
    x,z=sep.outputs[0],sep.outputs[2]
    edges=number('MINIMUM',number('SUBTRACT',(GR-GL)*.0005,number('ABSOLUTE',x)),
                             number('SUBTRACT',(GT-GB)*.0005,number('ABSOLUTE',z)))
    rub=craft._noise(t,33,5,seed=1.2).outputs['Fac']
    small=craft._noise(t,316,2).outputs['Fac']
    edge=remap(number('ADD',edges,number('MULTIPLY',rub,.045)),.018,.073,1,0)
    def distance(x,z):
        n=t.nodes.new('ShaderNodeVectorMath');n.operation='DISTANCE'
        link(coord,n.inputs[0]);n.inputs[1].default_value=(x,0,z)
        return n.outputs['Value']
    fog=number('MAXIMUM',remap(distance(-.185,.28),.017,.168,.9,0),
                           remap(distance(.268,-.261),.035,.139,.8,0))
    # Wipe arcs share a centre with the cleaner's elbow.
    dist=distance(-.113,-.341)
    wipe=remap(number('ABSOLUTE',number('SUBTRACT',dist,.474)),.013,.048,1,0)
    tracks=t.nodes.new('ShaderNodeTexNoise');tracks.noise_dimensions='1D'
    tracks.inputs['Scale'].default_value=1320;tracks.inputs['Detail'].default_value=2
    M['Perspex']=m
    w=Wear('Perspex')
    swipe=wipe_film(w,dist,tracks,wipe)
    prints=w.photo('acg_fingerprints009',.15,(.66,.43,.75),(0,0,0))
    residue=guard_wear(w,dist,edge,rub,prints)
    haze=w.add(swipe,w.mul(w.peak(w.mul(edge,.61),fog),rub))
    haze=w.add(haze,residue)
    # A dry pass over the section in front of the scale. The cloth runs
    # out in a crescent over the dewar, with a little powder caught between
    # the lip and the leaf on the other end. No film over the clear pupil.
    cold=w.map(x,.091,.205,1,0)
    cloudy=w.mul(cold,w.add(w.mul(swipe,.91),w.mul(fog,.129)))
    clean=w.mul(w.map(x,.274,.31,.319,0),w.map(x,.207,.248,0,1))
    clean=w.mul(clean,w.map(w.op('ABSOLUTE',z),.061,.127,1,0))
    haze=w.add(cloudy,w.mul(haze,w.sub(1,clean)))
    pepper=w.grain(1721,2)
    powder=w.mul(w.peak(edge,w.mul(wipe,.71)),w.map(pepper,.765,.861,0,.326))
    haze=w.add(haze,powder)
    a=w.add(.003,w.mul(haze,.343))
    rough=w.map(haze,.0,1.19,.116,.552)
    link(w.add(rough,w.mul(small,.048)),p.inputs['Roughness'])
    link(a,p.inputs['Alpha'])
    perspex_reflection(w,haze)

def keeper_finish():
    # On the pressed aluminium strip the die marks run lengthwise. Wear
    # follows the inside of the fold as the spring is swivelled upwards.
    w=Wear('Guard_trim','Dural')
    v=w.photo('acg_metal009',.128,(.31,.81,.64),(0,pi/2,0))
    dx=w.sub(w.x,-.00064)
    dz=w.sub(w.z,.086)
    radial=w.norm(w.offset((-.00064,0,.086),(1,0,1)))
    arc=w.map(w.op('ABSOLUTE',w.sub(radial,.00765)),.00034,.00127,.85,0)
    arc=w.mul(arc,w.map(dz,.004,.007,.03,1))
    arc=w.mul(arc,w.map(dx,.002,-.001,.21,1))
    brushed=w.map(v,.285,.65,.05,.34)
    hand=w.spot((.1,-1.8,83),(8,5,27))
    w.tint(brushed,'#625B49')
    w.tint(w.mul(hand,w.map(v,.22,.68,.125,.573)),'#554839')
    w.tint(w.mul(arc,w.add(.19,v)),'#C5BCA1')
    w.rough(w.sub(w.map(v,.18,.76,-.127,.147),w.mul(arc,.126)))
    w=Wear('Spring_steel','Iron')
    pressed=w.photo('acg_metal009',.077,(.65,.19,.84),(0,0,.413))
    edge=w.map(w.op('ABSOLUTE',w.y),.0056,.0061,0,.69)
    edge=w.peak(edge,w.map(w.x,-.0092,-.01065,0,.69))
    w.tint(w.mul(edge,w.add(.22,pressed)),'#BCB8A4')
    w.tint(w.map(pressed,.28,.61,0,.26),'#A7906C')
    w.rough(w.map(pressed,.26,.70,-.085,.152))

def guard_edging(x,s):
    # Two extrusions capture a fresh packing on the aft side. A dulled
    # interrupted line is left where the retainer has worked on the glass.
    height=GT-GB
    mid=(GT+GB)/2
    g='Seal' if s==1 else 'gasket'
    slab('Glazing_strip',x-5.5,x+5.6,GY+3.55,GY+7,GB-1,GT+1,g,.5)
    box('Jamb',(x,GY+13,mid),(12,14,height+6),'Gunmetal',.95)
    box('Glazing_bead',(x+.66*s,GY-.53,mid),(11.65,1.55,height+4),g,.72)
    box('Lip',(x,GY-2.62,mid),(10.84,3.62,height+6),'Guard_trim' if s==-1 else 'Dural',.81)
    for u in (-3.7,3.69):
        box('Die_line',(x+u,GY-4.426,mid),(.19,.108,height+4),'Zinc',.04)
    line('Rubber_return',[(x+s*6.35,GY-.3,GB+1),(x+s*6.6,GY-.34,166),
         (x+s*6.56,GY-.53,300),(x+s*6.44,GY-.3,427),(x+s*6.6,GY-.36,526),
         (x+s*6.55,GY-.35,GT-2)],.69,g,10,4)
    for z in (129,286,533,601):
        screw('Screen_set',(x,GY-4.36,z),2.79,P,mat='Zinc')
    if s==-1:
        # One spring tab shares the lamp reflection. No projection into
        # the adjacent panel recess. Paper shim with a ragged exposed end.
        z=456
        box('Insulating_pad',(x-7.2,GY-.616,z-.32),(3.6,1.36,14.85),'Lead',.34)
        points=[(-10.77,-1.53),(-8.14,-1.53),(-5.47,-4.58),(4.22,-4.58),
                (4.22,-5.74),(-5.97,-5.74),(-8.45,-2.73),(-10.77,-2.73)]
        spring=plate('Stop_leaf',(x,GY,z),points[::-1],12.29,'Spring_steel',.27)
        spring.rotation_euler=(-pi/2,.083,0)
        screw('Spring_fastener',(x-.64,GY-5.65,z),3.14,P,mat='Tool')
        for j,(a,b,c,d,width) in enumerate(((-1.8,7.1,-4.24,9.55,.39),
                  (-2.7,8.54,-3.79,10.13,.24),(-4.32,-11.45,-1.5,-6.89,.32))):
            fine_scar('Blade_slip',(x+a,GY-4.47,z+b),(x+c,GY-4.47,z+d),P,width,
                'Tool' if j!=1 else 'Iron',seed=134+j)
        torn=[(-3.5,-10.31),(-2.7,-9.91),(-.38,-9.6),(.94,-10.38),
              (2.74,-9.76),(2.49,8.86),(1.48,8.76),(.66,9.11),(-2.8,8.17)]
        shim=plate('Shim',(x-8.22,GY-1.376,z-.48),torn,.75,'Gum',.172)
        shim.rotation_euler.y=.184
        # Shear marks and two whiskers of old packing on the unsupported end.
        for i in range(2):
            line('Packing_thread',[(-2.83+i,-.27,-9.7),(-3.01+i,-.44,-10.28),
                 (-3.31+i,-.649,-11.38+i*.57)],.103,'Gum',5,2,shim)
        line('Seal_scar',[(x-6.64,GY-.915,z-31.8),(x-6.41,GY-1.37,z-24.1),
             (x-6.83,GY-1.52,z-15.04),(x-6.66,GY-.87,z-11.93)],.228,'Iron',6,2)
    for z,d in ((GB,1),(GT,-1)):
        a=103 if d<0 else 60
        # A clipped corner so the shear-cut gusset goes under the bead.
        q=[(4*s,3*d),((a-3)*s,3*d),((a-3)*s,7*d),(8*s,(a-1)*d),(4*s,(a-1)*d)][::s*d]
        plate('Gusset',(x,GY-2.1,z),q,4.35,'Dural',.68)
        for u,v in ((14,14),(a-23,12),(12,a-23)):
            screw('Corner_screw',(x+s*u,GY-4.18,z+d*v),3.4,mat='Zinc')
        line('Folded_edge',[(x+(a-4.4)*s,GY-4.21,z+6*d),(x+7.2*s,GY-4.21,z+(a-3.7)*d)],
             .51,'Tool',8,1)

def guard():
    acrylic()
    keeper_finish()
    slab('Window',GL,GR,GY,GY+3.6,GB,GT,'Perspex',1.15)
    for x,s in ((GL,1),(GR,-1)):
        guard_edging(x,s)
    for z in (GB,GT):
        box('Capping',((GL+GR)/2,GY+2.1,z),(GR-GL,9.1,10),'alloy',.86)
        box('Dust_strip',((GL+GR)/2,GY+6,z),(GR-GL,4,14),'Seal',1)
    # Narrow dull lower bed under the glass, with the track of the old seal.
    box('Seal_track',((GL+GR)/2,GY+.34,GB-5.5),(GR-GL,6,8),'Lead',.76)
    box('Threshold',((GL+GR)/2,GY+3,GB-9),(GR-GL+8,13,6),'Tool',.92)

# --- Cold bench, detector and optical train --------------------------------

def cryostat():
    x,y,z=D
    # Seamless warm neck, parallel spun sides, conical shoulder.
    turn('Helium',(x,y,z),Z,[(-198,82),(-194,92),(-187,97),(-176,99),
         (-138,99),(-132,97),(109,97),(117,98),(126,97),(136,92),
         (205,25),(211,21),(232,21),(233,19)],'Tank',128)
    collar_brass()
    dewar_joints()
    turn('Collar',(x,y,z+185),Z,[(0,45),(4,45.5),(7,42),(15,34),(18,30),(21,28)],'Brass',64)
    ring('Gold_ring',(x,y,z+207),Z,31,20,8,'Gilt',64,.9)
    cyl('Vent',(x,y,z+229),Z,18,42,'Zinc',36)
    slab('Seat',x-110,x+112,y-110,y+111,GB,GB+15,'Dural',2)
    for i in range(N_PILLARS):
        a=tau*(i+.5)/N_PILLARS
        u=x+92*cos(a);v=y+92*sin(a)
        cyl('Pedestal',(u,v,GB+14),Z,10.2,z-188-GB-14,'Tool')
        cyl('Foot_boss',(u,v,GB+14),Z,16,20,'Zinc')
        bolt('Bed_bolt',(x+138*cos(a),y+138*sin(a),GB+15),6,Z)
    box('Valve_body',(x-113,y+12,z-6),(45,107,157),'Brass',6)
    cyl('Regulator',(x-121,y-42,z+37),P,17,24,'Iron')
    bolt('Stop_cock',(x-121,y-64,z+37),12,P,'Woodruff')
    cold_block()
    transverse_can()

def collar_brass():
    """Spun brass collar, a shallow knock on front edge below the shoulder."""
    x,y,z=D
    t=turn('Clamping_band',(x,y,z+79),Z,
        [(-.8,97.15),(.45,101.2),(1.1,102.6),(2.6,103.3),(4.6,103.3),
         (5,102.72),(5.4,103.3),(11,103.3),(21,103.3),(36,103.3),
         (39,103.3),(40,103.3),(41.2,103.3),(42.7,103.18),
         (44.22,102.53),(45,101.12),(45,96.42)],'Jacket_brass',144)
    for vert in t.data.vertices:
        a=atan2(vert.co.y,vert.co.x)
        height=vert.co.z*1000
        loc=((a+1.63)*98+.52*(height-40))/11
        dent=max(0,1-loc*loc-((height-45)/12)**2)
        vert.co.x*=1-.036*dent**2
        vert.co.y*=1-.036*dent**2
        vert.co.z-=.0021*dent**2
    t.data.update()
    turn('Clamping_band',(x,y,z-165),Z,[(-.8,98),(1,102),(3,104),
         (55,104),(57,102),(58,97)],'Brass',12,angle=.13)
    for dz in (-165,-107,79,124):
        cyl('Solder',(x,y,z+dz-1.1),Z,99.7,2.35,'Braze',72)
    # Split clamp and opposed nuts. On its dark side the latch has a
    # phosphor bronze tongue and a straight-slot keeper, accessible by hand.
    clip=obj('Split',(x,y,z+101));clip.rotation_euler.z=-.68
    for u in (-7.6,7.6):
        box('Ear',(u,-106,0),(12.5,17.5,28),'Brass',2,clip)
    for level in (-7,7):
        cyl('Clamp_pin',(-21,-109,level),X,2.13,38,'Nickel',24,.3,clip)
        cyl('Nut',(-18,-109,level),X,4.95,4.3,'Dural',6,.63,clip)
        screw('Collar_lock',(13.63,-109,level),3.59,X,clip,'Woodruff')
    # Solder seams down the rear side of the cylinder.
    for a in (.5,2.78):
        xx=x+97*cos(a); yy=y+97*sin(a)
        cyl('Dewar_seam',(xx,yy,z-108),Z,1.8,190,'Braze',12,.25)

def dewar_joints():
    """A compression fitting on the shoulder, the small return line,
    and the rolled edges above the split clamp. The warm vertical streak
    between detector and steady must stay clear in the reflected view."""
    x,y,z=D
    # A rolled lap on the cone, and a narrower braze line on the neck.
    turn('Rolled_lap',(x,y,z+131),Z,[(0,94.47),(.63,96.23),(2.1,96.59),
       (3.37,96.37),(4.36,95.03),(4.98,92.97),(4.98,90),(0,90)],
       'Braze',96,hollow=True)
    ring('Neck_joint',(x,y,z+218.3),Z,21.83,20.36,2.5,'Braze',64,.54)
    # Shallow hex heads on the band. Leave the ends clear at the split.
    for j in range(12):
        a=-1.974+j*.479
        d=V((cos(a),sin(a),0))
        p=V(D)+d*103+V((0,0,101.6))
        cyl('Seat_washer',p,d,5.68,1.09,'Braze',16,.37)
        bolt('Band_stud',p+d*.91,3.9,d,'Woodruff' if j!=3 else 'Zinc')
    # Axis normal to the taper. Lift the vent line up the shoulder and
    # return to the nickel tube beneath the white tracker housing.
    a=V((-.53,-.848,0)).normalized()
    axis=(a+V(Z)*.97).normalized()
    origin=V(D)+V(Z)*165.19+a*62.22
    cyl('Tinned_seat',origin-axis*2,axis,13.84,4.26,'Braze',32,.76)
    cyl('Port_flange',origin+axis*1.76,axis,11.73,5.3,'Woodruff',32,.73)
    cyl('Port_stem',origin+axis*6.51,axis,7.48,14.61,'Gilt',28,.815)
    cyl('Nut',origin+axis*9.78,axis,10.19,8.84,'Dural',6,.88)
    cyl('Seat',origin+axis*20.54,axis,5.56,4,'Braze',24,.43)
    path=[origin+axis*23,origin+axis*37,(-310,-202,609),(-304,-198,628),
          (-285,-171,641),(-264,-147,644),(-256,-142,645)]
    line('Purge_line',path,3.06,'Copper',10,6)
    cyl('Tee',(-256,-125,638),Z,20.6,15,'Iron',36,.74)
    end=V(path[-1]); n=(V(path[-2])-end).normalized()
    cyl('Tee_nut',end,n,6.45,9.6,'Woodruff',6,.66)
    cyl('Tee_stem',end,n,4.44,13.6,'Zinc',18,.34)
    # A flat locking tab on the detector head and one folded edge.
    x,y,z=-256,-280,333
    shape=[(-9,-3.14),(9,-3.14),(9,3.16),(3.8,3.16),
           (1,5.31),(-1.1,5.31),(-3.4,3.41),(-9,3.41)]
    a=plate('Lock_tab',(x,y-.91,z+49.97),shape,1.44,'Woodruff',.41)
    a.rotation_euler.y=-.093
    for s in (-1,1):
        bolt('Tab_lock',(6.09*s,-.65,0),1.99,P,'Iron',a)
    box('Pressed_seam',(x+60.98,y+32.51,z-6.69),(1.58,3.28,138.81),'Gunmetal',.57)
    for h in (284,358):
        bolt('Service_cap',(x+60.96,y+32.55,h),3.58,X,'Zinc')
    # Compression relief with an uneven binding of waxed linen.
    axis=V((-.35,-.93,-.09)).normalized()
    p=V((-377,-226,435))
    for i in range(4):
        cyl('Serving',p+i*1.86*axis,axis,6.51-i*.22,1.84,
              'Lead' if i==1 else 'Woodruff',16,.28)

def stop_faces():
    # The brackets at the top of the slide project toward camera in S1.
    # These really are the ends of extrusions. A dark slot breaks the
    # highlight on the sheared end and the socket is let into the face.
    for x in (27,184):
        box('Slotted_end',(x,-299.47,504),(16.8,1.54,8.06),'Bottle',.65)
        for d in (-1,1):
            cyl('Dowel',(x+6.34*d,-300.21,503.77),P,1.23,.78,'Iron',12,.24)
        box('Dressed_edge',(x,-235,509.69),(17.06,128,.93),'Bottle',.33)
        for u in (-6,6):
            bolt('Stay_stud',(x+u,-192,509.83),2.6,Z,'Iron')
    # Formed sleeve at the junction with the tracking head.
    p=V((-42,-39,551))
    ax=(V((-55,-56,551))-p).normalized()
    cyl('Reduction',p+ax*12,ax,8.06,10.2,'Seal',16,.52)
    for i in range(4):
        cyl('Cable_band',p+ax*(20.2+1.2*i),ax,6.79-.23*i,1.18,'Zinc',14,.21)


def cold_block():
    x,y,z=D
    box('Cold_block',(x,y-120,z-79),(122,60,152),'Dull_case',4)
    box('Insulator',(x,y-148,z-79),(120,8,149),'Seal',2.5)
    box('Flange_plate',(x,y-153,z-79),(120.2,4.5,149.2),'Mill_white',1.7)
    for i in (-1,1):
        for j in (-1,1):
            screw('Head_screw',(x+48*i,y-155.15,z-79+j*62),4.1,mat='Iron')
        screw('Dowel',(x+i*46,y-155.2,z-128),2.94,mat='Woodruff')
    ring('Well',(x,y-154,z-72),P,46,34,9,'Iron',60,.94)
    turn('InSb',(x,y-156,z-72),P,[(0,40),(1,41),(6.5,41),(8,39.2),(8,25),
            (10,24),(10,19),(8.5,17),(8.5,11)],'Spun_disk',64)
    ring('Head_mouth',(x,y-163,z-72),P,20,12,10,'Zinc',48,.6)
    ring('Braze',(x,y-172,z-72),P,18.5,13,3,'Woodruff',40,.51)
    cyl('Socket',(x,y-161,z-72),P,13.9,12,'ink',36)
    for i in range(OPTIC_SCREWS//2):
        a=i*pi/4+.022
        screw('Seal_bolt',(x+32*cos(a),y-164,z-72+32*sin(a)),4,P,mat='Iron',recess=True)
    # Detector slide, captive adjustment and lead relief.
    box('Carriage_seat',(x,-254,245),(133,66,11),'Zinc',1.2)
    for i in (-1,1):
        xx=x+57*i
        rod('Stand',(xx,-228,194),(xx,-228,242),6,'Zinc')
        bolt('Stand_foot',(xx,-228,195),9,Z,'Tool')
    cyl('Adjuster',(x+17,-260,195),Z,7,45,'Iron')
    for h in (205,221):ring('Detent',(x+17,-260,h),Z,13.4,6.72,5,'Nickel',36,.55)
    box('Saddle',(x-7,-279,272),(46,11,14),'Zinc',1)
    for u in (-23,8):
        screw('Saddle_bolt',(x+u,-284.4,272),3.37,P,mat='Iron',recess=True)
    lead_saddle()

def lead_saddle():
    # The coax from the cold head lands obliquely in its saddle. Spring
    # strip bent on a former and a split grey liner keep it off the studs.
    a=obj('Saddle_axis',(-264,-314,272))
    a.rotation_euler.y=.153
    cyl('Cable_clamp',(1,33,0),P,5.8,25.2,'Zinc',24,parent=a)
    box('Tee',(0,8.33,0),(30,4.65,10.53),'Dural',1,a)
    box('Backing',(0,5.68,0),(28,1.61,9.7),'Seal',.39,a)
    ring('Isolator',(0,0,-5),Z,5.69,3.93,10,'Iron',32,.55,a)
    arch=[(5.74*cos(t),5.74*sin(t)) for t in [i*pi/19 for i in range(20)]]
    bent=[(6.77*cos(t),6.77*sin(t)) for t in [i*pi/19 for i in range(20)]][::-1]
    profile=[(14,-3.86),(6.1,-3.86),(5.74,-3.65)]+arch+[(-5.74,-3.62),(-6.01,-3.86),
        (-14,-3.86),(-14,-2.78),(-6.77,-2.78)]+bent+[(6.77,-2.78),(14,-2.78)]
    plate('Saddle_band',(0,0,0),profile[::-1],8.9,'Zinc',.19,a).rotation_euler.x=pi/2
    for u in (-10.41,10.41):
        cyl('Standoff',(u,5.3,0),P,3.54,2.89,'Iron',20,.28,a)
        screw('Clinch',(u,2.82,0),2.21,P,a,'Tool')
    # Terminal insulating boot in the mouth of the connector
    ring('Jacket',(-256,-296,333),P,7.1,3.77,8.1,'Flex',28,.59)

def transverse_can():
    # The short can across the bottom of the detector cradle in the
    # installation photograph. Clamped to a thin angle tray.
    x,y,z=D[0],-277,126
    box('Instrument_base',(x,y,GB+8),(207,103,16),'Dural',1.6)
    box('Packing_block',(x,y,GB+19),(183,86,7),'Shadow',1.6)
    box('Base_plate',(x,y,GB+25),(180,93,7),'Zinc',1.1)
    box('Shelf_contact',(x,-238,191),(203,122,9),'Tool',1.3)
    box('Drip_edge',(x,-297,188),(203,4,14),'Dural',.82)
    for i in (-1,1):
        xx=x+94*i
        rod('Pillar',(xx,y-9,GB+14),(xx,y-9,193),4.46,'Tool')
        for h in (GB+16,181):cyl('Mount',(xx,y-9,h),Z,7.6,8,'Iron',24,.47)
        bolt('Shelf_nut',(xx,y-9,195),6.64,Z,'Zinc')
        box('Cheek_block',(x+i*71,y,96),(14,71,65),'rack',2.2)
        box('Crown_block',(x+i*74,y,z+19),(11,61,51),'Gunmetal',2.2)
        for yy in (-30,30):
            bolt('Shoe_pin',(x+i*53,y+yy,64.17),5.5,Z,'Iron')
    turn('Transverse_drum',(x,y,z),X,[(-75,36),(-74,41),(-71,43),(-63,43),(-62,41),
            (-60,40),(-56,42),(-42,42),(-41,41.2),(-40,42),(55,42),(56,41.3),
            (57,41.3),(58,42),(68,42),(70,40),(70,31),(75,29)],'Zinc',48)
    for off in (-57,58):
        ring('Strap',(x+off,y,z),X,43.28,41,4,'Tool',48,.73)
        box('Band_lug',(x+off+2,y,173.5),(9,16,23),'Zinc',1.2)
        screw('Band_pin',(x+off+2,y-8,175),2.32,mat='Iron')
    cyl('Drive_end',(x+66,y,z),X,23,15,'BlackOxide',40)
    cyl('Coupler',(x+77,y,z),X,15,11,'Woodruff',32)
    cyl('Shaft',(x+86,y,z),X,5.5,28,'Tool',24)
    ring('Side_nut',(x+109,y,z),X,12,5,11,'Iron',6,.67)
    box('Socket_support',(-139,y,126),(13,28,31),'Gunmetal',1.2)

def beam_detail():
    # Nested stray-light vanes inside a blackened throat and its demountable rim.
    x,z=-75,392
    for i in range(N_VANES):
        ring('Vane',(x,-132-i*4,z),P,37,29+1.5*i,1.2,'ink',64,.35)
    ring('Retaining_ring',(x,-144,z),P,44.64,41.44,5.8,'Iron',64,.63)
    ring('Witness_edge',(x,-149,z),P,43.72,42.9,.95,'Zinc',64,.26)
    for a in (1.21,3.31,5.42):
        u=x+39*cos(a);h=z+39*sin(a)
        screw('Spigot_cap',(u,-149,h),2.4,P,mat='Iron')
    for i in (-1,1):
        for h in (341,445):
            screw('Socket_dowel',(x+i*41,-129,h),3.78,P,mat='BlackOxide',recess=True)
    # Black access door captured between brass screws and two bent ties.
    for u in (-138,-7):
        for h in (81,303):
            yy=-279+.19*(h-81)
            cyl('Tie_lock',(u,yy,h-8),Z,6.43,16,'Zinc',24,.51).rotation_euler.x=-.18
            screw('Tie_screw',(u,yy-5.82,h),2.8,P,mat='Woodruff')
    for h in (92,294):
        yy=-251+.218*(h-187)
        box('Fold',(-72,yy,h),(123,6,5),'BlackOxide',.86).rotation_euler.x=-.215
    line('Piano_seam',[(-124,-270,98),(-124,-250,193),(-124,-231,280)],
         .96,'Gunmetal',8,4)
    # End mounting cheek bolted around the relay shaft.
    for u in (-141,-136):
        screw('Bearing_bolt',(u,-290.9,126),2.7,mat='Iron')

def drive_wiring():
    # Behind the drive a feed-through connector and the parallel motor
    # pair turn down toward the block. The low crossing clears the crank.
    box('Housing',(112,-273,141),(121,14,104),'Bottle',2.8)
    box('Backplate',(112,-281,141),(108,3,91),'Gunmetal',1.23)
    for h in (105,178):
        for u in (66,158):
            screw('Cover_pin',(u,-282.37,h),3.76,P,mat='Iron')
    for u in (80,143):
        cyl('Feedthrough',(u,-281,154),P,13,6,'Zinc',28,.7)
        cyl('Nut',(u,-286,154),P,9.74,7.8,'Iron',6,.9)
        cyl('Sleeve',(u,-293.77,154),P,6.83,15,'BlackOxide',24,.73)
        ring('Packing',(u,-306,154),P,7.55,4.61,3.26,'Tool',24,.46)
    for i,mat in enumerate(('Flex','Lead')):
        u=(80,143)[i]
        route=[(u,-308,154),(u,-317,154),(u-1,-321,152),
               (u+3,-325,128),(u+14,-315,105),(161+i*6,-296,87),
               (186,-276,86+i*7),(190+i*5,-273,81+i*9)]
        line('Feed_tail',route,3.22,mat,10,8)
        cyl('Gaiter',route[0],P,4.16,9,'Flex',24,.39)
        cyl('Securing',(189+i*5,-268,81+i*9),P,5.5,9,'Iron',24)
    box('Gland_block',(191,-269,85),(16,13,27),'Iron',1.6)

def splitter():
    # Angled black shroud and tall rear exit leave the flat's sight of the
    # warm vessel clear. Aft edge carries the detector lead.
    slab('Bench',-142,199,-301,138,GB,66,'Iron',2)
    slab('Splitter',-141,-4,-225,72,65,329,'BlackOxide',3)
    slab('Case_seam',-143,-2,-229,73,307,312,'Gunmetal',.6)
    box('Hood',(-72,-249,187),(123,3,214),'ink',1.3).rotation_euler.x=-.215
    for x in (-138,-7):
        rod('Tie',(x,-282,65),(x,-233,323),4.9,'Tool')
        cyl('Anchor',(x,-282,65),Z,8,13,'Dural')
    for z,y in ((81,-279),(303,-236)):
        rod('Shutter',(-143,y,z),(-1,y,z),5,'Green')
    box('Receiver',(-75,-70,396),(102,118,150),'Gunmetal',3)
    ring('Baffle',(-75,-129,392),P,45,36,20,'BlackOxide',48,.75)
    cyl('Beam_exit',(-75,-129,392),P,36,2,'ink',40)
    cyl('Feed',(0,0,360),Z,68,349,'BlackOxide',56)
    for z in (390,458,603,682):
        cyl('Clamp',(0,0,z),Z,72,14,'Dural',48,1)
    for x in (-113,-34):
        for z in (280,97):
            screw('Cover_screw',(x,-251+.218*(z-187),z),3.4,mat='Zinc')

# --- Fixed bed, translating carriage and rotating eccentric ----------------

def slide_bed():
    x,y,z=S
    slab('Web',12,198,-270,-122,61,218,'Bottle',3)
    slab('Bed',10,199,-281,-108,213,229,'Green',2)
    for u in (21,191):
        slab('Stanchion',u-8,u+8,-293,-154,227,330,'Bed_stop',1.8)
        slab('Column',u-8,u+8,-164,-136,227,517,'Bottle',1.4)
        for a in (242,316):screw('Pillar_cap',(u,-293,a),4.6,mat='Iron',recess=True)
        bolt('End',(u,-201,330),5,Z)
    slab('Lintel',10,199,-186,-127,496,517,'Green',2)
    w=Wear('Backing','ink')
    w.p.inputs['Coat Weight'].default_value=.019
    w.rough(w.map(w.grain(183,3),.21,.688,.076,.252))
    slab('Dark_return',22,194,-149,-134,343,504,'Backing',1.2)
    for yy in (y-14,y+56):
        mat='Track' if yy<y else 'Rear_track'
        guide=cyl('Guide',(13,yy,z-79),X,SHAFT_R,185,mat,48,.48)
        if yy>y: pose(guide,X,1.23)
        for xx in (28,177.4):
            cyl('Gland',(xx,yy,z-79),X,SHAFT_R+2,7,'Woodruff',32,.6)
    cyl('Stays',(28,-169,z+65),X,6.1,161,'Iron')
    cyl('Motor',(x,-137,z-104),Y,46,140,'steel',48,2)
    cyl('Band',(x,-129,z-104),Y,48,6,'Dural',48)
    cyl('Band',(x,-28,z-104),Y,48,6,'Iron',48)
    ring('Bearing',(x,-179,z-104),Y,16,7.22,45,'BlackOxide',40,.55)
    ring('Race',(x,-184,z-104),Y,13,7.36,6,'Zinc',40,.65)
    box('Cradle',(x,-99,235),(86,92,42),'Bottle',2.1)


def milled(name, pos, dims, opening, thickness, mat, lip, parent):
    """Bored, radiused rectangles on the moving assembly. A circular or
    racetrack opening. Roll the edges *before* triangulating the two faces.
    Automatic bevels clamped by slivers on these faces were 0.1 mm wide."""
    verts=[]; faces=[]; normals=[]
    cap_paths=[]; front=[]; rear=[]
    steps=5
    for spec,rad,inside in ((dims,lip[0],False),(opening,lip[1],True)):
        def section(inset):
            d=-inset if inside else inset
            if len(spec)==2:
                r,n=spec
                return circle(r-d,n)[::-1],circle(1,n)[::-1]
            w,h,r,n=spec
            pts=rounded(w-2*d,h-2*d,r-d,n)
            outward=[(cos((k+j/n)*pi/2),sin((k+j/n)*pi/2)) for k in range(4) for j in range(n+1)]
            return (pts[::-1],outward[::-1]) if inside else (pts,outward)
        ix=len(verts)
        first=True
        for side in (-1,1):
            for j in (range(steps+1) if side==-1 else range(steps,-1,-1)):
                a=pi*.5*j/steps
                points,dirs=section(rad*(1-sin(a)))
                y=side*(thickness*.5-rad*(1-cos(a)))
                sign=-1 if inside else 1
                n=len(points)
                base_i=len(verts)
                if first:
                    cap_paths.append([V((x,z,0)) for x,z in points])
                    front+=list(range(ix,ix+n))
                for i,((x,z),(nx,nz)) in enumerate(zip(points,dirs)):
                    verts.append((x,y,z))
                    normals.append((sign*nx*sin(a),side*cos(a),sign*nz*sin(a)))
                    if not first:
                        b=base_i+i
                        c=base_i+(i+1)%n
                        faces.append((b-n,b,c,c-n))
                first=False
        rear+=list(range(len(verts)-n,len(verts)))
    for a,b,c in tessellate_polygon(cap_paths):
        faces.extend([(front[a],front[b],front[c]),(rear[c],rear[b],rear[a])])
    ob=mesh(name,pos,verts,faces,mat,parent,smooth=True)
    ob.data.normals_split_custom_set_from_vertices(normals)
    return ob

def clip_surface():
    # Hard bronze. The straight-grained blank is bright where its cut ends
    # have been dressed, a little duller and redder towards the fastener.
    w=Wear('Strip','Woodruff')
    grain=w.grain(1240,3,(.145,1,1))
    edge=w.map(w.op('ABSOLUTE',w.z),.0021,.00243,0,.71)
    edge=w.peak(edge,w.map(w.x,.04218,.04276,.87,0))
    w.tint(w.map(w.x,.044,.053,.011,.33),'#864F34')
    w.tint(w.mul(edge,w.add(.36,grain)),'#E9C490')
    w.rough(w.sub(w.map(grain,.31,.68,-.101,.104),w.mul(edge,.064)))
    # The bent leg is dull from cold working. Keep the little glint
    # on the outside radius, away from the flat screw seat.
    fold=w.map(w.op('ABSOLUTE',w.sub(w.x,.04872)),.00093,.00181,1,0)
    brush=w.grain(917,3,(.13,.31,1))
    w.tint(w.mul(fold,w.add(.113,brush)),'#77583B')
    w.rough(w.mul(fold,w.add(.064,w.mul(.268,brush))))
    w.bump(grain,.014,.38)

def clip_blank(hub):
    # Rounded inside corners on the sheared tip and a slight spring crown
    # across the width. The flanks remain straight at the bolt centre.
    verts=[]; faces=[]
    for j,t in enumerate((-1,-.958,-.866,-.707,-.5,-.259,0,.259,.5,.707,.866,.958,1)):
        z=t*2.4
        h=max(0,(abs(z)-1.43)/.97)
        r=.932*(1-sqrt(max(0,1-h*h)))
        k=.114*(1-t*t)
        section=[(41.91+r,-5.17-r*.327),(43.2,-5.56-k),(47.21,-5.56-k),
                 (47.56,-5.448-k),(47.877,-5.21-k),(49.55,-2.89),
                 (49.882,-2.638),(50.17,-2.54),(53-r*.5,-2.54),(53-r*.5,-1.78),
                 (49.44,-1.78),(47.2,-4.96-k),(43.3,-4.96-k),(41.91+r,-4.6-r*.29)]
        n=len(section)
        verts.extend((x,y,z) for x,y in section)
        if j:
            for i in range(n):
                u=j*n+i;v=j*n+(i+1)%n
                faces.append((u-n,v-n,v,u))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    mesh('Leaf',(0,0,0),verts,faces,'Strip',hub,.084)

def folded_clip(frame,a):
    """Beryllium-bronze leaf and flat-tipped pressure pad. Seat rises
    over the retaining ring then drops onto the extreme edge of the glass."""
    hub=obj('Spring',(0,0,0),frame)
    hub.rotation_euler.y=-a
    clip_blank(hub)
    box('Pad',(42.854,-4.26,0),(2.23,1.39,4.25),'Seal',.298,hub)
    # A rolled stiffener and a shallow staking dimple, visible in profile.
    line('Press_line',[(42.9,-5.55,-1.97),(43.01,-5.628,0),(42.9,-5.55,1.97)],
          .139,'Brass',8,4,hub)
    turn('Stake',(45.61,-5.605,.209),P,[(0,.84),(.116,.771),(.194,.564),
          (.176,.458),(.051,.386)],'Gilt',22,hub,True)
    cyl('Dimple',(45.61,-5.64,.209),P,.435,.069,'Iron',18,.03,hub)
    fine_scar('Tool_slip',(44.06,-5.664,-.921),(46.77,-5.726,-.74),
               P,.294,'Brass',hub,int(33*a))
    screw('Clip_lock',(50.65,-2.49,0),2.1,P,hub,'Nickel',False)

def socket(frame,x,z,front):
    """Stepped, counterbored optical adjustment. Different metal on rear."""
    hub=obj('Seat',(x,-1.8 if front else 16.19,z),frame)
    if not front:hub.rotation_euler.z=pi
    turn('Counterbore',(0,0,0),P,[(-.4,6.43),(.18,6.51),(.49,6.26),
         (.66,6.16),(.66,5.42),(.11,4.83),(.11,2.63)],'Bottle' if front else 'BlackOxide',48,hub,True)
    turn('Belleville',(0,0,0),P,[(.12,4.94),(.35,4.94),(.8,4.04),
         (.79,2.5),(.2,2.5)],'Iron',32,hub,True)
    if front:
        # Bare circular land left by the counterbore tool. A fine groove
        # separates the green casting from the dark spring washer.
        turn('Seat_land',(0,0,0),P,[(.59,6.19),(.68,6.12),(.72,5.82),
             (.64,5.76),(.69,5.62),(.67,5.38),(.49,5.23)],
             'Dural' if (x>0 and z<0) else 'Iron',56,hub,True)
    if front and x<0 and z<0:
        o=screw('Socket',(0,-.613,0),3.79,P,hub,'Rebuilt')
        pose(o,P,-.531)
        # Raised lip on one side of the driver slot.
        fine_scar('Chewed_slot',(-2.11,-3.287,-.53),(-.7,-3.305,.033),
                  P,.49,'Zinc',hub,26)
    else:
        k='Socket_finish' if x<0 else ('Tool' if z<0 else 'Zinc')
        screw('Socket',(0,-.53,0),3.45,P,hub,k if front else 'Iron',True)

def optic_stack(frame):
    # Black light-trap, nickel lead-in, and a bevel at the glass edge.
    # Stepped retaining bezel gives a narrow bright profile at grazing angles.
    milled('Cell',(0,7.2,0),(111,111,6.4,12),(47.25,144),18,'Cell_paint',(1.38,.65),frame)
    turn('Turned_lip',(0,0,0),P,[(-4,47.5),(1.77,47.5),(1.9,48.44),(2.4,48.44),
        (2.75,48.17),(3.03,47.63),(3.25,47.5),(3.25,46.91),(3.04,46.62),
        (3.04,46.2),(3.26,45.92),(3.28,43.69),(-4,43.69)],'Polished_rim',144,frame,True)
    turn('Bezel',(0,0,0),P,[(3.16,46.52),(4.07,46.52),(4.9,45.95),(5.03,45.72),
        (5.03,44.6),(4.84,44.36),(3.7,43.9),(3.22,43.9)],'Threaded_ring',144,frame,True)
    turn('Silver',(0,0,0),P,[(4.86,45.27),(5.04,45.29),(5.11,45.17),(5.11,44.86),
         (5.05,44.78),(4.86,44.78)],'Alumina',144,frame,True)
    turn('Land',(0,0,0),P,[(2.2,43.92),(3.73,43.92),(4.08,43.65),
         (4.17,43.39),(4.17,43.19),(3.7,42.9),(2.2,42.9)],'GlassEdge',144,frame,True)
    cyl('Moving_flat',(0,3.7,0),P,43.35,7.35,'Moving_silver',160,.36,frame)
    cyl('Back',(0,4,0),Y,49,15,'Iron',88,1.25,frame)
    turn('Rear_cap',(0,17,0),Y,[(0,40),(3,40),(4,39),(5,31),(5,26),(4,24),(4,6)],'Tool',72,frame)
    for u in (-45,45):
        for v in (-45,45):
            for front in (True,False):socket(frame,u,v,front)
    for i in range(N_CLIPS):folded_clip(frame,tau*i/N_CLIPS+.12)

def side_setting(frame):
    # In S1 this is the leading edge of the moving mass. A bare metal cap
    # and a dull strip of black paper packing separate it from the casting.
    plate('Packing',(55.5,7.35,0),rounded(13.94,86,1.4),.95,'Seal',.21,frame).rotation_euler.z=pi/2
    plate('Datum',(56.74,7.35,.28),rounded(13,84,2.1),2.04,'Handled',.39,frame).rotation_euler.z=pi/2
    for z in (-34.8,35.2):
        screw('Datum_screw',(57.72,7.42,z),2.97,X,frame,'BlackOxide',True)
    rolled_edge(frame)
    witness_paint(frame)

def lead_flex(ob,wire=False):
    """Small transverse displacement between restraints. Neither end can
    move. For the two strands of the lock wire, use exactly the same phase
    and the same envelope in Z so the twist is never pulled apart."""
    rest=ob.shape_key_add(name=PREFIX+'Still',from_mix=False)
    key=ob.shape_key_add(name=PREFIX+'Flex',from_mix=False)
    kdata=ob.data.shape_keys
    kdata.name=ob.name+'_Motion'
    key.slider_min=-1.
    for i,(r,p) in enumerate(zip(rest.data,key.data)):
        if wire:
            t=(r.co.z+ob.location.z+.016)/.032
            delta=V((.064,.189,0))
        else:
            # The signal lead is visible in the mirror as well. Its side
            # span clears the beam, tied tight at the two compression ends.
            t=(i//12-3)/26.
            delta=V((.235,.199,.842))
        if 0<t<1:
            p.co=r.co+delta*(.001*sin(t*pi)**2)
    for f in range(-3,883,2):
        # The two hums beat against the longer flexure of the free length.
        if wire:
            v=.573*sin(f*.911+.84)+.254*sin(f*.811)+.169*cos(f*.322)
        else:
            v=.493*sin(f*.382+.4)+.267*sin(f*.463+.452)+.168*cos(f*.856+.71)
        key.value=v
        key.keyframe_insert('value',frame=f)
    base.sequence(kdata)
    for fc in base.action_curves(kdata.animation_data.action):
        for pt in fc.keyframe_points:
            pt.interpolation='BEZIER'
            pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
        fc.update()


def binding_wire(frame):
    """Annealed lock wire through the cross-drilled collars of the two
    side adjusters. Flat little returned tail beneath the rear collar."""
    pairs=[[],[]]
    for i in range(139):
        t=i/138
        roll=9.5*t*tau
        x=60.55-.88*sin(pi*t)
        y=9.19-3.61*t+1.29*sin(pi*t)+.16*sin(3*pi*t)
        z=-15.93+31.86*t
        for j,d in enumerate((-1,1)):
            pairs[j].append((x+.205*d*cos(roll),y+.205*d*sin(roll),z))
    for j,path in enumerate(pairs):
        d=(-1)**j
        prefix=[(59.56,5.76,-21.42),(60.9,9.21,-21.38),
                (60.92,10.47,-19.43),(60.5+.2*d,9.9,-17.47)]
        suffix=[(60.17+.31*d,4.75,17.6),(60.74,4.61,19.29),
                (60.17,5.72,21.18),(59.7,8.46,21.33)]
        if j:
            prefix=[(59.51,6.14,-21.65),(60.47,5.01,-20.37),
                    (60.64,5.33,-17.18),(60.34,7.64,-16.49)]
            suffix=[(60.94,8.71,16.65),(60.81,10.16,19.21),
                    (60.57,8.86,21.11),(59.3,7.49,21.75)]
        lead_flex(line('Seizing',prefix+path+suffix,.209,'Nickel',7,1,frame),True)
    line('Tail',[(60.22,8.13,21.43),(60.41,9.93,22.9),(59.69,10.51,25.77),
        (58.49,10.12,26.1),(58.07,9.94,23.9)],.32,'Zinc',8,4,frame)

def rolled_edge(frame):
    for sign in (-1,1):
        yy=7.35+sign*6.2
        turn('Fold',(57.18,yy,-39.3),Z,[(0,.58),(.8,.99),(4.6,.99),(5.05,.88),
             (21,.88),(40.5,.87),(43.5,.81),(60,.88),(73.5,.94),(78.6,.94),(79,.62)],
             'Nickel' if sign<0 else 'Dural',24,frame)
    # Bright lathe shoulders flank the darker Bakelite heads.
    for z in (-19,19):
        pos=(57.73,7.38,z)
        turn('Side_key',pos,X,[(0,4.2),(.85,4.2),(1.03,3.89),
             (1.03,3.67),(1.38,3.38),(1.38,3.16)],'Iron',44,frame)
        turn('Pin',pos,X,[(.91,3.28),(1.74,3.28),(2.04,2.86),
             (3.7,2.86),(4.05,2.5)],'Woodruff',32,frame)
        screw('Captive', (61.65,7.38,z),1.65,X,frame,'BlackOxide',False)
    binding_wire(frame)

def broken_finish(name,sites,y,metal,primer,parent=None,seed=0,edge=None):
    """Lifted finish. Every site specified by its own local major and minor
    diameter and angle. The old primer peeks through on the uphill side of
    the gouge. Irregular, inset edges follow a rolled lip if present."""
    rng=random.Random(SEED+seed)
    verts=[];faces=[];slots=[]
    for j,(x,z,w,h,a) in enumerate(sites):
        n=19 if max(w,h)>1.7 else 12
        def add(u,v,dy):
            xx=x+u*cos(a)-v*sin(a)
            zz=z+u*sin(a)+v*cos(a)
            if edge:
                d=max(0,max(abs(xx),abs(zz))-edge[0])
                dy+=edge[1]-sqrt(max(.001,edge[1]**2-d*d))
            verts.append((xx,y+dy,zz))
        cuts=[]
        for k in range(n):
            t=tau*(k+rng.uniform(-.311,.311))/n
            dist=rng.uniform(.241,.596)
            cuts.append((cos(t)*dist*w,sin(t)*dist*h))
        ix=len(verts)
        # A rough outer edge, a thin band of primer and exposed alloy.
        depth=rng.uniform(.041,.064)
        span=rng.uniform(.39,.864)
        if j%5==1:span=.247
        for r in (0,1,2):
            for u,v in cuts:
                sc=1 if r!=2 else min(.94,span*rng.uniform(.59,1.37))
                add(u*sc,v*sc,(.139 if not r else -depth)+rng.uniform(-.014,.017))
            if r:
                for k in range(n):
                    p=ix+k+n*(r-1);q=ix+(k+1)%n+n*(r-1)
                    faces.append((p,q,q+n,p+n));slots.append(0)
        add(0,0,-depth)
        if span:
            for k in range(n):
                faces.append((ix+2*n+k,ix+2*n+(k+1)%n,ix+3*n))
                slots.append(1)
    ob=mesh(name,(0,0,0),verts,faces,primer,parent)
    ob.data.materials.append(M[metal])
    ob.data.polygons.foreach_set('material_index',slots)
    return ob

def cell_service(frame):
    # Three conspicuous marks at the extraction corners, and a scattering
    # of pin chips and punch marks tight around just two of the holes.
    rng=random.Random(SEED+150)
    sites=[]
    for x,z,w,h,a,n in [
        (53.98,31.3,4.35,.86,1.474,5),(-31.2,53.97,4.88,1.25,.11,4),
        (43.3,-54.12,3.46,1.24,.08,3),(-53.92,-38.61,2.66,.83,1.46,3),
        (53.89,37.3,1.23,.53,1.61,2),(16.87,-54.19,2.85,.6,-.02,3),
        (-38.91,42.41,1.82,.82,1.15,4),(47.79,39.21,1.64,.97,.56,2),
        (49.68,-40.04,2.28,.88,-.71,3),(39.61,-48.97,1.22,.59,-.93,2),
        (-47.73,-39.3,1.32,.72,.24,2)]:
        sites.append((x,z,w,h,a))
        for j in range(1,n):
            u=w*(.617+.267*j)*(-1 if j%2 else 1)
            v=h*rng.uniform(-.22,.35)
            sites.append((x+u*cos(a)-v*sin(a),z+u*sin(a)+v*cos(a),
                     w*rng.uniform(.15,.54),h*rng.uniform(.215,.81),a+rng.uniform(-.77,.95)))
    broken_finish('Edge_loss',sites,-1.8,'Dural','Undercoat',frame,150,(54.12,1.38))
    # A fine dark witness scratch around the exchanged cheese head.
    for r,start,end,w,m in ((7.54,2.27,4.89,.127,'Lacquer_brown'),
                          (7.68,2.48,3.68,.095,'Zinc')):
        pts=[(-45+r*cos(t),-1.784,-45+r*sin(t)) for t in
             (start+(end-start)*j/19 for j in range(20))]
        line('Scribe',pts,w,m,5,1,frame)
    # Index key slots in the optical lock ring, with dull silver tool slips.
    for j,a in enumerate((.715,.715+pi)):
        h=obj('Tool_seat',(0,0,0),frame)
        h.rotation_euler.y=-a
        box('Keyway',(45.325,-5.012,0),(1.87,.297,2.52),'Shadow',.082,h)
        box('Burr',(45.34,-5.037,1.25),(1.65,.165,.155),'Zinc',.038,h)
        fine_scar('Bezel_slip',(46.63,-3.245,.79),(47.435,-3.296,2.83),P,
                  .29,'Iron',h,50+j)
    # Two fragments of graphite near a new reference position, never on
    # the clear glass. One hand-drawn, slightly doubled alignment stroke.
    for i,(u,z,d) in enumerate(((21.72,46.46,.31),(22.16,46.95,.175))):
        fine_scar('Jig_mark',(u,-1.837,z),(u+1.96,-1.846,z+3.46-i*.31),
             P,d,'Lacquer_brown',frame,175+i)

def cell_metals():
    M['Undercoat']=base._mat(PREFIX+'Undercoat','#827658',.37,.58)
    M['Lacquer_brown']=base._mat(PREFIX+'Lacquer_brown','#473126',.18,.545)
    w=Wear('Polished_rim','Nickel')
    n=w.grain(437,3,(.95,.79,.12))
    dist=w.norm(w.offset((0,0,0),(1,1,0)))
    edge=w.map(dist,.0475,.0485,0,.093)
    dirt=w.mul(w.map(w.y,-.014,-.049,0,.26),w.map(n,.21,.688,0,.86))
    w.tint(w.add(edge,dirt),'#83705A')
    w.rough(w.map(n,.28,.75,-.043,.067))
    w=Wear('Threaded_ring','BlackOxide')
    dirt=w.grain(324,3)
    grit=w.grain(1842,2)
    groove=w.map(w.y,-.022,-.042,0,.39)
    stain=w.mul(groove,w.map(w.add(dirt,grit),.65,1.42,.09,1.46))
    w.tint(stain,'#756044')
    w.rough(w.mul(stain,.26))
    w=Wear('Rebuilt','Tool')
    w.tint(.44,'#9B8665')
    w.rough(.086)
    w=Wear('Socket_finish','Tool')
    w.rough(w.map(w.grain(863),.3,.72,-.105,.18))
    w.tint(w.map(w.grain(402,3),.39,.74,.06,.425),'#5B5042')
    w=Wear('Crimp')
    w.p.inputs['Coat Weight'].default_value=.152
    w.p.inputs['Coat Roughness'].default_value=.267
    w.tint(w.map(w.grain(795,2),.25,.83,.127,.626),'#772519')


def witness_paint(frame):
    # Brush dragged from screw head down over the stepped bevel and
    # spread out on the casting. At one joint the paint bridge has broken.
    rng=random.Random(SEED+703)
    for j,(x,z,a) in enumerate(((-45,45,1.146),(45,-45,1.899))):
        # Distance along brush track, height over seat, wet brush width.
        strip=[(1.939,2.492,.28),(2.27,2.499,1.028),(2.87,2.452,1.21),
          (3.212,2.333,1.086),(3.429,2.04,.857),(3.473,1.347,.694),
          (3.852,1.132,.829),(4.49,.965,.939),(4.84,.572,.74),
          (5.18,.533,.483),(5.66,.71,.875),(6.126,.7,1.223),
          (6.442,.23,1.515),(6.653,.037,1.116),(7.304,.028,1.428),
          (7.59,.024,1.061),(8.091,.021,.838),(8.27,.009,.428)]
        for run in ([strip] if not j else [strip[:7],strip[9:-2]]):
            v=[];f=[]
            for i,(d,h,r) in enumerate(run):
                p=V((x+d*cos(a),-1.8-h,z+d*sin(a)))
                across=V((sin(a),0,-cos(a)))
                p+=across*(.088*sin(d*2.86)+.029*d)
                for b,k in ((-1,.011),(-.531,.098),(.023,.096),(.587,.062),(.97,.006),
                             (.81,-.155),(-.89,-.163)):
                    # Feather the far end of the brush mark across
                    # the casting. Dry brush at one edge, a pool at the other.
                    tip=max(0,d-7.54)
                    ragged=b*r*rng.uniform(.844,1.263)
                    v.append(p+across*ragged+V(P)*k*rng.uniform(.49,1.24)
                             +V((cos(a),0,sin(a)))*tip*b*.534)
                for t in range(7):
                    u=i*7+t;vv=i*7+(t+1)%7
                    if i:f.append((u-7,vv-7,vv,u))
            f.extend([tuple(range(6,-1,-1)),tuple(range(len(v)-7,len(v)))])
            mesh('Torque_mark',(0,0,0),v,f,'Crimp',frame,smooth=True)
    line('Witness',[(54,1.32,-27.6),(55.62,1.17,-27.44),(56.03,.86,-27.55),
        (57.41,.77,-27.51),(57.81,1.37,-27.72),(57.84,4.7,-27.91)],.37,'Ochre',8,3,frame)


def flat(car):
    # Local -Y is the first surface, looking toward the cryostat.
    frame=obj('Mirror_cell',(0,0,0),car)
    frame.rotation_euler=(radians(FLAT_TIP),0,radians(FLAT_ANGLE))
    optic_stack(frame)
    side_setting(frame)
    tool_slips(frame)
    cell_service(frame)
    box('Tenon',(0,7.5,-60.25),(61,17,10.5),'Bottle',.95,frame)
    for u in (-24,24):
        screw('Key_pin',(u,-1,-58.48),2.23,P,frame,'Iron',True)

def reflected_stay():
    # Narrow steady on the side of the splitter shroud. Its reflection
    # in the travelling flat crosses the brass as we look more squarely on.
    x,y=-129,-173
    cyl('Steady',(x,y,328),Z,3.87,147,'Nickel',36,.5)
    for z in (328,450):
        cyl('Spigot',(x,y,z),Z,6.4,11,'Dural',36,.5)
        cyl('Locknut',(x,y,z+10),Z,8,6,'Woodruff',6,.77)
        ring('Thread',(x,y,z+16),Z,4.38,3.85,4,'Iron',32,.31)
    box('Return_block',(-116,-130,456),(21,33,14),'Iron',1)
    plate('Bridge',(-125,-149,454),rounded(22,73,6),6,'Tool',.65).rotation_euler.x=pi/2
    screw('Bridge_fastener',(-124,-129,457),4,Z,mat='Zinc')
    cyl('Join',(x,y,419),Z,4.87,13,'BlackOxide',44,.55)
    for h in (417,431):
        ring('Band',(x,y,h),Z,5.06,3.75,2.12,'Tool',32,.24)

def carriage():
    x,y,z=S
    car=obj('Carriage',S)
    flat(car)
    box('Bedplate',(0,21,-65),(72,104,6),'Slipper_top',1.04,car)
    for k in (-14,56):
        ring('Bush',(-29,k,-79),X,11.6,5.52,58,'Iron',40,.64,car)
        for xx in (-32,27): ring('Gib',(xx,k,-79),X,10.5,5.44,5,'Brass',32,.56,car)
        box('Carrier',(0,k,-68.8),(54,19,8),'Bottle',1,car)
    # Slotted yoke, closed ends and a through roller. Cam centre is 104 mm
    # below optical axis. Drum and track clear the fixed slide guides.
    milled('Yoke',(0,-54,-104),(27,79,6,9),(14.6,71,7.25,14),10,'Follower',(.73,.51),car)
    runner_detail(car)
    wiper_tracks(car)
    box('Fork',(0,-38,-62.8),(26,29,5.4),'Fork_face',.91,car)
    # Lower end of the yoke runs free.
    cyl('Drive_rod',(-42,-29,-75),X,3.3,78,'Rod_finish',32,.45,car)
    for xx in (-23,24):
        box('Lug',(xx,-28.7,-72),(9,7.4,14),'Nicked_shoe' if xx<0 else 'Slider_shoe',.67,car)
    return car

def spin_finish():
    w=Wear('Blanchard','Iron')
    # Machining grooves concentric with the axle, cut at unequal feeds.
    dist=w.norm(w.offset((0,0,0),(1,1,0)))
    n=w.t.nodes.new('ShaderNodeTexNoise')
    n.noise_dimensions='1D';w.link(dist,n.inputs['W'])
    n.inputs['Scale'].default_value=2560
    n.inputs['Roughness'].default_value=.7
    wav=n.outputs[0]
    w.tint(w.map(wav,.17,.84,0,.165),'#CBC9C1')
    w.rough(w.map(wav,.17,.84,-.132,.093))
    w.bump(wav,.009,.34)
    patch=w.mul(w.map(dist,.012,.032,0,.23),w.map(w.grain(105,4),.31,.67,0,1.16))
    w.tint(patch,'#83643C')
    w.rough(w.mul(patch,-.35))

def counterweight(cam):
    # Crescent screwed to flywheel. Outer edge breaks just inside bright rim.
    def arc(r,offset=0):
        return [(r*sin(a),-r*cos(a)) for a in
                [radians(-63+offset+(126-2*offset)*i/32) for i in range(33)]]
    shape=arc(31.7,4)+[(25.7,-13.35),(21.6,-11.1)]+arc(20,3)[::-1]+[(-21.6,-11.1),(-25.7,-13.35)]
    plate('Crescent',(0,-7.22,0),shape,2.9,'Woodruff',.41,cam)
    for u in (-16,16):
        screw('Balance_adjust',(u,-8.62,-20.4),2.26,P,cam,'Iron',True)
    # Spot drillings from balancing
    for u in (-6.7,-1.51,4.94):
        z=-sqrt(26.5**2-u*u)
        ring('Countersink',(u,-8.65,z),P,1.76,1.31,.31,'Brass',20,.135,cam)
        cyl('Bottom',(u,-8.64,z),P,1.33,.12,'Iron',20,.06,cam)
    box('Timing_mark',(-34.21,-7.62,1),(5.81,.34,1.52),'Paper',.154,cam).rotation_euler.y=.035

def roller(cam):
    cyl('Throw',(0,-5,CRANK_R),P,4.93,20.11,'Iron',40,.5,cam)
    turn('Cam_roller',(0,0,CRANK_R),P,[(10.5,6.4),(11.1,7.16),
        (23.88,7.16),(24.6,6.69),(24.6,5.86),(24.4,5.68),(24.4,4.94),(10.5,4.94)],
        'Nickel',64,cam,True)
    ring('Roller_oil',(0,-24.32,CRANK_R),P,5.75,4.6,.45,'Oil',44,.15,cam)
    turn('Thrust_washer',(0,-24.86,CRANK_R),P,[(0,4.3),(.52,4.3),(.7,4.07),(.7,2)],
         'BlackOxide',48,cam)
    screw('Roller_lock',(0,-25.44,CRANK_R),2.89,P,cam,'Tool',True)

def crank():
    x,y,z=S
    cam=obj('Eccentric',(x,-302,z-104))
    cyl('Spindle',(0,-1,0),Y,7,161,'Nickel',40,.48,cam)
    turn('Flywheel',(0,0,0),P,[(-2,35),(-.1,37.9),(4.8,37.9),(5.08,37.33),
        (5.6,37.33),(6.06,37.85),(6.71,37.85),(7.18,37.43),(7.18,34),
        (6,33),(6,16),(6.48,15.2),(7,14),(7,8),(9,7)],'Blanchard',104,cam)
    turn('Skirt',(0,0,0),P,[(6.94,37.36),(7.39,37.36),(7.61,37.01),
        (7.61,35.74),(7.45,35.58),(7.45,35.22),(7.58,34.86),(7.58,34.61),
        (7.21,34.27),(6.9,34.27)],'Nickel',120,cam,True)
    ring('Bushing',(0,-6.94,0),P,13,8.25,.7,'BlackOxide',72,.24,cam)
    ring('Fiducial',(0,-7.44,0),P,10.5,9,.35,'Dural',64,.12,cam)
    screw('Key',(0,-9,0),4.4,P,cam,'Tool',True)
    counterweight(cam)
    roller(cam)
    cam_details(cam)
    return cam

def runner_detail(car):
    # Fixed shaft slides inside two moving bronze glands with felt wipers.
    for yy in (-14,56):
        for xx,s in ((-32,-1),(32,1)):
            ring('End_washer',(xx-.13*s,yy,-79),(s,0,0),9.87,5.62,1.08,'Seal',32,.21,car)
            ring('Oil_return',(xx+.85*s,yy,-79),(s,0,0),8,5.44,.76,'Oil',32,.21,car)
    for xx in (-23,24):
        screw('Rod_lock',(xx,-32.39,-72),2.48,P,car,'Woodruff',True)
    for xx,s in ((-42,-1),(36,1)):
        ring('Split_collar',(xx, -29,-75),(s,0,0),4.18,2.79,1.21,'Iron',32,.24,car)
        cyl('Rod_end',(xx,-29,-75),(s,0,0),2.27,1.36,'Tool',20,.28,car)
    # Fine bronze guides inside the working slot. The faces bear an oily
    # stripe where the roller passes. Keep them inside the 0.14 mm clearance.
    for d in (-1,1):
        box('Wear_rail',(d*8.19,-59.04,-104),(1.57,.42,59.7),'Woodruff',.16,car)
        box('Honed_land',(d*7.56,-53.85,-104),(.65,9.4,56.5),'Nickel',.19,car)
        box('Running_line',(d*7.246,-53.9,-104),(.047,5.81,55.2),'Oil',.014,car)
        for t in (26,-26):
            screw('Keeper',(10.94*d,-59,-104+t),1.61,P,car,'Iron',True)
        for k in (65,3):
            screw('Seat_bolt',(30.81*d,k,-62),2.9,Z,car,'Zinc',True)
        screw('Fork_bolt',(d*7.27,-43.72,-60.1),2.57,Z,car,'Iron',True)
    # Cut split between the yoke ears and the crown. Slightly dark oil.
    box('Joint',(0,-53.27,-65.27),(24.5,10.24,.34),'Iron',.15,car)

def stop_collars():
    # Drill stop, grub screw, grease cup and a safety lock in the housing.
    x,y,z=S
    for u,s in ((21,1),(191,-1)):
        for yy in (y-14,y+56):
            a=u+6.8*s
            cyl('Oil_seat',(a,yy,z-79),(s,0,0),9,3.2,'Tool',36,.31)
            cyl('Labyrinth',(a+2.94*s,yy,z-79),(s,0,0),8.2,1.4,'BlackOxide',32,.16)
            screw('Clamp',(u,yy,z-67),3.22,Z,mat='Iron',recess=True)
        cyl('Cup',(u,-237,329),Z,5.2,4,'Iron',24,.4)
        turn('Greaser',(u,-237,332),Z,[(0,3.95),(2,3.95),(3.35,2.92),(4,3.12),
            (6,3.17),(6.54,2.44)],'Brass',24)
        for a in (252,289):
            screw('Limiter',(u,-293,a),3.1,P,mat='Zinc')
    # Pair of short clamps at the centre of the cam's travel.
    for u in (27,184):
        box('Stop_block',(u,-234,504),(21,131,12),'Bottle',1)
        box('Foot_plate',(u,-291,504),(22.2,10,12),'Green',.9)
        screw('Lock',(u,-300.19,504),3.3,P,mat='Zinc',recess=True)

def return_marker(flag):
    """Fibre tag tied to the return line. A persistent fold just below
    the eye and a curled, split lower corner, including the pencil line."""
    def bent(x,y,z):
        d=max(0,-8.81-z)
        crease=.14*min(1,d/.55)
        curl=max(d-8.1,0)
        return (x, y+crease-d*.107+x*d*.011+curl**2*(.062-.011*x),
                z+curl**2*.021)
    # One continuous piece of card. Punched hole, clipped shoulders.
    rows=[(-3.99,-8.81),(-2.21,-8.81),(-.51,-8.81),(1.93,-8.81),(3.91,-8.81)]
    top=rows+[(4.02,-6.78),(1.76,-4.3),(-1.54,-4.3),(-4.18,-6.6)]
    hole=[(x,z-6.72) for x,z in circle(.985,16)[::-1]]
    verts=top+hole
    faces=[tuple(f) for f in tessellate_polygon([[V((x,z,0)) for x,z in path] for path in (top,hole)])]
    last=list(range(len(rows)))
    for dz in (.55,3.78,7.23,8.1,9.51,10.88,12.24):
        new=[]
        for j,(x,z) in enumerate(rows):
            zz=z-dz
            if dz>12:zz+=[-.36,.049,-.674,.083,.097][j]
            new.append(len(verts))
            verts.append((x-dz*.029+.045*sin(dz*3+.27*j),zz))
            if j:faces.append((new[j-1],new[j],last[j],last[j-1]))
        last=new
    # Close the walls of the sheet, including the cut under the grommet.
    edge={}
    for face in faces:
        for a,b in zip(face,face[1:]+face[:1]):
            edge.setdefault(tuple(sorted((a,b))),[]).append((a,b))
    n=len(verts)
    points=[bent(x,y,z) for y in (-1.259,-.741) for x,z in verts]
    faces+=[tuple(t+n for t in f[::-1]) for f in faces]
    for records in edge.values():
        if len(records)==1:
            a,b=records[0]
            faces.append((b,a,a+n,b+n))
    mesh('Sleeve_tab',(0,0,0),points,faces,'Tag',flag)
    ring('Eyelet',(0,-.621,-6.72),P,1.34,.752,.789,'Ferric',18,.161,flag)
    # Cord doubled through the eye, with its return pressed against
    # the knot at the top of the label.
    line('Waxed_thread',[(0,0,0),(-.62,-.89,-2.9),(-.51,-1.86,-4.53),
         (-.34,-1.87,-6.31),(-.03,-1.31,-6.273),(.027,-.29,-6.311),
         (.215,-.164,-5.66),(.011,-.226,-3.21),(-.21,-.126,-1.71)],
         .317,'Tag',7,3,flag)
    line('Whipping',[(-.61,-.19,-2.81),(-.924,-.798,-2.68),
         (-.72,-1.364,-2.39),(.11,-1.207,-2.33),(.416,-.38,-2.53),
         (.107,.22,-2.67),(-.07,.131,-3.32),(.902,-.29,-4.21)],
         .243,'Tag',6,3,flag)
    for name,mat,r,path in [
        ('Crayon','Lead',.261,[(-1.82,-12.4),(-1.14,-11.4),(.62,-11.29),
                     (1.16,-12.33),(-1.47,-16.13),(1.56,-15.86)]),
        ('Crayon','Ferric',.184,[(-2.15,-18.6),(.29,-18.26),(2.74,-18.09)])]:
        line(name,[bent(x,-1.286,z) for x,z in path],r,mat,6,4,flag)


def bench_return():
    """In the deep gap between the green casting and the back of the bench.
    Flexible connections are led to the fixed return, behind the full travel
    of the instrument. Restrained, low-contrast shapes emerge as it moves.
    """
    for k,hx,m,r in [
         ('Return_angle','#515650',.69,.549),('Dull_solder','#747264',.73,.502),
         ('Ferric','#534842',.76,.42),('Jacket_olive','#555039',.07,.69),
         ('Jacket_grey','#56585C',.05,.655),('Jacket_brown','#572F20',.06,.55),
         ('Hose','#302C29',.04,.446),('Tag','#826D4A',.034,.633)]:
        M[k]=base._mat(PREFIX+k,hx,m,r)
    w=Wear('Tag')
    pulp=w.grain(573,4)
    w.tint(w.map(pulp,.254,.77,.02,.445),'#594332')
    w.bump(pulp,.042,.44)
    w=Wear('Return_angle')
    rub=w.grain(229)
    w.tint(w.map(rub,.312,.754,.047,.474),'#453629')
    w.rough(w.map(rub,.245,.718,-.057,.127))
    w.bump(w.grain(1347),.027,.31)
    for k in ('Jacket_olive','Jacket_grey','Jacket_brown'):
        w=Wear(k)
        cotton=w.grain(1730,2)
        w.rough(w.map(cotton,.25,.745,-.098,.102))
        w.tint(w.map(cotton,.25,.745,.01,.118),'#C2B496')
        w.bump(cotton,.26,.53)
    for x,s in ((34,1),(178,-1)):
        lo=348 if s>0 else 353
        hi=450 if s>0 else 443
        slab('Cleat',x-5,x+5,-152.1,-148.8,lo,hi,'Return_angle',.88)
        box('Spine',(x-s*3.94,-158.5,(lo+hi)/2),(2.38,17,hi-lo),'Ferric',.62)
        for z in ((353,388,442) if s>0 else (361,429)):
            bolt('Rivet',(x+s,-151.94,z),2.54,P,'Dull_solder')
    # Rubber hose, a dry compression elbow and its return flange. The
    # eight points of the joint are just picked up by the side window.
    x,z=57,413
    cyl('Cork',(x,-148.4,z),P,16.53,1.64,'Seal',40,.35)
    turn('Flange',(x,-149.9,z),P,[(0,16.32),(3.85,16.32),(4.4,15.73),
          (4.4,10.5),(4.92,9.91),(6.95,9.27),(7.1,8.52)],'Return_angle',48)
    for j in range(8):
        a=tau*j/8+.212
        bolt('Cap',(x+13.44*cos(a),-154.21,z+13.44*sin(a)),1.64,P,
             'Dull_solder' if j in (1,4) else 'Ferric')
    cyl('Union_hex',(x,-156.84,z),P,9.49,7.84,'Ferric',6,.63)
    line('Vent_elbow',[(x,-162,z),(x,-169,z),(x,-177,z-3),
         (x,-180.3,z-11),(x,-180.3,z-17)],6.96,'Dull_solder',14,4)
    cyl('Connector',(x,-180.3,394),Z,7.43,6,'Ferric',28,.39)
    line('Hose',[(57,-180.3,395),(57,-180.3,384),(66,-181.8,363),
         (91,-179,355),(125,-170,364),(142,-163,389),(149,-148,393)],
         6,'Hose',14,5)
    ring('Hose_clip',(57,-180.3,385),Z,6.72,5.78,5.84,'Return_angle',28,.29)
    cyl('Draw_screw',(51.37,-185.43,388.1),X,2.21,7.52,'Ferric',12,.4)
    bolt('Tensioner',(51.59,-185.43,388.1),1.82,(-1,0,0),'Dull_solder')
    # Loose arcs crossing at different depths, restrained at each end.
    runs=[
      (2.55,'Jacket_brown',[(22,-160,485),(49,-168,480),(96,-175,476),
         (153,-165,483),(181,-156,493),(196,-158,497)]),
      (2.15,'Jacket_olive',[(26,-161,439),(36,-173,441),(47,-171,439),(63,-166,434),
         (117,-163,426),(161,-168,432),(185,-158,447)]),
      (3.07,'Jacket_grey',[(29,-164,363),(34,-168,365),(44,-165,369),(81,-157,386),
         (114,-163,395),(139,-172,400),(170,-179,421),(191,-161,439)])]
    for r,k,pts in runs:
        line('Braided',pts,r,k,9,5)
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            n=(V(b)-V(a)).normalized()
            cyl('Strain_stop',a,n,r+1.62,10,'BlackOxide',16,.42)
    # The end of a folded service tab on waxed cotton lacing. A few
    # tenths of a millimetre of motion at the tip over the engine idle.
    p=V((46,-165.68,369.68))
    n=V((.93,.06,.354)).normalized()
    for k in (-1,0,1):
        cyl('Wax_turn',p+n*k*.85,n,3.49,.85,'Tag',14,.16)
    flag=obj('Marker',p+V((.11,-2.6,-1.4)))
    flag.rotation_euler=(.264,-.117,-.67)
    return_marker(flag)
    craft.sway(flag,'rotation_euler',1,.067,12,8)
    craft.sway(flag,'rotation_euler',2,.115,19,34)


def rule_face(mid,level):
    """Steel rule on the horizontal stay. Millimetres of carriage travel.
    Short chisel cuts in a blackened skin, with chipped ivory inlay.
    The numbered side of the scale stays clear of the folded pointer.
    """
    w=Wear('Ruler','Gunmetal')
    ridges=w.grain(1083,3,(.18,1,1))
    polish=w.photo('acg_metal009',.144,(.19,.73,.22))
    exposed=w.map(w.op('ABSOLUTE',w.z),.0048,.00629,.0,1)
    rub=w.peak(exposed,w.map(w.op('ABSOLUTE',w.x),.038,.046,.0,.84))
    w.tint(w.map(polish,.18,.72,.0,.252),'#766C54')
    w.tint(w.mul(rub,w.map(ridges,.25,.77,0,.51)),'#A49878')
    w.rough(w.map(polish,.28,.68,-.105,.083))
    w.bump(ridges,.013,.31)
    for k,hx in [('Wax','#E4E2D4'),('Old_wax','#B8B19D'),('Lacquer','#797562')]:
        M[k]=base._mat(PREFIX+k,hx,.13,.48)
    # Keep the two pins accessible. The slightly proud, blackened face
    # sheet is 0.22 deep, cut through to the metal of the carrier.
    plate('Scale',(mid,-177.27,level),rounded(94,12.8,2.37),1.64,'Ruler',.32)
    for s in (-1,1):
        screw('Rule_pin',(mid+42*s,-178.12,level),2.29 if s<0 else 2.17,P,
              mat='Zinc' if s<0 else 'Iron')
    # Width of the V is visible because some of the wax has rubbed out.
    rng=random.Random(SEED+73)
    f=[]; v=[]; inds=[]
    palette=['Ruler','Iron','Wax','Ochre','Old_wax','Lacquer','Lead']
    def pt(x,z,d):
        v.append((x,-d,z))
        return len(v)-1
    def face(indices,mat=0):
        f.append(indices); inds.append(mat)
    outer=rounded(92.9,11.76,1.84,5)
    loops=[outer]
    slots=[]
    for j in range(-HALF_DIVISIONS, HALF_DIVISIONS+1):
        major=(j%10==0)
        length=5.78 if j==0 else 5.14 if major else 3.85 if j%5==0 else 2.32
        w=.463 if j==0 else .36 if major else .29 if j%5==0 else .227
        x=j*SCALE_PITCH
        z=.64+rng.uniform(-.053,.053)
        loops.append([(x-w*.743,z-length),(x-w*.743,z),(x+w*.743,z),(x+w*.743,z-length)])
        slots.append((x,z,length,w,j))
    for loop in loops:
        for x,z in loop:pt(x,z,.214)
    for tri in tessellate_polygon([[V((x,z,0)) for x,z in loop] for loop in loops]):
        face(tuple(tri))
    for i,(x,z,length,width,j) in enumerate(slots):
        left=x-.5*width;right=x+.5*width
        top=z-.047;low=z-length+.047
        k=len(outer)+4*i
        inner=[pt(left,low,.083),pt(left,top,.083),pt(right,top,.083),pt(right,low,.083)]
        for a in range(4):
            b=(a+1)%4
            face((k+a,inner[a],inner[b],k+b),1 if a!=2 else 5)
        mat=2 if rng.random()<.739 else 4
        if j==0:mat=3
        if j in (-33,-29,-25,-24,-16,-7,9,21,26,32):
            # Discontinuous paint in a continuous channel.
            m=low+length*rng.uniform(.18,.68)
            h=length*rng.uniform(.14,.43)
            face(tuple(inner[::-1]),5 if j%2 else 1)
            if m-low>.19:
                face((pt(left,low,.13),pt(right,low,.13),
                      pt(right,m-.19,.13),pt(left,m,.13)),mat)
            if top-m-h>.17:
                face((pt(left,m+h-.11,.13),pt(right,m+h,.13),
                      pt(right,top,.13),pt(left,top,.13)),4)
        else:
            face(tuple(inner[::-1]),mat)
    for i in range(len(outer)):
        j=(i+1)%len(outer)
        face((j,i,pt(*outer[i],-.03),pt(*outer[j],-.03)),1)
    # The single-stroke pantograph alphabet used on this scale. Round
    # zeroes with almost parallel sides and a short flag on the one.
    digits={
      '0': [(-.836,.62),(-.79,1.06),(-.54,1.37),(-.177,1.5),(.225,1.5),
            (.59,1.31),(.788,.995),(.833,.62),(.833,-.56),(.775,-1.04),
            (.554,-1.36),(.178,-1.5),(-.213,-1.49),(-.63,-1.27),(-.805,-.94),(-.836,-.55)],
      '1':[(-.58,.92),(.105,1.51),(.105,-1.48)],
      '2':[(-.85,.71),(-.735,1.095),(-.446,1.385),(-.062,1.5),(.405,1.42),
           (.757,1.119),(.85,.74),(.742,.354),(-.82,-1.371),(-.82,-1.49),(.95,-1.49)],
      '3':[(-.78,1.08),(-.46,1.41),(-.089,1.5),(.411,1.38),(.703,1.09),(.738,.68),
           (.49,.278),(.07,.029),(-.33,.028),(.14,.02),(.609,-.164),(.819,-.604),
           (.726,-1.081),(.36,-1.435),(-.056,-1.507),(-.604,-1.422),(-.901,-1.055)],
      '-':[(-.64,.018),(.64,.018)]}
    for j in range(-30,31,10):
        label=str(j)
        for ix,ch in enumerate(label):
            x=j+2.65*(ix-(len(label)-1)*.5)
            z=3.051+rng.uniform(-.086,.086)
            seq=digits[ch]
            ringed=(ch=='0')
            # Slate at the edge of the tooling and ivory inside it.
            for r,d,slot in [(.294,.226,1),(.194,.265,3 if not j else 2 if j!=-30 else 4)]:
                pairs=[]
                for a,uv in enumerate(seq):
                    b=a-1 if ringed else max(0,a-1)
                    c=(a+1)%len(seq) if ringed else min(len(seq)-1,a+1)
                    vec=(V(seq[c])-V(seq[b])).normalized()
                    u,vv=uv
                    du,dv=vec.y*r,-vec.x*r
                    pairs.append((pt(x+u+du,z+vv+dv,d),pt(x+u-du,z+vv-dv,d)))
                for a in range(0 if ringed else 1,len(seq)):
                    face((pairs[a-1][0],pairs[a][0],pairs[a][1],pairs[a-1][1]),slot)
    ob=mesh('Graduation',(mid,-178.083,level),v,f,palette[0])
    for k in palette[1:]:ob.data.materials.append(M[k])
    ob.data.polygons.foreach_set('material_index',inds)
    register_strip(mid,level)


def register_strip(mid,level):
    """A dog-eared cloth flag at the setup position, with the strip pinched
    onto both sides of the rule. The pencil point stays clear of the digits."""
    w=Wear('Cloth_tape','Old_wax')
    fibre=w.grain(1447,3,(1,1,.41))
    edge=w.peak(w.map(w.op('ABSOLUTE',w.x),.00276,.00496,.031,.69),
                w.map(w.z,.00669,.00549,.039,.731))
    discolour=w.mul(edge,w.map(fibre,.24,.78,.12,.93))
    w.tint(.23,'#826437')
    w.tint(discolour,'#795534')
    w.bump(fibre,.093,.467)
    w.rough(.153)
    # Outside path in the Y-Z section, normal toward paper backing.
    path=[(-178.461,5.46,1,0),(-178.429,5.93,1,0),(-178.311,6.48,1,0),
          (-178.079,7.51,1,0),(-178.07,8.15,1,0),(-177.91,8.66,.77,-.64),
          (-177.68,8.804,-.06,-1),(-177.412,8.666,-.72,-.75),
          (-177.173,7.735,-.99,-.1),(-176.77,6.952,-.636,-.78),
          (-176.372,6.49,-.98,-.33),(-176.221,5.309,-1,0)]
    rng=random.Random(SEED+402)
    n=17
    points=[];faces=[]
    for j,(y,z,dy,dz) in enumerate(path):
        for i in range(n):
            u=i/(n-1)
            tear=(.179 if i in (0,n-1) else .019)*rng.uniform(-1,1)
            x=10*(u-.5)+tear
            loose=max(0,1-u*4.3)
            curl=max(0,min(1,(z-6.19)/1.56))
            yy=y+.035*sin(1.66*x)+.076*curl*cos(.63*x)-loose*(.56+.161*cos(z))
            zz=z+.021*x+curl*(.137*x+.082*sin(2.31*x))
            if j==0:zz+=rng.uniform(-.153,.149)+loose*.339
            if j==len(path)-1:zz+=rng.uniform(-.142,.276)
            k=len(points)
            points.extend([(x,yy,zz),(x,yy+dy*.204,zz+.204*dz)])
            if j and i:
                a=k-2*n-2
                faces.extend([(a,a+2,k,k-2),(a+1,k-1,k+1,a+3)])
            if i and j==0: faces.append((k-2,k-1,k+1,k))
            if i and j==len(path)-1: faces.append((k-2,k,k+1,k-1))
            if j and i==0: faces.append((k,k+1,k+1-2*n,k-2*n))
            if j and i==n-1: faces.append((k,k-2*n,k+1-2*n,k+1))
    a=mesh('Reference_tape',(mid-25.4,0,level),points,faces,'Cloth_tape',smooth=True)
    a.data.set_sharp_from_angle(angle=radians(62))
    line('Register',[(.513,-178.397,5.69),(.391,-178.345,6.426),
           (.23,-178.04,7.568),(.081,-178.019,8.073),(.02,-177.924,8.545),
           (-.13,-177.766,8.731)],.186,'Crimp',7,3,a)
    line('Tick',[(-.51,-178.355,6.381),(.321,-178.427,5.52),
                  (1.304,-178.32,6.663)],.169,'Lead',6,3,a)


def travel_index(car):
    """A readout for setting up the throw on the bench. The index is folded
    back from the top of the cell and runs just clear of the stationary rule
    on the transverse stay. The graduation at rest is halfway along the rule.
    """
    x,y,z=S
    a=INDEX_OFFSET
    mid=x+a
    level=z+65
    # Two half-saddles register the crossbar against the frame.
    for u in (22,190):
        box('Stay_foot',(u,-166,level),(14,14.5,22),'Bottle',1.38)
        cyl('Stay_socket',(u-7.55,-169,level),X,7.66,15.1,'Iron',28,.72)
        screw('Stay_lock',(u,-176.51,level),2.57,P,mat='Zinc',recess=True)
    for u in (mid-42,mid+42):
        ring('Split_ferrule',(u-4.9,-169,level),X,8.1,6,9.8,'Iron',32,.45)
    rule_face(mid,level)
    # Bent strip with a narrow folded-up nose. Heel fixed into the top
    # of the green plate, clear of both the optical aperture and its bevel.
    box('Index_heel',(a,37.5,55.74),(10,9.7,1.77),'Iron',.47,car)
    box('Tongue',(a,58.88,57.03),(7.78,49.84,1.27),'Woodruff',.41,car)
    screw('Index_pin',(a,37.56,57.5),2.5,Z,car,'Nickel')
    # Bent brass pointer. Align the sight line at the tip. A narrow
    # dark scribe mark meets the white lacquer at the centre of the bend.
    tip=[(-3.89,56.57),(3.89,56.57),(3.89,58.3),(.31,65.78),
         (.27,65.89),(.17,65.976),(0,66.025),(-.17,65.976),(-.27,65.89),
         (-.31,65.78),(-3.89,58.3)]
    ptr=plate('Index',(a-.311,83.4,56.8),[(x,z-56.8) for x,z in tip],1.24,'Brass',.1,car)
    ptr.rotation_euler.y=.034
    plate('Sight',(0,-.67,0),[(-2.88,1.49),(2.8,1.49),(.108,8.766),(-.12,8.766)],
          .19,'Wax',.048,ptr)
    box('Hairline',(0,-.796,5.33),(.319,.139,6.72),'BlackOxide',.064,ptr)
    for x in (-1.9,1.9):
        cyl('Staking',(x,-.714,2.265),P,.254,.136,'Old_wax',12,.051,ptr)

def scan_keys(car,cam):
    # Exact harmonic relationship with the eccentric. One key every frame
    # for the fast stroke. Shutter never samples across the time cut.
    cut=base.CUT
    switch=(cut-.7,cut-.3)
    p,q=base.SCAN_PERIOD
    for owner,path,index,keys in (
      (cam,'rotation_euler',1,(-3,*switch,880)),
      (car,'location',0,(*range(-3,cut,max(1,round(p/24))),*switch,
                         *range(cut,881,round(q/66))))):
        for f in keys:
            theta=base.scan_phase(f)
            getattr(owner,path)[index]=theta if owner==cam else .001*(S[0]+CRANK_R*sin(theta))
            owner.keyframe_insert(data_path=path,index=index,frame=f)
        base.sequence(owner)
        for fc in base.action_curves(owner.animation_data.action):
            points=fc.keyframe_points
            for j,kp in enumerate(points):
                f,val=kp.co
                if owner==cam:
                    kp.interpolation='LINEAR'
                    continue
                period=p if f<cut-.5 else q
                velocity=.001*CRANK_R*tau/period*cos(base.scan_phase(f))
                left=(f-points[j-1].co.x)/3 if j else 1/3
                right=(points[j+1].co.x-f)/3 if j+1<len(points) else 1/3
                kp.interpolation='BEZIER'
                kp.handle_left_type=kp.handle_right_type='FREE'
                kp.handle_left=(f-left,val-left*velocity)
                kp.handle_right=(f+right,val+right*velocity)
            fc.update()

# --- Upper assembly, plumbing and leads -----------------------------------

def tracker():
    # Folded optical head beneath the shared quartz. Clear bore 120 mm.
    base_z=T+168
    box('Flange',(0,0,T+7),(340,323,14),'Zinc',3.5)
    box('Turret_floor',(0,0,T+16),(289,287,13),'white',2.7)
    plate('Throat',(0,-137,base_z),rounded(289,302,9),12,'white',2,None,[circle(106,96)])
    ring('Reveal',(0,-130.8,base_z),P,108,104.5,12,'Dural',96,.5)
    for s in (-1,1):
        box('Cheek',(s*138,0,base_z),(14,265,301),'white',3.4)
        cyl('Trunnion',(s*109,0,base_z),(s,0,0),21,57,'Iron',32)
        cyl('Trunnion_cap',(s*153,0,base_z),(s,0,0),36,9,'Tool',36,.6)
        bolt('Azimuth',(s*161,0,base_z),13,(s,0,0),'Gunmetal')
        for z in (T+41,T+296):
            screw('Corner',(120*s,-142.95,z),5.5,P,mat='Dural')
    box('Tracker_back',(0,136,base_z),(289,14,302),'white',2)
    roof=T+315
    plate('Bonnet',(0,0,roof),rounded(303,297,13),18,'white',2,None,
          [circle(69,64)]).rotation_euler.x=pi/2
    normal=V((-.064,-.703,.708)).normalized()
    center=V((0,0,base_z))
    head_fittings(roof,center,normal)
    cyl('Upper_flat',center-normal*12,normal,108,12,'Mirror',96,.85)
    ring('Mirror_holder',center-normal*16,normal,117,107.5,18,'Iron',96,1.2)
    for z,d,r,ri,mat in ((8,25,88,63,'Tool'),(32,78,72,60.5,'ink'),(94,13,77,62,'Gunmetal'),
                         (105,19,76,61.5,'Iron'),(122,6,70,60.1,'Nickel')):
        ring('Telescope',(0,0,roof+z),Z,r,ri,d,mat,80,.74)
    for z in (38,72,91,115):
        ring('Stop',(0,0,roof+z),Z,77,60,2,'Tool',80,.45)
    # Ruby-coloured fitting, dark in totality.
    box('Signal_bracket',(6,144,roof+90),(93,91,8),'Dural',2)
    cyl('Flange',(6,161,roof+91),Z,39,9,'Iron',40,.8)
    turn('Ruby',(6,161,roof+98),Z,[(0,35),(5,35),(7,33),(39,33),(45,30),(47,24)],'Bakelite',40)
    box('Stay',(6,109,roof+48),(35,13,89),'Zinc',1.4)
    line('Strain_arch',ARCH,10,'Tool',16,6)

def head_fittings(roof,center,normal):
    # Fine setting of the fixed sightline. The stepped discs turn with
    # neither motor. Hand tracking was separate from interferometer scan.
    for s in (-1,1):
        side=(s,0,0)
        z=center.z
        ring('Trunnion_cover',(s*161,0,z),side,34.8,27,4,'Iron',44,.74)
        cyl('Bearing_cap',(s*165,0,z),side,23.5,7.5,'Gunmetal',48,.78)
        for j in range(4):
            a=(j+.5)*pi/2
            screw('Locking_pin',(s*165,31*cos(a),z+31*sin(a)),2.8,side,mat='Zinc')
        for yy in (-93,94):
            screw('Heel',(s*157,yy,T+14),5,Z,mat='Tool',recess=True)
        for h in (z-87,z+87):
            cyl('Face_pin',(s*106,-144,h),Y,3.8,3,'Zinc',12,.43)
    ring('Frame_shade',(0,-105.05,center.z),P,118,104.65,27,'Bottle',80,.72)
    ring('Shadow_lip',(0,-131.8,center.z),P,105.25,103.6,11.6,'Iron',80,.52)
    for j in range(8):
        a=(j+.22)*pi/4
        screw('Bonnet_set',(118*cos(a),-143,center.z+118*sin(a)),3,P,mat='Dural')
    for j in range(6):
        a=j*pi/3+.1
        screw('Throat_bolt',(80*cos(a),80*sin(a),roof+32.77),3.44,Z,mat='Iron')
    # Arch shoe and tan lacing. Individual runs are kept out of the bore.
    for sx,sy in ((-420,212),(418,188)):
        box('Clevis',(sx,sy,T+3.12),(53,70,6.4),'Zinc',1.4)
        cyl('Sleeve',(sx,sy,T+6),Z,15,24,'Iron',32,.6)
        for d in (-25,25):bolt('Arch_bolt',(sx,sy+d,T+6),4,Z,'Tool')
    box('Split_bracket',(123,-151,T+24),(25,24,12),'Seal',1.8)
    bolt('Stop',(122,-150,T+29),6,Z,'Zinc')
    ring('Lens_cap',(6,161,roof+100),Z,36,34,9,'Iron',40,.53)
    cyl('Lamp_crown',(6,161,roof+143),Z,18,4.85,'Crimp',36,.5)
    for i in range(6):
        a=i*pi/3
        cyl('Cage',(6+34*cos(a),161+34*sin(a),roof+106),Z,1,29,'Iron',10,.1)
    ring('Cage_ring',(6,161,roof+133),Z,35.1,32.4,2.2,'Iron',36,.36)
    # Blackened undercut inside the rim.
    ring('Back_rim',center-normal*16.65,normal,115,104.4,8,'Gunmetal',64,.68)

def plumbing():
    # Tube stock bent around four separate formers. Unions are built from
    # the local terminal tangent, including the flats for a spanner.
    x,y,z=D
    routes=[
        [(x,y,669),(x,y,680),(x+30,y+8,687),(-131,-96,684),(-104,-78,661),(-58,-8,640)],
        [(-377,-129,477),(-377,-129,504),(-378,-126,589),(-361,-125,618),(-352,-46,652),(-355,38,655),(-356,38,710)],
        [(-196,-240,297),(-176,-240,297),(-159,-246,292),(-149,-241,276),(-148,-206,216),(-135,-167,199)],
        [(-253,-142,207),(-253,-142,166),(-254,-173,134),(-279,-176,116),(-371,-148,114),(-390,-151,106),(-392,-168,35)]]
    assert len(routes)==N_PIPES
    for i,pts in enumerate(routes):
        r=(5.9,4.8,4.1,5.3)[i]
        line('Pipe',pts,r,('Copper','Nickel','Copper','Zinc')[i],14,7)
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            axis=(V(b)-V(a)).normalized()
            cyl('Swage',a,axis,r*1.37,16,'Zinc',20,.74)
            cyl('Union',V(a)+axis*.81,axis,r*2.16,10,'Woodruff',6,.83)

# Bends picked from the cabin still. One local jacket retained directly
# against the steel strain arch, with two thinner loom conductors beside it.
ARCH=[(-420,212,T-2),(-406,212,T+170),(-382,210,T+261),
      (-310,205,T+314),(-176,204,T+329),(182,201,T+325),(341,193,T+305),
      (397,189,T+244),(415,188,T+108),(418,188,T-1)]
def harness():
    y=V(Y)
    harness_path=[]; reds=[]; greys=[]
    for j,p in enumerate(ARCH):
        a=V(ARCH[max(j-1,0)])
        b=V(ARCH[min(j+1,len(ARCH)-1)])
        tangent=(b-a).normalized()
        normal=tangent.cross(y).normalized()
        up=normal*.619-y*.785
        aside=normal*.785+y*.619
        p=V(p)
        harness_path.append(tuple(p+up*15.7))
        reds.append(p+up*13.34+aside*8.07)
        greys.append(p+up*13.72-aside*8.05)
        if j not in (2,3,4,5,6,7,8):continue
        # The lacing cord goes flat across the two unequal diameters.
        for wind in (-1.27,.97):
            loop=[]
            for k in range(15):
                angle=pi*k/14
                loop.append(p+10.54*(cos(angle)*aside-sin(angle)*up))
            loop.extend([p-11.1*aside+13.3*up,p-10.31*aside+15.65*up])
            for k in range(9):
                angle=pi*(1-k/8)
                loop.append(p+16*up+8.79*cos(angle)*aside+6.8*sin(angle)*up)
            loop.extend([p+10.4*aside+15.3*up,p+11.04*aside+13.15*up,loop[0]])
            points=[v+tangent*wind for v in loop]
            line('Binder',points,1.21,'Lead' if j!=4 else 'Paper',7,1)
    line('Trace',reds,2.84,'red',10,6)
    line('Trace',greys,2.71,'loom',10,6)
    return harness_path

def wiring():
    x,y,z=D
    runs=[
      ('Flex',6,[(-395,-282,739),(-398,-288,753),(-258,-307,756),(-87,-293,753),(95,-241,781),(183,-170,829),(194,-107,884),(165,-56,905),(145,-54,904)]),
      ('Flex',4.1,[(91,-98,1059),(113,-104,1076),(189,-124,1031),(242,-158,859),(258,-141,739)]),
      ('loom',6,harness()),
      ('Flex',4,[(-256,-289,333),(-256,-314,328),(-262.3,-314,283),(-264,-314,272),(-265.7,-314,261),(-305,-311,214),(-354,-274,240),(-392,-225,283),(-403,-204,322),(-403,-202,343)]),
      ('testlead',4.5,[(181,-149,516),(181,-151,540),(179,-155,562),(142,-189,592),(35,-201,531),(-12,-153,524),(-55,-56,551),(-42,-39,551)]),
      ('Flex',3.5,[(-14,-108,314),(-12,-201,351),(-33,-241,363),(-85,-261,347),(-134,-231,327)]),
      ('Flex',3.2,[(-377,-202,436),(-377,-226,435),(-397,-300,381),(-338,-305,298),(-304,-303,285),(-292,-297,296),(-292,-288,296)])]
    assert len(runs)==N_CABLES
    ends=0
    for i,(mat,r,pts) in enumerate(runs):
        lead=line('Return',pts,r,mat if mat!='Flex' else 'Signal_lead',12,8)
        if i==5:lead_flex(lead)
        for a,b in ((pts[0],pts[1]),(pts[-1],pts[-2])):
            norm=(V(b)-V(a)).normalized()
            cyl('Grommet',a,norm,r*1.97,6,'Seal',20,.65)
            if ends<N_TERMINALS:
                cyl('Compression',V(a)+norm*5,norm,r*1.66,8,'Zinc',12,.43)
                cyl('Boot',V(a)+norm*12,norm,r*1.27,8,'Crimp' if ends in (1,6,8) else 'Flex',20,.46)
                ends+=1

def build():
    global C, ROOT, randoms, BITS
    C=bpy.data.collections.new('LONDON')
    bpy.context.scene.collection.children.link(C)
    ROOT=None
    ROOT=obj('Station')
    ROOT.location=(base.QMC,0,0)
    randoms=random.Random(SEED)
    BITS={}
    make_finishes()
    green_enamel()
    first_surface()
    mill_marks()
    clip_surface()
    cell_metals()
    shaft_finish()
    polished_guides()
    cabinet_finish()
    cryo_finish()
    spin_finish()
    chassis()
    tracker()
    guard()
    cryostat()
    splitter()
    beam_detail()
    drive_wiring()
    reflected_stay()
    slide_bed()
    oil_lips()
    stop_collars()
    stop_faces()
    car=carriage()
    scan_keys(car,crank())
    plumbing()
    wiring()
    bulkhead()
    travel_index(car)
    bench_return()
    BITS.clear()
