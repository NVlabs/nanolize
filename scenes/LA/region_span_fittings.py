"""Cable supports and gate hardware on the moving S-IC forward service arm.
All centres in the local gauge of the last truss post. No carrier parts."""
from math import cos, sin, tau
from random import Random
from mathutils import Vector
from region_span_shop import X,Y,Z,Part,rounded
from region_span import SIDES, END_GATE, GUIDE_Z, head, nick, welding

def conduit(b):
    """Armoured interlock circuit. Clipped to the kick plate, down to the
    lower tray at the forward end. The boxes are closed and safety wired."""
    clips=b.shop('Guard clips',.00145)
    hardware=b.shop('Conduit glands')
    wire=b.shop('Interlock conduit')
    small=b.shop('Box lid returns',.001)
    # The first canted diagonal goes into the guard sill at an angle. A
    # tapered splice on a fixed packing piece ties down the projecting leg.
    p=Vector((-.937,1.282,-1.063))
    clips.prism(p,Y,Z,[(-.108,.045),(-.046,.116),(.055,.028),
                        (.085,-.026),(.051,-.096),(-.062,-.09)],.016,'repair')
    clips.box(p+.013*X,(.022,.115,.161),'wine')
    for dy,dz in ((-.054,.061),(-.02,-.043),(.048,-.026)):
        head(b,hardware,p-.008*X+dy*Y+dz*Z,-X,.016,'zinc' if dz>0 else 'wine')
    welding(b,wire,p+.006*X-.058*Y-.089*Z,p+.006*X+.054*Y-.094*Z,.005,'oxide')
    # Heavy clamp at the corner just before this run drops out of sight.
    for y in (.420,.917,1.51,2.276,2.869,3.36,3.715,4.269):
        x=-1.094
        q=Vector((x,y,-1.116))
        # Small bent angle tied into the web of the toe guard.
        clips.box(q+.111*X,(.145,.039,.036),'wine')
        clips.box(q+.031*X+.01*Z,(.017,.039,.086),'repair')
        hardware.rod(q-.017*Y,q+.018*Y,.022,'seal',12)
        hardware.rod(q-.012*Y,q+.009*Y,.025,'zinc' if y<1.1 else 'tin',14)
        clips.box(q+.021*X+.031*Z,(.013,.026,.047),'iron')
        head(b,hardware,q+.015*X+.039*Z,-X,.008,'zinc',0)
    x=-1.094
    z=-1.116
    boxes=[(1.908,.267,.148,'iron'),(3.946,.197,.126,'wine')]
    for j,(y,w,h,m) in enumerate(boxes):
        c=Vector((x,y,z))
        # Die-cast body, black gasket, folded cover, and two feet.
        clips.box(c,(.094,w,h),m)
        for s in SIDES:
            t=c+s*(w*.5-.039)*Y
            clips.box(t+.112*X,(.138,.042,.055),'wine')
            clips.box(t+.17*X,(.017,.064,h+.01),'repair')
            stem=c+s*(w*.5-.006)*Y
            hardware.rod(stem,stem+s*.046*Y,.03,'tin',6,roll=.26+.107*s,smooth=False)
            hardware.rod(stem+s*.039*Y,stem+s*.073*Y,.022,'warm',14,bevel=.002)
            hardware.rod(stem+s*.066*Y,stem+s*.077*Y,.020,'black',12)
            hardware.rod(stem+s*.056*Y,stem+s*.06*Y,.023,'iron',14)
        small.box(c-.046*X,(.006,w+.007,h+.004),'seal')
        small.box(c-.053*X,(.01,w+.012,h+.009),'tin' if j else 'iron')
        small.box(c-.06*X,(.005,w-.066,h-.025),m)
        small.box(c-.024*X+(h*.5+.008)*Z,(.087,w+.019,.008),'wine')
        # Closed blanking boss and the outline of a brushed touch-up.
        back=c-.064*X+.008*Z+.017*Y
        hardware.rod(back+.009*X,back-.009*X,.031,'iron',16,bevel=.003)
        hardware.rod(back-.006*X,back-.017*X,.021,'zinc' if j else 'tin',6,roll=.15,smooth=False)
        for side in SIDES:
            for up in SIDES:
                pos=c-.058*X+(w*.5-.014)*side*Y+(h*.5-.012)*up*Z
                head(b,hardware,pos,-X,.0075,'warm' if up+side==0 else 'tin')
        # Short earth jumper around a gland, with crimp sleeves.
        eye=c-.058*X-(w*.5-.014)*Y-(h*.5-.012)*Z
        end=c-.009*X-(w*.5+.05)*Y-.014*Z
        points=[eye-.005*X,eye-.022*Y-.014*X,eye-.073*Y-.016*Z,
                end-.045*Z-.027*Y,end]
        wire.tube(rounded(points,.019,4),.0037,'warm',7)
        hardware.rod(end-.01*Z,end+.001*Z,.007,'zinc',8)
    # Outer bend stays beyond the chord until level with the lead clamp.
    path=[(x,1.774,z),(x,.39,z),(-1.19,.278,z),(-1.19,.193,-1.213),
          (-1.19,.193,-1.604),(-1.107,.136,-1.604)]
    wire.tube(rounded(path,(.084,.087,.094,.060),8),.0145,'black',12)
    wire.rod((x,2.035,z),(x,3.854,z),.0156,'tin',14)
    wire.tube(rounded([(x,4.036,z),(x,4.362,z),(x,4.466,z+.056),
                       (-.897,4.466,z+.056)],.074,6),.014,'black',12)
    # Bend protection on the down leg, deliberately not equally spaced.
    for z0 in (-1.264,-1.308,-1.472):
        q=Vector((-1.19,.193,z0))
        hardware.rod(q-.012*Z,q+.013*Z,.018,'tin' if z0< -1.3 else 'iron',14,bevel=.001)
    small.box((-1.178,.193,-1.472),(.039,.031,.046),'wine')
    clips.bar((-1.167,.194,-1.472),(-1.01,.195,-1.506),.031,.024,'wine',Y)
    # A lead crossing a filled hole should be visibly seated in its gland.
    q=Vector((-.916,4.466,z+.056))
    hardware.rod(q+.012*X,q-.027*X,.029,'oxide',14)
    hardware.rod(q-.024*X,q-.051*X,.024,'tin',6,smooth=False)

def pipe_work(b):
    """Axial folded seams in the metal jacketing, terminated at collars.
    The elbow segments are rolled separately from the straight spools."""
    p=b.shop('Folded seam')
    q=b.shop('Band ears',.0012)
    x=-1.133
    for j,(a,c) in enumerate(((2.161,2.372),(2.449,2.793),(2.83,3.294),
                               (3.71,3.746),(3.789,4.817),(4.863,5.167),(5.207,6.27))):
        v=Vector((x,a,.32))
        d=Vector((-cos(.13*j-.28),0,sin(.13*j-.28)))
        o=v+d*.0667
        p.rod(o,o+Y*(c-a),.0029,'tin' if j%2 else 'warm',7)
        if j in (2,4,6):
            y=c-.128
            z=Vector((x,y,.32))
            p.rod(z-.006*Y,z+.006*Y,.0686,'iron',22,bevel=.0012)
            p.rod(z+.004*Y,z+.009*Y,.0695,'cold',22)
    # Rolled elbow beads at the tangent points, and nuts on the formerly
    # bare inboard face of the first run's gasket.
    for start,d in ((Vector((x,1.982,.32)),Y),
                    (Vector((x,1.244,.859)),Y),
                    (Vector((x,1.227,.859)),Y),
                    (Vector((x,b.end-1.611,.88)),Y)):
        p.lathe(start,d,[(-.008,.065),(-.005,.068),(-.002,.069),
                         (.003,.069),(.008,.065)],'tin',23)
    v=Vector((x,2.41,.32))
    for j in range(6):
        phi=tau*(j-.22)/6
        t=v+.088*(X*cos(phi)+Z*sin(phi))
        head(b,p,t+.026*Y,Y,.011,'iron' if j in (2,3) else 'tin',1)
        p.rod(t+.035*Y,t+.042*Y,.006,'zinc',9)
    for i,y in enumerate((2.12,2.81,3.77,4.84,5.19)):
        v=Vector((x,y,.32))
        # Closing eyes at the end of a split ring.
        w=v-.077*X
        a=.026-.004*(i%2)
        for sig in SIDES:
            q.box(w+sig*.012*Z,(.037,.041,.012),'tin' if i!=3 else 'repair')
        p.rod(w-.008*X-.026*Z,w-.008*X+a*Z,.009,'iron',10)
        head(b,p,w-.008*X+.018*Z,Z,.011,'warm' if i==2 else 'zinc',0)
    # The first clamp straddles a short patch on the straight run.
    for j,y in enumerate((2.92,3.181)):
        v=Vector((x,y,.32))
        p.lathe(v,Y,[(0,.065),(.003,.069),(.018,.070),(.022,.067)],'tin',22)
    p.rod((x,2.93,.32),(x,3.193,.32),.0681,'tape',26,bevel=.001)
    for j in range(5):
        v=Vector((x,2.951+.045*j,.32))
        p.lathe(v,Y-.067*X,[(0,.067),(.004,.0697),(.008,.068),(.012,.067)],'tape',22)

def tab(b,p,block,side,x,z):
    """Vacant pins leave real holes in these quick-release cover lugs.
    A shoulder broadens the web against the jamb. A rolled rim fronts the bore."""
    c=Vector((x-.089*side,END_GATE-.082,z))
    d=side*X
    # Inner ring to tangential circle to rectangular weld foot. The bore
    # and its rusty rim go through the stock, with no dark disc over it.
    pts=[]; rim=[]
    for j in range(24):
        a=tau*(j+.5)/24.
        dx,dy=cos(a),sin(a)
        if dx<=0: t=.032
        else: t=min(.082/dx,.032/abs(dy))
        pts.append(c+t*(dx*d+dy*Z))
        rim.append(c+.014*(dx*d+dy*Z))
    n=d.cross(Z)
    p.rings([[q+s*n for q in ring] for ring,s in
             ((rim,-.006),(pts,-.006),(pts,.006),(rim,.006))],
             'repair' if z>0 else 'wine',loop=True)
    p.lathe(c,-Y,[(-.005,.012),(-.005,.0146),(.006,.0146),(.006,.02),
            (.007,.021),(.008,.019),(.008,.012)],'pitted',20,closed=True,
            smooth=[False,True,False,True,True,False,True])
    block.box(c+.061*d+.014*Y,(.045,.038,.071),'red')
    q=c+.053*d-.004*Y
    welding(b,p,q+.03*Z,q-.03*Z,.0038,'oxide')
    for k in range(4):
        a=b.rng.uniform(.16,3.95)
        q=c-.008*Y+.015*(X*cos(a)+Z*sin(a))
        nick(b,p,q,X*sin(a)-Z*cos(a),X*cos(a)+Z*sin(a),.006,.002,'wear')
    return c


def split_ring(p,path,r=.00185,m='tin'):
    p.tube(rounded(path,.007,4),r,m,8)


def return_wire(b,p,eye):
    """Two bent eyes and a sleeved tether retain the port cover's shear pin.
    The crimp and the rolled sleeve ride with the free length, not the post.
    Integrate its pendulum about the line through both eyes."""
    import sim
    from region_span import load_response
    # Hook into the turned-out loop at the bottom of the 30.8 mm pin.
    q=Vector((.914,END_GATE-.0765,-.537))
    a=q-.032*Y-.024*Z
    split_ring(p,[q-.015*Y,q+.008*Y,q+.012*Y-.009*Z,
                  q+.002*Y-.021*Z,a,a+.005*Z,q-.006*Y-.003*Z],.0019,'warm')
    c=eye-.03*Y-.044*Z
    split_ring(p,[eye-.022*Y,eye+.012*Y,eye+.019*Y-.018*Z,
                  eye+.014*Y-.041*Z,c,c+.009*Z,eye-.013*Y+.003*Z],.0025,'zinc')
    # Return a little over a tenth of a metre below the fastener.
    h=c.z-a.z
    u=(c-a)-h*Z
    L=u.length
    u.normalize()
    path=[u*x+Z*z for x,z in sim._catenary(L,h,.316,36)]
    # Ease the bend around the pulled cable's minimum radius.
    for j in range(3):
        path[1:-1]=[(t+s*2+v)*.25 for t,s,v in zip(path,path[1:],path[2:])]
    cable=Part(b,'Captive return',0,1)
    cable.tube(path,.00335,'warm',10)
    for index in (1,32):
        v=path[index]
        axis=(path[index+2]-v).normalized()
        cable.lathe(v,axis,[(0,.004),(.002,.006),(.012,.006),
                             (.013,.005),(.016,.006),(.022,.006),(.023,.0035)],'tin',12)
        cable.rod(v+.004*axis,v+.007*axis,.0066,'cold',10)
    cable.tube(path[8:14],.0046,'black',10)
    ob=cable.commit()
    ob.location=a-b.end*Y
    ob.rotation_mode='AXIS_ANGLE'
    ob.rotation_axis_angle=(0.,*(c-a).normalized())
    load_response(b,ob,b.end-a.y,a.x,.084,.18,3,flex=path)


def front_hardware(b):
    """Pin ears, grease nipple and an occasional worn flat on the keeper."""
    rim=b.shop('Vacant pin holes')
    block=b.shop('Old clamp pads',.0015)
    pin=b.shop('Latch oilers')
    for side in SIDES:
        x=-1.099 if side<0 else .91
        # Empty at countdown. The three upper/port eyes used to take a
        # removable cover, the fourth eye carries the safety cable.
        tab(b,rim,block,side,x,.095 if side>0 else .113)
        c=tab(b,rim,block,side,x,-.641)
        if side==1:
            return_wire(b,rim,c)
        z=-.103 if side<0 else -.182
        pt=Vector((x,END_GATE-.103,z))
        n=-X*side
        h=pt+n*.071
        pin.lathe(h,n,[(-.004,.023),(0,.024),(.002,.021),(.0024,.015)],
                  'grease',20,smooth=[True,True,False])
        pin.rod(h+n*.001,h+n*.01,.013,'warm',6,roll=.219*side,smooth=False)
        pin.lathe(h,n,[(.008,.009),(.012,.006),(.015,.006),(.02,.008),
                       (.024,.006),(.025,.0034)],'zinc',14)
        # Raised scars on the handle and the thread of oil pressed out
        # between boss and finger. Right catch still has primer on its tang.
        for i in SIDES:
            a=pt+i*.029*X
            pin.rod(a-.002*X,a+.002*X,.026,'grease',18)
        for off in (-.012,.009):
            q=pt+off*X-.0185*Y-.019*Z
            nick(b,pin,q,-Z+.026*Y,X,.075,.0042,'wear' if off>0 else 'oxide')
        # Single lean, dirty witness daub over the bolt and fixed corner.
        h=Vector((x,END_GATE-.064,.338))
        rot=.41*side
        u=cos(rot)*X-sin(rot)*Z
        v=sin(rot)*X+cos(rot)*Z
        nick(b,pin,h-.0161*Y+.011*u,u,v,.005,.0035,'tape')
        nick(b,pin,h+.022*u,u,v,.014,.003,'wear')
        # Abrasion on the lower corner behind the keeper.
        q=Vector((x,END_GATE-.053,-.932))
        for i in (-1,1):
            t=q+i*.056*X-.085*Z
            nick(b,pin,t,-Z,X,.047 if i>0 else .081,.004,'wear')

def cabinet(b):
    """Two captive hasps, a lid hinge and the bond at the forward corner.
    Keep their value down so the box sits behind the silver return bend."""
    box=b.shop('Cabinet folds',.0017)
    h=b.shop('Cabinet hardware')
    x=-.43
    # Only the outboard wall of the four-pole box is near enough to see.
    box.box((x-.002,2.73,.745),(.014,.698,.024),'iron')
    box.box((x+.008,2.73,.449),(.027,.678,.03),'wine')
    for j,y in enumerate((2.492,2.965)):
        u=Vector((x-.007,y,.697))
        box.box(u,(.02,.069,.107),'tin' if j==0 else 'iron')
        for i in SIDES:
            head(b,h,u+.023*i*Y-.01*X-.025*Z,-X,.006,'tin',0)
        h.rod(u-.013*X-.049*Y+.02*Z,u-.013*X+.049*Y+.02*Z,.012,'iron',12)
        box.box(u-.021*X-.006*Z,(.016,.03,.074),'iron')
        hook=u-.026*X-.014*Y
        h.tube(rounded([hook,hook+.075*Z,hook+.087*Z+.009*X,
                        hook+.087*Z+.009*X+.029*Y,hook+.075*Z+.029*Y,
                        hook+.029*Y],.007,3),.004,'tin' if j else 'warm',7)
    for j in range(3):
        a=Vector((x+.078+j*.123,2.382,.767))
        h.rod(a-.064*X,a+.053*X,.0125,'iron',12)
        h.rod(a-.067*X,a-.018*X,.016,'tin',12)
        box.box(a-.04*X-.003*Y-.026*Z,(.047,.014,.049),'iron')
    # A short bonding strap around the hinge. Its studs bite into the
    # edge of the folded cover and the painted side of the steel box.
    a=Vector((x-.007,2.654,.777))
    c=a+.122*Y-.126*Z
    for q in (a,c):
        h.rod(q+.014*X,q-.008*X,.017,'tin',14,bevel=.002)
        head(b,h,q-.008*X,-X,.011,'warm' if q==a else 'tin')
    t=a-.008*X
    h.tube(rounded([t,t-.033*X-.026*Z,t-.036*X+.009*Y-.107*Z,
                    c-.028*X-.036*Z-.075*Y,c-.024*X-.024*Z,
                    c-.007*X],.03,5),.006,'warm',9)
    box.box((x-.002,2.764,.523),(.014,.297,.069),'iron')
    for y in (2.629,2.899):
        head(b,h,(x-.009,y,.523),-X,.007,'zinc',0)


def rubs(b):
    """Wear in the order of assembly. Heat and rain at the welded feet,
    then boots on the push side, palms along the top returns."""
    p=b.shop('Rail palm wear')
    chip=b.shop('Field edge scars')
    g=b.shop('Seat fillets')
    rng=Random(39814)
    rr=rng.uniform
    for side in SIDES:
        x=-1.099 if side<0 else .91
        # A ragged patch follows the cylinder, flush to the curved paint
        # rather than a flat scratch across the space above it.
        for k,y0 in enumerate((-.168,-.105,-.078,.042,.092,.157)):
            a0=rr(.24,1.18)
            half=rr(.052,.135)
            length=min(.179-y0,rr(.018,.069))
            rows=[]
            for j in range(8):
                u=j/7
                pt=Vector((x,y0+length*u,.691))
                q=a0+.043*u+rr(-.022,.022)
                w=half*(1.-3.94*(u-.5)**2)*rr(.63,1.24)
                ring=[]
                for r,a in ((.032,q-w),(.03336,q-w),(.03337,q),
                            (.03335,q+w),(.032,q+w)):
                    ring.append(pt+r*(side*cos(a)*X+sin(a)*Z))
                rows.append(ring[::-1] if side==1 else ring)
            p.rings(rows,('edge','wear','tin','repair','wear','edge')[k],True)
        for y in (-.39,1.29):
            loc=Vector((x if y<0 else .933*side,y,.508 if y<0 else .525))
            for a in (.55,2.62,4.63):
                t=loc+.046*(cos(a)*X+sin(a)*Y)
                p.tube([t+.015*Z,t+.025*Z,t+.038*Z],.002,'oxide',6)
        # The two front struts carry the guide loads. Clipped, darkened
        # edges and off-centre toe welds left by fitting the replacement shoe.
        sole=Vector((.778*side,-.041,-1.136))
        top=b.slide(.47*side,1.486,GUIDE_Z-.205)
        axis=(top-sole).normalized()
        v=axis.cross(X).normalized()
        w=v.cross(axis).normalized()
        n=-v
        a=sole+n*.06542
        for i in SIDES:
            # A line of wear is broken in groups between the gussets.
            for d in (.285,.35,.50):
                q=a+i*.071*w+axis*(d+rr(-.02,.022))
                nick(b,chip,q,axis,w,rr(.035,.125),rr(.004,.009),
                     rng.choice(('weather','edge','oxide','wear')))
            # Bead in the heel of the I section.
            c=sole+.048*n+.019*i*w
            welding(b,g,c+.087*axis,c+.247*axis,.0048,'oxide')
            welding(b,g,c+.345*axis,c+.503*axis,.0046,'repair')
        # A dropped spanner left two bright parallel cuts on the top coat.
        for k in range(4):
            q=a-.056*w+axis*(.374+k*.0034+rr(-.002,.002))
            direction=(w+.37*axis).normalized()
            nick(b,chip,q+rr(.001,.043)*direction,direction,axis,
                 rr(.037,.077),.0014 if k!=2 else .004,'wear' if k<3 else 'wine')
        # Collar-size trace on a replaced foot fastener and liquid squeezed
        # out beside the washer, tight against the land.
        foot=a+.0141*n+axis*(.178 if side>0 else .16)
        for i in SIDES:
            q=foot-.043*axis+i*.043*w
            g.rod(q-.001*n,q+.0004*n,.0211,'damp',18)
            if side*i==1:
                arc=[q+.0224*(cos(.134*j+2.86)*w+sin(.134*j+2.86)*axis)
                     for j in range(13)]
                g.tube(arc,.0013,'wear',6)
    # Downturned flanges on four west bays, one rub on each light-facing
    # arris. Do not lighten the entire web in shade.
    for i in range(4):
        for orient in SIDES:
            x0=(1.088 if i==0 else .928)+.043*orient
            x1=.928+.043*orient
            a=Vector((-x0,i*b.pitch+.047,-1.327 if orient>0 else .315))
            c=Vector((-x1,(i+1)*b.pitch-.047,.315 if orient>0 else -1.327))
            f=(c-a).normalized()
            cross=X.cross(f).normalized()
            n=cross.cross(f).normalized()
            off=.0354 if orient>0 else .0246
            start=a+.00692*n+off*cross
            # Wide chalking broken by a shorter abrasion in the old primer.
            for j in range(4):
                v=rr(.07,1.87)
                t=start+f*v
                nick(b,chip,t,f,cross,rr(.079,.277),rr(.005,.011),
                     'weather' if j%2 else 'edge')
                if j in (1,3):
                    nick(b,chip,t+.00018*n-.001*cross+.038*f,f,cross,
                         rr(.022,.067),.004,'wear' if i else 'tin')


def sill(b):
    """Hollow edge of the removable landing, clipped in from the front.
    Folded kick at the sill is dented under the right hand jack foot."""
    p=b.shop('Rub strakes',.0014)
    h=b.shop('Sill locks')
    # The six tread tops have a castellated strip near the outer edge.
    # Break the polished line only where feet cross, retain the dark walk.
    for j in range(6):
        y=-.3+.291*j
        z=-1.1545
        a=Vector((-.31+.014*(j%3),y-.019,z))
        for i in range(13):
            x=.046*i
            if (i+4*j)%17==4: continue
            loc=a+X*x
            h.prism(loc,X,Y,[(-.015,-.004),(.012,-.004),(.016,.001),
                             (.012,.004),(-.014,.004)],.0023,
                    'iron' if i*j%5 else 'deck')
    # Removable folded sill plate ends screwed down on either side.
    for side in SIDES:
        x=.719*side
        q=Vector((x,-.4445,-1.261))
        p.prism(q,X,Z,[(-.101,-.031),(-.088,-.049),(.098,-.049),
                      (.098,.024),(.06,.051),(-.101,.051)],.012,'red' if side<0 else 'wine')
        for i in SIDES:
            t=q+.062*i*X-.006*Y
            h.rod(t+.001*Y,t-.001*Y,.023,'damp',14)
            head(b,h,t,-Y,.014,'tin' if side*i<0 else 'pitted',2)
        # A pair of uneven weld beads on the underside of the old lip.
        t=q-.03*X+.007*Y-.055*Z
        welding(b,h,t-.03*X,t+.081*X,.0049,'oxide')
    # Separate dull edge on the top return toward the tread noses.
    p.box((.009,-.420,-1.197),(1.655,.035,.009),'wine')
    for i,x in enumerate((-.62,-.36,-.22,-.183,.124,.29,.513)):
        nick(b,h,Vector((x,-.4375,-1.197)),X,Z,.028+.011*i,.005,
             'wear' if i%3 else 'edge')

def rotary(b):
    """Two outlets on the rotating valve. Keep bolt axes parallel to each
    departing tube, with the heads clear of the reduced stationary union."""
    p=b.shop('Rotary outlets')
    for side in SIDES:
        elbow=Vector((.41*side,b.end-.16,1.15))
        toward=Vector((1.133*side,b.end-.68,.88))
        d=(toward-elbow).normalized()
        v=d.cross(Z).normalized()
        u=v.cross(d)
        # Compression joint clear of the radiused centreline at the root.
        c=elbow+.243*d
        p.lathe(c,d,[(-.128,.066),(-.122,.085),(-.103,.087),(-.091,.08),
                (-.053,.075),(-.036,.087),(-.036,.102),(-.03,.105),
                (-.008,.105),(-.005,.103),(-.005,.067)],'wine',26,
                smooth=[True,True,True,True,True,False,True,True,True,False])
        p.rod(c-.007*d,c+.005*d,.098,'seal',26)
        p.lathe(c,d,[(.003,.065),(.003,.101),(.007,.105),(.024,.105),
                   (.027,.099),(.027,.079),(.045,.073),(.048,.066)],
                   'tin' if side>0 else 'iron',26,
                   smooth=[False,True,True,True,False,True,True])
        for j in range(6):
            phi=tau*j/6+.173*side
            q=c+.09*(u*cos(phi)+v*sin(phi))
            head(b,p,q+.027*d,d,.010,'zinc' if j%3 else 'warm',1)
            head(b,p,q-.036*d,-d,.010,'pitted' if side<0 else 'wine',0)
        # Foil cuffs at each change of material.
        p.lathe(c+.045*d,d,[(0,.066),(.008,.071),(.042,.072),
                    (.057,.068),(.079,.066)],
                    'jacket' if side<0 else 'lagging',22)
        p.rod(c+.054*d,c+.062*d,.073,'tin',24,bevel=.0013)


def bearing_marks(b):
    """A few squeezed-out, discontinuous grease tracks along the loaded
    side of the stationary sleeve. Do not enter the travel bore."""
    t=b.shop('Sleeve lubricant')
    u,d=b.U,b.V
    rng=Random(12106)
    for j,x in enumerate((-.47,.47)):
        base=b.slide(x,0.,GUIDE_Z)
        for i,(start,length) in enumerate(((1.482,.083),(1.63,.11),(1.768,.045))):
            theta=(2.78 if j==0 else .34)+rng.uniform(-.16,.16)
            w=cos(theta)*u+sin(theta)*Z
            tangent=sin(theta)*u-cos(theta)*Z
            q=base+start*d+.07187*w
            nick(b,t,q,d,tangent,length,.009,'grease')
            nick(b,t,q+.002*d+.00013*w+.002*tangent,d,tangent,length*.84,.002,'warm')
        # Local wipe on the bottom of the front flange, bounded between
        # the screw heads. Keep the face and seal profiles as integrated.
        q=base+1.3029*d
        for theta in (3.98,4.17,5.18):
            w=u*cos(theta)+Z*sin(theta)
            v=u*sin(theta)-Z*cos(theta)
            nick(b,t,q+.079*w,-v,w,.016,.004,'grease')


def retainers(b):
    """Backing strap on the number stays and captive washer on the port jamb."""
    from region_span import PLATE,SKEW
    p=b.shop('Stay clips',.0013)
    h=b.shop('Retaining nuts')
    for side in SIDES:
        c=Vector((PLATE[0]*side,PLATE[1],PLATE[2]))
        a=SKEW if side<0 else .002
        u=Y*cos(a)+Z*sin(a)
        v=-Y*sin(a)+Z*cos(a)
        n=side*X
        # Flared fishplate ties the short rectangular stay to the angle.
        q=c-.181*n-.060*u
        p.prism(q,n,v,[(-.083,-.017),(-.057,-.04),(.041,-.04),
                       (.049,.039),(-.046,.039),(-.083,.016)],.011,'repair')
        p.box(c-.229*n,(.099,.068,.044),'wine',u,v)
        for off in (-.038,.017):
            t=q+off*n-.0055*u
            h.rod(t+.001*u,t-.0005*u,.018,'damp',16)
            head(b,h,t-.0005*u,-u,.012,'pitted' if off<0 else 'wine')
        # Fold on the forward edge of the zinc backing, two small rivets.
        r=c-.049*n-.238*u
        p.box(r,(.006,.445,.035),'iron',u,v)
        for dz in (-.179,.171):
            t=r+dz*v
            h.rod(t,t-.007*u,.0078,'zinc',14,bevel=.002)
        nick(b,h,r-.0031*u+.014*n+.082*v,-v,n,.053,.003,'wear')
    t=Vector((-1.163,END_GATE-.041,-.495))
    # This washer holds the loop between the head and the welded tab.
    h.rod(t-.0212*X,t-.025*X,.019,'tin',22,bevel=.0009)
    head(b,h,t-.025*X,-X,.011,'pitted',2)
