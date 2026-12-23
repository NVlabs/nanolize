"""Fixed services on the E face. Never parent to a moving truss.
Centres of the four outside pipes are those of shared.tower's expansion
loops. Dimensions along Z include the launcher's 2.80 m stand-off.
"""
from math import sin,cos,tau,pi
from mathutils import Vector
import random
import shared as s, base as b

SEED=132091
Y=b.TOWER_XY[1]
L=b.LEVELS
PIVOTS=b.ARM_PIVOTS
DOGLEGS=(1,2,4,5,6,7,8)
OUTER=(.196,.124,.164,.263)
BANDS=(48.4,56.4,63.9,65.83,73.6,79.5,85.3,92.4,99.1,104.3)
REPAIRS={1:.63,2:1.86,5:.86,8:1.423}
VALVES=((6,3),(9,1),(11,3),(14,0),(15,2))
FILM=(4,6,8,9,11,13,17)
BANKS=(7,10,11,14,16)
BOXES=((6,1.41),(8,.85),(11,1.23),(12,1.58),(14,.93),(16,1.29))


def horn(M,o,d,r,m):
    """Spool coupling on a pipe through o, diameter d, unit axis r."""
    p=Vector(o)
    n=Vector(r)
    def tube(lo,hi,w,t):
        M(p+n*lo,p+n*hi,w,m[t],sides=10)
    tube(-.104,.11,d+.028,'iron')
    tube(-.092,-.024,d+.127,'tin')
    tube(.021,.088,d+.126,'rust')
    tube(-.024,.022,d+.098,'cable')


def gallery(j):
    return 6.50+.151*(j%2),Y-4.62+.317*j,OUTER[j]


def loops(j):
    low=b.DECK_Z+31.1
    for t in range(4):
        high=low+15.7+2*j if t<3 else b.DECK_Z+103.7-.62*j
        yield low,high
        low=high+1.26


def pipe_x(j,z):
    x=gallery(j)[0]
    return x if any(a<=z<=c for a,c in loops(j)) else x+.72


def pipes(k,m):
    """Break uniform runs at guide shoes, butterfly spools and repaired wraps."""
    rack=s._Steel(k,b.LUT)
    M=rack.member
    x,y,diam=gallery(0)
    for i,z in enumerate(BANDS):
        if i in REPAIRS:
            a=z-REPAIRS[i]
            # Canvas jacket under a field lap. The fastening strips
            # darken at their bent ends. Two sleeves have new foil.
            M((x,y,a),(x,y,z+.048),.254,m['wrap'],sides=16)
            for t in (a+.033,z-.178):
                M((x,y,t),(x,y,t+.085),.275,m['iron'],sides=12)
                M((x+.125,y-.085,t+.036),(x+.159,y+.025,t+.045),.076,m['stove'])
            if i in (2,8):
                M((x,y,a+.241),(x,y,a+.793),.269,m['tin'],sides=12)
                M((x,y,a+.74),(x,y,a+.812),.287,m['rust'],sides=12)
            else:
                M((x,y,a+.21),(x,y,a+.302),.268,m['dull'],sides=12)
        M((x,y,z-.015),(x,y,z+.084),.254,m['zinc'],sides=16)
        M((x,y,z-.062),(x,y,z-.014),.245,m['iron'],sides=16)
    for j in range(4):
        x,y,d=gallery(j)
        for idx,(lo,hi) in enumerate(loops(j)):
            if hi-lo>.5:
                horn(M,(x,y,hi-.77-.44*(j%2)),d,(0,0,1),m)
            if idx!=3:
                for z,sign in ((hi,1),(hi+1.26,-1)):
                    for a in (x+.186,x+.554):
                        M((a-.052,y,z),(a+.05,y,z),d+.038,m['zinc'],sides=10)
                    M((x+.72,y,z-.035*sign),(x+.72,y,z+.142*sign),d+.039,m['stove'],sides=12)
        # Short patches of insulating tape and dull steel bands around nodes.
        for i in range(6,17):
            z=L[i]-1.145-.11*((i+j)%3)
            if not any(lo+.73<z<hi-.6 for lo,hi in loops(j)):continue
            if (i+j*3)%5==0 and j:
                M((x,y,z-.55),(x,y,z+.55),d+.033,m['tin'] if i%2 else m['aged'],sides=10)
                for v in (-.51,.49):
                    M((x,y,z+v),(x,y,z+v+.042),d+.066,m['iron'],sides=10)
            else:
                M((x,y,z-.067),(x,y,z+.093),d+.044,m['rust'] if i%3 else m['zinc'],sides=10)
        # Returns pass through expansion glands on the inboard side of the column.
        sz=b.DECK_Z+103.7-.62*j
        horn(M,(x-.57,y,sz),d,(1,0,0),m)
        M((x,y,sz-.179),(x,y,sz+.066),d+.064,m['tin'],sides=10)
    # Fittings socket onto the east gooseneck of the shared fixed arm ends.
    for i in DOGLEGS:
        x,y,z=PIVOTS[i-1]
        h=z+b.ARM_DZ[i-1]+2.38
        y0=y+1.47
        dia=(.31 if i in (1,4,5,6,7) else .136)*.91
        horn(M,(x,y0,h),dia,(0,1,0),m)
        M((x,y+.507,h-.861),(x,y+.507,h-.661),dia+.057,m['tin'],sides=12)
        M((x-.19,y0+.28,h-.42),(x+.27,y0+.28,h-.42),.127,m['primer'],.105)
        M((x+.213,y0+.28,h-.44),(x+.213,y0+.28,h-.984),.078,m['red'])
        M((x+.165,y0+.28,h-.395),(x+.165,y0+.28,h+.02),.067,m['zinc'])
        M((x+.165,y0+.28,h+.02),(x+.03,y0+.28,h+.02),.073,m['zinc'])
    rack.flush('Guide shoes and sleeves')


def valves(k,m):
    """Group shutoff controls and pressure pots where there is a working level."""
    rack=s._Steel(k,b.LUT)
    M=rack.member
    for i,j in VALVES:
        z=L[i]+1.37+(i%3)*.19
        _,y,d=gallery(j)
        x=pipe_x(j,z)
        M((x,y,z-.31),(x,y,z+.275),d+.14,m['iron'],sides=12)
        for t in (-.311,.256):
            M((x,y,z+t),(x,y,z+t+.067),d+.246,m['rust'],sides=12)
        M((x,y,z),(x+.428,y,z),d*.75,m['stove'],sides=10)
        M((x+.22,y,z),(x+.29,y,z),d+.076,m['tin'],sides=10)
        M((x+.39,y,z),(x+.688,y,z),.074,m['brass'],sides=10)
        for sign in (-1,1):
            M((x+.24,y+.121*sign,z),(x+.495,y+.082*sign,z),.055,m['aged'])
        M((x+.489,y-.13,z),(x+.489,y+.13,z),.092,m['red'])
        # A wheel on a cold line. The spokes cast shadows against the brass.
        x1=x+.61
        ma=m['primer'] if i%2 else m['rust']
        n=18
        ring=[(x1,y+.223*cos(tau*q/n),z+.223*sin(tau*q/n)) for q in range(n)]
        for q in range(n):
            M(ring[q],ring[(q+1)%n],.042,ma,sides=6)
            if q%6==0:
                M((x1-.041,y,z),ring[q],.041,ma)
        # Dial mounted above the gate arm on an impulse pipe.
        M((x+.19,y,z),(x+.19,y,z+.431),.048,m['brass'],sides=8)
        M((x+.097,y,z+.515),(x+.245,y,z+.515),.254,m['iron'],sides=12)
        M((x+.243,y,z+.515),(x+.251,y,z+.515),.202,m['tin'],sides=12)
    rack.flush('Feed valves')


def cradle(k,m):
    """Outboard fixed face of each kingpin. Flanged oil reservoirs, capped
    ends, upright jacks behind the swing axis and fixed landing stiffeners."""
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for i,(x,y,h) in enumerate(PIVOTS[:8]):
        z=h+b.ARM_DZ[i]
        for sign in (-1,1):
            t=z+sign*1.06
            # lateral stiffeners tying the kingpin seat to the deck overhang
            for u in (.77,1.33,1.92):
                M((x+.448,y+u,t-.187),(x+.448,y+u,t+.189),.081,m['rust'],.133)
            M((x+.463,y+.331,t+.145),(x+.463,y+2.69,t+.145),.078,m['aged'],.075)
            M((x+.413,y+.619,t-.169),(x+.413,y+2.53,t-.169),.109,m['primer'],.061)
            # Dress only the flat fixed caps away from the rotating flange.
            t1=t+sign*.177
            # Keep a running clearance round the 810 mm rotating spindle.
            # A beaded grease seal beds in the outer bearing race.
            k.tube('Grease seal',[(x+.438*cos(tau*a/32),y+.438*sin(tau*a/32),
                    t1+(.020 if sign<0 else .011)*sign) for a in range(32)],.018,m['iron'],b.LUT,cyclic=True,res=0)
            for j in range(4):
                a=tau*(j-.92)/8
                u=x+cos(a)*.492
                v=y+sin(a)*.492
                M((u,v,t1),(u,v,t1+sign*.063),.088,m['primer'],sides=6)
        # An accumulator sits on the outside of the footway, within the
        # stationary zone north of the swing bearing.
        px,py=x+1.08,y+1.55
        if i in (3,4,6,7):
            M((x+.778,py,z-.843),(px+.21,py,z-.843),.562,m['red'],.132)
            M((px,py,z-.827),(px,py,z+.394),.343,m['stove'],sides=12)
            for t in (-.65,.245):
                M((px,py,z+t),(px,py,z+t+.088),.386,m['tin'],sides=10)
                M((px,py,z+t+.031),(x+.813,py,z+t+.031),.075,m['red'])
            M((px,py,z+.393),(px,py,z+.51),.219,m['iron'],sides=12)
            M((px,py,z+.492),(px,py+.591,z+.492),.085,m['brass'],sides=8)
            M((px,py+.591,z+.492),(px,py+.591,z-.795),.084,m['iron'],sides=8)
            M((px,py+.591,z-.795),(x+.551,py+.591,z-.795),.091,m['iron'],sides=8)
    batch.flush('Fixed bearing caps')


def housings(k,m):
    """Dark instrument backs and ventilated motor cases. Equipment is sized
    for its landing rather than repeated on every floor."""
    r=random.Random(SEED)
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for i in BANKS:
        h=L[i]
        cy=Y+(2.9 if i%2 else 1.47)
        M((5.27,cy-.794,h+1.842),(5.27,cy+.83,h+1.842),.131,m['iron'],.949)
        for j in range(3):
            y=cy-.534+.527*j
            M((5.335,y-.192,h+1.917),(5.335,y+.188,h+1.917),.046,m['cable'],.47)
            M((5.349,y-.214,h+2.178),(5.349,y+.21,h+2.178),.226,m['zinc'],.055)
            M((5.349,y+.123,h+1.511),(5.349,y+.123,h+1.619),.123,m['tin'],sides=8)
        # Enclosure edge trims, one section of unpainted top channel.
        for dy in (-1.11,1.11):
            M((5.253,cy+dy,h+.029),(5.253,cy+dy,h+2.45),.055,m['zinc'],.098)
        M((5.24,cy-1.20,h+2.464),(5.24,cy+1.20,h+2.464),.32,m['aged'],.106)
        if i!=16:
            for j in range(2 if i%2 else 1):
                y=cy+.88-j*.281
                M((4.91,y,h+2.38),(4.91,y,h+2.81),.18,m['iron'],sides=8)
                M((4.91,y,h+2.81),(4.91,y+.2,h+3.02),.18,m['iron'],sides=8)
                M((4.91,y+.2,h+3.02),(4.91,cy+1.34,h+3.02),.17,m['stove'],sides=8)
                M((4.91,cy+1.34,h+3.02),(4.91,cy+1.34,h+.19),.17,m['stove'],sides=8)
                M((4.91,cy+1.34,h+.19),(4.91,cy+1.13,h+.19),.17,m['stove'],sides=8)
    # Service takeoffs on the outer tray. Vary vertical position with conduit load.
    for j,(i,dy) in enumerate(BOXES):
        cy=Y+dy
        h=L[i]+r.uniform(1.42,2.38)
        width=r.uniform(.59,.93)
        height=r.uniform(.74,1.19)
        if i==16:
            # The main chase stops at 340 ft. A local upstand carries the top
            # junction box back to the instrument bank, off the shared rail.
            for yy in (Y+.768,Y+1.465):
                M((6.573,yy,L[i]-.18),(6.573,yy,h+.55),.176,m['rust'],.13)
                M((6.573,yy,h+.48),(5.133,yy,h+.48),.119,m['stove'],.125)
                M((6.573,yy,h+.21),(6.146,yy,L[i]+.93),.096,m['red'])
                M((6.574,yy,h-.286),(6.742,yy,h-.286),.158,m['rust'],.201)
            M((6.62,Y+.721,h-.49),(6.62,Y+1.712,h-.49),.138,m['iron'],.171)
        for t in (-.315,.315):
            M((6.711,cy-.48,h+height*t),(6.711,cy+.48,h+height*t),.15,m['rust'],.118)
        M((6.872,cy-.5*width,h),(6.872,cy+.5*width,h),.245,m['iron'],height)
        M((7.,cy-.46*width,h),(7.,cy+.46*width,h),.056,m['stove'] if j%2 else m['aged'],height-.053)
        M((6.929,cy-.55*width,h+height*.513),(6.929,cy+.55*width,h+height*.513),.424,m['tin'],.069)
        M((7.053,cy-.32*width,h-.111),(7.053,cy-.32*width,h+.157),.058,m['zinc'],.078)
        # Doors have either louvres, hinge cleats or the older round
        # inspection cover. Keep a drip edge away from the cable loops.
        if i in (8,12,16):
            for q in range(3+(i==12)):
                z=h-.233+.105*q
                M((7.051,cy-.169,z),(7.051,cy+.236,z),.073,m['iron'],.058)
                M((7.049,cy-.183,z+.031),(7.049,cy+.245,z+.031),.125,m['dull'],.023)
        elif i in (11,14):
            M((7.025,cy+.083,h+.13),(7.095,cy+.083,h+.13),.277,m['iron'],sides=10)
            M((7.091,cy+.083,h+.13),(7.115,cy+.083,h+.13),.198,m['dull'],sides=10)
            for dz in (-.31,.27):
                M((7.031,cy+.45*width,h+dz),(7.031,cy+.45*width,h+dz+.134),.084,m['dull'])
        for n in range(3 if j%3==0 else 2):
            y=cy-.22+n*.187
            b0=h-height/2
            M((6.914,y,b0+.005),(6.914,y,b0-.108),.132,m['zinc'],sides=8)
            # Cold-set loop returns to the cable tray. Sag varies by line.
            # The free loops land on a particular conductor of the nine-way
            # chase, even on the return above the last run.
            y_end=Y+.748+(.351*(2-n) if j%2 else .351*n)
            x_end=6.589 if i==16 else 6.710
            sag=.43+.121*n+r.uniform(-.08,.08)
            pts=[]
            for t in range(11):
                u=pi*t/10
                pts.append((6.914+(x_end-6.914)*(t/10)**1.8,y+.5*(y_end-y)*(1-cos(u)),
                            b0-.081-.22*t/10-sag*sin(u)))
            if i==16:
                pts.append((x_end,y_end,L[i]+.468))
                pts.append((x_end,y_end,L[i]-.182))
            for a,c in zip(pts,pts[1:]):M(a,c,.068 if n==1 else .059,m['cable'],sides=6)
    batch.flush('Instruments')


def cameras(k,m):
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for j,i in enumerate(FILM):
        h=L[i]
        x=7.48
        a=Vector((x,Y-5.68,h+1.32))
        c=Vector((x-.22,Y-6.35,h+1.23))
        u=(c-a).normalized()
        d=u.cross(Vector((0,0,1))).normalized()
        # The shared shroud points south. A dark inspection cover on its east side.
        g=Vector((0,0,.175))
        M(a-.071*u+g,c+.102*u+g,.451,m['wrap'] if j%4 else m['tin'],.041)
        M(a.lerp(c,.19)-.186*d,a.lerp(c,.84)-.186*d,.044,m['stove'],.216)
        M((x-.24,Y-5.94,h+1.013),(x+.235,Y-5.94,h+1.013),.199,m['iron'],sides=10)
        M((x+.219,Y-5.94,h+1.013),(x+.245,Y-5.94,h+1.013),.137,m['tin'],sides=8)
        for sign in (-1,1):
            M((x+sign*.194,Y-5.94,h+.948),(x+sign*.194,Y-5.94,h+1.31),.074,m['aged'],.138)
        # Pigtail to the service pedestal.
        pts=[a+Vector((.028,0,-.07)),(x+.056,Y-5.49,h+1.239),
             (x+.088,Y-5.443,h+1.132),(x+.105,Y-5.448,h+.862),
             (x+.09,Y-5.555,h+.712),(x,Y-5.872,h+.634)]
        for p,q in zip(pts,pts[1:]):M(p,q,.063,m['cable'],sides=6)
    batch.flush('Survey cameras')


def branch(k,m):
    """High-level water service headers from the east group. Quarter round
    bends leave clearance round the floor edge. Blanks on the flush ports.
    """
    batch=s._Steel(k,b.LUT)
    M=batch.member
    for n,(i,j) in enumerate(((7,3),(9,2),(11,3),(14,1),(16,0))):
        z=L[i]+(3.12,2.62,2.17,2.52,-1.382)[n]
        y0=gallery(j)[1]
        u=pipe_x(j,z)
        x=max(6.99,u+.312)
        yt=Y-(2.043 if n%2 else 1.158)
        w=(.142,.122,.201,.148,.168)[n]
        r=.302
        # Joggle at the main and a horizontal run into the valve box.
        sign=-1 if n in (1,4) else 1
        z1=z+sign*(.67+r*.35*n)
        y1=yt-.552
        def pt(y,h):return x,y,h
        pts=[(u,y0,z),pt(y0,z),pt(y1-r,z)]
        for t in range(1,7):
            a=pi*t/12
            pts.append(pt(y1-r+r*sin(a),z+sign*r*(1-cos(a))))
        for t in range(7):
            a=pi*t/12
            pts.append(pt(y1+r*(1-cos(a)),z1-sign*r*(1-sin(a))))
        pts.extend([pt(yt,z1),(5.36,yt,z1)])
        mat=m[('tin','iron','wrap','tin','stove')[n]]
        # Continuous round tube: the same cross section through the elbows.
        # Far shot pixel size is 4-5 cm.
        k.tube('Water service branch',pts,w/2,mat,b.LUT,res=1)
        for a,b1 in ((y0+.085,y0+.202),(y1-.55,y1-.471)):
            M(pt(a,z),pt(b1,z),w+.082,m['rust'],sides=10)
        # Gland box inboard of the diagonal.
        M((5.359,yt-.308,z1),(5.359,yt+.268,z1),.38,m['iron'],.790)
        M((5.359,yt,z1-.42),(5.359,yt,z1-.151),.393,m['stove'],sides=12)
        M((5.36,yt,z1-.427),(5.36,yt,z1-.487),.489,m['primer'],sides=12)
        M((5.36,yt,z1-.47),(5.36,yt,L[i]-.042 if n<4 else L[i]-.253),.13,m['iron'],sides=8)
        # Braced guide to current platform. This comes out of the edge beam.
        seat=L[i]-.415
        y2=(y0+y1)*.5
        h1=z-sign*.143
        M((x,y2-.075,z),(x,y2+.075,z),w+.063,m['tin'],sides=10)
        M((6.12,y2,seat),(x+.14,y2,seat),.171,m['rust'],.146)
        M((x+.083,y2,seat),(x+.083,y2,h1),.081,m['aged'],.133)
        M((x+.128,y2,h1),(x-.223,y2,h1),.145,m['rust'],.095)
        M((x+.061,y2,seat+.116*sign),(6.14,y2,seat-.323*sign),.093,m['red'])
        # A small second line splits off the tap past the clamps.
        if n in (1,2,4):
            tap=Vector((u,y0,z-.34))
            k.tube('Underfeed',[tap,(x-.1,y0,z-.34),(x-.061,y0+.124,z-.38),
                   (x-.067,yt-.458,z-.38),(x-.115,yt-.266,z-.395),
                   (x-.351,yt-.217,z-.413),(5.368,yt-.217,z-.435),
                   (5.368,yt-.217,z1-.018)],.037,m['iron'],b.LUT,res=0)
    batch.flush('Manifold')
def build(k,m):
    pipes(k,m)
    valves(k,m)
    cradle(k,m)
    housings(k,m)
    cameras(k,m)
    branch(k,m)
