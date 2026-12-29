"""Through the roof, one foldout. All coordinates on the board in millimetres."""
import os,math,random
from math import sin,cos,radians,pi
from plotter import Pen
import shared
W,H=488,322
X=[-135+270*t for t in (0,.30,.57,1)]
def draw(file,px=17):
    global p,L,B,O,A,rng
    rng=random.Random(376)
    p=Pen(W,H,px)
    p.translate(W/2,164)
    L,B,O,A=p.line,p.box,p.circle,p.at
    border()
    profile()
    section()
    plan()
    use_marks()
    title()
    p.write(file)

def title():
    B(-181,94,362,26,.61)
    L([(118,94),(118,120)],.55)
    L([(-181,95.7),(118,95.7)],.23,.73)
    length=p.word('ROOF WINDOWS · ECLIPSE 30 JUNE 1973',-31.5,112.5,10,1,'SemiBold')
    print('L type',round(length,2),'mm')
    with A(149.5,106.8,-3.6):
        stamp='8A2533'
        # Two edges of the rubber met the sheet first.
        B(-24.61,-7.04,49.6,14.54,.53,(.51,.07,.13,.31))
        p.word('REVISION',.15,3.24,5.98,(.55,.07,.13,.23))
        B(-24.8,-7.25,49.6,14.5,.65,stamp)
        B(-23.55,-6.0,47.1,12,.24,stamp)
        p.word('REVISION',0,3.02,5.98,stamp)
        for x,y in [(-15,-6),(-7.4,.4),(12,1),(21,6)]:
            for i in range(360):
                a,b=rng.gauss(x,2.8),rng.gauss(y,1.5)
                L([(a,b),(a+.28,b+.07)],rng.uniform(.064,.34),(1,1,1,rng.uniform(.21,.85)))
        for i in range(1100):
            x,y=rng.uniform(-25,25),rng.uniform(-7.5,7.5)
            L([(x,y),(x+.29,y+.06)],rng.uniform(.034,.39),(1,1,1,rng.uniform(.14,.8)))
def border():
    B(-230,-150,459,295,.29,.58)
    B(-227,-147,453,289,.16,.33)
    for s in [-1,1]:
        for i in [-147,-87,-27,33,93,142]:
            L([(227*s,i),(230*s,i)],.33,.65)
        for i in range(-210,226,60):
            L([(i,s*146-2.5),(i,s*149-2.5)],.31,.65)
    for x in [-207,208]:
        for y in [-130,124]:
            O(x,y,1.6,.19,.5)
            cross(x,y,3,.2,.47)
def cross(x,y,r,w=.21,c=.66):
    for d in (0,90):
        with A(x,y,d):
            L([(-r,0),(r,0)],w,c)
def rivet(x,y,r=.68,c=1):
    O(x,y,r,.25,c,'ffffff')
    t=rng.random()*pi
    a,b=r*cos(t)*.83,r*sin(t)*.83
    L([(x-a,y-b),(x+a,y+b)],.22,c)
def arrow(x,y,a=0,r=1,c=1):
    with A(x,y,a,r):
        L([(0,0),(-3.3,-.58),(-2.7,0),(-3.3,.58),(0,0)],.13,c,c)
def dashed(x,y,a,b,c=.45):
    L([(x,y),(a,b)],.21,c,dash=(7,1.5,1.4,1.5))
def free(coords,w=.46,c=.79,shake=.14):
    # fine wander with a hesitant start and a taper off the end
    for i in range(len(coords)-1):
        x,y=coords[i]
        a,b=coords[i+1]
        n=max(2,int(math.hypot(b-y,a-x)/1.5))
        pts=[(x,y)]
        for j in range(1,n):
            pts.append((x+(a-x)*j/n+rng.gauss(0,shake),y+(b-y)*j/n+rng.gauss(0,shake)))
        pts.append((a,b))
        L(pts,w*rng.uniform(.8,1.1),c*rng.uniform(.8,1.05))
def profile():
    # A locating elevation. Same 001 dimensions and droop as the shared exterior.
    with A(-190,-114,0,2.64):
        L([(-2,5.15),(58,5.15)],.085,.56)
        # Take the side elevation off the very same station table as the filmed aircraft.
        def frame(z,x):
            if x>shared.NOSE_JOINT:return x,-z
            a=radians(5)
            u=x-shared.NOSE_JOINT;v=z+1.3
            return (shared.NOSE_JOINT+u*cos(a)-v*sin(a),1.3-u*sin(a)-v*cos(a))
        contour=[]
        for sign in (2,1):
            xs=[5.5*t/42 for t in range(43)]+[5.501]+[5.5+(shared.LENGTH-5.5)*t/120 for t in range(1,121)]
            if sign==1:xs=xs[::-1]
            contour.extend(frame(shared._hermite(shared._LOW,x)[sign],x) for x in xs)
        L(contour,.211,.99,close=True)
        L([frame(-.911,-1),frame(-.911,0)],.109)
        L([frame(.351,5.5),frame(-1.3,5.5)],.143,.88)
        L([frame(-.22,2.19),frame(-.54,2.52),frame(-.43,5.5)],.082,.74)
        for x in (8.02,10.97,12.375,15.58,18.78,22,25.19,28.39,31.58,34.79,37.98,41.18,44.38,46.51,48.62,51.,53.27):
            _,k,h=shared._hermite(shared._LOW,x)
            L([(x,-k),(x,-h)],.073,.38)
        L([(5.57,-.27),(6.33,-.70),(6.29,-.17),(5.73,.02)],.078,1,.96,close=True)
        for a,b,c,d in [(6.47,7.07,7.04,6.36),(7.22,7.51,7.94,7.16)]:
            L([(a,-.63),(b,-.63),(c,-.19),(d,-.19)],.079,1,.92,close=True)
        L([(5.85,.04),(8.19,-.12)],.105,.76)
        L([(12,-.31),(44.5,-.31),(45,.31),(12.6,.31)],.08,.64,.20,close=True)
        for i,x in enumerate(shared.WINDOW_X):
            if i not in shared.PLUGS:B(x-.093,-.16,.186,.32,0,fill=.95)
        L(shared._perimeter(11.5,-.03,.95,1.8,.19),.118,.92,close=True)
        L([(11.25,-.1),(11.61,-.1)],.08,.86)
        O(8.88,-.37,.186,.086,.8)
        def fin(z,side):return (shared._hermite(shared._FIN,z)[side],-z)
        seq=[fin(1.42+.01*n,0) for n in range(555)]+[fin(6.96-.01*n,1) for n in range(619)]
        L(seq,.21,.98,'ffffff')
        for i,j in [(0,3),(10,34),(41,44)]:
            a,b=2.598+.057*i,2.598+.057*j
            L([fin(a,0),fin(a,1),fin(b,1),fin(b,0)],.041,.94,.77,close=True)
        L([(52.31,-6.81),(51.86,-1.76),(54.71,-1.01)],.105,.89)
        L([(52.15,-4.16),fin(4.16,1)],.089,.8)
        B(51.341,-6.875,.646,.644,.057,.91)
        L([(51.35,-6.875),(51.98,-6.23),(51.98,-6.875),(51.35,-6.23)],.067,1,.8,close=True)
        B(46.4,-1.5,.65,.65,.08)
        L([(49.2,.93),(50.34,1.61),(49.5,.83)],.108,.95,.37)
        O(50.34,1.61,.187,.075,.93,.79)
        L([(17.3,.67),(23.7,.34,32.7,.7,36.5,.49),(46.2,.24),(47.2,1.08),(37.1,1.52),(28,1.46),(17.3,.67)],.184,1,'ffffff')
        L([(35,1.48),(35,2.46),(37.2,2.59),(46.1,2.26),(47.55,1.97),(47.55,1.13),(39.2,1.31)],.16,1,.28)
        for x in (35.35,36.33,38,39,43,45,46.25,47):
            L([(x,1.45),(x,2.17)],.10,.88)
        L([(19.7,.75),(33.7,.78),(45.6,.41),(46.17,1.09)],.087,.81)
        for x in (36.11,38.54,41.55,45.89):L([(x,.69),(x+.1,1.18)],.068,.71)
        B(35.02,1.55,.54,.89,.074,1,.91)
        B(45.13,1.27,2.33,.82,.063,.94,.79)
        for i in range(5):L([(45.36+i*.43,1.34),(45.46+i*.43,2.04)],.054,'ffffff')
        for x in (16,23):L([(x,-1.45),(x+.13,-1.9),(x+.38,-1.45)],.1,.89)
        for x,rad in [(shared.MAIN_X,.5715),(shared.MAIN_X-shared.WHEELBASE,.394)]:
            L([(x,1.5),(x,5.15-rad)],.27)
            L([(x-1.37,1.45),(x,3.62)],.14)
            L([(x+.65,2.42),(x,3.24),(x+.32,3.75),(x,4.11)],.119)
            B(x-.23,2.5,.46,.75,.092,.91,.37)
            L([(x-.36,3.48),(x+.31,3.48)],.105)
            L([(x-1.25,1.54),(x-.64,2.32),(x+.62,2.32),(x+.62,1.57)],.106,.91,.17)
            for off in ([-.807,.807] if rad>.5 else [0]):
                O(x+off,5.15-rad,rad,.1,1,.95)
                O(x+off,5.15-rad,rad*.48,.06,1,'ffffff')
                O(x+off,5.15-rad,rad*.19,.06,1,.68)
            L([(x-.83,5.15-rad),(x+.8,5.15-rad)],.11,.78)
        for x in shared.CROWN_X:B(x-.23,-1.78,.46,.43,0,fill=1)
        B(31.7,-2.95,11.1,2.48,.157,.98,dash=(.56,.4))
        for i in (31.7,42.8):
            L([(i,-.46),(i,6.7)],.09,.42,dash=(.65,.61))
        L([(31.7,6.7),(42.8,6.7)],.1,.62)
    L([(-92,-96.3),(-92,-93),(-173,-93),(-173,-63.1)],.27,.57)
    arrow(-173,-63.1,90,1.23,.81)
def section():
    # Roof section and the light columns passing through the flush plates.
    for x in X:
        dashed(x,-73,x,89,.37)
    with A(0,-61):
        for x in [-181,181]:
            L([(x,-3),(x,26),(x-2,30),(x+2,33),(x,36),(x,93)],.36,.86)
        gaps=[]
        lo=-181
        for i,x in enumerate(X+[181]):
            hi=x-([9,15.5,10,9,0][i])
            roof_strip(lo,hi)
            if i<4:
                gap=x-hi
                gaps.append((x,gap))
                lo=x+gap
        for x,gap in gaps:pane(x,gap)
        # Hints of the hidden flanges of frames on the far side
        for x in [-174,-100,-16,67.8,103.3,171]:
            for k in [-1,1]:
                L([(x+2*k,6),(x+2*k,11),(x+.8*k,12),(x+.8*k,81),(x+3*k,85)],.24,.45,dash=(4,1.4))
            B(x-2.6,7,5.2,2,.23,.56)
        for x in [-165,-109,-87,-24,59,76,94,163]:
            with A(x,31,0,1,1.43):
                for radius in [4.5,3.5]:
                    O(0,0,radius,.24,.49)
        for z,w in [(84,.72),(86,.24),(88,.55)]:
            L([(-181,z),(181,z)],w,.88)
        for i in range(-178,180,3):
            L([(i,86),(i-2,88)],.20,.6)
        for i in range(-174,178,15):
            B(i,82.8,5,1.2,.23,.85)
            rivet(i+2.5,85,.5,.75)
        # optical drawing, slope forward about 13 degrees
        for i,x in enumerate(X):
            length=40 if i==2 else (30,32,51,46)[i]
            end=[12.4,22,14,19][i]
            for u in [-3.45,3.45]:
                if i==1:end=22-u*.978
                if i==3:end=19+u*.966
                L([(x+u-.23*length,-length),(x+u+.23*end,end)],.50,.96)
                arrow(x+u-4.55,-19.8,77,1.34,.98)
            end=[12.4,22,14,19][i]
            L([(x-.23*length,-length),(x+.23*end,end)],.31,.70,dash=(5,1.1,1,1.1))
        eclipse(X[2]-.23*57,-57)
        london(X[0])
        paris(X[1])
        camera(X[2])
        servo(X[3])
def roof_strip(a,b):
    B(a,0,b-a,5.3,0,fill=.36)
    for z,w in [(0,1.63),(1.55,.43),(5.3,1.08),(6.65,.3)]:
        L([(a,z),(b,z)],w,.99)
    for i in range(int((b-a-4)/1.56)):
        u=a+4.25+i*1.56
        L([(u,1.54),(u-3.75,5.29)],.435,.99)
    for i in range(int((b-a-12)/9)):
        u=a+9+i*9
        L([(u-.77,.23),(u,1.36),(u+.77,.23)],.21,'ffffff')
        if i%3==1 and a+12<u<b-12:
            L([(u-3.41,6.67),(u-1.1,8.33),(u+1.1,8.33),(u+3.41,6.67)],.32,.84)
            B(u-.87,6.64,1.74,1.14,.23,1,.36)
def pane(x,r):
    with A(x,0):
        # Flush edge, stepped annular seat and the flared interior light well.
        for y in (0,2.28):L([(-r,y),(r,y)],.39,.88)
        for u in (-.73,.45):
            L([(r*u,1.76),(r*u+1.4,.47)],.22,.7)
            L([(r*u+.88,1.76),(r*u+2.28,.47)],.22,.7)
        for s in [-1,1]:
            with A(0,0,0,s,1):
                L([(r,0),(r,2.4),(r-1,2.4),(r-1,4),(r+1.7,4),(r+1.7,5.8),(r+6.7,12.3),(r+11,12.3),(r+11,10.9),(r+8.4,10.9),(r+5,5.1),(r+5,.3)],.52,1,.96,close=True)
                L([(r+1.73,4),(r+7.48,11.56)],.26,'ffffff')
                B(r+.56,.58,3.78,1.47,.21,1,'ffffff')
                B(r+2.04,1.98,.89,3.49,.15,1,'ffffff')
                L([(r+1.6,1.3),(r+3.2,1.3)],.34)
                L([(r+6.1,6.68),(r+7.6,8.64),(r+12,8.64),(r+14,6.67)],.37)
                B(r+8,8.65,4.2,2.12,.36,1,'ffffff')
                rivet(r+10,9.73,.66)
                L([(r+6.55,12.35),(r+12.3,12.35)],.64)
                L([(r-1.2,2.8),(r-1.2,5.8),(r+5.6,13.4)],.37)
def eclipse(x,y):
    with A(x,y):
        for r,dx,dy,w,c in [(16.65,0,0,.69,.87),(17.59,2.81,1.12,.76,.95),(17.95,2.81,.95,.28,.45)]:
            pts=[]
            for i in range(101):
                ang=i*pi/50
                q=r+rng.gauss(0,.099)
                pts.append((dx+q*cos(ang),dy+q*sin(ang)))
            L(pts,w,c)
        for k in range(15):
            with A(0,0,k*24+rng.uniform(-6,6)):
                r=rng.uniform(21,22.7)
                free([(r,0),(r+rng.uniform(3.63,8.8),rng.uniform(-.4,.4))],.725,.89,.103)
        for t,a,b in [(153,22.1,28.7),(119,21.5,25.2),(-55,22.6,25.3),(-115,21.3,25.6),(18,22.5,26.9)]:
            with A(0,0,t):
                L([(a,.31),(b,-.23)],.35,.71)
        O(0,0,19.6,.21,.37,part=(126,251))
        cross(0,0,1.6,.26,.7)
def fastplate(x,y,w,h,col=.06):
    B(x,y,w,h,.47,1,'ffffff')
    B(x+.76,y+.75,w-1.52,h-1.5,.21,.86,col)
    for i in [x+1.56,x+w-1.56]:
        for j in [y+1.52,y+h-1.52]:rivet(i,j,.56)
def flange(x,y,r,h=2):
    B(x-r,y,r*2,h,.42,1,'ffffff')
    for k in [-1,1]:B(x+k*r-1,y-.56,2,.56,.23,1,.55)
    L([(x-r,y+h-.53),(x+r,y+h-.53)],.23)
def axle(x,y,r=3):
    O(x,y,r,.49,1,'ffffff')
    O(x,y,r*.65,.29,1,.18)
    rivet(x,y,r*.33)
def support(x,y,side=1):
    with A(x,y,0,side,1):
        B(-4,-1.73,8,1.73,.4,1,'ffffff')
        B(-2,-3.2,4,1.47,.28,1,.55)
        rivet(-3,-.9,.43)
        rivet(3,-.9,.43)
def optic(x,y,r=5,angle=0):
    with A(x,y,angle):
        L([(-r,0),(-r*.39,-1.5,.44*r,-1.44,r,0),(.45*r,1.46,-.43*r,1.25,-r,0)],.32,1,'ffffff')
def london(x):
    with A(x,0):
        # Quartz, collector, telescope and beam splitter, two unequal arms and drive
        for s in [-1,1]:
            B(s*22-1.32,38,2.64,44,.5,1,'ffffff')
            support(22*s,84)
        for y in (39,77):flange(0,y,24,2.65)
        for side in (-1,1):
            with A(0,0,0,side,1):
                L([(14,41.7),(20.6,48.3),(20.6,41.7)],.38,.95,.19)
                L([(13.5,77),(20.63,70.4),(20.63,77)],.42,.94,.18)
                B(19.34,51.62,3.3,10.67,.35,1,'ffffff')
                for y in [53.14,60.56]:rivet(21,y,.75)
                for y in (45.1,66.4,73.2):rivet(22.03,y,.69)
        for i in range(7):L([(-14.4+i*1.76,77.11),(-12.65+i*1.76,79.1)],.21,.9)
        with A(3.8,14,-13):
            B(-7.3,-2,14.6,7.4,.6,1,'ffffff')
            B(-6.17,5.4,12.34,20,.46,1,.07)
            B(-5.64,4.65,1.44,20.67,.28,1,.74)
            for h in (-1,6.4,19.4):flange(0,h,7.8,1.53)
            optic(0,2.4,5.8)
            L([(-3.5,3.3),(0,25),(3.5,3.3)],.29,.93)
            for i in range(3):L([(1.8+i,10),(1.8+i,17)],.22,.8)
        fastplate(-9.7,17.4,10,19,.11)
        axle(-4.7,24,3.24)
        B(-6.28,36.4,3.3,2.75,.41,1,.09)
        for y in [29.7,31.05,32.4,33.75]:L([(-6.9,y),(-2.39,y)],.28)
        B(-13.36,22.5,3.76,3.26,.41,1,.16)
        B(-17.3,20.1,4.04,8.46,.43,1,.22)
        for y in range(21,29):L([(-17.2,y),(-13.5,y)],.23)
        L([(-15.6,28.52),(-15.6,32.6),(-10,36),(-10,38)],.43)
        L([(-2.8,25),(1.7,20),(3.4,25),(-2.8,28)],.39,1,'ffffff')
        axle(3.3,23.8,2.28)
        # sliding arm and cryostat
        fastplate(-19.82,43.6,39.6,30)
        L([(-19.5,50),(-12.85,43.9)],.43)
        L([(19.7,50),(13,43.7)],.43)
        B(3,44.1,8.4,6,.32,1,'ffffff')
        optic(7,46.95,3.79)
        L([(7,48),(7,63),(13.7,63)],.28,.86,dash=(2,.74))
        L([(-10,54.1),(16,54.1)],.28,.76,dash=(1,1))
        with A(7,54,45):
            B(-5.9,-.84,11.8,1.7,.42,1,'ffffff')
        B(2.9,62.45,8.2,1.46,.42,1,.67)
        B(4.2,63.9,5.6,3.5,.36)
        B(5,67.5,4,3.85,.36,1,.55)
        B(14.62,49.2,1.42,9.8,.37,1,.71)
        B(16.32,52.4,3.4,3.46,.29,1,.07)
        B(-7.85,49.55,1.44,9.28,.46,1,.56)
        for h in (48.74,59.63):B(-17.43,h,14.6,1.5,.29,1,.16)
        B(-16.78,51.71,9.1,4.83,.33,1,'ffffff')
        for u in range(8):
            L([(-16+u,51.83),(-15.4+u,53.4)],.23)
        axle(-11,66.3,4.63)
        L([(-13.2,66.7),(-16,56.4),(-14.85,56.4),(-10.8,65.5)],.41,1,'ffffff')
        rivet(-12.9,66.45,.86)
        for i in range(5):O(-3.6+i*1.57,70,.32,.26,1,1)
        L([(19.8,69.44),(28.8,73.4,26,61,29.1,54),(31.4,46.8,26.5,34,17.4,34),(14.44,34.5)],.42,.96)
        B(14,33,3.65,3.06,.33,1,.15)
        for i in (15,16,17):L([(i,33),(i,36)],.22)
        B(23.2,68.52,2.65,2.25,.4,1,.14)
        B(8.8,73.6,6.4,3.4,.32,1,.09)
        for i in range(4):L([(10+i,73.82),(10+i,76.91)],.22,.91)
def paris(x):
    with A(x,0):
        # Steering flat mounted on two ball races. Horizontal lead screw under the slide.
        for i in [-1,1]:
            B(i*25-1.13,42,2.26,39.7,.47,1,'ffffff')
            support(i*25,84)
            L([(i*25,54),(i*13,80.9)],.34,.75)
        with A(5.06,22,-51.5):
            B(-12,-1.38,24,2.76,.56,1,'ffffff')
            B(-11.8,.37,23.6,.85,.22,1,.84)
            L([(-9,1.47),(-6,4.46),(7,4.46),(10,1.47)],.39,1,.15)
            for u in [-7.8,7.8]:
                rivet(u,-.29,.55)
        L([(4.89,22),(-16.1,22),(-16.1,54.1)],.32,.94,dash=(4.12,1.1,.87,1.1))
        for dy in [-3.39,3.39]:
            L([(5.06-.8*dy,22+dy),(-16.1-dy,22+dy),(-16.1-dy,31)],.27,.95)
        arrow(-5.2,22,180,.76,.94)
        L([(-21.1,27),(-11.1,17)],.94)
        for u in [-2,10.8]:
            L([(4,23),(u-2.5,33),(u+2.5,33),(6.1,22)],.57,1,'ffffff',close=True)
        axle(4.66,23.6,3.39)
        for x1 in (-2.4,11.9):
            axle(x1,34.45,2.53)
        B(-5.6,31.74,20.72,1.33,.36,1,.24)
        flange(4.6,37.1,24.5,1.4)
        B(-20.2,38.54,51.8,3.28,.5,1,'ffffff')
        for i in range(31):L([(-18+i*1.54,38.81),(-16.6+i*1.54,41.35)],.24,.91)
        for u in [-5,13.44]:B(u-1.52,36.5,3.5,6.4,.32,1,'ffffff')
        fastplate(24.1,34.4,9.5,11.16,.12)
        axle(29,40.1,2.82)
        B(33.6,38.8,2.8,2.48,.36,1,.57)
        B(36.4,36.6,1.25,7,.26,1,'ffffff')
        flange(0,43,27,1.8)
        # Galilean path down to the receiver and its bellows
        B(-22.5,15.8,11.94,13.2,.45)
        rivet(-20.63,17.64)
        B(-20.31,29.1,8.45,7.91,.52,1,'ffffff')
        optic(-16.1,31.4,3.86)
        for i in range(4):L([(-20.31,33+i),(-11.86,33+i)],.23)
        fastplate(-21.5,47.3,16.54,27.4,.04)
        for y in [48.6,64.2,69.8]:flange(-13.32,y,7.8,1.4)
        B(-18.65,50,10.42,14,.34,1,.15)
        for i in range(6):B(-18.89,51.1+i*2,10.94,1.1,.23,1,.17)
        B(-4.97,54,8,7,.43,1,.09)
        fastplate(3,48.85,18,27,.09)
        B(-19.65,74.7,4.65,4.82,.4,1,.11)
        B(14.23,75.85,3.78,3.68,.41,1,.06)
        B(-11,74.7,3.89,4.8,.34,1,.23)
        L([(5.9,48.7),(5.9,44.89),(13.45,44.89),(13.45,48.7)],.43,1,.19)
        for i in range(4):rivet(-2.74+i*1.46,56.83,.48)
        axle(12,57,5.55)
        for i in range(4):L([(8,65+i*1.5),(16,65+i*1.5)],.43)
        for i in range(12):
            with A(12,57,i*30):L([(0,-5.49),(0,-4.28)],.25)
        for x in [-5,13.44]:
            rivet(x,38.12,.69)
            rivet(x,41.41,.69)
        B(25.6,45.6,4.15,2.8,.31,1,.18)
        L([(25.61,46.9),(29.6,46.9)],.25)
        for x in [-26.13,23.89]:
            for j in range(3):B(x,49+j*9.43,2.22,3.49,.21,1,.18)
        for m in range(2):
            L([(15+m,76),(25,82+2*m,34+2*m,72,33+m*2,57),(32+2*m,49,29,48,27,48-m)],.46,.9)
        flange(0,79.5,26)
        # correction where the rail foot was set out twice
        free([(-26.24,56.3),(-26.7,79.6),(-16,79.6)],.75,.78)
        free([(-27,60),(-27.1,80.3),(-21,80)],.29,.5)
def camera(x):
    with A(x,0):
        for s in (-1,1):
            with A(0,0,0,s,1):
                B(13.3,12.73,9,2.57,.49,1,'ffffff')
                L([(14.2,15.3),(15,24.34),(11,27),(10,24.5),(12.9,15.3)],.47,1,'ffffff',close=True)
                rivet(15,14,.67)
                rivet(20.4,14,.67)
                L([(10,22.5),(3.6,20.7),(4.1,26.4),(12.1,26.4)],.43,1,'ffffff')
                axle(12.7,24,2.46)
        with A(4.6,20,-13):
            # long barrel, end pads and gimbal bearing
            B(-6.05,-6.6,12.1,38.7,.63,1,'ffffff')
            B(-5.99,3.4,11.89,29,0,fill=.28)
            B(-5.64,3.56,2.14,28.74,0,fill=.97)
            B(2,4.74,1.5,26.4,0,fill='ffffff')
            for y in [-6.87,-3.67,.6,5.6,28.35,30.6]:flange(0,y,6.84,1.26)
            optic(0,-4.76,5.95)
            for s in [-1,1]:
                B(s*8-1.77,-5.1,3.55,7.8,.44,1,'ffffff')
            L([(-4,-3.7),(0,34.3),(4,-3.7)],.26,.89)
            flange(0,1.5,10,3)
            axle(0,2.73,3.9)
            # selector prism, opposed grips and camera magazines
            L([(-6.65,32),(6.6,32),(12.3,42),(12.3,53),(5.45,59.3),(-10.91,59.3),(-12.44,56),(-12.44,40)],.68,1,'ffffff',close=True)
            L([(-7,33.2),(6.12,33.2),(10.6,42),(10.6,52),(-10.8,52),(-10.8,41),(-7,33.2)],.26,1,.13)
            for a,b in [(-8.6,40),(6.2,36.5),(9,50),(-9.35,50),(-9.55,56.3),(5,56)]:rivet(a,b,.64)
            B(-5.5,37.22,11,12.55,.33,1,'ffffff')
            L([(-4.99,38),(4.98,49.4)],1.03)
            L([(0,32),(0,43.45),(14,43.45)],.26,.92,dash=(2,.61))
            B(-5.27,52.1,10.73,7.15,.34,1,.26)
            for s in [-1,1]:
                with A(0,0,0,s,1):
                    B(12.26,41.4,3.4,5,.43,1,.21)
                    B(15.67,39,5.18,10.36,.4,1,'ffffff')
                    axle(18.25,43.1,1.97)
                    L([(9.8,52.77),(17.75,52.77),(17.75,48)],.93)
                    B(17.4,48.65,2.15,9.8,.39,1,.75)
                    for i in range(5):L([(17.7,50.3+i*1.5),(19.2,50.3+i*1.5)],.2,'ffffff')
        L([(20,14.86),(25,20,31,16,35.8,24),(43,35,39.5,54,35.9,55.8)],.42,.98)
        L([(20.84,14.72),(26,19,31,14.3,37,24),(44,35,40.9,55,36.2,56.6)],.29,.91)
        with A(35.7,56.4,-13):
            B(-1.55,-1.59,3.1,3.18,.43,1,.06)
            for k in [-1,0,1]:L([(k,-1.35),(k,1.47)],.22)
        O(4.61,20,58.46,.27,.51,part=(53,114),dash=(7,1.24,1.5,1.24))
        O(4.61,20,61.92,.19,.44,part=(69,116))
def servo(x):
    with A(x,0):
        # Servo bearing, tracking pickup and vertical optical bench
        B(-17.5,12.65,3.8,18.17,.51,1,'ffffff')
        L([(-14,29),(-4,19),(1,22),(-13.2,32),(-17.5,32)],.51,1,.1)
        with A(4.37,19,38.5):
            B(-8.6,-1.4,17.2,2.9,.61,1,'ffffff')
            B(-7.86,.39,15.76,.8,.24,1,.82)
        axle(-4.15,22.34,3.57)
        B(-9.55,20,3.61,5.1,.34,1,.08)
        B(-12.3,17.35,3.12,10.27,.45,1,.38)
        B(-21,12.7,8.39,2.5,.42,1,'ffffff')
        rivet(-19.41,13.95,.66)
        rivet(-14.25,13.95,.66)
        B(13.8,12.72,6.5,3.88,.39,1,'ffffff')
        B(9,14,11.45,11.3,.43,1,'ffffff')
        L([(9.6,14.11),(19.5,24.01)],.92)
        L([(4.37,19),(14.49,19),(14.49,36)],.3,.99,dash=(3,.95))
        for h in [-2.55,2.55]:L([(4.37+1.26*h,19+h),(14.49+h,19+h),(14.49+h,36)],.26,.96)
        with A(0,0):
            L([(-5.61,22.7),(-2.88,15.1),(2.22,18.4)],.58)
            L([(-4.16,25.9),(3.7,23.4),(1.1,20.52)],.51)
            axle(2,20.81,1.92)
        L([(-12.3,19.2),(-20,18,-24,41,-15.3,46),(0,54,0,41,8,47)],.43,.95)
        upright()
def upright():
    with A(9.8,0):
        for u in [-15.5,20]:
            B(u-1.5,34.67,3,47.1,.52,1,'ffffff')
            support(u,84)
        flange(2.5,78.8,19.5,2.5)
        B(-.62,25.4,11.52,6.7,.4,1,'ffffff')
        optic(4.8,27.73,4.76)
        L([(4.7,27.4),(4.7,74)],.27,.9,dash=(3,.76))
        for y in [33,46.8,62.7,74.35]:flange(2.1,y,20,1.69)
        for y in (29.7,36,43,50,59,65.8,70.5):flange(4.7,y,7.35,1.5)
        B(-1,37.5,11.44,5.5,.46,1,.04)
        optic(4.7,40.5,5.35)
        B(-1.5,51.67,12.45,7.36,.39,1,.13)
        for i in (-1,1):
            B(4.6+i*3-1.4,51.67,2.81,7.25,.29,1,.43)
        B(.2,67.2,9.1,3.6,.41,1,.22)
        fastplate(-13.13,48.8,8.4,12.32)
        axle(-9,54,2.91)
        for k in [0,1]:
            L([(11.11,55.3+k*2),(26,51+k*3,22,77,33,74.5+k*2.2)],.33,.95)
        L([(-17,39),(-26,51),(-26,78.74),(-17,78.74)],.49,1)
        for h in range(5):rivet(-24.3,55+h*5,.52)
        B(30,70.9,5.21,13.1,.42,1,'ffffff')
        B(31.52,73.15,3.02,4.3,.35,1,.34)
        for y in [39.72,53.21,66.14]:
            B(18.4,y,3.27,7,.33,1,'ffffff')
            rivet(20,y+1.51,.62)
            rivet(20,y+5.43,.62)
        for x in [-11,8.5]:B(x,76.2,5.2,2.6,.41,1,.25)
def plan():
    labels=[]
    with A(0,61.8):
        for s in [-1,1]:
            with A(0,0,0,1,s):
                for y,w,c in [(22.9,.41,.9),(21.4,.21,.78),(15.8,.22,.44)]:
                    L([(-181,y),(181,y)],w,c,dash=(6,1.65) if y==15.8 else ())
                for x in range(-173,181,5):
                    O(x,20.08,.3,.18,.72,.53)
        for x in [-181,181]:
            L([(x,-25),(x,-2),(x+2,1),(x-2,4),(x,6),(x,25)],.38,.94)
        for i in (-166,-108,-83,-21,51,108,165):
            L([(i,-21.55),(i,21.55)],.23,.48,dash=(4,.86))
            for y in [-19,-14,14,19]:rivet(i+1.2,y,.35,.58)
        dashed(-186,0,186,0,.57)
        for i,x in enumerate(X):
            with A(x,0):
                clover=i==1
                r=(17.85 if clover else 14.66)
                O(0,0,r,.56,.96,'ffffff')
                O(0,0,r-1.01,.26,.85,.24)
                O(0,0,r-3.12,.49,1,'ffffff')
                O(0,0,r-3.67,.23,1)
                O(0,0,r+1.99,.19,.34,part=(103,310))
                O(0,0,r+2.89,.21,.43,part=(40,161))
                for j in range(8):
                    with A(0,0,j*45+22.5):
                        O(0,0,r-2,.2,.55,part=(94,128),dash=(1.7,.9))
                        for tab in [-1,1]:
                            with A(tab*1.83,0):
                                L([(0,r-1.25),(0,r-2.65)],.22,.82)
                        rivet(0,r-2,.92)
                if clover:
                    for k in range(4):
                        with A(0,0,k*90):
                            for side in [-1,1]:rivet(2.53*side,11.11,.55)
                            L([(-3,11.36),(-2.08,12.35),(2.08,12.35),(3,11.36)],.31,1)
                    for s in [-1,1]:
                        for t in [-1,1]:
                            a,b=5.57*s,5.57*t
                            O(a,b,5.46,.31,.89,.16)
                            O(a,b,4.6,.54,1,'ffffff')
                            cross(a,b,1.53)
                    O(0,0,2.37,.29,1,'ffffff')
                    O(0,0,1.42,.47)
                    cross(0,0,.9)
                else:
                    g=shared.PORT_D[i]*66
                    O(0,0,g+.94,.32,.9,.17)
                    O(0,0,g,.62,1,'ffffff')
                    cross(0,0,g+3,.23,.72)
                    for j in range(8):
                        with A(0,0,j*45):
                            O(0,g+1.71,.38,.22,.87,.26)
                if i==1:
                    # dimension is a leader across ONE of the four ten centimetre panes
                    with A(5.57,-5.57):
                        labels.append((x,"Ø10 cm"))
                        dim(4.6,-14,'Ø10 cm',18.7)
                elif i==3:
                    with A(0,0,0,-1,1):
                        dim(g,-25,'',23)
                    B(-55.1,-19.8,32.5,9.16,0,fill='ffffff')
                    labels.append((x,"Ø12 cm"))
                    p.word('Ø12 cm',-39.2,-11.6,6.33)
    assert labels==[(X[i],"Ø%d cm"%round(shared.PORT_D[i]*100)) for i in (1,3)],labels
def dim(r,angle,label,end):
    with A(0,0,angle):
        L([(-r-1.58,0),(end,0)],.35,.97)
        for s in [-1,1]:
            arrow(s*r,0,0 if s==1 else 180,.96,1)
            L([(s*r,-1.45),(s*r,1.45)],.23,.87)
    dx=end*cos(radians(angle))
    dy=end*sin(radians(angle))
    L([(dx,dy),(dx+36.3,dy)],.36,.98)
    if label:
        # old line partly erased under the new one
        free([(dx-5,dy+4),(dx+1.24,dy+2.3),(dx+33.4,dy+2.6)],.52,.16)
        free([(dx,dy),(dx+36.25,dy-.23)],.35,.68,.079)
        B(dx+1,-14,34,8.27,0,fill='ffffff')
        p.word(label,dx+18,dy-1.74,6.33)

def use_marks():
    """Powder in thumb wipes, restrained compass overshoot and pen tests on the selvage."""
    ran=random.Random(194)
    def smudge(x,y,angle,scale,force=1):
        with A(x,y,angle,scale):
            for i in range(460):
                sx=ran.gauss(-1.7,3.78)
                sy=ran.gauss(0,1.77)
                d=ran.uniform(1,9)
                L([(sx,sy),(sx+d,sy+ran.uniform(-.51,.56))],ran.uniform(.11,.88),(.16,.18,.21,force*ran.uniform(.002,.013)))
            for i in range(100):
                O(ran.gauss(0,4.2),ran.gauss(0,1.88),ran.uniform(.04,.24),0,fill=(.08,.09,.13,force*ran.uniform(.01,.29)))
    for spec in [(-13.4,54.4,-4,1.41,.85),(-26,54.7,3,.73,.55),(-80.2,15,63,.94,1.03),
                (-88,23,-18,.68,.74),(65.5,61,34,1.27,.65),(-203,-66,47,1.2,.65),
                (-154,119,3,.52,.36),(7,132,24,1.04,1.06),(45,136,-13,.87,1.08),
                (158,-57,-31,.74,.66),(194,27,-39,1.63,.78),(63,-85,-18,.87,.5),
                (-42,-109,-8,1.56,.55),(-28,-137,36,.74,.74),(-116,-72,-33,.8,.4),
                (-113,51.1,31,.65,.6),(223,83,-54,2.6,.54),(171,131,8,1.94,.7)]:
        smudge(*spec)
    # Rubbed-out first attempt at the diameter leader, with a trace left at the elbow.
    for i in range(100):
        x=ran.uniform(-36,1)
        y=54.1+ran.gauss(0,.56)
        L([(x,y),(x+ran.uniform(.32,4),y+ran.gauss(0,.18))],ran.uniform(.11,.36),(.28,.28,.28,ran.uniform(.014,.09)))
    # The compass carried through the paper. Partial construction lines only.
    for x,y,r,t in [(-54,61.8,23.3,106),(18.9,61.8,19.4,207),(135,61.8,19.5,-42),
                    (-135,61.8,18.5,-143),(23.5,-41,62.2,51),(-49.3,-39,17.9,280)]:
        O(x+.24,y-.21,r,.21,.43,part=(t,t+59))
        O(x+.14,y-.16,r+.57,.18,.31,part=(t+9,t+84))
        b=radians(t+32)
        L([(x+(r-2)*cos(b),y+(r-2)*sin(b)),(x+(r+3)*cos(b),y+(r+3)*sin(b))],.24,.41)
    for x in [-181,-135,-54,18.9,135,181]:
        L([(x+.32,30.2),(x+.2,38.53)],.22,.37)
    for x,y,side in [(-181,-61,-1),(181,-61,1),(-181,23,-1),(-181,84.7,-1),(181,38.91,1)]:
        L([(x,y),(x+side*ran.uniform(3,8),y+ran.uniform(-.13,.12))],.23,.58)
    # graphite powder along the working side of the steel, a few short nib strokes
    for i in range(210):
        t=ran.uniform(-144,109)
        x=-197.1+t*.096+ran.gauss(0,.55)
        L([(x,t),(x+.25,t+ran.uniform(1.24,3.55))],ran.uniform(.06,.34),ran.uniform(.034,.21))
    for i in range(11):
        x=ran.uniform(205,212)
        y=ran.uniform(96,103)
        L([(x,y),(x+1.22,y+ran.uniform(-4.1,-1))],ran.uniform(.13,.39),ran.uniform(.39,.85))
    # A little grime trapped against the trimmed edge and a few small inclusions in the stock.
    for i in range(2800):
        x=ran.uniform(-244,244)
        y=ran.uniform(-164,158)
        if -182<x<182 and y>90:continue
        if i<800:x=ran.choice([1,-1])*(244-abs(ran.gauss(0,3)))
        elif i<1500:y=ran.choice([-164,158])+ran.gauss(0,4)
        r=ran.uniform(.033,.235)
        O(x,y,r,0,fill=(.25,.15,.07,ran.uniform(.03,.36)))
    for i in range(36):
        x=ran.uniform(-244,244)
        y=ran.uniform(-164,92)
        O(x,y,ran.uniform(.135,.69),0,fill=(.31,.19,.07,ran.uniform(.07,.24)))
