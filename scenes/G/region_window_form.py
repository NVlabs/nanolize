"""Small turned fittings. The spindle axis is local Z. Profiles are millimetres."""
from math import cos,sin,pi,tau
from mathutils import Vector as V

def spindle(k,m,name,profile,sides=32,wear=0):
    """Array of (axial height, radius, finish[, mode]) at each tool stop.
    A finish is for the surface leading to the next ring. Facets track flats
    through the chamfers. Return mesh data so common parts can share it."""
    verts,faces,mats,slots,sharp=[],[],[],[],[]
    for j,row in enumerate(profile):
        z,r,finish=row[:3]
        mode=row[3] if len(row)>3 else ''
        if m[finish] not in mats:mats.append(m[finish])
        slot=mats.index(m[finish])
        for i in range(sides):
            a=tau*i/sides
            rr=r
            h=z
            if mode=='hex':
                # Barely cropped corners and a shallow tool knock on three nuts.
                rr=r*cos(pi/6)/cos((a%(pi/3))-pi/6)
                if i*6%sides==0:rr*=.978
                if wear and i==0:
                    rr-=wear*max(0,z-3.2)*.113
                    h-=wear*max(0,z-4.28)*.4
            if isinstance(mode,int):
                rr+=.19*cos(mode*a)
            verts.append((.001*rr*cos(a),.001*rr*sin(a),.001*h))
            if j<len(profile)-1:
                a0=j*sides+i
                a1=j*sides+(i+1)%sides
                faces.append((a0,a1,a1+sides,a0+sides))
                slots.append(mats.index(m['scuff']) if wear and mode=='hex' and z>4.23 and i in (0,sides-1) and m['scuff'] in mats else slot)
                sharp.append(mode=='hex')
        if wear and m['scuff'] not in mats:mats.append(m['scuff'])
    faces.extend((tuple(reversed(range(sides))),tuple(range(len(verts)-sides,len(verts)))))
    slots.extend((0,slot))
    sharp.extend((True,True))
    data=k._geo(name,verts,faces,None,False)
    for mat in mats:data.materials.append(mat)
    data.polygons.foreach_set('material_index',slots)
    data.polygons.foreach_set('use_smooth',[not x for x in sharp])
    return data

def turn(k,m,name,origin,axis,profile,parent,sides=32):
    p=spindle(k,m,name,profile,sides)
    q=axis.normalized().to_track_quat('Z','Y') if isinstance(axis,V) else axis
    return k._obj(name,p,origin,q,parent)
