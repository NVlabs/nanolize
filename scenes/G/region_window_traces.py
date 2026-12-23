"""Wear on the inside face of a pressure pane, in mm along and across
the inboard rail. The two packed scalar fields describe changes in the
glass finish only. No projected colours, text, light or photographed marks.
"""
import bpy
import numpy as np
from math import sin,cos
from random import Random

def stock(side):
    # Quarter-millimetre sampling. Only cover the portion within reach
    # of the latch, clear of the lines of sight through the port.
    width,height=2048,1024
    data=np.zeros((height,width,4),dtype=np.float32)
    data[:,:,3]=1
    rng=Random(10110+side)
    rr=rng.uniform
    def patch(u,v,w,h):
        l,r=max(0,int(4*(u-w))),min(width,int(4*(u+w))+1)
        b,t=max(0,int(4*(v-h))),min(height,int(4*(v+h))+1)
        x=(np.arange(l,r,dtype=np.float32)[None,:]+.5)*.25-u
        y=(np.arange(b,t,dtype=np.float32)[:,None]+.5)*.25-v
        return x,y,data[b:t,l:r]
    def fade(x):
        q=np.clip(x,0,1)
        return q*q*(3-2*q)
    # A single curved pass of cloth. Narrow tracks have the same centre
    # of curvature as the broad haze but break at different points.
    length=158 if side<0 else 123
    u,v,r=(199,23,220) if side<0 else (186,28,192)
    x,y,buf=patch(u,v,length,119)
    rad=np.hypot(x,y-r)-r+.32*np.sin(x*.057)+.33*np.sin(y*.21+x*.08)
    fall=fade((length-np.abs(x))/79)
    marks=.24*np.exp(-((rad/13.)**2))
    for _ in range(32):
        z=rr(-15,13)
        w=rr(.24,3.3)
        marks+=rr(.055,.255)*fade(1-np.abs(rad-z)/w)*fade(1-np.abs(x-rr(-80,80))/rr(36,179))
    buf[:,:,0]+=fall*marks
    # Pressure from a glove leaves broken bands with a heavier ridge at
    # one end of the drag. The vinyl folds leave larger arcs than bare skin.
    if side<0:
        pads=[(193,44,24,10,-.33,.64),(342,48,31,6,-.95,.30),
              (357,40,25,7,-1.09,.37),(369,22,19,7,-1.21,.22)]
    else:
        pads=[(69,39,24,10,.36,.54),(94,28,20,8,.67,.45),(332,29,32,13,-.12,.52)]
    for u,v,w,h,a,p in pads:
        x,y,buf=patch(u,v,2*w,2*w)
        s=(x*cos(a)+y*sin(a))/w
        t=(y*cos(a)-x*sin(a))/h
        f=np.hypot(s,t+.36*s*s+.128*np.sin(3*s+t)+.096*np.sin(3*t-2*s+u))
        bloom=fade((1.18-f)*1.85)
        ridges=np.sin(23*t+7*s*s+1.7*np.sin(s*2+u)+.56*np.cos(5.5*t+s))
        drag=fade((1.-np.hypot(.74*s+.46,t-.38))*.92)
        rim=fade(1.-np.abs(f-.83)*6)*fade((s+.34)*2+t)*fade(1.1-2.1*t)
        pressure=fade(.85-.41*s+.19*np.sin(3.3*s+v))
        buf[:,:,0]+=p*pressure*(bloom*(.45+.22*ridges+.32*fade((t+.21)*4))+.16*rim+.27*drag)
    # Abrasion from the cloth and glove hardware, grouped in short fans.
    # The second channel contains fine scatterers. No loose dust in space.
    for i in range(48):
        u,v,a=rng.choice(((176,27,.23),(63,43,1.29),(365,31,-.92),
                           (285,17,.14),(192,61,-.34),(342,54,.4)))
        u+=rr(-38,38)
        v+=rr(-9,13)
        a+=rr(-.36,.36)
        L=rr(1.5,15.)
        w=rr(.13,.34)
        x,y,buf=patch(u,v,L+1,L+1)
        s=(x*cos(a)+y*sin(a))/L
        t=y*cos(a)-x*sin(a)+rr(-.47,.47)*s*s
        buf[:,:,1]+=rr(.22,.85)*fade((1.-np.abs(s))*3)*fade((w-np.abs(t))/w)
    for i in range(196):
        u=rr(36,456)
        v=rr(9,87) if not 226<u<315 else rr(8,29)
        if i%3:v*=.43
        x,y,buf=patch(u,v,.7,.7)
        radius=rr(.10,.28)
        buf[:,:,1]+=rr(.4,1)*fade(1.32-np.hypot(x,y)/radius)
    # Leave the cleaned field clear where the blue planet comes to rest.
    if side<0:
        x,y,buf=patch(272,102,64,108)
        buf[:,:,:2]*=fade(np.hypot((x-.21*(y+9))/49,(y-6)/78)-.69)[:,:,None]
    name='WINDOW_'+('LMP' if side<0 else 'CDR')+'.Surface scatter'
    im=bpy.data.images.new(name,width=width,height=height,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(data,0.,1.).ravel())
    im.update()
    im.pack()
    return im

def sample(g,rim,uv):
    p=g.vector(1,'SUBTRACT',uv,rim.point(0,0))
    x=g.vector(2,'DOT_PRODUCT',p,rim.d[0]/.512)
    y=g.vector(2,'DOT_PRODUCT',p,-rim.out[0]/.256)
    loc=g.node('CombineXYZ',3,x,y,0)
    tex=g.node('TexImage',4,loc.outputs[0])
    tex.image=stock(rim.sign)
    tex.extension='CLIP'
    parts=g.node('SeparateXYZ',5,tex.outputs['Color'])
    return parts.outputs[0],parts.outputs[1]
