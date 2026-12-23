"""Panel 4 finish in drawing coordinates. A single packed, non-colour mask
for both wings, calculated on construction. No file or script at render time.
Channels carry reflectance, change of roughness and height respectively.
"""
from math import sin, cos, pi
from random import Random

import bpy
import numpy as np

# Each half of the image represents 100..168 mm out from the panel centre.
SCALE = 12
W, H = 68*SCALE, 224*SCALE

def grain(rng,spacing):
    """Little grids of uneven roll pressure, linearly interpolated in mm."""
    def row(length):
        f=np.arange(length,dtype='f')/(spacing*SCALE)
        return f.astype('i'),f%1
    i,fx=row(W)
    j,fz=row(H)
    cloth=rng.standard_normal((j[-1]+2,i[-1]+2),dtype='f')
    spread=cloth[:,i]*(1-fx)+cloth[:,i+1]*fx
    return spread[j]*(1-fz[:,None])+spread[j+1]*fz[:,None]

def wing(side,seed,bolts,step,switches,pins):
    gen=np.random.default_rng(seed+side)
    rng=Random(seed+side)
    r=rng.uniform
    pepper=grain(gen,.23)*.55+grain(gen,.76)*.37+grain(gen,2.8)*.26
    mottling=grain(gen,7.)*.42+grain(gen,19.)*.35+grain(gen,2.3)*.23
    x=100+(np.arange(W,dtype='f')+.5)[None,:]/SCALE
    z=(np.arange(H,dtype='f')+.5)[:,None]/SCALE-112
    tone=1+.098*mottling+.038*pepper
    shine=.039*mottling+.019*pepper
    height=.5+.056*pepper
    clip=lambda a:np.clip(a,0,1)
    def region(a,b,u,v):
        return (slice(max(0,int((b-v+112)*SCALE)),max(0,int((b+v+112)*SCALE)+1)),
                slice(max(0,int((a-u-100)*SCALE)),max(0,int((a+u-100)*SCALE)+1)))
    def apply(win,profile,light,rough,relief):
        tone[win]+=light*profile
        shine[win]+=rough*profile
        height[win]+=relief*profile
    def line(a,b,c,d,width,light,depth,rough=-.11):
        # The first touch of the tool bites. The line dwindles as it slides.
        dx,dz=c-a,d-b
        win=region((a+c)/2,(b+d)/2,abs(dx)*.5+width+1,abs(dz)*.5+width+1)
        u=x[:,win[1]]-a
        v=z[win[0]]-b
        t=clip((u*dx+v*dz)/(dx*dx+dz*dz))
        h=np.sqrt((u-t*dx)**2+(v-t*dz)**2)
        falloff=clip(1.18-.93*t+pepper[win]*.42)
        mark=clip((width*(.62+.44*falloff)-h)*SCALE+.33)*falloff
        apply(win,mark,light,rough,depth)
    def rub(u,v,w,h,slope,light,rough):
        win=region(u,v,w+abs(slope)*h+4,h+4)
        a=x[:,win[1]]-u
        b=z[win[0]]-v
        rho=((a-b*slope)/w)**2+(b/h)**2
        touched=clip(1.26-rho+.22*mottling[win]+.085*pepper[win])
        apply(win,touched,light,rough,-.025)
    def bed(u,v,radius,amount):
        # Thin darker varnish in the shoulder and tool-slip arcs in the paint.
        win=region(u,v,radius+3,radius+3)
        a=x[:,win[1]]-u
        b=z[win[0]]-v
        dr=np.sqrt(a*a+b*b)-radius
        peppered=pepper[win]
        oil=clip(1.-abs(dr+.09*peppered)/np.maximum(.16,1.05+.25*mottling[win]))**1.25
        apply(win,oil,-amount,.145,-.23)
        sector=r(-pi,pi)
        cresc=clip((a*cos(sector)+b*sin(sector))/radius*2.7-1.69)
        swipe=clip(1.-abs(dr-.56-.061*peppered)*4.1)*cresc*clip(.75+peppered*.53)
        apply(win,swipe,r(.15,.56),-.16,-.19)
    # The routed plate's tiny step, including all the notches. A little
    # exposed primer, darker caught in the corner than on the rolled edge.
    dist=np.full((H,W),5,dtype='f')
    for (a,b),(c,d) in zip(step,step[1:]+step[:1]):
        dx,dz=c-a,d-b
        win=region((a+c)*.5,(b+d)*.5,abs(dx)*.5+4,abs(dz)*.5+4)
        u=x[:,win[1]]-a
        v=z[win[0]]-b
        t=clip((u*dx+v*dz)/(dx*dx+dz*dz))
        gap=np.sqrt((u-dx*t)**2+(v-dz*t)**2)
        np.minimum(dist[win],gap,out=dist[win])
    step_oil=clip(1.-dist/np.maximum(.16,1.29+.26*pepper+.27*mottling))**1.6
    tone-=.42*step_oil
    shine+=.104*step_oil
    height-=.18*step_oil
    tip=clip(1.-abs(dist-.38+.095*pepper)*5.)*clip(.68*pepper+.43*mottling-.19)
    tone+=.41*tip
    shine-=.13*tip
    height-=.12*tip
    for u,v,turn,rad in bolts:
        if side*u>0:bed(abs(u),v,rad+.82,r(.41,.63))
    for v in pins:bed(142.45,v,3.27,.43)
    for v in switches:
        # Handling is concentrated in the slot between the raised ears.
        # Sleeve brushes continue up the outside of the inboard guard.
        rub(142.45+r(-2,2),v+r(-2,2),r(14,17),r(16,20),r(-.18,.2),
            r(-.126,-.068),r(-.164,-.097))
        rub(141+r(-4,4),v-10,7.2,11,.34,.038,-.06)
        bed(142.45,v,10.03,r(.38,.57))
        for guard,sign in ((126.05,1),(162.7,-1)):
            # Lint caught along the feet. A few short sets of scoring, most
            # on one end of the slot where the sheet was replaced.
            win=region(guard,v,5.,25.)
            dx=abs(x[:,win[1]]-guard)-1.695
            dz=abs(z[win[0]]-v)-22.61
            dist=np.sqrt(np.maximum(dx,0)**2+np.maximum(dz,0)**2)
            foot=clip(1.-dist/np.maximum(.16,.98+.29*pepper[win]))
            apply(win,foot,-.61,.15,-.15)
            for group in range(3):
                b=v+r(-20,20)
                span=r(2.9,10.7)
                slope=r(-1.55,1.48)
                for j in range(rng.randrange(2,5)):
                    a=guard+sign*r(1.68,2.5)
                    end=b+r(-1.04,.99)
                    length=span*r(.43,1.12)
                    line(a,end,a+sign*length,end+length*(slope+r(-.11,.1)),
                         r(.045,.125),r(.15,.55) if j%3 else r(-.32,-.12),r(-.4,-.18))
    # A sleeve brushes the narrow rim of the DSKY surround.
    for v in (56.,-39.,-64.):
        rub(r(105,110),v+r(-11,8),r(3,6),r(8,16),r(-.24,.11),r(-.15,.04),r(-.18,-.07))
    for a,b in ((105.4,59),(104.8,21),(106.3,-18),(107.,-54),(106.9,-73)):
        b+=r(-4,6)
        for i in range(3):
            u=a+r(-.67,.67)
            v=b+r(-1.9,2.1)
            length=r(1.6,6.6)
            line(u,v,u+length*r(-.16,.15),v+length,r(.055,.141),
                 r(.15,.66) if i else -.24,-.26)
    # A tool slipped when opening the plate. Retain a darker line in the repair.
    if side<0:
        for i in range(6):
            a,b=151+r(-.46,.46),-5.1+i*.196
            line(a,b,141+r(-4,1),b-r(1.83,2.93),r(.059,.136),r(.23,.56),-.32)
        for i in range(3):
            line(117.+i*.26,-75,115.12+i*.29,-69+r(-1.4,2.),.089,.43,-.4)
    else:
        for i in range(3):
            line(155.8+i*.18,-4.37,153.7+i*.11,-6.98-r(0,1.),.151,.52,-.39)
    return np.stack((clip(tone*.5),clip(.5+shine),clip(height),np.ones_like(tone)),axis=2)

def _attach(mat,image):
    # Sheet meshes use their parent instrument's coordinate system. The two
    # adjacent tiles exclude the middle 200 mm reserved for the computer.
    tree=mat.node_tree
    p=tree.nodes['Principled BSDF']
    link=tree.links.new
    def make(kind,x,y):
        node=tree.nodes.new('ShaderNode'+kind)
        node.location=(x,y)
        return node
    def operation(kind,a,b,x,y,c=None):
        node=make('Math',x,y)
        node.operation=kind
        for i,q in enumerate((a,b,c)):
            if isinstance(q,(int,float)):node.inputs[i].default_value=q
            elif q is not None:link(q,node.inputs[i])
        return node.outputs[0]
    pos=make('TexCoord',-2110,-960)
    sp=make('SeparateXYZ',-1905,-930)
    link(pos.outputs['Object'],sp.inputs[0])
    s=operation('SIGN',sp.outputs[0],None,-1710,-965)
    off=operation('MULTIPLY_ADD',s,-.100,-1510,-965,sp.outputs[0])
    uv=make('CombineXYZ',-1080,-1000)
    link(operation('MULTIPLY_ADD',off,1/.136,-1300,-955,.5),uv.inputs[0])
    link(operation('MULTIPLY_ADD',sp.outputs[2],1/.224,-1300,-1160,.5),uv.inputs[1])
    pic=make('TexImage',-861,-978)
    pic.image=image
    pic.extension='EXTEND'
    link(uv.outputs[0],pic.inputs['Vector'])
    channels=make('SeparateXYZ',-540,-997)
    link(pic.outputs[0],channels.inputs[0])
    base=p.inputs['Base Color']
    color=make('VectorMath',435,288)
    color.operation='SCALE'
    link(base.links[0].from_socket,color.inputs[0])
    link(operation('MULTIPLY',channels.outputs[0],2.,-303,-990),color.inputs['Scale'])
    link(color.outputs[0],base)
    gloss=p.inputs['Roughness']
    old=gloss.links[0].from_socket
    delta=operation('SUBTRACT',channels.outputs[1],.5,-305,-1190)
    link(operation('ADD',old,delta,436,568),gloss)
    norm=p.inputs['Normal']
    bump=make('Bump',442,-252)
    bump.inputs['Strength'].default_value=.68
    bump.inputs['Distance'].default_value=.000119
    link(channels.outputs[2],bump.inputs['Height'])
    link(norm.links[0].from_socket,bump.inputs['Normal'])
    link(bump.outputs[0],norm)
    p.location=(678,80)
    tree.nodes['Material Output'].location=(971,80)

def apply(m,seed,bolts,step,switches,pins):
    image=bpy.data.images.new('MOUNT_LM.Panel 4 paint',width=2*W,height=H,
                              alpha=False,float_buffer=False,is_data=True)
    pixels=np.empty((H,2*W,4),dtype='f')
    pixels[:,:W]=wing(-1,seed,bolts,step,switches,pins)[:,::-1]
    pixels[:,W:]=wing(1,seed,bolts,step,switches,pins)
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image.pack()
    m['wing']=m['face'].copy()
    m['wing'].name='MOUNT_LM.Panel 4 enamel'
    for key in ('wing','insert','polish'):_attach(m[key],image)
