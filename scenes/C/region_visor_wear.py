"""Dry wear on the forward face of the triplex, drawn in millimetres.

Three channels record the light side of each hollow, the dull side and
the near-invisible lines left by a cloth. They modulate the surface itself
so a change of angle or lighting can find the marks. No decals.
"""
from math import cos,sin,pi
from random import Random
import numpy as np
import bpy

W,H=3072,1536
M,N=1055.,530.

def plate(side):
    rand=Random(61833+side*811)
    grit=np.random.default_rng(36423+side)
    img=np.zeros((H,W,4),dtype=np.float32)
    img[:,:,3]=1.
    def patch(cx,cy,rx,ry):
        left=max(0,int((cx-rx)*W/M)-1)
        right=min(W,int((cx+rx)*W/M)+2)
        top=max(0,int((cy-ry)*H/N)-1)
        bottom=min(H,int((cy+ry)*H/N)+2)
        x=(np.arange(left,right,dtype=np.float32)[None,:]+.5)*(M/W)-cx
        y=(np.arange(top,bottom,dtype=np.float32)[:,None]+.5)*(N/H)-cy
        return x,y,img[top:bottom,left:right,:]

    # Repeated strikes are more frequent at the forward end of the curved
    # shield. A chipped hollow catches the sky on just one face.
    count=210 if side==1 else 185
    for i in range(count):
        u=rand.random()
        if i<int(.60*count): u=.035+.30*u
        else: u=.335+.632*u
        cx=u*M
        cy=N*rand.uniform(.038,.962)
        r=.16+.44*rand.random()**.75
        a=rand.uniform(-1.3,.93)
        glow=rand.uniform(.36,1.)
        x,y,b=patch(cx,cy,2.6,2.3)
        l=(x*cos(a)+y*sin(a))/(r+.052)
        h=(y*cos(a)-x*sin(a))/(r*rand.uniform(.54,.94)+.087)
        b[:,:,0]+=np.exp(-1.34*((l+.43)**2+1.21*(h-.15)**2))*glow
        b[:,:,1]+=np.exp(-1.18*(.62*(l-.60)**2+(h+.16)**2))*rand.uniform(.42,1.)
        if i%9==0:
            b[:,:,0]+=np.exp(-2.*((l-1.54)**2+(h-.71)**2))*.29

    # Two sweeps of different radii. A few harder grains leave multiple
    # traces where cleaning pressure peaks, followed by long quiet areas.
    if side==1:
        centres=((.361,.389,-1.06),(.720,.220,2.42))
    else:
        centres=((.353,.281,1.71),(.614,.597,-.59))
    for j,(u,v,a) in enumerate(centres):
        radius=(331.,462.)[j]
        ox=u*M-radius*cos(a)
        oy=v*N-radius*sin(a)
        for i in range((11,9)[j]):
            r=radius+rand.uniform(-68.,59.)
            th=a+rand.uniform(-.29,.29)
            length=rand.uniform(43.,190.)
            w=rand.uniform(.16,.41)
            if i in (3,8):
                r=last+rand.uniform(1.3,3.3)
                th=last_angle+rand.uniform(-.043,.043)
            last,last_angle=r,th
            cx=ox+r*cos(th)
            cy=oy+r*sin(th)
            reach=length*.52
            x,y,b=patch(cx,cy,reach,reach)
            q=-sin(th)*x+cos(th)*y
            d=np.sqrt((x+r*cos(th))**2+(y+r*sin(th))**2)-r
            d+=.04*np.sin(q*.029+th)
            gain=rand.uniform(.28,.93)
            fall=np.maximum(0.,1.-(q/(length*.5))**2)
            knots=np.arange(-reach*1.5,reach*1.5+1.,2.17)
            layer=np.interp(q,knots,grit.uniform(.018,.981,len(knots)))
            broken=np.clip(1.26*layer+.13*np.cos(q*1.24)-.082,.014,1.)
            b[:,:,2]+=gain*fall*broken*np.exp(-(d/w)**2)

    # Broken traces of polishing compound along the stop of the cloth.
    # Almost all these flecks are inside the margin of the interlayer.
    for i in range(11):
        u=rand.uniform(90,964)
        v=(23. if i in (1,4,5,9) else N-25.)
        for k in range(rand.randrange(8,33)):
            r=rand.uniform(.13,.41)
            cx=u+rand.gauss(0.,16.)
            cy=v+rand.gauss(0.,3.)
            x,y,b=patch(cx,cy,3.,1.7)
            b[:,:,0]+=rand.uniform(.16,.53)*np.exp(-((x/r*.62)**2+(y/r)**2))
    name='VISOR_'+('S' if side==1 else 'P')+'_Strikes and wipe'
    m=bpy.data.images.new(name,width=W,height=H,alpha=False,float_buffer=False,is_data=True)
    m.colorspace_settings.name='Non-Color'
    np.clip(img,0.,1.,out=img)
    m.pixels.foreach_set(img.ravel())
    m.update()
    m.pack()
    return m

def wear(g,s,edge):
    mark=g.node('TexImage',g.coord.outputs['UV'],image=plate(s),
                interpolation='Linear',extension='EXTEND',label='Abrasion and grit')
    rim,bruise,arc=g.split(mark.outputs[0])
    a,b,h=g.split(g.coord.outputs['Reflection'])
    bearing=g.mad(a,.38,b)
    graze=g.remap(g.absolute(g.add(bearing,-.452)),.015,.203,1.,.16)
    second=g.remap(g.absolute(g.add(bearing,-.842)),.025,.140,.85,0.)
    k=g.add(graze,second)
    # The shoulder of the reflected sky travels down the long arc.
    # Catch it only at a small range of incidence, past the turn.
    u,v,_=g.split(g.coord.outputs['UV'])
    sweep=g.mad(v,.193,g.mad(u,.29,bearing))
    light=g.remap(g.absolute(g.add(sweep,-.637)),.003,.086,1.,.26)
    sheen=g.remap(g.absolute(g.add(sweep,-1.092)),.003,.082,1.,.20)
    tracks=g.mul(arc,g.mad(k,g.mad(g.add(light,sheen),1.26,.218),.24))
    return rim,bruise,g.mul(g.remap(edge,.016,.038),tracks)
