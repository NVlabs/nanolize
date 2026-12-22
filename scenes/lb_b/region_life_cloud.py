"""Procedural steam masks, advected at 24 Hz, with growing rolls of vorticity.
Build only. The animated node trees read a single packed atlas from then on.
"""
import numpy as np
import bpy
from base import CURL, SMALL_RIM
from concurrent.futures import ThreadPoolExecutor

ROWS,COLS=10,12
H,W=384,280
SPAN=.79
# (height, physical source offset in X, filament widths, relative mass)
COLUMNS=(
    (.697,(-.052,-.023,.019,.038,-.078),(.013,.010,.012,.0065,.005),(.43,1.,.36,.22,.35)),
    (.896,(-.162,-.108,-.076,-.04,.016,.072,.121),(.014,.022,.011,.017,.015,.009,.010),(.36,.87,.58,.33,.34,.47,.31)),
    (.315,(0,.005,-.010,.001),(.0032,.0022,.003,.0016),(.86,.53,.42,.34)))


def bake(i,rise,seed,target):
    h,dx,width,mass=COLUMNS[i]
    rng=np.random.default_rng(seed+451*i)
    # Use normalised coordinates within sheared patches. Horizontal travel of the
    # patch handles the mean drift. Backtrace the smaller motions below.
    z=((np.arange(H,dtype='f')+.5)/H).reshape(H,1)
    x=SPAN*((np.arange(W,dtype='f')+.5)/W-.5).reshape(1,W)
    age=np.clip(z*1.31,0,1.)
    grow=1-np.exp(-z*2.90)
    edge=np.clip((.5*SPAN-abs(x))*21,0,1)
    fade=np.clip((1-z)*1.54,0,1)**1.85
    fade*=np.clip(z*22,0,1)
    fade=fade*edge
    if i==2:
        line=.045*(1-np.exp(-z*18))
        x=x-line/h
    frame_z=rise/(24*h)
    phase=rng.uniform(0,6.28,30)
    # Roll centres in material space. The lead roll opens over the cut.
    lead=((CURL[2]-SMALL_RIM[2])/h if i==0 else rng.uniform(.1,.4))
    # Alternate the hand of each roll with a little shear between them.
    rows=[]
    for j,(pitch,amp,offset) in enumerate([(.076,1.45,.187),(.138,1.68,.083),(.225,2.23,-.12),(.456,5.4,0.)]):
        k=np.arange(-80,81)
        strength=rng.uniform(.6,1.14,len(k))*amp*(-1.)**k
        centres=rng.uniform(-.085,.091,len(k))-(.057 if i==1 else .028 if i==0 else 0.)
        if i==0 and j==3:
            centres[80]=-.076
            strength[80]=5.12
        rows.append((pitch,(centres.astype('f'),strength.astype('f')),lead+offset))
    for frame in range(ROWS*COLS):
        adv=frame*frame_z
        y=z-adv
        # Motes diffuse and stretch into strands on both sides of a thermal.
        X=x+(.005+.013*age)*np.sin(17*y+phase[0])+.003*grow*np.sin(44*y+phase[1])
        Y=y+.009*grow*np.sin(32*X+phase[2]+y*4)
        # High-frequency shear in the entrained air.
        X+=.0035*grow*np.sin(123*Y+42*X+adv*6+phase[3])
        Y+=.0034*grow*np.sin(97*X-27*Y+phase[4])
        # Upper air stretches the vortex, keeping its leading edge open.
        X+=.012*grow*np.sin(33*Y+19*X+adv*3+phase[9])
        for pitch,(cx,omega),centre in rows:
            row=(Y-centre)/pitch
            index=np.rint(row).astype(np.int32)
            A=X-cx[index+80]
            D=(row-index)*pitch
            falloff=np.maximum(0,1.-(A*A+D*D)*(4./pitch**2))
            # Rolls sharpen through the shear layer, fray and unwind aloft.
            angle=omega[index+80]*grow*falloff*falloff*falloff*(1.-.35*age**3)
            sine=np.sin(angle)
            ct=np.cos(angle)-1.
            X+=A*ct-D*sine
            Y+=D*ct+A*sine
        # A slow meander along the filament, then two scales of finer compression.
        X+=.012*grow*np.sin(18*Y+phase[5])
        X+=.004*np.sin(67*Y+phase[6])+.0016*grow*np.sin(200*Y+phase[7])
        d=0.
        for j,(a,w,m) in enumerate(zip(dx,width,mass)):
            pulse=np.sin(Y*31+phase[j+8])+np.sin(Y*17+phase[j+15])
            centre=a/h+.009*np.sin(Y*34+phase[j+12])
            dist=(X-centre)*(h/w)/(1.+.13*pulse-.2*np.sin(74*Y+phase[j+4]))
            tone=np.clip(.65+.46*pulse+.15*np.sin(102*Y+phase[23-j]),.018,1.4)
            # A thin pleat folds away from the denser ridge, then merges
            # back into it. Its cross-section narrows and blooms with shear.
            separation=1.65*np.sin(22*Y+phase[18+j])+.74*np.sin(39*Y+phase[11-j])
            fine=(dist+separation)*2.48
            d+=m*tone*(.83*np.exp(-dist*dist)+.16*np.exp(-.113*dist*dist)+.66*np.exp(-fine*fine))
        if i==1:
            # Ragged holes of entrained air. Their edges follow the rolls,
            # so a gap travels up the plume and comes apart with it.
            draft=(np.sin(39*X+17*Y+.4)+.79*np.cos(27*Y-13*X+1.3)
                    +.48*np.cos(68*X-47*Y+1.4)+.27*np.sin(108*Y+64*X))
            d*=np.clip(.88+.53*draft,.065,1.25)
        elif i==2:
            # Spurts escaping two nearby cracks with a slower secondary leak.
            d*=.81+.23*np.cos(13*Y)+.20*np.sin(22*Y+1.)
            # A humid envelope partially detaches with each jet.
            skirt=X+.029*np.sin(17*Y+2.6)-.014*np.cos(42*Y+.9)
            d+=.21*np.exp(-((skirt/.053)**2))*(.61+.38*np.cos(13*Y))
            d+=.31*np.exp(-((X-.045*np.sin(19*Y))/.019)**2)*np.exp(-z*4.7)
            spill=X+.068*(1.-np.exp(-10*z))+.012*np.sin(32*Y+.8)
            d+=.35*np.exp(-((spill/.014)**2))*np.clip(.65+.66*np.sin(9*Y+1),0,1)
        else:
            # One side of the small-pot plume unrolls into cooler aisle air.
            strand=X+.110+.052*grow*np.sin(13*Y+1.3)+.009*np.sin(25*Y)
            d+=.52*np.exp(-((strand/.010)**2))*np.clip(.70+.61*np.sin(15*Y+1.73),.04,1)
        alpha=(1-np.exp(-1.44*d))*fade
        if i==2:
            # Diffuse by a few mm, predominantly at the pressure leak.
            b=alpha.copy()
            b[:,2:-2]=.27*alpha[:,2:-2]+.23*(alpha[:,1:-3]+alpha[:,3:-1])+.135*(alpha[:,:-4]+alpha[:,4:])
            alpha=b
        # Low-pass as a stand-in for the diffusion of the turbulent sheet.
        beta=alpha.copy()
        beta[:,1:-1]=.52*alpha[:,1:-1]+.24*(alpha[:,:-2]+alpha[:,2:])
        beta[1:-1,:]=.54*beta[1:-1,:]+.23*(beta[:-2,:]+beta[2:,:])
        target[frame//COLS,:,frame%COLS,:,i]=beta


def atlas(prefix,rise,seed):
    # Different channels for the three sources. Independent generators.
    pixels=np.empty((ROWS,H,COLS,W,4),dtype='f')
    pixels[:,:,:,:,3]=1.
    with ThreadPoolExecutor(max_workers=3) as ex:
        jobs=[ex.submit(bake,i,rise,seed,pixels) for i in range(3)]
        for job in jobs: job.result()
    field=bpy.data.images.new(prefix+'steam currents',W*COLS,H*ROWS,alpha=False)
    field.colorspace_settings.name='Non-Color'
    field.pixels.foreach_set(pixels.ravel())
    field.update()
    field.pack()
    return field
