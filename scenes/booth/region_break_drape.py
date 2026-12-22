"""Cached coordinates in stool space, generated from our panel and sleeve pattern.
See cardigan() in region_break.py for the cut, indexing and finishing.
Points are delta coded little-endian short XYZ triples at 0.05 mm.
"""
import numpy as np, zlib, base64
def points():
    return np.frombuffer(zlib.decompress(base64.b64decode(DATA)),dtype='<i2').reshape(-1,3).cumsum(axis=0)/20000.
# Preserve the pattern as editable code alongside its compact coordinates.
# Optional offline recipe, in a scratch Blender file only. It is never called during a set build.
def rebake(frame=20):
    """Return replacement DATA bytes from a new gravity pass on the same simplified stool.
    Run in an empty Blender scene with base and region_break on the module path.
    The low-cost collider follows the undecorated form. The final seat has welt and padding.
    """
    import bpy, sim, region_break as br
    from mathutils import Vector as V
    from math import pi, tau, sin, cos, exp
    br.COL=bpy.context.scene.collection
    br.palette()
    forms=[
        br.cyl('Pad',(0,0,.707),.202,.055,br.leather,w=.014,N=80),
        br.box('Padded back',(0,.21,.946),(.358,.068,.176),br.leather,w=.028,k=6),
        br.cyl('Seat shell',(0,0,.673),.19,.027,br.enamel,w=.007,N=64)]
    for s in (-1,1):
        forms.append(br.line('Stanchion',br.bend([(.105*s,.056,.66),(.105*s,.153,.662),(.105*s,.194,.721),(.105*s,.214,.958)]),.012,br.chrome))
    bpy.context.view_layer.update()
    colliders=[sim._world_copy(o) for o in forms]
    v=[];f=[];uv=[];pins=[]
    m=36; back=40; top=48; end=87
    def pattern(i,j):
        u=2*i/m-1
        t=j-back
        # back (between top and hanging tail), then shoulder, then V to the waist
        if t<0:
            path=(.28-.021*t/40,1.069+.0156*t)
        elif j<=top:
            phi=pi*t/(top-back)
            path=(.205+.075*cos(phi),1.069+.034*sin(phi))
        else:
            k=(j-top)/(end-top)
            path=br.interp([(.13,1.069),(.1,.994),(.115,.922),(.078,.857),(.017,.832),(-.063,.819),(-.144,.814),(-.202,.831),(-.279,.821)],k)
        y,z=path
        x=u*.247
        if t>0:
            width=max(0,round(5-min(1,t/27)*4))
            if abs(i-m//2)<width: return None
            x-=.029*cos(t*.072)*abs(u)+.043*sin(.154*t)*min(1,t/21)
        w=sin(12*u+.161*t+.6*sin(.25*t))* .009+sin(20*u-.23*t+.55)*.006+sin(5*u+.1*t)*.009
        if t<0: y+=w
        elif t<=8: y+=w*cos(phi); z+=w*sin(phi)
        else:
            a=min(pi*.5,.058*(t-8))
            y-=w*cos(a)*1.47; z+=w*sin(a)*1.42
            z+=.02*u*u+.012*u
        return (x+.01,y,z)
    idx={}
    for j in range(end+1):
        for i in range(m+1):
            p=pattern(i,j)
            if p is None:continue
            idx[i,j]=len(v)
            if j in (44,) and (6<=i<=7 or 25<=i<=28 or i==33):
                pins.append(len(v));p=(p[0],p[1],1.041)
            v.append(p);uv.append((i*.0138,j*.0157))
    # fill quads, point outward
    for j in range(end):
        for i in range(m):
            face=[idx.get((x,y)) for x,y in [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]]
            face=[k for k in face if k!=None]
            if len(face)>=3:f.append(tuple(face))
    # right sleeve and left sleeve initially nearly flat. pin at shoulder
    L=20; H=42
    for side in [1,-1]:
        start=len(v)
        for j in range(H+1):
            t=j/H
            if side==1:
                pts=[(.184,.183,1.093),(.28,.166,1.086),(.318,.091,.995),(.332,.05,.893),(.339,.015,.79),(.328,-.023,.682),(.306,-.056,.57),(.319,-.102,.471)]
            else:
                pts=[(-.183,.147,1.096),(-.232,.103,1.09),(-.21,.011,1.054),(-.155,-.068,.982),(-.119,-.145,.946),(-.031,-.158,.964),(.057,-.154,.954),(.147,-.14,.939)]
            loc=br.interp(pts,t)
            tangent=(br.interp(pts,t+.005)-br.interp(pts,t-.005)).normalized()
            width=V((0,1,0)) if side==1 else V((0,0,1)).cross(tangent).normalized()
            norm=tangent.cross(width).normalized()
            width=norm.cross(tangent)
            ang=(.18*sin(8*t)+.3*t)*side
            width,norm=width*cos(ang)+norm*sin(ang),norm*cos(ang)-width*sin(ang)
            for i in range(L):
                phi=i*tau/L
                Q=max(0,min(1,(t-.82)*11))
                rx=.073-.019*t-.012*Q
                ry=.025+.007*sin(.61*j)-.015*exp(-50*t)-.008*Q
                pp=loc+width*(rx*cos(phi))+norm*(ry*sin(phi)+.005*sin(4*phi+9*t)+.004*sin(phi*2+.6*j))
                if j==0 and i in (4,5,6,7):
                    pins.append(len(v))
                    if side==1:pp.z=1.057
                    else: pp.z=1.062
                v.append(tuple(pp));uv.append((.305*i/L,t*.71))
        for face in br.faces(L,H+1,True):
            f.append(tuple(k+start for k in face))

    cfg=dict(sim.CLOTH['cotton'],mass=.48,bend=.163,tension=31,shear=13,damp=8,friction=18,air=7.3)
    try:
        shape=sim._cloth_sim(np.array(v),f,pins,colliders,cfg,frame,{frame},selfcol=True,dmin=.0045,quality=8)[frame]
    finally:
        for o in colliders+forms:sim._drop(o)
    xyz=np.round(shape*20000).astype('<i2')
    delta=np.diff(xyz,axis=0,prepend=np.zeros((1,3),dtype='<i2'))
    return base64.b64encode(zlib.compress(delta.tobytes(),9))

DATA=b"""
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
"""
