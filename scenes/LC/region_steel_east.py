"""Clipped hose and cable runs on the E face. All distances refer to
the fixed 20 ft landings. Top two openings stay light under the crane.
"""
from math import cos,sin,tau
import random
import base as b, shared as s, sim

L=b.LEVELS
Y=b.TOWER_XY[1]
C=b.COLUMN_HALF


def _hang(k,pts,radius,slack,ma,seed):
    c=sim.hang('STEEL_Fixed.Slung conduit',*pts,radius=radius,sag=slack,
               material=ma,collection=k.collection,seed=seed,kink=.006)
    c.parent=b.LUT
    c.data.bevel_resolution=0


def transfers(k,m):
    """Power and pressure sensing on the outside of the rail. Return
    straight to the chase on the same landing, or to a beam hung box."""
    b1=s._Steel(k,b.LUT)
    M=b1.member
    # End tin clamped to the outboard face of a web or a diagonal.
    # Run the bundled cables outboard of steel, with full access to steps.
    for j,(i,dy,h0,h1,n) in enumerate((
            (8,-2.10,-.31,-.38,1),
            (9,-3.01,-.39,.96,2),
            (11,-2.76,-.39,.48,2),
            (12,-1.65,1.88,-.31,1),
            (14,-2.46,-.34,-.36,2),
            (16,-2.59,-.30,.86,3),
            (17,-1.15,-.34,-.37,1))):
        z=L[i]
        y=Y+dy
        # A short return at the upper storey fed from the nearest beam.
        a=Y+.704 if i<17 else Y+.22
        x=6.82 if i<17 else 6.57
        # Foot on casting, flanged junction box and spun cover.
        if h1<0:
            M((6.211,y,z+h1),(x-.19,y,z+h1),.286,m['rust'],.174)
        else:
            M((6.19,y,z-.226),(x-.19,y,z-.226),.286,m['rust'],.196)
            M((x-.26,y,z-.24),(x-.26,y,z+h1+.11),.166,m['aged'],.113)
            M((x-.26,y-.013,z+.51),(6.122,y-.016,z+.51),.143,m['iron'],.133)
        M((x-.264,y,z+h1),(x-.075,y,z+h1),.504,m['stove'],.487)
        M((x-.086,y,z+h1),(x-.029,y,z+h1),.404,m['tin' if j in (0,2,5) else 'iron'],.384)
        M((x-.048,y,z+h1),(x+.015,y,z+h1),.212,m['primer'],sides=10)
        M((x-.233,y-.293,z+h1+.24),(x-.233,y+.293,z+h1+.24),.465,m['aged'],.059)
        if i==17:
            M((6.18,a,z+h0),(x-.111,a,z+h0),.28,m['rust'],.155)
        M((x-.175,a,z+h0),(x+.038,a,z+h0),.211,m['stove'],.401)
        for t in range(n):
            dz=.116*(t-(n-1)*.5)
            p=(x-.118,a-.176,z+h0+dz)
            q=(x-.155,y+.335,z+h1+dz)
            M((p[0],a,p[2]),p,.133,m['zinc'],sides=8)
            M((q[0],y+.207,q[2]),q,.131,m['dull'],sides=8)
            _hang(k,(p,q),(.044,.032,.038)[t],(.12,.17,.206)[t]+.022*(j%3),
                  m[('cable','iron','stove')[t]],301+3*j+t)
    b1.flush('Cable drops')


def racks(k,m):
    """Reels, small regulators and the safety fence at the pipe gallery.
    Two connected accumulators low behind the upper handrail."""
    b1=s._Steel(k,b.LUT)
    M=b1.member
    for j,(i,y0,h,d) in enumerate(((11,-1.481,1.09,.941),(14,4.531,.823,.76))):
        y,z=Y+y0,L[i]+h
        x=6.416
        # Two legs bed onto the beam. The reel turns at the foot of a riser.
        for side in (-1,1):
            yc=y+side*.261
            M((6.2,yc,L[i]-.22),(x,yc,L[i]-.22),.143,m['primer'],.19)
            M((x-.065,yc,L[i]-.22),(x-.065,yc,z+.229),.102,m['aged'],.116)
            M((x-.065,yc,z+.10),(x+.11,y,z),.108,m['rust'],.175)
        M((x-.08,y,z),(x+.473,y,z),.226,m['iron'],sides=10)
        M((x+.041,y,z),(x+.328,y,z),d*.864,m['cable'],sides=24)
        for t in range(4):
            xx=x+.081+.061*t
            M((xx-.019,y,z),(xx+.019,y,z),d*.924,m['iron'],sides=20)
        for xx in (x+.038,x+.342):
            M((xx-.021,y,z),(xx+.021,y,z),d,m['rust'],sides=24)
        M((x+.36,y,z),(x+.383,y,z),d*.805,m['primer'],sides=24)
        M((x+.38,y,z),(x+.399,y,z),d*.682,m['aged' if j else 'red'],sides=24)
        M((x+.399,y,z),(x+.491,y,z),.208,m['zinc'],sides=12)
        for t in range(3):
            q=tau*t/3+.33
            M((x+.41,y,z),(x+.39,y+.386*d*sin(q),z+.386*d*cos(q)),.053,m['primer'])
        # Connector with a short retained length looped over a separate hook.
        M((x-.068,y-.26,z+.188),(x+.14,y-.546,z+.382),.096,m['rust'])
        M((x+.102,y-.516,z+.366),(x+.214,y-.57,z+.41),.156,m['brass'],sides=8)
        p=(x+.166,y-.552,z+.392)
        q=(x+.166,y-.425*d,z-.106)
        path=[p,(p[0],p[1]-.119,p[2]-.104),
              (p[0],p[1]-.159,z+.03),(p[0],p[1]-.11,z-.37),
              (p[0],p[1]-.054,z-.609),(p[0],p[1]+.077,z-.685),
              (p[0],p[1]+.185,z-.628),(p[0],q[1],z-.486),q]
        k.tube('Reel leader',path,.049,m['cable'],b.LUT,res=0)
    z=L[16]
    x=5.676
    a=Y-2.08
    M((x,a-.40,z+.059),(x,a+1.115,z+.059),.714,m['primer'],.143)
    for y in (a-.359,a+1.073):
        M((x-.182,y,z+.092),(x-.182,y,z+1.798),.122,m['rust'])
        M((x+.207,y,z+.136),(x-.182,y,z+.788),.083,m['red'])
    for h in (.51,1.29,1.762):
        M((x-.242,a-.37,z+h),(x-.242,a+1.086,z+h),.143,m['iron'],.112)
    for j,y in enumerate((a,a+.67)):
        h=z+1.524+j*.149
        M((x,y,z+.134),(x,y,h),.478,m['stove' if j else 'iron'],sides=14)
        for v in (.492,1.238):
            M((x,y,z+v),(x,y,z+v+.088),.501,m['aged' if j else 'zinc'],sides=14)
        M((x,y,h),(x,y,h+.074),.372,m['iron'],sides=12)
        M((x,y,h+.068),(x,y,h+.271),.222,m['brass'],sides=10)
        M((x,y,h+.261),(x+.198,y,h+.261),.187,m['iron'],sides=10)
        M((x+.197,y,h+.261),(x+.239,y,h+.261),.144,m['wrap'],sides=12)
        M((x,y,h+.211),(x,y,z+2.172),.075,m['tin'],sides=8)
    M((x,a,z+2.164),(x,a+1.458,z+2.164),.078,m['tin'],sides=8)
    M((x,a+1.458,z+2.168),(x,a+1.458,z+.072),.079,m['stove'],sides=8)
    M((x,a+1.458,z+.121),(x,a+.96,z+.121),.101,m['stove'],sides=8)
    b1.flush('Hose racks')


def strapwork(k,m):
    """Small steel pieces should read first by their contact shadows.
    Each front splice joint has a second row of painted hex heads."""
    rng=random.Random(11493)
    b1=s._Steel(k,b.LUT)
    M=b1.member
    for i in range(8,19):
        h=L[i]
        for side in (-1,1):
            y=Y+C*side
            # End doubler enters a slightly wider column cap.
            for u,dz in ((-.08,.343),(.136,.434),(-.403,.68)):
                v=y+side*u
                z=L[i-1]+dz
                M((C+.321,v,z),(C+.387,v,z),.109,m['primer' if rng.random()<.92 else 'iron'],sides=6)
            if i>=17: # end triangular plate supporting the crane
                v=y-.52*side
                z=h-1.061
                M((C+.361,v,z),(C+.415,v,z),.118,m['primer'],sides=6)
        for y0 in (-.508,-.179,.179,.508):
            M((C+.177,Y+y0,h-.382),(C+.254,Y+y0,h-.382),.114,m['primer'],sides=6)
        # Staggered clips on the upright raceway. Some have a broad cover
        # or facing shield, interrupted by the instrument loops.
        if i>16:continue
        for j in range(2):
            z=h-rng.uniform(.75,1.49)-j*rng.uniform(1.29,1.77)
            y=Y+.747+.351*((i+j)%3)
            M((6.719,y,z-.056),(6.719,y,z+.056),.154,m['stove'],.306)
            M((6.811,y-.152,z),(6.811,y+.152,z),.078,m['tin' if j else 'iron'],.083)
        if i in (9,11,14,15,16):
            z=h-rng.uniform(1.27,2.09)
            # Slightly different dissimilar-metal covers on repaired lengths.
            a=Y+.75+.351*(i%3)
            M((6.786,a,z-.607),(6.786,a,z+.392),.113,m['stove' if i%2 else 'dull'],.326)
            for t in (-.598,.362):
                M((6.845,a-.175,z+t),(6.845,a+.175,z+t+.025),.086,m['iron'],.077)
    b1.flush('Splice lock plates')


def build(k,m):
    transfers(k,m)
    racks(k,m)
    strapwork(k,m)
