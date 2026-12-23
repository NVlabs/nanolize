"""Mineral relief of the fines around the northern contact.

One site-space swatch, no repeats. The channels hold slope relief, mineral
reflectance and powder packing. No incident light or shadow stored in it.
"""
import bpy
import numpy as np
from region_press_surface import make_node, value, scale_color

START=(-3.45,3.54)
SPAN=3.41
N=2048
STEP=SPAN/N

def _cluster_field(rng):
    # Broken pockets of well-sorted flour, with a few coarse inclusions.
    def layer(size):
        t=(np.arange(N,dtype='f')+.5)*(size/N)
        i=t.astype('i')
        a=t-i.astype('f')
        a=a*a*(3.-2.*a)
        v=rng.uniform(-1.,1.,(size+1,size+1)).astype('f')
        col=v[:,i]+a*(v[:,i+1]-v[:,i])
        return col[i]+a[:,None]*(col[i+1]-col[i])
    return np.clip(.49+.54*layer(19)+.39*layer(55)+.28*layer(186)+.14*layer(524),0.,1.)

def _specks(rng,field,n,radius,size,pits):
    # The section of a shard is bounded by the intersection of two worn
    # planes. The two planes have independent orientations.
    x=rng.integers(radius+1,N-radius-1,size=n)
    y=rng.integers(radius+1,N-radius-1,size=n)
    local=field[y,x,2]
    ok=rng.random(n)<(.18+.75*local)
    x=x[ok]
    y=y[ok]
    row=np.arange(-radius,radius+1,dtype='f')
    u,v=np.meshgrid(row,row)
    u=u.reshape(1,-1)
    v=v.reshape(1,-1)
    for j in range(0,len(x),2048):
        a=x[j:j+2048]
        b=y[j:j+2048]
        def rand(lo,hi):
            return rng.uniform(lo,hi,(len(a),1)).astype('f')
        phi=rand(0.,6.283185)
        c,s=np.cos(phi),np.sin(phi)
        p,q=u+rand(-.46,.46),v+rand(-.46,.46)
        w=rand(*size)
        m=(p*c+q*s)/w
        t=(q*c-p*s)/(w*rand(.51,1.01))
        d2=m*m+t*t
        crown=np.minimum(1.09-d2,.79-np.abs(t+.38*m))
        h=np.minimum(crown,.61+rand(-.42,.5)*m+rand(-.28,.22)*t)
        h=np.maximum(0.,h)
        if pits:
            relief=-h*.25+.086*np.maximum(0.,1.-abs(d2-.98)*3.2)
            color=relief*.42
            ins=d2<1.38
        else:
            intensity=rand(-.17,.162)+rand(-.35,.48)*(rand(0.,1.)<.13)
            color=intensity*np.minimum(1.,h*2.65)
            relief=h*w*rand(.09,.28)
            ins=h>0.
        ii,jj=np.nonzero(ins)
        at=b[ii]+v[0,jj].astype('i'),a[ii]+u[0,jj].astype('i')
        np.add.at(field[:,:,0],at,relief[ii,jj])
        np.add.at(field[:,:,1],at,color[ii,jj])

def _tails(field,sites):
    # Weathered granular caps shelter a narrow run of brighter fines behind
    # each chip. Feather the runout at the local angle away from the engine.
    rng=np.random.default_rng(201969)
    for x,y,width in sites:
        if width<.005:continue
        i,j=(x-START[0])/STEP,(y-START[1])/STEP
        if i<=2 or j<=2 or i>=N-2 or j>=N-2:continue
        w=min(width*.42,.033)/STEP
        length=rng.uniform(.010,.032)/STEP
        span=int(w+length+2)
        lo=max(0,int(i)-span)
        hi=min(N,int(i)+span)
        bottom=max(0,int(j)-span)
        top=min(N,int(j)+span)
        dx=np.arange(lo,hi,dtype='f')[None,:]+.5-i
        dy=np.arange(bottom,top,dtype='f')[:,None]+.5-j
        a=np.arctan2(y,x)+rng.uniform(-.12,.12)
        t=(dx*np.cos(a)+dy*np.sin(a)-w*.62)/length
        u=(dy*np.cos(a)-dx*np.sin(a))/(w+1.)
        reach=np.clip(1.-t,0.,1.)
        shape=np.maximum(0.,reach-u*u*1.93)*np.clip(2.+t*6.,0.,1.)
        layer=field[bottom:top,lo:hi]
        layer[:,:,0]+=.11*shape*reach
        layer[:,:,1]+=.042*shape
        layer[:,:,2]-=.17*shape

def relief(sites):
    rng=np.random.default_rng(743218923)
    field=np.ones((N,N,4),dtype='f')
    field[:,:,0]=.5
    field[:,:,1]=.5
    field[:,:,2]=_cluster_field(rng)
    _specks(rng,field,249000,2,(.74,1.56),False)
    _specks(rng,field,58800,4,(1.41,3.22),False)
    _specks(rng,field,7220,6,(2.87,5.49),False)
    _specks(rng,field,4880,7,(1.21,5.78),True)
    _tails(field,sites)
    np.clip(field,0.,1.,out=field)
    image=bpy.data.images.new('PRESS_Grain section',N,N,alpha=False)
    image.colorspace_settings.name='Non-Color'
    image.pixels.foreach_set(field.ravel())
    image.update()
    image.pack()
    return image

def assign(mat,img):
    tree=mat.node_tree
    link=tree.links.new
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    attr=next(n for n in tree.nodes if n.type=='ATTRIBUTE' and n.attribute_name=='PRESS_Powder')
    coords=make_node(tree,'VectorMath',-1530,-2640)
    coords.operation='MULTIPLY_ADD'
    coords.inputs[1].default_value=(1./SPAN,1./SPAN,0.)
    coords.inputs[2].default_value=(-START[0]/SPAN,-START[1]/SPAN,0.)
    link(tex.outputs['Object'],coords.inputs[0])
    im=make_node(tree,'TexImage',-1275,-2540)
    im.image=img
    im.extension='EXTEND'
    link(coords.outputs[0],im.inputs[0])
    split=make_node(tree,'SeparateXYZ',-935,-2540)
    link(im.outputs[0],split.inputs[0])
    height,albedo,bank=split.outputs
    # Attr fades to zero at the triangulated perimeter. Other supports and
    # the skirt use the same material but should not use this swatch.
    cover=make_node(tree,'Math',-900,-2220)
    cover.operation='MULTIPLY'
    cover.use_clamp=True
    cover.inputs[1].default_value=1.75
    link(attr.outputs['Fac'],cover.inputs[0])
    near=make_node(tree,'Math',-843,-2740)
    near.operation='GREATER_THAN'
    near.inputs[1].default_value=.01
    sep=make_node(tree,'SeparateXYZ',-1135,-2890)
    link(coords.outputs[0],sep.inputs[0])
    link(sep.outputs['Y'],near.inputs[0])
    mask=value(tree,'MULTIPLY',cover.outputs[0],near.outputs[0],-610,-2305)
    minerals=value(tree,'SUBTRACT',albedo,.50,-580,-2560)
    packing=value(tree,'MULTIPLY',bank,-.111,-563,-2830)
    fine=value(tree,'MULTIPLY',minerals,1.51,-377,-2540)
    p=value(tree,'ADD',packing,.0555,-347,-2780)
    t=value(tree,'ADD',p,fine,-148,-2480)
    c=value(tree,'MULTIPLY',mask,t,55,-2380)
    factor=value(tree,'ADD',c,1.,273,-2280)
    scale_color(tree,factor)
    shader=tree.nodes['Principled BSDF']
    normal=shader.inputs['Normal']
    grain=make_node(tree,'Bump',471,-1900)
    grain.inputs['Distance'].default_value=.00192
    link(mask,grain.inputs['Strength'])
    link(height,grain.inputs['Height'])
    link(normal.links[0].from_socket,grain.inputs['Normal'])
    link(grain.outputs[0],normal)
    r=value(tree,'MULTIPLY',bank,-.148,-48,-2970)
    rough=value(tree,'MULTIPLY',mask,value(tree,'ADD',r,.066,156,-2970),325,-2970)
    link(value(tree,'ADD',rough,.88,501,-2972),shader.inputs['Roughness'])
