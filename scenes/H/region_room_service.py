"""Service margin of MOCR-2. Everything stays outside the working aisles.

Like the desk layout, the loose fittings are reconstructions. The service
cart is a carrier for fanfold and flight books, stopped short of the rise.
"""
from math import sin, cos, tau
from random import Random

import base as B
import region_room as R
from region_room import Parts, Side, SIDES, SEED


def finishes():
    R._material('Baked', '78837E', .402, .285)
    R._material('Nickel', 'C2BBB0', .253, .76)
    R._material('Fiberboard', '9A7F5C', .83)
    R._material('Cloth', '59645F', .71)
    R._material('Buff', 'B9A679', .65)
    R._material('Linen', 'D6D2C3', .82)
    R._material('Marine', '2B3C4B', .47)
    R._material('Oxblood', '603636', .48)
    R._material('Loop', '514B41', .53, .26)
    R._material('Stove', '3F4646', .38, .22)
    R._material('Sable', '252423', .31)
    R.texture('Baked',(14.,13.,22.),value=.18,batch=.105,rough=.15)
    R.texture('Nickel',(10.,12.,23.),value=.085,batch=.045,rough=.118)
    R.texture('Stove',(15.,21.,20.),value=.19,batch=.18,rough=.17)
    R.texture('Fiberboard',(5.,9.,21.),value=.2,batch=.126,rough=.113)


def yaw(p,start,ox,oy,a):
    for k in range(start,len(p.v)):
        x,y,z = p.v[k]
        dx,dy=x-ox,y-oy
        p.v[k]=(ox+cos(a)*dx-sin(a)*dy,oy+sin(a)*dx+cos(a)*dy,z)


def cart_finish(p,bevel=0.):
    o=p.done(bevel)
    # Parked against the second tier wall with the rear casters swung
    # clear of the can, leaving the access plate and extinguisher free.
    o.location=(-11.032,-7.148,B.FLOOR[1])
    o.rotation_euler.z=-.260


def trolley():
    p=Parts('Carrier')
    # Two rolled trays, stance a little narrower than their lips.
    for level in (.172,.802):
        p.box('Baked',0.,0.,level-.009,.478,.872,.018)
        for q in SIDES:
            p.box('Baked',q*.234,0.,level-.006,.015,.874,.07)
            p.box('Frame',q*.225,0.,level+.026,.012,.874,.009)
            p.box('Baked',0.,q*.429,level-.006,.452,.016,.07)
            p.box('Pewter',0.,q*.423,level+.026,.452,.009,.009)
    for q in SIDES:
        for t in SIDES:
            p.box('Frame',q*.214,t*.399,.468,.040,.035,.641)
            p.box('Baked',q*.233,t*.399,.478,.012,.053,.671)
    cart_finish(p,.0031)

    p=Parts('CarrierHardware')
    for q in SIDES:
        x=q*.213
        for t in SIDES:
            y=t*.398
            p.cyl('Pewter',x,y,.141,.032,.025)
            p.cyl('Nickel',x,y,.115,.022,.035)
            # Forks trail their pivots, two turned on the last stop.
            j=len(p.v)
            for k in SIDES:
                p.box('Nickel',x+k*.018,y-.012,.082,.008,.047,.063)
            p.cyl('Seal',x,y-.031,.051,.052,.028,'X',18)
            p.cyl('Lacquer',x,y-.031,.051,.031,.037,'X',14)
            p.cyl('Pewter',x,y-.031,.051,.022,.041,'X',14)
            p.cyl('Nickel',x,y-.031,.051,.012,.046,'X',8)
            yaw(p,j,x,y,{(-1,-1):.44,(-1,1):1.52,(1,-1):-.69,(1,1):.08}[q,t])
            for z in (.182,.784):
                p.cyl('Dural',q*.241,y,z,.011,.009,'X',8)
        p.tube('Nickel',[(x,-.382,.746),(x,-.426,.87),(x,-.463,.932),
                          (x,-.491,.954),(x,-.541,.962)],.014,10)
        p.box('Grating',x,-.436,.815,.046,.019,.04)
        # One remnant of the rubber corner protector.
        if q>0:
            p.box('Seal',x+.022,.430,.172,.042,.070,.077)
    p.cyl('Nickel',0.,-.541,.962,.014,.449,'X',12)
    p.cyl('Sable',0.,-.541,.962,.018,.321,'X',16)
    for q in SIDES:
        p.cyl('Dural',q*.166,-.541,.962,.019,.012,'X',12)
    p.box('Lacquer',-.082,-.438,.792,.185,.005,.038)
    p.box('EnamelInk',-.114,-.441,.792,.101,.002,.011)
    cart_finish(p)
    # A used paper carton. Base and lid do not quite register.
    p=Parts('FormsBox')
    p.box('Fiberboard',-.015,.148,.306,.360,.46,.268)
    p.box('Buff',-.010,.152,.449,.368,.466,.064)
    p.box('Sticker',-.017,-.085,.349,.218,.003,.075)
    p.box('Cloth',-.032,-.087,.365,.162,.002,.016)
    for y in (.01,.256):
        p.box('Loop',.166,y,.312,.003,.056,.159)
        p.box('Linen',.168,y,.32,.003,.049,.137)
    p.box('Cloth',.177,.155,.465,.008,.242,.019)
    p.box('Pewter',-.015,-.228,.205,.312,.25,.066)
    p.box('Marine',-.018,-.229,.248,.318,.257,.041)
    p.box('Linen',-.015,-.235,.31,.297,.24,.083)
    p.box('Manila',-.027,-.227,.356,.313,.255,.009)
    yaw(p,0,0.,.113,-.032)
    cart_finish(p,.0024)
    books()
    printout()


def books():
    # Spine rolls face the room. The top volume has slipped on its neighbour.
    p=Parts('RingBooks')
    top=.802
    for k,cover in enumerate(('Oxblood','Stove','Baked','Marine','Cloth')):
        first=len(p.v)
        x,y=(-.04,.20) if k==4 else (-.023-k*.006,.204+.012*(k%2))
        w=.279+.007*(k%3)
        h=(.064,.051,.068,.044,.057)[k]
        p.box('Linen' if k!=2 else 'Sticker',x-.009,y,top+h*.5,w-.044,.302,h-.007)
        for dz in (.002,h-.002):
            p.box(cover,x,y,top+dz,w,.323,.004)
        p.box(cover,x+w/2-.007,y,top+h/2,.014,.323,h)
        p.box('Sticker' if k!=1 else 'Buff',x+w/2,y-.019,top+h/2,.003,.165,h*.62)
        p.cyl('Nickel',x+w/2,y+.124,top+h/2,.012,.006,'X',8)
        p.cyl('EnamelInk',x+w/2+.003,y+.124,top+h/2,.007,.003,'X',8)
        p.box('Pewter',x+.04,y-.153,top+h*.36,.086,.005,.002)
        yaw(p,first,x,y,(.054,-.056,.083,.098,-.184)[k])
        top+=h
    cart_finish(p)


def printout():
    # Continuous stationery on a fibreboard backing, one loose fold curling
    # against the push bar. In the shot the light catches just that edge.
    p=Parts('Fanfold')
    p.box('Loop',0.,-.157,.821,.38,.327,.038)
    # Compressed quires slip sideways in handling. Alternate folds show
    # on opposite ends. Two buff dividers jut from the page block.
    r=Random(SEED+981)
    for j in range(16):
        edge=.840+j*.009
        dx=.009*cos(.7*j)+.002*r.random()
        dy=-.158+.005*sin(.49*j)
        sheet='Buff' if j==7 else ('Cloud' if j%3==0 else 'Linen')
        p.box(sheet,dx,dy,edge+.0045,.357,.293,.009)
        if j%2==1:
            p.box('Putty',dx,dy-.147,edge+.004,.356,.004,.0032)
        if j in (4,12):
            p.box('Buff',dx+.018,dy-.011,edge+.009,.38,.309,.0024)
        if j in (3,7,9,13):
            p.box('Cloth' if j==9 else 'Sticker',dx+.179,dy,edge+.008,.005,.289,.004)
    p.box('Buff',-.005,-.157,.987,.377,.308,.006)
    # Continuous curved profile in the machine direction, with a dog ear.
    def point(i,j):
        u=i/10
        v=j/4
        return (-.191+v*.366+.013*u,-.016-u*.405,
                .994+.002*u+.011*u**2+.073*u**5+.011*u*u*sin(6*v+u)+.052*v**7*u**4)
    for k in range(3):
        vs=[]
        for i in range(11):
            u=i/10
            for j in range(5):
                x,y,z=point(i,j)
                vs.append((x+(2-k)*(.003-u*.017),y+.018*(2-k)*u,
                           .991+.0015*k+(z-.994)*(.29+.355*k)))
        p.faces(('Linen','Sticker','Porcelain')[k],vs,
                [(i,i+5,i+6,i+1) for i in range(50) if i%5!=4])
    for i in (2,3,4,6,7,8,9):
        for j in range(4):
            a,b=point(i,j),point(i,j+1)
            p.tube('Putty' if i!=2 else 'Cloth',[a,b],.0016,4)
    yaw(p,0,0.,-.166,-.069)
    cart_finish(p)


def basket(s,y,z):
    # Spun steel, with an open rolled rim and a rubber shoe.
    p=Side('Basket',s)
    x=p.X(.381)
    if s==1:
        p.turn('Stove',(x,y,z),((-.001,.135),(.018,.138),
               (.421,.176),(.427,.181),(.435,.179),(.435,.172),(.428,.17),
               (.031,.132)),20)
        p.cyl('Seal',x,y,z+.009,.14,.019,n=20)
        p.turn('Frame',(x,y,z),((.418,.177),(.428,.183),(.435,.181),(.435,.177),
                                 (.43,.175),(.424,.177)),20)
    else:
        # Old square waste can, with a stamped lip on each side.
        p.box('Seal',x,y,z+.008,.253,.303,.017)
        profile=((-1.,-.79),(-.87,-1.),(.87,-1.),(1.,-.79),
                 (1.,.79),(.87,1.),(-.87,1.),(-1.,.79))
        for mat,section in (('Loop',((.015,.127),(.442,.17),(.443,.165),(.015,.121))),
                           ('Frame',((.432,.172),(.454,.175),(.455,.162),(.438,.161)))):
            v=[(x+a*r,y+b*(r+.028),z+dz) for dz,r in section for a,b in profile]
            p.faces(mat,v,[(j+i,j+(i+1)%8,j+8+(i+1)%8,j+8+i)
                          for j in (0,8,16) for i in range(8)])
        p.box('Stove',x,y,z+.302,.31,.36,.023)
        p.box('Putty',x+.164,y-.065,z+.365,.006,.082,.034)
        yaw(p,0,x,y,-.289)
    p.cyl('Grating',x,y,z+.304,.156,.009,n=20)
    r=Random(SEED+28*s)
    # Several wads of paper below the rim, an odd folded sheet poking out.
    for i in range(6):
        cx=x+.078*sin(i*2.44)
        cy=y+.078*cos(i*2.44)
        cz=z+.335+.011*i+(.022 if s<0 else 0.)
        v=[(cx,cy,cz-.043)]
        for ring,size in ((-.018,.047),(.019,.068),(.044,.037)):
            for j in range(7):
                t=tau*j/7+r.uniform(-.28,.29)
                a=size*r.uniform(.65,1.29)
                v.append((cx+a*sin(t),cy+a*cos(t),cz+ring+r.uniform(-.020,.020)))
        v.append((cx-.015,cy+.008,cz+.063))
        f=[]
        for j in range(7):
            a,b=1+j,1+(j+1)%7
            f.extend([(0,a,b),(a,a+7,b+7),(a,b+7,b),(a+7,a+14,b+7),
                      (b+7,a+14,b+14),(a+14,len(v)-1,b+14)])
        p.faces(('Linen','Buff','Sticker','Cloth','Cloud','Porcelain')[i],v,f)
    if s==1:
        p.faces('Linen',[(x+a,y+b,z+h) for a,b,h in
                ((-.1,.12,.30),(-.139,.056,.48),(-.136,-.04,.424),(-.08,-.043,.32),
                 (-.126,.075,.49),(-.05,.116,.448),(-.043,.07,.393))],
                ((0,1,2,3),(2,1,4),(4,5,2),(5,6,2)))
    p.done()


def sandstand():
    # A period smoking stand against the east pier. Recessed tray of sand,
    # chrome lip, two warm pinpoints of old cork. No ember or smoke.
    p=Side('Stand',1)
    at=(p.X(.572),-6.86,B.FLOOR[1])
    x,y,z=at
    p.turn('Sable',at,((-.001,.152),(.021,.153),(.033,.139),(.062,.07),
                       (.081,.058),(.1,.033),(.507,.034),(.562,.106),
                       (.588,.139),(.611,.144),(.623,.142),(.622,.128),(.592,.115)),24)
    p.turn('Nickel',at,((.017,.152),(.023,.153),(.03,.144),(.026,.141)),24)
    p.cyl('Nickel',x,y,z+.301,.035,.381,n=18)
    p.turn('Frame',at,((.586,.14),(.613,.149),(.629,.145),(.633,.125),(.624,.114),(.6,.11)),24)
    p.cyl('Putty',x,y,z+.605,.119,.019,n=24)
    for u,v in ((.032,-.056),(-.049,-.009)):
        p.tube('Loop',[(x+u,y+v,z+.613),(x+u+.014,y+v+.004,z+.624)],.006)
    p.done()


def wallphone():
    # The wall set faces the aisle. Cradle on the left of the dial, coiled
    # line returning to the underside. Not one of the active voice circuits.
    p=Side('Phone',-1)
    y,z=-2.734,1.641
    p.strip('Frame',.011,y,z,.024,.303,.371)
    p.strip('Baked',.046,y,z-.012,.071,.203,.277)
    p.strip('Linen',.088,y,z-.011,.029,.192,.269)
    p.strip('Nickel',.093,y-.114,z+.059,.091,.075,.056)
    p.strip('Pewter',.133,y-.115,z+.046,.015,.073,.029)
    p.done(.009)
    p=Side('Receiver',-1)
    # Rotary finger plate and number card.
    p.peg('Frame',.111,y+.009,z+.025,.079,.023,24)
    p.peg('Dural',.124,y+.009,z+.025,.068,.01,24)
    p.peg('Sable',.13,y+.009,z+.025,.04,.009,18)
    p.peg('Sticker',.135,y+.009,z+.025,.029,.005,16)
    for j in range(10):
        a=.31+j*.508
        p.peg('EnamelInk',.131,y+.009+.054*cos(a),z+.025+.054*sin(a),.0095,.005,8)
    p.strip('Grating',.11,y,z-.082,.025,.101,.028)
    p.strip('Manila',.124,y,z-.082,.006,.092,.022)
    for q in SIDES:
        p.peg('Sable',.107,y-.143,z+q*.105,.039,.079,16)
        p.peg('Seal',.062,y-.143,z+q*.105,.043,.019,16)
        p.peg('Stove',.076,y-.143,z+q*.105,.042,.006,16)
    p.tube('Sable',[(p.X(d),y-.143,z+h) for d,h in
                    ((.11,-.105),(.138,-.085),(.152,-.053),(.154,.056),
                     (.147,.083),(.132,.101),(.112,.11))],.022,12)
    # The winding opens near the ends, tightest at the bottom of the loop.
    pts=[]
    for i in range(204):
        u=i/203
        a=u*tau*26
        pts.append((p.X(.12-.044*u+.009*cos(a)),y-.15-.098*sin(u*4.55)+.099*u,
                    z-.124-.236*sin(3.032*u)+.009*sin(a)))
    pts.append((p.X(.073),y+.03,z-.124))
    p.tube('Sable',pts,.0036,5)
    p.done()
    p=Side('PhoneConduit',-1)
    y-=.028
    p.tube('Frame',[(p.X(.022),y,z+.18),(p.X(.022),y,2.276),
                    (p.X(.022),y-.012,2.345),(p.X(.022),y-.057,2.4),
                    (p.X(.022),y-.347,2.569),(p.X(.022),y-.387,2.61),
                    (p.X(.022),y-.397,2.678),(p.X(.022),y-.397,R.CORNICE)],.014,10)
    for dz in (2.025,2.86,3.56):
        p.strip('Pewter',.021,y-(.397 if dz>2.5 else 0),dz,.047,.063,.021)
    p.strip('Lacquer',.019,y-.397,3.756,.041,.114,.155)
    p.done()


def schedule(s,y,z):
    """An old pressed frame with a posted table under two bulldog clips.
    At this distance only the columns, tape and carbon-copy edge resolve."""
    p=Side('ClipBoard',s)
    p.strip('Pewter',.009,y,z,.019,.534,.46)
    p.strip('Fiberboard',.021,y,z,.013,.516,.442)
    p.frame('Lacquer',.026,y,z,.014,.54,.466,.018)
    p.done(.002)
    p=Side('CallSheets',s)
    for k in range(2):
        start=len(p.v)
        a=y-.118+k*.227
        b=z+.006-.042*k
        skew=.084 if k else -.051
        p.strip('Cloud' if k else 'Buff',.029,a-.005,b-.01,.002,.214,.285)
        p.strip('Linen' if k else 'Sticker',.031,a,b,.002,.213,.274)
        p.strip('Cloth',.0324,a,b+.103,.001,.158,.014)
        for j in range(9-3*k):
            p.strip('Putty',.0324,a,b+.066-.019*j,.001,.169-.034*(j%3==0),.005)
        p.strip('Nickel',.038,a,b+.135,.023,.069,.033)
        p.strip('Grating',.049,a,b+.142,.012,.057,.012)
        for i in range(start,len(p.v)):
            x,yy,zz=p.v[i]
            p.v[i]=(x,a+(yy-a)*cos(skew)-(zz-b)*sin(skew),
                     b+(zz-b)*cos(skew)+(yy-a)*sin(skew))
    # A torn stub of gummed tape.
    p.strip('Manila',.031,y-.154,z-.177,.004,.098,.028)
    p.done()


def outlets(s):
    p=Side('Controls',s)
    y=-2.145 if s<0 else -.587
    z=1.269 if s<0 else 1.164
    p.strip('Pewter',.005,y,z,.013,.166,.134)
    p.strip('Lacquer',.013,y,z,.011,.152,.122)
    for j in range(3):
        v=y+.044*(j-1)
        p.strip('EnamelInk',.019,v,z,.004,.025,.044)
        p.strip('Porcelain',.028,v,z+.007*(-1 if j==0 else 1),.022,.013,.022)
    for q in SIDES:
        p.peg('Frame',.021,y,z+q*.049,.005,.004)
    # The right-hand controls include a mechanical thermostat.
    if s>0:
        v=-.481
        p.peg('Frame',.011,v,1.589,.085,.024,20)
        p.peg('Porcelain',.038,v,1.589,.074,.034,20)
        p.peg('Valve',.061,v,1.589,.065,.016,20)
        p.peg('EnamelInk',.072,v,1.589,.053,.009,20)
        p.peg('Linen',.078,v,1.589,.034,.005,16)
        p.strip('Tank',.082,v+.022,1.60,.006,.044,.008)
    p.done()


def speaker(s):
    # Flush public-address units. The later east trim is a round spun bezel.
    p=Side('Annunciator',s)
    y=(-5.947 if s>0 else -5.562)
    z=3.106 if s>0 else 3.034
    if s<0:
        p.strip('Frame',.035,y,z,.074,.42,.299)
        p.strip('Grating',.073,y,z,.009,.377,.251)
        p.frame('SmokeTrim',.081,y,z,.016,.42,.299,.024)
        for j in range(-4,5):
            p.strip('Lacquer',.083,y,z+.026*j,.017,.379,.014)
        p.strip('Sticker',.091,y+.101,z-.132,.003,.093,.018)
    else:
        p.peg('SmokeTrim',.011,y,z,.195,.028,30)
        p.peg('Lacquer',.032,y,z,.186,.019,30)
        p.peg('Pewter',.044,y,z,.162,.008,30)
        p.peg('Grating',.049,y,z,.152,.006,30)
        for j in range(-5,6):
            length=2.*(.151**2-(j*.026)**2)**.5
            p.strip('Door',.057,y,z+j*.026,.015,length,.013)
        for q in SIDES:
            p.peg('Nickel',.044,y+q*.173,z,.009,.007)
    p.done()


def panel_edges(s):
    # Light catches the turned side of the short spline at each removable
    # panel. The gasket is darker where the building crew opened up the run.
    p=Side('Splines',s)
    for i in range(5):
        y=R.PORT_START-i*R.PORT_PITCH
        a=R.PORT_TOP+.027
        b=R.CORNICE-.007
        p.slab('Pewter',.002,y-.010,y+.01,a,b,.008)
        p.slab('Lacquer' if i!=1 else 'Frame',.006,y-.005,y+.009,a+.002,b-.003,.008)
        p.slab('Shoe',.005,y-.015,y-.010,a,b,.006)
        for end in (.124,b-a-.147):
            p.peg('Frame',.013,y+.001,a+end,.010,.006,8)
        if i==0:
            continue
        p.slab('Seal',.001,y-.008,y+.008,.118,R.PORT_SILL-.025,.005)
        p.slab('Lacquer',.005,y-.006,y+.002,.118,R.PORT_SILL-.025,.009)
    for y in (-1.954,-.784,-.023):
        p.slab('Frame',.003,y-.011,y+.011,.116 if y>-.1 else 2.142,R.CORNICE,.011)
    p.strip('Pewter',.005,-1.324,2.472,.014,4.042,.019)
    p.strip('Lacquer',.012,-1.324,2.486,.007,4.042,.015)
    p.strip('Cove',.004,-1.306,R.CORNICE-.011,.011,4.022,.021)
    p.done()


def valance_trim(s):
    """Hinged sections, clipped face rail and two banks of return slots."""
    p=Side('ServiceRails',s)
    pitch=(R.FRONT-R.BACK)/R.N_TROUGH_BAYS
    p.strip('Frame',.333,-4.66,R.CORNICE+.029,.016,10.744,.018)
    for j in range(7):
        y=R.FRONT-(j+.5)*pitch
        # Ballast door on the front of alternate bays, visible fold and
        # pull below, hinge running just shy of the full width at the top.
        # Three replacement sections sit just proud on a fresh gasket.
        repair=(s,j) in ((-1,1),(-1,5),(1,3))
        p.strip('EnamelInk',.321,y-pitch*.5,R.CORNICE+.71,.006,.021 if repair else .013,1.346)
        p.strip('SmokeTrim' if repair else 'Pewter',.325,y-pitch*.5+.014,
                R.CORNICE+.71,.018 if repair else .009,.012,1.32)
        if j not in R.WASH[s]:
            continue
        for q in SIDES:
            p.strip('Grille',.327,y+q*.482,R.CORNICE+.103,.017,.046,.104)
            p.strip('Dural',.337,y+q*.482,R.CORNICE+.066,.011,.048,.018)
            p.strip('Pewter',.332,y+q*.482,R.HEAD-.074,.026,.185,.038)
        p.strip('Cove',.326,y,R.CORNICE+.137,.015,.245,.049)
        p.strip('Nickel',.339,y,R.CORNICE+.152,.015,.248,.014)
    for j in ((2,6) if s<0 else (2,4)):
        y=R.FRONT-(j+.5)*pitch-.06
        z=R.CORNICE+.485
        p.strip('Shoe',.326,y,z,.014,1.017,.35)
        p.strip('Seal',.336,y,z,.013,.966,.299)
        p.frame('SmokeTrim',.344,y,z,.02,1.016,.350,.031)
        for k in range(8):
            start=len(p.v)
            p.strip('Frame' if k in (1,4,7) else 'Grille',.359,y,z+.035*(k-3.5),.032,.945,.013)
            for i in range(start,len(p.v)):
                x,v,h=p.v[i]
                p.v[i]=(x,v,h+.49*(s*x-R.W+.359))
        for q in SIDES:
            p.strip('Grille',.37,y+q*.275,z,.009,.014,.292)
    p.done()


def front_corner():
    # One recirculation grille at the foot of the west return. No matching
    # hardware behind the flag. These slots are wholly inside the closed shell.
    p=Parts('FrontIntake')
    x,y,z=-11.066,R.FRONT,.427
    p.box('Pewter',x,y-.013,z,.736,.033,.384)
    p.box('Grating',x,y-.032,z,.688,.017,.335)
    for i in range(11):
        p.box('Casting',x,y-.048,z+(i-5)*.028,.022,.036,.018)
        p.box('Grille',x,y-.045,z+(i-5)*.028,.684,.023,.012)
    for q in SIDES:
        p.box('Frame',x+q*.349,y-.031,z,.023,.028,.355)
    p.done()
    for s in SIDES:
        p=Side('ReturnCorner',s)
        p.strip('Cove',.005,R.FRONT-.032,2.493,.016,.062,4.986)
        p.strip('Frame',.023,R.FRONT-.028,2.493,.037,.048,4.986)
        p.strip('Pewter',.032,R.FRONT-.063,2.493,.025,.021,4.986)
        p.done(.003)


def shade_and_file():
    # A partly drawn roller in the west observation well. The support rooms
    # are completely dark, only light through the plate reaches this side.
    p=Side('WestShade',-1)
    y=R.PORT_START-R.PORT_PITCH*.53
    p.cyl('Grating',p.X(-.199),y,2.424,.014,1.359,'Y',12)
    p.strip('Shade',-.198,y,2.182,.007,1.35,.478)
    p.strip('Loop',-.197,y,1.963,.02,1.362,.046)
    p.strip('Frame',-.186,y,1.952,.008,1.349,.016)
    p.strip('Grating',-.183,y,1.939,.022,.104,.023)
    p.tube('Putty',[(p.X(-.18),y+.023,1.943),(p.X(-.16),y+.013,1.871),
                     (p.X(-.164),y+.013,1.701)],.004,6)
    p.cyl('Buff',p.X(-.164),y+.013,1.681,.013,.051,n=10)
    p.done()
    p=Side('WestFile',-1)
    # A curled packet angled against the stop at the bottom of the glass.
    y=R.PORT_START-1.80*R.PORT_PITCH
    z=R.PORT_SILL+.064
    # The paper leans back on the lining. A slightly ragged edge of slips
    # and the corner of a manila cover catch the return from the working room.
    for i in range(6):
        a=-.194+.003*i
        w=.30+.006*cos(i*2.)
        h=.173+.016*sin(i*1.6)
        v=[]
        for j in range(7):
            u=j/6
            d=a+.192*(1.-u)**2
            for k in SIDES:
                v.append((p.X(d+.019*u*k),y+k*w*.5+.022*u+.01*sin(i),
                          z+u*h+.016*k*u+.019*sin(3*u)*k))
        p.faces('Buff' if i in (0,5) else 'Linen',v,
                [(j,j+1,j+3,j+2) for j in range(0,12,2)])
    p.done()


def marks(s):
    # Worn paint where the trolley tray clears the column or clips the
    # edge of the raceway. Small slips in the lower enamel at the jamb.
    p=Side('Abrasion',s)
    r=Random(SEED+124*s)
    def rub(d,y,z,length,dz,height,mat):
        outline=((-1.,-.2),(-.43,-1.),(.35,-.38),(1.,-.49),(.57,.17),
                 (.32,1.),(-.30,.72))
        p.faces(mat,[(p.X(d+t),y+a*length,z+dz*a+height*b)
                     for t in (-.002,.0008) for a,b in outline],
                [(0,1,2,3,4,5,6),(13,12,11,10,9,8,7)]+
                [(i,(i+1)%7,(i+1)%7+7,i+7) for i in range(7)])
    for y,z,d in ((-5.18,.809,0),(-3.674,.836,0),(-6.173,.246,0),
                  (-6.911,.868,0),(-4.511,.174,0),(-.314,.213,0)):
        for j in range(r.randint(2,5)):
            rub(d,y+r.uniform(-.23,.18),z+r.uniform(-.035,.046),
                r.uniform(.034,.133),r.uniform(-.019,.011),
                r.uniform(.002,.008),r.choice(('Door','Shoe','Pewter','Repaint')))
    for k in range(11):
        rub(.045,R.DOORS[0]+r.choice(SIDES)*.569,
            r.uniform(.097,.38) if k<8 else r.uniform(.89,1.06),
            r.uniform(.007,.019),r.uniform(-.012,.007),
            r.uniform(.005,.03),r.choice(('Grille','Frame','Pewter')))
    y=R.PORT_START-R.PIERS[s]*R.PORT_PITCH
    for j in range(8):
        rub(.579,y+r.uniform(-.14,.15),.941+r.uniform(-.051,.038),
            r.uniform(.022,.072),r.uniform(-.009,.011),
            r.uniform(.003,.008),r.choice(('Repaint','Putty','Grille')))
    p.done()


def feed(s):
    # Blanked service hatches at the edge of the raised access floor.
    p=Side('FloorOutlet',s)
    y=-8.711 if s>0 else -6.427
    x=p.X(.536 if s>0 else .366)
    z=B.FLOOR[1]
    p.box('Cove',x,y,z+.001,.207,.327,.004)
    p.box('Frame',x,y,z+.003,.192,.311,.005)
    p.box('Stove',x,y,z+.006,.157,.238,.003)
    p.box('Pewter',x,y+.013,z+.009,.149,.199,.004)
    for q in SIDES:
        p.cyl('Dural',x,y+.132*q,z+.006,.009,.004,n=10)
    if s>0:
        # Flexible conduit from the floor to the second bay in the trunk.
        u=y-.121
        p.cyl('Shell',x,u,z+.016,.042,.021,n=12)
        p.cyl('Pewter',x,u,z+.041,.027,.043,n=10)
        b=R.PORT_START-R.PORT_PITCH*2-.774-1.54
        p.strip('Casting',.117,b,.563,.074,.063,.071)
        p.peg('Seal',.167,b,.563,.029,.047)
        from mathutils.geometry import interpolate_bezier
        from mathutils import Vector
        a,m,c=map(Vector,((x,u,z+.055),(p.X(.332),y-.115,z+.117),(p.X(.169),b,.563)))
        points=interpolate_bezier(a,a+Vector((0.,.005,.135)),m-Vector((.09,0.,0.)),m,12)
        points+=interpolate_bezier(m,m+Vector((.238,0.,0.)),c-Vector((.185,.018,.03)),c,14)[1:]
        p.tube('Sable',points,.014,8)
    p.done()


def dress():
    finishes()
    trolley()
    basket(-1,-8.498,B.FLOOR[1])
    basket(1,-4.815,B.FLOOR[0])
    sandstand()
    wallphone()
    shade_and_file()
    schedule(1,-2.622,1.671)
    for s in SIDES:
        outlets(s)
        marks(s)
        feed(s)
        speaker(s)
        panel_edges(s)
        valance_trim(s)
    front_corner()
