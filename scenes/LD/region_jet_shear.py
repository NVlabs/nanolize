"""Subcell entrainment in the JET gas, in metres and seconds.

Track a transverse mixture fraction through a train of vortices at
the interface. Coordinates are distance aft in an axial section of
the moving mantle and distance outwards from its mean mixing radius.
The red and green channels encode displacement in two opposing
sectors. Only the simulated VDB supplies fuel, opacity and flame.
"""
import numpy as np

# Samples along and across the mean stream, spacing in metres.
SECTIONS = {'S1': (1152, 80, .14, .126), 'S3': (960, 96, .086, .087)}
UPSTREAM = 5.
LIMIT = 3.65

# Length of a parcel, transverse scale (m), convective speed relative
# to the measured mean, peak tangential speed (m/s), sense reversals.
ROLLS = ((6.1, 1.30, 1.15, 17., .08),
         (3.4, 1.02,  .79, 13., .14),
         (2.3,  .71,  .97, 12., .28),
         (1.63, .47,  .86, 10., .39),
         (1.28, .35, 1.08, 8., .39))


def _band(rng, length, size, rate, velocity, reversal, speed, scale, skew):
    # Generate a stream with varying lateral momentum and shedding period.
    # Give adjacent parcels their own cells so their twist vanishes at the
    # shared boundary. Each band and the two sectors shed independently.
    length *= scale * skew
    size *= scale
    u = speed * rate
    # Long enough for the largest domain, with half a take of travel
    # on both ends. Centring the stream keeps it clear of both ends.
    n = 900
    edge = rng.uniform(.37, 1.63, n).cumsum()*length
    edge -= edge[n//2]
    left = edge[:-1]
    width = np.diff(edge)
    radius = size*rng.uniform(.58, 1.39, n-1)
    axial = .50*width
    y = size*rng.normal(.0, .39, n-1)
    limit = rng.uniform(2.05, 5.6, n-1)
    limit[rng.random(n-1) < reversal] *= -1
    # Peak velocity for angular velocity falling as (1 - r^2)^2.
    turn = (3.49*velocity*rng.uniform(.64, 1.35, n-1) /
            (np.sqrt(radius*axial)*abs(limit)))
    return tuple(np.asarray(v,dtype='f') for v in
                 (u, edge, left+.5*width, axial, y, radius, limit, turn,
                  rng.uniform(.44,1.75)))


def _roll(z, r, t, band):
    speed, edge, x0, a, y0, b, limit, omega, strain = band
    # The inside of a roll is pulled aft by the faster jet. Apply a
    # simple shear before and its inverse after the local rotation.
    x = z - speed*t + strain*r
    # Coordinates may already have been carried across a boundary by the
    # finer rolls. Locate each point in this band at its current position.
    i = np.searchsorted(edge, x)-1
    np.clip(i, 0, len(x0)-1, out=i)
    u = (x - x0[i])/a[i]
    v = (r - y0[i])/b[i]
    w = np.maximum(0., 1. - (u*u + v*v))
    age = np.maximum(0., (x0[i] + speed*t - 1.)/speed)
    angle = -limit[i]*(1.-np.exp(-age*omega[i]))*w*w
    sn, cm = np.sin(angle), np.cos(angle)-1.
    # Backtrace an area-preserving rotation under axial strain.
    dr = b[i]*(cm*v + sn*u)
    z += a[i]*(cm*u - sn*v) - strain*dr
    r += dr


def _mix(sid, count, speed, fps):
    nx, ny, dx, dy = SECTIONS[sid]
    # Each strip is the field at shutter centre. The VDB carries the
    # motion over the fraction of a frame when the shutter is open.
    field = np.empty((count,ny,nx,4), dtype='f')
    field[...,2] = 0.
    field[...,3] = 1.
    base_z = (np.arange(nx,dtype='f')+.5)*dx - UPSTREAM
    base_r = ((np.arange(ny,dtype='f')+.5)-.5*ny)[:,None]*dy
    for c in (0,1):
        seed = (50631 if sid=='S1' else 110631)+c
        rng = np.random.default_rng(seed)
        scale = 1. if sid=='S1' else .71
        bands = [_band(rng,*p,speed,scale,(1.09,.93)[c]) for p in ROLLS]
        for frame, plane in enumerate(field):
            t = (frame-.5*count)/fps
            r, z = np.broadcast_arrays(base_r, base_z)
            z = z.copy()
            r = r.copy()
            for band in reversed(bands):
                _roll(z,r,t,band)
            plane[...,c] = np.clip(.5 + (base_r-r)*(.5/LIMIT),0.,1.)
    return field


def pack(sid, count, speed, fps):
    import bpy
    nx, ny, *_ = SECTIONS[sid]
    field = _mix(sid,count,speed,fps)
    image = bpy.data.images.new('JET_Entrainment_'+sid, width=nx,
                                height=count*ny, float_buffer=False,
                                alpha=False, is_data=True)
    image.pixels.foreach_set(field.ravel())
    image.pack()
    return image
