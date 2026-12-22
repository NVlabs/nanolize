"""Draw the history of a work surface in metre space, encoded in three scalar fields.
Red controls albedo, green impressed height, blue accumulated gloss or filings.
All maps are made at build time. Each is packed as lossless non-colour data.
"""
import bpy, numpy as np, random
from math import pi, tau, sin, cos, sqrt
import base

MAT_WIDTH, MACRO_SIZE, WOOD_WIDTH = 3584, (3072,2611), 4608
SHORT_SCARS, BROAD_PRINTS, FILE_STROKES = 190, 22, 24
MACRO_SCARS, MACRO_FLECKS, MICRO_SPECK_GROUPS = 112, 54, 232
PLANK_SCARS, LIP_SCARS, WOOD_STAINS = 440, 95, 42


def clip(a):
    return np.clip(a,0.,1.)


class Impression:
    def __init__(self,title,box,w,h,seed):
        self.title=title
        self.box=box
        a,b,c,d=box
        self.w=w;self.h=h
        self.sx=w/(b-a);self.sy=h/(d-c)
        self.x0=a;self.y0=c
        self.pixel=1/self.sx
        self.buf=np.full((h,w,4),128/255,dtype=np.float32)
        self.buf[:,:,3]=1.
        self.rand=random.Random(seed).uniform
        self.rng=np.random.default_rng(seed)
    def region(self,x,y,rx,ry,a):
        # Local window, units of semi-axes. Leave outer row neutral so extensions vanish.
        co,si=cos(a),sin(a)
        w=abs(co*rx)+abs(si*ry)
        h=abs(co*ry)+abs(si*rx)
        i=max(1,int((x-w-self.x0)*self.sx));j=max(1,int((y-h-self.y0)*self.sy))
        ie=min(self.w-1,int((x+w-self.x0)*self.sx)+1);je=min(self.h-1,int((y+h-self.y0)*self.sy)+1)
        sl=self.buf[j:max(je,j),i:max(ie,i)]
        xx=(np.arange(i,ie,dtype=np.float32)[None,:]+.5)/self.sx+(self.x0-x)
        yy=(np.arange(j,je,dtype=np.float32)[:,None]+.5)/self.sy+(self.y0-y)
        return sl,(xx*co+yy*si)/rx,(yy*co-xx*si)/ry
    def export(self):
        im=bpy.data.images.new('BENCH_'+self.title,width=self.w,height=self.h,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        np.clip(self.buf,0,1,out=self.buf)
        im.pixels.foreach_set(self.buf.ravel())
        im.update()
        im.pack()
        del self.buf
        return im,self.box
    def stroke(self,x,y,length,width,a,power=1.,style=0):
        # Tapered compressed groove, light catches one rolled lip and old dirt sits inside.
        r=self.rand
        sl,u,v=self.region(x,y,length/2,width*2.8,a)
        noise=self.rng.random(v.shape,dtype=np.float32)
        v=v+.075*np.sin(u*r(2,9)+a)+.024*np.sin(23.*u)+.062*(noise-.5)
        q=v/(.05+.94*np.sqrt(clip(1.-u*u)))
        dent=clip(1.-np.abs(q*2.36))**1.3
        ridge=clip(1.-np.abs((q-.41)*4.8))
        amp=power*clip(4.-4.*u*u)*(.56+.44*noise)*(.88+.12*np.sin(19.*u))
        color=(-.32,.19,-.135,-.43,.29)[style]
        sl[:,:,0]+=amp*(color*dent+ridge*(.124 if style!=3 else -.09))
        sl[:,:,1]+=amp*(-.37*dent+.115*ridge)
        sl[:,:,2]+=amp*((-.13 if style==0 else .067)*dent+.044*ridge)
    def stain(self,x,y,rx,ry,a,power=1.,style=0):
        # Local edge deposits. Offset harmonics so no two outlines have the same lobes.
        sl,u,v=self.region(x,y,rx*1.26,ry*1.26,a)
        theta=np.arctan2(v,u)
        noise=self.rng.random(v.shape,dtype=np.float32)
        r=np.sqrt(u*u+v*v)*1.26
        p=self.rand(0,tau)
        if style==1:
            # Imprint left by an enamel cup. A partial double tide mark.
            dist=r+.004*np.sin(theta*7+p)+.002*np.sin(theta*29)+.003*(noise-.5)
            bleed=clip(1.-np.abs(dist-.971)*7.)
            weight=clip(.52+.52*np.cos(3*theta+p)+.24*np.sin(6.*theta)+.19*np.cos(17.*theta))
            intensity=(.65*clip(1.-np.abs(dist-1.0)*25.)+.18*bleed+.16*clip(1.-np.abs(dist-.921)*47.))*weight
            gloss=-.19
        elif style==2:
            dist=np.maximum(np.abs(u)*1.28,np.abs(v)*1.40)+.038*noise+.016*np.sin(u*141)
            intensity=(.19*clip((1.-dist)*16.)-.19*clip(1.-np.abs(dist-1.)*19.))*(.52+.14*np.sin(v*6+u)+.32*noise)
            gloss=.19
        else:
            dist=r+.047*np.sin(theta*3+p)+.08*np.sin(5*theta-p)+.036*np.sin(11*theta+p)+.027*np.sin(26*theta)+.029*(noise-.5)
            intensity=.35*clip((1.-dist)*4.)+.38*clip(1.-np.abs(dist-.943)*16.)+.24*clip(1.-dist)
            gloss=-.321
        t=intensity*power*(.82+.18*noise)
        sl[:,:,0]+=t*(.345 if style==2 else -.417)
        sl[:,:,2]+=t*gloss
        sl[:,:,1]+=t*.032
    def print(self,x,y,a,amount=.6):
        sl,u,v=self.region(x,y,.009,.012,a)
        # Faint dragged thumb with two breaks. Ridge pitch 0.43 mm.
        noise=self.rng.random(u.shape,dtype=np.float32)
        u=u+.068*np.sin(v*4)+.032*v+.019*np.sin(v*7+u*5)
        t=np.sqrt((u*1.15)**2+(v-.074)**2+.0006)
        edge=clip((.95-t)*2.8)
        w=np.sqrt((u*1.06+.038*v)**2+(.54*v+.107)**2+.0032)
        phase=142.*(w+v*.086+v*v*.081+.023*np.sin(v*5.1+u*2.4))+.49*np.sin(9*v+11*u)+.3*np.sin(7*u)
        ridges=clip(.45+1.13*np.cos(phase+.28*np.sin(16*u-21*v)))
        mask=clip(.53+.35*np.sin(4*u+2.*v)+.32*np.sin(v*8.-u*2)+.29*np.cos(16*u+4*v)+.6*(noise-.5))
        t=edge*mask*amount*(.13+.63*ridges)*(.52+.48*noise)*(.77+.23*np.cos(17.*u+6.*v))
        sl[:,:,2]-=.37*t
        sl[:,:,0]-=.201*t
        sl[:,:,1]+=.021*t
    def fleck(self,x,y,rx,ry,a,metal=1):
        sl,u,v=self.region(x,y,rx,ry,a)
        d=np.maximum(np.abs(u+v*.091),np.abs(v+u*.15))+.16*np.sin(u*4-v*2)+.3*(u+v)**2
        t=clip((1.-d)*4.)
        sl[:,:,1]+=t*(.16+.12*v)
        sl[:,:,0]+=t*.29
        sl[:,:,2]+=t*(.5 if metal else .415)


def linoleum(seed,scars,flecks,oil,burns,tape):
    l,r,f,b=base.MAT_XY
    x0,y0,_=base.HEART
    w=MAT_WIDTH
    a=Impression('Late repairs',(l,r,f,b),w,round(w*(b-f)/(r-l)),seed)
    ran=a.rand
    # Sweat, sun and small abrasions in a 5–15 mm path along the perimeter.
    u=np.minimum(np.arange(a.w),np.arange(a.w)[::-1])[None,:]/a.sx
    v=np.minimum(np.arange(a.h),np.arange(a.h)[::-1])[:,None]/a.sy
    for j in range(0,a.h,128):
        d=np.minimum(u,v[j:j+128]).astype(np.float32)
        q=a.buf[j:j+128]
        e=clip(.64+.25*np.sin(u*95)+.17*np.sin(v[j:j+128]*65)+.21*a.rng.random(d.shape))
        q[:,:,0]+=e*(.136*np.exp(-d/.008)-.455*np.exp(-d/.0011))
        q[:,:,1]-=.24*clip(1.-d/.00144)
        q[:,:,2]-=.164*np.exp(-d/.0048)
    a.stain(.195,.039,.044,.044,.66,1.22,1)
    a.stain(.054,-.058,.031,.031,1.9,.78,1)
    a.stain(-.066,-.218,.038,.038,.3,.67,1)
    for i in range(oil):
        x=ran(l+.04,r-.04);y=ran(f+.02,b-.04)
        rx=ran(.0033,.023)
        a.stain(x,y,rx,rx*ran(.43,1.1),ran(0,pi),ran(.35,.85))
        for j in range(6):
            p=ran(0,tau);t=ran(.91,2.4)*rx;w=rx*ran(.026,.18)
            a.stain(x+cos(p)*t,y+sin(p)*t,w,w*ran(.7,1.35),p,ran(.51,1.1))
    for i in range(tape):
        a.stain(ran(l+.06,r-.06),ran(f+.03,b-.03),ran(.023,.046),ran(.008,.014),ran(-.44,.44),ran(.48,1.04),2)
    for i in range(burns):
        a.stroke(ran(-.22,.28),ran(-.332,.014),ran(.006,.02),ran(.0015,.003),ran(-1.,1.),1.44,3)
    # Several scars together, each set left by one working angle or knife.
    for i in range(scars):
        if i%5==0:
            x=ran(l+.02,r-.02);y=ran(f+.005,b-.01)
            ang=ran(-1.23,1.4);size=ran(.018,.105)
        a.stroke(x+ran(-.017,.017),y+ran(-.014,.014),size*ran(.33,1.04),ran(.00017,.00046),
                 ang+ran(-.076,.08),ran(.39,1.05),i%3)
    for i in range(SHORT_SCARS):
        a.stroke(ran(l,r),ran(f,b),ran(.0018,.018),ran(.00018,.00048),ran(-pi,pi),ran(.26,.72),int(i%4==0))
    for i in range(BROAD_PRINTS):
        a.print(ran(l+.05,r-.05),ran(f+.054,.05),ran(-2.,2.),ran(.34,.91))
    for j in range(flecks):
        x=ran(-.30,.27);y=ran(-.261,.057)
        a.fleck(x,y,ran(.0002,.00087),ran(.00011,.00037),ran(-pi,pi),j%2)
    aged_mat(a)
    for j in range(17):
        x=ran(-.18,.262);y=ran(-.294,.086)
        angle=ran(-.6,.5)+.31
        for i in range(int(ran(3,12))):
            n=ran(-.011,.011)
            a.fleck(x+cos(angle)*n,y+sin(angle)*n+ran(-.002,.002),ran(.00019,.00083),
                    ran(.000083,.000307),angle+ran(-.315,.361),i%3)
    bench_history(a)
    insert_edges(a)
    broad=a.export()
    # The second plate is registered to the case, at 38 microns per texel.
    box=(x0-.058,x0+.062,y0-.044,y0+.058)
    a=Impression('Under the movement',box,*MACRO_SIZE,seed+2)
    ran=a.rand
    a.print(x0-.025,y0+.034,.62,.873)
    a.print(x0-.036,y0-.002,-.32,.54)
    a.print(x0+.031,y0+.025,-1.21,.69)
    a.stain(x0-.036,y0+.016,.0031,.0023,1.1,.6)
    a.stain(x0+.025,y0+.031,.005,.003,1.1,.37)
    for j in range(MACRO_SCARS):
        if j%4==0:
            x=ran(x0-.045,x0+.042);y=ran(y0-.026,y0+.042);ang=ran(-1.26,1.65)
        a.stroke(x+ran(-.002,.002),y+ran(-.003,.003),ran(.001,.014),ran(.000037,.000104),ang+ran(-.145,.144),ran(.22,.74),j%3)
    a.stroke(x0-.033,y0+.021,.023,.000135,.97,.97)
    a.stroke(x0-.0334,y0+.021,.018,.000079,.923,.62,1)
    for j in range(MACRO_FLECKS):
        a.fleck(ran(x0-.046,x0+.047),ran(y0-.034,y0+.04),ran(.000063,.00028),ran(.000028,.00010),ran(-pi,pi),j%3)
    # Targeted crescent of chips near the exposed left edge in S3.
    for dx,dy in ((-.033,.019),(-.031,.0192),(-.0318,.0187),(-.027,.033),(-.036,.0006),(.034,.022)):
        a.fleck(x0+dx,y0+dy,ran(.00013,.00036),ran(.00005,.000115),ran(-1.3,1.3),1)
    embedded_cork(a)
    macro_history(a)
    return (broad,a.export())


def wood_marks(seed,dents):
    l,r,f,b=base.BENCH_XY
    ml,mr,mf,mb=base.MAT_XY
    w=WOOD_WIDTH
    a=Impression('Walnut patina',(l,r,f,b),w,round(w*(b-f)/(r-l)),seed)
    ran=a.rand
    # Tannin stains and bruising from the foot of the lathe.
    for i in range(3):
        x,y,rad=[(.513,-.186,.045),(-.504,.106,.038),(.843,.256,.056)][i]
        a.stain(x,y,rad,rad,.435*i,1.2,1)
    for i in range(WOOD_STAINS):
        x=ran(l+.021,r-.021)
        y=ran(f+.01,b-.01)
        a.stain(x,y,ran(.008,.061),ran(.006,.026),ran(-.38,.38),ran(.33,.85))
    # The old maker left a few brown-eyed knots among the long rays.
    for x,y,rad in ((-.584,-.134,.012),(-.356,-.394,.006),(.476,.201,.011),(-.92,.138,.008),(.94,-.29,.009),(-.31,.391,.009),(-.135,.289,.006)):
        q,u,v=a.region(x,y,rad*3,rad*2.5,ran(-.12,.12))
        d=np.sqrt(u*u+2.1*v*v+.012)+.07*u*v+.024*np.sin(u*6+v*3)
        ring=np.sin(81*d+.9*np.sin(v*4+u*7))
        weight=clip((.83-d)*1.75)
        knot=weight*(.128*ring-.12)-.241*clip((.296-d)*22)
        q[:,:,0]+=knot
        q[:,:,1]+=knot*.48
        a.stroke(x+rad*1.19,y,rad*4.26,.00085,ran(-.1,.1),1.33)
    for j in range(dents):
        x=ran(l+.01,r-.01);y=f+ran(.001,.018)
        a.stroke(x,y,ran(.004,.022),ran(.0007,.003),ran(-1.51,1.51),ran(.44,1.21),0)
    for j in range(PLANK_SCARS):
        if j%5==0:
            x=ran(l,r);y=ran(f,b);ang=ran(-1.4,1.4)
        a.stroke(x+ran(-.015,.013),y+ran(-.03,.03),ran(.017,.121),ran(.0003,.00088),ang+ran(-.1,.1),ran(.46,1.1),j%3)
    for j in range(LIP_SCARS):
        a.stroke(ran(l,r),ran(f,mf),ran(.006,.085),ran(.00035,.001),ran(-.6,.6),ran(.64,1.2),j%3)
    # Countersunk screw holes stopped with end-grain plugs.
    for x in (l+.044,ml-.033,mr+.032,r-.043):
        for y in (f+.036,mf+.141,mb-.046,b-.05):
            q,u,v=a.region(x+ran(-.004,.004),y+ran(-.005,.005),.008,.008,ran(0,pi))
            n=a.rng.random(u.shape,dtype=np.float32)
            d=np.sqrt(u*u+v*v)+.022*n
            rim=clip(1-np.abs(d-.794)*8.)
            plug=clip((.79-d)*32.)
            q[:,:,0]+=plug*(ran(-.215,.052)+.064*np.sin(17.*u+v*v)+.06*n)-.372*rim
            q[:,:,1]-=.26*rim+.071*plug
            q[:,:,2]+=.137*plug
    # Hairline joints, darker residue close to the bed and edge wear around the cutting pad.
    u=np.arange(a.w,dtype=np.float32)[None,:]/a.sx+l
    v=np.arange(a.h,dtype=np.float32)[:,None]/a.sy+f
    starts=[f,f+.064,f+.145,f+.261,f+.348,f+.462,f+.562,f+.664,f+.752,f+.861,b]
    for j in range(0,a.h,96):
        q=a.buf[j:j+96]
        vv=v[j:j+96]
        dy=np.maximum(mf-vv,vv-mb)
        dx=np.maximum(ml-u,u-mr)
        e=np.maximum(0.,np.maximum(dx,dy))
        sun=np.exp(-e/.020)
        seam=clip(1.-e/.00138)
        front=np.exp(-(vv-f)/.019)
        burr=clip(.62+.23*np.sin(u*41)+.18*np.sin(vv*91+u*12)+.1*np.sin(u*132+vv*174))
        q[:,:,0]+=sun*.119*burr-seam*.394+front*burr*.14
        q[:,:,1]-=.18*seam
        q[:,:,2]-=.08*sun+.21*front*burr
        # Straight timber joints, 0.5–1 mm. Board patina breaks at the joints.
        for i,bottom in enumerate(starts[:-1]):
            edge=np.abs(vv-bottom-.00017*np.sin(u*13.9+i)-.000081*np.sin(u*83.4-i))
            joint=clip(1.-edge/.00089)
            q[:,:,0]+=(.042*sin(i*32.11))*((vv>=bottom)&(vv<starts[i+1]))-.29*joint
            q[:,:,1]-=.183*joint
    lathe_scars(a)
    return a.export()


def cracked_cover(seed):
    x,y,z=base.STOOL
    a=Impression('Cracked blue hide',(x-.192,x+.192,y-.192,y+.192),1024,1024,seed)
    run=a.rand
    # Radial cracking in the battered vinyl with pale, tensile fragments along the seams.
    for i in range(38):
        theta=run(-pi,pi)
        rr=run(.096,.177)
        xx=x+cos(theta)*rr
        yy=y+sin(theta)*rr
        dr=theta+pi*.5+run(-.7,.7)
        for j in range(int(run(4,14))):
            dr+=run(-.62,.62)
            length=run(.004,.014)
            dx,dy=cos(dr)*length,sin(dr)*length
            a.stroke(xx+dx*.5,yy+dy*.5,length*1.32,run(.00072,.0021),dr,run(.54,1.4),0)
            if j%3==1:a.stroke(xx,yy,run(.003,.019),.00093,dr+1.26,run(.41,1.1),4)
            xx+=dx;yy+=dy
    for i in range(14):
        theta=run(-2.82,-1.04) if i<8 else run(0,pi)
        radius=run(.156,.18)
        for j in range(9):
            xx=x+cos(theta)*radius+run(-.006,.006)
            yy=y+sin(theta)*radius+run(-.006,.006)
            a.stroke(xx,yy,run(.0024,.018),run(.0009,.0036),theta+pi/2+run(-.58,.58),run(.46,1.03),4)
    # Faded high spots and fine half-moon impressions left by a trouser stud.
    for j in range(3):
        t=(-1.78,-2.44,-1.23)[j]
        q,u,v=a.region(x+.131*cos(t),y+.131*sin(t),.057,.035,t+pi*.5)
        n=a.rng.random(u.shape,dtype=np.float32)
        rub=clip(1.-u*u-v*v)*(.66+.34*n)
        q[:,:,0]+=.037*rub
        q[:,:,2]-=.137*rub
        for i in range(27):
            dr=t+run(-.24,.24)
            radius=run(.122,.169)
            a.stroke(x+radius*cos(dr),y+radius*sin(dr),run(.004,.024),run(.00023,.00089),dr+1.43,run(.32,.98),i%3)
    return a.export()


def aged_mat(a):
    # Ghost of a register box that sat beside the dome for years.
    q,u,v=a.region(-.281,.079,.152,.106,-.038)
    edge=np.maximum(np.abs(u),np.abs(v))+.023*np.sin(23.*u)*np.sin(21.*v)
    age=clip((.946-edge)*9.)
    q[:,:,0]+=.043*age-.042*clip(1.-np.abs(edge-.891)*12.)
    q[:,:,2]+=.057*age
    # Worn glossy tracks of two palms. Their ends start at the front of the bench.
    for x,y,w,h,theta in [(-.132,-.269,.098,.173,-.62),(.129,-.235,.104,.176,-.487),(-.001,-.059,.087,.124,-.636)]:
        q,u,v=a.region(x,y,w,h,theta)
        sweep=clip(1.-u*u-v*v)**2
        q[:,:,2]-=sweep*(.072+.024*np.cos(u*13.)+.009*np.sin(u*73.+v*-6.4))
        q[:,:,0]-=.031*sweep
    # Compass arcs cut through the finish around a steel point.
    for x,y,r,theta in [(-.184,-.031,.033,-.561),(-.053,-.097,.037,.64),(.144,-.166,.024,.96),(-.019,-.22,.041,-.164)]:
        q,u,v=a.region(x,y,r*1.23,r*1.23,theta)
        d=np.sqrt(u*u+v*v)*1.23*r
        ang=np.arctan2(v,u)
        mask=clip(.45+.61*np.cos(ang+.7)+.27*np.sin(4.*ang)+.14*np.cos(13.*ang))
        n=a.rng.random(u.shape,dtype=np.float32)
        line=clip(1.-np.abs(d-r)*2440.)*mask*(.79+.21*n)
        rim=clip(1.-np.abs(d-r-.00027)*2670.)*mask
        point=clip(1.-d/.00097)
        q[:,:,0]+=-.144*line+.059*rim-.327*point
        q[:,:,1]+=-.147*line+.096*rim-.232*point
    # Tracks left by polishing sticks, broken chalk deposits, tiny nicks.
    ran=a.rand
    for j in range(FILE_STROKES):
        x=ran(-.34,.335);y=ran(-.312,.042);theta=ran(-1.1,1.1)
        for i in range(int(ran(6,24))):
            offset=ran(-.006,.006)
            ranx=ran(-.012,.012)
            a.stroke(x+cos(theta)*ranx-sin(theta)*offset,y+sin(theta)*ranx+cos(theta)*offset,
                     ran(.008,.059),ran(.00015,.00041),theta+ran(-.043,.043),ran(.18,.39),pick_style(i))
    for j in range(56):
        x=ran(-.392,.32);y=ran(-.339,.181)
        for i in range(int(ran(4,15))):
            xx=x+ran(-.017,.017);yy=y+ran(-.019,.02)
            w=ran(.00012,.00091)
            a.stain(xx,yy,w,w*ran(.34,1.07),ran(-1.,1.),ran(.31,.91))


def pick_style(i):
    return (0,1,2,2)[i%4]


def embedded_cork(a):
    # Specks and threads ground into the oxidised top film.
    x0,y0,_=base.HEART
    ran=a.rand
    for j in range(MICRO_SPECK_GROUPS):
        x=ran(x0-.052,x0+.052);y=ran(y0-.041,y0+.054)
        dr=ran(-pi,pi)
        for k in range(int(ran(2,8))):
            xx=x+ran(-.0016,.0016)
            yy=y+ran(-.0018,.0018)
            u=ran(.000032,.000264)
            if j%5==0:
                a.stroke(xx,yy,u*2.11,u*.29,dr+ran(-.61,.61),ran(.21,.5),1)
            else:
                a.stain(xx,yy,u*.62,u*ran(.15,.62),dr,ran(.23,1.23))
    for j in range(84):
        x=ran(x0-.045,x0+.045);y=ran(y0-.037,y0+.05)
        a.stroke(x,y,ran(.00043,.0024),ran(.000025,.000067),ran(-pi,pi),ran(.25,.68),pick_style(j))


def kilim(seed):
    # Field of hooked diamonds inside two irregular stepped borders.
    a=Impression('Threadbare field',(-.9715,.9715,-.595,.595),1536,944,seed)
    u=(np.arange(a.w,dtype=np.float32)[None,:]+.5)/a.w
    v=(np.arange(a.h,dtype=np.float32)[:,None]+.5)/a.h
    u=u+.0016*np.cos(47*v)+.0011*np.sin(v*104)+.00056*np.cos(228*v+22*u)
    v=v+.0015*np.cos(48*u)+.0011*np.sin(u*91)+.00057*np.cos(73*v+225*u)
    h=np.minimum(np.minimum(u,1-u)*1.943,np.minimum(v,1-v)*1.19)
    du=np.abs((u*6.1+.47)%1.-.5)
    dv=np.abs((v*4.47+.23)%1.-.5)
    field=(np.floor(du*19.)+np.floor(dv*17.))/18.
    p=a.buf[:,:,:3]
    red=(.203,.048,.031);deep=(.074,.029,.026);blue=(.028,.044,.054);moss=(.154,.155,.083)
    straw=(.417,.278,.129);flax=(.582,.448,.227);verm=(.332,.071,.037)
    p[:]=red
    p[field>.38]=deep;p[field>.42]=blue;p[field>.487]=straw;p[field>.543]=verm
    p[field<.25]=moss;p[field<.19]=blue;p[field<.1]=flax
    p[((du<.026)|(dv<.026))&(field>.18)&(field<.42)]=straw
    p[(h<.147)]=deep
    p[(h<.139)&(h>.13)]=straw
    p[(h<.123)&(h>.107)]=blue
    p[(h<.108)&(h>.03)]=verm
    m=np.abs((u*22+v*13.5)%1.-.5)
    p[(h<.104)&(h>.036)&(m<.29)]=blue
    p[(h<.096)&(h>.042)&(m<.125)]=flax
    p[(h<.031)&(h>.022)]=straw
    p[h<.013]=moss
    # Worn weave over two footfalls.
    rub=np.maximum(0.,1.-((u-.588)**2*26+(v-.54)**2*7))
    wear=a.rng.random(h.shape,dtype=np.float32)
    stripes=.23*np.cos(u*1580)+.15*np.sin(v*1341.72)
    p[:]*=(.829+.26*wear+.29*stripes)[:,:,None]
    p[:]+=(rub*(.072+.071*stripes)+.012*wear)[:,:,None]
    p[(wear+.28*stripes>.947)&(rub>.63)]=(.374,.259,.171)
    return a.export()


def pulls(seed,heights,centres):
    """An XZ plate for the drawer faces. Red is unvarnished timber, blue rubbed shellac."""
    a=Impression('Shellac wear',(-1.20,1.20,.074,.948),3072,1119,seed)
    ran=a.rand
    for bank,x in enumerate(centres):
        z=.839
        for j,h in enumerate(heights[bank]):
            z-=h
            k=j+bank*8
            q,u,v=a.region(x,z+h*.5,.222,.5*h,0)
            noise=a.rng.random(u.shape,dtype=np.float32)
            # Touched edges with intermittent exposure of the pale ground.
            d=np.minimum((1.-np.abs(u))*.222,(1.-np.abs(v))*h*.5)-.0028
            b=clip(.51+.28*np.sin(u*7.+j)+.23*np.sin(v*6-u*19.)+.17*np.cos(u*43.+k)+.42*(noise-.5))
            q[:,:,0]+=b*(.354*clip(1.-np.abs(d)/.0055)+.088*clip(1.-np.abs(d)/.011))
            q[:,:,2]-=b*.19*clip(1.-np.abs(d)/.0063)
            q[:,:,1]-=b*.11*clip(1.-np.abs(d)/.003)
            # A hand reaches mostly from below. Slightly bleached then black close to the post.
            if k!=11:
                xx=u*.222-.007
                zz=v*h*.5+.004
                p=np.sqrt((xx/.092)**2+(zz/.043)**2)
                b=clip(.77+.22*np.cos(u*18.+2.4*v)+.19*np.sin(v*11.-u*42.)+.18*(noise-.5))
                q[:,:,0]+=clip(1.-p)*b*.073-.117*clip(1.-np.abs(p-.62)*2.38)*b
                q[:,:,0]-=.076*clip((1.06-p)*1.8)*(.63+.29*noise)
                q[:,:,2]-=clip(1.-p)*.252*b
                for dx in ((.009,) if k in (0,3,4,7,8,10,14) else (-.043,.061)):
                    t=np.sqrt((u*.222-dx)**2+(v*h*.5-h*.04)**2)
                    q[:,:,0]-=.228*b*clip(1.-t/.048)
                for i in range(13):
                    a.stroke(x+ran(-.059,.066),z+h*ran(.28,.49),ran(.006,.028),ran(.00081,.00151),
                             ran(-.44,.83),ran(.23,.78),i%3)
            if j in (0,2,6):
                a.stain(x+ran(.085,.18),z+h*.56,.046,h*.36,ran(-.12,.15),ran(.83,1.25),2)
            for i in range(6):
                t=ran(-.21,.21)
                a.stain(x+t,z+h*ran(.28,.72),ran(.0015,.0064),ran(.0014,.0037),t,ran(.31,.87))
            if k in (0,4,6,8,11,14):
                for i in range(12):
                    a.stroke(x+ran(.126,.158),z+h*.51+ran(-.017,.014),ran(.013,.037),ran(.00068,.00173),
                             ran(-1.16,1.06),ran(.44,.91),i%3)
    # Scars on the bench front, including a discoloured rectangular pull where
    # a small clamp used to be attached. The wood is exposed just at the nose.
    for j in range(28):
        x=ran(-1.17,1.17)
        for i in range(5):
            a.stroke(x+ran(-.026,.026),ran(.886,.927),ran(.021,.089),ran(.00072,.00191),ran(-.3,.3),ran(.26,1.2),i%3)
    a.stain(-.342,.909,.061,.024,-.019,1.24,2)
    for x in (-.982,-.434,-.371,.106,.425,.58,.846):
        for j in range(9):
            a.stroke(x+ran(-.031,.031),ran(.891,.931),ran(.01,.088),ran(.0009,.0038),
                     ran(-.23,.39),ran(.77,1.7),j%4)
    for x in (-1.129,-.901,-.635,.641,.891,1.128):
        for j in range(13):
            a.stroke(x+ran(-.066,.066),ran(.092,.257),ran(.012,.088),ran(.002,.006),
                     ran(-.67,.31),ran(.51,1.19),3)
    return a.export()


def bench_nose(seed):
    """Fine layer on the timber fillet which crosses S2 just below the insert."""
    y0=base.BENCH_XY[2]
    yf=base.MAT_XY[2]
    a=Impression('Bench pin scars',(-.321,.079,y0-.002,yf+.003),3584,627,seed)
    ran=a.rand
    for i in range(88):
        x=ran(-.307,.057);y=ran(y0,yf)
        n=int(ran(1,7))
        for j in range(n):
            a.stroke(x+ran(-.005,.005),y+ran(-.003,.003),ran(.003,.041),ran(.000071,.000234),ran(-.221,.218),ran(.22,.62),j%3)
    # A few worn jeweller's punch marks at the leading edge.
    for j in range(16):
        x=ran(-.29,.02);y=ran(y0+.008,yf-.007)
        for i in range(int(ran(3,12))):
            rad=ran(.00018,.00083)
            sl,u,v=a.region(x+ran(-.004,.004),y+ran(-.003,.003),1.5*rad,1.5*rad,0.)
            d=np.sqrt(u*u+v*v)
            p=clip((.75-d)*2.8)
            rim=clip(1.-np.abs(d-.739)*6.1)
            sl[:,:,0]+=-.273*p+.051*rim
            sl[:,:,1]+=-.35*p+.093*rim
            sl[:,:,2]+=.094*p
    # A few pencilled dimensions for a watch strap. Dark graphite remains
    # in the longitudinal pores and has rubbed away on the wood in between.
    def pencil(points,strength):
        for (x,y),(xx,yy) in zip(points,points[1:]):
            dx=xx-x;dy=yy-y
            a.stroke((x+xx)*.5,(y+yy)*.5,sqrt(dx*dx+dy*dy)*1.36,.000393,
                     np.arctan2(dy,dx),strength*ran(.69,1.08),2)
    xp,yp=-.188,yf-.018
    digits=[[(0,.63),(.56,1.02),(.43,.04),(.02,.0),(.8,.08)],
            [(1.41,.51),(1.024,.63),(1.02,.922),(1.349,1.08),(1.63,.93),(1.41,.51),(1.,.286),(1.1,.03),(1.53,.03),(1.73,.286),(1.41,.51)],
            [(2.,.654),(2.32,.832),(2.28,.338)],[(2.061,.042),(2.81,.867)],
            [(2.58,.302),(2.85,.491),(2.99,.34),(2.61,-.012),(3.,.044)]]
    for points in digits:
        pencil([(xp+.0079*(u+.17*v),yp+.0079*(v+.069*u)) for u,v in points],1.23)
    pencil([(xp-.003,yp-.003),(xp+.027,yp-.002)],.87)
    for x in [xp-.023,xp-.004,xp+.027]:
        a.stroke(x,yf-.017,.026,.00026,1.36,.78)
    # Compressed strip where the green insert has been scored in situ.
    for j in range(65):
        x=ran(-.309,.068)
        a.stroke(x,yf-ran(.00021,.00191),ran(.002,.028),ran(.000103,.00051),ran(-.128,.086),ran(.44,.88),j%3)
    return a.export()



def ring_transfer(a,x,y,rad,tilt,power,teeth=0):
    """The impression of the lower edge of a case or a dirty clock wheel.
    A fine dark contact line, a bleached lip and an incomplete wider swipe.
    """
    q,u,v=a.region(x,y,rad*1.16,rad*1.16,tilt)
    n=a.rng.random(u.shape,dtype=np.float32)
    th=np.arctan2(v,u)
    r=np.sqrt(u*u+v*v)*1.16
    d=r+.002*np.sin(th*11)+.0018*np.cos(th*21)+.001*(n-.5)
    b=clip(.51+.46*np.sin(th*2+1.8)+.39*np.cos(th*3-.85)+.16*np.sin(15*th+1.4)+.13*np.sin(38*th))*(.62+.38*n)
    scale=max(.007,a.pixel/rad)
    lip=clip(1.-np.abs(d-.987)/(scale*1.6))
    line=clip(1.-np.abs(d-1.)/(scale*1.46))
    catch=clip(1.-np.abs(d-1.03)/.067)
    if teeth:
        tooth=clip(2.8*np.sin(th*teeth)+.49)*clip(1.-np.abs(d-1.054)*16)
        line=line*.49+tooth
        lip*=.61
    force=power*b
    q[:,:,0]+=force*(.079*lip-.246*line-.055*catch)
    q[:,:,1]+=force*(-.172*line+.09*lip)
    q[:,:,2]-=force*(.14*line+.102*catch)


def lubricant(a,x,y,rx,ry,theta,age):
    """Thin iridescent meniscus and wicked perimeter of old clock oil."""
    q,u,v=a.region(x,y,rx*1.61,ry*1.61,theta)
    n=a.rng.random(u.shape,dtype=np.float32)
    th=np.arctan2(v,u)
    r=np.sqrt(u*u+v*v)*1.61
    d=r+.049*np.cos(5*th+1.1)+.029*np.sin(9*th-.31)+.014*np.sin(16*th)+.018*(n-.5)
    film=clip((1.-d)*11)
    edge=clip(1.-np.abs(d-1.)*19.)
    bleed=clip((1.5-d)*1.6)
    gloss=film*(.90+.10*n)
    q[:,:,0]-=age*(.098*film+.068*bleed+.19*edge)*(.70+.3*n)
    q[:,:,2]-=age*(.318*gloss+.075*bleed)
    q[:,:,1]+=age*(.117*film+.12*edge+.117*clip(1.-d*d))


def pinholes(a,x,y,r,ang,count):
    """The punch bruises the ground. A pale crescent survives on one lip."""
    run=a.rand
    for i in range(count):
        dx=run(-1,1)*r*9
        dy=run(-1,1)*r*4
        w=r*run(.24,1.31)
        q,u,v=a.region(x+dx*cos(ang)-dy*sin(ang),y+dx*sin(ang)+dy*cos(ang),w*1.9,w*1.64,ang+run(-1,1))
        n=a.rng.random(u.shape,dtype=np.float32)
        d=np.sqrt(u*u+v*v)+.035*np.cos(9.*u-3.*v)+.057*(n-.5)
        hole=clip((.563-d)*6.6)
        rim=clip(1.-np.abs(d-.602)*6.)*clip(.39+v-u)
        q[:,:,0]+=-.289*hole+.135*rim
        q[:,:,1]+=-.42*hole+.186*rim
        q[:,:,2]+=.103*hole+.13*rim


def bench_history(a):
    # Medium-shot traces collected round the oilers, jewelling tool and pegwood.
    ran=a.rand
    for x,y,r,angle,strength,teeth in [
            (.012,-.086,.014,1.6,.85,42),(-.043,-.2,.024,.3,.78,0),
            (.117,-.171,.019,-2.36,.91,0),(.043,-.133,.036,.83,.57,0),
            (-.186,-.216,.018,.1,.86,54),(.244,-.125,.029,-.82,.67,0),
            (-.065,-.072,.029,.55,.7,0),(.012,-.282,.026,-1.54,.62,0)]:
        ring_transfer(a,x,y,r,angle,strength,teeth)
    for i,(x,y) in enumerate([(-.004,-.184),(.025,-.049),(.065,-.107),(.094,-.022),(.145,-.159),
                            (.19,-.044),(.216,-.183),(-.128,-.174),(-.24,-.219),(-.05,-.294),(.053,-.31),(-.083,-.061)]):
        w=ran(.00118,.0048)
        lubricant(a,x,y,w,w*ran(.5,1.2),ran(-pi,pi),ran(.71,1.13))
        for j in range(9):
            d=ran(1.3,5.)*w
            b=ran(0,tau)
            dr=ran(.00017,.00127)
            a.stain(x+d*sin(b),y+d*cos(b),dr,dr*ran(.71,1.08),b,ran(.62,1.4))
    for x,y in [(-.021,-.218),(.031,-.107),(.066,-.147),(-.18,-.17),(.183,-.142),(.23,-.175),(.041,-.302)]:
        pinholes(a,x,y,ran(.00063,.0011),ran(-pi,pi),int(ran(7,17)))
    # Marks of a hot needle and dragged resin in front of the drill rack.
    for x,y,an in [(.038,-.15,.41),(.206,-.117,-1.44),(-.075,-.24,-.41),(.063,-.096,.04)]:
        a.stain(x,y,.0054,.0025,an,.74)
        a.stroke(x,y,.008,.0011,an,1.41,3)
        a.stroke(x+.0008,y+.0006,.0043,.00039,an,1.2,1)
    for x,y,z in [(-.023,-.245,.44),(.147,-.121,-.37),(.205,-.198,.112),(-.051,-.06,-.93),(-.197,-.091,.12)]:
        a.stain(x,y,.032,.0096,z,1.08,2)
    for i in range(51):
        x=ran(-.239,.255);y=ran(-.313,.037);angle=ran(-pi,pi)
        if (x+.074)**2+(y+.144)**2<.0036:continue
        for k in range(int(ran(4,10))):
            lx=ran(-.015,.012)
            ly=ran(-.005,.005)
            a.stroke(x+lx*cos(angle)-ly*sin(angle),y+lx*sin(angle)+ly*cos(angle),
                     ran(.005,.048),ran(.000126,.000416),angle+ran(-.115,.116),
                     ran(.49,1.07),(0,2,1,0,2,2,0,1,0,2)[k])
    for i in range(94):
        x=ran(-.228,.294);y=ran(-.316,.058)
        if (x+.074)**2+(y+.144)**2<.003:continue
        angle=ran(-pi,pi)
        for j in range(int(ran(3,13))):
            dx=ran(-.017,.017);dy=ran(-.006,.006)
            u=x+dx*cos(angle)-dy*sin(angle)
            v=y+dx*sin(angle)+dy*cos(angle)
            s=ran(.000137,.00084)
            if i%4==1:a.fleck(u,v,s,s*ran(.23,.73),angle+ran(-.71,.48),j%2)
            elif i%4==2:a.stroke(u,v,s*3.6,s*.5,angle+ran(-.18,.27),ran(.4,1.11),1)
            else:a.stain(u,v,s,s*ran(.43,1.12),angle,ran(.55,1.58))


def macro_history(a):
    """All quantities here are millimetres about the movement, converted once.
    Metal, cork and sanding residue are embedded in the pressed-in finish.
    """
    x0,y0,_=base.HEART
    X=lambda x:x0+x*.001
    Y=lambda y:y0+y*.001
    ran=a.rand
    ring_transfer(a,X(-12),Y(15),.025,1.5,.59)
    ring_transfer(a,X(24),Y(-6),.019,-.4,.68)
    for i,(x,y,w,h,angle,age) in enumerate([
        (-18.8,42.1,1.67,1.16,1.0,.68),(-36.5,11.4,2.7,1.68,-.59,.79),
        (33.4,-16.35,1.68,1.165,-.81,.86),(25.9,-28.6,2.4,2.13,.92,.52),
        (31.8,24,1.09,1.2,-.63,.73),(-39.3,-1.3,1.0,1.3,.27,.58)]):
        lubricant(a,X(x),Y(y),w*.001,h*.001,angle,age)
        for j in range(13):
            d=ran(1.4,2.72)*w
            b=ran(.11,4.3)
            dr=ran(.000044,.000293)
            a.stain(X(x+d*sin(b)),Y(y+d*cos(b)),dr,dr*ran(.71,1.04),b,ran(.72,1.36))
    a.print(X(35.6),Y(-25.5),.88,.68)
    for x,y,angle in [(-23,44,.69),(32,-21,-1.2),(-35,19,-.39)]:
        q,u,v=a.region(X(x),Y(y),.009,.0053,angle)
        n=a.rng.random(u.shape,dtype=np.float32)
        d=clip(1.-u*u-v*v+.081*np.cos(13*u+3*v)+.12*np.sin(4*u-8*v)+.06*np.cos(17*v))
        q[:,:,0]+=.045*d**2*(.64+.36*n)
        q[:,:,2]-=.056*d**2
        for j in range(17):
            dx=ran(-5,5);dy=ran(-2,2)
            a.stroke(X(x+cos(angle)*dx-sin(angle)*dy),Y(y+sin(angle)*dx+cos(angle)*dy),
                     ran(.002,.011),ran(.000021,.000052),angle+ran(-.046,.078),ran(.28,.73),j%3)
    for x,y,t in [(-27,39,-1.03),(-36,9,.369),(31,-12,.14),(21,-27,2.21),(-16,40,2.17),
                  (34,23,1.65),(-39,4,1.1),(31,-26,.11),(-34,32,.94),(-28,45,-.25)]:
        for j in range(2):
            a.stroke(X(x+ran(-1,1)),Y(y+ran(-1,1)),ran(.003,.015),ran(.000045,.000119),
                     t+ran(-.078,.081),ran(.51,.943),j)
    for x,y,t in [(-22.6,38,-.45),(-37.7,16,1.5),(28.9,-22.6,.95),(-34,2,.29),(38,23,-.25)]:
        pinholes(a,X(x),Y(y),ran(.00009,.000195),t,7)
    a.stroke(X(35.73),Y(-17.715),.00394,.000095,-.53,.47,0)
    # Narrow drifts of metal, short broken fibres and embedded cork fragments.
    for x,y,ang,n in [(-25.5,31,-.44,21),(-17,41,1.02,13),(-34,10,1.37,32),
                      (27,-19,1.12,31),(36,-24,-1.1,12),(-38,2,1.08,17),(35,21,.31,13)]:
        for j in range(n):
            u=ran(-4,4);v=ran(-1.1,1.1)
            xx=X(x+u*cos(ang)-v*sin(ang))
            yy=Y(y+u*sin(ang)+v*cos(ang))
            w=ran(.000045,.000176)
            theta=ang+ran(-1.03,.51)
            if j%4==0:a.fleck(xx,yy,w*1.42,w*.48,theta,j%3)
            elif j%4==1:a.stroke(xx,yy,w*4,w*.61,theta,1.06,4)
            elif j%4==2:a.stain(xx,yy,w*1.83,w*.94,theta,1.59)
            else:a.stroke(xx,yy,w*2.42,w*.66,theta,1.61,0)



def insert_edges(a):
    # A strip of a different batch, scarfed and glued into a knife cut.
    ran=a.rand
    q,u,v=a.region(.147,-.158,.0157,.0104,-.137)
    n=a.rng.random(u.shape,dtype=np.float32)
    edge=np.maximum(np.abs(u+.046*v),np.abs(v-.018*u))+.021*np.sin(11.*u+7.*v)+.014*np.sin(19*v)+.049*(n-.5)
    seam=clip(1.-np.abs(edge-.84)*22)
    patch=clip((.84-edge)*42.)
    gum=clip(1.-np.abs(edge-.91)*28.)*clip(.37+.48*np.sin(13*v+3*u)+.23*np.sin(19*u))
    q[:,:,0]+=patch*(-.124+.043*n)-.216*seam+.181*gum
    q[:,:,1]+=.024*patch-.28*seam+.106*gum
    q[:,:,2]+=.078*patch-.112*gum
    for x,y,t in [(-.156,-.261,-1.1),(.117,-.239,.48)]:
        q,u,v=a.region(x,y,.009,.004,t)
        n=a.rng.random(u.shape,dtype=np.float32)
        d=np.sqrt(u*u+v*v)+.08*np.sin(6.*u+3.*v)+.07*np.sin(14*v+u)+.11*n
        gouge=clip((.71-d)*14)
        hole=clip((.56-d)*9)
        q[:,:,0]+=-.245*gouge+(.423+.103*np.cos(74*v)+.118*n)*hole
        q[:,:,1]-=.34*gouge
        q[:,:,2]+=.144*hole
    q,u,v=a.region(.018,-.279,.195,.151,-.174)
    n=a.rng.random(u.shape,dtype=np.float32)
    swell=clip(1.-u*u-v*v)**1.6
    q[:,:,0]+=.032*swell*(.93+.1*np.sin(7*u+v*4)+.17*n)
    q[:,:,2]-=.028*swell
    # Fractured margins and brass dust burnished into a 1.5 mm reveal.
    l,r,f,b=base.MAT_XY
    for i in range(182):
        if i%3:
            x,y,theta=ran(l+.006,r-.006),f+ran(.0004,.0024),0
        else:
            x,y,theta=l+ran(.0004,.0024),ran(-.216,.101),pi*.5
        a.stroke(x,y,ran(.0015,.021),ran(.00022,.0013),theta+ran(-.36,.42),ran(.49,1.52),i%3)
        if i%2:
            a.fleck(x,y,ran(.00026,.00084),ran(.00014,.00044),theta+ran(-.74,.98),i%3)
    for j in range(34):
        a.fleck(l+ran(.00061,.004),ran(-.171,.014),ran(.0003,.00115),ran(.00015,.00049),ran(.62,2.33),1)
    for i in range(68):
        x,y=ran(-.432,-.226),ran(-.301,.103)
        a.stain(x,y,ran(.00044,.00113),ran(.00029,.00088),ran(-pi,pi),ran(.63,1.29))


def lathe_scars(a):
    ran=a.rand
    ring_transfer(a,-.473,-.084,.027,-1.,1.39)
    ring_transfer(a,-.192,-.371,.024,.89,.91)
    for x,y,ang in [(-.455,-.123,.39),(-.492,-.066,-.53),(-.165,-.384,1.36)]:
        a.stain(x,y,.011,.0039,ang,.96)
        a.stroke(x,y,.016,.0021,ang,1.76,3)
        a.stroke(x+.0012,y+.0014,.012,.00072,ang,1.31,3)
    for i in range(62):
        x=ran(-.518,-.44)
        y=ran(-.163,.024)
        a.stroke(x,y,ran(.004,.033),ran(.0005,.0016),ran(-1.24,1.37),ran(.71,1.4),i%4)
    for i in range(169):
        x=ran(-.493,-.44)
        y=ran(-.156,.065)
        a.stain(x,y,ran(.00034,.00164),ran(.00031,.00096),ran(-1.6,1.6),ran(.53,1.47))



def old_leather(seed,tacks):
    # Projected on the relaxed hide. The vertical top and nearly horizontal
    # bottom lip each get the same density of marks at the viewing angle.
    a=Impression('Shellac and oil on hide',(-.592,.592,-.08,.515),1792,900,seed)
    r=a.rand
    for j,(x,y,w,h) in enumerate([(-.318,.089,.029,.017),(-.28,.112,.009,.018),(.082,.173,.041,.025),
        (.061,.198,.015,.019),(-.103,.321,.026,.042),(.126,.364,.036,.019),(.223,.241,.014,.017),
        (-.063,.069,.011,.014),(.38,.195,.034,.019),(.026,.27,.013,.022)]):
        a.stain(x,y,w,h,r(-1.1,1.1),r(.74,1.27))
        a.stain(x-.002,y+.004,w*.85,h*1.11,r(-.65,.86),r(.21,.49))
        for k in range(14):
            t=r(.52,3.3);angle=r(-pi,pi)
            rad=r(.0012,.0053)
            a.stain(x+w*t*cos(angle),y+h*t*sin(angle),rad,rad*r(.77,1.44),angle,r(.43,1.03))
        if j%2==0:
            a.stroke(x,y+h,r(.018,.096),r(.001,.004),r(1.21,1.76),r(.55,.89))
    # Dark sweat at the rivets. Radiating dry splits along the grain.
    for x in tacks:
        a.stain(x,.015,.015,.022,0,.96)
        for j in range(6):
            b=r(.81,2.41)
            a.stroke(x+.015*cos(b),.021+.015*sin(b),r(.016,.071),r(.00085,.003),b,r(.17,.66),j%3)
    for i in range(57):
        x=r(-.506,.494);y=r(.015,.431)
        theta=r(-1.24,1.31)
        for k in range(int(r(3,11))):
            w=r(.004,.021)
            theta+=r(-.52,.56)
            a.stroke(x+cos(theta)*w/2,y+sin(theta)*w/2,w*1.21,r(.00091,.0024),theta,r(.27,.85),0 if i%3 else 1)
            if k%3==1:a.stroke(x,y,w*1.7,.0014,theta+1,r(.44,.89),0)
            x+=cos(theta)*w;y+=sin(theta)*w
    # Abraded contact area under the worker's wrists.
    for x,y in [(-.275,.223),(.184,.284),(-.071,.374),(.392,.129)]:
        q,u,v=a.region(x,y,.133,.055,r(-.36,.48))
        n=a.rng.random(u.shape,dtype=np.float32)
        wear=clip(1.-u*u-v*v)*(.51+.39*n+.13*np.sin(21*v+u*8.1)+.14*np.cos(47*v+u))
        q[:,:,0]+=.172*wear
        q[:,:,2]-=.154*wear
        for i in range(33):
            a.stroke(x+r(-.079,.079),y+r(-.034,.034),r(.011,.071),r(.00091,.0038),r(-.43,.34),r(.44,1.1),i%3)
    return a.export()
