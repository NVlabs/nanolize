"""Power cable and safety line.
First build two bowed axes around the camera and fascia, then distribute
the coils by axis arc length. Sweep a slightly pinched vinyl jacket around
the result. Compliance and socket travel are independent baked modes.
"""
from math import sin,cos,tau,pi,sqrt,exp
from bisect import bisect_left
from mathutils import Vector as V
import base
import numpy as np
from region_window_form import turn
from region_window_motion import power_line,safety_line

CLIP=V(base.LEAD_CLIP)
JACK,PLUG=map(V,base.LEAD_ENDS)
X=V((1,0,0))
Y=V((0,1,0))
Z=V((0,0,1))
STRANDS=16
# Local descent acceleration is toward the skirt. Bow more toward the crew
# at the inner end to take the lead past the protruding edge of panel 2.
INNER=(JACK,V((-.410,-1.902,5.378)),V((-.408,-1.871,5.374)),V((-.397,-1.810,5.369)),
       V((-.375,-1.688,5.359)),V((-.207,-1.685,5.258)),CLIP)
OUTER=(JACK,V((-.545,-1.961,5.370)),V((-.563,-1.921,5.360)),V((-.607,-1.860,5.341)),
       V((-.695,-1.724,5.303)),V((-.817,-1.73,5.300)),PLUG)
LANYARD=(V((-.421,-1.817,5.339)),V((-.379,-1.811,5.286)),V((-.156,-1.877,5.260)),
         CLIP+V((.004,-.014,-.013)))
SAFETY_STEPS=56

def segment(guide,t):
    if len(guide)==4:return guide,t
    return (guide[:4],t*2) if t<.5 else (guide[3:],t*2-1)

def bezier(guide,t):
    (a,b,c,d),t=segment(guide,t)
    f=1-t
    return a*(f*f*f)+b*(3*t*f*f)+c*(3*t*t*f)+d*(t*t*t)

def tangent(guide,t):
    (a,b,c,d),t=segment(guide,t)
    return ((b-a)*(1-t)**2+2*t*(1-t)*(c-b)+(d-c)*t*t).normalized()

def wind(guide,turns,steps,radius):
    divisions=256
    sample=[bezier(guide,i/divisions) for i in range(divisions+1)]
    distance=[0.]
    for a,b in zip(sample,sample[1:]):
        distance.append(distance[-1]+(b-a).length)
    length=distance[-1]
    count=steps*turns
    inner=guide==INNER
    def pt(u):
        d=u*length
        i=min(max(bisect_left(distance,d),1),divisions)-1
        t=(i+(d-distance[i])/(distance[i+1]-distance[i]))/divisions
        h=tangent(guide,t)
        x=h.cross(Z).normalized()
        y=x.cross(h)
        # Straight exits. Two groups close up where coil set persists.
        w=base.smooth((min(d,length-d)-.029)/.021)
        f=(d-.025)/(length-.05)
        f=max(0,min(1,f))
        def softened(x):
            span=.069
            return (.5*x*x/span if x<span else x-.5*span)/(1-span)
        f=softened(f) if f<.5 else 1-softened(1-f)
        angle=tau*(turns*f+.37*sin(5*pi*f+.55)+.102*sin(9*pi*f)+.035*cos(13*pi*f))
        angle+=.36 if inner else 1.61
        # A local set where the coil was held while replugging it.
        flat=exp(-((u-(.702 if inner else .37))/.044)**2)
        r=radius*w*(.989+.037*cos(8*pi*u+.45)+.018*sin(19*pi*u)-.056*flat)
        p=bezier(guide,t)+r*(x*cos(angle)+y*sin(angle)*(.937+.026*sin(16*u)-.071*flat))
        return p,h*w,bezier(guide,t)
    return tuple(zip(*(pt(j/count) for j in range(count+1))))

def jacket(k,m,win,path,axes,name,gauge):
    verts,faces,contact=[],[],[]
    n=STRANDS
    # Transport the cross section around the helix without flipping.
    old=None
    count=len(path)-1
    for i,p in enumerate(path):
        u=i/count
        d=(path[min(count,i+1)]-path[max(i-1,0)]).normalized()
        if old is None:x=d.cross(Z).normalized()
        else:x=old.rotation_difference(d) @ x
        x=(x-x.dot(d)*d).normalized()
        y=d.cross(x).normalized()
        old=d
        pinch=exp(-((u-.064)/.019)**2)+exp(-((u-.941)/.021)**2)
        for j in range(n):
            a=tau*j/n
            # The turns spent more time touching than stretched out. Leave
            # two shallow, polished flats on the parts once in contact.
            contact_face=abs(axes[i].dot(x*cos(a)+y*sin(a)))**10
            r=gauge*(1-.011*cos(3*a+u*7)+.008*sin(81*u)-.042*contact_face)
            verts.append(p+r*(x*cos(a)*(1-.22*pinch)+y*sin(a)*(1+.086*pinch)))
            contact.append(.45*pinch+.28*contact_face+.31*(.5+.5*sin(18*u+.66))+
                           .13*(.5+.5*sin(38*u+a)))
            if i:
                b=(i-1)*n+j
                c=(i-1)*n+(j+1)%n
                faces.append((b,c,c+n,b+n))
    faces.extend((tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))))
    o=k.mesh(name,verts,faces,m['lead'],win,smooth=True)
    att=o.data.attributes.new('pinch','FLOAT','POINT')
    att.data.foreach_set('value',contact)
    stock=o.data.attributes.new('stock','FLOAT_VECTOR','POINT')
    stock.data.foreach_set('vector',np.array(verts,dtype=np.float32).ravel())
    return o

def vinyl(m):
    nt=m['lead'].node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Coat Weight'].default_value=.19
    bs.inputs['Coat Roughness'].default_value=.212
    att=nt.nodes.new('ShaderNodeAttribute')
    att.attribute_name='pinch'
    att.location=(-785,-450)
    gloss=nt.nodes.new('ShaderNodeMapRange')
    gloss.location=(-540,-444)
    gloss.inputs[3].default_value=.074
    gloss.inputs[4].default_value=-.139
    nt.links.new(att.outputs['Fac'],gloss.inputs[0])
    add=nt.nodes.new('ShaderNodeMath')
    add.operation='ADD'
    add.location=(-254,-258)
    nt.links.new(gloss.outputs[0],add.inputs[0])
    nt.links.new(bs.inputs['Roughness'].links[0].from_socket,add.inputs[1])
    nt.links.new(add.outputs[0],bs.inputs['Roughness'])

def coil(k,m,win,guide,turns,steps,radius,gauge):
    path,axes,centres=wind(guide,turns,steps,radius)
    is_inner=guide==INNER
    o=jacket(k,m,win,path,axes,'Red return' if is_inner else 'Power lead',gauge)
    power_line(o,centres,STRANDS,is_inner)
    return o

def tape(k,m,name,anchor,d,parent,fold):
    """Overlapping fabric keeper on a through bushing. The loose end rolls
    over once, with a diagonal turn-back at the corner of the inboard one."""
    x=d.cross(Z).normalized()
    y=d.cross(x).normalized()
    verts,faces=[],[]
    n=80
    width=.0174 if fold else .014
    end_angle=.67 if fold else 2.25
    rows=12
    for i in range(n+1):
        t=i/n
        a=end_angle+tau*1.098*(t-1)
        r=.01017+.00059*t+.00013*cos(a*6.)
        for j in range(rows+1):
            v=j/rows
            z=(v-.5)*width+.00205*(t-.5)
            rr=r+.000107*sin(a*8-v*6.)
            angle=a
            if fold:
                # Crease across a clipped corner. Turn it back on the diagonal
                # and lift the doubled fabric clear of the preceding turn.
                s=max(0.,((a-end_angle)*r + v*width-.0092)/sqrt(2.))
                bend=2.24*base.smooth(s/.00187)
                retreat=(1-cos(bend))*s/sqrt(2.)
                rr+=sin(bend)*s+.00031*base.smooth((t-.905)/.08)
                angle-=retreat/r
                z-=retreat
            verts.append(anchor+rr*(x*cos(angle)+y*sin(angle))+d*z)
            if i and j:
                b=len(verts)-1
                faces.append((b-rows-2,b-1,b,b-rows-1))
    o=k.mesh(name,verts,faces,m['tape'],parent,smooth=True)
    mod=o.modifiers.new('Keeper thickness','SOLIDIFY')
    mod.thickness=.00045
    if fold:
        # The first surface faces out. The tinted adhesive underside shows
        # where the doubled corner lifts. A narrow cut edge catches light.
        o.data.materials.append(k.mat('Tape gum','897359',.012,.65,noise=340,bump=.00008))
        o.data.materials.append(k.mat('Tape selvedge','E3DBB9',.016,.71,noise=715,bump=.000104))
        mod.material_offset=1
        mod.material_offset_rim=2
    k._bevel(o,.00019)

def boot(k,m,p,d,parent):
    """Stepped gland with five compressed ribs and a small lock ring."""
    turn(k,m,'Plug flange',p,d,[(-9,9.8,'cuff'),(-8.6,10.4,'cuff'),(-4,10.43,'cuff'),
        (-3.71,10.5,'alloy'),(-3.38,11,'alloy'),(-1.54,11,'alloy'),
        (-1.33,10.18,'toe'),(1.4,10.18,'toe')],parent,28)
    turn(k,m,'Lock nut',p,d,[(.03,10.22,'nut','hex'),(.58,11.43,'nut','hex'),
        (5.7,11.43,'nut','hex'),(6.12,10.34,'nut','hex'),(6.16,8.45,'toe')],parent,18)
    profile=[(5,8.06,'rubber'),(7.1,8.05,'rubber'),(8.1,7.71,'rubber')]
    for i in range(5):
        h=8.9+i*3.18
        r=7.36-i*.58
        profile.extend([(h,r-.68,'rubber'),(h+.31,r-.23,'rubber'),(h+.71,r,'rubber'),
                        (h+1.72,r-.01,'rubber'),(h+2.27,r-.37,'rubber'),(h+2.48,r-.8,'rubber')])
    profile.extend([(26.52,4.45,'rubber'),(26.89,4.07,'rubber'),(27.01,3.49,'toe')])
    turn(k,m,'Strain relief',p,d,profile,parent,24)

def eyelet(k,m,p,r,axis,parent):
    q=axis.to_track_quat('Z','Y')
    k.tube('Swaged eye',[p+q@V((r*cos(tau*i/28),r*sin(tau*i/28),0)) for i in range(28)],
           .00124,m['alloy'],parent,True,2)

def clip_backing(k,m,win):
    """A shallow channel under the soft headliner carries tension back to
    the rigid face above panel 2. Mask the bare cut at the socket end."""
    root=V((CLIP.x,CLIP.y,5.539))
    back=base.PANEL[2][0][1]-.082-CLIP.y
    length=.016-back
    at=root+Y*(.016-length*.5)
    k.box('Keeper backing',at-Z*.0059,(.031,length,.0023),m['body'],win,bevel=.00106)
    for s in (-1,1):
        k.box('Keeper hem',at+X*(.0146*s)-Z*.003,(.0021,length,.0069),
              m['brushed'],win,bevel=.00091)
    k.box('Socket pad',root-Y*.002-Z*.0029,(.041,.045,.0056),m['rubber'],win,bevel=.0024)

def eye_mount(k,m,carrier,n,a):
    """Tie the eye to the solid case, clear of both the removable back and
    the moving jaw. The projecting shoulder carries the wire load."""
    x=n.cross(Z).normalized()
    t=x.cross(n)
    p=V(base.DAC)+x*.0394+n*.085-t*.035
    d=(a-p).normalized()
    turn(k,m,'Safety lug',p,d,[(-1.5,3.68,'hardware'),(2.2,4.09,'body'),
        (4.5,4.09,'body'),(5.28,4.04,'body'),(5.95,3.88,'brushed'),
        (8.74,3.8,'nut','hex'),(9.21,3.53,'nut'),(9.21,3.13,'cuff')],carrier,24)
    k.rod('Wire eye base',p+d*.007,a,.00263,m['hardware'],carrier,n=24,r2=.00255)
    k.rod('Wire eye swage',a-.0088*d,a-.0018*d,.00414,m['brushed'],carrier,n=24,r2=.00456)
    eyelet(k,m,a,.0048,Y,carrier)

def attachments(k,m,win,n,carrier):
    # The overhead lug remains at the common LEAD_CLIP datum.
    clip_backing(k,m,win)
    turn(k,m,'Brow keeper',CLIP,Z,[(57,10,'cuff'),(64,11,'cuff'),(65,12.7,'alloy'),
        (68,13.4,'alloy'),(69,18.4,'body'),(72,19,'body'),(82,19,'body')],win)
    k.box('Clip shank',CLIP+Z*.035,(.019,.014,.063),m['brushed'],win,(0,0,-.12),.0026)
    for s in (-1,1):
        k.box('Keeper ear',CLIP+Z*.012+Y*(s*.009),(.018,.004,.031),m['body'],win,(0,0,-.15),.00184)
    p=CLIP+Z*.017
    turn(k,m,'Clevis bolt',p,Y,[(-14,3.65,'cuff'),(11,3.65,'cuff'),(11.55,5.68,'nut','hex'),
        (14.33,5.69,'nut','hex'),(15.14,4.63,'nut'),(15.2,3.03,'toe'),(15.44,2.79,'alloy')],win,18)
    k.box('Clevis slot',p+Y*.01544,(.005,.00027,.00095),m['toe'],win,(0,-.21,0),.000105)
    d=-tangent(INNER,1.)
    turn(k,m,'Lead keeper',CLIP,d,[(-8,8.74,'hardware'),(-6,9.76,'hardware'),
        (8,9.8,'hardware'),(11.7,9.2,'hardware'),(12.6,7.9,'rubber'),
        (13.2,7.4,'rubber'),(18.1,5.18,'rubber'),(19,4.44,'rubber')],win,34)
    tape(k,m,'Tape keeper',CLIP+d*.0043,d,win,True)
    # T-junction clips to camera top shoulder. Both guides terminate inside it.
    swivel=V(base.DAC)+V((.019,-.006,.029))
    k.rod('Swivel',swivel,JACK,.0138,m['hardware'],carrier,n=24)
    k.ball('Insulator',JACK,.0126,m['rubber'],carrier,n=24)
    boot(k,m,JACK,tangent(INNER,0.),carrier)
    h=tangent(OUTER,0.)
    k.rod('Return collar',JACK,JACK+h*.013,.0073,m['rubber'],carrier,n=22,r2=.00472)
    # Outboard end lands in the sidewall receptacle.
    turn(k,m,'Socket',PLUG,n,[(-88,13.2,'frame'),(-74,14.88,'frame'),(-27,14.89,'body'),
        (-22,15.6,'body'),(-20,16.2,'hardware'),(-17,14.61,'hardware'),
        (-5,11.8,'hardware'),(2,11.83,'hardware'),(5,10.12,'hardware')],win,24)
    d=-tangent(OUTER,1.)
    tape(k,m,'Tape keeper',PLUG-d*.012,d,win,False)
    boot(k,m,PLUG,d,win)
    # The safety wire is independent of the cable so takes a shorter route.
    a,z=LANYARD[0],LANYARD[-1]
    eye_mount(k,m,carrier,n,a)
    eyelet(k,m,z+Z*.002,.0055,Y,win)
    k.rod('Clip eye',z+Z*.005,CLIP,.00248,m['cuff'],win,n=16)
    path=[bezier(LANYARD,j/SAFETY_STEPS) for j in range(SAFETY_STEPS+1)]
    wire=k.tube('Safety lanyard',path,.00126,m['hardware'],win,res=3)
    safety_line(wire,path)
    for p,j,eye,parent in ((a,4,a,carrier),(z,-3,z+Z*.002,win)):
        # Aim down the real chord of the wire inside the fitting, not the
        # tangent at its tip. The crimp then covers it even at full travel.
        end_fork(k,m,p,eye,(path[j]-p).normalized(),parent)

def end_fork(k,m,p,eye,h,parent):
    # Concentric jaws and a swaged neck. The clevis pin seats in the
    # existing eye, kept captive by the two opposing return plates.
    turn(k,m,'Wire crimp',p,h,[(5.97,1.9,'toe'),(6.20,2.48,'zinc'),
        (6.57,2.58,'brushed'),(7.65,2.57,'brushed'),(8.04,2.34,'zinc'),
        (8.53,2.26,'zinc','hex'),(12.03,2.24,'zinc','hex'),(12.41,2.55,'tin'),
        (12.79,2.55,'tin'),(13.09,2.43,'hardware'),(13.35,2.12,'hardware'),
        (13.43,1.52,'toe')],parent,18)
    turn(k,m,'Wire pin',eye,Y,[(-3.11,1.99,'cuff'),(-2.86,2.27,'cuff'),
        (-1.89,2.24,'cuff'),(-1.68,1.71,'nut'),(1.8,1.71,'nut'),
        (1.96,2.46,'brushed'),(2.5,2.46,'brushed'),(2.87,2.16,'tin'),
        (2.92,1.85,'tin'),(2.94,1.21,'toe'),(2.33,.85,'toe')],parent,18)
    q=p+h*.00735
    x=Y.cross(q-eye).normalized()
    for side in (-1,1):
        v=[];f=[]
        for t,w,off in ((-.3,.9,1.93),(-.19,2.36,1.93),(0.,2.79,1.91),
                       (.19,2.74,1.89),(.65,1.98,1.85),(.93,1.88,1.79),(1.07,1.71,1.36)):
            mid=eye.lerp(q,t)+Y*(off*side*.001)
            v.append(mid+x*w*.001)
            v.append(mid-x*w*.001)
            i=len(v)-2
            if i:f.append((i-2,i-1,i+1,i))
        tab=k.mesh('Wire clevis',v,f,m['brushed'],parent,smooth=True)
        md=tab.modifiers.new('Pressed ear','SOLIDIFY')
        md.offset=0.
        md.thickness=.00096
        k._bevel(tab,.00018)
