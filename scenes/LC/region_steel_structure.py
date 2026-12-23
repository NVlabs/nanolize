"""Dimensions follow shared.tower(), including the 20 ft lattice and paired
west stairs. Fixed retainer angles, caps and access gear on the E and S faces.
"""
from math import pi, sin, cos
from mathutils import Vector
import random
import base as b, shared as s

Y=b.TOWER_XY[1]
C=b.COLUMN_HALF
L=b.LEVELS
RAILS={8:3.8125,10:-2.2875,12:5.3375,13:-.7625,16:5.3375,17:-2.2875}
NOSINGS=((16,12),(17,4))   # The two others are on the upper return
FLANGES=(6,7,10,13,14,16,17)
SEED=306019
CABINET_SEED=376


def cut(k,panels,name):
    """Sheared plates facing the metric cameras. Extrusion is in world X."""
    batches={}
    for x,profile,thick,mat in panels:
        v,f=batches.setdefault(mat,([],[]))
        i=len(v)
        n=len(profile)
        if sum(y*z1-z*y1 for (y,z),(y1,z1) in zip(profile,profile[1:]+profile[:1]))<0:
            profile=profile[::-1]
        v.extend((x+dx,y,z) for dx in (0.,thick) for y,z in profile)
        f.extend((tuple(range(i+n-1,i-1,-1)),tuple(range(i+n,i+2*n))))
        f.extend((i+j,i+(j+1)%n,i+n+(j+1)%n,i+j+n) for j in range(n))
    for m,(verts,faces) in batches.items():
        k.mesh(name+' '+m.name.split('.')[-1],verts,faces,m,b.LUT)


def webs(k,m):
    batch=s._Steel(k,b.LUT)
    M=batch.member
    red,primer,lead,aged=m['red'],m['primer'],m['rust'],m['aged']
    plates=[]
    # Real flange shadow on the diagonals. Skin never doubles the 246 x
    # 284 mm web or extends beyond its cleated head.
    for i in range(5,19):
        lo,hi=L[i-1],L[i]
        for side in (-1,1):
            y=Y+side*C
            a=Vector((C,y,lo))
            c=Vector((C,Y,hi-.35))
            e=(c-a).normalized()
            d=Vector((0,-e.z,e.y))
            for sign in (-1,1):
                delta=d*(sign*.145)
                M(a+delta+e*.41,c+delta-e*.55,.326,lead if sign==side else red,.038)
            # Toe plate up the corner post, on top of last floor's bolting.
            profile=[(y+side*u,lo+z) for u,z in
                     ((.295,.224),(.295,.61),(-.235,.61),(-.61,.877),
                      (-.9,.582),(-.485,.222))]
            plates.append((C+.277,profile,.049,aged if i in FLANGES else red))
            # Vertical lip folded along the beam on the ladder side.
            for v in (-.252,.246):
                M((C+.29,y+v,lo+.217),(C+.29,y+v,hi-.756),.078,
                  lead if v<0 else red,.082)
            M((C+.258,y-side*.461,lo+.277),(C+.137,y-side*.461,lo+.27),.382,primer,.097)
            if i in FLANGES:
                # A replacement splice plate lies on one half of the post.
                z=lo+(2.18 if side>0 else 1.42)
                M((C+.30,y,z-.245),(C+.30,y,z+.245),.071,red if i%3 else aged,.605)
                M((C+.334,y-.284,z-.063),(C+.334,y+.284,z-.063),.067,primer,.057)
            # Shadowed stiffening rib interrupts the long level girder.
            for t in (1.18,2.94,4.51):
                yy=y-side*t
                M((C+.18,yy,hi-.62),(C+.18,yy,hi-.084),.111,lead,.058)
            for u,z in ((-.24,.415),(-.51,.498),(-.656,.653)):
                p=(C+.321,y+side*u,lo+z)
                M(p,(p[0]+.054,p[1],p[2]),.096,primer,sides=6)
        # Centre cap at the joint where the two legs of the chevron meet.
        # Also pack the standoff to the recessed centre vertical.
        M((C+.119,Y,hi-.944),(C+.119,Y,hi-.59),.061,primer,.24)
        pts=[(Y+y,hi+h) for y,h in ((-.86,-.659),(-.565,-1.012),(.565,-1.012),
                                    (.86,-.659),(.65,-.212),(-.65,-.212))]
        plates.append((C+.142,pts,.042,lead))
        for dy in (-.42,0,.42):
            M((C+.18,Y+dy,hi-.802),(C+.225,Y+dy,hi-.802),.106,primer,sides=6)
    # The last two levels carry crane loads directly to the corners.
    for i in (17,18):
        z=L[i]-.74
        for sign in (-1,1):
            y=Y+sign*C
            points=[(y+sign*u,z+h) for u,h in ((.18,-.032),(-1.31,-.032),
                    (-1.31,-.19),(-.45,-.81),(-.15,-.81),(-.15,-.38),(.18,-.38))]
            plates.append((C+.315,points,.054,lead))
            M((C+.31,y-sign*.203,z-.34),(C+.31,y-sign*1.32,z-.34),.14,red,.065)
            M((C+.10,y-sign*.27,z-.887),(C+.10,y-sign*1.65,z+.106),.215,primer,.222)
    batch.flush('Rolled angles')
    cut(k,plates,'Splice plates')


def stairs(k,m):
    """Service access. Landing hangers, outward kick boards and handrails.
    Brace the west half landing from its own side of the stairwell.
    """
    batch=s._Steel(k,b.LUT)
    M=batch.member
    red,primer,zinc=m['rust'],m['primer'],m['zinc']
    for i in range(1,18):
        lo,hi=L[i:i+2]
        mid=(lo+hi)*.5
        for u in (-5.408,-2.697):
            y=Y+3.297
            M((u,y,lo),(u,y,hi-.107),.132,primer,.138)
            M((u,y,mid-.16),(u,Y+2.215,mid-.16),.132,primer,.22)
            M((u,y,mid-.972),(u,Y+2.314,mid-.26),.118,red,.125)
            if i>=10:
                M((u,Y+2.26,mid),(u,Y+2.26,mid+1.02),.055,zinc)
                for t in (.54,1.02):
                    M((u,Y+2.26,mid+t),(u,y,mid+t),.056,zinc)
        for dz in (.46,1.03):
            M((-5.44,Y+3.31,mid+dz),(-2.68,Y+3.31,mid+dz),.069,red)
        M((-5.48,Y+2.23,mid-.095),(-2.61,Y+2.23,mid-.095),.114,red,.134)
        # Top bays against the sky. Inner rail and post halfway up each run.
        if i>=14:
            for x,a,c,sign in ((-3.928,lo,mid,1),(-4.17,mid,hi,-1)):
                last=.665 if c>=b.STEEL-.1 else .835
                for v in (.18,.5,last):
                    y=Y+sign*(4.44*v-2.22)
                    z=a+(c-a)*v
                    M((x,y,z),(x,y,z+.986),.042,zinc)
                end=last if c>=b.STEEL-.1 else 1.
                M((x,Y-sign*2.22,a+.52),
                  (x,Y+sign*(4.44*end-2.22),a+(c-a)*end+.52),.045,zinc)
    for i,j in NOSINGS:
        z=L[i]+(L[i+1]-L[i])*(j+1)/32
        y=Y-2.22+4.44*j/16
        # A worn tread got a full return bent under the front of it.
        M((-3.931,y,z+.022),(-2.782,y,z+.022),.094,m['tin' if i==16 else 'wrap'],.055)
        M((-3.931,y-.036,z-.010),(-2.782,y-.036,z-.010),.036,m['iron'],.083)
    batch.flush('Service stairs')


def railings(k,m):
    r=random.Random(SEED)
    batch=s._Steel(k,b.LUT)
    M=batch.member
    # Mesh screens in two interrupted groups, with kicked and chalky foot strips.
    for i,offset in RAILS.items():
        h=L[i]
        yc=Y+offset
        x=C+.043
        for y in (yc-.728,yc+.728):
            M((x,y,h+.13),(x,y+r.uniform(-.014,.010),h+1.055),.071,m['aged' if i==8 else 'sun'],.059)
        for dh in (.271,.844):
            M((x,yc-.745,h+dh),(x+.004,yc+.751,h+dh+.012),.038,m['sun'],.049)
        M((x,yc-.77,h+.084),(x,yc+.77,h+.084+r.uniform(-.009,.008)),.057,m['sun'],.21 if i%2 else .162)
        M((x,yc-.74,h+1.008),(x,yc+.74,h+1.008),.061,m['sun'],.081)
        # Welded square safety mesh in shadow. Leave all adjoining bays open.
        for j in range(11):
            y=yc-.65+j*.13
            M((C+.014,y,h+.149),(C+.014,y,h+1.04),.018,m['rust'])
        for j in range(6):
            z=h+.227+j*.139
            M((C+.022,yc-.749,z),(C+.022,yc+.749,z),.021,m['primer'])
    # Shared ladder has rungs and hoops. Complete the two outboard staves.
    for y in (Y+2.68,Y+3.32):
        for i in range(5,19):
            z=min(L[i],b.STEEL-.07)
            M((6.976,y,L[i-1]),(6.976,y,z),.044,m['red'] if i%4 else m['rust'],.041)
        for i in range(5,18,2):
            M((6.32,y,L[i]-.27),(6.99,y,L[i]-.27),.094,m['primer'],.099)
    for i in (9,13,16,17):
        z=L[i]
        M((6.345,Y+2.59,z-.084),(6.345,Y+3.41,z-.084),.29,m['iron'],.111)
        M((6.51,Y+2.59,z-.052),(6.51,Y+3.41,z-.052),.069,m['sun'],.08)
    batch.flush('Access')


def lift(k,m):
    batch=s._Steel(k,b.LUT)
    M=batch.member
    # End reveals of the 340 ft winding motor housings. Drive shaft and
    # brake drums project out of the housing and sit on a bolted base.
    roof=b.DECK_Z+104.8+1.26
    for x in (-1.23,1.23):
        y=Y+1.69
        h=roof+.45
        M((x-.99,y,roof+.078),(x+.99,y,roof+.078),2.07,m['iron'],.16)
        for sign in (-1,1):
            x1=x+sign*.63
            M((x1,y-.824,roof+.161),(x1,y+.824,roof+.161),.267,m['stove'],.12)
            M((x1,y-.453,roof+.208),(x1,y-.007,h+.236),.219,m['rust'],.271)
            M((x1,y+.453,roof+.208),(x1,y+.007,h+.236),.219,m['rust'],.271)
            M((x1-.161,y,h+.219),(x1+.161,y,h+.219),.411,m['stove'],.182)
        h+=.22
        M((x-1.004,y,h),(x+1.012,y,h),.258,m['iron'],sides=12)
        M((x-.476,y,h),(x+.476,y,h),.912,m['primer'],sides=24)
        for n in range(7):
            dx=x-.369+n*.121
            M((dx-.041,y,h),(dx+.041,y,h),.958,m['zinc'] if n%2 else m['iron'],sides=24)
        for sign in (-1,1):
            u=x+sign*.41
            M((u-.051,y,h),(u+.051,y,h),1.091,m['rust'],sides=24)
            M((x+sign*.243,y-.476,h),(x+sign*.243,y-.478,roof+.08),.055,m['cable'],sides=6)
            M((x+sign*.243,y+.476,h),(x+sign*.243,y+.478,roof+.08),.055,m['cable'],sides=6)
        M((x+.727,y,h),(x+.89,y,h),.575,m['stove'],sides=16)
        M((x+.893,y,h),(x+.983,y,h),.364,m['zinc'],sides=16)
        # Expanded guard. Thin enough that the mechanism reads against sky.
        for sign in (-1,1):
            yc=y+.919*sign
            for dx in (-.91,.91):
                M((x+dx,yc,roof+.034),(x+dx,yc,h+.583),.056,m['zinc'])
            for z in (h+.018,h+.56):
                M((x-.91,yc,z),(x+.91,yc,z),.052,m['zinc'])
    # Stopped and ribbed faces on the two elevators, mostly in shadow.
    for i in range(6,16):
        z=L[i]
        top=L[i+1]-.31
        for y in (Y-.094,Y+.806,Y+3.172):
            M((2.448,y,z),(2.448,y,top),.085,m['stove'],.086)
        for y in (Y-.092,Y+3.171):
            for t in (.49,2.48):
                M((2.478,y-.05,z+t),(2.478,y+.05,z+t),.107,m['iron'],.378)
        for h in (z+.213,z+2.71,top-.204):
            M((2.444,Y-.2,h),(2.444,Y+3.39,h),.079,m['stove'],.119)
        if i in (6,9,12,14,15):
            M((2.445,Y+.054,z+1.543),(2.445,Y+.607,z+1.543),.078,m['iron'],.676)
            M((2.516,Y+.012,z+1.543),(2.516,Y+.657,z+1.543),.083,m['cable'],.798)
            for t in range(5):
                M((2.566,Y+.019,z+1.243+.139*t),(2.566,Y+.648,z+1.243+.139*t),.121,m['iron'],.061)
    batch.flush('Lift drive')


def girder_trays(k,m):
    """Route electrical trays beneath the main beam. Feed from the chased
    upright to a different appliance each time. Sag depends on the free span."""
    rng=random.Random(SEED+371)
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for i in (7,8,11,13,15,16,17,18):
        h=L[i]
        a=Y-4.36 if i in (8,13,16,18) else Y-.86
        b0=Y+4.71 if i in (7,11,18) else Y+2.071
        x=4.943
        for sign in (-1,1):
            u=x+sign*.238
            M((u,a,h-.879),(u,b0,h-.879),.082,m['primer'],.151)
            for s0 in (a+.16,(a+b0)/2,b0-.104):
                M((u,s0,h-.956),(u,s0,h-.212),.058,m['iron'])
        for j in range(8):
            y=a+(b0-a)*j/7
            M((x-.269,y,h-.928),(x+.269,y,h-.928),.078,m['zinc'],.101)
        for j in range(2+(i%3)):
            x0=x-.174+.119*j
            h1=h-.821+.059*(j%2)
            end=a if i in (8,13,16,18) else b0
            M((x0,a,h1),(x0,b0,h1),.101,m['cable'],sides=8)
            # Flex fall as it clears the end of the tray.
            height=rng.uniform(.37,1.21)
            sign=1 if end==b0 else -1
            pts=[(x0,end-sign*.08,h1),(x0,end+sign*.205,h1-.066),
                 (x0-.096,end+sign*.315,h1-.213),(x0-.213,end+sign*.355,h1-.393)]
            if i==18:
                # return loop under the top platform
                pts.extend([(x0-.42,end+sign*.36,h1-.513),
                            (x0-.65,end+sign*.286,h1-.472),
                            (x0-.78,end+sign*.185,h1-.303),
                            (x0-.78,end+sign*.13,h-.115)])
            else:
                # Beneath the beam a shorter span hangs on the next clamp.
                pts.extend([(x0-.323,end+sign*.335,h1-.492-.25*height),
                            (x0-.563,end+sign*.162,h1-.484-.33*height),
                            (x0-.71,end-sign*.087,h1-.311-.26*height),
                            (x0-.743,end-sign*.147,h-.111)])
            for a1,c in zip(pts,pts[1:]):
                M(a1,c,.084 if j else .104,m['iron'] if j==1 else m['cable'],sides=7)
        # Light duty bundle carried between saddles *under* the tray.
        y0=a+.12
        length=(b0-a)*rng.uniform(.61,.89)
        for j in range(1+i%2):
            sag=length*rng.uniform(.046,.12)
            pts=[]
            for t in range(14):
                v=t/13
                pts.append((x+.22+.049*j,y0+length*v,
                            h-.913-sag*4*v*(1-v)))
            for p,q in zip(pts,pts[1:]):
                M(p,q,.049 if j else .064,m['cable'],sides=6)
    batch.flush('Conduit baskets')


def upper_access(k,m):
    """The step-out above the white-room pivot, inferred from L11 / L23.
    Fixed at 340 ft. Return stairs project east, well above the truck.
    """
    batch=s._Steel(k,b.LUT)
    M=batch.member
    lo=L[16]
    x0,x1=6.101,8.064
    y0=Y-C
    z=lo-1.07
    M((x0,y0,z-.102),(x1,y0,z-.102),1.44,m['iron'],.162)
    for sign in (-1,1):
        y=y0+sign*.704
        M((x0,y,z-.168),(x1,y,z-.168),.125,m['red'],.295)
        M((x0,y,z-.291),(x1,y,z-.291),.204,m['rust'],.062)
        M((x0,y0+sign*.218,z-1.436),(x1-.24,y,z-.171),.17,m['red'],.184)
        M((x0,y0+sign*.24,lo-.545),(x1-.107,y,z-.141),.112,m['rust'],.161)
        M((x0,y,lo),(x1-.41,y,z),.099,m['rust'],.133)
        for d in (.54,1.093):
            M((x0,y,lo+d),(x1-.43,y,z+d),.057,m['red'])
            M((x1-.43,y,z+d),(x1-.095,y,z+d),.058,m['red'])
        M((x1-.098,y,z+.008),(x1-.098,y,z+1.091),.073,m['aged'])
        M((x0+.797,y,lo-.57),(x0+.797,y,lo+.56),.071,m['red'])
    for i in range(6):
        x=x0+.254*i+.13
        h=lo-1.07*(i+1)/6
        M((x,y0-.679,h),(x,y0+.679,h),.266,m['zinc'],.057)
        if i in (1,5):
            M((x+.106,y0-.679,h+.024),(x+.106,y0+.679,h+.024),
              .077,m['primer' if i==1 else 'tin'],.062)
    for dz in (.094,.54,1.089):
        M((x1-.098,y0-.704,z+dz),(x1-.098,y0+.704,z+dz),
          .081,m['rust'],.126 if dz<.1 else .055)
    M((x0+.125,y0-.271,z-1.458),(x0+.125,y0+.271,z-1.458),.47,m['red'],.287)
    # Short turn in pale lagging, with a bolted clean-out flange on each leg.
    x=x1-.041
    y=y0-.907
    pts=[(x,y+.987,z-1.62),(x,y+.24,z-1.62)]
    for j in range(1,7):
        t=j*pi/12
        pts.append((x,y+.24-.24*sin(t),z-1.38-.24*cos(t)))
    pts.append((x,y,z+.49))
    for j in range(1,7):
        t=j*pi/12
        pts.append((x-.24+.24*cos(t),y,z+.49+.24*sin(t)))
    pts.extend([(x-.61,y,z+.73),(x-1.06,y,z+.98),(x-1.571,y,z+.98),
                (6.016,y0-.81,z+.986),(5.83,y0-.56,z+.98),(5.792,y0-.227,z+.98)])
    k.tube('Upper landing return',pts,.099,m['wrap'],b.LUT,res=1)
    for h in (z-1.018,z+.301):
        M((x,y,h),(x,y,h+.105),.261,m['zinc'],sides=12)
        M((x,y,h+.061),(x,y+.235,h+.061),.082,m['rust'])
    M((x,y+.213,z-1.01),(x,y+.21,z-.163),.11,m['red'])
    M((x,y+.977,z-1.62),(6.227,y0+.104,z-1.62),.214,m['stove'],sides=10)
    # A slung channel and a pair of bare fixing points under the landing.
    for dx in (x-.63,x):
        M((dx,y0+.069,z-.122),(dx,y0+.069,z-1.62),.061,m['primer'])
        M((dx-.092,y0+.069,z-1.624),(dx+.093,y0+.069,z-1.624),.275,m['zinc'],sides=8)
    batch.flush('Upper return')


def north_spine(k,m):
    """Two narrow, wall-mounted conduits served by ladder brackets, including
    a crossover below the top deck and a loose return below the 320 ft deck.
    Nothing free-standing above the crane or projecting into the arm sweep.
    """
    batch=s._Steel(k,b.LUT)
    M=batch.member
    yc=Y+C
    x=5.965
    for j,(y,d,end) in enumerate(((yc+.575,.096,17),(yc+.721,.112,16))):
        for i in range(5,end+1):
            lo,hi=L[i-1],L[i]
            ma=m['aged'] if j else m['stove']
            if i in (7,10,11,15,17) and j:ma=m['rust']
            M((x,y,lo),(x,y,hi),d,ma,sides=8)
            for h in (hi-.48,lo+2.699):
                M((x,y,h-.092),(x,y,h+.076),d+.044,m['zinc' if i%3==0 else 'iron'],sides=8)
            if j:
                M((x,yc+.102,hi-.48),(x,y+.084,hi-.48),.176,m['rust'],.118)
                M((x,yc+.21,hi-.812),(x,y+.031,hi-.47),.089,m['red'])
                M((x,yc+.157,lo+2.699),(x,y+.071,lo+2.699),.123,m['rust'],.09)
        for height,sign in ((L[end],1),(L[4],-1)):
            pts=[(x,y,height)]
            for n in range(1,6):
                a=n*pi/10
                pts.append((x,y-.32*(1-cos(a)),height+sign*.32*sin(a)))
            pts.extend([(x-.187,yc+.382,height+sign*.317),
                        (x-.37,yc+.268,height+sign*.268),(x-.441,yc+.012,height-.046)])
            k.tube('North bend',pts,d*.5,m['iron'] if not j else m['rust'],b.LUT,res=0)
    for i in (8,13,15,17):
        h=L[i]-1.418
        M((x,yc+.527,h-.233),(x,yc+.527,h+.222),.347,m['rust'],.542)
        M((x+.174,yc+.336,h),(x+.174,yc+.78,h),.078,m['iron'],.342)
        if i!=17:
            pts=[(x-.077,yc+.732,h-.159),(x-.105,yc+.847,h-.38),
                 (x-.131,yc+.896,h-.796),(x-.162,yc+.754,h-1.103),
                 (x-.176,yc+.51,h-1.193),(x-.163,yc+.249,h-1.243)]
            k.tube('Strain relief',pts,.036,m['cable'],b.LUT,res=0)
    M((x,yc+.223,L[17]-.64),(x,yc+.63,L[17]-.64),.125,m['red'],.115)
    batch.flush('North chase')


def subtower(k,m):
    """Working landings under the south pipe bundle. Small vertical cabinets
    show against the darker core through a few gaps in the east frame."""
    batch=s._Steel(k,b.LUT)
    M=batch.member
    rng=random.Random(CABINET_SEED)
    for i,y1 in ((6,-2.061),(8,-1.583),(12,-2.883),(13,-2.31),(15,-2.914)):
        x=4.07
        y=Y+y1
        z=L[i]
        height=1.81+rng.uniform(-.19,.47)
        count=(2 if i in (8,13,15) else 1)
        for j in range(count):
            cy=y+j*.73
            for dx in (-.544,.544):
                M((x+dx,cy-.33,z+.023),(x+dx,cy+.33,z+.023),.131,m['rust'],.074)
            M((x-.648,cy,z+.151),(x+.654,cy,z+.151),.673,m['iron'],.291)
            M((x-.521,cy,z+height/2+.253),(x+.52,cy,z+height/2+.253),
              .635,m['stove' if i in (6,13) else 'zinc'],height)
            M((x+.558,cy-.259,z+height/2+.27),(x+.558,cy+.26,z+height/2+.27),
              .079,m['iron'] if j else m['tin'],height-.144)
            M((x-.602,cy,z+height+.263),(x+.66,cy,z+height+.263),.701,m['aged'],.072)
            for q in range(4):
                h=z+height-.287+.088*q
                M((x+.591,cy-.21,h),(x+.591,cy+.22,h),.065,m['stove'],.043)
        for n in range(3):
            cx=x-.207+.262*n
            h=z+height+.295
            M((cx,y,h-.131),(cx,y,h+.561),.103,m['stove'],sides=8)
            M((cx,y,h+.515),(cx,y+.229,h+.714),.105,m['stove'],sides=8)
            M((cx,y+.229,h+.714),(cx,y+1.193,h+.714),.115,m['zinc'],sides=8)
            M((cx,y+1.193,h+.714),(cx,y+1.193,L[i+1]-.147),.119,m['stove'],sides=8)
        # Wireway comes laterally off the cabinet and down to the foot rail.
        M((x,y-.27,z+1.207),(x,y-.71,z+1.207),.186,m['rust'],.157)
        M((x,y-.71,z+1.287),(x,y-.71,z+.012),.18,m['rust'],.16)
    batch.flush('Chase equipment')
def build(k,m):
    webs(k,m)
    stairs(k,m)
    railings(k,m)
    lift(k,m)
    girder_trays(k,m)
    upper_access(k,m)
    north_spine(k,m)
    subtower(k,m)
