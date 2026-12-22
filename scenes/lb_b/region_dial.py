"""DIAL | southeast return of the elm press, One more portion. All units metres.
Working datum for the cabinet is its south face at the height of the radio shelf.
+x right across S2, +y into the cupboard. No changes to cameras or lights.

Round two updates
    old_leaves, antenna, reading_glasses, measuring_set and coin_keep add
    the small props in the landing frame. scale_and_controls, grille_patch,
    tack_scars, braided_lead, sewing_tin, check_tag and jar_finish are the
    close surface pass. rising_draught animates their neighbours.

Construction guide
    build and dress contain the assembly order. Add individual parts in dress
    before batch_hardware. stage uses world metres. radio and day are the
    shared parents, and take coordinates relative to their own survey origins.

    calendar reparents all original marks. LIFT times the hinge. curling and
    page_space keep sheet and ink in register. Change their bend together.
    slip and keys contain the receipt motions. keyring owns the cotton tie.

    receiver, calibration, bow_grille and bakelite_polish augment shared.radio.
    The single emissive remains in the factory scale. Do not double the glass.
    stores holds the ledge and bench placement tables. For the shadow below
    the board see drying_rail. wall_return extends to the rear survey cut.

    cabinet_patina, paper_age and bakelite_polish pack generated fields with
    independent seeds. No external data. The helpers line and batch_hardware
    combine repeated passive geometry in parent space. Move the whole parent
    or edit its placement before batching.
"""
import math, random
from math import sin, cos, pi, tau, radians as rad
import bpy
from mathutils import Vector
import base, shared as s

SEED = 861809
N_SLIPS, N_TINS, N_COILS, N_NAILS, N_DUST = 5, 3, 11, 14, 14
N_PACKETS, N_JARS, N_CELLS = 5, 3, 2
N_HANKS, N_BOBBINS = 5, N_COILS-5
N_BANDS, N_CLIPS, N_KEYS = 8, 2, 2
N_TACK_HOLES, N_CHIPS, N_PODS = 3, 5, 4
N_HINGES, N_CATCHES, N_BACK_CORNERS = 6, 3, 4
N_AERIAL_TURNS, N_LEAD_TURNS, N_SPLICE_TURNS = 5, 4, 6
SEED_WOOD, SEED_PRINT, SEED_BAKELITE = SEED+13, SEED+9, SEED+21
# Frame, angle of lift from vertical. Undercurrent, two gusts then a slackening.
LIFT = [(1,2),(8,5),(13,.5),(22,0),(28,8),(32,2),(37,4),(45,0),
        (56,1),(63,11),(68,2),(72,4),(78,0),(82,3),(88,17),(91,12),
        (96,1),(99,4),(105,18),(109,12),(111,14),(116,1),(119,3),(122,0)]
P='DIAL_'
O=(0,0,0)
SOUTH=(pi/2,0,0)
WEST=(0,-pi/2,0)
CX,CY,CZ=base.CUPBOARD_POS
FACE=CY-base.CUPBOARD_SIZE[1]/2
SILL=base.RADIO_POS[2]
TOP=CZ+base.CUPBOARD_SIZE[2]/2
LOW=base.BENCH_TOP
WALL=base.HALF_ROOM

def build():
    global coll, rng, press, radio, day, stage, strands
    strands={}
    rng=random.Random(SEED)
    coll=bpy.data.collections.new('DIAL')
    bpy.context.scene.collection.children.link(coll)
    stage=s._obj(P+'store',None,O,O,None,coll)
    press=s.cupboard(prefix=P+'press_',collection=coll)
    radio=s.radio(prefix=P+'set_',collection=coll)
    day=s.calendar(prefix=P+'date_',collection=coll)
    bpy.data.materials[P+'set_station dial'].name=P+'EMIT_station dial'
    for ob in press.children:
        if 'mount' in ob.name: ob.location.x-=.002
    calendar()
    dress()
    for ob in coll.objects:
        if ob.animation_data and ob.animation_data.action:
            ob.animation_data.action.name=ob.name+' breeze'

def calendar():
    # Pivot the entire marked sheet about the tear line. curling() rebuilds
    # the lower tab into one full sheet, bending the original ink along with it.
    flap=bpy.data.objects[P+'date_flap']
    flap.location.z=.1525
    for ob in list(day.children):
        if ob.name.startswith((P+'date_sheet', P+'date_print', P+'date_numeral')):
            ob.parent=flap
            ob.location-=flap.location
    for f,deg in LIFT:
        flap.rotation_euler.x=-rad(deg)
        flap.keyframe_insert('rotation_euler',index=0,frame=f)
    for fc in flap.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.handle_left_type=kp.handle_right_type='AUTO_CLAMPED'

def dress():
    palette()
    cupboard()
    electrics()
    for p in [(1.16,3.291,False),(1.159,3.26,True)][:N_CELLS]:
        cell(*p)
    ledger()
    pencil()
    matchbox()
    chits()
    stores()
    receiver()
    curling()
    abrasion()
    dust()
    cabinet_patina()
    keyring()
    wall_return()
    paper_age()
    calibration()
    bow_grille()
    drying_rail()
    bakelite_polish()
    spare_wire()
    old_leaves()
    antenna()
    reading_glasses()
    measuring_set()
    coin_keep()
    scale_and_controls()
    grille_patch()
    tack_scars()
    braided_lead()
    rising_draught()
    sewing_tin()
    check_tag()
    jar_finish()
    batch_hardware()

def pigment(n,h,r=.48,metal=0,g=54,wear=None,coat=0,d=.00024,st=(1,1,1),v=.4):
    return s._mat(P+n,h,r,metal,g,d,st,wear,coat,v)

def palette():
    global m
    m=dict(
        black=pigment('Vulcanised flex','#27201E',.45,g=90),
        iron=pigment('Blued strap iron','#47494A',.47,.64,35,'#994723'),
        rust=pigment('Hematite','#8A4221',.71,.23,53,'#391E13',d=.00078),
        gold=pigment('Worn spun brass','#BC9155',.31,.74,69,'#5C5437'),
        tin=pigment('Tin plate','#AAACA5',.29,.78,88,'#784725'),
        copper=pigment('Copper varnish','#A84C22',.27,.55,45,'#453020',.32),
        milk=pigment('Crackle glaze','#D5C6A6',.26,g=38,wear='#836542',coat=.33),
        green=pigment('Jade enamel','#366459',.36,.25,49,'#63321F',.32),
        ochre=pigment('Yellow enamel','#C38831',.36,.18,44,'#5A392B',.25),
        blue=pigment('Prussian blue','#314660',.39,.27,68,'#714936',.21),
        red=pigment('Oxide red','#91362A',.42,.15,60,'#9F7147',.13),
        cocoa=pigment('Black tea','#472518',.26,.1,28,'#845638',.5),
        stone=pigment('Celadon','#78836C',.33,g=32,wear='#94704D',coat=.35),
        amber=pigment('Amber stoneware','#97511E',.24,g=31,wear='#613419',coat=.48),
        twine=pigment('Sisal','#BE985F',.86,g=170),
        kraft=pigment('Unbleached paper','#AD7A48',.76,g=41,wear='#694D33'),
        straw=pigment('Straw paper','#C9AA72',.84,g=61),
        white=pigment('Receipt paper','#DAD1B9',.83,g=37,wear='#C3AE7E',v=.17),
        faded=pigment('Carbon copy','#8AA299',.91,g=29,wear='#A79767',v=.21),
        ink=pigment('Copy pencil','#404347',.79,g=182),
        rubber=pigment('Perished latex','#B87840',.63,g=71),
        dust=pigment('Ash','#A58861',.97,g=0),
        heart=pigment('Raw elm','#AA7147',.69,g=42,st=(.2,3,4)),
        crack=pigment('Split','#2E1C16',.89,g=17),
        rail=pigment('Dark shellac','#583422',.49,g=11,wear='#AB693C',st=(.33,4,5),v=.69),
        upright=pigment('Walnut stain','#5B3723',.47,g=18,wear='#975538',st=(4,2,.21),v=.62),
        sack=pigment('Hemp','#978562',.9,g=75,wear='#6D5C3E',d=.00085)
    )

def material(c):
    return m[c] if isinstance(c,str) else c

def group(n,pos,a=0,par=None):
    return s._obj(P+n,None,pos,(0,0,a),par or stage,coll)

def box(n,c,p,sz,b=.001,rot=O,par=None,segments=2):
    ob=s._box(P+n,par or stage,material(c),p,sz,b,rot)
    if b: ob.modifiers[0].segments=segments
    return ob

def cyl(n,c,p,r,h,rot=O,par=None,N=16):
    return s._disc(P+n,par or stage,material(c),p,r,h,rot,N)

def turned(n,c,p,profile,rot=O,par=None,N=32,warp=None):
    return s._turn(P+n,profile,[material(t) for t in c.split()],p,rot,par or stage,N=N,warp=warp)

def line(n,c,pts,r=.001,loop=False,par=None,roundness=0):
    # One spline per strand, one curve object per related family.
    if n in ['mains lead','set feed','aerial wire','fabric supply','supply loop','trailing cotton','bookmark ribbon','bow tail']:
        pts=drape(pts,5)
    key=(n,par or stage,roundness)
    mat=material(c)
    if key not in strands:
        ob=s._wire(P+n,par or stage,mat,pts,r,loop)
        ob.data.bevel_resolution=roundness
        strands[key]=ob
        return ob
    ob=strands[key]
    data=ob.data
    poly=data.splines.new('POLY')
    poly.points.add(len(pts)-1)
    for pt,p in zip(poly.points,pts):
        pt.co=(*p,1)
        pt.radius=r/data.bevel_depth
    poly.use_cyclic_u=loop
    if mat.name not in data.materials: data.materials.append(mat)
    poly.material_index=data.materials.find(mat.name)
    return ob

def hoop(n,c,p,r,th=.001,par=None,N=28):
    x,y,z=p
    return line(n,c,[(x+r*cos(i*tau/N),y+r*sin(i*tau/N),z) for i in range(N)],th,True,par)

def mesh(n,c,v,f,p=O,par=None,smooth=False):
    return s._mesh(P+n,v,f,material(c),p,O,par or stage,coll,smooth)

def scroll(n,c,p,fx,r=.001,steps=32,loop=False,par=None):
    return line(n,c,[Vector(p)+Vector(fx(j/steps)) for j in range(steps+int(not loop))],r,loop,par)

def fastener(x,y,z,r=.005,brass=False,par=None):
    # South facing slot head, age of each piece visible in the washer.
    cyl('cup washer',rng.choice(['rust','iron','iron','tin']),(x,y-.00065,z),1.44*r,.0016,SOUTH,par,14)
    cyl('cheese head','gold' if brass else 'tin',(x,y-.0021,z),r,.0027,SOUTH,par,14)
    box('slot','crack',(x,y-.00355,z),(1.65*r,.00046,.00148),0,(0,rng.random()*pi,0),par)

def cupboard():
    # Recess the factory core by 7 mm on its return only. Flush tongued boards
    # now meet the back of the calendar at the original surface.
    body=bpy.data.objects[P+'press_body']
    for v in body.data.vertices:
        if v.co.y<0: v.co.y+=.007
    edges=[1.095,1.213,1.355,1.477,1.626,1.785]
    for i,h in enumerate(['#563724','#875738','#513528','#774C2C','#62412E']):
        l,r=edges[i:i+2]
        if i in (1,3): l+=.0012
        wood=pigment('Elm return '+str(i),h,.54,g=12+i,wear='#96623E',st=(4,2,.34),v=.68,d=.00058)
        box('tongued panel',wood,((l+r)/2,FACE+.0042+rng.uniform(-.0003,.0003),CZ),(r-l-.0016,.0083,1.092),.0013)
    for x in (1.111,1.769):
        box('pinned stile','upright',(x,FACE-.003,CZ),(.027,.012,1.08),.002)
        box('beaded arris','heart',(x+(.011 if x<CX else -.011),FACE-.009,CZ),(.002,.0025,1.064),.00085)
    for z in (1.109,2.169):
        box('cross rail','rail',(CX,FACE-.003,z),(.635,.012,.036),.002)
        box('rail quirk','crack',(CX,FACE-.009,z+.009),(.63,.002,.002),.00065)
        for x in (1.135,1.746):
            fastener(x,FACE-.009,z,.0048)
    for x in (1.173,1.293,1.412,1.548,1.695,1.147,1.727)[:N_NAILS//2]:
        for z in (1.081,2.194):
            cyl('clout',rng.choice(['iron','rust','tin']),(x+rng.uniform(-.004,.004),FACE-.0088,z+rng.uniform(-.008,.008)),rng.uniform(.003,.005),.002,SOUTH,N=12)
    # Small interior doors wrap onto the south return with straps.
    for i,z in enumerate((1.30,1.64,1.98)[:N_CATCHES]):
        for side in (-1,1):
            if i*2+int(side>0)>=N_HINGES: continue
            zz=z+side*(.111+.002*i)
            box('hinge strap','iron',(1.104,FACE-.011,zz),(.046,.005,.031),.002,(0,.019*sin(zz*47),0))
            box('short hinge wing','iron',(1.075,FACE+.028,zz),(.004,.072,.031),.0009)
            cyl('hinge barrel','rust' if side==-1 else 'iron',(1.078,FACE-.011,zz),.007,.043,N=14)
            for d in (-1,1):
                cyl('pin','rust' if i else 'gold',(1.078,FACE-.011,zz+.022*d),.0057,.005,N=12)
            for x in (1.093,1.116):
                fastener(x,FACE-.0135,zz,.0039)
        box('catch escutcheon','iron',(1.0755,3.417,z),(.003,.038,.066),.0013)
    bpy.data.objects[P+'press_radio shelf'].data.materials[0]=m['rail']
    for x in (1.21,1.67):
        box('shelf strap','iron',(x,FACE-.012,1.210),(.048,.007,.151),.002)
        box('strap return','iron',(x,3.269,1.2855),(.048,.152,.006),.0012)
        for dx in (-.018,.018):
            line('arched gusset','iron',[(x+dx,3.347,1.153),(x+dx,3.324,1.222),(x+dx,3.278,1.264),(x+dx,3.203,1.284)],.004)
        fastener(x,FACE-.0155,1.147)
        fastener(x,3.192,1.301,.0047,True)
    box('pulled shim','heart',(1.67,3.222,1.285),(.036,.106,.005),.0006,(-.053,0,.18))
    # A shallow ledge above the bound edge, short enough to let light rake it.
    box('sundry ledge','rail',(CX,3.299,1.996),(.636,.128,.019),.003)
    for x in (1.155,1.71):
        box('shelf cleat','upright',(x,3.325,1.962),(.037,.071,.051),.002)
        fastener(x,3.2895,1.965,.005)
    for x in (1.144,1.306,1.558,1.733):
        fastener(x,3.235,1.996,.0034,True)
    for x,z,l in [(1.139,1.79,.045),(1.681,1.915,.028),(1.594,1.542,.012)][:N_TACK_HOLES]:
        cyl('missed tack','crack',(x,FACE-.0005,z),.0034,.0014,SOUTH,N=10)
        line('old bleed','rust',[(x,FACE-.0006,z),(x+.0008,FACE-.0006,z-l*.47),(x+.0002,FACE-.0006,z-l)],.00092)

def electrics():
    # Side feed to the outlet on the return. Old cotton flex, porcelain cleats.
    x,y,z=1.678,FACE,1.818
    cyl('ebonised pattress','crack',(x,y-.009,z),.064,.018,SOUTH,N=40)
    turned('ceramic tap','milk iron',(x,y-.017,z),
         [(0,0),(.051,0),(.054,.004),(.054,.009),(.052,.012),(.047,.014),
          (.046,.022),(.042,.028),(.039,.028,1),(.038,.027),(.037,.028),(.036,.029),(0,.029)],SOUTH,N=40)
    for h in (-1,1):
        fastener(x+h*.031,y-.046,z,.0034)
        box('pin channel','black',(x+h*.009,y-.0466,z+.019),(.004,.001,.011),.0004)
    turned('two pole plug','black iron',(x,y-.046,z-.010),
           [(0,0),(.022,0),(.023,.003),(.022,.007),(.019,.009),(.018,.025),
            (.016,.029),(.013,.032),(.009,.033,1),(.008,.039),(.007,.044),(0,.044)],SOUTH,N=28)
    for j in (-1,1):
        line('fabric supply','straw' if j==1 else 'black',
            [(x+.052,3.351,z+j*.006),(1.748,3.349,z+.005+j*.006),
             (1.764,3.322,z+.028+j*.006),(1.780+j*.005,3.285,z+.082),(1.785+j*.005,3.261,2.072),
             (1.783+j*.005,3.213,2.324),(1.787+j*.005,3.191,base.HIGH_LINE-.004)],.0038,roundness=1)
    for a,b in [(3.274,1.98),(3.228,2.247),(3.195,2.57)]:
        box('porcelain saddle','milk',(1.785,a,b),(.029,.053,.029),.005)
        for dy in (-.018,.018):
            cyl('saddle bolt','iron',(1.77,a+dy,b),.0045,.006,WEST)
    line('mains lead','black',[(x,3.272,z-.010),(x,3.251,1.806),(x+.008,3.239,1.792),
         (1.704,3.235,1.768),(1.730,3.244,1.734),(1.74,3.26,1.693),
         (1.733,3.289,1.626),(1.708,3.304,1.578),(1.68,3.305,1.567)],
         .004,roundness=1)
    # Loop spare length on an old nail. Centre shifted on each turn.
    for j in range(N_LEAD_TURNS):
        # One turn has worked loose. It sags outwards below the binding.
        def turn(t):
            a=t*tau
            u=(1+cos(a))*.5
            return ((.052-j*.0019)*sin(a)+.006*u*sin(2*a+j)+.008*(j==1)*u,
                    .0038*cos(2*a+.53*j)-.006*(j==0)*u,
                    -(.072-j*.003)*cos(a)-u*u*(.018 if j==1 else .003))
        scroll('slack flex','black',(1.675-.004*j,3.306+j*.008,1.638+j*.003),
                turn,.00385,42,True)
    cyl('peg','iron',(1.67,3.324,1.701),.004,.076,SOUTH)
    cyl('peg head','rust',(1.67,3.284,1.701),.009,.006,SOUTH)
    for i in range(3):
        scroll('tie over cord','twine',(1.726,3.318,1.631+i*.0026),
            lambda t:(.014*sin(t*tau),.021*cos(t*tau),.003*cos(t*tau)),.00125,18,True)
    line('set feed','black',[(1.668,3.33,1.572),(1.64,3.325,1.565),(1.605,3.322,1.538),
         (1.587,3.30,1.50),(1.58,3.30,1.455),(1.567,3.30,1.409)],.004,roundness=1)
    for i in range(N_SPLICE_TURNS):
        cyl('frayed splice','blue' if i in (1,2,4) else 'iron',
          (1.630-i*.0032,3.324,1.557-i*.00247),.0066+rng.random()*.0013,.005,(0,.93+rng.random()*.12,.066),N=12)
    # String antenna arcs up the left side to a pair of old insulators.
    line('aerial wire','copper',[(1.254,3.302,1.451),(1.24,3.304,1.481),(1.215,3.302,1.505),
            (1.167,3.294,1.52),(1.148,3.305,1.588),(1.134,3.326,1.713),(1.124,3.329,1.918),
            (1.104,3.327,2.12),(1.153,3.32,2.273),(1.27,3.339,2.36),(1.49,3.349,2.459),(1.704,3.366,2.57),
            (1.78,3.532,2.627)],.00175,roundness=1)
    for xx,zz in [(1.134,1.713),(1.104,2.12)]:
        cyl('cleat neck','milk',(xx,3.339,zz),.008,.042,SOUTH)
        cyl('cleat flange','milk',(xx,3.317,zz),.013,.007,SOUTH)
        fastener(xx,3.313,zz,.0042)
    for j in range(N_AERIAL_TURNS):
        scroll('aerial tie','copper',(1.182+j*.002,3.308-.0028*j,1.529),
            lambda t:((.034+.002*j)*cos(t*tau),.003*sin(t*tau),(.056-.002*j)*sin(t*tau)+.007*cos(t*tau)),.0015,28,True)
    cyl('wire peg','iron',(1.187,3.327,1.577),.004,.067,SOUTH)
    cyl('wire peg cap','gold',(1.187,3.292,1.577),.008,.005,SOUTH)
    for j in range(3):
        scroll('aerial knot','straw',(1.223,3.302,1.535+.003*j),
                lambda t:(.01*cos(t*tau),.012*sin(t*tau),0),.00125,16,True)
    # Spare rubber bands hang free beside the paper. Age gives each a different shape.
    cyl('rubber peg','tin',(1.253,3.339,1.652),.003,.047,SOUTH)
    cyl('rubber peg cap','gold',(1.253,3.314,1.652),.006,.004,SOUTH)
    for i in range(N_BANDS):
        ll=rng.uniform(.050,.073)
        w=rng.uniform(.009,.022)
        skew=rng.uniform(-.013,.013)
        scroll('rubber band','rubber' if i%3 else 'red',(1.253,3.32+i*.0029,1.656-ll),
            lambda t:(w*sin(t*tau)*(1-.36*cos(t*tau))+skew*(1-cos(t*tau))*.5,
                      .004*sin(2*t*tau+i),ll*cos(t*tau)),.0013,26,True)

def cell(x,y,turned_over=False):
    # Zinc-carbon D cells. One lying on its side with its positive end forward.
    g=group('dry cell',(x,y,SILL+(.01665 if turned_over else 0)),.39 if turned_over else -.21)
    if turned_over: g.rotation_euler.x=pi/2
    turned('lacquered cell','blue tin red straw' if turned_over else 'red tin blue straw',O,
        [(0,0,1),(.014,0,1),(.016,.001,1),(.0167,.003,0),(.0167,.012,3),
         (.0167,.015),(.0167,.017,3),(.0167,.018,2),(.0167,.049,3),
         (.0167,.051),(.0167,.055,1),(.0167,.057,1),(.015,.058,1),(0,.058)],par=g,N=28)
    cyl('pressed anode','black',(0,0,.058),.009,.0016,par=g)
    cyl('terminal','tin',(0,0,.0595),.0048,.0045,par=g)
    for i in range(4):
        ang=i*pi/2
        box('positive mark','milk',(.01655*sin(ang),-.01655*cos(ang),.043),(.007,.0007,.0015),0,(0,0,ang),g)
        box('positive mark','milk',(.01655*sin(ang),-.01655*cos(ang),.043),(.0014,.0007,.007),0,(0,0,ang),g)

def matchbox():
    g=group('matches',(1.214,3.272,SILL),-.246)
    box('match sleeve','straw',(0,0,.008),(.039,.057,.016),.0006,par=g)
    box('red square','red',(0,0,.0161),(.034,.052,.0005),.0002,par=g)
    box('strike powder','rust',(-.0194,0,.008),(.001,.049,.011),.0004,par=g)
    box('open tray','heart',(0,-.012,.002),(.035,.056,.003),.0004,par=g)
    box('veneer lip','kraft',(0,-.04,.007),(.035,.002,.013),.0004,par=g)
    for j in range(6):
        x=-.013+j*.005
        box('match stem','straw',(x,-.027,.008),(.002,.019,.002),0,par=g)
        cyl('sulphur','red',(x,-.036+rng.random()*.003,.008),.0019,.005,SOUTH,g,N=8)

def ledger():
    g=group('accounts',(1.664,3.254,SILL),.104)
    box('stitched pages','straw',(0,0,.013),(.148,.097,.022),.002,par=g)
    for j in (0,.024):
        box('book cloth','blue',(0,0,j+.0015),(.154,.101,.003),.001,par=g)
    box('rounded spine','blue',(-.075,0,.0135),(.009,.101,.026),.004,par=g)
    for j in range(6):
        box('signature','white',(.001,-.0485,.004+j*.003),(.143,.0015,.0016),.00034,par=g)
    line('bookmark ribbon','red',[(.028,-.04,.014),(.028,-.061,.013),(.026,-.07,-.002),(.022,-.075,-.016)],.0024,par=g)
    return g

def pencil():
    g=group('carpenter pencil',(1.617,3.211,SILL+.031),.155)
    ob=turned('pencil','ochre straw ink green',O,[(0,0,3),(.0044,0,3),(.0044,.009),(.0044,.071,1),
           (.0011,.084,2),(.00036,.087,2),(0,.087)],(0,pi/2,0),g,N=6)
    for f in ob.data.polygons: f.use_smooth=False

def keys(ob,name,fn,frames):
    """Relative key defined in local space, no simulation or runtime script."""
    if not ob.data.shape_keys:
        ob.shape_key_add(name='Rest')
        ob.data.shape_keys.name=ob.name+' folds'
    k=ob.shape_key_add(name=name,from_mix=False)
    for p in k.data: p.co=fn(*p.co)
    for f,strength in frames:
        k.value=strength
        k.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=ob.name+' gusts'
    return k

def slip(i,x,z,w,h,y,angle,c,layer):
    # A ruled carbon copy. Lines, ticks and paper share the same deformation.
    # u,v are fractional width and length. v=0 at the nail.
    nx,nz=12,24
    verts=[]; faces=[]; ids=[]
    def quad(q,idx=0):
        faces.append(q); ids.append(idx)
    def surface(u,v,d=0):
        b=max(0,(v-.76)*4.1667)
        bend=b*b*(.0015+.0054*layer+.006*layer*u**4)
        crease=max(0,(v+u*.46-1.321)/.139)
        yy=-.0025*v-.00105*v*sin(8*u+1.6*v+i)-bend-(.001+.007*layer)*crease
        return ((u-.5)*w,yy-d,-h*v+bend*.2+.008*crease)
    for j in range(nz+1):
        for a in range(nx+1):
            u,v=a/nx,j/nz
            if j==nz:
                v+=rng.uniform(-.007,.007)
                if a==3 and i%2==0: v-=.037
            verts.append(surface(u,v))
            n=len(verts)-1
            if a and j: quad((n-nx-2,n-1,n,n-nx-1))
    def stroke(points,width,idx=1):
        for j,(u,v) in enumerate(points):
            u0,v0=points[max(0,j-1)]
            u1,v1=points[min(len(points)-1,j+1)]
            ang=math.atan2((v1-v0)*h,(u1-u0)*w)
            dx,dy=width*sin(ang)/w*.5,-width*cos(ang)/h*.5
            verts.extend([surface(u+dx,v+dy,.00043+idx*.00014),surface(u-dx,v-dy,.00043+idx*.00014)])
            n=len(verts)-1
            if j: quad((n-3,n-2,n,n-1),idx)
    for j in range(8):
        v=.19+.081*j
        # The smaller slip is a different pad. Its red rules are printed
        # on thin blue stock and the quantities written in harder pencil.
        if i!=4 or j%2==0:
            stroke([(.067+.087*k,v) for k in range(11)],.00099 if i==4 else .00069,3 if i==4 else 2)
        if rng.random()<.18: continue
        for a in range(rng.randint(1,3)):
            u=.129+.226*a+rng.uniform(-.018,.018)
            stroke([(u+k*.012+rng.uniform(-.015,.015),v-rng.uniform(.014,.063)) for k in range(rng.randint(6,15))],rng.uniform(.00098,.0023)*(1.27 if i==4 else 1))
        for a in range(rng.randint(1,3)):
            u=.785+.047*a
            stroke([(u-.018,v-.042),(u+.008,v-.064),(u-.003,v-.015)],.0011)
    for u in (.06,.73,.94):
        stroke([(u,.102+.043*k) for k in range(19)],.00068,2)
    if i==4:
        for k in range(2):
            u=.19+.014*k
            v=.172
            stroke([(u,v),(u+.04,.858)],.0011,3)
        # Ragged square of an ink chop overlapping one blue rule.
        stroke([(.28,.743),(.517,.736),(.524,.884),(.287,.893),(.28,.743)],.00213,3)
        for u in (.32,.353,.41,.471):
            stroke([(u,.76),(u+.01,.806),(u+.019,.876)],.0026,3)
    for r in (() if i==4 else (.79,1)):
        stroke([(.673+r*.114*cos(tau*k/22),.788+r*.058*sin(tau*k/22)) for k in range(23)],.0011,3)
    ob=mesh('tear off chit '+str(i),c,verts,faces,(x,y,z),smooth=True)
    for color in ['ink','faded','red']: ob.data.materials.append(m[color])
    ob.data.polygons.foreach_set('material_index',ids)
    ob.rotation_euler.y=angle
    solid=ob.modifiers.new('Stock','SOLIDIFY')
    solid.thickness=.00021
    # Gusts shared with page. The outer carbon lifts furthest.
    times=[(f+(2 if i>2 else -1)+.36*layer,max(0,min(1,(d/18)**.83*(1+.14*sin(3*i+f))))) for f,d in LIFT]
    def curl(a,b,c):
        v=max(0,-c/(.213 if i<3 else .132))
        amount=(.067+.153*layer+.083*(a/w+.5))*v**1.94
        return a+.0008*v*v,b-h*amount,c+h*amount**2*.75
    keys(ob,'Scoop',curl,times)
    if i in (2,4):
        def tremble(a,b,c):
            wgt=max(0,-c/h)**3.9
            side=(a/w+.5)
            return a+.002*wgt,b-wgt*(.014+.012*side),c+wgt*(.008+.012*side)
        # Flexible outer corners respond faster than the mass of the sheet.
        pulse=[(1,0),(8,.3),(11,.1),(15,.39),(19,.04),(30,.7),(34,0),(40,.27),
              (48,.15),(57,0),(63,.6),(66,.4),(68,.7),(73,.2),(80,0),(85,.35),
              (88,.95),(91,.31),(94,.63),(98,.02),(103,.65),(106,.91),(108,.27),
              (111,.75),(114,.9),(117,.04),(121,.31)]
        keys(ob,'Flutter',tremble,[(f+(-1 if i==2 else 2),d) for f,d in pulse])

def clip(x,z):
    # Stamped spring steel clip with a finger loop.
    col='gold' if x<CX else 'iron'
    cyl('clip peg','iron',(x,3.343,z+.018),.004,.040,SOUTH)
    cyl('peg top','tin',(x,3.321,z+.018),.007,.005,SOUTH)
    scroll('clip eye',col,(x,3.328,z+.011),
            lambda t:(.011*sin(tau*t),.002*cos(tau*t),.016*cos(tau*t)),.0025,20,True)
    box('clip spring','iron',(x,3.338,z-.003),(.034,.018,.013),.0023)
    box('clip wing',col,(x,3.333,z-.008),(.046,.006,.024),.0016,(-.29,0,0))
    cyl('spring pin','tin',(x,3.329,z),.0032,.051,(0,pi/2,0))
    cyl('rolled jaw',col,(x,3.336,z-.019),.0034,.05,(0,pi/2,0))
    for sign in (-1,1):
        cyl('clip rivet','tin' if col=='gold' else 'rust',
             (x+sign*.015,3.329,z-.005),.00216,.0023,SOUTH,N=10)
        scroll('clip coil','iron' if col=='gold' else 'tin',(x+sign*.011,3.329,z),
            lambda t:(sign*.010*t,.0044*cos(tau*t*4),.0044*sin(tau*t*4)),.00118,35)

def chits():
    for i,args in enumerate([
        (1.213,1.901,.108,.213,3.355,-.115,'kraft',0),
        (1.213,1.901,.087,.206,3.351,.073,'faded',1),
        (1.213,1.901,.098,.171,3.347,-.058,'white',2),
        (1.691,1.526,.104,.121,3.355,.205,'white',0),
        (1.691,1.526,.078,.132,3.349,-.096,'faded',1)
        ][:N_SLIPS]): slip(i,*args)
    for args in [(1.213,1.894),(1.691,1.518)][:N_CLIPS]:
        clip(*args)
    # Shimming the left foot with a folded scrap. A corner hangs over the lip.
    for i in range(3):
        box('folded receipt','white' if i!=1 else 'straw',(1.294,3.224,SILL+.00038+i*.00068),(.059,.077,.0007),.00018,(0,0,-.19+.018*i))
    v=[];f=[];idx=[]
    # Pulled askew and worn right through one corner. Keep the ruled edge
    # registered with the flexing receipt by assigning colours per face.
    path=[(3.204,.00193),(3.193,.0023),(3.19,.0013),(3.187,-.004),
          (3.186,-.007),(3.185,-.0084),(3.184,-.011),(3.183,-.012),
          (3.182,-.015),(3.18,-.019)]
    for j,(y,z) in enumerate(path):
        for k in range(26):
            u=k/25
            t=(j/9)**2
            a=1.284+.058*(u-.5)+t*.0016
            b=y-.00121*t*sin(15*u+t)-.0039*t*u**5
            h=SILL+z+.003*t*(.6-u)+t*.0011*sin(4.8*u)
            if j==9:
                h+=.00051*cos(k*2.7)+.0026*(k in (3,21))+.00278*u**7
            v.append((a,b,h))
            n=len(v)-1
            if k and j:
                f.append((n-27,n-26,n,n-1))
                idx.append(2 if k==20 else (1 if j in (5,7) else 0))
    ob=mesh('frayed dog ear','white',v,f,smooth=True)
    for color in ('faded','red'):ob.data.materials.append(m[color])
    ob.data.polygons.foreach_set('material_index',idx)
    ob.modifiers.new('Fold','SOLIDIFY').thickness=.00045

LEDGE=1.996+.019/2
def canister(x,y,z,r,h,col,accent,angle,tea=False):
    g=group('tea caddy' if tea else 'enamel tub',(x,y,z),angle)
    # Rolled seams with exposed tin. Offset lid and a narrow band of unfaded enamel.
    def deform(a,b,phi,j):
        dent=max(0,cos(phi+1.8))**27*sin(pi*b/h)**4
        return a-.0042*dent+.00043*sin(3*phi+.3)*sin(b/h*pi),b
    body=turned('pressed body',col+' tin '+accent+' iron',O,[
         (0,0,3),(r-.002,0,1),(r,.001,1),(r,.003,1),(r-.0015,.005),
         (r-.0015,.008,2),(r-.0015,.011),(r-.0015,h*.56),(r-.0015,h-.019,2),
         (r-.0015,h-.016),(r-.0015,h-.012,3),(r-.003,h-.009,3),(0,h-.009)],par=g,N=40,warp=deform)
    if col=='green':
        # Remove the closed underside of the lid from the top wall of the can.
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(body.data)
        bmesh.ops.delete(bm,geom=[pt for pt in bm.verts if pt.co.z>h-.01 and pt.co.xy.length<.001],context='VERTS')
        bm.to_mesh(body.data)
        bm.free()
        tools_in_tin(g,h,r)
        return
    turned('lever lid',col+' tin '+accent+' iron',(0,0,h-.012),
         [(0,0,3),(r,0,3),(r+.001,.0015,1),(r+.0015,.0025,1),(r+.001,.004),
          (r,.005),(r,.01,2),(r-.002,.012,2),(r-.005,.012),(r-.007,.01),(0,.01)],
          (.01,-.008,0),g,N=36)
    if col=='milk':
        cyl('lid handle','black',(0,0,h+.003),.009,.01,par=g)
    if tea or col in ('milk','blue'):
        flower(g,r-.0012,h*.455,.017 if tea else .030,accent)
    if not tea: can_paint(g,r,h,col,accent)
    if col=='blue':
        for a in range(12):
            phi=tau*a/12
            line('stove enamel flute','blue',[((r-.0014)*cos(phi),(r-.0014)*sin(phi),.013),
                    ((r-.0014)*cos(phi),(r-.0014)*sin(phi),h-.022)],.00165,par=g)

def flower(g,r,z,siz,c):
    # Chrysanthemum painted round the tin. Keep strokes hugging the cylinder.
    v=[];f=[]
    for a in (-1.41,0,1.41):
        for i in range(11):
            phi=i*tau/11
            k=len(v)
            for j in range(9):
                t=j*tau/9
                dx,dy=siz*(.522+.46*cos(t)),siz*.129*sin(t)
                ang=a+(dx*cos(phi)-dy*sin(phi))/r
                v.append((r*sin(ang),-r*cos(ang),z+dx*sin(phi)+dy*cos(phi)))
            f.append(tuple(range(k,k+9)))
        # Small central disk
        k=len(v)
        for j in range(12):
            ang=a+siz*.17*cos(tau*j/12)/r
            v.append((r*sin(ang),-r*cos(ang),z+siz*.17*sin(tau*j/12)))
        f.append(tuple(range(k,k+12)))
    mesh('transfer print',c,v,f,par=g)

def bobbin(x,y,z,r,h,color,angle=0):
    g=group('repair spool',(x,y,z),angle)
    turned('winding form','heart straw crack',O,
       [(0,0),(r-.001,0),(r,.001),(r,.005,1),(.46*r,.005,1),
        (.46*r,h-.005),(r,h-.005),(r,h-.001),(r-.001,h,1),
        (.235*r,h,2),(.235*r,h-.01,2),(0,h-.01)],par=g,N=18)
    cyl('filled reel',color,(0,0,h*.5),r*.82,h-.009,par=g,N=18)
    count=12
    scroll('wound lead',color,O,lambda u:((r*.814+sin(18*u)*.00092)*sin(count*tau*u),
                 r*.825*cos(count*tau*u),.006+(h-.012)*u),.001,14*count,False,g)
    line('loose end',color,[(0,-r*.81,h*.4),(-r*.51,-r*.86,h*.23),(-r*.9,-r,.004),
            (-r,-r*.87,.002),(-r*1.24,-r*.74,.001)],.001,par=g)

    return g

def paper_fold(g,c,w,d,h,seed):
    # Four flaps on the end of the parcel. First the two sides go in,
    # then the bottom and finally the top. A little air remains under each.
    def point(x,z,layer):
        pressure=math.exp(-((x-.06)/.074)**2)
        lift=(.00075+.00061*layer+.00052*sin(24*x+seed)+.00041*sin(16*z-3*x))
        y=-d*.5-lift*(1-.67*pressure)
        y+=.0039*max(0,abs(x)*2-.913)/.087
        return (x*w,y,z*h)
    def patch(c,layer,a,b,l,r,lip=True):
        v=[];f=[]
        nx=18 if lip else 10
        for j in range(7):
            t=j/6
            for i in range(nx+1):
                u=i/nx
                x=(1-t)*((1-u)*a[0]+u*b[0])+t*((1-u)*l[0]+u*r[0])
                z=(1-t)*((1-u)*a[1]+u*b[1])+t*((1-u)*l[1]+u*r[1])
                px,py,pz=point(x,z,layer)
                if lip:
                    pz+=.00087*t**3*sin(10*u+seed)
                    py-=.0025*max(0,t-.82)/.18*max(0,1-abs(x+.235)*4)
                v.append((px,py,pz))
                k=len(v)-1
                if i and j: f.append((k-nx-2,k-nx-1,k,k-1))
        ob=mesh('parcel end flap',c,v,f,par=g,smooth=True)
        ob.modifiers.new('Kraft','SOLIDIFY').thickness=.00037
        ob.modifiers[-1].offset=0
    for sign in (-1,1):
        patch(c,0,(sign*.493,.025),(sign*.493,.97),(sign*.047,.455),(sign*.047,.594),False)
    u=.5-.82*h/w
    patch(c,1,(-.495,.012),(.491,.012),(-u-.098,.716),(u+.075,.713),False)
    patch(c,2,(-.492,.994),(.49,.996),(-u-.053,.357),(u+.087,.29))
    # Crumples in the paper at the pinched corners. A few silvered fibres.
    for dx in [-1,1]:
        line('creased corner','heart' if c=='kraft' else 'kraft',
            [point(dx*x,z,2) for x,z in [(.456,.063),(.386,.254),(.332,.31),(.273,.487)]],.00048,par=g)
    for idx in (0,1):
        x=.052+.018*idx
        pp=[(x*w,-d*.39,.00175),(x*w,-d*.48,.002),(x*w,-d*.502,.005),
            (x*w,-d*.52,h*.33),((x+.019)*w,-d*.516,h*.78),((x+.019)*w,-d*.5,h-.002),
            (x*w,-d*.459,h+.001),(x*w,d*.46,h+.001),(x*w,d*.5,h-.005),
            (x*w,d*.503,.006),(x*w,d*.478,.00174)]
        line('double binding','twine' if idx==0 else 'dust',pp,.00146,True,g,1)

def packet(x,y,z,w,d,h,yaw,c):
    g=group('wrapped ration',(x,y,z),yaw)
    box('parcel',c,(0,.0015,h*.5),(w,d-.003,h),.0052,(0,0,.006),g,3)
    paper_fold(g,c,w,d,h,yaw*12)
    yy=.067*d
    pp=[(-w*.459,yy,.0016),(-w*.504,yy,.005),(-w*.504,yy-.004,h-.007),
        (-w*.465,yy-.006,h+.0008),(w*.46,yy+.009,h+.0008),(w*.501,yy+.009,h-.005),
        (w*.501,yy+.006,.004),(w*.461,yy,.0017)]
    line('cross string','twine',pp,.00152,True,g)
    scroll('knotted twine','twine',(.014,.004,h+.002),
        lambda u:(.016*sin(tau*u),.008*sin(2*tau*u),.002+.002*cos(tau*u)),.0012,24,True,g)
    # One snapped tie on each upper parcel, wound up again on the visible side.
    if yaw>0 and z>LOW+.001:
        for sign in (-1,1):
            scroll('parcel bow','twine',(.06*w,-d*.53,h*.59),lambda u:
                 (.013*sign*(1-cos(tau*u)),-.002*sin(tau*u),.007*sin(tau*u)+.005*(1-cos(tau*u))),
                 .00127,22,True,g)
            line('hairy end','twine',[(.06*w,-d*.534,.58*h),(.06*w+.009*sign,-d*.54,.38*h),
                 (.06*w+.011*sign,-d*.551,.32*h),(.06*w+.019*sign,-d*.549,h*(.117+.079*sign))],.00115,par=g)

def jar(x,y,r,h,body,cover,tilt,foot):
    g=group('preserve crock',(x,y,LOW),tilt)
    # Unglazed stoneware foot, pooled slip, shoulder, waxed paper over neck.
    prof=[(0,0,1),(.57,0,1),(.60,.013,1),(.63,.029,1),(.635,.067,1),(.69,.085,1),
          (.826,.215),(.95,.443),(1,.592),(.966,.712),(.90,.757,2),(.858,.777),
          (.756,.824),(.59,.842),(.525,.856),(.525,.925),(.59,.941),(.59,.98),(.565,1),(0,1)]
    def warp(a,b,phi,j): return a*(1+.009*sin(phi*3+2*b)+.006*sin(phi*7)),b+.00054*sin(3*phi)*sin(b/h*pi)
    turned('salt glazed storage',body+' '+foot+' '+('straw' if body=='cocoa' else 'cocoa'),O,
        [(u*r,v*h,*idx) for u,v,*idx in prof],par=g,N=44,warp=warp)
    hoop('wheel ridge',body,(0,0,.717*h),r*.96,.0017,g,44)
    hoop('throwing line',body,(0,0,.669*h),r*.982,.0016,g,44)
    glaze_drip(g,r,h,body)
    if not cover:
        cyl('stone lid','stone',(0,0,h+.005),r*.651,.014,par=g,N=36)
        cyl('lid pull','stone',(0,0,h+.016),r*.175,.012,par=g,N=24)
        hoop('cream line','milk',(0,0,h+.008),r*.65,.0016,g,36)
        return
    crock_hood(g,r,h,cover)

def crock_hood(g,r,h,cover):
    # Square of red-dyed or natural wax paper. Model the tucked pleats between
    # neck and shoulder, torn corners and the two crooked string turns.
    red=cover=='red'
    if red:
        c=pigment('China paper red','#8C3725',.744,g=71,wear='#BE733C',d=.00036)
    else:
        c=pigment('Bleached cover','#CCAE78',.79,g=53,wear='#976438',d=.00035)
    n=108
    angles=[tau*j/n for j in range(n)]
    v=[];f=[]
    for i,(u,t,wgt,drop) in enumerate([
            (.007,1.024,0,0),(.427,1.024,.01,0),(.542,1.022,.05,0),(.611,1.009,.134,0),
            (.637,.985,.27,0),(.643,.95,.36,0),(.614,.926,.33,0),(.555,.917,.18,0),
            (.547,.894,.07,0),(.575,.882,.26,0),(.691,.867,.65,0),(.81,.847,.86,.19),
            (.902,.821,.93,.41),(.957,.796,.97,.7),(1.006,.771,1,1)]):
        for j,p in enumerate(angles):
            wave=p*14+1.62*sin(3*p)+cos(7*p)*.471+sin(t*6+p)*.48
            crimp=sin(wave)*.055+max(0,cos(2*wave+.403))**3*.031+.017*cos(21*p+.27)
            hem=abs(cos(2*p+(.638 if red else .241)))**4
            radius=r*(u+crimp*wgt*(1-.32*drop)+drop*.061*hem+.032*drop)
            z=h*t+(.0017+.0024*drop)*sin(6*p+u)+.00091*cos(19*p)*wgt
            z-=drop*hem*(.028 if red else .021)
            z+=drop*.005*cos(9*p+1.4)+.00019*sin(36*p)
            v.append((radius*cos(p),radius*sin(p),z))
            if i:
                b=n*i
                k=(j+1)%n
                f.append((b+j-n,b+j,b+k,b+k-n))
    f.append(tuple(range(n)))
    ob=mesh('crimped paper seal',c,v,f,par=g,smooth=True)
    ob.modifiers.new('Parchment','SOLIDIFY').thickness=.00054
    for j in range(2):
        scroll('neck binding','twine',(0,0,h*.897+j*.0035),
            lambda t:(r*.57*cos(tau*t),r*.57*sin(tau*t),.0015*sin(6*tau*t)),.00215,62,True,g)
    for j in (-1,1):
        scroll('bow knot','twine',(0,-r*.588,h*.904),
               lambda t:(j*.014*(1-cos(tau*t)),-.005-.009*sin(tau*t),.0065*sin(tau*t)+.009*(1-cos(tau*t))),
               .0016,24,True,g)
        line('bow tail','twine',[(0,-r*.61,h*.903),(.008*j,-r*.821,h*.871),(.014*j,-r*.971,h*.82),
              (.016*j,-r*1.056,h*.76),(.012*j,-r*1.105,h*.691),
              (.014*j,-r*1.089,h*(.593+j*.043))],.00176,par=g)

def glaze_drip(g,r,h,body):
    # Glaze breaking at the clay foot, modest wet spots and old firing blemishes.
    for fraction in (.646,.669,.70):
        scroll('slip ridge',body,(0,0,h*fraction),
              lambda t:((1.006-.32*(fraction-.592))*r*cos(tau*t),
                    (1.006-.32*(fraction-.592))*r*sin(tau*t),.00071*sin(t*tau*4)),.00138,42,True,g)
    if body=='stone':
        for d in (-1,1):
            ang=d*1.369
            x=r*sin(ang);y=-r*cos(ang)
            scroll('jar lug','stone',(x,y,h*.674),
             lambda t:(d*.012*cos(pi*(t-.5)),.016*sin(pi*(t-.5)),.009*sin(pi*t)),.0044,16,False,g)

def sack(x,y,z,r,h):
    # Filled base sags asymmetrically, pinched neck and gathered lip.
    def fold(a,b,phi,j):
        p=b/h
        crease=sin(phi*12+p*4+1.2*cos(phi*3))*.6+sin(5*phi-p*2)*.4
        return a*(1+(.054+.18*p**3)*crease+.13*cos(2*phi)),b+.015*p**3*sin(5*phi)
    prof=[(0,0),(.685,0),(.87,.025),(.949,.096),(1,.314),(.922,.435),(.867,.582),
           (.644,.67),(.411,.725),(.255,.752),(.25,.799),(.436,.844),(.513,.915),
           (.575,.962),(.47,.954),(.365,.916),(.25,.863),(.146,.817),(0,.811)]
    ob=turned('meal sack','sack',(x,y,z),[(u*r,v*h) for u,v in prof],N=72,warp=fold)
    for p in ob.data.vertices: p.co.x+=.027*(p.co.z/h)**2
    for j in range(3):
        hoop('sacking twine','twine',(x+.017,y,z+h*.768+j*.003),r*.281,.0025)
    return ob

def provisions_box():
    g=group('corrugated carton',(1.288,3.54,TOP),-.057)
    box('provisions','kraft',(0,0,.111),(.293,.245,.222),.003,par=g)
    for j in (-1,1):
        box('lid flap','straw',(0,j*.062,.224),(.293,.121,.004),.0008,(.021*j,0,0),g)
        box('binding tape','heart',(.089*j,-.1225,.115),(.032,.0012,.216),.00042,par=g)
        box('tape continuation','heart',(.089*j,0,.226),(.032,.245,.002),.0004,par=g)
    box('loading patch','white',(-.008,-.123,.074),(.104,.001,.079),.00032,(0,.09,0),g)

def stores():
    for args in [
        (1.18,3.292,LEDGE,.044,.132,'green','straw',-.209),
        (1.278,3.31,LEDGE,.038,.091,'milk','red',.121),
        (1.395,3.293,LEDGE,.051,.152,'blue','ochre',-.307)][:N_TINS]:
        canister(*args)
    canister(1.646,3.275,SILL+.027,.035,.046,'red','straw',.25,True)
    for args in [(1.221,3.239,.074,.204,'cocoa','red',.092,'kraft'),
                 (1.407,3.256,.087,.249,'amber','straw',-.31,'heart'),
                 (1.574,3.222,.061,.161,'stone',None,.35,'kraft')][:N_JARS]:
        jar(*args)
    for args in [
       (1.667,3.293,LEDGE,.145,.092,.057,-.131,'kraft'),
       (1.66,3.293,LEDGE+.057,.132,.097,.061,.128,'straw'),
       (1.718,3.246,LOW,.121,.13,.068,.105,'straw'),
       (1.709,3.254,LOW+.068,.11,.112,.052,-.084,'kraft')][:N_PACKETS-1]:
        packet(*args)
    for args in [
       (1.482,3.326,LEDGE,.027,.066,'copper',.28),
       (1.549,3.323,LEDGE,.025,.093,'black',.5),
       (1.481,3.326,LEDGE+.066,.024,.05,'red',.46),
       (1.706,3.29,SILL+.027,.019,.048,'copper',.4),
       (1.202,3.327,SILL,.018,.05,'straw',-.32)][:N_BOBBINS-1]:
        bobbin(*args)
    loose_spool()
    provisions_box()
    sack(1.607,3.526,TOP,.13,.349)
    # Room left behind the press, further stores under the high wall services.
    sack(1.328,3.933,LOW,.177,.527)
    packet(1.649,3.929,LOW,.228,.271,.167,-.108,'kraft')

def brush(mat,amount,axis='Z',radial=True):
    nt=mat.node_tree; bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Anisotropic'].default_value=amount
    if radial:
        node=nt.nodes.new('ShaderNodeTangent')
        node.axis=axis
    else:
        node=nt.nodes.new('ShaderNodeVectorTransform')
        node.vector_type='VECTOR'
        node.convert_from='OBJECT'; node.convert_to='WORLD'
        node.inputs[0].default_value=tuple(float(a==axis) for a in 'XYZ')
    nt.links.new(node.outputs[0],bs.inputs['Tangent'])
    return bs

def arch(n,c,x,y,z,r,a,b,width,par,count=30):
    return scroll(n,c,(x,y,z),lambda u:(r*cos(a+(b-a)*u),0,r*sin(a+(b-a)*u)),width,count,False,par)

def grille():
    grille=bpy.data.objects[P+'set_mesh']
    # A dent and a few bent strands break the reflective grid. The fine
    # rectangular wires are the common builder's actual cross-weave.
    grille.data.materials.append(m['gold'])
    grille.data.materials.append(m['iron'])
    grille.modifiers[0].segments=2
    for i in range(94):
        rid=rng.random()
        for k in range(6):
            grille.data.polygons[i*6+k].material_index=2 if rid<.10 else (1 if rid>.78 else 0)
        vs=list(grille.data.vertices[i*8:i*8+8])
        pivot=sum([v.co for v in vs],Vector())/8
        for v in vs:
            if i<60:
                v.co.x=pivot.x+(v.co.x-pivot.x)*.84
                v.co.z+=.00015*sin(i*.51)
                v.co.x+=((v.co.z-.09)/.136)*.00073*sin(i*.226)
            else:
                v.co.z=pivot.z+(v.co.z-pivot.z)*.91
                v.co.z+=(v.co.x+.054)*.0035*cos(i*.43)
    zinc=grille.data.materials[0]
    brush(zinc,.57,'Z',False)
    field=bpy.data.objects[P+'set_grille']
    field.data.materials[0]=pigment('Hessian behind perforations','#796349',.85,g=210)
    # Shadow of the driver just perceptible inside the grille.
    cyl('driver shadow',pigment('Recessed paper cone','#1A1413',.89,g=79),(-.054,-.05866,.09),.063,.00045,SOUTH,radio,48)
    for radx in (.055,.057,.061):
        arch('loudspeaker roll','heart' if radx==.057 else 'crack',-.054,-.05886,.09,radx,0,tau,.00067,radio,48)
    for dx in (-1,1):
        for dz in (-1,1):
            x=-.054+dx*.087
            z=.09+.064*dz
            cyl('blind rivet','gold',(x,-.0605,z),.0033,.0024,SOUTH,radio,N=12)
            cyl('dimple','crack',(x,-.06173,z),.00115,.00037,SOUTH,radio,N=8)
    # Paired narrow ribs with a dulled upper edge.
    for dz in (-1,1):
        for k in range(2):
            z=.09+(.0515-.0036*k)*dz
            box('rib','gold' if k==0 else 'iron',(-.054,-.0601,z),(.181,.0019,.0022 if k==0 else .0018),.00069,par=radio)
    # Rounded edge pinstripe follows the bezel.
    fine_frame(-.054,-.0571,.09,.185,.14,.0051,'tin',.00088)

def fine_frame(x,y,z,w,h,r,c,d):
    v=[]
    for j in range(4):
        phi=j*pi*.5
        sx=1 if j in (0,3) else -1
        sz=1 if j in (0,1) else -1
        for k in range(5):
            ang=phi+k*pi/8
            v.append((x+sx*(w*.5-r)+r*cos(ang),y,z+sz*(h*.5-r)+r*sin(ang)))
    return line('rolled trim',c,v,d,True,radio,1)

def knob(x,r,index):
    # Indicate where fingers wear down the lacquer. Set separate angles on each dial.
    zz=.056
    rr=r+.004
    for j,(theta,length) in enumerate([(1.07,2.30),(4.29,1.37),(.32,.46)]):
        arch('wear polish','polish',x,-.0531,zz,rr,theta,theta+length,.001,radio,22)
        arch('rub through','heart',x,-.05328,zz,rr+.0008,theta+.35,theta+length,.00038,radio,16)
    for j in range(15):
        theta=-.375+j*(pi+.75)/14
        inner=r+.0065
        outer=inner+(.0041 if j%7==0 else .0023)
        line('gain marks','straw',[(x+q*cos(theta),-.05342,zz+q*sin(theta)) for q in (inner,outer)],
             .00096,par=radio)
    v=[];f=[]
    for j in range(40 if index else 26):
        phi=tau*j/(40 if index else 26)
        center=Vector((x+(r+.00022)*sin(phi),-.065,zz+(r+.00022)*cos(phi)))
        k=len(v)
        v.extend([center+Vector((dx*cos(phi)+dz*sin(phi),dy,dz*cos(phi)-dx*sin(phi)))
                  for dx,dy,dz in s._cuboid(O,(.0014,.011,.00158))])
        f.extend([tuple(k+i for i in q) for q in s._FACES])
    ob=mesh('milled flutes','iron',v,f,par=radio)
    s._bevel(ob,.00041).modifiers[0].segments=1
    for frac,col,depth in [(.965,'tin',-.0713),(.816,'crack',-.0738),(.70,'gold',-.0749)]:
        arch('lathe ring',col,x,depth,zz,r*frac,0,tau,.00078,radio,46)
    name=P+'set_index'+('.001' if index else '')
    arrow=bpy.data.objects[name]
    a=.64 if index else -.47
    arrow.rotation_euler.y=a
    arrow.location=(x+.47*r*sin(a),-.0758,zz+.47*r*cos(a))
    arrow.scale=(1.6,1.25,1.22)
    arrow.data.materials[0]=m['crack']
    cyl('turned hub','gold',(x,-.0757,zz),r*.198,.0022,SOUTH,radio,N=18)
    if index:
        pts=[(.005,-.0761,-.003),(.010,-.0761,-.007),(.011,-.0761,-.011),
             (.017,-.0758,-.011),(.020,-.073,-.015),(.022,-.068,-.016)]
        line('broken grip','crack',[(x+dx,y,zz+dz) for dx,y,dz in pts],.00081,par=radio)
        line('spall','tin',[(x+dx,y,zz+dz-.0012) for dx,y,dz in pts[2:]],.00053,par=radio)

def tuning_window():
    # Reverse painted scale with a bowed celluloid cover. The emitting
    # material, colour and .86 strength belong to shared.radio.
    mat=bpy.data.materials[P+'EMIT_station dial']
    bs=brush(mat,.24,'X',False)
    bs.inputs['Coat Weight'].default_value=.18
    nt=mat.node_tree
    tex=nt.nodes.new('ShaderNodeTexCoord')
    xyz=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tex.outputs['Generated'],xyz.inputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    nt.links.new(xyz.outputs['Z'],ramp.inputs[0])
    e=ramp.color_ramp.elements
    e[0].color=(*s.linear('#3D1B0C'),1);e[1].color=(*s.linear('#7D4115'),1)
    for at,c in [(.13,'#B36727'),(.44,'#763F13'),(.57,'#5F2E0E'),(.91,'#C48A45')]:
        e.new(at).color=(*s.linear(c),1)
    nt.links.new(ramp.outputs[0],bs.inputs['Base Color'])
    fine_frame(.095,-.0588,.126,.095,.059,.0042,'gold',.00154)
    fine_frame(.095,-.0602,.126,.091,.054,.003,'iron',.0009)
    for i in range(7):
        x=.054+.0136*i
        for j in range(2+i%3):
            box('scale divisions','crack',(x-.0027+.00164*j,-.05965,.1225),(.00085,.00036,.004-.001*(j%2)),0,par=radio)
    for j in range(17):
        box('fine scale','crack',(.054+.0051*j,-.05972,.112),(.0009,.00032,.0038 if j%4 else .008),0,par=radio)
    for ob in radio.children:
        if 'set_ticks' in ob.name:
            ob.scale.x=1.76
        if 'set_needle' in ob.name:
            ob.scale.x=1.51
    box('needle shadow','crack',(.10836,-.05972,.125),(.0016,.00035,.047),0,par=radio)
    cover=pigment('Mica cover','#D9CFBD',.16,.03,0)
    nt=cover.node_tree
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.98,.962,.897,1)
    spec=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    spec.inputs['Roughness'].default_value=.21
    spec.inputs['Anisotropy'].default_value=.29
    fre=nt.nodes.new('ShaderNodeFresnel')
    fre.inputs[0].default_value=1.53
    mix=nt.nodes.new('ShaderNodeMixShader')
    nt.links.new(fre.outputs[0],mix.inputs[0])
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(spec.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    v=[];f=[]
    for j in range(13):
        for i in range(13):
            q=i/6-1;t=j/6-1
            v.append((.095+q*.046,-.06044-.0023*(1-t*t)*(1-q**4),.126+t*.027))
            k=len(v)-1
            if i and j: f.append((k-14,k-13,k,k-1))
    mesh('tuning window',cover,v,f,par=radio,smooth=True)

def receiver():
    bak=bpy.data.materials[P+'set_bakelite']
    b=brush(bak,.24,'X',False)
    b.inputs['Coat Roughness'].default_value=.201
    brush(bpy.data.materials[P+'set_edge'],.46,'X',False)
    m['polish']=pigment('Rubbed phenolic','#8A4934',.23,g=94,coat=.46)
    m['nickel']=pigment('Brushed cap','#BEAE91',.325,.79,g=133,wear='#957A52',d=.000085)
    brush(m['nickel'],.72)
    for ob in radio.children:
        if 'set_knob' in ob.name and 'zinc' in ob.active_material.name:
            ob.data.materials[0]=m['nickel']
    grille()
    tuning_window()
    knob(.064,.012,0)
    knob(.116,.026,1)
    # Case joint, rear screw caps, thumb switch at top.
    fine_frame(0,-.020,.09,.320,.168,.012,'crack',.00116)
    fine_frame(0,-.0517,.09,.308,.156,.014,'polish',.0011)
    for i in range(5):
        box('band switch','black' if i==0 else 'milk',(-.088+.023*i,-.005,.176),(.020,.026,.008 if i!=2 else .004),.0017,par=radio)
    for x,z,d in [(.148,.082,-.017),(.050,.032,-.019),(.114,.018,.016),(.046,.067,.026),(-.128,.015,.009)]:
        line('bakelite scratch','heart',[(x,-.05325,z),(x-.002,-.05325,z+d*.5),(x-.001,-.05325,z+d*.72),
             (x-.003,-.05325,z+d)],.00046,par=radio)

# Calendar deformation. Denser cutting at the bent edge. The y values of
# factory strokes stand a fraction of a millimetre proud of the front surface.
def page_space(x,y,z,air=0,lag=0):
    v=max(0,min(1,(-z-.094)/.2475))
    u=(x+.1395)/.279
    # The paper is not a rigid shutter. Most of the deflection is at
    # the lower left on intake, then travels to the opposite corner.
    depth=(.004+.003*u+.0015*sin(38*x+v*4))*v**2
    depth+=air*(.044-.032*u)*v**2.35+lag*(.002+.02*u)*v**3.1
    rise=(.0008+.001*u)*v**3+air*(.008-.006*u)*v**4+lag*(.001+.004*u)*v**5
    # Hard diagonal dog-ear. Fold the unprinted paper in three dimensions.
    k=max(0,x-z-.433)
    q=max(0,-x-z-.447)
    # The right point turns over a little later, while a shallow buckle
    # above the margin crosses the bottom of the figure eight.
    a=.436+.47*lag
    b=.19+.135*air
    # Low corrugation across the leaf and a dog-ear still springy from a fold.
    # Keep the top of the printed portion flat through the header rule.
    depth+=.0012*v*v*(1.4+sin(97*x+11*v+2.2*air))+.0058*v**6*(1-u)**3
    rise+=.0039*v**7*(.49+.47*cos(46*x+air*2))
    depth+=v**3*(.003+.0025*sin(52*x+4*v))*(1.+.37*lag)
    rise+=.0032*air*(1-u)**3*v**3
    # The last centimetre rolls back against the verso. The resulting
    # narrow shadow on the paper is distinct from the one on the pad.
    roll=max(0,k-.013)
    tuck=.0016*sin(min(1,k/.011)*pi)
    return (x-a*k+b*q, y-depth-(.65-.086*lag)*k-(.32+.26*air)*q+.21*roll*lag-tuck,
            z+rise+a*k+b*q)

def flex_page(ob):
    verts=[tuple(v.co) for v in ob.data.vertices]
    for a,pt in zip(ob.data.vertices,verts):
        a.co=page_space(*pt)
    ob.shape_key_add(name='At rest')
    ob.data.shape_keys.name=ob.name+' paper fibres'
    for label,values,delta in [('Draught',(1,0),0),('Following corner',(0,1),3)]:
        key=ob.shape_key_add(name=label,from_mix=False)
        for a,pt in zip(key.data,verts):
            a.co=page_space(*pt,*values)
        for f,d in LIFT:
            # Gentle flex after the main swing starts to settle.
            key.value=(d/18)**.83
            key.keyframe_insert('value',frame=f+delta)
    # A short wave runs across the low edge between big gusts. The ink
    # undergoes exactly the same deformation, in the same rest coordinates.
    edge=ob.shape_key_add(name='Passing ripple',from_mix=False)
    for a,(x,y,z) in zip(edge.data,verts):
        v=max(0,(-z-.223)/.1185)
        u=(x+.1395)/.279
        a.co=Vector(page_space(x,y,z))+Vector((
           .0063*v**2*u, -(.003+.015*u**2)*v**2,
           (.003+.009*u**4+.004*sin(37*x+2))*v**3))
    for f,w in [(1,.18),(9,.5),(13,.11),(23,0),(28,.57),(32,.18),(44,0),
          (55,.16),(60,.52),(64,.31),(66,.63),(72,.19),(81,.05),
          (85,.88),(88,.47),(91,.81),(94,.08),(99,.64),(103,.17),
          (106,.97),(109,.18),(112,.89),(116,.11),(119,.3),(122,.09)]:
        edge.value=w
        edge.keyframe_insert('value',frame=f)
    ob.data.shape_keys.animation_data.action.name=ob.name+' curl'

def paper_surface(ob,z0,z1,steps):
    ob.modifiers.clear()
    ob.location=O
    ob.data.clear_geometry()
    v=[];f=[]
    nx=54
    for j in range(steps+1):
        z=z0+(z1-z0)*j/steps
        for i in range(nx+1):
            dz=rng.uniform(-.00077,.00077) if j==steps and z1<-.32 else 0
            v.append(((i/nx-.5)*.279,.00023,z+dz))
            k=len(v)-1
            if i and j: f.append((k-nx-2,k-1,k,k-nx-1))
    ob.data.from_pydata(v,[],f)
    ob.data.update()
    ob.data.polygons.foreach_set('use_smooth',[True]*len(f))
    uv=ob.data.uv_layers.new(name='Stock')
    for q in ob.data.loops:
        x,y,z=v[q.vertex_index]
        uv.data[q.index].uv=(x/.279+.5,1+z/.3415)
    flex_page(ob)
    back=pigment('Unprinted reverse', '#DAC39B',.856,g=177,d=.00005,v=.126)
    ob.data.materials.append(back)
    thickness=ob.modifiers.new('Stock','SOLIDIFY')
    thickness.thickness=.00034
    thickness.material_offset=1

def preserve_ink(flap):
    import bmesh
    # Cut the five 18 components into small patches, retaining the exact
    # factory footprints and material. Do not make another print on the block.
    for ob in list(flap.children):
        if 'numeral' not in ob.name and not ('print' in ob.name and ob.location.z<-.113):
            continue
        bm=bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_basis.copy())
        ob.location=O; ob.rotation_euler=O
        for axis in [0,2]:
            minimum=min(v.co[axis] for v in bm.verts)
            maximum=max(v.co[axis] for v in bm.verts)
            steps=math.ceil((maximum-minimum)/.008)
            for j in range(1,steps):
                at=minimum+(maximum-minimum)*j/steps
                normal=Vector((1,0,0) if not axis else (0,0,1))
                bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
                    plane_co=normal*at,plane_no=normal,dist=.000001)
        bm.to_mesh(ob.data); bm.free()
        flex_page(ob)

def binding():
    # Two spring staples through the stiff binding, punched grommet and suspension string.
    for sign in (-1,1):
        x=.096*sign
        line('binding staple','tin',[(x-.011,-.0226,.172),(x-.010,-.0252,.172),
             (x+.01,-.0252,.173),(x+.011,-.0226,.173)],.00127,par=day)
        line('cotton hanger','straw',[(sign*.023,-.018,.184),(sign*.014,-.015,.194),
              (0,-.009,.208)],.0016,par=day)
        for xx in (-.01,.01):
            cyl('puncture','crack',(x+xx,-.0236,.1725),.0019,.0007,SOUTH,day,N=8)
    cyl('hanger nail','iron',(0,-.001,.206),.003,.036,SOUTH,day,N=12)
    cyl('hanger cap','gold',(0,-.018,.206),.006,.004,SOUTH,day,N=14)
    cyl('calendar eyelet','gold',(0,-.024,.173),.0074,.0025,SOUTH,day,N=24)
    cyl('punch','crack',(0,-.0255,.173),.0047,.0013,SOUTH,day,N=18)
    box('binding turn','red',(0,-.0236,.155),(.282,.0016,.0032),.0007,par=day)
    # Torn strip of yesterday, mostly trapped in the binder.
    v=[];f=[]
    for j in range(60):
        x=-.139+.278*j/59
        h=.1527-.0017*rng.random()-.012*max(0,1-abs(x+.112)*65)
        v.extend([(x,-.024,.154),(x,-.0258-.26*(.1527-h),h)])
        k=len(v)-1
        if j: f.append((k-3,k-2,k,k-1))
    torn=mesh('ragged stub','straw',v,f,par=day)
    torn.modifiers.new('Torn paper','SOLIDIFY').thickness=.00042
    # Backing card, distinct stepped corners and a handful of loose leaves
    # worked out from the bottom of the block by the humidity.
    box('backing card','kraft',(0,.015,-.002),(.283,.002,.384),.00063,par=day)
    for j in range(N_BACK_CORNERS):
        side=1 if j%2 else -1
        w=.03+j*.004
        x=side*(.1398+.00081*j)
        y=-.0164+j*.0035
        z=-.19-.001*j
        v=[];f=[]
        for i in range(11):
            t=i/10
            u=x-w*(1-t)*side
            v.extend([(u,y+.001,z+.003+t*t*.033),(u,y-.003*t*t-.0011*j,z+.013*t*t)])
            k=len(v)-1
            if i: f.append((k-3,k-2,k,k-1))
        o=mesh('turned page corner','white' if j%2 else 'straw',v,f,par=day)
        o.modifiers.new('Lamination','SOLIDIFY').thickness=.00052
    for j in range(10):
        z=-.19-.00052*sin(j*3)
        y=-.016+j*.003
        line('cut sheets','white' if j%2 else 'dust',[(-.14,y,z),(-.071,y-.0003,z-.0009),(.13,y+.001,z)],.00039,par=day)

def curling():
    # Extend the factory flap all the way to the hinge for uninterrupted normals.
    # Retain the unprinted blank as the next leaf of the block.
    blank=bpy.data.objects[P+'date_sheet']
    blank.parent=day
    blank.location=(0,-.01623,-.0179)
    blank.scale=(.998,.65,1.048)
    # Year and month were cast from a tired matrix. Retain every factory
    # stroke, close only the gaps between vertical strokes.
    for ob in bpy.data.objects[P+'date_flap'].children:
        if 'date_print' in ob.name and ob.location.z>-.083:
            w,h=ob.data.vertices[6].co.x*2,ob.data.vertices[6].co.z*2
            if w<h and h<.024:
                ob.scale.z=1.165
                ob.scale.x=1.12
            elif w>h and w<.035:
                ob.scale.z=1.12
    blank.data.materials[0]=bpy.data.materials[P+'date_cut paper']
    paper_surface(bpy.data.objects[P+'date_loose page'],.001,-.3415,62)
    preserve_ink(bpy.data.objects[P+'date_flap'])
    binding()

def bite(ob,sign,upper,run=.024,chip=.007):
    """Clip a skew wedge out of the arris of a finished board and expose end grain."""
    import bmesh
    ob.data.materials.append(m['heart'])
    bm=bmesh.new();bm.from_mesh(ob.data)
    corner=Vector((sign*max(v.co.x for v in bm.verts),
                  min(v.co.y for v in bm.verts),upper*max(v.co.z for v in bm.verts)))
    normal=Vector((sign/run,-1/.011,upper/chip)).normalized()
    bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
          plane_co=corner-Vector((sign*run,0,0)),plane_no=normal,clear_outer=True)
    for f in bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary])['faces']:
        f.material_index=1
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(ob.data);bm.free()

def scars(n,c,marks,par=None):
    # Ragged scratches in the XZ plane. Tapered ends, a scuffed flat.
    v=[]; f=[]
    for x,y,z,dx,dz,w in marks:
        l=math.hypot(dx,dz)
        if l<.00001: continue
        ax=-dz/l*w*.5; az=dx/l*w*.5
        drift=rng.uniform(-.25,.25)
        for j in range(7):
            t=j/6
            a=(.01+sin(pi*t)**.54)*rng.uniform(.38,1.36)
            offset=drift*sin(pi*t)+rng.uniform(-.24,.24)
            for k in (a+offset,-a+offset):
                v.append((x+t*dx+ax*k,y,z+t*dz+az*k))
            q=len(v)-1
            if j: f.append((q-3,q-2,q,q-1))
    if f: mesh(n,c,v,f,par=par)

def abrasion():
    for name,sign,side,run,chip in [('press_radio shelf',-1,1,.031,.0065),
        ('press_radio shelf',1,-1,.021,.009),('sundry ledge',1,1,.037,.0084),
        ('sundry ledge',-1,-1,.015,.006),('press_moulding.001',-1,-1,.019,.012)][:N_CHIPS]:
        bite(bpy.data.objects[P+name],sign,side,run,chip)
    # Exposed heartwood on the leading edges. Break up the band with
    # darker scuffs aligned with grain and two long splits around brads.
    for x,y,z,w,h in [(1.44,3.192,1.301,.621,.026),(1.44,3.235,1.996,.636,.019),
                      (1.44,3.3515,1.082,.706,.046),(1.44,3.3515,2.198,.706,.046)]:
        for col,quantity in [('heart',54),('crack',26),('dust',14)]:
            marks=[]
            for j in range(quantity):
                run=rng.uniform(.004,.042)
                xx=x+rng.uniform(-w*.5+.008,w*.5-.008-run)
                side=-1 if rng.random()<.4 else 1
                zz=z+side*(h*.5-.002-rng.random()**3*(h*.75))
                if abs(xx-x)>w*.5-.035 and h<.04: zz=z+rng.uniform(-.003,.003)
                marks.append((xx,y-rng.uniform(.00007,.00033),zz,run,rng.uniform(-.002,.002),
                            rng.uniform(.0005,.0034 if col=='heart' else .0016)))
            scars('scuffed lip',col,marks)
    for left in (1.111,1.769):
        for col in ('heart','crack','dust'):
            marks=[]
            for i in range(25):
                marks.append((left+rng.uniform(-.011,.011),3.3508,rng.uniform(1.118,2.067),
                          rng.uniform(-.0015,.0015),rng.uniform(.007,.082),rng.uniform(.00042,.0024)))
            scars('flaked varnish',col,marks)
    for x,z in [(1.144,1.997),(1.306,1.996),(1.558,1.994),(1.733,1.997),(1.21,1.301),(1.67,1.301)]:
        y=3.23471 if z>1.5 else 3.19171
        dx=.052 if x<1.52 else -.033
        scars('spit at brad','crack',[(x,y,z,dx,.00048,.003),
                         (x+dx*.33,y,z+.00066,dx*.43,.0015,.0012)])
    # White traces of kettle splash and a few shorter marks on the set.
    for col in ('heart','crack','polish'):
        marks=[]
        for k in range(21):
            marks.append((rng.uniform(-.136,.12),-.05326,rng.choice([.015,.019,.162,.164]),
                          rng.uniform(.005,.023),rng.uniform(-.002,.002),rng.uniform(.00022,.00131)))
        scars('case crazing',col,marks,radio)

def dust():
    spots=[(1.18,3.203,SILL),(1.139,3.259,SILL),(1.228,3.215,SILL),
           (1.367,3.203,SILL),(1.559,3.214,SILL),(1.744,3.208,SILL),
           (1.292,3.247,LEDGE),(1.428,3.248,LEDGE),(1.628,3.244,LEDGE),
           (1.103,3.217,LOW),(1.264,3.156,LOW),(1.313,3.217,LOW),
           (1.678,3.172,LOW),(1.510,3.242,LOW)]
    v=[];f=[];indices=[]
    for x,y,z in spots[:N_DUST]:
        for j in range(rng.randint(10,27)):
            a,b=x+rng.gauss(0,.01),y+rng.gauss(0,.003)
            if b<3.145 or (z==LOW and a<base.BENCH_X[0]+.004): continue
            r=rng.uniform(.00046,.0024)
            k=len(v)
            v.extend([(a+r*cos(t),b+.61*r*sin(t),z+.00015) for t in (0,1.75,2.91,4.84)])
            v.append((a+.3*r,b,z+r*.59))
            for t in range(4): f.append((k+t,k+(t+1)%4,k+4))
            indices.extend([rng.choice([0,0,0,1,2])]*4)
    ob=mesh('dust and husks','dust',v,f)
    for col in ('crack','straw'): ob.data.materials.append(m[col])
    ob.data.polygons.foreach_set('material_index',indices)

# A single packed patina field across the south return. All three channels
# generated here in metres. Pores, raised fibres and actual dirt are independent.
def pack_field(n,data):
    import numpy as np
    h,w=data.shape[:2]
    img=bpy.data.images.new(P+n,width=w,height=h,alpha=False)
    img.colorspace_settings.name='Non-Color'
    rgba=np.ones((h,w,4),dtype='f')
    rgba[:,:,:3]=np.clip(data,0,1)
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img

def cabinet_patina():
    import numpy as np
    origin=(1.05,1.04)
    width,height=.76,1.20
    W,H=760,1200
    x=origin[0]+(np.arange(W,dtype='f')+.5)[None,:]*width/W
    z=origin[1]+(np.arange(H,dtype='f')+.5)[:,None]*height/H
    rnd=np.random.default_rng(SEED_WOOD)
    def field(dx,dz):
        # Bilinear samples of an anisotropic random lattice.
        nx,nz=max(2,round(width/dx)),max(2,round(height/dz))
        a=rnd.standard_normal((nz+1,nx+1),dtype='f')
        u=np.linspace(0,nx-.0001,W,dtype='f')
        v=np.linspace(0,nz-.0001,H,dtype='f')
        i=u.astype('i'); j=v.astype('i')
        u-=i;v-=j
        row=(1-u)*a[:,i]+u*a[:,i+1]
        return row[j,:]*(1-v[:,None])+row[j+1,:]*v[:,None]
    # Low-contrast flat-sawn elm. Grain swerves around old knots.
    dirt=field(.065,.099)
    brushmarks=field(.004,.063)
    pores=field(.0017,.012)
    fine=field(.001,.002)
    grainpath=x+.003*field(.041,.118)+.00049*brushmarks
    knots=np.zeros((H,W),'f')
    for px,pz,rx,rz in [(1.173,1.635,.017,.035),(1.534,1.508,.015,.038),
                          (1.722,1.923,.022,.035),(1.606,1.236,.017,.044),(1.263,2.114,.013,.055)]:
        d2=((x-px)/rx)**2+((z-pz)/rz)**2
        grainpath-=.018*((x-px)/rx)*np.exp(-d2*.57)
        knots+=np.exp(-d2*4)*(.21+.11*np.cos(19*np.sqrt(d2)))
    curl=np.cos(852*grainpath+field(.106,.23)*9)
    grain=.483+.058*brushmarks+.044*pores+.032*fine+.046*dirt-knots-.088*np.maximum(0,curl)**6
    grime=.028+np.maximum(0,field(.024,.063)+.43*pores+.36*fine-.77)*.09
    wear=np.maximum(0,brushmarks+.41*pores+.23*fine-1.79)*.54
    # Local drains, pin shadows and oil below the point where a wire enters.
    def oval(px,pz,rx,rz,gain,target):
        x0=max(0,int((px-2.8*rx-origin[0])*W/width))
        x1=min(W,int((px+2.8*rx-origin[0])*W/width)+1)
        z0=max(0,int((pz-2.8*rz-origin[1])*H/height))
        z1=min(H,int((pz+2.8*rz-origin[1])*H/height)+1)
        if x0>=x1 or z0>=z1: return
        target[z0:z1,x0:x1]+=gain*np.exp(-((x[:,x0:x1]-px)/rx)**2-((z[z0:z1,:]-pz)/rz)**2)
    for px,pz,rx,rz in [(1.678,1.818,.087,.078),(1.153,1.706,.021,.032),
            (1.186,1.577,.033,.043),(1.253,1.65,.031,.024),(1.440,1.98,.028,.041),
            (1.68,1.7,.033,.069),(1.21,1.916,.031,.025),(1.69,1.546,.046,.032),
            (1.17,1.997,.068,.018),(1.64,1.985,.09,.016),(1.55,1.303,.18,.026)]:
        oval(px,pz,rx,rz,.49,grime)
        for j in range(8):
            length=rnd.uniform(.006,.064)
            xx=px+rnd.normal()*.46*rx
            oval(xx,pz-rz*.37-length,.0009+rnd.random()*.002,length,.17,grime)
    for px in (1.095,1.213,1.355,1.477,1.626,1.785):
        grime+=np.exp(-((x-px)/.0052)**2)*(.24+.09*pores)
        wear+=np.exp(-((x-px+.0018)/.0018)**2)*np.maximum(0,.22+fine*.28)
    # High spatter density low down by the jars, finger burnishing at the ledges.
    for zz in (1.108,1.302,1.997,2.19):
        edge=np.exp(-((z-zz)/.023)**2)
        wear+=np.maximum(0,field(.027,.003)+fine*.36-.68)*edge*.21
        grime+=.21*np.exp(-((z-zz+.023)/.044)**2)
    for i in range(540):
        px=rnd.uniform(1.108,1.774)
        pz=1.105+rnd.random()**1.95*1.076
        size=rnd.uniform(.00088,.0034)
        oval(px,pz,size,size*(1.+rnd.random()*.71),rnd.uniform(.19,.83),grime if i%4 else wear)
    grime=np.clip(grime*(1+.28*pores+.27*fine+.34*dirt),0,.94)
    # Pale silhouettes where years of pinned papers masked the sun.
    # As the paper corners lifted, some of the bare area darkened again.
    for px,pz,w,h,lean in [(1.206,1.774,.121,.164,-.072),(1.673,1.473,.111,.145,.046)]:
        dx=(x-px)+lean*(z-pz)
        dz=(z-pz)-lean*(x-px)
        edge=np.minimum(w*.5-np.abs(dx),h*.5-np.abs(dz))+.00071*pores
        patch=np.clip(.5+edge/.005,0,1)
        wear+=patch*np.maximum(0,.37+.087*brushmarks+.049*pores)
        grime+=np.exp(-((edge+.002)/.0021)**2)*.19
    # Fingers have polished a crescent by the tuning wheel and the plug.
    oval(1.641,1.749,.037,.039,.28,wear)
    oval(1.148,1.583,.016,.063,.38,wear)
    oval(1.445,1.308,.151,.005,.39,wear)
    image=pack_field('elm pore and runoff',np.stack([grain,wear,grime],2))
    for mat in [bpy.data.materials[P+'Elm return '+str(i)] for i in range(5)]+[m['rail'],m['upright'],bpy.data.materials[P+'press_lip']]:
        nt=mat.node_tree
        bs=nt.nodes.get('Principled BSDF')
        nd=nt.nodes.new
        link=nt.links.new
        tex=nd('ShaderNodeTexCoord')
        tex.object=stage
        sub=nd('ShaderNodeVectorMath');sub.operation='SUBTRACT'
        sub.inputs[1].default_value=(origin[0],0,origin[1])
        link(tex.outputs['Object'],sub.inputs[0])
        scale=nd('ShaderNodeVectorMath');scale.operation='MULTIPLY'
        scale.inputs[1].default_value=(1/width,1,1/height)
        link(sub.outputs[0],scale.inputs[0])
        sep=nd('ShaderNodeSeparateXYZ');link(scale.outputs[0],sep.inputs[0])
        comb=nd('ShaderNodeCombineXYZ')
        link(sep.outputs['X'],comb.inputs['X']);link(sep.outputs['Z'],comb.inputs['Y'])
        texim=nd('ShaderNodeTexImage');texim.image=image
        texim.extension='EXTEND';link(comb.outputs[0],texim.inputs['Vector'])
        mask=nd('ShaderNodeSeparateXYZ');link(texim.outputs[0],mask.inputs[0])
        def mix(mode,a,b,f):
            n=nd('ShaderNodeMixRGB')
            n.blend_type=mode
            link(a,n.inputs[1])
            if isinstance(b,str):n.inputs[2].default_value=(*s.linear(b),1)
            else:link(b,n.inputs[2])
            if isinstance(f,float): n.inputs[0].default_value=f
            else: link(f,n.inputs[0])
            return n.outputs[0]
        color=bs.inputs['Base Color']
        first=color.links[0].from_socket
        v1=mix('OVERLAY',first,mask.outputs[0],.876)
        v2=mix('MIX',v1,'#AC7749',mask.outputs[1])
        v3=mix('MIX',v2,'#281910',mask.outputs[2])
        link(v3,color)
        rough=bs.inputs['Roughness']
        v4=mix('ADD',rough.links[0].from_socket,mask.outputs[2],.39)
        link(v4,rough)
        bn=nd('ShaderNodeBump')
        bn.inputs['Strength'].default_value=.42
        bn.inputs['Distance'].default_value=.0018
        link(bs.inputs['Normal'].links[0].from_socket,bn.inputs['Normal'])
        link(mask.outputs[0],bn.inputs['Height'])
        link(bn.outputs[0],bs.inputs['Normal'])

def keyblade(parent,pos,rot,c,ward):
    g=group('warded key' if ward else 'cupboard key',pos,par=parent)
    g.rotation_euler=rot
    # A flattened oval bow. The thickening round the shank is cast with the key.
    v=[]; f=[]
    for j in range(32):
        u=tau*j/32
        for w,h,t in [( .013,.016,.0018),(.0072,.009,.0018),(.0072,.009,-.0018),(.013,.016,-.0018)]:
            v.append((w*cos(u),t,h*sin(u)))
        for k in range(4):
            a=j*4
            b=((j+1)%32)*4
            nxt=(k+1)%4
            f.append((a+k,a+nxt,b+nxt,b+k))
    ob=mesh('key bow',c,v,f,par=g)
    s._bevel(ob,.00052).modifiers[0].segments=2
    if ward:
        turned('key shank',c+' iron',(0,0,-.073),
             [(0,0,1),(.003,0,1),(.004,.002),(.004,.043),(.005,.044),(.005,.046),
              (.004,.047),(.004,.049),(.006,.05),(.006,.054),(.004,.055),(.004,.063),(0,.063)],par=g,N=14)
        box('ward',c,(.007,0,-.061),(.009,.004,.018),.0007,par=g)
        for z,h,w in [(-.054,.004,.008),(-.061,.004,.004),(-.068,.004,.007)]:
            box('ward tooth',c,(.0105+w*.5,0,z),(w,.004,h),.00048,par=g)
    else:
        # A notched blade with a shoulder and two shallow longitudinal grooves.
        p=[(-.005,-.012),(-.005,-.055),(.001,-.061),(.004,-.057),(.001,-.054),
           (.005,-.051),(.005,-.048),(.002,-.046),(.004,-.043),(.003,-.038),(.006,-.035),
           (.006,-.031),(.002,-.029),(.003,-.026),(.007,-.025),(.007,-.017),(.004,-.012)]
        n=len(p)
        v=[(x,y,z) for y in (-.0017,.0017) for x,z in p]
        f=[tuple(range(n)),tuple(reversed(range(n,n*2)))]
        f.extend((j,j+n,(j+1)%n+n,(j+1)%n) for j in range(n))
        o=mesh('filed bit',c,v,f,par=g)
        s._bevel(o,.00051).modifiers[0].segments=2
        for x,t in ((-.003,'gold'),(-.0004,'iron')):
            line('fluting',t,[(x,-.00184,-.02),(x,-.00184,-.056)],.00062,par=g)
    return g

def keyring():
    # Tucked between the ironwork and the spare wire. A frayed fabric loop
    # is light enough to stir even though the two metal keys stay put.
    x=1.106
    cyl('key hook','iron',(x,3.321,1.586),.004,.084,SOUTH)
    cyl('hook cap','tin',(x,3.277,1.586),.0078,.006,SOUTH)
    g=group('kitchen keys',(x,3.29,1.590))
    scroll('split ring','tin',O,lambda u:(.022*sin(tau*1.88*u),-.009*u,
           -.023+.022*cos(tau*1.88*u)),.0016,72,False,g)
    for args in [((-.011,-.003,-.052),(-.07,.148,-.302),'tin',False),
                 ((.01,-.012,-.051),(-.18,-.193,.297),'gold',True)][:N_KEYS]:
        keyblade(g,*args)
    m['floss']=pigment('Old cotton','#7E3026',.88,g=114,wear='#A5573C',d=.00042)
    braid=group('key tie',(-.019,-.014,-.028),par=g)
    braid.rotation_euler.y=.097
    for k in range(3):
        scroll('twill','floss' if k else 'heart',O,
               lambda u:(.002*cos(7*tau*u+k*2.094),.002*sin(7*tau*u+k*2.094),-.109*u),
               .00182,56,False,braid)
    for k in range(5):
        hoop('binding','floss' if k!=2 else 'twine',(0,0,-.103+.0021*k),.0049,.0018,braid,14)
    for k in range(12):
        a=tau*k/12
        h=rng.uniform(.033,.063)
        scroll('unwound thread','floss' if k%4 else 'kraft',(0,0,-.104),
             lambda u:((.004+.007*u)*sin(a+u)+.004*u*cos(4*u+k),
                  (.004+.008*u)*cos(a+u)-.003*u*sin(9*u),-h*u),rng.uniform(.00076,.00151),10,False,braid)
    for f,d in LIFT:
        braid.rotation_euler.x=-rad(7+.74*d)
        braid.rotation_euler.y=rad(5-.40*d+1.7*sin(f*.31))
        braid.keyframe_insert('rotation_euler',frame=f+2)

def wall_return():
    # Clips carry the aerial across the narrow exposed eastern return.
    x=WALL-.017
    cyl('ceramic trumpet','milk',(x,3.532,2.627),.017,.033,WEST)
    cyl('aerial stud','iron',(x-.019,3.532,2.627),.007,.008,WEST)
    line('supply loop','black',[(x-.02,3.532,2.627),(x-.018,3.582,2.584),(x-.022,3.706,2.544),
            (x-.011,3.886,2.532),(x-.008,4.091,2.576),(x,base.REAR_Y-.003,2.625)],.0024)
    for y,z in [(3.58,2.586),(4.092,2.575)]:
        cyl('cleat','milk',(x-.004,y,z),.013,.042,WEST)
        cyl('ferrule','rust',(x-.026,y,z),.005,.006,WEST)
    # The wall behind the cupboard is mostly occluded in the master. Two
    # repair straps and a patched mounting cleat catch on an oblique view.
    for z in (1.239,2.074):
        box('wall runner','upright',(WALL-.016,3.848,z),(.031,.337,.094),.0028)
        for y in (3.733,3.978):
            box('runner strap','iron',(WALL-.032,y,z),(.004,.038,.151),.001)
            for dz in (-.048,0,.048):
                cyl('strap bolt','gold' if dz else 'tin',(WALL-.036,y,z+dz),.0065,.006,WEST,N=12)

def paper_age():
    # Keep foxing pinned to the original paper coordinates, including the free corners.
    import numpy as np
    rng2=np.random.default_rng(SEED_PRINT)
    H,W=548,448
    u=(np.arange(W,dtype='f')+.5)[None,:]/W
    v=(np.arange(H,dtype='f')+.5)[:,None]/H
    def cloud(a,b):
        r=rng2.standard_normal((b+1,a+1),dtype='f')
        x=np.linspace(0,a-.001,W)
        y=np.linspace(0,b-.001,H)
        box=np.array([np.interp(x,np.arange(a+1),row) for row in r]).T
        return np.array([np.interp(y,np.arange(b+1),col) for col in box]).T
    n=cloud(23,26)
    fibre=cloud(216,287)
    fine=rng2.standard_normal((H,W),dtype='f')
    border=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v))
    edge=np.exp(-border*72)*(.26+.084*n+.042*fine)
    # Oil on the corner repeatedly gripped when tearing off yesterday.
    radius=np.sqrt(((u-1.021)*.84)**2+((v-.067)*.66)**2)+.0017*fibre+.005*n
    thumb=.136*np.exp(-(radius/.095)**2)+.089*np.exp(-((radius-.102)/.0067)**2)
    crease=np.exp(-((u-v*1.22-.866)/.008)**2)*.11
    crease+=np.exp(-((u+1.22*v-.108)/.006)**2)*.14
    # The loose edge has taken grease and moisture over several hours.
    # Smooth tonal changes follow UV coordinates so they travel with the flap.
    colour=.266+edge*1.36+thumb*1.99+crease*1.67+.034*fibre+.026*n+.018*fine
    crumple=cloud(7,11)
    colour+=.029*crumple+.052*np.exp(-v*6)
    # A print left low down by a greasy thumb. Break up the ridges at the fold.
    qx=(u-.842+(v-.078)*.34)/.062
    qy=(v-.072)/.067
    whorl=np.sqrt(qx**2+qy**2)+.043*n+.026*fibre
    colour+=np.exp(-whorl**2*.951)*(.34+.209*np.sin(28*whorl+np.arctan2(qy,qx))+.084*fine)
    # The narrow dark trough and paler ridge of the fold both survive
    # under the bright tube, particularly as the corner turns over.
    crease_line=u-1.22*v-.831+.0012*fibre
    colour+=np.exp(-(crease_line/.0064)**2)*.21-np.exp(-((crease_line+.009)/.0068)**2)*.176
    # Faintly tide-marked lower edge with a thin line of absorbed oil.
    tide=v-.011-.022*np.sin(8*u)-.0027*n-.002*fibre
    colour+=.107*np.exp(-(tide/.005)**2)+.068*(tide<.003)
    # Two pencil tallies and a little looping stroke in the margin, no type.
    def mark(ax,ay,bx,by,r=.0022,alpha=.68):
        i=int(max(0,(ax-.08)*W));j=int(min(W,(bx+.08)*W)+1)
        x=u[:,i:j]
        t=np.clip(((x-ax)*(bx-ax)+(v-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2),0,1)
        dist=((x-ax-t*(bx-ax))**2+((v-ay-t*(by-ay))*1.22)**2)
        return i,j,alpha*np.exp(-dist/(r*r))
    graphite=np.zeros_like(colour)
    for tx,ty,num in [(.153,.059,4),(.259,.067,3)]:
        for k in range(num):
            px=tx+.0175*k
            i,j,marking=mark(px,ty+rng2.uniform(-.006,.004),
                    px+.014+rng2.uniform(-.005,.006),ty+.036+.006*sin(k),.00298,.87)
            graphite[:,i:j]=np.maximum(graphite[:,i:j],marking)
    for a,b,c,d in [(.141,.065,.233,.096),(.136,.048,.288,.057),(.288,.057,.327,.056)]:
        i,j,marking=mark(a,b,c,d,.0025)
        graphite[:,i:j]=np.maximum(graphite[:,i:j],marking)
    graphite*=.86+fine*.16+.078*fibre
    for i in range(76):
        px,py=rng2.random(2)
        if i%2: py*=.18
        rr=rng2.uniform(.0013,.0061)
        colour+=np.exp(-(((px-u)/rr)**2+((py-v)/(rr*.84))**2))*rng2.uniform(.1,.65)
    height=.51+.072*fibre+.105*fine-crease*2.1+.046*n+.071*crumple
    image=pack_field('humid newsprint',np.stack([colour,height,graphite],2))
    paper=bpy.data.materials[P+'date_newsprint']
    nt=paper.node_tree
    bs=nt.nodes.get('Principled BSDF')
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=image;tex.extension='EXTEND'
    separate=nt.nodes.new('ShaderNodeSeparateXYZ')
    link=nt.links.new
    link(tex.outputs[0],separate.inputs[0])
    color=bs.inputs['Base Color']
    mix=nt.nodes.new('ShaderNodeMixRGB')
    link(separate.outputs[0],mix.inputs[0])
    link(color.links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(*s.linear('#8F5D26'),1)
    pencil=nt.nodes.new('ShaderNodeMixRGB')
    link(separate.outputs[2],pencil.inputs[0])
    link(mix.outputs[0],pencil.inputs[1])
    pencil.inputs[2].default_value=(*s.linear('#342C25'),1.)
    link(pencil.outputs[0],color)
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.32
    bump.inputs['Distance'].default_value=.00061
    link(separate.outputs[1],bump.inputs['Height'])
    link(bump.outputs[0],bs.inputs['Normal'])
    # Slightly weak coverage, as on a relief print. Preserve the supplied seal colour.
    ink=bpy.data.materials[P+'date_vermilion']
    nt=ink.node_tree
    bs=nt.nodes.get('Principled BSDF')
    base_color=bs.inputs['Base Color']
    coord=nt.nodes.new('ShaderNodeTexCoord')
    noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=247
    noise.inputs['Detail'].default_value=2.25
    nt.links.new(coord.outputs['Object'],noise.inputs['Vector'])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    e=ramp.color_ramp.elements
    e[0].position=.586;e[1].position=.78
    e[1].color=(.52,.52,.52,1)
    nt.links.new(noise.outputs[0],ramp.inputs[0])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    nt.links.new(ramp.outputs[0],mix.inputs[0])
    nt.links.new(base_color.links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(*s.linear('#B58155'),1)
    press=nt.nodes.new('ShaderNodeMixRGB')
    press.blend_type='MULTIPLY'
    nt.links.new(mix.outputs[0],press.inputs[1])
    press.inputs[0].default_value=.47
    press.inputs[2].default_value=(.706,.55,.748,1)
    nt.links.new(press.outputs[0],base_color)
    bs.inputs['Specular IOR Level'].default_value=.224

def shears(g):
    # Forged bench scissors. The offsets put the closed blades inside the can.
    y=-.006
    hinge=group('bench shears',(-.015,y,.154),par=g)
    hinge.rotation_euler=(.10,.245,-.14)
    for d in (-1,1):
        v=[];f=[]
        profile=[(-.005,.005),(.008,.009),(.009,-.014),(.0015,-.11),(-.002,-.119)]
        for h in (0,.0034):
            for x,z in profile: v.append((d*x,h+d*.0023,z))
        f=[(0,1,2,3,4),(9,8,7,6,5)]
        f.extend([(j,j+5,(j+1)%5+5,(j+1)%5) for j in range(5)])
        blade=mesh('forged blade','tin',v,f,par=hinge)
        s._bevel(blade,.0008).modifiers[0].segments=2
        # Stamped handles, one larger oval for two fingers.
        line('scissor spine','iron',[(0,.0018+d*.0023,-.004),(.004*d,.0016+d*.0023,.021),
               (.011*d,.0004,.042),(.019*d,0,.054)],.0042,par=hinge,roundness=1)
        w,h=(.0165,.020) if d<0 else (.021,.029)
        scroll('finger eye','iron',(.022*d,0,.05+h),
            lambda t:(w*sin(tau*t)+d*.007*cos(tau*t),0,h*cos(tau*t)),.0039,36,True,hinge)
        scroll('scoured handle','tin',(.022*d,-.0035,.05+h),
            lambda t:(w*sin(pi*(t-.53))+.007*d*cos(pi*(t-.53)),0,h*cos(pi*(t-.53))),.00074,18,False,hinge)
    cyl('scissor pin','gold',(0,-.0043,0),.0066,.005,SOUTH,hinge,N=16)
    box('pin slot','crack',(0,-.0071,0),(.009,.00048,.0015),0,(0,.893,0),hinge)

def tools_in_tin(g,h,r):
    # The unused lid has gone. Scissors, awl and flat-bladed screwdriver share the tin.
    turned('tin interior','iron tin green',(0,0,h-.012),
          [(0,-.043),(.037,-.043,2),(r-.002,.009,1),(r-.001,.012,1),
           (r,.013,1),(r+.001,.012,2),(r+.001,.010,2),(r,.008,2),(r,-.003)],par=g,N=40)
    hoop('exposed curl','tin',(0,0,h+.0004),r,.00171,g,40)
    shears(g)
    awl=group('mending awl',(-.025,.016,h-.041),par=g)
    awl.rotation_euler=(.051,-.263,.72)
    turned('pear handle','heart iron gold',O,
           [(0,0,1),(.003,0,1),(.003,.049,2),(.007,.05,2),(.007,.061),
            (.009,.064),(.008,.078),(.013,.099),(.014,.109),(.011,.115),(.008,.117),(0,.118)],par=awl,N=22)
    driver=group('screwdriver',(.014,.008,h-.071),par=g)
    driver.rotation_euler=(-.127,.276,-.126)
    turned('flat driver','tin red black',O,
           [(0,0),(.0035,0),(.0035,.077),(.008,.08),(.008,.087,2),(.012,.09,2),
            (.012,.096,1),(.01,.103,1),(.013,.117,1),(.014,.159,2),(.012,.163,2),(0,.163)],par=driver,N=16)
    for k in range(8):
        a=tau*k/8
        line('handle moulding','red' if k%4 else 'black',[(.013*cos(a),.013*sin(a),.116),
             (.0139*cos(a),.0139*sin(a),.156)],.0019,par=driver)
    for angle in (-.09,.32):
        stick=group('packing splint',(.011,.024,h-.046),par=g)
        stick.rotation_euler=(0,angle,.12)
        box('bamboo','straw',O,(.008,.004,.199),.00062,par=stick)
    for x in (-.043,.043):
        cyl('bail rivet','rust',(x,0,h*.84),.0063,.005,(0,pi/2,0),g,N=14)
    scroll('wire bail','tin',(0,0,h*.84),
           lambda t:(.047*cos(pi*t),-.05*sin(pi*t),-.045*sin(pi*t)),.00164,29,False,g)

def can_paint(g,r,h,col,accent):
    # Hand cut ornamental leaves and a narrow key fret under the rolled lip.
    # Only motifs, no brand or lettering.
    v=[];f=[];ids=[]
    def point(a,z,extra=.0006):
        rr=r-.0015+extra
        return (rr*sin(a),-rr*cos(a),z)
    def strip(path,w,mat):
        k=len(v)
        for i,(a,z) in enumerate(path):
            ua,za=path[max(0,i-1)]
            ub,zb=path[min(len(path)-1,i+1)]
            theta=math.atan2(zb-za,(ub-ua)*r)
            scale=w[i] if isinstance(w,list) else w
            for d in (-scale,scale): v.append(point(a+d*sin(theta)/r,z-d*cos(theta)))
            q=len(v)-1
            if i: f.append((q-3,q-2,q,q-1));ids.append(mat)
    if col=='blue':
        for k in range(26):
            a=tau*k/26
            strip([(a,h-.032),(a,h-.025),(a+.18,h-.025),(a+.18,h-.031),(a+.07,h-.031),
                        (a+.07,h-.028)],.00086,0)
    for a in (-1.41,0,1.41):
        for d in (-1,1):
            if d==1 and col=='milk': continue
            bx=a+.46*d
            strip([(a+.35*d,h*.26),(bx,h*.33),(a+.56*d,h*.447),(a+.66*d,h*.62),
                   (a+.62*d,h*.79)],.001,1)
            for n in range(3):
                start=h*(.317+n*.157)
                u=bx+.072*n*d
                step=d*(-1. if n==2 else 1.)
                strip([(u,start),(u+.129*step,start+.007),(u+.295*step,start+.012),
                    (u+.362*step,start+.015)],[.00031,.0046,.0026,.0001],1)
    if v:
        ob=mesh('champleve leaves',accent,v,f,par=g)
        ob.data.materials.append(m['green' if col=='milk' else 'stone'])
        ob.data.polygons.foreach_set('material_index',ids)

def loose_spool():
    # A knocked-over spool trails thread across the edge.
    g=bobbin(1.455,3.253,LEDGE+.0187,.0187,.082,'twine',.154)
    g.rotation_euler.y=pi/2
    line('trailing cotton','twine',[(1.515,3.24,2.03),(1.51,3.233,2.015),(1.503,3.23,2.001),
          (1.51,3.228,1.988),(1.535,3.231,1.978),(1.553,3.24,1.979),(1.569,3.246,1.981),
          (1.594,3.254,1.967),(1.601,3.259,1.944),(1.598,3.264,1.932)],.0013,roundness=1)

def calibration():
    # Miniature frequency graduations under the original mica, no wordmark.
    # In tens of kHz. Give 7 and 1 a sloping top and round the 0.
    glyphs={'0':[(.3,1),(.7,1),(1,.77),(1,.23),(.7,0),(.3,0),(0,.23),(0,.77),(.3,1)],
            '1':[(.13,.76),(.68,1),(.68,.005)],
            '2':[(0,.79),(.17,.98),(.7,1),(1,.78),(.95,.65),(.004,.045),(1,.045)],
            '5':[(1,1),(.09,1),(0,.54),(.68,.58),(.97,.45),(1,.22),(.7,.013),(.25,.01),(.05,.17)],
            '6':[(.8,1),(.49,.96),(.078,.61),(0,.29),(.19,.06),(.59,0),(.95,.13),(.96,.46),(.7,.56),(.33,.54),(0,.4)],
            '7':[(0,1),(.95,1),(.42,.48),(.22,0)],
            '9':[(.1,.09),(.6,.09),(.98,.52),(.94,.88),(.67,1),(.24,.94),(.02,.76),(.02,.52),(.43,.41),(.93,.5)]}
    for x,scale in [(.058,'55'),(.075,'70'),(.093,'90'),(.114,'120'),(.132,'160')]:
        for i,symbol in enumerate(scale):
            u=x+(i-len(scale)*.5)*.00472
            line('calibration','black',[(u+a*.003,-.05984,.1429+.00597*b) for a,b in glyphs[symbol]],.00060,par=radio)
    for j in (-1,1):
        line('dial rail','gold',[(.052,-.0598,.125+.0068*j),(.138,-.0598,.125+.0068*j)],.00082,par=radio)
    for x in (.081,.091,.1065,.124):
        mesh('station triangle','red',[(x-.00215,-.06021,.103),(x+.00215,-.06021,.103),
             (x,-.06021,.1075)],[(0,1,2)],par=radio)
    # Oxidized brass at the ends, a veil of dust under the mica cover.
    cover=bpy.data.materials[P+'Mica cover']
    nt=cover.node_tree
    tr=next(n for n in nt.nodes if n.type=='BSDF_TRANSPARENT')
    pos=nt.nodes.new('ShaderNodeTexCoord')
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos.outputs['Generated'],sep.inputs[0])
    falloff=[]
    for axis in [0,2]:
        ramp=nt.nodes.new('ShaderNodeValToRGB')
        nt.links.new(sep.outputs[axis],ramp.inputs[0])
        e=ramp.color_ramp.elements
        e[0].color=(.27,.175,.081,1);e[1].color=(.21,.142,.07,1)
        for at,c in [(.12,(.88,.766,.618,1)),(.45,(.999,.979,.896,1)),(.79,(.965,.921,.81,1))]:
            e.new(at).color=c
        falloff.append(ramp.outputs[0])
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1
    for i in (0,1): nt.links.new(falloff[i],mix.inputs[1+i])
    nt.links.new(mix.outputs[0],tr.inputs[0])
    # Wear in the grille cloth. Differentiate tarnished warp and weft, with
    # a small patch visibly set back where the radio has been pushed in.
    grille=bpy.data.objects[P+'set_mesh']
    m['verdigris']=pigment('Tarnished grille','#756144',.49,.51,71,'#465445',d=.00013)
    brush(m['verdigris'],.39,'X',False)
    grille.data.materials.append(m['verdigris'])
    for i in range(94):
        if (i<60 and i%7 in (0,3,5)) or (i>=60 and i%9 in (1,3)):
            for p in grille.data.polygons[i*6:i*6+6]: p.material_index=3
    # Fine edge of the screw-in sockets on the carrying handle.
    for x in (-.164,.164):
        cyl('hinge cap','iron',(x,0,.133),.009,.004,WEST,radio,N=18)
        cyl('carrying screw','gold',(x*1.015,0,.133),.0047,.0027,WEST,radio,N=14)
    # The dial trim is worn where listeners find the same stations every day.
    for angle in (.18,.79,1.88,2.89):
        arch('worn gain ring','gold',.116,-.0592,.056,.028,angle,angle+.41,.00115,radio,12)

def drying_rail():
    # The back 4 cm below the shelf. A folded gingham rag and one cook's tie
    # of dried seasoning. Keep the pale glassy jar shoulders in front.
    for x in (1.239,1.619):
        box('rail lug','iron',(x,3.341,1.25),(.019,.044,.039),.0025)
        fastener(x,3.319,1.251,.0049)
    cyl('under rail','gold',(1.426,3.328,1.25),.006,.388,(0,pi/2,0),N=24)
    for x in (1.241,1.618):
        cyl('brass stop','iron',(x,3.328,1.25),.011,.012,(0,pi/2,0))
    gingham()
    seasoning()

def gingham():
    # Folds run from the back hem up over the brass and down near the jars.
    cols=[pigment('Laundry','8B9891',.91,g=144,d=.00068),
          pigment('Old indigo','475654',.95,g=186,d=.00062),
          pigment('Washed stripe','CEC3A1',.91,g=161,d=.00061)]
    path=[(.013,-.11),(.012,-.07),(.011,-.042),(.01,-.018),(.009,0)]
    path+=[(.009*cos(i*pi/12),.009*sin(i*pi/12)) for i in range(1,13)]
    path+=[(-.009,j*(-.177/42)) for j in range(1,43)]
    v=[];f=[];ids=[]
    for j,(y,z) in enumerate(path):
        t=max(0,-z/.177)
        for i in range(43):
            u=i/42
            x=1.255+.086*u-.011*t+.0019*sin(11*u+3*t)
            q=sin(21*u+1.71*t)+.43*sin(43*u+t*4)
            drape=.0064*(.32+t)*q+.015*max(t-.31,0)
            h=z+t*(.034*u+.010*sin(12*u+t*3)-.009*cos(3*u+t))+.0013*q
            v.append((x,3.328+y+drape,1.25+h))
            if i and j:
                k=len(v)-1
                f.append((k-44,k-43,k,k-1))
                ids.append(2 if i in [2,5,6,37,38,41] or len(path)-j in [2,4,5] else
                         (1 if i%8<=1 or j%7==0 else 0))
    ob=mesh('striped press cloth',cols[0],v,f,smooth=True)
    for c in cols[1:]: ob.data.materials.append(c)
    ob.data.polygons.foreach_set('material_index',ids)
    ob.modifiers.new('double gauze','SOLIDIFY').thickness=.00108
    for j in (0,42):
        line('rag seam',cols[1],[v[43*k+j] for k in range(len(path))],.00125)
    for i in range(30):
        x,y,z=v[-43+rng.randint(0,42)]
        line('rag selvedge',rng.choice(cols),[(x,y,z+.001),(x-.001,y,z-.004),
             (x+rng.uniform(-.003,.003),y-.002,z-rng.uniform(.005,.011))],.00059)

def seasoning():
    # A few cloves still in their skins. Kitchen string darkened by steam.
    m['skin']=pigment('Dry skin','#C4AB81',.72,g=65,wear='#866143',d=.00037,st=(2,2,.41))
    m['chilli']=pigment('Dried chilli','#7A2516',.45,g=70,wear='#4B1F13',coat=.16,d=.00088)
    m['root']=pigment('Stalk','#6C5C36',.91,g=104,wear='#AA7344')
    x=1.544
    for k in range(4):
        scroll('cooks twine','twine',(x+k*.003,3.328,1.249),lambda t:(.001*sin(t*tau),.01*cos(tau*t),
                      -.014+.022*sin(tau*t)),.00148,22,True)
    for i in range(3):
        scroll('braid','twine',(x+.004,3.319,1.222),lambda t:(.004*cos(t*tau*3+i*2.094),
                .004*sin(tau*3*t+i*2.094),-.068*t),.0026,29,False)
    for j,(xx,y,z,sz) in enumerate([(x-.014,3.291,1.189,.027),(x+.025,3.287,1.151,.032)]):
        line('stem','root',[(x+.007,3.319,z+.05),(xx,3.292,z+.042),(xx,y,z+.014)],.0048)
        g=group('dried bulb',(xx,y,z),j*.43)
        for k in range(8):
            theta=k*tau/8
            r=sz*(.49+rng.uniform(-.045,.069))
            # A lobe bends back into the stem.
            ob=turned('clove','skin',(cos(theta)*r,sin(theta)*r,0),
               [(sz*u,sz*v) for u,v in [(0,-.65),(.34,-.63),(.446,-.48),(.519,-.137),
                     (.472,.21),(.326,.54),(.161,.77),(.09,.91),(0,1.14)]],par=g,N=12)
            for p in ob.data.vertices:
                p.co.x-=cos(theta)*r*max(0,p.co.z/sz)
                p.co.y-=sin(theta)*r*max(0,p.co.z/sz)
        cyl('garlic root','kraft',(0,0,-sz*.60),sz*.342,.003,par=g)
        for k in range(12):
            theta=k*tau/12
            line('root fibre','straw',[(.004*cos(theta),.004*sin(theta),-sz*.61),
                 (.008*cos(theta),.008*sin(theta),-.005-sz*.62),
                 (.011*cos(theta),.011*sin(theta),-.011-sz*.62)],.00074,par=g)
    for j in range(N_PODS):
        px,py,pz,a=[(1.517,3.244,1.178,2.39),(1.54,3.219,1.19,3.68),
                    (1.557,3.244,1.218,1.036),(1.573,3.226,1.196,-.21)][j]
        p=group('dried pod',(px,py,pz),a)
        h=.067+.011*sin(j)
        ob=turned('pepper','chilli root',O,[(0,-h),(.003,-h*.89),(.006,-h*.66),(.008,-h*.44),
                   (.009,-h*.21),(.008,-h*.08),(.007,0,1),(.005,.004,1),(0,.006)],par=p,N=14)
        for v in ob.data.vertices:
            u=-v.co.z/h
            v.co.x+=.017*u*u+.0014*sin(17*u+v.co.y*351)
            v.co.y+=.006*sin(6*u)
        line('peduncle','root',[(p.location.x,p.location.y, p.location.z+.001),
             (p.location.x+.004,3.269,p.location.z+.021),(x+.004,3.319,1.218)],.0019)

def batch_hardware():
    """Join repeated fasteners in the coordinate space of their common parent.
    Keep every item that might need staging or motion as an individual object.
    Run last, after the shared builders and all material fixes.
    """
    # Identical modifier signatures, no animation and a single material on each.
    static={'clout','cup washer','cheese head','slot','hinge strap','hinge barrel',
        'short hinge wing','pin','strap bolt','saddle bolt','terminal','positive mark',
        'spring pin','blind rivet','dimple','rib','signature','match stem','sulphur',
        'scale divisions','fine scale','band switch','station triangle','pin slot',
        'brass stop','bail rivet','flaked varnish','scuffed lip',
        'frayed splice','ferrule','clove',
        'folded receipt','turned page corner','set_ticks'}
    groups={}
    for ob in list(coll.objects):
        n=ob.name[5:].split('.')[0]
        if n not in static or ob.type!='MESH' or ob.data.shape_keys or ob.animation_data: continue
        if len(ob.data.materials)!=1 or ob.data.uv_layers: continue
        if any(mod.type!='BEVEL' for mod in ob.modifiers): continue
        key=n,ob.parent,tuple((mod.width,mod.segments) for mod in ob.modifiers)
        groups.setdefault(key,[]).append(ob)
    remove=[];rename=[]
    for (n,parent,mods),parts in groups.items():
        if len(parts)<3: continue
        mats=[]; v=[]; f=[]; indices=[]; smooth=[]
        for ob in parts:
            if ob.active_material not in mats:mats.append(ob.active_material)
            slot=mats.index(ob.active_material)
            k=len(v)
            transform=ob.matrix_basis
            v.extend(transform@p.co for p in ob.data.vertices)
            for poly in ob.data.polygons:
                f.append(tuple(k+i for i in poly.vertices))
                indices.append(slot);smooth.append(poly.use_smooth)
        for ob in parts:
            remove.append(ob)
            if ob.data.users==1:remove.append(ob.data)
        ob=mesh(n,mats[0],v,f,par=parent)
        rename.append((ob,n))
        for mat in mats[1:]:ob.data.materials.append(mat)
        ob.data.polygons.foreach_set('material_index',indices)
        ob.data.polygons.foreach_set('use_smooth',smooth)
        for width,segments in mods:s._bevel(ob,width).modifiers[-1].segments=segments
    # Batch removal avoids rescanning the complete film set for each little rivet.
    if remove: bpy.data.batch_remove(ids=remove)
    for ob,n in rename:
        ob.name=P+n
        ob.data.name=ob.name

def drape(path,n=5):
    # Interpolate a slack cable with limited tangents at closely spaced knots.
    pts=[Vector(p) for p in path]
    v=[]
    for i in range(len(pts)-1):
        p,q=pts[i:i+2]
        delta=(q-p).length
        def slope(a,b):
            return (b-a).normalized()*min((b-a).length*.5,delta)
        left=slope(pts[max(0,i-1)],q)
        right=slope(p,pts[min(i+2,len(pts)-1)])
        for k in range(n):
            u=k/n;t=1-u
            v.append((1+2*u)*t*t*p + u*t*t*left + (1+2*t)*u*u*q -u*u*t*right)
    return v+[pts[-1]]

def bakelite_polish():
    """A hand on each control, and a few layers of old furniture polish.
    Pigment and roughness changes share the same oily ring.
    """
    import numpy as np
    H,W=336,640
    rnd=np.random.default_rng(SEED_BAKELITE)
    x=(np.arange(W)[None,:]+.5)*.0005-.16
    z=(np.arange(H)[:,None]+.5)*.0005+.006
    def mottling(nx,nz):
        a=rnd.standard_normal((nz+1,nx+1))
        u=np.linspace(0,nx-.001,W)
        v=np.linspace(0,nz-.001,H)
        rows=np.array([np.interp(u,np.arange(nx+1),row) for row in a])
        return np.array([np.interp(v,np.arange(nz+1),col) for col in rows.T]).T
    dirty=mottling(26,13)
    lint=mottling(151,79)
    fine=rnd.standard_normal((H,W))
    touch=np.zeros((H,W))
    scuffs=np.zeros_like(touch)
    dust=np.zeros_like(touch)
    for cx,r in ((.064,.015),(.116,.029)):
        dist=np.sqrt((x-cx)**2+(z-.056)**2)
        angle=np.arctan2(z-.056,x-cx)
        ring=np.exp(-((dist-r-.002)/.008)**2)
        touch+=ring*(.71+.234*np.sin(angle*3)+.15*dirty)
        # Concentric wear caused by fingertips brushing the housing.
        scuffs+=ring*(np.cos(2690*dist+np.sin(4*angle)*3+lint*.74)>.67)*np.maximum(0,.6+dirty*.29+fine*.23)
        dust+=np.exp(-((dist-r-.009)/.008)**2)*np.maximum(0,-dirty+fine*.2-.85)
    edge=np.minimum(.16-np.abs(x),.084-np.abs(z-.09))
    scuffs+=np.exp(-edge/.0085)*np.maximum(0,.4*lint+.45*dirty+.17*fine-.05)
    dust+=np.exp(-((z-.015)/.012)**2)*np.maximum(0,.1+.32*dirty+.14*lint+.21*fine)
    touch+=np.exp(-((x+.132)/.044)**2-((z-.157)/.021)**2)
    # One old water bead and its drying edge.
    for xx,zz,r in [(.062,.083,.005),(.147,.093,.0037),(.086,.022,.0067),(-.14,.014,.0043)]:
        dist=np.sqrt((x-xx)**2+(.86*(z-zz))**2)
        dust+=.44*np.exp(-((dist-r+lint*.00054)/.0006)**2)
    field=pack_field('thumb tracks',np.stack([touch*.85,scuffs*.85,dust*.85],2))
    mat=bpy.data.materials[P+'set_bakelite']
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    nd=nt.nodes.new; link=nt.links.new
    coord=nd('ShaderNodeTexCoord')
    xyz=nd('ShaderNodeSeparateXYZ')
    link(coord.outputs['Generated'],xyz.inputs[0])
    pair=nd('ShaderNodeCombineXYZ')
    link(xyz.outputs['X'],pair.inputs['X'])
    link(xyz.outputs['Z'],pair.inputs['Y'])
    img=nd('ShaderNodeTexImage')
    img.image=field;img.extension='EXTEND'
    link(pair.outputs[0],img.inputs[0])
    sep=nd('ShaderNodeSeparateXYZ');link(img.outputs[0],sep.inputs[0])
    b=bs.inputs['Base Color']
    def overlay(idx,tone):
        mix=nd('ShaderNodeMixRGB')
        link(sep.outputs[idx],mix.inputs[0])
        link(b.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=(*s.linear(tone),1.)
        link(mix.outputs[0],b)
    overlay(0,'#45211B')
    overlay(1,'#A46241')
    overlay(2,'#AA8869')
    r=bs.inputs['Roughness']
    mix=nd('ShaderNodeMixRGB')
    link(sep.outputs[0],mix.inputs[0])
    link(r.links[0].from_socket,mix.inputs[1])
    mix.inputs[2].default_value=(.171,.171,.171,1)
    link(mix.outputs[0],r)
    # The back corner was held together with a strip of black cotton tape.
    m['cloth tape']=pigment('Tape','#29201F',.61,g=115,wear='#6E4D35',d=.00044)
    v=[];f=[]
    path=[(.042,.128),(.018,.127),(-.017,.125),(-.042,.123)]
    for i in range(1,9):
        phi=pi*.5*i/8
        path.append((-.042-.0116*sin(phi),.123))
    path.extend([(-.054,.123),(-.0541,.123)])
    for i,(y,z0) in enumerate(path):
        a=min(pi*.5,max(0,i-3)*pi/16)
        x=-.149-.01165*cos(a)+max(0,i-11)*.0042
        for j in range(6):
            z=z0+(j/5-.5)*.023+.00069*sin(j*.96+i*.91)
            v.append((x-.00031*cos(2.*j),y-.00031*cos(4*j),z))
            k=len(v)-1
            if i>0 and j>0: f.append((k-7,k-6,k,k-1))
    o=mesh('corner mend','cloth tape',v,f,par=radio,smooth=True)
    o.modifiers.new('Tape','SOLIDIFY').thickness=.00046

def wire_hank(x,z,w,h,y,c,tilt):
    # Little salvaged lengths, each with its own bent pin and tail.
    cyl('hank brad','iron',(x,(FACE+y)*.5,z),.0027,FACE-y+.008,SOUTH,N=10)
    cyl('hank brad head','tin',(x,y-.006,z),.005,.003,SOUTH,N=12)
    g=group('salvage winding',(x,y+.002,z+.004))
    g.rotation_euler.y=tilt
    for j in range(4):
        scroll('bound winding',c,(.00054*j,j*.0022,-h),
            lambda t:((w+j*.0007)*sin(t*tau)-.002*sin(2*t*tau),
                  .001*cos(t*tau),h*cos(t*tau)+.002*j*sin(t*tau)**2),.00118,22,True,g)
    for j in range(2):
        scroll('fuse binding','straw',(-w-.001,.003,-h+j*.002),
            lambda t:(.004*cos(t*tau),.006*sin(t*tau),0),.0011,12,True,g)
    line('fuse tail',c,[(-w,.003,-h),(-w-.001,.001,-1.57*h),(-w+.004,-.002,-2.1*h),
          (-w+.009,-.003,-2.36*h)],.00117,par=g)

def spare_wire():
    # Six bobbins of different proportions, plus these five hanks.
    for args in [
            (1.629,1.957,.016,.031,3.324,'copper',-.159),
            (1.674,1.941,.012,.020,3.328,'green',-.181),
            (1.641,1.951,.012,.034,3.308,'black',.217),
            (1.179,1.457,.013,.027,3.329,'blue',-.174),
            (1.18,1.456,.015,.023,3.314,'copper',.29)][:N_HANKS]:
        wire_hank(*args)

def bow_grille():
    # Most stamped screens stand very slightly proud. One thumb sized flat
    # and three bent rows are visible where the case was knocked against a jamb.
    import bmesh
    grid=bpy.data.objects[P+'set_mesh']
    bm=bmesh.new()
    bm.from_mesh(grid.data)
    edges=[e for e in bm.edges if e.calc_length()>.085]
    bmesh.ops.subdivide_edges(bm,edges=edges,cuts=8,use_grid_fill=True)
    for v in bm.verts:
        x,y,z=v.co
        dx=x+.054
        dz=z-.09
        bow=max(0,1-(dx/.09)**2)*max(0,1-(dz/.047)**2)
        r2=((dx-.035)/.018)**2+((dz+.013)/.017)**2
        dent=math.exp(-r2)
        v.co.y-=.00236*bow*(1-.988*dent)
        v.co.x+=.00164*dent
        v.co.z-=.00225*dent
    bm.to_mesh(grid.data)
    bm.free()

def old_leaves():
    """Fragments left behind the staples over successive mornings."""
    rand=random.Random(SEED+550)
    # Hang about the surveyed centre. The nail moves along with its grommet.
    day.rotation_euler.y=rad(2.15)
    for i,(x,w,h) in enumerate([(-.137,.025,.009),(-.119,.049,.006),
            (-.080,.029,.010),(-.048,.011,.008),(-.041,.064,.005),
            (.018,.027,.008),(.040,.020,.006),(.096,.042,.009),(.088,.016,.015)]):
        v=[];f=[]
        y=-.02435-i*.00048
        n=round(w/.002)
        for j in range(n+1):
            t=j/n
            depth=h*(.36+.29*sin(4*t+i)+.32*rand.random()+.25*t)
            v.extend([(x+t*w,-.02424,.1565),(x+t*w+.0016*sin(i),y-depth*.29,
                    .153-depth), (x+t*w+.0019*sin(i),y-depth*.53-.001*rand.random(),
                    .152-depth-rand.random()*.0018)])
            a=3*j
            if j:f.extend([(a-3,a-2,a+1,a),(a-2,a-1,a+2,a+1)])
        o=mesh('remnant '+str(i),['white','straw','white'][i%3],v,f,par=day,smooth=True)
        o.modifiers.new('Paper fibres','SOLIDIFY').thickness=.00028
    # The cast metal header has been rubbed bare at the staples.
    for sign in (-1,1):
        marks=[]
        for j in range(19):
            marks.append((sign*.097+rand.uniform(-.025,.02),-.02359,.172+rand.uniform(-.006,.006),
                rand.uniform(.002,.011),rand.uniform(-.003,.003),rand.uniform(.00037,.0017)))
        scars('binding rub','kraft',marks,day)
    # Old creases and a ragged exposed edge of the pad when the draught lifts it.
    for j in range(6):
        v=[];f=[]
        x0=-.14+rand.uniform(-.002,.003)
        for k in range(26):
            x=x0+.28*k/25
            y=-.0169-j*.00031
            z=-.192+.00072*j+.0017*sin(17*x+j*.55)+rand.uniform(-.00057,.00057)
            v.extend([(x,y,z+.003),(x,y-.0009*(1.3+cos(38*x)),z)])
            a=2*k
            if k:f.append((a-2,a-1,a+1,a))
        o=mesh('uncut deckle',['dust','white','straw'][j%3],v,f,par=day)
        o.modifiers.new('Deckle','SOLIDIFY').thickness=.00032

def antenna():
    # A telescoping rod hinged in a slightly crooked socket. Its thin upper
    # section took a knock. The copper loop beside it is the old aerial lead.
    g=group('shortwave socket',(-.139,.019,.174),par=radio)
    cyl('aerial foot','iron',O,.011,.006,par=g,N=16)
    cyl('pivot cover','gold',(0,0,.011),.0085,.013,SOUTH,g,16)
    cyl('pivot slot','tin',(0,-.007,.011),.0048,.002,SOUTH,g,12)
    box('screw kerf','ink',(0,-.0082,.011),(.007,.0004,.00145),0,(0,.37,0),g)
    root=group('bent mast',(0,0,.011),par=g)
    root.rotation_euler=(.275,-rad(22),0)
    # Stagger the joints, worn ferrules and a Bakelite button.
    spec=[(0,.081,.0044,'nickel'),(.081,.168,.00359,'tin'),
          (.168,.239,.00284,'nickel'),(.239,.316,.00216,'tin')]
    for i,(a,b,r,col) in enumerate(spec):
        if i==2:
            root=group('kink',(0,0,a),par=root)
            root.rotation_euler=(.048,-.132,.032)
        if i>=2:a-=.168;b-=.168
        cyl('telescoping section',col,(0,0,(a+b)/2),r,b-a,par=root,N=10)
        cyl('mast ferrule','gold' if i==1 else 'iron',(0,0,b-.003),r+.0012,.008,par=root,N=10)
        cyl('nickel lip','tin',(0,0,b+.0008),r+.00133,.0017,par=root,N=10)
    cyl('aerial cap','red',(0,0,b+.005),.0046,.009,par=root,N=12)

def reading_glasses():
    # Left folded on top after consulting the ledger. The bottom rims and
    # the folded ear tips prop them at a shallow angle above the switches.
    g=group('readers',(.076,-.029,.1756),.077,radio)
    g.rotation_euler.x=-.827
    horn=pigment('Mottled horn','#482217',.259,.08,124,'#B77439',.37,.00015,v=.65)
    lens=pigment('Optical crown','#A9ABA7',.16,g=0)
    nt=lens.node_tree
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.924,.937,.912,1)
    shine=nt.nodes.new('ShaderNodeBsdfAnisotropic')
    shine.inputs['Roughness'].default_value=.09
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.083
    nt.links.new(tr.outputs[0],mix.inputs[1])
    nt.links.new(shine.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    for sign in (-1,1):
        c=.032*sign
        def contour(t,r=1):
            a=tau*t
            return (c+r*.027*cos(a)*(1+.097*sin(a)),.0018*r*r,
                    .022+r*.022*sin(a)+.0018*r*sign*cos(a))
        scroll('wire rims','gold',O,contour,.00155,36,True,g)
        line('brow piece',horn,[contour(j/40) for j in range(-2,22)],.00245,par=g,roundness=1)
        v=[(c,-.001,.022)];f=[]
        for j in range(1,5):
            for k in range(28):
                v.append(contour(k/28,j/4))
                a=(j-1)*28+1+k
                b=(j-1)*28+1+(k+1)%28
                f.append((0,a,b) if j==1 else (a-28,a,b,b-28))
        mesh('lens',lens,v,f,par=g,smooth=True)
        box('spectacle hinge',horn,(sign*.061,.002,.034),(.011,.008,.010),.0018,par=g)
        cyl('hinge pin','gold',(sign*.062,-.002,.034),.00159,.0016,SOUTH,g,N=10)
        dz=.002*sign
        line('folding temple','gold',[(sign*.064,.005,.035),(sign*.061,.011,.037),
             (sign*.049,.016,.038),(0,.021+dz,.036),(-sign*.022,.023+dz,.034)],.00148,par=g)
        line('ear hook',horn,[(-sign*.021,.023+dz,.034),(-sign*.036,.023+dz,.031),
             (-sign*.043,.024+dz,.028),(-sign*.054,.024+dz,.027),(-sign*.059,.024+dz,.029)],.00237,par=g,roundness=1)
        cyl('nose rest','straw',(.009*sign,.006,.021),.003,.011,(0,.26*sign,0),g,10)
    line('spectacle bridge','gold',[(-.008,0,.027),(-.006,-.002,.032),(0,-.003,.033),
             (.006,-.002,.032),(.008,0,.027)],.00193,par=g,roundness=1)
    # White thread splint where one hinge has worn through.
    for j in range(4):
        hoop('eyeglass mend','white',(-.061,.004,.032+j*.00172),.0067,.00098,g,13)

def measuring_set():
    # Mismatched graduated tin spoons on a shared ring, tucked into the
    # space between the two bunches on the rail.
    link=group('spice measures',(1.374,3.328,1.25))
    scroll('keeper','tin',O,lambda t:(.003*sin(tau*t),.012*cos(tau*t),.018*sin(tau*t)-.009),
           .00185,22,True,link)
    for j,(dx,ang,r,c) in enumerate([(-.004,.55,.023,'nickel'),(.004,-.73,.0155,'gold'),(0,-.08,.0187,'tin')]):
        ob=group('measure '+str(j),(dx,-.004*j,-.023),par=link)
        ob.rotation_euler=(-.156*j,ang,.15-.37*j)
        # Neck and rolled edges of a hammered shallow measure.
        scroll('hanger eye',c,O,lambda u:(.0051*cos(tau*u),0,.0051*sin(tau*u)),
               .00158,13,True,ob)
        box('stem of spoon',c,(0,0,-.016),(.011,.0032,.026),.00132,par=ob)
        box('handle flute','iron',(0,-.00165,-.014),(.004,.00065,.014),.00032,par=ob)
        bowl=turned('bowl of measure',c+' iron tin',(0,0,-.020-r*1.2),
             [(0,0),(r*.55,.001),(r*.93,.004),(r,.007,2),(r,.008),(r*.91,.008),
             (r*.85,.005),(r*.67,.003,0),(0,.002)],SOUTH,ob,24)
        bowl.scale.y=1.21

def coin_keep():
    # A pierced old coin tied onto the cord hook for luck. Keep the
    # punched square legible without any inscription on either face.
    g=group('coin loop',(1.67,3.288,1.701))
    scroll('lacquer cord','floss',O,lambda u:(.007*sin(u*tau)+.002*sin(3*u*tau),
           -.003+.003*cos(u*tau),.021*cos(u*tau)-.017),.00182,23,True,g)
    scroll('second turn','red',O,lambda u:(.006*sin(tau*u),-.001-.002*cos(u*tau),
           .022*cos(tau*u)-.018),.00129,22,True,g)
    v=[];f=[]
    for j in range(32):
        a=j*tau/32
        x=cos(a);z=sin(a);r=.00535/max(abs(x),abs(z))
        for h,y in [(r,-.002),(.0175,-.002),(.0175,.001),(r,.001)]:
            v.append((h*x,y-.004,h*z-.055))
        for k in range(4):
            b=4*j+k;l=4*j+(k+1)%4
            f.append((b,l,(l+4)%128,(b+4)%128))
    coin=pigment('Cast copper cash','#94713E',.452,.65,87,'#415543',d=.00053,v=.49)
    mesh('brass cash',coin,v,f,par=g)
    # Remains of its knocked and burnished beaded border.
    for i in (0,1,2,4,5,10,11,12,14,15,16,17,19):
        a=tau*i/20
        cyl('bead on cash','verdigris' if i%3 else 'gold',
            (.01364*cos(a),-.0061,.01364*sin(a)-.055),.00114,.0011,SOUTH,g,8)
    arch('brass rim','nickel',0,-.0064,-.055,.01655,0,tau,.0012,g,30)
    line('square punch','verdigris',[(x,-.0065,-.055+z)
         for x,z in [(-.0059,.0059),(.0059,.0059),(.0059,-.0059),(-.0059,-.0059)]],.001,True,g)
    for j in range(2):
        scroll('coin hitch','red',(.0025*j-.001,-.005,-.043),lambda u:
               (.00056*cos(u*tau),.005*sin(u*tau),.009*cos(u*tau)),.00141,16,True,g)
    for j in range(4):
        hoop('twill knot','twine' if j==1 else 'floss',(0,-.003,-.029-.0026*j),.0047,.00155,g,12)
    for j in range(7):
        line('tassel','red' if j%3 else 'floss',[(0,-.003,-.059),(.001*cos(j),-.004,-.068),
             (.003*cos(j),-.004,-.079),(.007*sin(j+1),-.004-.003*sin(j),-.098-.005*sin(3.7*j))],
             .00151,par=g)
    for j in range(2):
        hoop('silk tie','gold',(0,-.004,-.076-.002*j),.00395,.00133,g,10)
    for f,d in LIFT:
        g.rotation_euler.y=rad(-3.8+.46*d+2.8*sin(.35*f))
        g.rotation_euler.x=rad(-3.5-.26*d)
        g.rotation_euler.z=rad(-15+1.4*d)
        g.keyframe_insert('rotation_euler',frame=f+3)

def scale_and_controls():
    # Two contrasting scales read through one shared pane of mica.
    print_black=pigment('Lacquer beneath scale','#292526',.72,g=0)
    print_ivory=pigment('Tuning enamel','#F5DB95',.52,g=0)
    scale_blue=pigment('Lower waveband','#203A36',.42,g=73,v=.14)
    box('short wave strip',scale_blue,(.095,-.05917,.110),(.086,.00023,.0126),0,par=radio)
    box('band divider',print_black,(.095,-.0592,.127),(.086,.00015,.0023),0,par=radio)
    ivory=pigment('Replacement urea plastic','#DFCA9F',.31,g=122,wear='#A6814C',coat=.36,d=.00008)
    for o in list(radio.children):
        n=o.name[5:].split('.')[0]
        if n=='set_ticks':
            o.data.materials[0]=print_black
            o.scale.x=2.29
            o.scale.z=.76
        if n=='fine scale':
            o.data.materials[0]=print_ivory
            o.scale.x=1.57
        if n=='scale divisions':
            o.data.materials[0]=print_black
            o.scale.x=1.35
        if n=='calibration':
            o.data.materials[0]=print_black
            o.data.bevel_depth=.00083
        if n=='set_knob' and o.location.x<.07:
            if o.location.y<-.06:o.data.materials[0]=ivory
        if n=='milled flutes' and o.name.endswith('flutes'):
            o.data.materials[0]=m['straw']
    # Clip on top of the hairline slider and a tab at the favourite setting.
    box('needle bracket','red',(.107,-.06036,.1495),(.0064,.00044,.0044),0,par=radio)
    box('pointer tip','straw',(.107,-.06025,.106),(.0036,.0003,.004),0,par=radio)
    mesh('filed station mark','red',[(.103,-.061,.096),(.111,-.061,.096),(.107,-.061,.102)],
            [(0,1,2)],par=radio).modifiers.new('Dot of lacquer','SOLIDIFY').thickness=.00038
    # Old dust in the crevice at the lip of the receiving set.
    rand=random.Random(SEED+379)
    ob=bpy.data.objects[P+'set_mesh']
    # A single chamfer is enough on 0.7mm thick wire.
    ob.modifiers[0].segments=1
    # Make settled dust persistent on every piece of the lattice, based on
    # height in local radio coordinates. This includes the bowed dent.
    for j,mat in enumerate(list(ob.data.materials)):
        copy=mat.copy()
        copy.name=P+'Settled ash '+str(j)
        ob.data.materials[j]=copy
        nt=copy.node_tree
        bs=nt.nodes.get('Principled BSDF')
        def node(n):return nt.nodes.new('ShaderNode'+n)
        link=nt.links.new
        tc=node('TexCoord')
        tc.object=radio
        dirt=node('TexNoise')
        dirt.inputs['Scale'].default_value=52
        dirt.inputs['Detail'].default_value=3
        link(tc.outputs['Object'],dirt.inputs[0])
        xyz=node('SeparateXYZ')
        link(tc.outputs['Object'],xyz.inputs[0])
        fade=node('MapRange')
        fade.inputs['From Min'].default_value=.021
        fade.inputs['From Max'].default_value=.081
        fade.inputs['To Min'].default_value=1.16
        fade.inputs['To Max'].default_value=0
        link(xyz.outputs['Z'],fade.inputs[0])
        blot=node('Math');blot.operation='MULTIPLY'
        link(fade.outputs[0],blot.inputs[0]);link(dirt.outputs[0],blot.inputs[1])
        for slot,tint in [('Base Color',s.linear('#644B31')),('Roughness',(.86,)*3)]:
            p=bs.inputs[slot]
            mix=node('MixRGB')
            link(blot.outputs[0],mix.inputs[0])
            link(p.links[0].from_socket,mix.inputs[1])
            mix.inputs[2].default_value=(*tint,1)
            link(mix.outputs[0],p)
    v=[];f=[]
    for j in range(104):
        x=rand.uniform(-.143,.035)
        z=.022+.004*int(rand.random()**3*9)+rand.uniform(-.0003,.00076)
        y=-.05995-rand.uniform(0,.00074)
        q=len(v);r=rand.uniform(.00036,.00149)
        v.extend([(x-r,y,z),(x+r,y-.00016,z+.00033),(x+r*.49,y,z+r),(x,y-.0006,z+.00041)])
        f.extend([(q,q+1,q+3),(q+1,q+2,q+3),(q+2,q,q+3)])
    mesh('clogged mesh','dust',v,f,par=radio)
    # Burnished surround on the replacement. The original large knob is cracked.
    cyl('replacement boss',ivory,(.064,-.0751,.056),.0089,.00148,SOUTH,radio,24)
    box('black hairline','ink',(.0619,-.0763,.0618),(.00215,.00067,.0087),0,(0,-.47,0),radio)
    arch('gold piping','gold',.064,-.0759,.056,.0094,0,tau,.00072,radio,28)
    for j in range(3):
        line('fracture','crack',[(.128,-.0759,.046),(.130+j*.002,-.0759,.043-j*.001),
             (.133+.0006*j,-.0758,.041-j*.002)],.00052,par=radio)
    # Oblique scratches across the old coating.
    scars('key scratches','straw',[(.098,-.05348,.017,.024,.0031,.00137),
             (.053,-.05335,.074,.013,.0093,.00131),(.131,-.05332,.084,.016,.0054,.00138)],radio)

def grille_patch():
    # One end of the loose grille secured to the cabinet by a short strip
    # of brittle khaki linen tape. Curl up a frayed corner.
    gum=pigment('Bandage gum','#AA8048',.74,g=81,wear='#725032',d=.00025,st=(.41,2,5),v=.43)
    v=[];f=[]; edge=[]
    for i in range(15):
        t=i/14
        for j in range(9):
            u=j/8-.5
            x=-.1607+.034*t+.004*u
            y=-.06115+.00034*cos(13*u+4*t)
            if i in (0,14):x+=.0011*sin(5*j)
            if x<-.148:
                y+=.017*((x+.148)/.014)**2
            z=.055-.018*t+.017*u+.00042*sin(6*t+2*j)
            y-=.0024*max(0,(t-.62)/.38)**3*(.5+u)
            v.append((x,y,z))
            if j==8:edge.append((x,y-.00025,z))
            k=len(v)-1
            if i and j:f.append((k-10,k-1,k,k-9))
    o=mesh('loose screen tape',gum,v,f,par=radio,smooth=True)
    o.modifiers.new('Cotton fabric','SOLIDIFY').thickness=.00047
    line('fraying edge','twine',edge,.00049,par=radio)
    for j in (0,1,4,7):
        p=Vector(v[-9+j])
        line('tape thread','straw',[p,p+Vector((.0011,-.0009,.0005)),
            p+Vector((.0031,-.0013,-.0011*j/5))],.00044,par=radio)

def tack_scars():
    # A trail of empty pins and two holes where heavy hooks have pulled out.
    # Keep them in the exposed strips around the calendars and the old invoice.
    holes=[(1.147,1.800),(1.157,1.683),(1.271,1.945),(1.261,1.927),
        (1.686,1.729),(1.740,1.696),(1.320,1.551),(1.481,1.534),
        (1.477,1.542),(1.557,1.932),(1.580,1.562),(1.748,1.560)]
    rand=random.Random(SEED+59)
    for j,(x,z) in enumerate(holes):
        r=rand.uniform(.00141,.00305)
        if j in (5,6):r=.0035
        y=FACE-.00074
        v=[];f=[]
        for k in range(10):
            a=tau*k/10
            t=r*rand.uniform(.85,1.23)
            v.append((x+t*cos(a),y-.00042,z+t*sin(a)))
            v.append((x+1.43*t*cos(a),y,z+t*sin(a)*rand.uniform(1.33,1.71)))
            f.append((2*k,2*k+1,(2*k+3)%20,(2*k+2)%20))
        f.append(tuple(range(0,20,2)))
        hole=mesh('old hook hole','heart' if j%3 else 'rust',v,f)
        hole.data.materials.append(m['black'])
        hole.data.polygons[-1].material_index=1
        scars('pressed fibres','crack',[(x,y-.00036,z,-.0009,-r*rand.uniform(2,7),.0013)])
    # Rust on the knuckles and two split veneer edges beside old strap fittings.
    for j,z in enumerate([1.189,1.527,1.865]):
        scars('oxide under hinge','rust',[(1.105+i*.004+.002*sin(i),FACE-.00921,z-.013,
              .0014,-.012-.017*(sin(i*.78+j)+1),.0017+.00085*cos(i)) for i in range(4)])
        for k in [-1,1]:
            cyl('bearing seat','iron' if j!=1 else 'gold',(1.078,FACE-.011,z+.011*k),.0075,.0023,N=12)
    # Exposed pale grain gives the shelf a lighter ragged edge, interrupted
    # where the ironwork, the book and shims have protected the old stain.
    for col,drift in [('heart',.001),('kraft',.0006),('dust',.0004)]:
        marks=[]
        for i in range(27):
            x=rand.uniform(1.267,1.544)
            z=1.3105+.00132*sin(x*112)+rand.random()*.00127
            marks.append((x,3.19121-rand.random()*.00015,z,rand.uniform(.006,.062),
                    rand.uniform(-.0023,.0014),rand.uniform(.0005,.00154)+drift))
        scars('hand wear',col,marks)

def braided_lead():
    # Cotton-insulated power lead with a pale spiral tracer and a dark
    # brick-coloured tracer woven through the fabric. Vary the lay at kinks.
    for n in ('mains lead','set feed','slack flex'):
        o=bpy.data.objects[P+n]
        cotton=pigment('Cotton flex '+n,'#332422',.69,g=145,wear='#63452D',d=.00051)
        o.data.materials[0]=cotton
        for k,sp in enumerate(o.data.splines):
            p=[Vector(pt.co[:3]) for pt in sp.points]
            if sp.use_cyclic_u:p.append(p[0])
            total=0
            last=None
            side=Vector((0,1,0))
            for i,(a,b) in enumerate(zip(p,p[1:])):
                tangent=(b-a).normalized()
                l=(b-a).length
                if l<.00005:continue
                side=(side-tangent*tangent.dot(side)).normalized()
                cross=side.cross(tangent)
                # One little bar in a woven rope lies proud every centimetre.
                if last is None:last=.00231
                while last<l:
                    c=a+tangent*last
                    ang=1.73*i+.534*k
                    pts=[]
                    for j in range(4):
                        t=ang+1.08*j
                        pts.append(c+tangent*(j-1.5)*.00154+(side*sin(t)+cross*cos(t))*.00405)
                    line('cotton chevron','twine' if (int((total+last)*80)+k)%4==0 else 'rubber',pts,.00054)
                    last+=.0125
                total+=l
                last-=l
    # The old black tape has lifted, showing the blue cloth layers beneath.
    line('frayed repair','blue',[(1.622,3.318,1.553),(1.619,3.315,1.546),
        (1.623,3.313,1.537),(1.628,3.314,1.531)],.00236)

def rising_draught():
    # The brass rail anchors the towel. Only the hanging fronts react.
    pulse=[(1,.06),(8,.31),(16,.15),(25,0),(31,.44),(35,.33),(46,0),
           (59,.09),(65,.66),(73,.25),(81,0),(87,.54),(91,1),(98,.03),
           (101,.27),(107,.91),(110,.74),(114,.87),(118,.11),(122,.23)]
    def cloth(x,y,z):
        u=(x-1.247)/.095
        t=max(0,(1.245-z)/.142)
        w=t**1.29*max(0,min(1,(3.34-y)/.012))
        return (x+.008*w,y-w*(.009+.004*sin(19*u+t*3)),z+w*(.004+.007*u))
    for n in ('striped press cloth','rag seam','rag selvedge'):
        keys(bpy.data.objects[P+n],'Breathing cloth',cloth,pulse)
    def strand(x,y,z):
        v=min(1,max(0,(x-1.531)/.067))
        return (x+v*v*.016,y-.015*v,z+(v**3)*.013)
    # Tension travels from the bobbin over the lip, then the free end whips.
    thread=bpy.data.objects[P+'trailing cotton']
    keys(thread,'Loose cotton',strand,[(f-2,d) for f,d in pulse])
    keys(thread,'Free end',lambda x,y,z:
         (x+max(0,1.98-z)*.28,y,z+max(0,1.98-z)*.26),
         [(f+(1 if i%2 else 0),d/18) for i,(f,d) in enumerate(LIFT)])
    # Fold of paper shim at a front foot quivers just off the shelf.
    def lift(x,y,z):
        t=min(1,max(0,(SILL-z)/.018))
        return (x+.003*t*t,y-.012*t*t,z+.006*t*t)
    keys(bpy.data.objects[P+'frayed dog ear'],'Turning over',lift,
            [(f+1.5,d/18) for f,d in LIFT])
    # A quick ripple in the two loose copies, held by the jaws at the top.
    for index,h,amount in [(2,.171,.016),(4,.132,.013)]:
        ob=bpy.data.objects[P+'tear off chit '+str(index)]
        def skew(x,y,z):
            t=max(0,-z/h)
            return x+amount*t*t,y-t*t*(.009+x*.08),z+t**3*(.008-.13*x)
        keys(ob,'Caught sideways',skew,[(f+(.5 if index==2 else -2.5),d) for f,d in pulse])
    # A beat behind the gust, movement concentrates in the tassel's cut ends.
    weight=bpy.data.objects[P+'coin loop']
    tassel=next(o for o in weight.children if o.name.startswith(P+'tassel'))
    keys(tassel,'Silk',lambda x,y,z:(x+.43*max(0,-z-.078),y-.16*max(0,-z-.078),z),
           [(f+5,d/18) for f,d in LIFT])

def sewing_tin():
    # Two safety pins of different gauges rescued onto the bail of the green tin.
    tin=bpy.data.objects[P+'enamel tub']
    for i,(t,lean,length) in enumerate([(.42,.19,.051),(.498,-.106,.035)]):
        a=t*pi
        p=(.047*cos(a),-.05*sin(a),.132*.84-.045*sin(a))
        pin=group('safety pin',p,par=tin)
        pin.rotation_euler=(-.092,lean,.49 if i else .271)
        col='tin' if i==0 else 'gold'
        w=.104*length
        scroll('spring eye',col,(0,0,-w*.8),
            lambda u:(w*cos(u*tau*1.61),.0028*sin(u*tau*1.61),w*sin(u*tau*1.61)),.00095,23,False,pin)
        for j in (-1,1):
            line('pin shank',col,[(j*w,0,-w*.8),(j*w*1.28,-.0009,-length*.45),
               (j*w*.98,-.002,-length+.007),(j*w*.73,-.002,-length+.003)],.00093,par=pin)
        box('pin clasp',col,(0,-.002,-length+.003),(w*2.07,.004,.0081),.00177,par=pin)
        line('notch','iron',[(-w*.68,-.004,-length+.003),(w*.02,-.004,-length+.006)],
                .00067,par=pin)
    # Enamel chips concentrated just below the rolled edge.
    rand=random.Random(SEED+103)
    for g,c,h,r in [(tin,'green',.132,.044),
            (bpy.data.objects[P+'enamel tub.001'],'milk',.091,.038),
            (bpy.data.objects[P+'enamel tub.002'],'blue',.152,.051)]:
        v=[];f=[];idx=[]
        for j in range(59):
            a=rand.uniform(-1.27,1.24)
            z=rand.uniform(.012,h-.019)
            if j%2:z=.010+rand.random()*.009
            if j%4==1:z=h-.024+rand.random()*.006
            rx=rand.uniform(.00057,.0031)
            rz=rand.uniform(.00048,.0019)
            k=len(v)
            for i in range(8):
                u=tau*i/8
                phase=a+cos(u)*rx/r*rand.uniform(.63,1.39)
                height=z+sin(u)*rz*rand.uniform(.52,1.19)
                rr=r-.00121-.0042*max(0,cos(phase-pi*.5+1.8))**27*sin(pi*height/h)**4
                rr+=.00043*sin(3*(phase-pi*.5)+.3)*sin(pi*height/h)
                v.append((rr*sin(phase),-rr*cos(phase),height))
            f.append(tuple(range(k,k+8)));idx.append(rand.choice([0,0,1,2]))
        o=mesh('scoured enamel','rust',v,f,par=g)
        for mat in ['tin','crack']:o.data.materials.append(m[mat])
        o.data.polygons.foreach_set('material_index',idx)
    # One lid put on hastily, just catching on the inner bead.
    lid=bpy.data.objects[P+'lever lid']
    lid.rotation_euler.y=.074
    lid.location.z+=.00282
    lid.location.x+=.0019
    knob=bpy.data.objects[P+'lid handle']
    knob.location.z+=.00282
    knob.rotation_euler.y=.074
    knob.location.x+=.00294

def check_tag():
    # A cloth swatch tucked through the top parcel's cross-tie. The two
    # short blue stripes distinguish the parcel after wrapping.
    g=bpy.data.objects[P+'wrapped ration.001']
    v=[];f=[];idx=[]
    for j in range(23):
        t=j/22
        for i in range(9):
            u=i/8
            x=.004+.031*u+.013*t
            y=-.0493-.0026*sin(t*pi)-.006*t*t+.00081*sin(10*u+4*t)
            z=.053-.068*t+.0039*u-.00146*sin(7*u)*t*t
            if j==22:z+=.0016*cos(2*i)
            v.append((x,y,z))
            k=len(v)-1
            if i and j:
                f.append((k-10,k-1,k,k-9))
                idx.append(1 if j in (16,18,19) else (2 if i in (1,8) else 0))
    o=mesh('parcel swatch','white',v,f,par=g,smooth=True)
    for c in ['blue','straw']:o.data.materials.append(m[c])
    o.data.polygons.foreach_set('material_index',idx)
    o.modifiers.new('Raw linen','SOLIDIFY').thickness=.00062
    def curl(x,y,z):
        u=max(0,(.037-z)/.052)
        return (x+.010*u*u,y-.022*u**2,z+.009*u**2.8)
    keys(o,'Linen edge',curl,[(f+3,.92*(d/18)**.7) for f,d in LIFT])
    # The tack holds swatch and twine together.
    cyl('tack head','gold',(.011,-.051,.048),.0043,.0023,SOUTH,g,12)
    cyl('tack shadow','ink',(.011,-.0523,.048),.00145,.0006,SOUTH,g,10)

def jar_finish():
    # A darker second dip of the glaze has run down the shoulders, and tiny
    # pits interrupt the glossy surface near the foot of each drip.
    for idx,c in enumerate(['cocoa','amber','stone']):
        mat=m[c];nt=mat.node_tree;link=nt.links.new
        def node(s):return nt.nodes.new('ShaderNode'+s)
        bs=nt.nodes.get('Principled BSDF')
        xyz=node('TexCoord')
        sep=node('SeparateXYZ')
        link(xyz.outputs['Generated'],sep.inputs[0])
        mul=node('VectorMath')
        mul.operation='MULTIPLY'
        mul.inputs[1].default_value=(21,21,1.21)
        link(xyz.outputs['Generated'],mul.inputs[0])
        noise=node('TexNoise')
        noise.inputs['Scale'].default_value=1
        noise.inputs['Detail'].default_value=2.3
        link(mul.outputs[0],noise.inputs[0])
        matte=node('Math');matte.operation='MULTIPLY_ADD'
        link(noise.outputs[0],matte.inputs[0])
        matte.inputs[1].default_value=.373
        link(sep.outputs['Z'],matte.inputs[2])
        mask=node('MapRange')
        mask.inputs['From Min'].default_value=.805+.017*idx
        mask.inputs['From Max'].default_value=.84+.017*idx
        link(matte.outputs[0],mask.inputs[0])
        col=bs.inputs['Base Color']
        mix=node('MixRGB')
        mix.blend_type='MULTIPLY'
        link(mask.outputs[0],mix.inputs[0])
        link(col.links[0].from_socket,mix.inputs[1])
        mix.inputs[2].default_value=(.486,.46,.283,1)
        link(mix.outputs[0],col)
        # Worn pale pinhead spots form a band on the salt-glazed body.
        g=bpy.data.objects[P+'preserve crock'+('.%03d'%idx if idx else '')]
        r,h=[(.074,.204),(.087,.249),(.061,.161)][idx]
        rand=random.Random(SEED+187+idx)
        v=[];f=[];ids=[]
        for j in range(95):
            a=rand.uniform(-1.23,1.49)-g.rotation_euler.z
            zf=rand.uniform(.455,.709)
            if j%3==0:zf=.586+rand.random()*.02
            size=.00035+rand.random()**2*.00168
            k=len(v)
            for i in range(6):
                b=a+size*cos(tau*i/6)/r
                z=zf*h+size*1.2*sin(tau*i/6)
                t=z/h
                rr=r*(1-.05*(.592-t)/.149 if t<.592 else 1-.034*(t-.592)/.12)
                rr=rr*(1+.009*sin((b-pi*.5)*3+2*z)+.006*sin((b-pi*.5)*7))+.00033
                v.append((rr*sin(b),-rr*cos(b),z))
            f.append(tuple(range(k,k+6)));ids.append(rand.choice([0,0,0,1,2]))
        o=mesh('salt pits','crack',v,f,par=g)
        for mat in ['heart','twine']:o.data.materials.append(m[mat])
        o.data.polygons.foreach_set('material_index',ids)
    # Darkened cotton wet from the mouth of the brine jar.
    for o in bpy.data.objects[P+'preserve crock.001'].children:
        if o.name.startswith((P+'bow ',P+'neck binding')):o.data.materials[0]=m['kraft']
