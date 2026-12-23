"""Engraving templates for the LM keyboard. Geometric condensed capitals as
on the frosted screens, with a lighter, wider cut for the switch inserts.
Coordinates describe the *centre* of each pass on a 10-unit grid. A four
value point is a quadratic bend (control then end). No external font files.
"""
from math import sin, cos, tau
from functools import lru_cache
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

# Curves share tangents with their straight runs. x-width precedes each set
# of cuts. The pointed glyphs use flat shoulders at the baseline and crown.
R=[(0,-.5),(0,10),(3.04,10),(6,10,6,7.42),(6,4.87,3.04,4.87),(0,4.87)]
C=[(6,7.09),(6,10.15,3.02,10.15),(0,10.15,0,6.96),(0,3.01),
   (0,-.15,3.02,-.15),(6,-.15,6,2.88)]
O=[(3.1,-.15),(0,-.15,0,3.15),(0,6.80),(0,10.15,3.1,10.15),
   (6.2,10.15,6.2,6.8),(6.2,3.15),(6.2,-.15,3.1,-.15)]
S=[(5.83,7.40),(5.61,10.13,2.92,10.13),(.05,10.13,.05,7.62),
   (.05,5.73,2.88,5.13),(5.91,4.48,5.91,2.4),(5.91,-.13,2.9,-.13),
   (.07,-.13,-.12,2.66)]
NINE=[(6.05,6.92),(6.05,3.76,3.05,3.76),(0,3.76,0,6.92),
      (0,10.13,3.05,10.13),(6.05,10.13,6.05,6.92),(6.05,2.05,1.13,-.16)]
def turn(glyph):
    return [tuple((6.05 if i%2==0 else 10)-v for i,v in enumerate(q)) for q in glyph]

CUT={
' ':(2.8,),
'A':(6.65, [(-.09,-.52),(3.1,10),(3.56,10),(6.74,-.52)], [(1.02,2.95),(5.6,2.95)]),
'B':(6, [(0,4.99),(2.92,4.99),(5.75,4.99,5.75,7.53),(5.75,10,2.92,10),
         (0,10),(0,0),(3.05,0),(6.03,0,6.03,2.57),(6.03,4.99,2.92,4.99)]),
'C':(6,C),
'D':(6, [(0,10),(2.5,10),(6.02,10,6.02,6.28),(6.02,3.72),
         (6.02,0,2.5,0),(0,0),(0,10)]),
'E':(5.9, [(5.86,10),(0,10),(0,0),(5.86,0)],[(0,5.11),(4.98,5.11)]),
'G':(6.2,C[:-1]+[(6.08,-.15,6.08,3.08),(6.08,4.58),(3.25,4.58)]),
'H':(6, [(0,-.55),(0,10.55)],[(0,5.15),(6,5.15)],[(6,-.55),(6,10.55)]),
'I':(.08, [(0,-.55),(0,10.55)]),
'K':(6.2, [(0,-.55),(0,10.55)],[(0,3.32),(6,10.39)],[(2.53,6.40),(6.22,-.35)]),
'L':(5.85, [(0,10.55),(0,0),(5.85,0)]),
'M':(8.15, [(0,-.55),(0,10),(.18,10),(4.09,2.65),(7.98,10),(8.15,10),(8.15,-.55)]),
'N':(6.35, [(0,-.55),(0,10),(.14,10),(6.22,0),(6.35,0),(6.35,10.55)]),
'O':(6.2,O),
'P':(6,R),
'R':(6.1,R,[(3.15,4.87),(6.13,-.36)]),
'S':(6,S),
'T':(6.75, [(-.34,10),(7.09,10)],[(3.37,10),(3.37,-.55)]),
'U':(6.14, [(0,10.55),(0,3),(0,-.15,3.07,-.15),(6.14,-.15,6.14,3),(6.14,10.55)]),
'V':(6.6, [(-.12,10.48),(3.04,0),(3.56,0),(6.72,10.48)]),
'Y':(6.8, [(-.1,10.42),(3.4,4.76),(6.9,10.42)],[(3.4,4.76),(3.4,-.5)]),
'+':(8.4, [(0,5),(8.4,5)],[(4.2,.8),(4.2,9.2)]),
'-':(8.4, [(0,5),(8.4,5)]),
'0':(6.2,O),
'1':(3.9, [(-.32,7.72),(2.5,10),(2.5,-.43)]),
'2':(5.96, [(0,7.12),(.12,10.1,3,10.1),(5.83,10.1,5.83,7.54),
            (5.83,6.03,4.39,4.68),(.17,.64),(.17,0),(6.12,0)]),
'3':(6, [(.13,7.66),(.59,10.14,3.02,10.14),(5.72,10.14,5.72,7.62),
         (5.72,5.14,2.63,5.14),(2,5.14)],[(2.56,5.14),(6.1,5.14,6.1,2.52),
         (6.1,-.12,2.94,-.12),(.38,-.12,0,2.6)]),
'4':(7.6, [(5.56,-.44),(5.56,10),(4.98,10),(.01,3.33),(.01,2.84),(7.61,2.84)]),
'5':(6, [(5.81,10),(.8,10),(.37,5.24),(2.08,6.23,3.24,6.23),
         (6.08,6.23,6.08,3.15),(6.08,-.15,3.02,-.15),(.37,-.15,0,2.18)]),
'6':(6.05,turn(NINE)),
'7':(6.12, [(-.24,10),(6.2,10),(6.2,9.61),(2.87,4.26,1.76,-.22)]),
'8':(6.18, [(3.09,5.32),(.35,5.32,.35,7.75),(.35,10.14,3.09,10.14),
            (5.83,10.14,5.83,7.75),(5.83,5.32,3.09,5.32)],
           [(3.09,5.32),(0,5.32,0,2.57),(0,-.14,3.09,-.14),
            (6.18,-.14,6.18,2.57),(6.18,5.32,3.09,5.32)]),
'9':(6.05,NINE),
}
KERN={'AT':-.62,'AC':-.26,'LT':-.69,'TY':-.41,'RA':-.29,'TA':-.59,'ST':-.16,'TR':-.18,'LO':-.26,'PR':-.2,'GI':.04,'VE':-.27,'UP':.02,'NO':.16}

def path(points,xscale):
    a=[points[0]]
    for q in points[1:]:
        if len(q)==2:
            a.append(q)
        else:
            x,y=a[-1]
            for i in range(1,7):
                t=i/6; u=1-t
                a.append((x*u*u+2*u*t*q[0]+q[2]*t*t,y*u*u+2*u*t*q[1]+q[3]*t*t))
    return [Vector((x*xscale,z)) for x,z in a]

@lru_cache(maxsize=256)
def draw(c,weight,stretch,rounding):
    """Construct stroke outlines from their centre lines, union the cuts.
    No double faces or overlaps at junctions, including on M and R.
    """
    verts=[]; faces=[]
    def region(v):
        if sum(a.x*b.y-b.x*a.y for a,b in zip(v,v[1:]+v[:1])) < 0: v.reverse()
        faces.append(list(range(len(verts),len(verts)+len(v))))
        verts.extend(v)
    w=weight*.5
    for stroke in CUT[c][1:]:
        line=path(stroke,stretch)
        closed=(line[0]-line[-1]).length<1e-4
        if closed:line=line[:-1]
        normals=[]
        pairs=list(zip(line,line[1:]+(line[:1] if closed else [])))
        for a,b in pairs:
            v=(b-a).normalized()
            normals.append(Vector((-v.y,v.x)))
        for (a,b),n in zip(pairs,normals):
            region([a-n*w,b-n*w,b+n*w,a+n*w])
        for j,a in enumerate(line):
            if not closed and j in (0,len(line)-1):
                if rounding:
                    region([a+Vector((cos(tau*i/12),sin(tau*i/12)))*w for i in range(12)])
                continue
            n1=normals[j-1];n2=normals[j]
            if abs(n1.x*n2.y-n1.y*n2.x)<1e-5: continue
            s=-w if n1.x*n2.y>n1.y*n2.x else w
            apex=(n1+n2)/max(.55,1+n1.dot(n2))
            region([a,a+n1*s,a+apex*s,a+n2*s])
    if not verts:return [],[]
    v,_,tris,_,_,sources=delaunay_2d_cdt(verts,[],faces,1,1e-4)
    # Only retain areas inside strokes. The extra faces are counters.
    return [tuple(t) for t in v],[tuple(f) for f,s in zip(tris,sources) if s]

def transfer(vs,fs,origin):
    # Smear through the mesh by at most 27 microns. Use a smooth vector
    # field in the print plane to preserve the stroke ends and counters.
    ox,_,oz=origin
    def offset(x,y,z):
        u=(x+ox)*1000;v=(z+oz)*1000
        a=.011*sin(4.31*u+6.64*v)+.007*sin(13.771*u-9.2*v)
        b=.013*cos(6.69*u-4.73*v)+.007*sin(11.7*v+8.91*u)
        return (x+a*.001,y,z+b*.001)
    new=[offset(*pt) for pt in vs]
    # Keep the die corners fixed wherever an acute triangle could fold.
    for _ in range(12):
        fixed=True
        for i,j,k in fs:
            x,_,z=new[i]
            u,_,v=new[j]
            p,_,q=new[k]
            if (u-x)*(q-z)<=(p-x)*(v-z):
                new[i],new[j],new[k]=vs[i],vs[j],vs[k]
                fixed=False
        if fixed:return new
    return vs

def print_part(k,p,name,body,loc,mat,height,*,weight=1.68,stretch=.92,space=2.24,leading=1.31,rounding=False,depth=0):
    """Ink height is in mm. loc is a real local point, in metres."""
    scale=height/(10+weight)*.001
    vs=[];fs=[]
    lines=body.split('\n')
    for i,line in enumerate(lines):
        pens=0; rows=[]
        for j,c in enumerate(line):
            if j>0:pens+=weight+space+KERN.get(line[j-1:j+1],0)
            v,f=draw(c,weight,stretch,rounding)
            rows.append((pens,v,f))
            pens+=stretch*CUT[c][0]
        cy=((len(lines)-1)*.5-i)*height*leading*.001
        for x,v,f in rows:
            n=len(vs)
            vs.extend([((x+a-pens/2)*scale,0,(z-5)*scale+cy) for a,z in v])
            fs.extend([tuple(n+j for j in tri) for tri in f])
    if depth:
        vs=transfer(vs,fs,loc)
        # Press the perimeter into the diffuser, without duplicating
        # points from the interior of the printed face.
        boundary=set()
        for f in fs:
            for a,b in zip(f,f[1:]+f[:1]):
                if (b,a) in boundary: boundary.remove((b,a))
                else: boundary.add((a,b))
        bottom={}
        for idx in sorted({i for edge in boundary for i in edge}):
            x,y,z=vs[idx]
            bottom[idx]=len(vs)
            vs.append((x,depth*.001,z))
        fs.extend((b,a,bottom[a],bottom[b]) for a,b in sorted(boundary))
    o=k.mesh(name,vs,fs,mat,p)
    o.location=loc
    o['inscription']=body
    return o
