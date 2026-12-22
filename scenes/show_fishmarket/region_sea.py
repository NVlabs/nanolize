"""The First Weighing | SEA.  All lengths in metres, all motion baked at build.
The basin is a single L-shaped grid. Tide stores the actual sampled heights,
so the second layer (drift, corks, wash) can ride that grid between its vertices.

Edit the wave families and the density counts below, or move a drift bed.
Tide uses pairs of relative shape keys, with one pair for each frequency.
Raft combines soft pieces by type and bakes absolute keys at three-frame
intervals. Use adrift() before local vertices to move another piece with
the current. The only rigid flotsam with individual transforms is the wood.
The ragged bight beyond u=1 carries six small corks. Bilge tracks the port
waterline of BOATS[0]. Sculler samples the same tide for the swimming gull
and its bow wave. No cache, handler or driver is required at render time.
"""
from math import pi, tau, sin, cos, atan2, radians, sqrt, exp, hypot
from random import Random

import bpy
import numpy as np
import base

SEED_WAVES = 10767
SEED_LINE = 3958
SEED_WASH = 51039
SEED_DRIFT = 12901
SEED_MARKER, SEED_FEATHERS = 49712, 17023
N_FEATHERS, N_MARKER_BUBBLES = 7, 32
SMASHED = (0,1,2,4,16)
BLEACHED = (0,1,2,3,4,5,8,11,14,19,22)
N_TORN, N_LABELS = 16, 4
NAILS, BENT = (0,2,6,9,11,12,16), (0,12,16)
N_WEED, N_WOOD, N_PAPER = 23, 19, 7
N_OIL, N_DUST, N_STREAKS = 13, 8, 24
N_CLUSTERS, N_BUBBLES, N_RINGS = 115, 840, 36
N_LEAVES, N_SCALES = 19, 14
FLOAT_AT = (0., .094, .195, .356, .483, .603, .765, .88, 1.,
            1.09, 1.169, 1.315, 1.66, 1.763, 1.817)
SPLITS, REPAIRS = (0,2,4,7,10,13), (2,7,10)
KNOTS, TAILS = (.145,.305,.704,.93,1.599,1.876), (.09,.323,.71,.958,1.257,1.85)
Z, EDGE, END = base.SEA_Z, base.EDGE_X, base.END_Y
WX, WY = base.WIND[:2]
WIND_ANGLE = atan2(WY, WX)
FPS = 24.
# Spectrum: wavelength, crest limit, heading relative to wind, angular scattering.
# Swell through the entrance, ricochets, short wind waves.
SWELL = ((4.91,.020,-55,29), (3.17,.014,-36,46))
RETURN = ((2.02,.010,111,35), (1.24,.0086,33,45), (.826,.0072,-28,40))
SHEAR = ((.524,.0051,-4,50), (.339,.0039,51,31), (.216,.0023,4,37), (.162,.00125,59,36))
BANDS = SWELL + RETURN + SHEAR

# Inshore eddies and the run of wrack off the trawler. Records give x, y,
# lateral and longitudinal spread, then preferred orientation in radians.
DRIFT_BEDS = ((EDGE+1.07,1.61,.19,.44,-1.12),
              (EDGE+ .91,5.74,.15,.86,-1.39),
              (EDGE+1.87,3.82,.36,.20,.37),
              (EDGE+4.58,4.64,.31,.62,-.85),
              (EDGE+2.07,8.90,.27,.42,1.67),
              (EDGE+5.29,6.83,.67,.23,-.46),
              (EDGE+ .95,12.93,.13,.84,-1.37),
              (EDGE+1.59,.68,.28,.12,-.21))


def mesh_object(col, label, verts, faces, materials, indices=None, smooth=True):
    name = 'SEA_' + label
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for mat in materials:
        me.materials.append(mat)
    if indices is not None:
        me.polygons.foreach_set('material_index',np.asarray(indices,dtype=np.int32))
    if smooth:
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),dtype=bool))
    me.update()
    ob = bpy.data.objects.new(name,me)
    col.objects.link(ob)
    return ob


def material(label, rgb, rough=.24, metal=0., ior=1.46):
    m = bpy.data.materials.new('SEA_'+label)
    m.use_nodes = True
    p = m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*rgb,1.)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['IOR'].default_value = ior
    return m


def finish_curves(owner, name, linear=False):
    act = owner.animation_data.action
    act.name = 'SEA_'+name
    if linear:
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'


def flow_noise(nt, src, loc, scale, velocity, detail, twist=0.):
    """Move noise through three dimensions; vertical phase changes the wavelets."""
    new, link = nt.nodes.new, nt.links.new
    mp = new('ShaderNodeMapping')
    mp.location = loc
    # Rotate first so nonuniform scaling cannot change the drift direction.
    turn = new('ShaderNodeVectorRotate')
    turn.rotation_type = 'Z_AXIS'
    turn.location = (loc[0]-190, loc[1])
    turn.inputs['Angle'].default_value = pi-WIND_ANGLE
    link(src,turn.inputs['Vector'])
    mp.inputs['Scale'].default_value = scale
    link(turn.outputs[0],mp.inputs['Vector'])
    trans = mp.inputs['Location']
    for f in (1,121):
        trans.default_value = tuple(-v*(f-1)/FPS for v in velocity)
        trans.keyframe_insert(data_path='default_value',frame=f)
    n = new('ShaderNodeTexNoise')
    n.location = (loc[0]+210,loc[1])
    n.inputs['Scale'].default_value = 1.
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = .46
    n.inputs['Distortion'].default_value = twist
    link(mp.outputs[0],n.inputs[0])
    return n.outputs[0]


def ramp(nt,value,stops,loc):
    n = nt.nodes.new('ShaderNodeValToRGB')
    n.location = loc
    cr = n.color_ramp
    cr.elements.remove(cr.elements[1])
    for k,(u,c) in enumerate(stops):
        el = cr.elements.new(u) if k else cr.elements[0]
        el.position = u
        el.color = (*c,1.) if isinstance(c,tuple) else (c,c,c,1.)
    nt.links.new(value,n.inputs[0])
    return n.outputs[0]


def catspaws(nt,position,slick,strength):
    """Two gusts that roughen the fine ripples as they move towards the quay.
    Travel along WIND. The centre of a gust passes the float line at GUSTS."""
    new,link = nt.nodes.new,nt.links.new
    def mathnode(op,a,b,x,y):
        n = new('ShaderNodeMath')
        n.operation,n.location = op,(x,y)
        for j,item in enumerate((a,b)):
            if item is None:
                continue
            if isinstance(item,(int,float)):
                n.inputs[j].default_value = item
            else:
                link(item,n.inputs[j])
        return n.outputs[0]
    f = new('ShaderNodeValue')
    f.location = -2550,-710
    f.label = 'Wind at the headrope'
    for frame in (1,121):
        f.outputs[0].default_value = frame
        f.outputs[0].keyframe_insert('default_value',frame=frame)
    # Project distance onto the wind direction, converting metres to frames.
    dot = new('ShaderNodeVectorMath')
    dot.location = -2550,-958
    dot.operation = 'DOT_PRODUCT'
    link(position,dot.inputs[0])
    k = FPS/(5.47*hypot(WX,WY))
    dot.inputs[1].default_value = (k*WX,k*WY,0.)
    cx,cy = np.mean(base.FLOAT_LINE,axis=0)
    local = mathnode('SUBTRACT',f.outputs[0],dot.outputs['Value'],-2360,-710)
    wavering = mathnode('MULTIPLY',slick,12.,-2350,-948)
    timed = mathnode('ADD',local,wavering,-2170,-709)
    distances = []
    for i,peak in enumerate(base.GUSTS):
        offset = float(peak-k*(WX*cx+WY*cy)+6.)
        dt = mathnode('SUBTRACT',timed,offset,-1985,-690-215*i)
        distances.append(mathnode('ABSOLUTE',dt,None,-1805,-690-215*i))
    distance = mathnode('MINIMUM',*distances,-1615,-720)
    speed = new('ShaderNodeMapRange')
    speed.interpolation_type = 'SMOOTHERSTEP'
    speed.location = -1380,-724
    speed.label = 'Moving capillary band'
    for i,v in enumerate((0.,23.,1.44,.75)):
        speed.inputs[i+1].default_value = v
    link(distance,speed.inputs[0])
    return mathnode('MULTIPLY',strength,speed.outputs[0],-674,-330)


def water_material():
    m = material('Sound | bottle green silt',(.008,.022,.021),.082,ior=1.337)
    nt = m.node_tree
    new, link = nt.nodes.new, nt.links.new
    p = nt.nodes.get('Principled BSDF')
    src = new('ShaderNodeTexCoord')
    src.location = (-2890,-342)
    # Damp the short capillaries along ribbons of surface oil.
    drift = flow_noise(nt,src.outputs['Object'],(-1300,680),(.68,1.29,.04),(-.051,.083,.11),3,.58)
    link(ramp(nt,drift,[(.24,(.005,.013,.014)),(.68,(.017,.038,.03))],(-660,760)),p.inputs['Base Color'])
    link(ramp(nt,drift,[(.27,.027),(.44,.049),(.72,.103)],(-670,480)),p.inputs['Roughness'])
    sheen = ramp(nt,drift,[(.27,.135),(.56,.756),(.81,.924)],(-680,210))
    sheen = catspaws(nt,src.outputs['Object'],drift,sheen)
    # Capillary ripples travel more slowly than the geometrical waves.
    comb = flow_noise(nt,src.outputs['Object'],(-1300,160),(13.1,4.07,.42),(-3.21,.20,.58),1.48,.21)
    fine = flow_noise(nt,src.outputs['Object'],(-1300,-330),(29.3,13.7,.71),(-4.4,-1.05,.88),1.1)
    normal = None
    for i,(n,d) in enumerate(((comb,.0141),(fine,.0032))):
        bump = new('ShaderNodeBump')
        bump.location = (-430+200*i,-116-110*i)
        link(n,bump.inputs['Height'])
        link(sheen,bump.inputs['Strength'])
        bump.inputs['Distance'].default_value = d
        if normal:
            link(normal,bump.inputs['Normal'])
        normal = bump.outputs[0]
    link(normal,p.inputs['Normal'])
    finish_curves(nt,'Wind over water',True)
    return m


def grading(a,b,n,ratio=1.):
    steps = np.geomspace(1., ratio, n)
    return a+(b-a)*np.cumsum(steps)/steps.sum()


def gust(frame):
    return sum(exp(-.5*((frame-f)/8.)**2) for f in base.GUSTS)


class Tide:
    def __init__(self, col):
        xmin,xmax,ymin,ymax = base.BASIN_RECT
        # Keep the uniform 188 x 231 inshore cells and coarsen the far mesh.
        # Add 2 mm under the coping. The two concave banks share the full seam.
        x = np.r_[xmin, grading(xmin,EDGE-.002,14,.12),
                  grading(EDGE-.002,10.4,188),grading(10.4,18.,25,17),
                  grading(18.,xmax,14,4)]
        y = np.r_[ymin,grading(ymin,-.75,21,.024),grading(-.75,10.,231),
                  grading(10.,END-.002,31,22),grading(END-.002,ymax,19,2.6)]
        self.x, self.y = x, y
        xgrid,ygrid = np.meshgrid(x,y)
        mask = (xgrid >= EDGE-.0021) | (ygrid >= END-.0021)
        idx = np.cumsum(mask).reshape(mask.shape)-1
        ii = idx[:-1,:-1][mask[:-1,:-1]]
        jj = idx[1:,:-1][mask[:-1,:-1]]
        faces = np.stack([ii, ii+1, jj+1, jj],axis=1)
        x, y = xgrid[mask], ygrid[mask]
        co = np.column_stack([x,y,x*0.+Z]).astype('f')
        ob = mesh_object(col,'Tidal basin',co.tolist(),faces.tolist(),[water_material()])
        ob.shape_key_add(name='SEA_Still water',from_mix=False)
        sk = ob.data.shape_keys
        sk.name = 'SEA_Dispersion'
        self.grid_index = idx
        self.basis = []
        self.pulses = []
        rng = Random(SEED_WAVES)
        # Gradually roll off sub-grid frequencies before the horizon.
        dx = np.gradient(self.x)[None,:]
        dy = np.gradient(self.y)[:,None]
        cell = np.maximum(dx,dy)[mask]
        for k,(length,amp,az,scatter) in enumerate(BANDS):
            a = np.zeros_like(x)
            b = np.zeros_like(x)
            for i,w in enumerate((.47,.26,.17,.10)):
                theta = WIND_ANGLE + radians(az+rng.uniform(-scatter,scatter))
                phase = tau*(x*cos(theta)+y*sin(theta))/length+rng.random()*tau
                # Refracted wave fronts break up the long straight ridges.
                phase += .56*np.sin((.81*x+.5*y)/length+k)+.25*np.cos((y-x)*2.4/length+k*.8)
                a += w*np.sin(phase)
                b -= w*np.cos(phase)
            filt = (1.13 if k<5 else 1.21)*amp*np.clip((length/cell-2.)*.36,0.,1.)
            family = 'Swell' if k<len(SWELL) else 'Return' if k<len(SWELL)+len(RETURN) else 'Shear'
            self.mode(ob,co,f'{family} {k:02d}',a*filt,b*filt,length,family=='Shear')
        self.wakes(ob,co,x,y,cell)
        finish_curves(sk,'Swell, chop and bow fans',True)

    def mode(self,ob,co,label,a,b,length,wind):
        """sin(kx - wt) as a sum of two spatial fields with keyed weights."""
        omega = sqrt(tau*9.81/length)*.85
        for i,h in enumerate((a,b)):
            kb = ob.shape_key_add(name='SEA_'+label+(' cos',' sin')[i],from_mix=False)
            kb.slider_min, kb.slider_max = -1.5,1.5
            co[:,2] = Z+h
            kb.data.foreach_set('co',co.ravel())
            self.basis.append(h)
            self.pulses.append((omega,i,wind))
            for f in range(0,122):
                kb.value = self.factor((omega,i,wind),f)
                kb.keyframe_insert('value',frame=f)

    @staticmethod
    def factor(pulse,f):
        omega,i,wind = pulse
        return cos(omega*(f-1)/FPS-i*pi/2)*(1.+.24*gust(f) if wind else 1.)

    def wakes(self,ob,co,x,y,cell):
        # Wavelets curl around the stem. Use signed elliptical distance in
        # the vessel frame, with a shorter decay across than along the hull.
        a,b = np.zeros_like(x),np.zeros_like(x)
        for i,(bx,by,L,W,hd) in enumerate(base.BOATS):
            c,s = cos(radians(hd)),sin(radians(hd))
            u,v = (x-bx)*c+(y-by)*s, (y-by)*c-(x-bx)*s
            r = np.hypot((u-.12*L)*W/(.79*L), v)
            dist = r-.49*W
            amp = .0115*np.exp(-np.abs(dist)*1.03)*np.clip((u/L+.61)*1.65,0,1)
            amp *= np.clip((.86/cell-1.9)*.35,0.,1.)
            phase = dist*tau/.58+i*4.5+.7*np.sin(v*5+u)
            a += amp*np.sin(phase)
            b -= amp*np.cos(phase)
        self.mode(ob,co,'Bow fans',a,b,.58,False)

    def prepare(self):
        # Build-time only. Keep values at guard frames for cubic interpolation.
        self.frames = range(-3,124,3)
        self.seas = [sum(a*self.factor(p,f) for a,p in zip(self.basis,self.pulses))
                     for f in self.frames]

    def level(self,j,x,y):
        # Bilinear interpolation on the very grid used to shade the sea.
        ix = np.clip(np.searchsorted(self.x,x)-1,0,len(self.x)-2)
        iy = np.clip(np.searchsorted(self.y,y)-1,0,len(self.y)-2)
        a = (x-self.x[ix])/(self.x[ix+1]-self.x[ix])
        b = (y-self.y[iy])/(self.y[iy+1]-self.y[iy])
        i = self.grid_index[iy,ix]
        k = self.grid_index[iy+1,ix]
        h = self.seas[j]
        return Z + (h[i]*(1.-a)+h[i+1]*a)*(1.-b)+(h[k]*(1.-a)+h[k+1]*a)*b


class Raft:
    """Batch little things by type. Geometry is local to each particle.
    flex=0 samples a tangent frame (cork). flex=1 follows the skin (foam).
    Angular momentum and tidal drift are independent of short wave orbits."""
    def __init__(self,label,*mats):
        self.label = label
        self.materials = mats
        self.verts, self.faces, self.slots, self.ids, self.bodies = [],[],[],[],[]

    def place(self, pos, yaw, vx, vy, turn, phase, flex=1., event=-100):
        self.bodies.append((*pos,yaw,vx,vy,turn,phase,flex,event))

    def adrift(self,rng,pos,yaw,speed=1.,flex=1.,turn=1.):
        d = rng.uniform(.032,.078)*speed
        self.place(pos,yaw,WX*d,WY*d+rng.uniform(-.023,.034)*speed,
                   rng.uniform(-.21,.22)*turn,rng.uniform(0,tau),flex)

    def vert(self,x,y,z):
        self.ids.append(len(self.bodies)-1)
        self.verts.append((x,y,z))
        return len(self.verts)-1

    def face(self,ids,mat=0):
        self.faces.append(ids)
        self.slots.append(mat)

    def bridge(self,row,nextrow,mat=0,closed=False):
        n = len(row)
        for i in range(n if closed else n-1):
            j = (i+1)%n
            self.face((row[i],row[j],nextrow[j],nextrow[i]),mat)

    def thickness(self,first_face,depth):
        """Close a curled vane or sheet. Extrude only the perimeter edges."""
        bottom, perimeter = {}, {}
        for fid in range(first_face,len(self.faces)):
            face = self.faces[fid]
            mat = self.slots[fid]
            for k,i in enumerate(face):
                if i not in bottom:
                    x,y,z = self.verts[i]
                    bottom[i] = self.vert(x,y,z-depth)
                edge = (face[k-1],i)
                if edge[::-1] in perimeter:
                    del perimeter[edge[::-1]]
                else:
                    perimeter[edge] = mat
            self.face([bottom[i] for i in reversed(face)],mat)
        for (i,j),mat in perimeter.items():
            self.face((j,i,bottom[i],bottom[j]),mat)

    def tube(self,path,r,mat=0,n=6):
        # Swept rounded thread. Also makes stems, bent pitch wire and twine.
        from mathutils import Vector
        up = Vector((0.,0.,1.))
        last = None
        for k,pt in enumerate(path):
            p = Vector(pt)
            d = (Vector(path[min(k+1,len(path)-1)])-Vector(path[max(k-1,0)])).normalized()
            if abs(d.dot(up))>.98:
                up = d.orthogonal().normalized()
            right = up.cross(d).normalized()
            up = d.cross(right)
            width = r[k] if isinstance(r,list) else r
            row = [self.vert(*(p+width*(cos(tau*i/n)*right+sin(tau*i/n)*up))) for i in range(n)]
            if last is not None:
                self.bridge(last,row,mat,True)
            else:
                self.face(tuple(reversed(row)),mat)
            last = row
        self.face(tuple(row),mat)

    def motion(self,f):
        x,y,az,u,v,daz,p,flex,event = self.body
        t = (f-60)/FPS
        # Little oscillating orbits biased towards the wall, plus a long drift.
        phase = 3.51*t-1.16*y+.93*x
        shake = .6+gust(f)
        tx = x+u*t+.016*np.sin(phase)+.007*np.cos(p+6.14*t)*shake
        ty = y+v*t+.014*np.cos(phase)+.006*np.sin(p+4.7*t)*shake
        yaw = az+daz*t+.074*np.sin(p+1.73*t)+.03*np.sin(phase-.4)*shake
        return tx,ty,yaw,flex

    def sample(self,tide,j,f):
        tx,ty,yaw,flex = self.motion(f)
        ix = self.ids
        xo,yo,zo = self.local
        c,s = np.cos(yaw)[ix],np.sin(yaw)[ix]
        dx,dy = c*xo-s*yo, s*xo+c*yo
        # Rigid pieces tilt with a smoothed normal sampled over a 15 cm chord.
        if np.min(flex)<1:
            a = .078
            h = tide.level(j,tx,ty)
            gx = (tide.level(j,tx+a,ty)-tide.level(j,tx-a,ty))/(2*a)
            gy = (tide.level(j,tx,ty+a)-tide.level(j,tx,ty-a))/(2*a)
            dz = (gx[ix]*dx+gy[ix]*dy)
            dx -= (gx*(1-flex))[ix]*zo
            dy -= (gy*(1-flex))[ix]*zo
            z0 = h[ix]+dz
        else:
            z0 = 0.
        x,y = tx[ix]+dx,ty[ix]+dy
        z = tide.level(j,x,y)*flex[ix]+z0*(1-flex[ix])+zo
        return np.column_stack((x,y,z)).astype('f')

    def bake(self,col,tide,smooth=True):
        self.body = np.asarray(self.bodies,dtype=float).T
        self.local = np.asarray(self.verts,dtype=float).T
        self.ids = np.array(self.ids)
        ob = None
        for j,f in enumerate(tide.frames):
            co = self.sample(tide,j,f)
            if ob is None:
                ob = mesh_object(col,self.label,co.tolist(),self.faces,self.materials,self.slots,smooth)
                attr = ob.data.attributes.new('SEA_grain','FLOAT_VECTOR','POINT')
                attr.data.foreach_set('vector',co.ravel())
            key = ob.shape_key_add(name='SEA_Drift %03d'%f, from_mix=False)
            sk = ob.data.shape_keys
            if j==0:
                sk.name = 'SEA_'+self.label
                sk.use_relative = False
            key.interpolation = 'KEY_CATMULL_ROM'
            key.data.foreach_set('co',co.ravel())
        for f,k in ((tide.frames[0],sk.key_blocks[0]),(tide.frames[-1],sk.key_blocks[-1])):
            sk.eval_time = k.frame
            sk.keyframe_insert('eval_time',frame=f)
        finish_curves(sk,self.label+' tide',True)
        return ob


def broken_color(label,c1,c2,scale=48.,r1=.17,r2=.43,b=.0018,metal=0.):
    """Mottled damp surface. The SEA_grain rest attribute keeps grain glued to the drift."""
    m = material(label,c1,r1,metal)
    nt = m.node_tree
    new,link = nt.nodes.new,nt.links.new
    p = nt.nodes.get('Principled BSDF')
    # A copy of rest XYZ is stored once, independent of the bounding box.
    coords = new('ShaderNodeAttribute')
    coords.attribute_name = 'SEA_grain'
    coords.location = (-1020,60)
    n = new('ShaderNodeTexNoise')
    n.location = (-820,60)
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = 2.4
    n.inputs['Distortion'].default_value = .22
    link(coords.outputs['Vector'],n.inputs[0])
    link(ramp(nt,n.outputs[0],[(.35,c1),(.61,c2)],(-575,310)),p.inputs['Base Color'])
    link(ramp(nt,n.outputs[0],[(.32,r1),(.66,r2)],(-575,30)),p.inputs['Roughness'])
    bump = new('ShaderNodeBump')
    bump.location = (-290,-185)
    bump.inputs['Distance'].default_value = b
    bump.inputs['Strength'].default_value = .56
    link(n.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    return m


class CorkRun(Raft):
    follow_cork = True

    def section(self,u,flex=0.,pivot=-100.):
        # u along the centreline is encoded in the phase slot for motion().
        (ax,ay),(bx,by) = base.FLOAT_LINE
        x = ax+(bx-ax)*u+.048*sin(tau*u)
        y = ay+(by-ay)*u-.40*sin(pi*u)+.048*sin(tau*u*1.5)
        theta = atan2((by-ay)-.40*pi*cos(pi*u)+.048*tau*1.5*cos(tau*u*1.5),
                      bx-ax+.048*tau*cos(tau*u))
        if u>1.:
            # The lighter return of the snagged net doubles back on itself.
            t = u-1.
            x = bx+.46*sin(pi*t)-.50*t*t
            y = by+.92*t+.11*sin(tau*t)
            theta = atan2(.92+.11*tau*cos(tau*t),.46*pi*cos(pi*t)-t)
        self.place((x,y),theta,0.,0.,0.,u,flex,pivot)

    def motion(self,f):
        x,y,az,_,_,_,u,flex,_ = self.body
        t = (f-60)/FPS
        # Common low frequency motion keeps repairs, knots, and corks attached.
        p = 2.87*t+u*4.5
        tx = x-.058*t+.034*np.sin(p)-.026*gust(f)+.012*np.cos(1.4*t-u)
        ty = y+.025*t+.055*np.cos(1.7*t+u*2.3)+.020*np.sin(p)
        yaw = az+.062*np.cos(p)+.088*np.sin(u*2.3+1.7*t)
        # Crosscurrent opens and closes the loop as the wind presses in.
        ty += .069*np.clip(u-1.,0.,1.)*np.cos(2.26*t-3*u)
        return tx,ty,yaw,flex

    def sample(self,tide,j,f):
        # Roll cork about the line, leaving the twine and the other
        # corks free to take a different attitude in the same chop.
        source = self.local
        x,y,z = source
        pivot = self.body[8]
        t = (f-60)/FPS
        u = self.body[6]
        amount = np.where(pivot>-.1,
                          .292*np.sin(3.52*t+u*13.61)+.117*np.cos(5.31*t-31*u)
                           +.098*gust(f)*np.sin(t*4.28+2*u),0.)
        pivot = pivot[self.ids]
        c,s = np.cos(amount)[self.ids],np.sin(amount)[self.ids]
        self.local = x, y*c-(z-pivot)*s,pivot+(z-pivot)*c+y*s
        result = super().sample(tide,j,f)
        # A little independent heave as the line tugs. The taped repairs,
        # knots and whip ends share this motion. Foam stays on the water.
        if self.follow_cork:
            heave = .008*np.sin(4.44*t+19.53*u)+.0047*np.sin(2.67*t-14.3*u)
            result[:,2] += (heave*(1.-.5*self.body[7]))[self.ids]
        self.local = source
        return result


def float_lift(u):
    z = .012+.007*sin(35*u+.51)+.0031*sin(52*u-1.3)
    return z if u<=1. else .53*z


def rope_lift(u):
    # A soggy span dips below the air-filled cores between corks.
    return (float_lift(u)-max(-u,0.,u-1.88)**1.45*4.8
            -.049*exp(-((u-1.49)/.116)**2)-.023*exp(-((u-1.248)/.041)**2)
            -.013*exp(-((u-.298)/.033)**2)-.021*exp(-((u-.659)/.029)**2))


def cork_geometry(rng,k):
    # The short replacements fit the two narrow seats at the bend.
    half = rng.uniform(.051,.069)
    r = rng.uniform(.046,.068)
    if k==5:
        half = .041
    if k==4:
        half = .053
    if k==3:
        r = .064
    if k>=9:
        half,r = ((.041,.038),(.048,.041),(.026,.036),(.062,.047),(.039,.039),(.026,.036))[k-9]
    return half,r


def corks(col,tide):
    rng = Random(SEED_LINE)
    g = CorkRun('North line',
         broken_color('Cork | orange lead',(.25,.033,.007),(.71,.148,.023),81.,.115,.36),
         broken_color('Cork | yellow oxide',(.244,.087,.007),(.79,.478,.118),82.,.12,.37),
         broken_color('Cork | corkwood',(.108,.046,.014),(.345,.181,.069),117.,.14,.43),
         broken_color('Cork | off white',(.27,.221,.14),(.684,.584,.382),67.,.12,.33),
         broken_color('Hemp',(.033,.019,.010),(.21,.128,.042),114.,b=.0036),
         material('Pitch',(.018,.015,.013),.22),
         material('Cut core',(.044,.025,.009),.51),
         broken_color('Cork | new cut',(.26,.161,.067),(.51,.323,.141),180.),
         broken_color('Stained lashing',(.124,.048,.013),(.366,.219,.083),142.,.21,.39),
         material('Wet twine',(.063,.101,.061),.175),
         broken_color('Cork | verdigris',(.017,.042,.033),(.076,.224,.147),76.,.121,.355),
         broken_color('Cork | chalky red',(.128,.021,.016),(.502,.094,.057),103.,.133,.334))
    last = None
    # A tarred headrope. The ends sink and the unsupported spans sag.
    for k in range(-16,394):
        u = k*.005
        g.section(u,.70)
        z = rope_lift(u)
        ring = []
        n = 9
        for i in range(n):
            a = tau*i/n
            r = .0088+.0017*sin(3*a-.86*k)
            ring.append(g.vert(0,r*cos(a),z+r*sin(a)))
        if last:
            g.bridge(last,ring,4,True)
        last = ring
    # A second, coarser twist sitting proud of the hemp core.
    for offset in (0.,pi):
        last = None
        for k in range(219):
            u = k/218.
            g.section(u,.83)
            a = offset+tau*u*29
            z = rope_lift(u)
            row = [g.vert(0,.0098*cos(a+t),z+.0098*sin(a+t)) for t in (0.,.56)]
            if last:
                g.bridge(row,last,8)
            last = row
    for k,u in enumerate(FLOAT_AT):
        z = float_lift(u)
        g.section(u,pivot=z)
        half,r = cork_geometry(Random(SEED_LINE+51*k),k)
        mat = (0,2,1,1,0,2,3,1,0,10,3,2,11,1,10)[k]
        crack = (k in SPLITS)
        seam = rng.uniform(1.92,2.83)
        n = 28 if k<9 else 20
        cuts = [rng.uniform(.936,1.039) for _ in range(n)]
        if k in (1,5,7):
            cuts[3] = .80
            cuts[2] = .86
        profile = [(-1,.19),(-1,.65),(-.93,.86),(-.78,.97),
                   (-.51,1.),(-.04,1.02),(.49,.99),(.78,.96),(.96,.83),(1,.64),(1,.185)]
        last = None
        for j,(t,h) in enumerate(profile):
            ring = []
            wobble = rng.uniform(-.032,.032)
            for i in range(n):
                a = seam+tau*i/n+wobble
                if i in (1,n-1):
                    a += -.09 if i==1 else .09
                split = crack and i==0 and j<=7
                radius = r*h*cuts[i]*rng.uniform(.959,1.022)
                if k in (9,12):
                    radius *= 1.+.185*t
                if k in (11,14):
                    radius *= 1.121-.078*abs(t)
                if split:
                    radius *= .58+.042*j
                # Abraded corners, and on one float an old deep knife nick.
                xx = half*t+rng.uniform(-.0018,.0018)
                if k in (1,3,8,12) and j<4 and 0<=i<3:
                    xx += .0085
                    radius *= .78 if j==2 else .94
                ring.append(g.vert(xx,radius*cos(a),z+radius*sin(a)+xx*.065*sin(k*2)))
            if last:
                for i in range(n):
                    l = (i+1)%n
                    m = 6 if crack and i in (0,n-1) and 0<j<7 else mat
                    if m!=6 and (j in (1,10) or rng.random()<.062):
                        m = 2
                    if k in REPAIRS and j==4:
                        m = 5
                    if k==1 and j in (7,8) and rng.random()>.086:
                        m = 3
                    if k in (8,12) and j==6:
                        m = 3
                    if k in (1,3,8) and j in (2,3) and i in (0,1,2):
                        m = 7
                    g.face((last[i],last[l],ring[l],ring[i]),m)
            else:
                first = ring
            last = ring
        g.bridge(last,first,6,True)
        # Two cracked corks strapped with pitch-sealed marline. One of the
        # closures has been wrapped again with brighter, untarred string.
        if k in REPAIRS:
            for side in (-1,1):
                path = []
                for i in range(53):
                    a = tau*i/26
                    off = side*half*.49+.00058*(i-26)+.002*sin(a+k)
                    radius = r*(1.003+.04*cos(a*3.))
                    path.append((off,radius*cos(a),z+radius*sin(a)))
                g.tube(path,.0037,8 if k==7 and side>0 else 5,5)
            g.tube([(-.017,.009-r,z+.016),(-.012,.001-r,z+.012),
                    (.003,.002-r,z+.019),(.014,.009-r,z+.015)],.0038,5,5)
    for u in KNOTS:
        g.section(u)
        g.tube([(.014*cos(i*pi/9)+.0014*(i-18),.021*sin(i*pi/9),
                 rope_lift(u)+.018*cos(i*pi/9)) for i in range(37)],.0077,8 if u>.72 else 4)
        g.tube([(-.015,-.008,.007),(.007,-.022,.018),(.024,-.024,.009),
                (.032,-.036,.013),(.031,-.049,-.004)],.0067,4)
    for i,u in enumerate(TAILS):
        g.section(u,.88)
        bend = rng.uniform(.74,1.29)
        path = [(.036*sin(j*.43),-.0114*j,rope_lift(u)*exp(-j*.28)+.010*sin(j*.68*bend))
                for j in range(14)]
        g.tube(path,.0047,8 if i==2 else 4)
        x,y,z = path[-1]
        for j in range(4):
            a = rng.uniform(-.92,.92)
            length = rng.uniform(.041,.104)
            g.tube([(x+sin(a+.8*t/6)*length*t/6,y-cos(a)*length*t/6,
                     z+sin(a+1.2*t)*.003-.0018*t) for t in range(7)],
                     [.0024-.00029*t for t in range(7)],4 if j%2 else 8,4)
    g.bake(col,tide)


def cork_wash(col,tide,froth):
    # Ridge along each immersion line with tiny beads of spindrift in the
    # hollows. Radius follows the footprint of that particular cork.
    rng = Random(SEED_LINE+31)
    g = CorkRun('Headrope | contact ridges',
                material('Meniscus | trapped air',(.014,.022,.017),.069,ior=1.339),
                froth,material('Foam edge',(.29,.30,.235),.263))
    g.follow_cork = False
    for k,u in enumerate(FLOAT_AT):
        g.section(u,flex=1.)
        half,r = cork_geometry(Random(SEED_LINE+51*k),k)
        n = 38 if k<9 else 25
        prev = None
        for j in range(n+1):
            a = tau*j/n
            c,s = cos(a),sin(a)
            x = np.copysign(abs(c)**.68,c)*half
            y = np.copysign(abs(s)**.68,s)*r
            rim = .0013*sin(a*4.+k*3.)+.0036
            row = [g.vert(x*q,y*q,h) for q,h in
                   ((.82,.0057),(1.,rim),(1.09,.0006),(1.33,-.00094))]
            if prev:
                g.bridge(row,prev,0)
            prev = row
        for j in range(rng.randint(6,14)):
            a = rng.uniform(2.6,5.86)
            x,y = cos(a)*half,sin(a)*r
            q = rng.uniform(1.09,1.46)
            b = rng.uniform(.0025,.0097)
            dome(g,x*q,y*q,.0016,b,b*.85,b*.65,rng.choice((1,2)),n=5)
    g.bake(col,tide)


def torn_mesh(col,tide):
    # A hand-sized piece of open diamond mesh snags on the headrope. Only
    # its top two rows float clear of the surface, the lower points sink.
    g = CorkRun('Remnant of drift net',
                broken_color('Net | green linen',(.019,.038,.032),(.084,.148,.089),143.,.13,.37),
                material('Net | old splice',(.21,.115,.032),.23))
    n = 11
    def point(i,j):
        u = .012+i*.0282
        g.section(u,.95)
        v = -.012-.031*j
        x = -.004*j+.018*sin(.4*i+.31*j)
        z = float_lift(u)-.0012*j-.00051*j*j+.006*cos(.9*i-1.1*j)
        return x,v,z
    for i in range(n):
        for j in range(0,7):
            if (i+j)%2==1 or (j>3 and i in (1,4,5,10)):
                continue
            for direction in (-1,1):
                if not 0<=i+direction<n:
                    continue
                p = point(i,j)
                row = [g.vert(p[0]+.0023*sin(tau*k/4),p[1]+.0018*sin(tau*k/4)*direction,
                              p[2]+.0023*cos(tau*k/4)) for k in range(4)]
                q = point(i+direction,j+1)
                other = [g.vert(q[0]+.0023*sin(tau*k/4),q[1]+.0018*sin(tau*k/4)*direction,
                                q[2]+.0023*cos(tau*k/4)) for k in range(4)]
                g.bridge(row,other,1 if i in (6,7) else 0,True)
            p = point(i,j)
            dome(g,p[0],p[1],p[2]-.003,.0048,.0048,.0076,0,n=5)
    g.bake(col,tide)


def strand(rng,i):
    x,y,sx,sy,heading = DRIFT_BEDS[i%len(DRIFT_BEDS)]
    if rng.random()<.13:
        y = rng.uniform(.61,7.71)
        x = rng.uniform(EDGE+.93,EDGE+2.99+.48*y)
    else:
        x += min(2,max(-1.35,rng.gauss(0,1)))*sx
        y += min(1.8,max(-1.8,rng.gauss(0,1)))*sy
    return (x,y),heading+rng.uniform(-.87,.87)+pi*rng.randrange(2)


def dome(g,x,y,z,rx,ry,h,mat,n=7,rows=1):
    """Elliptical caps for bubbles, berries, studs and loose scales."""
    tip = g.vert(x,y,z+h)
    for k in range(rows,0,-1):
        angle = pi*.5*k/rows
        row = [g.vert(x+rx*sin(angle)*cos(tau*i/n),y+ry*sin(angle)*sin(tau*i/n),
                      z+h*cos(angle)) for i in range(n)]
        if k!=rows:
            g.bridge(last,row,mat,True)
        last = row
    for i in range(n):
        g.face((last[i],last[(i+1)%n],tip),mat)
    return last


class Fronds(Raft):
    def sample(self,tide,j,f):
        # Caught wrack pivots at the stem with a second, delayed curl at the tip.
        source = self.local
        x,y,z = source
        phi = f*.152+self.body[6][self.ids]+x*13.
        toe = np.clip((x+.05)*3.3,0.,1.)
        self.local = (x+.0055*np.cos(phi)*toe,
                      y+.0093*np.sin(phi)*toe,
                      z+.005*np.cos(phi-.68)*toe)
        result = super().sample(tide,j,f)
        self.local = source
        return result


def kelp(col,tide):
    rng = Random(SEED_DRIFT)
    g = Fronds('Bladder wrack',
            broken_color('Wrack | olive',(.028,.034,.006),(.195,.157,.024),42.,.075,.24),
            broken_color('Wrack | bronze',(.047,.017,.006),(.28,.112,.012),48.,.105,.225),
            broken_color('Wrack | bleached',(.161,.119,.029),(.569,.411,.106),56.,.09,.27),
            material('Midrib',(.127,.086,.021),.17),
            material('Air sacs',(.213,.142,.031),.14))
    for i in range(N_WEED):
        pos,angle = strand(rng,i)
        g.adrift(rng,pos,angle,speed=.62,turn=.68)
        length = rng.uniform(.13,.37) if i>0 else .43
        if i in (2,11,19):
            length *= 1.4
        amp = rng.uniform(.007,.029)
        phase = rng.random()*tau
        stem = [(length*(j/10-.5),amp*sin(j*.51+phase),.004+.008*sin(.82*j-phase))
                for j in range(11)]
        g.tube(stem,[.0048-.0003*j for j in range(11)],3,5)
        mat = rng.choice((0,1))
        for j in range(rng.randint(4,7)):
            x,y,z = stem[2+j]
            a = (1 if j%2 else -1)*rng.uniform(.41,1.29)
            l = length*rng.uniform(.24,.67)
            w = rng.uniform(.008,.022)
            bend = rng.uniform(-1.,1.)
            last = None
            blade = len(g.faces)
            for k in range(9):
                u = k/8
                phi = a+bend*u
                x1 = x+l*u*cos(phi)
                y1 = y+l*u*sin(phi)
                z1 = z*(1-u)+.006*u+u*.014*sin(7.2*u-phase+j)
                thick = w*(.18+.86*sin(pi*u)**.54)
                cr = .32*sin(9*u+j)+.09
                row = []
                for sign in (-1,0,1):
                    width = sign*thick*rng.uniform(.81,1.24)
                    if j==0 and i<N_TORN and k==6 and sign==1:
                        width *= .09
                    row.append(g.vert(x1-sin(phi)*width,y1+cos(phi)*width,
                                      z1+cr*width+.002*(sign==0)))
                if last:
                    g.bridge(row,last,2 if i in BLEACHED and j<2 and k>=6 else mat)
                last = row
                if k==4:
                    berry = (x1,y1,z1)
            g.thickness(blade,.0017)
            if j%2==0:
                x1,y1,z1 = berry
                dome(g,x1,y1,z1-.001,.012,.008,.011,4,n=6,rows=2)
    g.bake(col,tide)


def rigid_slat(g,col,tide,length):
    """Average buoyancy along the slat and use actual transforms, so hard
    wood doesn't flex from one crest to the next. Roll damps more slowly."""
    ob = mesh_object(col,g.label,g.verts,g.faces,g.materials,g.slots,smooth=False)
    attr = ob.data.attributes.new('SEA_grain','FLOAT_VECTOR','POINT')
    grain = np.asarray(g.verts,dtype='f')
    grain[:,0] *= .108
    grain[:,1] *= 1.7
    grain[:,2] += g.bodies[0][6]
    attr.data.foreach_set('vector',grain.ravel())
    g.body = np.array(g.bodies,dtype=float).T
    a = length*.36
    b = .037
    for j,f in enumerate(tide.frames):
        x,y,yaw,_ = (v[0] for v in g.motion(f))
        c,s = cos(yaw),sin(yaw)
        # Five equilibrium heights. Contacts and spin share the same sampled
        # surface as the soft debris even in a gust.
        px = x+np.array((0.,a*c,-a*c,-b*s,b*s))
        py = y+np.array((0.,a*s,-a*s,b*c,-b*c))
        h,e,w,n,south = tide.level(j,px,py)
        roll = atan2(n-south,2.*b)
        pitch = atan2(w-e,2.*a)
        phase = f*.162+g.bodies[0][6]
        ob.location = x,y,(h*2.+e+w)*.25
        ob.rotation_euler = (roll+.097*sin(phase)+.03*sin(.67*phase),pitch,yaw)
        ob.keyframe_insert('location',frame=f)
        ob.keyframe_insert('rotation_euler',frame=f)
    finish_curves(ob,g.label+' heave')


def wood(col,tide):
    rng = Random(SEED_DRIFT+1)
    mats = (broken_color('Saturated spruce',(.058,.022,.008),(.284,.143,.042),54.,.12,.39),
            broken_color('Flake | pale',(.19,.127,.073),(.492,.423,.295),52.,.16,.46),
            broken_color('Flake | dock blue',(.014,.041,.061),(.047,.151,.162),42.,.12,.35),
            broken_color('Flake | primer',(.082,.016,.008),(.254,.062,.023),61.,.19,.46),
            material('Rusty nail',(.112,.063,.033),.24,.63),
            material('Fresh end grain',(.374,.196,.076),.33),
            material('Stencilled tar',(.018,.014,.013),.42),
            material('Bright worn head',(.34,.31,.273),.26,.77))
    for i in range(N_WOOD):
        g = Raft('Slat %02d'%i,*mats)
        pos,angle = strand(rng,i+3)
        if i==0:
            pos,angle = (EDGE+4.69,3.133),-.21
        elif i==2:
            pos,angle = (8.619,4.812),-.33
        elif i==5:
            angle = -1.08
        elif i==8:
            pos = (EDGE+4.23,4.48)
        elif i==10:
            pos = (EDGE+4.99,6.71)
        elif i==16:
            pos,angle = (EDGE+1.59,2.29),.16
        g.adrift(rng,pos,angle,.68,flex=.0,turn=.83)
        length = rng.uniform(.077,.237) if i else .32
        w = length*rng.uniform(.107,.31)
        h = rng.uniform(.010,.026)
        mat = rng.choice((0,0,0,1,1,2,3))
        if i==0:
            mat,w,h = 2,.069,.022
        if i==16:
            mat = 1
        if i==1:
            mat = 3
        if i==2:
            mat = 1
        roll = rng.uniform(-.47,.45)
        lift = rng.uniform(-.094,.079)
        last = None
        # Each row has a separate split. The thin chamfer picks up the sky.
        for k in range(9):
            y = w*(k/8.-.5)
            z = .54*h+roll*y
            ext = length*rng.uniform(.18,.69) if i in SMASHED else length*rng.uniform(.45,.53)
            x0 = -length*rng.uniform(.47,.55)
            row = [g.vert(x,y,z+lift*x-v) for x,v in
                   ((x0,.0015),(x0+.0017,0.),(ext-.002,0.),(ext,.0017),(ext,h),(x0,h))]
            if last:
                for j in range(6):
                    g.face((last[j],last[(j+1)%6],row[(j+1)%6],row[j]),
                           (mat if rng.random()>.16 else 0) if j==1 else (5 if j in (0,2,3) else 0))
            else:
                g.face(row[::-1],0)
            last = row
        g.face(row,0)
        def top(x,y,dz):
            return x,y,.54*h+roll*y+lift*x+dz
        chips = Random(SEED_DRIFT+194*i)
        # Feathered paint losses, the end of a stencil, and a blackened cut.
        for k in range(chips.randint(3,9)):
            u = chips.uniform(-.41,.09)*length
            y = w*chips.uniform(-.48,.48)
            q = chips.uniform(.0011,.003)
            x = u+length*chips.uniform(.07,.19)
            g.face([g.vert(*top(a,b,.0004)) for a,b in
                    ((u,y),(x,y-q),(x+.002,y+q*.48))],5 if k%4 else 6)
        if i in (0,4,7,16):
            for a in (-.2,-.135):
                bottom = a*length
                g.face([g.vert(*top(x,y,.00065)) for x,y in
                        ((bottom,-.37*w),(bottom+.006,-.37*w),
                         (bottom+.013,.36*w),(bottom+.007,.36*w))],6)
        if i in NAILS:
            x = -.373*length
            z = .54*h+lift*x
            height = .026 if i in BENT else .002
            g.tube([(x,0.,z-.004),(x,0.,z+height*.51),
                    (x+height*.43,.009 if i in BENT else .0,z+height)],.0024,4)
            dome(g,x+height*.43,.009 if i in BENT else 0.,z+height-.001,
                 .005,.005,.003,7,n=8)
        rigid_slat(g,col,tide,length)


def paper(col,tide):
    rng = Random(SEED_DRIFT+2)
    g = Raft('News scraps and damp lot tickets',
          broken_color('Printing stock',(.101,.099,.075),(.41,.409,.304),22.,.12,.42),
          broken_color('Lot card',(.18,.121,.064),(.58,.409,.182),33.,.15,.34),
          material('Run ink',(.042,.045,.043),.14),
          material('Overprint',(.373,.048,.021),.23))
    for i in range(N_PAPER):
        pos,angle = strand(rng,2*i+1)
        if i<N_LABELS:
            pos,angle = (((4.709,8.448),-.264),((8.272,3.667),-.73),
                         ((6.09,3.479),.762),((4.461,.704),.337))[i]
        elif i==4:
            # Separate the scrap from the pale slat as they turn downstream.
            pos = (4.615,5.028)
        g.adrift(rng,pos,angle,1.,flex=.83)
        l,w = rng.uniform(.08,.174),rng.uniform(.046,.103)
        if i==1:
            l,w = .221,.123
        elif i==6:
            l,w = .184,.123
        if i<N_LABELS:
            l,w = max(l,.158),max(w,.105)
        phase = rng.uniform(0,tau)
        def sheet(u,v):
            return (l*(u-.5),w*(v-.5),.0041+.0048*sin(phase+u*5+v*3)+
                    .022*(max(0.,2*u-1.)**3)*v+.009*cos(8*v+phase)*(.5-u))
        last = None
        card = len(g.faces)
        for j in range(11):
            row = []
            for k in range(8):
                u = j/10+rng.uniform(-.033,.033)*(j in (0,10))
                v = k/7+rng.uniform(-.072,.072)*(k in (0,7))
                if j==7 and k==0:
                    v = .24
                row.append(g.vert(*sheet(u,v)))
            if last:
                g.bridge(row,last,1 if i<N_LABELS else 0)
            last = row
        g.thickness(card,.00073)
        # Short rules and discontinuous columns on the soaked stock.
        for j in range(5):
            v = .14+.13*j
            last = None
            for k in range(rng.randint(4,9)):
                u = .13+k*.09
                row = []
                for y in (v,v+(.052 if j==0 else .024)):
                    xx,yy,zz = sheet(u,y)
                    row.append(g.vert(xx,yy,zz+.00046))
                if last and rng.random()>.17 and (i>=N_LABELS or j in (0,4)):
                    g.bridge(row,last,3 if j==0 and i<N_LABELS else 2)
                last = row
        if i<N_LABELS:
            # Surviving fragment of a two-colour paper lot stencil. Break
            # lines at the fold, follow the sheet's curvature at each point.
            def stripe(a,b,width,ink,steps=4):
                (u,v),(x,y) = a,b
                ll = hypot(l*(x-u),w*(y-v))
                du = -width*(y-v)*w/(ll*l)
                dv = width*(x-u)*l/(ll*w)
                last_row = None
                for jj in range(steps+1):
                    t = jj/steps
                    row = []
                    for d in (-.5,.5):
                        p,q,h = sheet(u+(x-u)*t+du*d,v+(y-v)*t+dv*d)
                        row.append(g.vert(p,q,h+.00081))
                    if last_row:
                        g.bridge(row,last_row,ink)
                    last_row = row
            for a,b in (((.08,.077),(.914,.077)),((.912,.075),(.912,.829)),
                        ((.91,.829),(.23,.829)),((.08,.9),(.08,.079))):
                stripe(a,b,.0038,3,9)
            for a,b in (((.167,.672),(.167,.411)),((.167,.411),(.346,.411)),
                        ((.292,.687),(.292,.268)),((.411,.678),(.554,.678)),
                        ((.554,.679),(.448,.262))):
                stripe(a,b,.0068,2,4)
        if i in (0,1,2,6):
            # Distressed perforation marks left by the ticket spike.
            for x in (.813,.884):
                xx,yy,zz = sheet(x,.69)
                dome(g,xx,yy,zz+.0004,.0038,.0044,.00065,2,n=6)
            for e in (0.,.036):
                last = None
                for j in range(18):
                    a = tau*j/17
                    row = []
                    for r in (.172+e,.182+e):
                        xx,yy,zz = sheet(.741+r*cos(a)*w/l,.386+r*sin(a))
                        row.append(g.vert(xx,yy,zz+.00086))
                    if last and j!=8:
                        g.bridge(last,row,3)
                    last = row
    g.bake(col,tide)


def leaves(col,tide):
    rng = Random(SEED_DRIFT+3)
    g = Raft('Drowned alder leaves',
        broken_color('Alder | yellow',(.117,.05,.009),(.44,.217,.026),93.),
        broken_color('Alder | red',(.056,.012,.006),(.272,.077,.023),64.),
        material('Alder | spine',(.098,.042,.013),.27))
    for i in range(N_LEAVES):
        pos,angle = strand(rng,i+2)
        g.adrift(rng,pos,angle,.84,turn=1.34)
        l,w = rng.uniform(.049,.125),rng.uniform(.015,.034)
        mat = rng.randrange(2)
        spine = []
        blade = len(g.faces)
        last = None
        for j in range(10):
            u = j/9.
            x,y = (u-.5)*l,.006*sin(4*u)
            z = .002+.006*sin(u*6+i)
            spine.append((x,y,z+.001))
            row = [g.vert(x,y+w*sign*rng.uniform(.68,1.25)*(.05+sin(pi*u)**.64),
                          z+.007*sign*sin(4*u+i)-.002*abs(sign)) for sign in (-1,0,1)]
            if last:
                g.bridge(row,last,mat)
            last = row
        g.thickness(blade,.00088)
        g.tube([(-l*.71,0,.001)]+spine,.0012,2,4)
    g.bake(col,tide)


def scales(col,tide):
    rng = Random(SEED_DRIFT+4)
    g = Raft('Loose herring scales',
             material('Fish silver',(.53,.55,.52),.146,.61),
             material('Fish violet',(.28,.316,.43),.156,.74))
    for i in range(N_SCALES):
        pos,angle = strand(rng,i)
        g.adrift(rng,pos,angle,turn=1.67)
        r = rng.uniform(.004,.009)
        dome(g,0.,0.,.0009,r*1.3,r,.0026,rng.randrange(2),n=9)
    g.bake(col,tide)


def slick_material():
    # Thin diesel rainbows are subdued at this angle. Override the roughness
    # of the ruffled water with a nearly unbroken specular lobe.
    m = material('Diesel | interference',(.014,.023,.021),.05,ior=1.411)
    nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    coords = nt.nodes.new('ShaderNodeTexCoord')
    coords.location = (-1630,30)
    n = flow_noise(nt,coords.outputs['Object'],(-1190,80),(1.73,3.45,.33),(-.095,.15,.18),2.3,.37)
    nt.links.new(ramp(nt,n,[(.30,.041),(.64,.125)],(-650,570)),p.inputs['Roughness'])
    nt.links.new(ramp(nt,n,[(.27,(.014,.047,.036)),(.42,(.058,.028,.039)),
                            (.505,(.028,.021,.047)),(.59,(.025,.059,.04)),(.72,(.068,.043,.013))],
                            (-650,280)),p.inputs['Base Color'])
    if 'Thin Film Thickness' in p.inputs:
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = 1280.
        mul.location = (-318,-200)
        nt.links.new(n,mul.inputs[0])
        nt.links.new(mul.outputs[0],p.inputs['Thin Film Thickness'])
        p.inputs['Thin Film IOR'].default_value = 1.482
    finish_curves(nt,'Slick shear',True)
    return m


class Skin(Raft):
    """A surface raft stretches with longitudinal gradients in the current.
    Advect both edges at slightly different speeds. The little transverse
    disturbances are much shorter than the curve of the slick."""
    def sample(self,tide,j,f):
        source = self.local
        x,y,z = source
        t = (f-60)/FPS
        phase = self.body[6][self.ids]+t*.89
        k = .086*np.sin(phase+1.64*x)+.044*np.sin(t*1.73+2*y)
        self.local = (x*(1.+k)+.19*y*np.cos(phase*2.16),
                      y*(1.-k)+.081*x*np.sin(phase+2*x)+.007*np.sin(13*x-2.61*t+phase),
                      z)
        result = super().sample(tide,j,f)
        self.local = source
        return result


def oily_films(col,tide,slick):
    rng = Random(SEED_DRIFT+5)
    g = Skin('Diesel slicks',slick,
             broken_color('Coal slurry',(.003,.004,.005),(.018,.016,.012),123.,.18,.52))
    for i in range(N_OIL+N_DUST):
        dirty = i>=N_OIL
        pos,az = strand(rng,i+1)
        g.adrift(rng,pos,az,.78,turn=.32)
        l = rng.uniform(.22,.93) if not dirty else rng.uniform(.11,.49)
        width = rng.uniform(.075,.235)*l if not dirty else .018*l
        phase = rng.random()*tau
        rows = int(l/.026)+5
        cols = 7 if not dirty else 2
        for j in range(rows+1):
            u = j/rows
            x = (u-.5)*l
            w = width*(sin(pi*u)**.58+.021)*(.7+.23*sin(u*19+phase)+rng.uniform(-.15,.21))
            y = .074*l*sin(phase+6.*u)+.022*l*cos(17*u-phase)
            row = []
            for k in range(cols+1):
                v = 2.*k/cols-1.
                a = y+w*v*rng.uniform(.85,1.16)
                row.append(g.vert(x+rng.uniform(-.004,.004),a,
                                   (.0014 if not dirty else .0021)+rng.uniform(-.00027,.00032)))
            if j:
                for k in range(cols):
                    if (k not in (0,cols-1) or rng.random()>.36) and rng.random()>.024:
                        g.face((last[k],row[k],row[k+1],last[k+1]),int(dirty))
            last = row
        if dirty:
            for j in range(15):
                u = rng.uniform(.06,.98)
                y = .074*l*sin(phase+6.*u)+.022*l*cos(17*u-phase)+rng.gauss(0,.013)
                r = rng.uniform(.0012,.006)
                dome(g,(u-.5)*l,y,.0006,r*1.35,r,.002,1,n=4)
    g.bake(col,tide)


def foam_material():
    # The stretched web is continuous in places, broken into cells elsewhere.
    m = material('Salt froth | cell walls',(.33,.341,.298),.31)
    nt = m.node_tree
    new,link = nt.nodes.new,nt.links.new
    p = nt.nodes.get('Principled BSDF')
    p.location = (-90,330)
    out = nt.nodes.get('Material Output')
    out.location = (570,300)
    coords = new('ShaderNodeAttribute')
    coords.attribute_name = 'SEA_grain'
    coords.location = (-1260,0)
    cells = new('ShaderNodeTexVoronoi')
    cells.voronoi_dimensions = '2D'
    cells.feature = 'DISTANCE_TO_EDGE'
    cells.inputs['Scale'].default_value = 38.
    cells.location = (-940,245)
    link(coords.outputs['Vector'],cells.inputs['Vector'])
    froth = ramp(nt,cells.outputs['Distance'],[(.016,.83),(.078,.45),(.17,.045)],(-688,347))
    n = new('ShaderNodeTexNoise')
    n.noise_dimensions = '4D'
    n.location = (-948,-98)
    n.inputs['Scale'].default_value = 39.
    n.inputs['Detail'].default_value = 2.7
    for f in (1,121):
        n.inputs['W'].default_value = f*.013
        n.inputs['W'].keyframe_insert('default_value',frame=f)
    link(coords.outputs['Vector'],n.inputs[0])
    islands = ramp(nt,n.outputs[0],[(.32,.0),(.45,.07),(.63,.85)],(-688,-35))
    add = new('ShaderNodeMath')
    add.location = (-368,110)
    add.operation = 'ADD'
    add.use_clamp = True
    link(froth,add.inputs[0])
    link(islands,add.inputs[1])
    trans = new('ShaderNodeBsdfTransparent')
    trans.location = (-19,570)
    mix = new('ShaderNodeMixShader')
    mix.location = (310,347)
    link(add.outputs[0],mix.inputs[0])
    link(trans.outputs[0],mix.inputs[1])
    link(p.outputs[0],mix.inputs[2])
    link(mix.outputs[0],out.inputs['Surface'])
    bump = new('ShaderNodeBump')
    bump.location = (-346,-185)
    bump.inputs['Distance'].default_value = .002
    bump.inputs['Strength'].default_value = .51
    link(cells.outputs['Distance'],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    finish_curves(nt,'Froth opening',True)
    return m


class Spume(Skin):
    def bubble(self,x,y,r,aspect,height,mat,birth,death):
        first = len(self.verts)
        dome(self,x,y,.00045,r,r*aspect,r*height,mat,n=6,rows=2 if r>.0092 else 1)
        if not hasattr(self,'life'):
            self.life = []
        self.life += [(i,x,y,birth,death) for i in range(first,len(self.verts))]

    def sample(self,tide,j,f):
        source = self.local
        if hasattr(self,'life'):
            if j==0:
                index,x,y,birth,death = np.array(self.life).T
                self.survival = index.astype(int),x,y,birth,death
            ix,cx,cy,birth,death = self.survival
            active = np.minimum(np.clip((f-birth)/5.,0.,1.),np.clip((death-f)/3.,0.,1.))
            x,y,z = source.copy()
            x[ix] = cx+(x[ix]-cx)*(.13+.87*active)
            y[ix] = cy+(y[ix]-cy)*(.13+.87*active)
            z[ix] = z[ix]*active-.008*(1.-active)
            self.local = (x,y,z)
        out = super().sample(tide,j,f)
        self.local = source
        # Compress the last few cm of the seam, curling in against stone.
        d = (out[:,0]-EDGE-.006)/.027
        out[:,0] = EDGE+.006+.027*np.logaddexp(0.,d)
        return out

    def motion(self,f):
        x,y,yaw,flex = super().motion(f)
        # Detach lacy filaments from the slower surface scum at the wall.
        near = np.clip(1.3-(x-EDGE)*1.8,0.,1.)
        sep = (f-1)/FPS
        x += near*.11*np.sin(1.38*y+.81*sep)*np.sin(.54*sep)
        y += near*.046*sep
        return x,y,yaw,flex


def loose_lace(g,rng,n,x,y,direction,w):
    """Irregular little detached patches on the edge of a larger raft."""
    for _ in range(n):
        off = rng.gauss(0.,w*.79)
        cross = rng.gauss(0.,w*.47)
        px = x+cos(direction)*off-sin(direction)*cross
        py = y+sin(direction)*off+cos(direction)*cross
        size = rng.uniform(.004,.0165)
        ring = []
        for k in range(7):
            a = tau*k/7
            r = size*rng.uniform(.41,1.36)
            ring.append(g.vert(px+1.58*r*cos(a),py+.71*r*sin(a),rng.uniform(.0002,.0021)))
        g.face(ring,0)


def foam_ribbon(g,rng,length,width,bend,seed_angle=0.,resolution=.024):
    # Variable gaps cut through both lobes. Width is the half-width.
    n = max(8,int(length/resolution))
    phase = seed_angle+rng.random()*tau
    last = None
    edge_rng = Random(SEED_WASH+int(length*1729.)+int(phase*8365.))
    for j in range(n+1):
        u = j/n
        x = length*(u-.5)
        y = bend*(4.*u*(1.-u)-.5)+width*(.61*sin(u*11+phase)+.28*sin(u*26-phase))
        w = width*(.06+sin(u*pi)**.51)*(.64+.29*sin(16*u+phase))*rng.uniform(.58,1.46)
        row = [g.vert(x+rng.uniform(-.007,.007),y+w*k*rng.uniform(.56,1.54),
                     .0016+rng.uniform(-.0017,.0031)-.001*abs(k)) for k in (-1.,0.,1.)]
        if j%3==0 and width>.018 and resolution<.05:
            sign = 1 if edge_rng.random()>.5 else -1
            loose_lace(g,edge_rng,edge_rng.randint(1,5),x,y+w*sign*1.32,0.,.043)
        if last and rng.random()>.135:
            for k in range(2):
                if rng.random()>.22:
                    g.face((last[k],row[k],row[k+1],last[k+1]))
        last = row


def foam_streaks(col,tide,froth):
    rng = Random(SEED_WASH)
    g = Spume('Tide seam and trailing spindrift',froth)
    # The foam wedged into the wall meanders out past the edge's occlusion.
    for i in range(N_STREAKS):
        if i<10:
            p = EDGE+rng.uniform(.11,.25),.2+i*1.93+rng.uniform(-.39,.35)
            angle = pi/2+rng.uniform(-.13,.13)
            length = rng.uniform(1.56,2.4)
        elif i<16:
            p = EDGE+rng.uniform(.75,1.06),.81+(i-10)*1.85+rng.uniform(-.7,.4)
            angle = pi/2+rng.uniform(-.32,.32)
            length = rng.uniform(.62,1.57)
        else:
            p,angle = strand(rng,i)
            length = rng.uniform(.38,1.16)
        g.adrift(rng,p,angle,.17 if i<10 else .84,turn=.18)
        foam_ribbon(g,rng,length,rng.uniform(.014,.059),rng.uniform(-.15,.15))
    g.bake(col,tide)


def ship_wash(col,tide,froth):
    # An arc of slush stretching around the stem of each of the seven boats.
    rng = Random(SEED_WASH+1)
    g = Spume('Seven scum arcs | bows and waterlines',froth)
    for i,(x,y,L,W,hd) in enumerate(base.BOATS):
        a = radians(hd)
        c,s = cos(a),sin(a)
        def amidships(theta):
            u,v = .50*L*cos(theta), .527*W*sin(theta)
            return x+u*c-v*s,y+v*c+u*s
        n = 20 if i in (0,1,2) else 10
        for j in range(n):
            t = -1.94+4.19*j/n
            if j%4==0:
                t += rng.uniform(-.23,.23)
            px,py = amidships(t)
            qx,qy = amidships(t+4.19/n)
            g.adrift(rng,((px+qx)*.5,(py+qy)*.5),atan2(qy-py,qx-px),.17,turn=.15)
            l = hypot(qy-py,qx-px)*rng.uniform(.65,1.21)
            foam_ribbon(g,rng,l,rng.uniform(.026,.086),rng.uniform(-.075,.084),
                       resolution=.028 if i in (0,1,2) else .072)
    g.bake(col,tide)


def bubbles(col,tide,froth):
    rng = Random(SEED_WASH+2)
    g = Spume('Flecks and entrained bubbles',froth,
              material('Milk foam',(.47,.49,.438),.28),
              material('Bubble skin',(.105,.12,.099),.097,ior=1.368),
              material('Brown scum',(.18,.165,.118),.29))
    counts = [3]*N_CLUSTERS
    for i in range(N_BUBBLES-sum(counts)):
        counts[rng.randrange(N_CLUSTERS)] += 1
    life = Random(SEED_WASH-13)
    for i,n in enumerate(counts):
        if i%4==2:
            pos = (EDGE+rng.uniform(.78,1.56),rng.uniform(.22,11.9))
            a = rng.uniform(.9,1.87)
        elif i%4==1:
            t = rng.uniform(-.39,1.72)
            x,y,L,W,hd = base.BOATS[0]
            u,v = .52*L*cos(t),.59*W*sin(t)
            pos = x+u*cos(radians(hd))-v*sin(radians(hd)),y+u*sin(radians(hd))+v*cos(radians(hd))
            a = rng.uniform(-.91,.27)
        else:
            pos,a = strand(rng,i//4+1)
        g.adrift(rng,pos,a,.88,turn=.53)
        spread = rng.uniform(.024,.113)
        if i%3!=0:
            foam_ribbon(g,rng,1.9*spread,.26*spread,.13*spread,resolution=.012)
        for k in range(n):
            x,y = rng.gauss(0,spread*.88),rng.gauss(0,spread*.31)
            r = rng.uniform(.003,.0135)
            mat = rng.choice((1,1,2,2,3))
            # A few collapse or rise between waves. Keep neighbouring cells
            # alive to stop whole patches switching on at once.
            born = life.uniform(1,92) if life.random()<.22 else -20.
            pop = life.uniform(16,117) if born<0 and life.random()<.25 else 150.
            g.bubble(x,y,r,rng.uniform(.61,1.17),rng.uniform(.32,.69),mat,born,pop)
    g.bake(col,tide)


class Ripple(Raft):
    def sample(self,tide,j,f):
        tx,ty,yaw,flex = self.motion(f)
        i = self.ids
        age = (f-self.body[8])[i]
        dx,dy,dz = self.local
        u = np.clip(age/31.,0.,1.)
        r = .07+.93*u**.76
        x,y = tx[i]+dx*r,ty[i]+dy*r
        z = tide.level(j,x,y)
        z += dz*(1.-u**1.53)*np.clip(.27+u*4.3,0.,1.)-np.where((age<0)|(age>31),.010,.00031)
        return np.column_stack((x,y,z)).astype('f')


def rings(col,tide):
    rng = Random(SEED_WASH+3)
    g = Ripple('Sporadic impacts',material('Ring crests',(.012,.024,.019),.055,ior=1.337))
    # Local wind ripples mix with little impacts at the heaving spindle.
    mx,my = marker_anchor()
    marker_events = ((-.072,-.137,13),(.14,-.173,46),(.082,-.128,82),(.226,-.105,105))
    for i in range(N_RINGS):
        y = rng.uniform(.56,8.05)
        pos = (rng.uniform(EDGE+.9,EDGE+2.93+.43*y),y)
        phase = rng.random()*tau
        start = rng.uniform(-22,115)
        if i<len(marker_events):
            dx,dy,start = marker_events[i]
            pos = (mx+dx,my+dy)
        if i in (4,5):
            start = 78 if i==4 else 85
            xx,yy,a = Sculler.path(start)
            pos = xx+.32*cos(a),yy+.32*sin(a)
        g.place(pos,0.,-.026,.009,0.,phase,1.,start)
        radius = rng.uniform(.132,.273)
        n = 28
        for a in (1.,.76):
            prev = None
            for j in range(n+1):
                phi = j*tau/n
                row = []
                for offset,h in ((-.022,-.0012),(-.008,.0021),(.0,.0044),
                                 (.008,.0017),(.018,-.0012)):
                    r = radius*a+offset+.003*sin(4.*phi+i)
                    row.append(g.vert(cos(phi)*r,sin(phi)*r*(.945+.063*cos(i)),
                                      h*a*(.79+.31*sin(3*phi+i))))
                if prev and (a==1. or rng.random()>.15):
                    g.bridge(prev,row)
                prev = row
    g.bake(col,tide)


def marker_anchor():
    bx,by,L,W,_ = base.BOATS[0]
    return bx-.405*L,by-.066*W


def net_marker(col,tide):
    """One strayed spindle from an older net, against the dark S2 reflection.
    The weighted eye hangs low. Paint is split along the wood fibres."""
    rng = Random(SEED_MARKER)
    g = Raft('Stray net marker',
          broken_color('Whiting | flecked',(.295,.215,.114),(.746,.707,.558),66.,.12,.32),
          broken_color('Old carmine',(.14,.012,.008),(.587,.058,.021),43.,.18,.36),
          broken_color('Black whipping',(.011,.012,.013),(.045,.036,.029),127.,.18,.46),
          broken_color('Soft pine',(.147,.071,.022),(.44,.244,.074),118.,.15,.49),
          broken_color('Net flax',(.062,.037,.011),(.22,.148,.046),93.,.19,.47),
          material('Old ochre coat',(.351,.188,.018),.38))
    # Offset from the bow in the azimuthal gap between trawler and stone.
    centre = marker_anchor()
    yaw = -.162
    g.place(centre,yaw,-.021,.007,.138,1.37,.08)
    n = 30
    # length from centre, radius, colour band
    profile = [(-.168,.009,2),(-.168,.022,3),(-.161,.025,3),
               (-.134,.026,2),(-.121,.036,2),(-.115,.055,3),(-.106,.06,1),
               (-.074,.066,1),(-.064,.068,0),(-.055,.068,0),(-.022,.069,0),
               (.004,.068,0),(.011,.068,0),(.019,.0675,2),(.054,.065,1),
               (.074,.061,1),(.084,.06,0),(.113,.052,0),(.136,.042,0),
               (.144,.036,0),(.149,.026,3),(.15,.014,3),(.15,.006,2)]
    def axis(u):
        return .012+u*.20
    groove = [rng.uniform(.957,1.01) for _ in range(n)]
    groove[5:8] = [.93,.80,.96]
    last = None
    for j,(x,r,paint) in enumerate(profile):
        row = []
        for i in range(n):
            a = .95+tau*i/n
            radial = r*groove[i]+rng.uniform(-.0011,.0012)
            xx = x+rng.uniform(-.00225,.0022)
            if j in (18,19,20) and i==3:
                xx -= .012
            row.append(g.vert(xx,radial*cos(a),axis(xx)+radial*sin(a)))
        if last:
            for k in range(n):
                l = (k+1)%n
                m = 3 if k in (5,6) or (j>5 and rng.random()<.047) else paint
                if j in (15,16,17) and k in (1,2,3):
                    m = 5
                g.face((last[k],last[l],row[l],row[k]),m)
        else:
            first = row
        last = row
    g.bridge(row,first,2,True)
    for x,r,width,m in ((-.143,.028,.004,4),(.015,.069,.003,2)):
        cord = []
        for j in range(73):
            u = x+.000198*(j-36)
            a = j*tau/24
            cord.append((u,r*cos(a),axis(u)+r*sin(a)))
        g.tube(cord,width,m)
    # Three faded burned tally strikes along the crown.
    for i in range(3):
        x = -.047+i*.014
        path = [(x+.003*sin(j*.18),.067*cos(1.64+j*.087),axis(x)+.067*sin(1.64+j*.087))
                for j in range(8)]
        g.tube(path,.0026,2,4)
    # The cut marline loop trails out of sight into the water.
    g.place(centre,yaw,-.021,.007,.138,1.37,.94)
    path = [(-.146-.115*sin(j*.14),-.058+.06*cos(j*.14),-.009+.012*sin(j*.37))
            for j in range(27)]
    g.tube(path,.0083,4,7)
    for i in range(4):
        path = [(-.14-.02*cos(j*.47)+.006*j+i*.003,-.095-.012*j,
                 .012*cos(i+j*.44)-.002*j) for j in range(10)]
        g.tube(path,[.0032-.00024*j for j in range(10)],2 if i==2 else 4,5)
    g.bake(col,tide)


def marker_wash(col,tide,froth):
    """The wet painted spindle lifts a small ridge above the waterline."""
    rng = Random(SEED_MARKER+8)
    g = Raft('Spindle | wash',
             material('Tension | timber',(.011,.024,.022),.054,ior=1.337),
             froth, material('Spindle | lee bubbles',(.247,.264,.222),.204))
    g.place(marker_anchor(),-.162,-.021,.007,.138,1.37,1.)
    def footprint(a):
        x = -.004+.129*np.copysign(abs(cos(a))**.73,cos(a))
        y = .068*np.copysign(abs(sin(a))**.77,sin(a))*(1.-.13*cos(a))
        return x,y
    last = None
    for i in range(53):
        a = i*tau/52
        x,y = footprint(a)
        row = [g.vert(x*stretch,y*stretch,z) for stretch,z in
               ((.81,.0054),(.97,.0038+.0012*sin(7*a)),(1.08,.0005),(1.23,-.0011))]
        if last:
            g.bridge(row,last)
        last = row
    for i in range(N_MARKER_BUBBLES):
        a = rng.uniform(2.81,5.84)
        x,y = footprint(a)
        r = rng.uniform(.0024,.0076)
        stretch = rng.uniform(1.02,1.51)
        dome(g,x*stretch,y*stretch,.0012,r*1.12,r,r*.59,1 if i%3 else 2,6)
    g.bake(col,tide)


def gull_feathers(col,tide):
    # Pinched grey vanes, bent white quills, and parted barbs near the tips.
    rng = Random(SEED_FEATHERS)
    g = Raft('Sodden primaries',
         broken_color('White vane',(.192,.178,.156),(.658,.631,.553),92.,.12,.48),
         broken_color('Smoke vane',(.048,.053,.061),(.16,.153,.128),127.,.14,.4),
         material('Quill',(.388,.317,.184),.21),
         material('Soot tips',(.035,.041,.038),.24))
    for i in range(N_FEATHERS):
        pos,yaw = strand(rng,3*i+2)
        if i==0:
            pos,yaw = (EDGE+2.025,1.78),-.46
        elif i==1:
            pos,yaw = (EDGE+3.77,6.53),3.32
        elif i==2:
            pos,yaw = (EDGE+1.73,8.67),1.44
        elif i==4:
            pos,yaw = (EDGE+1.36,10.03),-.74
        g.adrift(rng,pos,yaw,1.19,flex=.75,turn=1.24)
        length = rng.uniform(.077,.206)
        if i==0:
            length = .247
        elif i==1:
            length = .269
        elif i==4:
            length = .19
        width = length*rng.uniform(.088,.139)
        phase = rng.uniform(0,tau)
        def spine(t):
            return (length*(t-.5),.15*length*(t-.4)**2,
                    .004+.053*max(0.,t-.41)**2+.0043*sin(t*7+phase))
        g.tube([spine(k/20.) for k in range(21)],[.0023-.000094*j for j in range(21)],2,5)
        for s in (-1,1):
            for j in range(18):
                row = []
                t = .13+.86*j/18
                for u in (t,t+.048):
                    x,y,z = spine(u)
                    p = g.vert(x,y,z)
                    w = width*sin(pi*(u-.125)/.878)**.7*rng.uniform(.851,1.16)*(.89+s*.21)
                    if j==13 and s==1:
                        w *= .51
                    q = g.vert(x+.68*w,y+s*w,
                               z+.49*s*w*sin(5*u+phase)+.0014*cos(1.32*j)+.19*w)
                    row += [p,q]
                mat = 0 if i%3 or i==0 else 1
                if j>12:
                    mat = 3 if i in (0,1,3) and j<17 else 0
                g.face((row[0],row[2],row[3],row[1])[::s],mat)
            # Loose down at the hollow end, lying in the surface tension.
            if i in (0,1,4):
                for j in range(6):
                    x,y,z = spine(.086+.018*j)
                    tip = width*(.28+.46*sin(1.54*j)**2)
                    g.tube([(x,y,z),(x+.004,y+s*tip*.61,z+.0026),
                           (x+.013,y+s*tip,z-.0012)], [.0013,.0011,.00038],0,4)
    g.bake(col,tide)


class Sculler(Raft):
    """One winter herring gull paddles across the trawler reflection.
    Blend rigid head motion down the throat into a separately pitching breast.
    The wakes share its path but deform on the sampled water surface."""
    def part(self,neck=0.,wing=0.,flex=0.):
        self.place((0.,0.),0.,0.,0.,0.,neck,flex,wing)

    @staticmethod
    def path(f):
        t = (f-60)/FPS
        stroke = 5.9*t+.31*sin(t*3.02)
        return (5.895-.229*t+.007*sin(stroke),
                5.93-.052*t+.015*t*t+.008*cos(stroke*.5),
                pi+.22-.127*t+.035*sin(stroke*.5))

    def sample(self,tide,j,f):
        t = (f-60)/FPS
        tx,ty,yaw = self.path(f)
        x,y,z = self.local
        ix = self.ids
        neck = self.body[6][ix]
        wing = self.body[8][ix]
        flex = self.body[7][ix]
        # Glance towards the quay, return to profile, dip to collect a scrap.
        def beat(mid,width):
            return exp(-.5*((f-mid)/width)**2)
        peck = beat(81,5.2)+.13*beat(96,4.7)
        tilt = (.026*sin(t*4.2)-.10*beat(26,8)+.87*peck)*neck
        turn = (.64*beat(26,7)-.27*beat(53,5)+.12*sin(t*2.4)+.27*beat(102,6))*neck
        a,b = x-.107,z-.080
        xx = a*np.cos(tilt)+b*np.sin(tilt)
        zz = -a*np.sin(tilt)+b*np.cos(tilt)
        x = .107+xx*np.cos(turn)-y*np.sin(turn)+.024*peck*neck
        y = xx*np.sin(turn)+y*np.cos(turn)
        z = .080+zz-.022*peck*neck
        z += (.012*beat(39,2.6)+.0025*np.sin(t*4.+wing))*np.maximum(0.,wing)
        stroke = 5.9*t+.31*sin(3.02*t)
        y += flex*.008*np.sin(19*x-stroke)
        z += flex*.0012*np.sin(40*x-2*stroke)
        cy,sy = cos(yaw),sin(yaw)
        dx,dy = x*cy-y*sy,x*sy+y*cy
        # Buoyancy averaged over the waterplane. Breast presses down on a lunge.
        u = np.array([0.,.132,-.132,0.,0.])
        v = np.array([0.,0.,0.,.074,-.074])
        h,p,q,l,r = tide.level(j,tx+u*cy-v*sy,ty+u*sy+v*cy)
        gx = (p-q)/.264-.052*peck+.015*sin(stroke)
        gy = (l-r)/.148+.027*sin(.5*stroke-.6)
        body = (2*h+p+q+l+r)/6.+gx*x+gy*y+.0027*cos(stroke+.38)
        dx -= (gx*cy-gy*sy)*z*(1.-flex)
        dy -= (gy*cy+gx*sy)*z*(1.-flex)
        level = body*(1.-flex)+tide.level(j,tx+dx,ty+dy)*flex
        return np.column_stack((tx+dx,ty+dy,level+z)).astype('f')


def swimmer(col,tide,froth):
    rng = Random(3381)
    g = Sculler('Gull | winter visitor',
        broken_color('Salt white breast',(.39,.363,.326),(.663,.652,.617),131.,.36,.62,.00033),
        broken_color('Gull grey',(.102,.122,.147),(.302,.329,.358),137.,.35,.67,.00041),
        material('Folded primaries',(.013,.018,.023),.34),
        material('Wing edges',(.343,.362,.369),.53),
        material('Tail',(.49,.48,.435),.41),
        material('Bill | horn',(.76,.389,.037),.32),
        material('Bill | lip',(.193,.065,.015),.32),
        material('Gony spot',(.47,.039,.008),.26),
        material('Eye',(.006,.004,.003),.095),
        material('Iris',(.507,.337,.059),.18),
        material('Winter streaks',(.22,.19,.157),.51))
    # Body sections are transverse. Pinch the lower sides in toward the keel.
    g.part()
    prev = None
    for x,w,z,h in ((-.222,.004,.053,.004),(-.195,.027,.049,.017),(-.163,.043,.042,.030),
                    (-.117,.066,.029,.050),(-.051,.084,.023,.069),(.007,.091,.022,.078),
                    (.062,.089,.025,.083),(.099,.080,.029,.085),(.127,.070,.029,.080),
                    (.155,.052,.030,.066),(.174,.030,.033,.045),(.182,.013,.034,.022),
                    (.184,.002,.035,.003)):
        row = []
        for i in range(24):
            a = tau*i/24
            row.append(g.vert(x,w*cos(a)*(1+.094*sin(a)),z+h*sin(a)))
        if prev:
            g.bridge(prev,row,0,True)
        prev = row
    # Neck, cheek and crown in one loft. The forehead runs into the culmen.
    prev = None
    for z,cx,w,d,weight in ((.024,.079,.071,.071,0.),(.057,.092,.073,.079,.04),
                          (.082,.103,.066,.070,.12),(.108,.113,.057,.057,.36),
                          (.13,.128,.049,.049,.65),(.149,.143,.049,.055,.92),
                          (.161,.152,.051,.061,1.),(.174,.157,.052,.064,1.),
                          (.191,.156,.05,.061,1.),(.206,.155,.045,.053,1.),
                          (.218,.154,.037,.042,1.),(.225,.151,.025,.031,1.),
                          (.229,.149,.011,.015,1.),(.2296,.149,.0002,.0002,1.)):
        g.part(weight)
        row = []
        for i in range(26):
            a = tau*i/26
            row.append(g.vert(cx+d*cos(a),w*sin(a)*(1.-.097*cos(a)),z+.003*sin(a)**2))
        if prev:
            g.bridge(prev,row,0,True)
        prev = row
    g.part(1.)
    for side in (-1,1):
        # Small tawny streaks down the ear coverts in winter plumage.
        for i in range(21):
            a = rng.uniform(1.77,2.96)
            z = rng.uniform(.156,.206)
            size = 1.-((z-.179)/.067)**2
            x,y = .155+.062*cos(a)*size,.052*side*sin(a)*size*(1.-.097*cos(a))
            g.face((g.vert(x,y,z),g.vert(x-.009,y+.0008*side,z-.012),
                    g.vert(x-.0021,y+.0005*side,z-.001)),10)
        for rad,offset,idx in ((.0085,.046,7),(.0072,.047,8),(.0059,.0481,9),(.00365,.0492,8)):
            g.tube([(.178,side*(offset-.003),.188),(.178,side*offset,.188),
                    (.178,side*(offset+.0007),.188)], [rad,rad,.8*rad],idx,12)
        g.tube([(.159,side*.046,.198),(.18,side*.045,.196),(.197,side*.035,.192)],
               [.005,.004,.002],0,6)
    # Heavy hooked upper mandible, reddish spot and a fine dark gape below.
    for upper in (True,False):
        last = None
        for x,w,z,h in ((.191,.02,.171,.011),(.215,.014,.17,.0108),(.236,.011,.168,.0088),
                       (.256,.009,.166,.009),(.267,.008,.164,.010),(.277,.005,.16,.007),
                       (.282,.001,.155,.002)):
            row = []
            for i in range(12):
                a = tau*i/12
                row.append(g.vert(x-(0 if upper else .09*(x-.19)),w*cos(a),
                                  z+h*((.83+.84*sin(a)) if upper else (-.57+.49*sin(a)))))
            if last:
                for i in range(12):
                    k = (i+1)%12
                    m = 6 if i in ((8,9) if upper else (2,3)) else 5
                    if not upper and .255<x<.27 and m==5:
                        m = 7
                    g.face((last[i],last[k],row[k],row[i]),m)
            last = row
    # Rounded white rectrices beneath overlapping, dark-tipped folded wings.
    def feather(start,tip,w,normal,mat,band=False):
        prev = None
        for j in range(8):
            t = (0.,.19,.38,.59,.78,.87,.96,1.)[j]
            a,b,c = [u*(1-t)+v*t for u,v in zip(start,tip)]
            size = w*(.11+sin(pi*t**1.27)**.46)
            row = [g.vert(a+.004*k*k,b+normal[0]*size*k,c+normal[1]*size*k+.0023*(1.-k*k))
                   for k in (-1,0,1)]
            if prev:
                g.bridge(prev,row,0 if band and j>=6 else (3 if not band and j==7 else mat))
            prev = row
    g.part()
    for i in range(-5,6):
        feather((-.06,i*.005,.047),(-.262+.001*i*i,.0126*i,.077-.00058*i*i),.013,(1.,0.),4)
    for side in (-1,1):
        g.part(wing=1 if side>0 else .45)
        last = None
        for x,y,w,z,h in ((.093,.049,.002,.074,.002),(.07,.055,.019,.072,.023),
                         (.036,.058,.029,.072,.035),(-.018,.054,.04,.067,.046),
                         (-.081,.049,.038,.065,.046),(-.139,.043,.032,.071,.037),
                         (-.19,.032,.027,.082,.026),(-.226,.023,.021,.091,.016),
                         (-.257,.017,.011,.097,.008),(-.279,.012,.002,.102,.001)):
            row = [g.vert(x,side*(y+w*cos(i*tau/16)),z+h*sin(i*tau/16)) for i in range(16)]
            if last:
                g.bridge(last[:: -side],row[:: -side],2 if x<-.224 else 1,True)
            last = row
        for i in range(7):
            feather((-.115-.006*i,side*(.042-.004*i),.077+.003*i),
                    (-.23-.014*i,side*(.058-.008*i),.076+.006*i),.012,(side*.81,.59),2,True)
        for i in range(11):
            a = -.82+i*.221
            feather((.035,side*(.056+.033*cos(a)),.069+.036*sin(a)),
                    (-.145-i*.005,side*(.044+.034*cos(a)),.077+.042*sin(a)),.0095,
                    (-side*sin(a),cos(a)),3 if i%5==1 else 1)
    g.bake(col,tide)

    g = Sculler('Gull | bow wave and paddle wash',
                 material('Feather wake',(.013,.037,.036),.051,ior=1.384),froth,
                 material('Feather wake | trapped air',(.33,.346,.304),.156))
    g.part(flex=1.)
    for side in (-1,1):
        for k in range(4):
            last = None
            for j in range(43):
                u = j/42
                x = .18-.845*u-.097*k
                y = .103*(1.-exp(-u*17))+.28*u**1.64+.049*k
                phase = u*14+side*2+k*1.44
                y += .009*sin(phase)
                amp = (.016-.0026*k)*(.62+.38*cos(phase))*(1.-u**2)
                row = [g.vert(x,side*(y+w),amp*h-.00085) for w,h in
                       ((-.034,-.12),(-.012,.7),(0.,1.),(.018,.37),(.041,-.18))]
                if last:
                    g.bridge(row,last)
                if j>1 and rng.random()<.38 and k<2:
                    loose_lace(g,rng,4,x,side*y,.0,.035)
                    if k==0:
                        r = rng.uniform(.003,.008)
                        dome(g,x,side*y,amp,r*1.38,r,r*.54,2,n=5)
                if j<16 and k==0 and j>1:
                    loose_lace(g,rng,6,x,side*y,.0,.028)
                    if side==1:
                        dome(g,x,y,.0048,.009,.006,.004,2,n=6)
                last = row
    g.bake(col,tide)


# Three catchments, at the wall in front, the trawler, and just under its
# stem. The inner edge of the first two banks of debris hides behind the
# coping. Extend to the outside curl of those eddies for S1 and S2.
TRAPS = (
    ((4.13, .37), (4.32,1.21), (4.07,2.31), (4.41,3.46)),
    ((4.51,8.27), (4.96,9.19), (5.37,9.58), (4.81,10.19)),
    ((7.40,5.37), (7.99,4.91), (6.79,7.62), (7.22,7.34))
)


def driftwood(col,tide):
    """Strapped corner of a broken fish-box lid, with torn spruce fibres."""
    rng = Random(20681)
    g = Raft('Loose crate lid',
             broken_color('Wood | scuffed ochre',(.086,.037,.011),(.285,.138,.053),53.),
             broken_color('Wood | limewash',(.103,.082,.043),(.449,.362,.205),49.),
             broken_color('Wood | grey',(.04,.044,.033),(.184,.153,.095),66.),
             broken_color('Wood | dark red',(.07,.012,.005),(.412,.054,.011),74.),
             material('Wet nail',(.13,.081,.045),.161,.71),
             material('Wood | splinter',(.411,.261,.12),.29),
             material('Wood | flake print',(.025,.021,.017),.34))
    g.adrift(rng,(7.76,5.34),-.39,.76,flex=0.,turn=.57)
    def slat(x0,x1,y,w,z,h,m,cross=False):
        def point(x,v,r):
            return (y+v,x,z+r) if cross else (x,y+v,z+.035*v+r)
        last = None
        for j in range(12):
            v = w*(j/11-.5)
            end = x1+rng.uniform(-.017,.007) if cross else x1+rng.uniform(-.076,.047)
            a = x0+rng.uniform(-.004,.004)
            row = [g.vert(*point(x,v,r)) for x,r in
                   ((a,-h),(a,-.002),(a+.002,0.),(end-.002,0.),(end,-.002),(end,-h))]
            if last:
                for k in range(6):
                    l = (k+1)%6
                    face = (last[k],last[l],row[l],row[k])
                    g.face(face[::-1] if cross else face,5 if k in (3,4) else m if k!=2 or j%7 else 0)
            else:
                g.face(row,2)
            last = row
            if j in (2,4,6,7,8,9):
                t = 1 if cross else -1
                g.face([g.vert(*point(x,r,.00065)) for x,r in
                        ((end,v),(end-.09,v+.002*t),(end-.03,v-.001*t))],5 if j%2 else 2)
        g.face(row[::-1],2)
    for i,(x,m) in enumerate(((.237,0),(.272,1),(.152,2),(.02,0))):
        y = (i-1.5)*.068
        slat(-.245,x,y,.064,.007,.021,m)
        dome(g,-.174,y,.029,.006,.006,.004,4,n=7)
        if i in (0,1):
            for j in range(3):
                a = -.081+j*.013
                g.face([g.vert(a+u,y+v,.0086+.035*v) for u,v in
                        ((0.,-.024),(.006,-.024),(.008,.023),(.002,.023))],6)
    slat(-.155,.143,-.17,.069,.028,.022,3,True)
    rigid_slat(g,col,tide,.52)


def shore_cast(col,tide):
    """Bottle, can, offcuts, fish heads, partly pulped wrappers, leaves and
    crate chips each have their own small orbit. No flat scatter on the bay."""
    rng = Random(45745)
    g = Raft('Eddy catch | hard pieces',
         broken_color('Cork crumb',(.102,.037,.013),(.496,.24,.067),96.,.19,.45),
         broken_color('Sunken cork',(.049,.022,.009),(.224,.086,.018),114.,.15,.35),
         broken_color('Flaking lead red',(.086,.017,.01),(.54,.094,.024),77.,.18,.47),
         material('Spruce | raw ends',(.382,.228,.113),.21),
         material('Glass | stout',(.016,.064,.039),.089,.285,1.548),
         broken_color('Old gummed stock',(.21,.175,.09),(.581,.483,.264),69.,.15,.34),
         material('Crown cap',(.351,.132,.026),.198,.55),
         material('Tin rim',(.274,.278,.252),.224,.76),
         material('Can | faded navy',(.018,.039,.047),.217,.39),
         broken_color('Herring | cheek',(.181,.199,.193),(.452,.526,.532),126.,.16,.32,.0008,.48),
         material('Herring | dark ridge',(.03,.066,.075),.184,.46),
         material('Herring | cut gill',(.13,.012,.009),.186),
         material('Herring | eye',(.017,.012,.009),.079,.33),
         material('Herring | iris',(.622,.387,.087),.172,.57))
    # Distinct rolled profiles. Keep the void below water opaque.
    def profile(rows,tilt,n):
        prev = None
        for x,r,m in rows:
            row = []
            for j in range(n):
                a = tau*j/n
                r1 = r*(1.-.11*sin(a+.4)**6) if m==8 else r
                row.append(g.vert(x,r1*cos(a),r1*sin(a)+tilt*x+.002))
            if prev:
                g.bridge(prev,row,m,True)
            else:
                g.face(row[::-1],m)
            prev = row
        g.face(row,rows[-1][-1])
    g.adrift(rng,(4.68,1.27),-.19,.92,flex=0.,turn=.72)
    profile(((-.12,.030,4),(-.115,.036,4),(-.083,.037,4),(-.077,.0375,5),
             (-.07,.0375,2),(-.021,.0375,5),(-.014,.0375,2),(.013,.037,4),
             (.036,.028,4),(.05,.017,4),(.099,.013,4),(.102,.016,4),(.114,.016,6)),.137,22)
    for a in (1.6,1.83,2.02):
        g.tube([(-.061,.0372*cos(a),.0391*sin(a)-.006),(-.027,.0374*cos(a),.0391*sin(a)-.001)],.00145,8,4)
    g.adrift(rng,(5.097,8.905),-.58,.49,flex=0.,turn=1.03)
    profile(((-.083,.043,7),(-.079,.044,7),(-.073,.039,8),(-.034,.039,8),
             (-.03,.039,5),(-.013,.0395,2),(.01,.038,5),(.054,.039,8),
             (.056,.043,7),(.06,.043,7),(.06,.035,7),(.05,.027,8)),.194,16)
    for i,(x,y,a,l) in enumerate(((4.36,.34,.48,.14),(7.04,7.41,-.45,.118),(4.73,8.8,2.74,.101))):
        g.adrift(rng,(x,y),a,.83,flex=.13,turn=1.1)
        prev = None
        for k,(u,r) in enumerate(((-.53,.15),(-.435,.23),(-.16,.275),(.08,.259),
                                 (.32,.178),(.49,.082),(.54,.023))):
            row = []
            for j in range(16):
                ph = tau*j/16
                row.append(g.vert(l*(u+rng.uniform(-.064,.067)*(k==0)),l*r*cos(ph),
                                  .004+l*(r*.8*sin(ph)+.056*u)))
            if prev:
                for j in range(16):
                    b = (j+1)%16
                    m = 11 if k==1 else (10 if 13<=j or j<2 else 9)
                    g.face((prev[j],prev[b],row[b],row[j]),m)
            else:
                g.face(row[::-1],11)
            prev = row
        for k in range(7):
            a = tau*k/7+.16*i
            y = l*.15*cos(a)
            z = l*.119*sin(a)
            g.tube([(-l*.49,y,z),(-l*.55,y+.004,z+.007),
                    (-l*(.57+.051*sin(k)),y-.006,z+.01*cos(k))],
                    [.0051,.0033,.0017],11,4)
        dome(g,l*.125,-l*.057,l*.209+.0032,.015,.013,.0065,13,n=10)
        dome(g,l*.125,-l*.057,l*.219+.0054,.009,.009,.0063,12,n=10,rows=2)
        dome(g,l*.125-.003,-l*.057-.003,l*.219+.0105,.0025,.0025,.0014,9,n=5)
        g.tube([(l*(.44-.05*j),-l*(.077+.028*j),l*.085) for j in range(5)],.0018,12,4)
    # Cinders, torn cork ends and pieces of crate splintered along the grain.
    for i in range(48):
        group = TRAPS[i%3]
        cx,cy = group[rng.randrange(4)]
        x,y = rng.gauss(cx,.167),rng.gauss(cy,.247)
        g.adrift(rng,(x,y),rng.uniform(-pi,pi),rng.uniform(.49,1.15),flex=.23,turn=1.31)
        if i<23:
            w = rng.uniform(.012,.035)
            top = rng.uniform(.007,.031)
            m = rng.choice((0,0,1,1,2))
            base_row, rim, cap = [],[],[]
            for j in range(7):
                a = tau*j/7
                r = rng.uniform(.61,1.21)*w
                u,v = cos(a)*r,sin(a)*r*.74
                h = top*rng.uniform(.62,1.18)
                base_row.append(g.vert(u,v,-.013))
                rim.append(g.vert(u,v,h-.003))
                cap.append(g.vert(u*.83,v*.83,h))
            g.bridge(base_row,rim,m,True)
            g.bridge(rim,cap,m,True)
            g.face(cap,m if i%3 else 0)
        else:
            m = rng.choice((1,1,2,3,8))
            l,w = rng.uniform(.037,.172),rng.uniform(.008,.028)
            prev = None
            for j in range(4):
                y = (j/3-.5)*w
                r = rng.uniform(.19,.75)*l
                row = [g.vert(x,y,h-.11*x) for x,h in ((-.48*l,-.012),(-.48*l,.007),(r,.007),(r,-.012))]
                if prev:
                    g.bridge(prev,row,3 if j==2 else m,True)
                else:
                    g.face(row,m)
                prev = row
            g.face(row[::-1],m)
    hard = g.bake(col,tide,False)
    # Keep the can and the chips angular. Soften the facets of the rolled
    # green bottle and the fish cheeks without smoothing the sawn ends.
    for face in hard.data.polygons:
        if face.material_index in (4,9,10,13):
            face.use_smooth = True

    g = Fronds('Eddy catch | frayed ribbons',
            broken_color('Old brown kelp',(.032,.014,.006),(.189,.084,.014),41.,.102,.235),
            broken_color('Deep olive',(.028,.036,.006),(.165,.174,.021),38.,.09,.22),
            broken_color('Autumn yellow',(.099,.026,.007),(.512,.269,.029),46.,.127,.242),
            broken_color('Paper | pulp',(.138,.119,.075),(.47,.435,.292),51.,.153,.363),
            material('Paper | bleached red',(.341,.041,.021),.19),
            material('Rachis',(.347,.31,.234),.16))
    for i in range(48):
        cx,cy = TRAPS[i%3][rng.randrange(4)]
        pos = rng.gauss(cx,.15),rng.gauss(cy,.308)
        g.adrift(rng,pos,rng.uniform(-pi,pi),speed=rng.uniform(.62,1.26),turn=.94)
        m = i%2 if i<24 else 2 if i<35 else 3
        l = rng.uniform(.16,.43) if i<24 else rng.uniform(.059,.163)
        w = rng.uniform(.009,.027) if i<35 else rng.uniform(.018,.051)
        phase = rng.random()*tau
        stem = []
        last = None
        first = len(g.faces)
        for j in range(9):
            u = j/8
            a = l*(u-.5)
            b = l*(.109*sin(6*u+phase)+.09*u*u)
            h = .004+.012*sin(u*9+phase)
            stem.append((a,b,h+.001))
            row = []
            for side in (-1,0,1):
                r = w*(.12+.84*sin(pi*u)**.57)
                v = r*rng.uniform(.72,1.28)*side
                if i%3==1 and side==1 and j==6:
                    v *= .07
                row.append(g.vert(a+.13*v,b+v,h+.48*v*sin(phase+u*13)-.143*abs(v)))
            if last:
                g.bridge(row,last,2 if i<16 and j>=7 else 4 if i>34 and i%3==0 and j==3 else m)
            last = row
        g.thickness(first,.0013)
        if i%4==0:
            g.tube(stem,[.0023-j*.0002 for j in range(9)],5,4)
    g.bake(col,tide)


class Bilge(Raft):
    """Follow Morven's surge and yaw at the waterline, allowing the outer
    frill to be drawn out and then caught again a fraction later."""
    def sample(self,tide,j,f):
        bx,by,L,W,hd = base.BOATS[0]
        orbit = f*tau/84.
        bx += .051*sin(.68*orbit+.53)
        by += .038*cos(.75*orbit)
        a = radians(hd)+.009*sin(.75*orbit)
        t = (f-60.)/FPS
        along,off,z = self.local
        p = along+.036*t+.028*np.sin(3.2*t+along*2.74)
        s = p*2/L
        stem,stern = np.maximum(s,0.), np.maximum(-s,0.)
        # A shipwright's waterline, sampled from the trawler's beam and
        # curved stem. Offset is measured to port in vessel coordinates.
        u = p-L*(.047*stem**3-.018*stern**2)
        v = .5*W*(1-.985*(.788*stem**2+.212*stem**4)-.249*stern**3-.238*stern**8)
        v *= .864-.084*(stem**3+stern**3)
        push = .027*np.sin(3.7*t+3*p)+.014*np.sin(t*5-11*p)
        v += off*(1.+.27*np.sin(4*p+2.7*t))+push
        x = bx+u*cos(a)-v*sin(a)
        y = by+u*sin(a)+v*cos(a)
        return np.column_stack((x,y,tide.level(j,x,y)+z)).astype('f')


def waterline(col,tide,froth):
    # Patches of dirty cream colour interleaved with dark open water. The
    # longest ribbons and the outer bubbles move at different speeds.
    rng = Random(7901)
    g = Bilge('Morven | port side wash',froth,
          material('Slush | sand',(.297,.263,.171),.212),
          material('Slush | empty cells',(.084,.116,.104),.113,ior=1.373),
          material('Slush | opaque',(.557,.536,.445),.238))
    g.place((0.,0.),0.,0.,0.,0.,0.)
    for k in range(3):
        prev = None
        for j in range(276):
            x = -2.97+j*.029
            gap = sin(4.4*x+k)+.51*sin(14.7*x-3.*k)+.18*sin(34.2*x)
            center = .052+.112*k+.057*k*sin(x*2.7)+.024*sin(15*x+k)
            w = (.117 if k==0 else .083-.021*k)*(.73+.31*gap)*rng.uniform(.69,1.39)
            row = [g.vert(x+rng.uniform(-.009,.009),center+w*q*rng.uniform(.55,1.52),
                          rng.uniform(.0004,.0064)) for q in (-1.,-.36,.24,1.)]
            if prev and gap>-.99+.42*k:
                for l in range(3):
                    if rng.random() > (.065 if l==1 else .28)+k*.106:
                        g.face((prev[l],row[l],row[l+1],prev[l+1]))
                if rng.random()<.51:
                    loose_lace(g,rng,4,x,center+w*1.38,.1,.052)
                if rng.random()<.38:
                    r = rng.uniform(.006,.023)
                    dome(g,x,center+w*rng.uniform(-1.2,1.55),.002,r,r*.8,r*.68,rng.choice((1,2,3)),6)
            prev = row
    g.bake(col,tide)

    # Foam spirals come free of the wall, and disperse into threads and
    # brown bubbles in the eddies catching box wood and the loose spindle.
    g = Spume('Windrows | foam islands',froth,
              material('Dirty spume',(.233,.225,.157),.266),
              material('Strained foam',(.493,.498,.419),.208))
    centers = ((3.63,1.67,1.6,2.4,.12),(3.84,3.28,1.24,1.8,.115),
              (4.14,.18,1.11,1.3,.09),(4.07,4.71,1.49,1.79,.10),
              (4.41,7.02,1.16,1.65,.09),(4.72,8.48,1.19,1.18,.10),
              (5.03,9.65,.58,1.13,.094),(4.56,9.29,1.51,1.03,.075),
              (6.88,7.64,-.65,1.46,.109),(7.72,5.13,-.27,1.16,.085),
              (4.53,1.13,.18,.96,.073),(6.19,2.17,-.08,1.03,.069),
              (7.03,3.13,.98,.73,.047),(4.8,.52,.1,.67,.062))
    for k,(x,y,angle,l,w) in enumerate(centers):
        g.adrift(rng,(x,y),angle,speed=rng.uniform(.57,1.27),turn=.5)
        ph = rng.uniform(-pi,pi)
        for arm in range(2):
            prev = None
            n = int(l/.023)
            for j in range(n):
                u = j/n
                gap = sin(12*u+ph)+.39*sin(27*u)
                x = (u-.5)*l
                y = .17*l*sin(3.24*u+ph)+.031*sin(17*u+ph)+arm*(.091+.081*cos(u*7))
                v = w*(.31+.28*gap+.43*sin(u*pi))*rng.uniform(.41,1.21)/(1+arm)
                row = [g.vert(x+rng.uniform(-.007,.007),y+v*q*rng.uniform(.71,1.61),
                              rng.uniform(.0003,.0048)) for q in (-1.,0.,1.)]
                if prev and v>.001:
                    for h in range(2):
                        if rng.random()<.67-.23*arm:
                            g.face((prev[h],row[h],row[h+1],prev[h+1]))
                    if rng.random()<.21:
                        loose_lace(g,rng,rng.randint(2,6),x,y+v*1.3,.2,.064)
                    if arm==0 and rng.random()<.16:
                        r = rng.uniform(.005,.015)
                        g.bubble(x,y+v*.95,r,.91,.42,rng.choice((1,2)),-5.,rng.uniform(25.,184.))
                prev = row
    g.bake(col,tide)


def rainbow(col,tide,slick):
    """Patches of slick from the engines: a long iridescent filament inside
    a ragged outer band. Coloured film thins out in the curl at the end."""
    rng = Random(8964)
    g = Skin('Four slicks | wind sheared',slick,
             broken_color('Carbon in oil',(.008,.009,.006),(.036,.026,.013),64.,.15,.27))
    for i,(x,y,a,length,width) in enumerate(((4.82,9.40,1.33,1.22,.153),
                     (6.42,4.58,.16,1.93,.195),(4.18,2.19,1.38,1.83,.149),
                     (7.83,6.84,-.52,2.31,.31))):
        g.adrift(rng,(x,y),a,speed=.91,turn=.35)
        for k in range(3):
            prev = None
            phase = i*1.314
            for j in range(64):
                u = j/63.
                x = length*(u-.5)
                y = .127*sin(5*u+phase)+.042*sin(13*u-phase)
                v = width*(.77+.24*sin(8*u+phase)+.15*sin(31*u))*(.016+sin(u*pi)**.71)
                y += (k-1)*v*.97
                row = [g.vert(x+rng.uniform(-.006,.006),y+v*q*(.57 if k==1 else .37)*rng.uniform(.59,1.28),
                              .0022+rng.uniform(-.00035,.00036)) for q in (-1.,-.4,.4,1.)]
                if prev:
                    for h in range(3):
                        if rng.random() < (.93 if k==1 else .61):
                            g.face((prev[h],row[h],row[h+1],prev[h+1]))
                    if k!=1 and j%7==1:
                        for _ in range(5):
                            u1 = x+rng.uniform(-.04,.04)
                            v1 = y+rng.uniform(-.052,.052)
                            r = rng.uniform(.008,.051)
                            g.face([g.vert(u1+r*cos(a1),v1+r*.21*sin(a1),.0031)
                                    for a1 in (0.,1.2,2.,3.14,4.67,5.7)],1)
                prev = row
    g.bake(col,tide)


def snags(col,tide):
    """Blade wraps the replacement floats. Free ends fold back into the water."""
    g = CorkRun('Snagged dulse and torn weed',
           broken_color('Kelp | ochre',(.069,.055,.006),(.331,.224,.032),61.,.115,.25),
           broken_color('Dulse | old wine',(.061,.011,.007),(.202,.046,.019),88.,.11,.29),
           material('Seaweed | pale stalk',(.204,.162,.032),.172))
    rng = Random(221)
    for k in (5,12):
        u = FLOAT_AT[k]
        h,r = cork_geometry(Random(SEED_LINE+51*k),k)
        z = float_lift(u)
        g.section(u,pivot=z)
        path = []
        for j in range(16):
            phi = -.34+j*.237
            path.append((h*.25+.012*sin(2*phi), (r+.003)*cos(phi), z+(r+.004)*sin(phi)))
        g.tube(path,.0049,2,6)
        prev = None
        first = len(g.faces)
        for i,(x,y,w) in enumerate(path):
            row = [g.vert(x+q*rng.uniform(.009,.018),y+.003*sin(i+q),w-.002*q*q) for q in (-1.,0.,1.)]
            if prev:
                g.bridge(row,prev,k%2)
            prev = row
        g.thickness(first,.0015)
        for i in range(7):
            g.section(u,.88)
            l = rng.uniform(.125,.294)
            angle = -1.64+rng.uniform(-1.32,1.07)
            prev = None
            first = len(g.faces)
            for j in range(12):
                t = j/11.
                a = angle+.57*sin(4*t+i)
                x = .013+t*l*cos(a)
                y = -r+t*l*sin(a)
                height = .003+.013*sin(t*9+i)*t
                width = (.16+sin(t*pi)**.65)*rng.uniform(.007,.021)
                row = [g.vert(x-q*width*sin(a),y+q*width*cos(a),
                              height+.007*q*cos(t*12+i)-.003*q*q) for q in (-1,0,1)]
                if prev:
                    g.bridge(row,prev,k%2 if j<10 or i%3 else 2)
                prev = row
            g.thickness(first,.0011)
    g.bake(col,tide)


class Rain(Raft):
    """Impacts sampled on the triangular skin, without particles or caches."""
    def sample(self,tide,j,f):
        cx,cy,ph,scale,duration,_,_,_,birth = self.body
        ix = self.ids
        age = (f-birth)/duration
        t = np.clip(age,0.,1.)
        r = (.11+.89*t**.76)*scale
        cx = cx-.022*t+.007*np.sin(ph+t*2.6)
        cy = cy+.011*t
        dx,dy,h = self.local
        x,y = cx[ix]+r[ix]*dx,cy[ix]+r[ix]*dy
        a = (.48+.52*np.minimum(1.,t*6.))*(1.-t**1.83)
        z = tide.level(j,x,y)+h*a[ix]
        z -= np.where((age[ix]<0.)|(age[ix]>=1.),.013,.00043)
        return np.column_stack((x,y,z)).astype('f')


def drizzle(col,tide):
    rng = Random(191148)
    g = Rain('Drizzle | pinpricks',material('Impact | capillary front',(.014,.033,.036),.071,ior=1.369))
    for i in range(150):
        if i%5==1:
            x,y = rng.uniform(4.47,5.27),rng.uniform(8.18,10.36)
        elif i%5==2:
            x,y = rng.uniform(4.23,7.38),rng.uniform(3.93,6.93)
        elif i%5==3:
            x,y = rng.uniform(6.52,8.17),rng.uniform(2.58,5.33)
        else:
            x,y = rng.uniform(3.87,5.82),rng.uniform(.07,3.56)
        birth = .80*i+rng.uniform(-3.43,2.06)
        r = rng.uniform(.045,.087)
        g.place((x,y),rng.random()*tau,r,rng.uniform(11.,18.),0.,0.,event=birth)
        prev = None
        for j in range(14):
            a = tau*j/13
            q = 1.+.039*sin(3.*a+i)
            row = [g.vert(q*u*cos(a),q*u*sin(a)*.96,h*(1.+.16*sin(5*a))) for u,h in
                   ((.76,-.002),(1.,.0044),(1.19,-.0026))]
            if prev:
                g.bridge(row,prev)
            prev = row
    g.bake(col,tide)


def spindle_eddy(col,tide,froth):
    # A tide mark of air trapped at the marker, and a little thread of half
    # collapsed foam riding the bow wash in the slot behind the bollard.
    g = Raft('Spindle | lee eddy and flax',froth,
             material('Spindle | wash pearls',(.542,.517,.397),.207),
             material('Spindle | old cord',(.283,.167,.052),.226),
             material('Spindle | frayed end',(.437,.34,.141),.236))
    g.place(marker_anchor(),-.162,-.021,.007,.138,1.37,1.)
    rng = Random(61987)
    for k in range(3):
        prev = None
        for j in range(41):
            a = 1.58+4.88*j/40
            q = 1.22+.24*k+.13*sin(5*a+2*k)
            x,y = q*.138*cos(a),q*.076*sin(a)
            width = rng.uniform(.005,.023)
            row = [g.vert(x+cos(a)*width*h,y+sin(a)*width*h,rng.uniform(.001,.0048)) for h in (-1,0,1)]
            if prev and rng.random()>.31+.19*k:
                g.bridge(row,prev)
            if rng.random()<.34:
                loose_lace(g,rng,4,x,y,0.,.032)
                r = rng.uniform(.004,.012)
                dome(g,x,y,.002,r,r*.78,r*.64,1,n=5)
            prev = row
    # A fraying splice and the last hand's breadth of line are still caught.
    for twist in (0.,pi):
        path = []
        for i in range(40):
            t = i/39.
            x = -.131-.24*t-.037*sin(4.92*t)
            y = -.116*t-.066*sin(3.6*t)
            z = .007-.014*t+.012*sin(8.31*t)
            path.append((x,y+.0045*sin(twist+33*t),z+.0045*cos(twist+33*t)))
        g.tube(path,.0055,2 if twist else 3,5)
    for k in range(6):
        g.tube([(-.327-.073*t/8,-.077-.009*t+.011*k,
                 .006*cos(k+t*.71)-.00083*t) for t in range(9)],
               [.0028-.000295*t for t in range(9)],3 if k%2 else 2,4)
    g.bake(col,tide)



def marker_weed(col,tide):
    """A short olive frond held by the marker's loose whipping. The pivot
    rides the cord while the thin blades lag behind the current."""
    g = Fronds('Spindle | bladder wrack',
               broken_color('Marker wrack | bronze',(.065,.035,.007),(.314,.181,.033),52.,.096,.277),
               broken_color('Marker wrack | olive',(.041,.05,.008),(.236,.216,.041),62.,.084,.249),
               material('Salt burn',(.439,.335,.089),.223),
               material('Bladders',(.22,.151,.016),.125))
    g.place(marker_anchor(),-.162,-.021,.007,.138,1.37,1.)
    rng = Random(2615)
    stem = []
    for j in range(16):
        t = j/15.
        stem.append((-.181+t*.372,-.102-.124*t+.031*sin(t*5),
                    .006+.007*cos(t*8.3)))
    g.tube(stem,[.0049-.00021*j for j in range(16)],0,5)
    for j in range(11):
        x,y,z = stem[2+j]
        slope = (-1 if j%2 else 1)*rng.uniform(.29,1.24)
        length = rng.uniform(.086,.18)
        bend = rng.uniform(-1.15,.88)
        width = rng.uniform(.013,.026)
        prev = None
        first = len(g.faces)
        for k in range(11):
            t = k/10.
            a = slope+bend*t
            u = x+length*t*cos(a)
            v = y+length*t*sin(a)
            h = z*(1.-t)+t*(.008+.019*sin(8*t+j*3.))
            w = width*(.11+.94*sin(pi*t)**.65)
            row = []
            for side in (-1,0,1):
                r = w*side*rng.uniform(.63,1.27)
                if j in (3,6,7) and k==8 and side==1:
                    r *= .08
                row.append(g.vert(u-r*sin(a),v+r*cos(a),
                                  h+.55*r*cos(9*t+2.*j)+.0025*(side==0)))
            if k==5 and j%2==1:
                dome(g,u,v,h+.001,.014,.009,.013,3,n=7,rows=2)
            if prev:
                g.bridge(row,prev,2 if k>7 and j in (2,3,9) else j%2)
            prev = row
        g.thickness(first,.0016)
    g.bake(col,tide)


def build():
    """Assemble the SEA collection. Does not advance or reset the scene clock."""
    col = bpy.data.collections.new('SEA')
    bpy.context.scene.collection.children.link(col)
    tide = Tide(col)
    tide.prepare()
    corks(col,tide)
    kelp(col,tide)
    wood(col,tide)
    paper(col,tide)
    leaves(col,tide)
    scales(col,tide)
    slick = slick_material()
    oily_films(col,tide,slick)
    froth = foam_material()
    foam_streaks(col,tide,froth)
    ship_wash(col,tide,froth)
    bubbles(col,tide,froth)
    rings(col,tide)
    cork_wash(col,tide,froth)
    torn_mesh(col,tide)
    net_marker(col,tide)
    marker_wash(col,tide,froth)
    gull_feathers(col,tide)
    swimmer(col,tide,froth)
    driftwood(col,tide)
    shore_cast(col,tide)
    waterline(col,tide,froth)
    rainbow(col,tide,slick)
    snags(col,tide)
    drizzle(col,tide)
    spindle_eddy(col,tide,froth)
    marker_weed(col,tide)
