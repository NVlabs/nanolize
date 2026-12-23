"""Positive and negative scan-converter pictures for region_scopes.

These engineering pages are reconstructions for the gallery view.
The only figures plotted/tabulated are the lead's approximate descent history
and quantities derived from it. T+ is a *sample tag* in seconds since PDI.
No extra mission clocks. Image coordinates here run from the upper left.
"""
from math import atan2, degrees, sqrt, floor
from functools import lru_cache
import random
import numpy as np
import base

W, H = 256, 192                 # logical character generator raster
SEED = 363180
# Preserve the brightest part of the phosphor in an 8-bit linear atlas.
# The shader restores this headroom ahead of the emission strength socket.
FIELD_RANGE = 1.56
# Five by seven character generator. Five low bits, top row first.
FONT = {
    ' ': (0,0,0,0,0,0,0), '.': (0,0,0,0,0,6,6),
    '+': (0,4,4,31,4,4,0), '-': (0,0,0,31,0,0,0),
    '/': (1,1,2,4,8,16,16), '=': (0,31,0,0,31,0,0),
    '0': (14,17,19,21,25,17,14), '1': (4,12,4,4,4,4,14),
    '2': (14,17,1,2,4,8,31), '3': (30,1,1,14,1,1,30),
    '4': (2,6,10,18,31,2,2), '5': (31,16,16,30,1,1,30),
    '6': (6,8,16,30,17,17,14), '7': (31,1,2,4,8,8,8),
    '8': (14,17,17,14,17,17,14), '9': (14,17,17,15,1,2,12),
    'A': (14,17,17,17,31,17,17), 'B': (30,17,17,30,17,17,30),
    'C': (14,17,16,16,16,17,14), 'D': (28,18,17,17,17,18,28),
    'E': (31,16,16,30,16,16,31), 'F': (31,16,16,30,16,16,16),
    'G': (14,17,16,23,17,17,15), 'H': (17,17,17,31,17,17,17),
    'I': (14,4,4,4,4,4,14), 'J': (7,2,2,2,2,18,12),
    'K': (17,18,20,24,20,18,17), 'L': (16,16,16,16,16,16,31),
    'M': (17,27,21,21,17,17,17), 'N': (17,25,25,21,19,19,17),
    'O': (14,17,17,17,17,17,14), 'P': (30,17,17,30,16,16,16),
    'Q': (14,17,17,17,21,18,13), 'R': (30,17,17,30,20,18,17),
    'S': (15,16,16,14,1,1,30), 'T': (31,4,4,4,4,4,4),
    'U': (17,17,17,17,17,17,14), 'V': (17,17,17,17,17,10,4),
    'W': (17,17,17,17,21,21,10), 'X': (17,17,10,4,10,17,17),
    'Y': (17,17,10,4,4,4,4), 'Z': (31,1,2,4,8,16,31)
}
GLYPH = {c: (np.array(g)[:,None] & (16,8,4,2,1,0))!=0 for c,g in FONT.items()}


@lru_cache(maxsize=1024)
def sample(t):
    """Height, sink, speed, horizontal component and flight-path angle."""
    h,d,v = base.telemetry(base.at_second(t-base.PDI_BACK))
    vh = sqrt(max(0.,v*v-d*d))
    return h,d,v,vh,-degrees(atan2(d,vh))


class Plate:
    def __init__(self,t,renew):
        self.a = np.zeros((H,W),np.float32)
        self.inverse = []
        self.t = t
        self.new = renew

    def text(self,x,y,s,weight=1.,mag=1):
        row = np.hstack([GLYPH[c] for c in s])
        if mag>1:
            row = row.repeat(mag,axis=0).repeat(mag,axis=1)
        sy,sx = row.shape
        self.a[y:y+sy,x:x+sx][row] = weight

    def line(self,x0,y0,x1,y1,weight=.66):
        x0,y0,x1,y1 = (int(round(i)) for i in (x0,y0,x1,y1))
        if x0==x1:
            self.a[min(y0,y1):max(y0,y1)+1,x0] = weight
        elif y0==y1:
            self.a[y0,min(x0,x1):max(x0,x1)+1] = weight
        else:
            n = max(abs(x1-x0),abs(y1-y0))+1
            self.a[np.rint(np.linspace(y0,y1,n)).astype(int),
                   np.rint(np.linspace(x0,x1,n)).astype(int)] = weight

    def reverse(self,x,y,w,h,depth=.86):
        """Reverse video on an individual plot or a few rows of figures."""
        self.inverse.append((x,y,w,h,depth))

    def plot(self,x,y,w,h,kind):
        """Plot only received history. The last part of the grid stays empty."""
        # Reduce divisions on the small inset scales. Closely spaced
        # rules otherwise fill in solid on the reflected-light negative.
        nx = 4 if w<90 else (6 if w<140 else 8)
        ny = 3 if h<72 else 6
        for i in range(nx+1):
            self.line(x+i*w/nx,y,x+i*w/nx,y+h,.24 if i%(nx//2) else .53)
        for i in range(ny+1):
            self.line(x,y+i*h/ny,x+w,y+i*h/ny,.26 if i%3 else .53)
        old = None
        for t in list(range(2,self.t,8))+[self.t]:
            height,sink,speed,vh,gamma = sample(t)
            if kind=='LP0317':
                u,v = (2+.1*sink)/30.,(60000-height)/55000
            elif kind=='0047':
                u,v = (speed-1500)/4500,(9-gamma)/18.
            elif kind=='DESCENT':
                # Detail scale of the received altitude, 52 to 22 kft.
                u,v = t/420,(52000-height)/30000
            elif kind=='H':
                u,v = t/480,(55000-height)/55000
            elif kind=='V':
                u,v = t/480,(6000-speed)/6000
            else:
                u,v = t/480,sink/160
            pt = (round(x+w*u),round(y+h*v))
            if old:
                self.line(*old,*pt,1.)
                self.line(old[0],old[1]+1,pt[0],pt[1]+1,1.)
                self.line(old[0],old[1]-1,pt[0],pt[1]-1,.98)
                if w>115:
                    for dy in (-2,2):
                        self.line(old[0],old[1]+dy,pt[0],pt[1]+dy,.92)
                if kind=='LP0317':
                    # Darker return where the height trace bends sharply
                    # and would otherwise collapse to a hairline from the gallery.
                    for dx in (-2,-1,1,2):
                        self.line(old[0]+dx,old[1],pt[0]+dx,pt[1],.91)
            old = pt
        a,b = old
        r = 10 if w>115 else 6
        width = 2 if w>115 else 1
        for j in range(-width,width+1):
            self.line(a-r,b+j,a+r,b+j,1.)
            self.line(a+j,b-r,a+j,b+r,1.)

    def history(self):
        self.text(23,14,'LM   DESCENT    P63      TRACKING')
        self.text(19,31,' T+     H FT    HDOT    V       GAM')
        self.line(18,41,237,41)
        rows = 6 if self.new else 12
        for j in range(rows):
            t = self.t - (rows-1-j)*8
            h,d,v,_,g = sample(t)
            self.text(21,45+j*11,'%3d   %6d   %6.1f  %6.1f  %5.2f' %
                      (t,round(h),-d,v,g))
        if self.new:
            # The history shortens to leave room for two bold readouts.
            self.line(18,112,237,112,.72)
            self.text(28,119,'H  FT')
            self.text(27,134,'%5d'%round(h),mag=4)
            self.text(163,119,'V  FT/S')
            self.text(162,137,'%4d'%round(v),mag=3)
            self.line(18,170,237,170,.72)
            self.reverse(19,116,132,52,.81)

    def height(self):
        self.text(22,15,'LP0317')
        self.text(87,15,'LM  P63        H / V')
        self.plot(18,35,143,123,'LP0317')
        self.text(22,166,'H / HDOT')
        if self.new:
            self.text(174,35,'GAMMA DEG')
            for j in range(3):
                g = sample(self.t-(2-j)*4)[4]
                self.text(182,49+j*11,'%6.2f'%g)
            self.text(176,94,'V   FT/S')
            self.plot(172,109,58,51,'V')
            self.reverse(165,86,72,81,1.)
        else:
            for j in range(6):
                h,d,v,_,g = sample(self.t-(5-j)*12)
                self.text(177,34+j*23,'%5d'%round(h))
                self.text(189,44+j*23,'%6.1f'%v)

    def velocity(self):
        self.text(24,15,'0047      GAMMA / V        P63')
        self.plot(24,31,207,79,'0047')
        if self.new:
            h,d,v,_,g = sample(self.t)
            self.text(24,124,'GAMMA     DEG        V       FPS')
            self.text(26,149,'%5.2f    %6.1f'%(g,v),mag=2)
        else:
            self.text(24,120,'T+      GAM      V FPS      HDOT')
            for j in range(3):
                t = self.t-(2-j)*5
                h,d,v,_,g = sample(t)
                self.text(24,136+13*j,'%3d   %6.2f    %6.1f    %6.1f'%(t,g,v,-d))

    def strip(self):
        self.text(35,14,'LM   H   FT            T+ SEC')
        self.plot(30,28,195,52,'H')
        self.text(35,96,'LM   V   FT/S')
        self.plot(30,110,195,52,'V')
        if self.new:
            self.a[92:174,17:231] = 0.
            self.text(35,96,'LM   HDOT   FT/S')
            self.plot(30,110,113,52,'HDOT')
            self.text(158,117,'HDOT   FPS')
            self.text(157,135,'%6.1f'%-sample(self.t)[1],mag=2)

    def split(self):
        """Time and value columns in threes with the last sample enlarged."""
        for j,name in enumerate(('H  FT','V   FT/S')):
            x = 20+116*j
            self.text(x,16,'T+     '+name)
            self.line(x,28,x+88,28)
            for k in range(9):
                t = self.t-(8-k)*5
                h,d,v,_,g = sample(t)
                y = 34+12*k+5*(k//3)
                self.text(x,y,('%d   %6.0f'%(t,h) if not j
                          else '%d   %6.1f'%(t,v)))
            self.line(x,151,x+88,151)
            self.text(x+9,157,('%5d'%round(h) if not j else '%6.1f'%v),mag=2)
        if self.new:
            self.a[106:177,131:240] = 0.
            self.text(138,112,'HDOT   FT/S')
            self.text(138,130,'%6.1f'%-sample(self.t-1)[1],mag=2)
            self.text(138,155,'%6.1f'%-sample(self.t)[1],mag=2)
            self.reverse(133,123,83,51,.83)

    def reduction(self):
        self.text(22,15,'LM  P63       DESCENT   DATA')
        self.line(18,28,234,28)
        for j,(heading,k) in enumerate((('H FT',0),('V FPS',2),('VH FPS',3))):
            x = 22+72*j
            self.text(x,34,heading)
            rows = 3 if self.new else 7
            for n in range(rows):
                val = sample(self.t-(rows-1-n)*6)[k]
                self.text(x,51+10*n,('%6d'%round(val) if k==0 else '%6.1f'%val))
        if self.new:
            self.text(24,86,'H  FT')
            self.plot(26,98,125,67,'DESCENT')
            self.reverse(19,82,140,90,.98)
            h,d,v,_,g = sample(self.t)
            self.text(169,89,'HDOT  FT/S')
            self.text(168,106,'%6.1f'%-d,mag=2)
            self.text(169,137,'V     FT/S')
            self.text(168,151,'%6.1f'%v,mag=2)
        else:
            self.line(18,125,234,125)
            self.reverse(17,30,210,16,.79)
            for j in range(3):
                t = self.t-(2-j)*2
                h,d,v,_,g = sample(t)
                self.text(22,134+j*12,'%d   %6.0f    %6.1f    %6.1f'%(t,h,v,-d))

    def vector(self):
        self.text(65,15,'POWERED DESCENT')
        h,d,v,vh,g = sample(self.t)
        for j,(title,value) in enumerate((('H    FT',h),('HDOT FPS',-d),
                                          ('V   FPS',v),('VH   FPS',vh))):
            self.text(21,38+24*j,title)
            self.text(97,36+24*j,'%8.1f'%value,mag=2)
        self.line(20,134,232,134,.6)
        if self.new:
            self.reverse(90,78,109,48,.84)
        self.text(21,143,'GAMMA     DEG         %6.2f'%g)
        self.text(21,162,'P63           LM          T+ %3d'%self.t)

    def compare(self):
        self.text(22,14,'LM   TELEMETRY        P63')
        self.text(20,30,'T+    HDOT FPS')
        rows = 6 if self.new else 12
        for k in range(rows):
            t = self.t-(rows-1-k)*4
            self.text(20,46+k*11,'%d   %7.2f'%(t,-sample(t)[1]))
        if self.new:
            self.line(20,114,109,114)
            self.text(21,123,'HDOT   FT/S')
            self.text(20,141,'%6.1f'%-sample(self.t)[1],mag=2)
            self.reverse(17,117,90,47,.72)
        self.plot(120,32,110,60,'HDOT')
        self.plot(120,107,110,60,'V')

    def braking(self):
        """One large persistent trace, with the last measurement called out."""
        h,d,v,vh,g = sample(self.t)
        self.text(20,16,'LM   POWERED DESCENT      T+ %3d'%self.t)
        self.plot(24,36,206,103,'DESCENT')
        self.text(24,150,'H   FT')
        self.text(151,150,'HDOT   FPS')
        self.text(30,163,'%5d'%round(h),mag=2)
        self.text(149,163,'%6.1f'%-d,mag=2)
        self.reverse(18,146,90,34,.80)

    def sequence(self):
        """A pair of successive narrow print columns beside large spot values."""
        self.text(22,16,'T+    H FT    V FPS')
        for j in range(13):
            t = self.t - 4*(12-j)
            h,d,v,vh,g = sample(t)
            self.text(22,35+j*11,'%3d  %6d  %6.1f'%(t,round(h),v))
        self.line(143,20,143,172)
        self.text(161,21,'LM   P63',mag=1)
        for j,(head,var) in enumerate((('H FT','%5d'%round(h)),
                                        ('HDOT FPS','%6.1f'%-d),
                                        ('V FPS','%6.1f'%v))):
            self.text(161,44+j*46,head)
            self.text(156,57+j*46,var,mag=2)
        self.reverse(152,85,82,39,.77)

    def increments(self):
        """Rate and velocity change, signed relative to an earlier sample."""
        self.text(23,16,'LM    CHANGE FROM T+ %3d'%(self.t-36))
        self.text(23,36,'T+     H FT     V FPS    HDOT FPS')
        self.line(22,48,232,48)
        h0,d0,v0,_,_ = sample(self.t-36)
        for j in range(6):
            t = self.t - (5-j)*6
            h,d,v,_,_ = sample(t)
            self.text(23,55+j*12,'%3d  %+6d   %+6.1f    %+6.1f' %
                      (t,round(h-h0),v-v0,d0-d))
        self.text(25,137,'H FT     T+ %3d'%self.t)
        self.text(143,137,'V FPS')
        self.text(29,153,'%5d'%round(h),mag=3)
        self.text(142,153,'%4d'%round(v),mag=3)
        self.reverse(18,130,215,48,.86)

    def descent_rate(self):
        self.text(21,16,'LM  P63     DESCENT RATE     FPS')
        self.text(21,35,'T+    HDOT')
        for j in range(10):
            t = self.t - (9-j)*3
            self.text(21,51+j*13,'%3d   %6.1f'%(t,-sample(t)[1]))
        self.plot(105,38,122,90,'HDOT')
        self.text(110,139,'HDOT   FT/S')
        self.text(111,152,'%6.1f'%-sample(self.t)[1],mag=3)

    def readback(self):
        """CAPCOM. Keep the altitude register to the left of the chart,
        where it can be seen between the seated head and the standing arm.
        """
        self.text(22,15,'LM  P63          LP0317   H / HDOT')
        self.plot(117,33,115,119,'LP0317')
        self.text(121,165,'T+  %3d  SEC'%self.t)
        if self.new:
            h,d,v,vh,g = sample(self.t)
            self.text(27,38,'H   FT')
            self.text(27,53,'%5d'%round(h),mag=2)
            self.text(26,79,'HDOT   FT/S')
            self.text(25,95,'%6.1f'%-d,mag=2)
            self.reverse(18,29,86,89,.99)
            self.text(26,132,'V      FT/S')
            self.text(24,150,'%6.1f'%v,mag=2)
        else:
            self.text(21,33,'T+     H FT')
            self.line(20,45,95,45)
            for j in range(9):
                t = self.t-(8-j)*6
                self.text(21,54+j*13,'%3d   %5d'%(t,round(sample(t)[0])))

    def draw(self,page):
        (self.history,self.height,self.strip,self.split,self.reduction,
         self.vector,self.velocity,self.compare,self.braking,self.sequence,
         self.increments,self.descent_rate,self.readback)[page]()
        return self.a


def soften(a):
    """Beam and spot shape. The line scan softens horizontally first."""
    h = .44*a+.28*(np.roll(a,1,1)+np.roll(a,-1,1))
    return .66*h+.17*(np.roll(h,1,0)+np.roll(h,-1,0))


def picture(serial,page,frame,renew,optics):
    # In S3 the preceding fields are still on the monitors. Live logs
    # shown here do not extrapolate to a later stage of the descent.
    sid = base.shot_id()
    gate = base.seconds(1,'S1') if sid=='S1' else base.seconds(1,'S2')
    if renew and frame:
        gate = base.seconds(frame-.5,'S2')
    t = floor(base.PDI_BACK+gate)
    plate = Plate(t,renew)
    ink = plate.draw(page)
    # A little widening of the thin mask strokes on the older sets.
    ink = np.maximum(ink, (.67+.085*(serial%4))*np.roll(ink,1,axis=1))
    # Preserve the weight of plotted strokes under the camera's point
    # spread. A trace projects to just under one pixel at the trench.
    ink = np.maximum(ink,.67*np.roll(ink,1,axis=0))
    # Reverse the signal after thickening the strokes. Reversing first
    # lets the dark surround swallow the light characters at long range.
    for x,y,w,h,depth in plate.inverse:
        cell = ink[y:y+h,x:x+w]
        maximum = 1. if optics.negative else .505
        if depth>=.98:
            # Preserve the light trace above the intermediate grid.
            signal = np.minimum(1.,1.25*cell)**1.8
        else:
            signal = np.minimum(1.,1.57*cell)
        cell[:] = maximum*depth*(1.-signal)
    ink = soften(ink)
    return optics.expose(ink)


class Optics:
    """Sample a bent raster behind glass. Dimming follows the optical axis."""
    def __init__(self,serial,weak,shifted,negative):
        r = random.Random(SEED+serial)
        self.negative = negative
        v,u = np.mgrid[0:H,0:W].astype(np.float32)
        x,y = (u+.5)/W*2-1,(v+.5)/H*2-1
        x += r.uniform(-.014,.014)
        y += r.uniform(-.016,.016)
        if shifted:
            x += .079 if serial%2 else -.067
            y -= .057
        # Deflection size and linearity differed between sets.
        k = r.uniform(.035,.088)
        xp = x*(r.uniform(.951,1.049)+k*y*y+.014*x*x)
        yp = y*(r.uniform(.963,1.035)+1.35*k*x*x+.016*y*y)
        xp += r.uniform(-.015,.015)*y
        yp += r.uniform(-.022,.022)*x
        s = np.clip((xp+1)*W*.5-.5,0,W-1.0001)
        t = np.clip((yp+1)*H*.5-.5,0,H-1.0001)
        self.a,self.b = s.astype(np.int32),t.astype(np.int32)
        self.fx,self.fy = s-self.a,t-self.b
        # The scanned picture has a soft edge and a scatter halo on
        # the unscanned phosphor just outside the useful picture.
        edge = np.maximum(abs(xp),abs(yp))
        blank = r.uniform(.850,.948)
        aperture = .019+.81*np.clip((blank+.029-edge)*16,0.,1.)
        aperture += .171*np.clip((blank+.147-edge)*5.0,0.,1.)
        # A new bright tube has a broad, almost flat field. Older tubes
        # lose brightness and colour on the sides before the mask.
        age = self.age = r.random()
        # The phosphor peaks slightly off-axis. A curved filter attenuates
        # the periphery more than the centre, even before scan blanking.
        u0, v0 = r.uniform(-.17,.14), r.uniform(-.18,.22)
        r2 = (x-u0)**2 + (y-v0)**2
        shade = 1.22*np.exp(-(.142+.42*age)*r2-(.10+.24*age)*r2*r2)
        shade *= 1.-(.115+.12*age)*(x*x*x*x+y*y*y*y)
        # The rear bank is held low while the talking positions run hot.
        if serial>=41:
            shade *= r.uniform(.61,.96)
            if serial in (41,45,48):
                shade *= .76   # dim return on the left of these three pairs
        elif serial in (9,14,15,16,17,18,36):
            shade *= 1.22 if serial in (9,16,18,36) else 1.12
        if weak:
            corner = np.maximum(0.,(x if serial%2 else -x)+(.9*y if serial%3 else -.9*y))
            shade *= np.clip(1.-.442*corner**2,.064,1.)
        # The electron spot and the broad interference bands from the
        # photographed line raster. Keep the latter weak at this distance.
        scan = 1.+.036*np.cos(2*np.pi*(t*.456+r.random()))
        scan += r.uniform(.024,.079)*np.sin(2*np.pi*(t*r.uniform(.050,.074)+r.random()))
        self.field = np.maximum(.045,shade)*aperture*scan

    def expose(self,ink):
        a,b,fx,fy = self.a,self.b,self.fx,self.fy
        q = (1-fy)*((1-fx)*ink[b,a]+fx*ink[b,a+1])
        q += fy*((1-fx)*ink[b+1,a]+fx*ink[b+1,a+1])
        if self.negative:
            q = .133+1.26*q
        else:
            q = 1.-.995*np.clip(1.98*q,0.,1.)
        # Veiling light in the faceplate sits beyond the focused spot.
        # Keep it in the glass, with a wider footprint on older tubes.
        direct = self.field*q
        haze = direct
        for axis in (0,1):
            for radius in (1,3,6):
                haze = .5*haze+.25*(np.roll(haze,radius,axis)+np.roll(haze,-radius,axis))
        amount = .055+.098*self.age
        return np.clip(((1.-amount)*direct+amount*haze)/FIELD_RANGE,0.,1.)


def channels(i,page,frame,weak,shifted,negative):
    """Pack old and new fields and the spatially local retrace attenuation."""
    o = Optics(i,weak,shifted,negative)
    old = picture(i,page,frame,False,o)
    new = picture(i,page,frame,True,o) if frame else old
    v,u = np.mgrid[0:H,0:W].astype(np.float32)
    # Attenuate the block being rewritten. Upper fields on that same
    # station remain visible. No bars, full blackouts or blinking lamps.
    if page==12:
        load = (113.-u)*.041
    elif page==1:
        load = (u-142.)*.038
    elif page==0:
        load = (v-92.)*.033
    elif page==4:
        load = (v-66.)*.048
    elif page==3:
        load = np.minimum((v-90.)*.044,(u-113.)*.041)
    elif page==7:
        load = np.minimum((135.-u)*.027,(v-84.)*.035)
    else:
        load = (v-69.)*.031
    loading = .991 - .635*np.clip(load,0.,1.)
    return np.stack((old,new,loading),axis=-1)[::-1]

def contact_film(serial):
    """Patchy deposits on the outside of the face glass, in UV order.

    A rubbed arc, prints on one side by the controls, and a little dust
    that the wipe missed at the edge. Scales are in millimetres.
    """
    r = random.Random(SEED+serial*29)
    v,u = np.mgrid[0:H,0:W].astype(np.float32)
    x = (u/W-.5)*base.CRT_W*1000
    z = (v/H-.5)*base.CRT_H*1000
    lip = np.maximum(abs(x)/142,abs(z)/107)
    dust = .42*np.clip((lip-.684)/.27,0.,1.)**2
    curve = np.hypot(x-r.uniform(-86,76),z-r.uniform(-368,-235))
    q = curve-r.uniform(235,325)
    dust += .095*np.exp(-(q/30)**2)*(1.+.5*np.cos(q*.75))
    sign = 1 if serial%3 else -1
    x0,z0 = r.uniform(65,111)*sign,r.uniform(-74,72)
    for j in range(2):
        dx,dz = x-x0,z-z0
        width = r.uniform(6.5,10.5)
        along = (dz-dx*.38)*.91
        across = (dx+dz*.38)*.91+.006*along**2
        dist = (across/width)**2+(along/r.uniform(12.,24.))**2
        dust += np.exp(-dist**1.3)*(.41+.24*np.cos(1.3*across)**2)
        x0 += sign*17
        z0 += r.uniform(-14.,11.)
    grain = np.random.default_rng(SEED+serial).uniform(.77,1.23,(H,W))
    return np.clip(dust*grain,0,1).astype(np.float32)
