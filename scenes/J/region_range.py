"""J • ground beyond the landing clearing. Metres east and north of the LM.

All height changes are on the original sampled surface. Retain its vertex
order for the soil and talus passes. The only stones we resettle are the
unnamed chips in FIELD_ROCKS and FIELD_GRIT, by island and vertically only.
The S1 splice and the shadow track govern the dressing mask. The small
crest needed to screen e1–3 is behind the dust under the right bar.
SILT_RECT gives the fine-grained patch seen from low on the east side.
"""
import math
from math import cos, sin, hypot, pi, tau
import random

import bpy
import numpy as np
import base as B


WEAR_BUDGET = 28900
SEED_BOWLS = 69720
SEED_SLABS = 41174
SEED_CHIPS = 196907
SEED_SILT = 85461
SEED_FRACTURES = 796
PIT_COUNT = 1850
ERODED_PITS = ((148,.055,.174),(517,.021,.064),(1420,.0075,.022))
SEED_GROOVES = 815
SEED_GRAVEL = 331865
N_BANK_GRAINS = 552
N_BOWLS, N_SLABS, N_CHIPS, N_GROOVES = 11, 26, 60, 8
# The two long banks are split by a fine-grained trough to the south.
# x, y, exposed length at soil line, bearing from east in degrees.
SLABS = (
    (-8.24,-16.04,.253,42),(-8.02,-16.02,.094,-16),
    (-6.58,-16.18,.202,-14),(-6.76,-16.12,.107,12),
    (-7.52,-14.86,.112,159),(-6.53,-12.81,.194,-52),
    (-6.24,-11.25,.235,-142),(-6.60,-11.42,.125,8),
    (-8.52,-6.73,.203,34),(-7.71,-7.57,.127,-70),
    (-11.40,-4.92,.224,129),(-11.8,-5.21,.131,-10),
    (-13.3,-4.37,.201,24),(-6.82,-8.15,.141,171),
    (1.05,-10.11,.118,-21),(1.25,-10.03,.061,0),
    (1.82,-9.75,.107,55),(1.64,-9.63,.053,-91),
    (2.18,-7.57,.091,-22),(.71,-11.79,.073,19),
    (3.76,8.46,.291,-39),(4.32,8.45,.146,-102),
    (4.12,7.28,.183,-71),(5.29,6.32,.139,19),
    (2.67,10.0,.312,12),(-13.6,7.2,.163,113),
)
ABRADED = (0,6,14,20)
FRESH_BREAK = (0,2,6,10,14,20,24)
WORN = (1,4,7,12,18)
SPLINTERS = (3,5,8,9,13,15,17,19,22)
SHOULDERS = (0,10,20)
# x, y, radius, depth, raised rim / depth, N:S aspect. Last four small,
# partly overprinted marks interrupt larger and older walls.
SECONDARIES = (
    (-9.42,-6.28,.88,.071,.16,.91),
    (-7.37,-12.42,.71,.072,.14,1.12),
    (-8.19,-13.06,.49,.061,.075,.82),
    (-5.93,-15.97,.83,.123,.115,.86),
    (3.59,8.66,.70,.061,.11,.95),
    (5.31,7.36,.48,.069,.19,1.08),
    (-12.22,7.73,.95,.108,.13,.92),
    (-9.16,-5.56,.24,.031,.10,.86),
    (-7.09,-13.08,.28,.035,.15,.85),
    (3.02,8.47,.27,.039,.09,.98),
    (-10.59,-4.27,.31,.044,.10,.99),
)

# A once-only patch of small relief on the existing mesh. The location is
# in the site frame, never in screen space. A groove can be a fifth of the
# sampling interval of the shared grid. Height per code step is 0.078 mm.
SILT_RECT = (-8.72,-16.67, 11.52,10.08)
TEXELS = (2048,1792)
# x, y, angle from east, length, width, number of scores
GROOVES = (
    (-7.18,-14.93,65,.45,.027,4),
    (-5.78,-11.47,125,.33,.021,3),
    (-6.58,-8.53,-74,.34,.021,2),
    (-4.8,-12.18,52,.41,.024,4),
    (1.45,-10.49,-53,.28,.016,3),
    (.44,-11.77,117,.31,.021,4),
    (1.76,-8.73,73,.39,.023,3),
    (.73,-8.26,42,.24,.017,2),
)

# Small fragments weather out of the exposed shoulders, collecting just
# beyond the end of the high-density scatter already under the spacecraft.
BEDS = (
    # name, grains, x-range, y-range, diameter range
    ('South bank', 471,(-8.3,2.45),(-16.6,-7.3),(.008,.035)),
    ('Apron',      448,( .39,2.63),(-12.4,-7.23),(.006,.023)),
    ('North',      495,(1.1,5.8),(5.21,13.4),(.008,.046)),
    ('Outer lip',  164,(-15.1,-7.2),(-6.65,-3.4),(.013,.059)),
    ('Hollow',     187,(-13.5,-11.7),(-2.36,10.54),(.013,.042)),
)


def _read(seq, prop, n=1, dtype=np.int32):
    v = np.empty(len(seq)*n,dtype)
    seq.foreach_get(prop,v)
    return v.reshape((-1,n)) if n>1 else v


def _smooth(t):
    w = np.clip(t,0.,1.)
    return w*w*(3.-2.*w)


def _fade(r, a, b):
    return _smooth((b-r)/(b-a))


def _keep_clear(x,y):
    return (_smooth((np.hypot(x,y)-B.LAND_RAD-.17)/.78)
            *_smooth((np.hypot(x-B.STONE_XY[0],y-B.STONE_XY[1])-B.TALUS_RAD-.48)/1.27))


def _outside_window(x,y,z):
    # The matching view includes its left and bottom edges. Work up to
    # the sightlines but do not disturb the bed under the moving shadow.
    m = B.camera_matrix('S1',1).inverted()
    a,b,c = (p[0]*x+p[1]*y+p[2]*z+p[3] for p in m[:3])
    d = np.maximum(np.abs(a)+.595*36*c/B.LENS['S1'],
                   np.abs(b)+.54*20.25*c/B.LENS['S1'])
    return _smooth(d/.76)


def _south(x,y):
    # A gently oblique bank of fines. The old small bowls here have
    # silted up. The shoulders of the swell retain most of the debris.
    u=x+1.87-.66*(y+11.45)+.17*np.sin(y*1.6+x*.6)
    v=y+11.24
    return _fade(np.hypot(u/4.43,v/6.52),.55,1.13)


def _blur(z,axes,sigma):
    # Smooth in metres on the nonuniform grid, separable Gaussian.
    for ax in axes:
        out = np.empty_like(z)
        for i,p in enumerate(ax):
            j,k=np.searchsorted(ax,[p-3*sigma,p+3*sigma])
            w=np.exp(-.5*((ax[j:k]-p)/sigma)**2)
            out[i]=np.sum(z[j:k]*w[:,None],axis=0)/w.sum()
        z=out.T
    return z


def _gardening(x,y,z,axes):
    # Wear the shoulders of the very regular small secondaries by different
    # amounts, keeping their centres and the larger topographic undulations.
    age=.63+.15*np.sin(.52*x+.79*y)+.19*np.cos(1.67*x-.42*y+np.cos(.76*y))
    bank=_south(x,y)
    w = _fade(np.hypot((x+9.)/39.,y/36.),.65,1.)*_smooth((np.abs(y)-4.28)/2.72)
    near=_blur(z,axes,.218)
    valley=_blur(z,axes,.73)
    dz=w*age*(.68*near+.32*valley-z)
    old=_blur(z,axes,1.28)
    # The thin crescent of the filled-in bowls is still legible.
    dz+=bank*(.04*near+.26*valley+.70*old-z-dz)*.953
    # On the outer apron a few softer hollows retain little of the
    # original bright rim. Farther west the original grid is untouched.
    wide=_fade(np.hypot((x+19.)/27.,(y+15.)/16.),.52,1.)
    dz+=.67*wide*(.15*near+.56*valley+.29*old-z-dz)
    # Eroded cross-sun hollows. Leave the occasional deep and sharply
    # rimmed pit. Raise the broad north shoulder slightly to occult a
    # thin bare line behind a shadow on the distant skyline.
    apron=_smooth((y-9.5)/12.)*_fade(y,48.,71.)*_fade(np.abs(x+5.),17.,28.)
    apron*=_smooth((np.hypot(x-B.EJECTA[-1][0],y-B.EJECTA[-1][1])-4.9)/2.8)
    dz+=apron*(.48+.29*np.cos(y*.43+np.sin(.6*x)))*(.5*old+.5*valley-z-dz)
    dx=x+10.5+.085*(y-82.7)
    shoulder=np.exp(-(dx/13.84)**2-((y-82.7)/17.57)**2)
    shelf=_fade(np.hypot(dx/29.,(y-82.)/35.),.69,1.)
    softer=_blur(z,axes,2.4)
    dz+=shelf*(1.332*shoulder+.86*_fade(np.abs(y-82.),10.,30.)*(softer-z-dz))
    return dz


def _double(x,y):
    # Two scars in the older eastern lip. The newer western bowl has
    # slumped down its south face leaving a saddle in the overlapping floor.
    u,v=x-B.DOUBLE[0],y-B.DOUBLE[1]
    def spot(cx,cy,a,b,sl=0):
        return np.exp(-((u-cx+sl*(v-cy))/a)**2-((v-cy)/b)**2)
    # The western impact left an interrupted crest. Only the south arc
    # catches direct light just beside Eagle's shadow from ground level.
    radius=np.hypot((u+2.45)/3.61,(v+.02)/3.19)
    rim=radius+.024*np.sin(1.72*u+.51*v)+.012*np.sin(6.96*v-2.36*u)
    arc=_smooth((-v-1.77)/.92)*_fade(np.abs(u+1.34),1.73,3.18)
    crest=.125*np.exp(-((rim-1.07)/.104)**2)-.054*np.exp(-((rim-.87)/.165)**2)
    crest*=arc*(.83+.17*np.sin(3.2*u)+.12*np.cos(5.65*v+2.7*u))
    # The adjacent, older lip is soft, discontinuous and nearly buried.
    radius=np.hypot((u-1.64)/3.83,(v+1.)/3.10)
    thread=radius+.016*np.cos(3.57*v-1.35*u)
    crescent=.068*np.exp(-((thread-1.09)/.147)**2)*_smooth((-v-2.37)/.73)
    crescent*=_smooth((u+.94)/1.21)*_fade(u,2.13,3.18)
    return (crest+crescent+.154*spot(.15,-.21,.79,1.88,-.21)
            -.084*spot(.41,-1.67,.72,1.17,.62)
            -.068*spot(-.52,-2.67,1.12,.58,-.35)
            +.047*spot(-2.61,-2.76,1.19,.51,.57)
            -.045*spot(-3.81,-2.38,.57,.87,.42)
            +.038*spot(1.23,-3.18,.74,.82,.42)
            -.056*spot(2.12,-3.29,.95,.58,.41))


def _pits(x,y):
    rng=random.Random(SEED_BOWLS)
    dz=np.zeros_like(x)
    for cx,cy,r,h,lip,ar in SECONDARIES:
        mask=(np.abs(x-cx)<2*r)&(np.abs(y-cy)<2*r)
        a,b=(x[mask]-cx)/r,(y[mask]-cy)/(r*ar)
        p=np.arctan2(b,a)+rng.uniform(0,tau)
        d=np.hypot(a,b)*(1+.081*np.cos(3*p)+.034*np.sin(8*p)+.026*np.cos(5*p+.34))
        roll=.18+.047*np.sin(2*p)
        bottom=np.maximum(0,1-d*d)**rng.uniform(1.6,2.75)
        rim=lip*np.exp(-((d-1)/roll)**2)*(.88+.54*np.cos(p-1)+.21*np.sin(5*p))
        dz[mask]+=h*(rim-bottom)
    return dz


def _screen(x,y):
    # In the foundation the crowns of e1 to e3 just clear the sightline
    # at standing height. Thicken the existing rise, leaving the e group
    # visible from the higher window. e4 sits on its separate crater rim.
    u=x+47.67+.08*(y-28.58)
    return (.452*np.exp(-(u/2.39)**2-((y-28.58)/2.48)**4)
            *_fade(np.hypot(u/8,(y-28.15)/10),.73,1.)
            +.282*np.exp(-((x+17.52)/2.21)**2-((y-46.84)/1.7)**2)
            *_fade(np.hypot(x+17.5,y-46.84),2.5,4.8))


def _height_change(ground):
    mesh=ground.data
    xyz=_read(mesh.vertices,'co',3,np.float32)
    nx=np.flatnonzero(xyz[:,0]==xyz[0,0])[1]
    grid=xyz.reshape(-1,nx,3)
    xs,ys=grid[0,:,0],grid[:,0,1]
    i,j=np.searchsorted(xs,[-66,25])
    k,l=np.searchsorted(ys,[-40,120])
    subset=grid[k:l,i:j]
    x,y,z=subset.astype(float).transpose(2,0,1)
    mask=_keep_clear(x,y)*_outside_window(x,y,z)
    delta=_gardening(x,y,z,(ys[k:l].astype(float),xs[i:j].astype(float)))
    delta+=_double(x,y)+_pits(x,y)
    delta=delta*mask+_screen(x,y)
    delta[np.abs(delta)<1.e-6]=0.
    subset[:,:,2]+=delta
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.update()
    bpy.context.view_layer.update()
    return xs[i:j],ys[k:l],z,delta,mask


def _interpolate(ax,ay,values,x,y):
    i=np.clip(np.searchsorted(ax,x)-1,0,len(ax)-2)
    j=np.clip(np.searchsorted(ay,y)-1,0,len(ay)-2)
    a=np.clip((x-ax[i])/(ax[i+1]-ax[i]),0.,1.)
    b=np.clip((y-ay[j])/(ay[j+1]-ay[j]),0.,1.)
    return ((1-a)*((1-b)*values[j,i]+b*values[j+1,i])
             +a*((1-b)*values[j,i+1]+b*values[j+1,i+1]))


def _resettle(mesh,bed):
    # Connected islands of the two shared meshes are in contiguous runs.
    ax,ay,z,delta,mask=bed
    xyz=_read(mesh.vertices,'co',3,np.float32)
    edges=_read(mesh.edges,'vertices',2)
    ids=np.arange(len(xyz))
    reach=ids.copy()
    np.maximum.at(reach,edges.min(axis=1),edges.max(axis=1))
    end=np.flatnonzero(np.maximum.accumulate(reach)==ids)+1
    start=np.r_[0,end[:-1]]
    n=end-start
    centers=np.add.reduceat(xyz[:,:2].astype(float),start,axis=0)/n[:,None]
    x,y=centers.T
    def sample(data):
        return _interpolate(ax,ay,data,x,y)
    # Keep any islands crossing the PRESS or GRIT boundaries in place.
    owned=np.minimum.reduceat(_keep_clear(xyz[:,0],xyz[:,1]),start)
    height=np.maximum(0,np.maximum.reduceat(xyz[:,2],start)-sample(z))
    variation=.5+.5*np.sin(76.71*x+24.06*y)
    abrasion=(_south(x,y)*(.67+.28*variation)
            +_fade(np.hypot(x+1.17,y+7.48),.18,.55)*.79)
    # Low residue along the southeast shoulder of the double hollow.
    # Leave the upper outline broken, but keep the west rim in sight.
    abrasion+=.38*_fade(np.hypot(x+5.1,y+6.93),.29,.85)
    # On the old flank of the southern hollow, the regolith buries
    # the toes in patches, leaving occasional entire blocks exposed.
    apron=_fade(np.hypot((x+12.5)/17.,(y+11.41)/9.4),.5,1.)
    apron*=_smooth((-y-3.8)/2.82)*_smooth((-x-3.1)/3.5)
    abrasion+=apron*(.17+.62*_smooth((variation-.21)/.59))
    # The large rock just beyond the contact patch catches a hard
    # sideways shadow. It lies wholly outside the limit even at its toe.
    # Tuck the lower block deeper into the fines around its buried end.
    local_weight=sample(mask)
    wear=np.minimum(.946,abrasion)*np.maximum(
        local_weight,_fade(np.hypot(x+1.17,y+7.48),.14,.49))
    settle=sample(delta)-height*wear
    inside=(owned>0)&(x>=ax[0])&(x<=ax[-1])&(y>=ay[0])&(y<=ay[-1])
    settle[~inside]=0.
    # On a twisted quad the bilinear bed used by the shared scatter can
    # be above the actual triangles. Check a low point of each moved
    # island against those triangles and seat any loose toes in the silt.
    bottom=np.minimum.reduceat(xyz[:,2],start)
    foot=np.flatnonzero(xyz[:,2]==np.repeat(bottom,n))
    foot=foot[np.searchsorted(foot,start)]
    ground=B.ob(B.GROUND)
    for j in np.flatnonzero(settle):
        px,py,pz=xyz[foot[j]]
        hit,pt,_,_=ground.ray_cast((px,py,150.),(0,0,-1))
        if hit:
            settle[j]=min(settle[j],pt.z-pz-.0012)
    # Soften the facet transitions of the larger shared ejecta only in the
    # dressed zones. Retain the angular perimeter, especially at low Sun.
    if mesh==B.ob(B.FIELD_ROCKS).data:
        soften=(n>=38)&(local_weight>.65)&inside
        smooth=np.repeat(soften,n)
        corners=_read(mesh.loops,'vertex_index')
        first=_read(mesh.polygons,'loop_start')
        mesh.polygons.foreach_set('use_smooth',smooth[corners[first]])
    xyz[:,2]+=np.repeat(settle,n)
    mesh.vertices.foreach_set('co',xyz.ravel())
    mesh.update()
    if mesh==B.ob(B.FIELD_ROCKS).data:
        _weathered(mesh,xyz,start,end,centers,owned)


def _weathered(mesh,xyz,start,end,centers,owned):
    """Selected field blocks retain their original aspect and location.
    Add one row of support geometry. Let broken shoulders and chipped
    corners cut the silhouettes instead of the five-sided block tops."""
    import bmesh
    x,y=centers.T
    z=np.maximum.reduceat(xyz[:,2],start)
    low=np.minimum.reduceat(xyz,start,axis=0)
    high=np.maximum.reduceat(xyz,start,axis=0)
    span=(high-low).max(axis=1)
    radius=np.hypot(x,y)
    local=(radius<=114)&(owned>.2)&(_outside_window(x,y,z)>.995)
    # Use the largest projected apparent diameters seen by the three lenses.
    def pixels(sid,f):
        m=B.camera_matrix(sid,f).inverted()
        a,b,c=(row[0]*x+row[1]*y+row[2]*z+row[3] for row in m[:3])
        length=np.maximum(.1,-c)
        u=a*B.LENS[sid]/length/36
        v=b*B.LENS[sid]/length/20.25
        return np.where((c<0)&(np.abs(u)<.512)&(np.abs(v)<.51),
                      (3840./36)*span*B.LENS[sid]*np.hypot(1.,a/length)/length,0.)
    priority=np.maximum.reduce((pixels('S6',1),.79*pixels('S1',211),.37*pixels('S3',39)))
    # Concentrate on the coarser blocks.
    priority*=np.where((end-start)<38,1.28,1.)
    ranking=np.flatnonzero(local&(priority>14.))
    ranking=ranking[np.argsort(-priority[ranking])]
    # Triangulated closed stones have 2V-4 faces, plus three times that
    # for a single split. Upper bound includes triangulating the caps.
    costs=(2*(end-start)-4)*3+np.where((end-start)<38,14,0)
    ids=ranking[np.cumsum(costs[ranking])<=WEAR_BUDGET]
    if not len(ids):return
    before=len(mesh.polygons)
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    live=[]
    for j in ids:
        live.extend(bm.verts[i] for i in range(int(start[j]),int(end[j])))
    polys=sorted({f for v in live for f in v.link_faces if len(f.verts)>3},key=lambda f:f.index)
    if polys:
        bmesh.ops.triangulate(bm,faces=list(polys))
    bm.edges.index_update()
    edges={e for v in live for e in v.link_edges}
    bmesh.ops.subdivide_edges(bm,edges=sorted(edges,key=lambda e:e.index),cuts=1,use_grid_fill=True)
    from mathutils.noise import noise
    from mathutils import Vector
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    groups=[]
    for j in ids:
        # The original vertices were not deleted. Follow only their own
        # connected island across the new cuts.
        entry=bm.verts[int(start[j])]
        if (entry.co-Vector(xyz[start[j]])).length > .00001: raise ValueError("changed island order")
        island={entry}
        stack=[entry]
        while stack:
            v=stack.pop()
            for e in v.link_edges:
                other=e.other_vert(v)
                if other not in island:
                    island.add(other)
                    stack.append(other)
        groups.append(sorted(island,key=lambda v:v.index))
    all_verts=[v for group in groups for v in group]
    for strength in (.46,.37):
        bmesh.ops.smooth_vert(bm,verts=all_verts,factor=strength,
                             use_axis_x=True,use_axis_y=True,use_axis_z=True)
    for j,group in zip(ids,groups):
        sz=float(span[j])
        center=Vector((x[j],y[j],(low[j,2]+z[j])*.5))
        rot=math.fmod(j*2.3999632,tau)
        for v in group:
            t=(v.co-center)/sz
            u=t.x*cos(rot)+t.y*sin(rot)
            g=t.x*sin(rot)-t.y*cos(rot)
            d=noise((u*4.6,g*4.6,t.z*4.6+j*.01))
            # An old oblique cut on one shoulder, less rounding lower down.
            notch=max(0.,u+.32*t.z-.18)*max(0.,1.-4.45*abs(g+.17*t.z+.012))
            v.co+=sz*t*(.12+.123*d-.88*notch)
            for face in v.link_faces:face.smooth=True
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print('RANGE refined',len(ids),'stones adding',len(mesh.polygons)-before,'faces')


class _Deposit:
    """Batch static islands of like scale. Store a point value for the
    different amounts of intact dusty rind, including inside the fractures."""
    def __init__(self):
        self.points=[]
        self.faces=[]
        self.rind=[]

    def add(self,coords,faces,rind):
        start=len(self.points)
        self.faces.extend((faces+start).tolist())
        self.points.extend(coords.tolist())
        self.rind.extend(rind.tolist())

    def link(self,collection,label,ground,mat,smooth=True):
        name='RANGE_'+label
        mesh=bpy.data.meshes.new(name+' mesh')
        mesh.from_pydata(self.points,[],self.faces)
        mesh.materials.append(mat)
        attr=mesh.attributes.new('RANGE_Rind','FLOAT','POINT')
        attr.data.foreach_set('value',np.asarray(self.rind,np.float32))
        if smooth:
            mesh.polygons.foreach_set('use_smooth',np.ones(len(self.faces),np.bool_))
        mesh.update()
        ob=bpy.data.objects.new(name,mesh)
        collection.objects.link(ob)
        ob.parent=ground
        return ob


def _basalt():
    mat=B.ob(B.FIELD_ROCKS).data.materials[0].copy()
    mat.name='RANGE_Fractured basalt'
    N=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=N.get('Principled BSDF')
    original=p.inputs['Base Color'].links[0].from_socket
    powder=N.new('ShaderNodeAttribute')
    powder.attribute_name='RANGE_Rind'
    powder.location=(-175,76)
    # A pitted, powdery top is lighter and less polished. The dark broken
    # interior retains only a trace of very small reflective grains.
    tint=N.new('ShaderNodeVectorMath')
    tint.operation='SCALE'
    tint.location=(254,347)
    link(original,tint.inputs[0])
    link(powder.outputs['Fac'],tint.inputs['Scale'])
    link(tint.outputs[0],p.inputs['Base Color'])
    rough=N.new('ShaderNodeMapRange')
    rough.location=(179,15)
    rough.inputs['From Max'].default_value=2.7
    rough.inputs['To Min'].default_value=.70
    rough.inputs['To Max'].default_value=.97
    link(powder.outputs['Fac'],rough.inputs['Value'])
    link(rough.outputs[0],p.inputs['Roughness'])
    for node in N:
        if node.type=='BUMP':
            node.inputs['Strength'].default_value*=.73
    return mat


def _directions(n,cache):
    # One watertight cube projected radially. Shared edge vertices and
    # outward winding at each of the six faces, no singularity at the poles.
    if n in cache:
        return cache[n]
    lookup={}
    faces=[]
    for axis in range(3):
        for sign in (-1,1):
            grid=np.empty((n+1,n+1),np.int32)
            for i in range(n+1):
                for j in range(n+1):
                    p=(sign*n,2*i-n,2*j-n)
                    q=p[-axis:]+p[:-axis] if axis else p
                    grid[i,j]=lookup.setdefault(q,len(lookup))
            for i in range(n):
                for j in range(n):
                    face=(grid[i,j],grid[i+1,j],grid[i+1,j+1],grid[i,j+1])
                    faces.append(face if sign>0 else face[::-1])
    cache[n]=np.array(tuple(lookup),float)/n,np.array(faces,np.int32)
    return cache[n]


def _block(batch,cx,cy,w,yaw,n,rng,cache,index=-1):
    # Clip a weathered block by a handful of oblique fracture planes, then
    # abrade and spall the rims. Every fracture runs clear down into the bed.
    U=rng.uniform
    chip=index<0
    dirs,faces=_directions(n,cache)
    rays=dirs+np.random.default_rng(rng.getrandbits(32)).uniform(-.38/n,.38/n,dirs.shape)
    rays/=np.linalg.norm(rays,axis=1)[:,None]
    a,b,c=rays.T
    power=U(2.65,4.6) if index in WORN else U(4.2,8.6)
    d=np.sum(np.abs(rays)**power,axis=1)**(1/power)
    cut=np.zeros_like(a)
    # Hard upper surface, occasional conchoidal break along one margin.
    planes=[(U(-.31,.31),U(-.43,.37),U(1.08,1.30))]
    for j in range(rng.randint(6,11)):
        theta=tau*j/7+U(-.43,.57)
        k=U(.79,1.26)
        planes.append((k*cos(theta),k*sin(theta),U(-.59,.72)))
    for nx,ny,nz in planes:
        e=a*nx+b*ny+c*nz
        d=np.maximum(d,e)+.25*np.maximum(0,.092-np.abs(d-e))**2/.092
    if index in ABRADED:
        e=a*.76+c*.83+b*.12
        d=np.maximum(d,e)+.25*np.maximum(0,.38-np.abs(d-e))**2/.38
    if index in FRESH_BREAK:
        e=-.86*a+.44*b+.96*c
        cut=_smooth((e-d+.15)*5.3)
        d=np.maximum(d,e)
    x,y,z=rays.T/d
    phase=U(0,18)
    seam=y+.38*x+.17*z+U(-.22,.18)+.032*np.sin(11*x+phase+5*z)
    gap=np.exp(-(seam/.103)**2)*_smooth((z+.1)*2.9)*_smooth((.82-x)*.82)
    noise=(.041*np.sin(3.1*x+2.5*y+phase)*np.cos(5.4*z+x)
           +.029*np.sin(7*y-6.1*x+phase)*np.cos(9.71*x-6*z+phase)
           +.019*np.cos(13.61*y+6*z+phase)*np.sin(14.1*z+11.3*x))
    if index in WORN:
        noise*=.46
    if index in FRESH_BREAK:
        noise-=gap*.19
        cut=np.maximum(cut,gap)
    if index in SHOULDERS:
        bitten=_smooth((x+.4*z-.3)*2.)
        noise-=bitten*.113*(.85+.56*np.sin(12*y+phase)+.14*np.cos(19*z+11*y))
    co=rays*(1/d+noise)[:,None]
    r=.5*w
    skinny=index in SPLINTERS
    thick=U(.25,.38) if skinny else U(.38,.87)
    depth=U(.31,.66) if chip else U(.33,.59)
    slope1,slope2=U(-.20,.21),U(-.22,.22)
    X=r*(co[:,0]+co[:,2]*U(-.23,.19))
    Y=r*thick*(co[:,1]+co[:,2]*U(-.17,.24))
    theta=yaw*pi/180.
    px=cx+X*cos(theta)-Y*sin(theta)
    py=cy+X*sin(theta)+Y*cos(theta)
    cz=B.height(cx,cy)
    hx=.5*(B.height(cx+r,cy)-B.height(cx-r,cy))/r
    hy=.5*(B.height(cx,cy+r)-B.height(cx,cy-r))/r
    pz=r*depth*(co[:,2]+slope1*co[:,0]+slope2*co[:,1])
    height=w*(U(.037,.074) if skinny else U(.105,.234) if not chip else U(.096,.278))
    pz+=cz+height-pz.max()+.76*(hx*(px-cx)+hy*(py-cy))
    dust=_smooth(z*.95+.39)
    rind=(.81+.94*dust+noise*.84)*U(.82,1.21)
    rind*=1.-cut*.71
    if index in ABRADED:
        rind+=.21*_smooth((x+.4*z-.46)*2.)
    batch.add(np.column_stack((px,py,pz)),faces,rind)


def _slabs(collection,ground,mat,cache):
    rng=random.Random(SEED_SLABS)
    blocks=_Deposit()
    for i,(x,y,w,yaw) in enumerate(SLABS):
        n=19 if i in FRESH_BREAK else 11 if i in SPLINTERS else 15
        _block(blocks,x,y,w,yaw,n,rng,cache,i)
    blocks.link(collection,'Banks • slabs in fines',ground,mat)


def _chips(collection,ground,mat,cache):
    rng=random.Random(SEED_CHIPS)
    spalls=_Deposit()
    sites=list(SLABS)
    for j in range(N_CHIPS):
        idx=rng.choice(SHOULDERS) if j<18 else rng.randrange(N_SLABS)
        cx,cy,length,yaw=SLABS[idx]
        w=(.10+.24*rng.random()**2.8)*length
        for _ in range(60):
            a=(yaw*pi/180.+rng.uniform(-1.12,1.12)) if j<18 else rng.uniform(0,tau)
            r=length*rng.uniform(.59,1.16 if j<18 else 2.83)
            x,y=cx+r*cos(a),cy+r*sin(a)
            if _keep_clear(x,y)<=0:continue
            if any(hypot(x-u,y-v)<.57*(w+s) for u,v,s,_ in sites):continue
            if not _outside_window(x,y,B.height(x,y)):continue
            break
        else:
            raise ValueError(('no space for spall',j))
        sites.append((x,y,w,yaw))
        _block(spalls,x,y,w,yaw+rng.uniform(-88,116),rng.choice((4,5,6,7)),rng,cache)
    spalls.link(collection,'Bedding • worn spalls',ground,mat)
    return sites


def _marks():
    """Short parallel scores in the silt and overlapping pinprick impacts.

    A single, embedded data image. R is height, G is the albedo of loose
    dust in the tiny pits, B the concentration of powder around them.
    No texture coordinates are added to the site mesh.
    """
    x0,y0,w,h=SILT_RECT
    nx,ny=TEXELS
    step=w/nx
    df=np.zeros((ny,nx,3),np.float32)
    def area(cx,cy,r):
        i0=max(0,int((cx-x0-r)/step))
        j0=max(0,int((cy-y0-r)/step))
        i1=min(nx,int((cx-x0+r)/step)+1)
        j1=min(ny,int((cy-y0+r)/step)+1)
        dx=(np.arange(i0,i1,dtype=np.float32)[None,:]+.5)*step+x0-cx
        dy=(np.arange(j0,j1,dtype=np.float32)[:,None]+.5)*step+y0-cy
        return df[j0:j1,i0:i1],dx,dy
    rng=random.Random(SEED_GROOVES)
    U=rng.uniform
    def score(cx,cy,a,length,width,wear):
        patch,x,y=area(cx,cy,.64*length+.04)
        u=(x*cos(a)+y*sin(a))*2/length
        v=(-x*sin(a)+y*cos(a))*2/width
        v+=U(-.27,.27)*u*u+.063*np.sin(11*u+a)
        v*=1+.097*np.sin(7*u+a)
        shell=np.exp(-((np.abs(v)-1.29)/.55)**2)
        taper=_fade(np.abs(u),.43,1.)*(.82+.18*np.cos(4*u))*(.87+.13*np.cos(22*u+a))
        cut=(shell*.19-np.exp(-v*v*1.9))*taper*wear
        patch[:,:,0]+=cut*width*7.65
        patch[:,:,1]+=cut*.051
    for k,(cx,cy,bearing,length,width,count) in enumerate(GROOVES):
        alpha=bearing*pi/180.
        for i in range(count):
            d=(i-(count-1)*.5)*width*U(1.88,3.13)
            v=U(-.19,.12)*length
            score(cx-d*sin(alpha)+v*cos(alpha),cy+d*cos(alpha)+v*sin(alpha),
                  alpha+U(-.061,.061),length*U(.63,1.01),width*U(.75,1.06),U(.56,1.1))
        # A shorter cross-cut interrupts each of six sets of scores.
        if k<6:
            score(cx+.013,cy-.019,alpha+U(.69,1.24),length*.71,width*1.04,.9)
    rng.seed(SEED_SILT)
    for count,low,high in ERODED_PITS:
        for _ in range(count):
            radius=low+(high-low)*rng.random()**2
            cx,cy=U(x0+.18,x0+w-.18),U(y0+.19,y0+h-.19)
            patch,x,y=area(cx,cy,1.74*radius)
            a=U(-.27,.27)
            u=(x+y*a)/radius
            v=(y-a*x)*U(.77,1.26)/radius
            d=np.hypot(u,v)
            phi=U(0,tau)
            d+=.071*np.sin(4.*u+phi)*np.sin(5.*v-phi)
            age=U(.13,1.)**1.4
            rim=np.exp(-((d-.93)/U(.187,.44))**2)*(.23+.14*np.sin(u*5.1+v*2.31+phi))
            well=_fade(d,.0,1.01)
            relief=rim-well
            patch[:,:,0]+=relief*age*min(.41,radius*5.3)
            patch[:,:,1]+=(rim*U(.20,.4)-well*U(.02,.19))*age
            patch[:,:,2]+=relief*age*.27
    rng=np.random.default_rng(SEED_SILT)
    # Broken patches of coarser and finer grains at the detection limit.
    def smooth_noise(n,amp):
        gy,gx=int(math.ceil(ny/n)),int(math.ceil(nx/n))
        noise=rng.uniform(-amp,amp,(gy+1,gx+1)).astype(np.float32)
        x=np.arange(nx,dtype=np.float32)/n
        y=np.arange(ny,dtype=np.float32)/n
        i,j=x.astype(np.int32),y.astype(np.int32)
        a,b=_smooth(x-i).astype(np.float32),_smooth(y-j).astype(np.float32)[:,None]
        rows=noise[:,i]*(1-a)+noise[:,i+1]*a
        return (1.-b)*rows[j]+b*rows[j+1]
    field=smooth_noise(148,.78)+smooth_noise(47,.45)
    patches=smooth_noise(12,.23)
    granular=rng.normal(0.,.16,(ny,nx)).astype(np.float32)
    chunks=smooth_noise(2.57,.22)+smooth_noise(4.3,.13)+granular*.26
    peaks=np.maximum(0,chunks-.175)
    df[:,:,0]+=(.070*chunks+.045*patches+.095*granular+.76*peaks)*(.75+.61*field)
    df[:,:,1]+=(.41*chunks+.29*patches+.62*granular+1.07*peaks)*(.87+.46*field)
    df[:,:,2]+=.27*field+.3*patches
    # Basalt-rich pockets on the outside of the old scar. Each is
    # associated with a positive grain or a shallow broken depression.
    pockets=np.clip(.42+.76*field+.63*patches,.0,1.)
    flecks=np.maximum(-chunks*.71-granular*.65-.09,0.)
    df[:,:,1]-=flecks*1.64*pockets
    df[:,:,0]+=flecks*.23*pockets
    # Unresolved fracture pits, 1–4 cm across. Some are almost filled in.
    blips=random.Random(SEED_FRACTURES)
    for _ in range(PIT_COUNT):
        r=blips.uniform(.008,.022)
        cx=blips.uniform(x0+.20,x0+w-.20)
        cy=blips.uniform(y0+.20,y0+h-.20)
        patch,x,y=area(cx,cy,r*1.62)
        k=blips.uniform(-.23,.25)
        a=(x+k*y)/r
        b=(y-k*x)*blips.uniform(.78,1.37)/r
        d=np.hypot(a,b)
        wear=blips.uniform(.14,.93)
        rim=np.exp(-((d-.94)/.35)**2)
        well=_fade(d,.38,1.01)
        patch[:,:,0]+=wear*(rim*.066-well*.16)
        patch[:,:,1]+=wear*(rim*.079-well*.38)
    falloff=_smooth(np.minimum(np.arange(nx),np.arange(nx)[::-1])/88.)[None,:]*_smooth(
        np.minimum(np.arange(ny),np.arange(ny)[::-1])/88.)[:,None]
    pixels=np.ones((ny,nx,4),np.float32)
    pixels[:,:,:3]=np.clip(.5+df*falloff[:,:,None],0.,1.)
    im=bpy.data.images.new('RANGE_Impacts and scores',nx,ny,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(pixels.ravel())
    im.update()
    im.pack()
    return im


def _fines(ground,bed):
    """Add a feathered, private copy of the shared silt on selected faces.
    Leave slot zero intact for all other builders and the matched window."""
    ax,ay,z,delta,mask=bed
    m=ground.data
    mat=m.materials[0].copy()
    mat.name='RANGE_Quiet fines'
    tree=mat.node_tree
    link=tree.links.new
    def node(kind,px,py):
        nd=tree.nodes.new('ShaderNode'+kind)
        nd.location=(px,py)
        return nd
    def mathop(kind,a,b,px,py):
        nd=node('Math',px,py)
        nd.operation=kind
        for sock,val in zip(nd.inputs,(a,b)):
            if isinstance(val,(float,int)):sock.default_value=val
            else:link(val,sock)
        return nd.outputs[0]
    p=tree.nodes['Principled BSDF']
    oldcolor=p.inputs['Base Color'].links[0].from_socket
    oldnormal=p.inputs['Normal'].links[0].from_socket
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    pos=tex.outputs['Object']
    scale=node('VectorMath',-998,1251)
    scale.operation='MULTIPLY_ADD'
    x,y,w,h=SILT_RECT
    scale.inputs[1].default_value=(1./w,1./h,0.)
    scale.inputs[2].default_value=(-x/w,-y/h,0.)
    link(pos,scale.inputs[0])
    marks=node('TexImage',-746,1287)
    marks.image=_marks()
    marks.interpolation='Linear'
    marks.extension='EXTEND'
    link(scale.outputs[0],marks.inputs[0])
    split=node('SeparateColor',-369,1287)
    link(marks.outputs[0],split.inputs[0])
    relief,albedo,dust=split.outputs[:3]
    wear=node('Attribute',-451,871)
    wear.attribute_name='RANGE_Gardened'
    weight=wear.outputs['Fac']
    # This broad-scale and mesoscopic density helps the raked ground
    # maintain detail between the nearest stones at the print resolution.
    # Let fine fracture relief replace part of the larger rippled bump.
    # Keep the original strength exactly at the blend boundary.
    for n in list(tree.nodes):
        if n.type!='BUMP':continue
        height=n.inputs['Height'].links[0].from_node
        if height.type!='TEX_NOISE' or height.inputs['Scale'].default_value!=5.:continue
        strength=n.inputs['Strength'].default_value
        t=mathop('MULTIPLY',weight,-strength*.65,-341,-1713)
        t=mathop('ADD',t,strength,-121,-1696)
        link(t,n.inputs['Strength'])
    change=mathop('SUBTRACT',albedo,.502,-99,1231)
    mod=mathop('MULTIPLY',change,1.53,124,1231)
    tint=mathop('MULTIPLY',mod,weight,357,1231)
    factor=mathop('ADD',1.,tint,578,1231)
    add=node('VectorMath',790,1252)
    add.operation='SCALE'
    link(oldcolor,add.inputs[0])
    link(factor,add.inputs['Scale'])
    bump=node('Bump',764,736)
    link(weight,bump.inputs['Strength'])
    bump.inputs['Distance'].default_value=.020
    link(relief,bump.inputs['Height'])
    link(oldnormal,bump.inputs['Normal'])
    change=mathop('SUBTRACT',dust,.502,-97,926)
    rough=mathop('MULTIPLY',change,.32,131,926)
    rough=mathop('MULTIPLY',rough,weight,357,926)
    rough=mathop('ADD',rough,.88,578,926)
    p.location=(1120,604)
    tree.nodes['Material Output'].location=(1451,618)
    link(add.outputs[0],p.inputs['Base Color'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(rough,p.inputs['Roughness'])

    # Protect neighbouring meshes and give the material one full ring
    # of zero-weight vertices to feather into the shared normal map.
    a,b=np.meshgrid(ax,ay)
    bound=np.minimum.reduce((a-x,x+w-a,b-y,y+h-b))
    influence=mask*_smooth((bound+.045)/.26)
    _assign(ground,ax,ay,influence,'RANGE_Gardened',mat)


def _grain(batch,x,y,d,rng):
    # Light through the gaps, a few tiny straight facets. Bottom is always
    # well under the silt, even on the steeper slopes of the secondaries.
    r=d*.5
    cz=B.height(x,y)
    U=rng.uniform
    rot=U(-pi,pi)
    n=rng.choice((4,5,5,5,6,7))
    axis=U(.44,.95)
    h=r*U(.24,.73)
    lean,tilt=U(-.28,.28),U(-.14,.12)
    w=U(.31,.91)
    light=U(.94,2.16)
    start=len(batch.points)
    for i in range(n):
        a=tau*(i+U(-.26,.26))/n
        R=r*U(.76,1.19)
        p=R*cos(a)
        q=R*sin(a)*axis
        u=p*cos(rot)-q*sin(rot)
        v=q*cos(rot)+p*sin(rot)
        # A chipped midline, with a much flatter broken face above it.
        batch.points.extend(((x+u*.73,y+v*.73,cz-r*.85),
            (x+u,y+v,cz+h*U(-.31,.39)),
            (x+u*w+lean*r,y+v*w,cz+h*U(.66,1.02)+tilt*u)))
        batch.rind.extend((light*.66,light*.73,light))
        a=start+i*3
        b=start+3*((i+1)%n)
        batch.faces.extend(((a,b,b+1,a+1),(a+1,b+1,b+2,a+2)))
    batch.faces.extend((tuple(start+3*i for i in reversed(range(n))),
                        tuple(start+3*i+2 for i in range(n))))


def _gravel(collection,ground,mat,sites):
    rng=random.Random(SEED_GRAVEL)
    U=rng.uniform
    batches={'South':_Deposit(),'North':_Deposit(),'Lip':_Deposit()}
    def place(which,x,y,d):
        if hypot(x,y)<B.LAND_RAD+.102+d or hypot(x-B.STONE_XY[0],y-B.STONE_XY[1])<B.TALUS_RAD+.5+d:
            return False
        if x<-11.0 and _outside_window(x,y,B.height(x,y))<.97:
            return False
        if any(hypot(x-u,y-v)<.51*(d+s) for u,v,s,_ in sites):
            return False
        # Debris comes from a few parent masses, no regular scatter grid.
        if which=='Lip' and y>9.26 and x<-12.78:
            return False
        _grain(batches[which],x,y,d,rng)
        return True
    for name,count,xs,ys,sizes in BEDS:
        which={'North':'North','Outer lip':'Lip','Hollow':'Lip'}.get(name,'South')
        i=0
        for _ in range(count*16):
            x,y=U(*xs),U(*ys)
            zone=(.49+.28*sin(x*4.38+y*3.39)+.1*cos(x*18.2-y*5.13)
                    +.17*cos(y*7.494-x*.73+sin(y*22.4)))
            if rng.random()>zone:continue
            d=sizes[0]+(sizes[1]-sizes[0])*rng.random()**2.55
            if which=='South':
                still=float(_south(x,y))
                if rng.random()<still*.63:continue
                d*=1.-.28*still
            elif which=='North':
                if x>5.61 or (x>4.8 and y>11.):continue
            if place(which,x,y,d):
                i+=1
                if i==count:break
    i=0
    for _ in range(N_BANK_GRAINS*10):
        cx,cy,length,yaw=rng.choice(SLABS)
        theta=yaw*pi/180+U(-.96,.96)+pi*rng.randint(0,1)
        dist=length*(.55+2.3*rng.random()**2)
        x,y=cx+dist*cos(theta),cy+dist*sin(theta)
        d=U(.011,.039)*min(1.,length*6.72)
        which='Lip' if x<-9 else 'North' if y>0 else 'South'
        if place(which,x,y,d):
            i+=1
            if i==N_BANK_GRAINS:break
    for name,batch in batches.items():
        batch.link(collection,'Broken edges • '+name,ground,mat,smooth=False)


def _oblique(ground,bed):
    """At raking angles, mix in the lunar single-scattering disc function.

    Normalize to the shared response on horizontal fines. At very low phase
    angle the Sun-facing sides of soft craters wash out into the plain.
    Restrict to the shallowest sight lines on the mare. This leaves the
    much steeper descent view, near shots and the illuminated feet alone.
    """
    ax,ay,z,delta,mask=bed
    x,y=np.meshgrid(ax,ay)
    roi=(_keep_clear(x,y)*_fade(np.hypot(x,y),46.,61.)
        *_smooth((-7.3-x)/6.)*_fade(np.abs(y),24.,36.))
    m=ground.data
    mat=m.materials[0].copy()
    mat.name='RANGE_Shallow phase'
    tree=mat.node_tree
    link=tree.links.new
    p=tree.nodes['Principled BSDF']
    basecolor=p.inputs['Base Color'].links[0].from_socket
    geom=next(n for n in tree.nodes if n.type=='NEW_GEOMETRY')
    N,V=geom.outputs['Normal'],geom.outputs['Incoming']
    def create(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def calc(op,a,b,x,y):
        dot=(op=='DOT_PRODUCT')
        n=create('VectorMath' if dot else 'Math',x,y)
        n.operation=op
        for inp,v in zip(n.inputs,(a,b)):
            if isinstance(v,bpy.types.NodeSocket):link(v,inp)
            else:inp.default_value=v
        return n.outputs[1 if dot else 0]
    mu_i=calc('DOT_PRODUCT',N,B.LM_SUN,-1190,1430)
    mu_e=calc('DOT_PRODUCT',N,V,-1190,1240)
    zen=calc('DOT_PRODUCT',V,(0.,0.,1.),-1190,1050)
    denom=calc('ADD',mu_i,mu_e,-955,1440)
    denom=calc('MAXIMUM',denom,.082,-742,1440)
    flat=calc('ADD',zen,B.LM_SUN[2],-955,1240)
    ratio=calc('DIVIDE',flat,denom,-526,1440)
    ratio=calc('MINIMUM',ratio,1.59,-306,1440)
    delta=calc('SUBTRACT',ratio,1.,-86,1440)
    # Elevation taper below ~7 degrees. At the I/J splice the sightlines
    # that low are all outside the region of altered response.
    response=create('MapRange',-896,1040)
    response.interpolation_type='SMOOTHSTEP'
    for key,v in (('From Min',.024),('From Max',.137),('To Min',.86),('To Max',0.)):
        response.inputs[key].default_value=v
    link(zen,response.inputs[0])
    envelope=create('Attribute',-687,907)
    envelope.attribute_name='RANGE_Basin'
    f=calc('MULTIPLY',envelope.outputs['Fac'],response.outputs[0],-328,1060)
    gap=calc('MULTIPLY',f,delta,134,1231)
    f=calc('ADD',gap,1.,345,1231)
    tint=create('VectorMath',556,1180)
    tint.operation='SCALE'
    link(basecolor,tint.inputs[0])
    link(f,tint.inputs['Scale'])
    link(tint.outputs[0],p.inputs['Base Color'])
    p.location=(871,689)
    tree.nodes['Material Output'].location=(1202,650)
    _assign(ground,ax,ay,roi,'RANGE_Basin',mat)


def _assign(ground,ax,ay,influence,name,mat):
    # One full ring of zero weight at the edge. No change to slot zero.
    m=ground.data
    grid=_read(m.vertices,'co',3,np.float32)
    nx=np.flatnonzero(grid[:,0]==grid[0,0])[1]
    grid=grid.reshape(-1,nx,3)
    i=np.searchsorted(grid[0,:,0],ax[0])
    j=np.searchsorted(grid[:,0,1],ay[0])
    layer=np.zeros(grid.shape[:2],np.float32)
    layer[j:j+len(ay),i:i+len(ax)]=influence
    attr=m.attributes.new(name,'FLOAT','POINT')
    attr.data.foreach_set('value',layer.ravel())
    faces=_read(m.polygons,'material_index')
    inside=(layer[:-1,:-1]+layer[:-1,1:]+layer[1:,:-1]+layer[1:,1:])>0
    faces[(faces==0)&inside.ravel()]=len(m.materials)
    m.materials.append(mat)
    m.polygons.foreach_set('material_index',faces)
    m.update()


def build():
    """Dress the existing site once, leaving the common lighting and Earth intact."""
    assert (len(SLABS),len(SECONDARIES),len(GROOVES)) == (N_SLABS,N_BOWLS,N_GROOVES)
    collection=bpy.data.collections.new('RANGE')
    bpy.context.scene.collection.children.link(collection)
    ground=B.ob(B.GROUND)
    bed=_height_change(ground)
    for name in (B.FIELD_ROCKS,B.FIELD_GRIT):
        _resettle(B.ob(name).data,bed)
    bpy.context.view_layer.update()
    basalt=_basalt()
    cache={}
    _slabs(collection,ground,basalt,cache)
    sites=_chips(collection,ground,basalt,cache)
    _fines(ground,bed)
    _gravel(collection,ground,basalt,sites)
    _oblique(ground,bed)
