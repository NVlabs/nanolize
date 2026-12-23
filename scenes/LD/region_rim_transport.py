"""Radiative cooling of the mixing layer downstream of the F-1 cluster.

The flow, rolling motion, fuel and soot are the shared Mantaflow bake.
Transport a fraction of its thermal energy with the faster inner stream.
Advecting the residual between exposures stretches the rounder, slower
eddies in the direction of the jet. Only the 'flame' channel is changed.
Write a sparse, half precision result in the same object coordinate system.
"""
import json
import math
import tempfile
import time
from pathlib import Path

import numpy as np
import openvdb

# Bump the affected revision when changing transport or grid extents.
# Photometric changes in region_rim do not affect the VDBs.
REVISION = {'S2': 5, 'S4': 4}


def _smooth(x):
    a = np.clip(x, 0., 1.)
    return a*a*(3.-2.*a)


class Afterburn:
    """Semi-Lagrangian update on the source grid. Travel in metres, time in s."""

    def __init__(self, meta, high):
        self.high = high
        self.step = step = meta['dx']
        self.dt = dt = 1. / (meta['params']['fps'] * meta['params']['slow'])
        origin = np.array(meta['box'][0]) + step*.5
        # Restrict integration to the window in which the shader can emit.
        half, end = (18., 258.) if high else (19.5, 454.)
        lo = np.floor(([-half,-half,-end]-origin)/step).astype(int)
        hi = np.ceil(([half,half,2.]-origin)/step).astype(int)
        self.start = tuple(map(int, lo))
        self.shape = tuple(hi-lo)
        self.xyz = tuple((np.arange(a,b,dtype='f')*step+c) for a,b,c in zip(lo,hi,origin))
        x, y, z = self.xyz
        radius = np.hypot(x[:,None], y[None,:])
        skin = _smooth((radius-4.)/11.)
        # A hot parcel outruns the entrained air. Velocity is that of the
        # visible shear layer, in grid metres per second.
        axial = (274.-115.*skin) if high else (205.-110.*skin)
        shift = axial*dt/step
        # Weak divergence under pressure. At altitude the surrounding
        # air no longer confines the far side of the reacting streams.
        divergent = (.0037 if high else .00055)*axial*dt
        u = (x[:,None]*(1.-divergent) - x[0])/step
        v = (y[None,:]*(1.-divergent) - y[0])/step
        i,j,k = (np.floor(p).astype('i') for p in (u,v,shift))
        self.weights = [(p-q).astype('f')[:,:,None] for p,q in zip((u,v,shift),(i,j,k))]
        self.cells = (i*len(y)+j)[:,:,None]*len(z) + np.minimum(
            k[:,:,None]+np.arange(len(z),dtype='i'), len(z)-2)
        # Startup is local to the mouths. Residual heat lasts up to about .15 s.
        self.memory = _smooth((-z-12.)/40.)*((.75-.25*skin) if high else (.46-.08*skin))[:,:,None]
        self.residual = None
        self.pockets = list(self.entrainment())
        self.zero = tuple(float(a[0]) for a in self.xyz)

    def entrainment(self):
        """Cold ambient fluid pulled into the reacting layer.

        Follow material volumes injected on the circumference of the jet.
        Axial strain elongates them and increasing age carries the larger
        folds deeper into the gas. Only the simulated plume supplies heat.
        """
        rng = np.random.default_rng(4187 if self.high else 924)
        # Arrivals per s, radius, initial length, local cooling.
        groups = [(27., 6.1, 14., 1.28), (84., 3.3, 10., 1.64),
                  (128., 1.92, 7.5, 1.8)]
        if not self.high:
            groups.append((8., 8., 9., 2.2))
        for group,(rate, size, length, strength) in enumerate(groups):
            birth = -4.
            while birth < 3.1:
                birth += rng.uniform(.18,1.82)/rate
                angle = rng.uniform(0.,math.tau)
                radius = rng.uniform(6.3,12.5)
                speed = (226. if self.high else 177.) + rng.uniform(-47.,49.)
                width = size*rng.uniform(.69,1.27)
                extent = length*rng.uniform(.67,1.52)
                # A staggered advancing boundary between the fast gas
                # near the axis and its slower edges.
                sweep = rng.uniform(.04,.22)
                inward = rng.uniform(-1.8,6.3)
                pitch = rng.uniform(-2.7,2.7)
                amp = rng.uniform(.53,1.35)*strength
                yield (birth,angle,radius,speed,width,extent,sweep,inward,
                       pitch,amp,group)

    def quench(self, flame, t):
        x,y,z = self.xyz
        loss = np.zeros_like(flame)
        step = self.step
        # Work only in the neighbourhood of each moving pocket.
        for pocket in self.pockets:
            birth, angle, radius, speed, width, extent, sweep, inward, pitch, amp, group = pocket
            age = t-birth
            d = age*speed
            if age <= 0. or d > -z[0]+95.:
                continue
            if group == 3 and d<265.:
                continue
            age1 = min(age,2.4)
            a = angle + pitch*age1*.143
            r = radius - inward*age1*(.55 if not self.high else .85)
            if group == 3:
                r *= .44
                amp *= min(1., (d-265.)/100.)
            elif self.high:
                r += d*.014
            ca, sa = math.cos(a), math.sin(a)
            # Shear stretches the outer edge toward the tail.
            long = extent + age1*(18. if self.high else 6.)*width**.35
            span = width + min(age1*.48, 1.)
            centre = (ca*r,sa*r,-d)
            reach = span + long*(sweep+.035)
            cut = tuple(slice(max(0,int((p-radius-v0)/step)),
                              max(0,int((p+radius-v0)/step)+2))
                        for v0,p,radius in zip(self.zero,centre,(reach,reach,long)))
            i,j,k = cut
            dz = z[k][None,None,:]+d
            du = x[i][:,None,None]-centre[0] - (sweep*ca-.03*sa)*dz
            dv = y[j][None,:,None]-centre[1] - (sweep*sa+.03*ca)*dz
            w = 1.-((du*du+dv*dv)/(span*span)+(dz/long)**2)
            np.maximum(w,0.,out=w)
            loss[cut] += amp*w*w
        # Preserve the jet neck. The hot centre still burns at altitude,
        # but entrained air exhausts it sooner there.
        development = _smooth((-z-18.)/97.) if self.high else (
            .52*_smooth((-z-22.)/82.)+.49*_smooth((-z-119.)/157.))
        # Use local contrast. Overlap in the downstream flow creates
        # a common mean loss already accounted for by the cooling ramps.
        mean = loss
        for axis,extent in enumerate((5.,5.,22.)):
            half = round(extent/step)
            sums = np.cumsum(mean, axis=axis)
            a = np.arange(flame.shape[axis])
            mean = (np.take(sums, a+half, axis=axis, mode='clip')
                    - np.take(sums, a-half, axis=axis, mode='clip'))/(2*half)
        contrast = (loss-mean)/(mean+1.28)
        # Roll-up of the hot/cold interface. Use the same turbulent
        # concentration as a transverse stream function. Its rotated
        # gradient is divergence-free in each cross-section.
        grad_x = np.roll(contrast,-1,axis=0)-np.roll(contrast,1,axis=0)
        grad_y = np.roll(contrast,-1,axis=1)-np.roll(contrast,1,axis=1)
        ramp = _smooth((-z-14.)/54.)
        stride = (2.55 if self.high else 3.3)*ramp/step
        dx, dy = stride*grad_y, -stride*grad_x
        if not self.high:
            # Side thrust at the mixing boundary. Use only azimuthal
            # imbalance in the entrained air. Cap displacement inside
            # the usual two to three cell reach and keep both ends free.
            r2 = x[:,None]**2+y[None,:]**2
            side = np.exp(-((r2-88.)/70.)**2)
            mass = np.einsum('ijk,ij->k',loss,side)+50.
            drift = _smooth((-z-14.)/20.)*_smooth((z+246.)/127.)
            for axis, w in ((dx,x[:,None]), (dy,y[None,:])):
                moment = np.einsum('ijk,ij->k',loss,side*w)/mass
                axis += 1.85*np.tanh(.9*moment)*drift
        self.turn(flame, dx, dy)
        k = 1.50 if self.high else 1.32
        flame *= np.exp(-development*(.19+k*contrast))
        np.minimum(flame,.979,out=flame)

    def turn(self, flame, du, dv):
        # A short backtrace, bounded to the surrounding 2–3 m. Interpolate
        # across each transverse plane on the native grid.
        nx,ny,nz = self.shape
        u = 2.7*np.tanh(du*.5)+np.arange(nx,dtype='f')[:,None,None]
        v = 2.7*np.tanh(dv*.5)+np.arange(ny,dtype='f')[None,:,None]
        np.clip(u, 0., nx-1.001, out=u)
        np.clip(v, 0., ny-1.001, out=v)
        i, j = u.astype('i'), v.astype('i')
        u -= i
        v -= j
        p = (i*ny+j)*nz + np.arange(nz,dtype='i')
        data = flame.ravel()
        def line(offset):
            return data[offset]*(1.-v)+data[offset+nz]*v
        flame[:] = line(p)*(1.-u)+line(p+ny*nz)*u

    def upstream(self):
        a = self.residual.ravel()
        x,y,z = self.weights
        # Trilinear interpolation with an empty upstream boundary.
        def along(index):
            return a[index]*(1.-z)+a[index+1]*z
        def plane(index):
            return along(index)*(1.-y)+along(index+self.shape[2])*y
        return plane(self.cells)*(1.-x)+plane(self.cells+self.shape[1]*self.shape[2])*x

    def solve(self, src, dst, frame):
        f = openvdb.read(str(src), 'flame')
        q = np.zeros(self.shape, dtype='f')
        f.copyToArray(q, ijk=self.start)
        q *= q
        # Start with the preroll's hot layer in equilibrium.
        if self.residual is None:
            self.residual = q
            for _ in range(11):
                self.residual = q*(1.-self.memory)+self.memory*self.upstream()
        self.residual = q*(1.-self.memory)+self.memory*self.upstream()
        flame = np.sqrt(self.residual)
        self.quench(flame, (frame-1)*self.dt)
        flame[flame<.016] = 0.
        g = openvdb.FloatGrid()
        g.copyFromArray(flame, ijk=self.start)
        g.name = 'flame'
        g.transform = f.transform
        g.gridClass = openvdb.GridClass.FOG_VOLUME
        g.saveFloatAsHalf = True
        g.prune()
        # S4 only samples optically thin emission. Preserve S2's entire
        # scattering channel unmodified, including cooler gas outside.
        grids = [g] if self.high else [openvdb.read(str(src), 'density'),g]
        openvdb.write(str(dst), grids=grids)
        return sum(a.activeVoxelCount() for a in grids)


def _bake(source, folder, spec):
    begin = time.monotonic()
    meta = json.loads((source / 'done.json').read_text())
    layer = Afterburn(meta, spec['high'])
    frames, files = [], []
    folder.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder.parent, prefix='.'+folder.name) as tmp:
        work = Path(tmp)
        for frame in meta['frames']:
            name = frame['file']
            dst = work/name
            count = layer.solve(source/name, dst, frame['frame'])
            size = dst.stat().st_size
            files.append(dict(name=name, size=size))
            frames.append(dict(frame, voxels=int(count), mb=size*1.e-6))
        stats = dict(key=folder.name, source=spec['source'], params=spec,
                     kit='RIM transport', frames=frames, files=files, dx=meta['dx'],
                     mb=sum(f['mb'] for f in frames), bake_s=time.monotonic()-begin)
        (work/'done.json').write_text(json.dumps(stats))
        work.chmod(0o755)
        try:
            work.rename(folder)
        except OSError:
            if not (folder/'done.json').is_file():
                raise


def attach(root, sid):
    """Resolve the baked scalar with the kit's cache and packing conventions."""
    import gas
    from hashlib import sha1
    raw = root['gas']
    spec = dict(source=raw['key'], high=(sid == 'S4'),
                revision=REVISION[sid], name='RIM')
    key = sha1(json.dumps(spec,sort_keys=True).encode()).hexdigest()[:20]
    own = gas._cache_root()
    for cache in gas._store_roots(own)+[own]:
        folder = Path(cache)/key
        if (folder/'done.json').is_file():
            break
    else:
        _bake(Path(raw['folder']),folder,spec)
    stats = json.loads((folder/'done.json').read_text())
    for ob in root.children:
        if ob.type == 'VOLUME':
            grid = ob.data
            grid['gas_key'] = key
            grid.filepath = str(folder/grid['gas_file'])
    root['transport'] = key
    print('RIM transport', key, '%d frames, %.1f MB, %.1fs cold' %
          (len(stats['frames']),stats['mb'],stats['bake_s']), flush=True)
