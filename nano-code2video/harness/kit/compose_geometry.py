# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Distance between two evaluated triangle meshes. Positions are world metres.

For compact convex parts the separating axes give the least translation that
parts them, even when neither has a vertex inside the other. For general
meshes the depth is a witness from transverse triangle cuts and points
inside closed solids. It can understate the translation required. A
sheet has no inside. A coplanar overlap or a meeting along an edge alone
counts as touch. At a seam that can miss a cut exactly aligned with the seam.
An inside needs a closed, consistently wound skin without self-intersections.
"""
from functools import cached_property

import numpy as np
from mathutils.bvhtree import BVHTree

# Keep the temporary arrays for batches of points or pairs to a few MiB.
BATCH = 4096


def _dot(a, b):
    return np.sum(a * b, axis=-1)


def _unit(v):
    d = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(d > 0, d, 1)


class Surface:
    """Use for every pair that meets this object in the same pose."""

    def __init__(self, xyz, triangles):
        xyz = np.asarray(xyz, dtype=float)
        t = np.asarray(triangles)
        if (xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all() or
                t.ndim != 2 or t.shape[1] != 3 or not len(t) or t.dtype.kind not in 'iu' or
                t.min() < 0 or t.max() >= len(xyz)):
            raise ValueError('expected finite positions and triangles on those vertices')
        # Neither a collapsed face nor a loose vertex is a surface.
        usable = np.empty(len(t), dtype=bool)
        for k in range(0, len(t), BATCH):
            a, b, c = xyz[t[k:k + BATCH]].transpose(1, 0, 2)
            usable[k:k + BATCH] = (np.cross(b - a, c - a) != 0).any(axis=1)
        if not usable.any():
            raise ValueError('no triangle with area')
        self.xyz, self.triangles = xyz, t if usable.all() else t[usable]
        used = np.zeros(len(xyz), dtype=bool)
        used[self.triangles] = True
        self.points = xyz if used.all() else xyz[used]
        self.lo, self.hi = self.points.min(0), self.points.max(0)
        # The world transform is applied in double precision. Allow one
        # float32 step for each of the two world points in Blender's tree
        # and four single-precision operations at the size of the part.
        step = np.spacing(np.float32(max(abs(self.lo).max(), abs(self.hi).max())))
        self.error = 2 * step + 4 * np.finfo('f4').eps * (self.hi - self.lo).max()

    @cached_property
    def tree(self):
        return BVHTree.FromPolygons(self.xyz.tolist(), self.triangles.tolist(), all_triangles=True)

    @cached_property
    def centre(self):
        return self.points.mean(0)

    @cached_property
    def topology(self):
        t = self.triangles.astype(np.int64)
        u = np.roll(t, -1, axis=1)
        n = len(self.xyz)
        k = np.minimum(t, u) * n + np.maximum(t, u)
        keys, ix, count = np.unique(k, return_inverse=True, return_counts=True)
        closed = (count == 2).all() and (np.bincount(ix.ravel(), (t > u).ravel()) == 1).all()
        return np.column_stack(divmod(keys, n)), ix.reshape(t.shape), count, closed

    @property
    def edges(self):
        return self.topology[0]

    @property
    def closed(self):
        return self.topology[3]

    @cached_property
    def normals(self):
        a, b, c = self.xyz[self.triangles].transpose(1, 0, 2)
        normal = np.cross(b - a, c - a)
        # A mirrored object has the opposite winding.
        return _unit(normal) * (-1 if _dot(a - self.lo, normal).sum() < 0 else 1)

    @cached_property
    def convex(self):
        edges, _, count, _ = self.topology
        if (count == 2).all():
            n = self.normals
            p = self.xyz[self.triangles[:, 0]]
        elif (count <= 2).all() and np.ptp(self.points @ self.normals[0]) <= self.error:
            # A plane with a convex boundary. Include it whole so that a
            # cut along a line of the tessellation is seen as a cut.
            p, q = self.xyz[edges[count == 1]].transpose(1, 0, 2)
            n = _unit(np.cross(q - p, self.normals[0]))
        else:
            return False
        plane = _dot(p, n)
        projections = n @ self.points.T
        return ((projections.max(1) <= plane + self.error) | (projections.min(1) >= plane - self.error)).all()

    @cached_property
    def pseudonormals(self):
        # The sign at a closest edge or vertex needs the incident faces. At
        # vertices weight by the corner angle so triangulation has no vote.
        t = self.triangles
        edge = np.zeros((len(self.edges), 3))
        vertex = np.zeros_like(self.xyz)
        d = _unit(self.xyz[np.roll(t, -1, axis=1)] - self.xyz[t])
        angle = np.arccos(np.clip(_dot(d, -np.roll(d, 1, axis=1)), -1, 1))
        np.add.at(edge, self.topology[1], self.normals[:, None])
        np.add.at(vertex, t, self.normals[:, None] * angle[:, :, None])
        return edge, vertex


def _interior(p, b, depth):
    """Deepest point in b. A sheet, even seen from behind, has no inside."""
    for k in range(0, len(p), BATCH):
        q = p[k:k + BATCH]
        q = q[np.all((q > b.lo + depth) & (q < b.hi - depth), axis=1)]
        if len(q):
            depth = max(depth, _inside_depth(q, b).max())
    return depth


def _inside_depth(p, b):
    # Use the tree for the face, then make the choice of face, edge or
    # corner in double precision. The rounded nearest point can change it.
    faces = np.array([b.tree.find_nearest(x)[2] for x in p.tolist()])
    if faces.dtype.kind not in 'iu':
        raise ValueError('no nearest face')
    t = b.triangles[faces]
    v = b.xyz[t]
    n = b.normals[faces]
    e = np.roll(v, -1, axis=1) - v
    offset = p[:, None] - v
    side = _dot(np.cross(e, offset), n[:, None])
    d = -_dot(p - v[:, 0], n)
    i = np.flatnonzero((side.min(1) < 0) & (side.max(1) > 0))
    if len(i):
        edge, vertex = b.pseudonormals
        u = np.clip(_dot(offset[i], e[i]) / _dot(e[i], e[i]), 0, 1)
        delta = offset[i] - u[:, :, None] * e[i]
        length = np.linalg.norm(delta, axis=2)
        j = length.argmin(1)
        k = np.arange(len(i))
        m = edge[b.topology[1][faces[i], j]]
        for end in (0, 1):
            at = u[k, j] == end
            m[at] = vertex[t[i[at], (j[at] + end) % 3]]
        d[i] = np.where(_dot(delta[k, j], m) < 0, length[k, j], 0.)
    return d


def _common(a, b, error):
    """A pair of balls about a shared interior point proves overlap even
    for coincident boundaries. Sample points that turn with the objects."""
    p = np.array([a.centre, b.centre, (a.centre + b.centre) * .5])
    lo, hi = np.maximum(a.lo, b.lo), np.minimum(a.hi, b.hi)
    p = p[np.all((p > lo + error) & (p < hi - error), axis=1)]
    if not len(p):
        return 0.
    u, v = _inside_depth(p, a), _inside_depth(p, b)
    return (u + v)[(u > error) & (v > error)].max(initial=0)


def _overlap(x, y, axes):
    """Smallest overlap on the face normals and cross-products of edges.
    Batched for pairs of triangles. A parallel pair of edges gives no axis."""
    length = np.linalg.norm(axes, axis=-1)
    u = x @ axes.swapaxes(-1, -2)
    v = y @ axes.swapaxes(-1, -2)
    h = np.minimum(u.max(-2) - v.min(-2), v.max(-2) - u.min(-2))
    return np.divide(h, length, out=np.full_like(h, np.inf), where=length > 0).min(-1)


def _convex_depth(a, b):
    u = a.xyz[a.edges[:, 1]] - a.xyz[a.edges[:, 0]]
    v = b.xyz[b.edges[:, 1]] - b.xyz[b.edges[:, 0]]
    axes = np.concatenate((a.normals, b.normals, np.cross(u[:, None], v).reshape(-1, 3)))
    return _overlap(a.points, b.points, axes)


def _cuts(a, b, hits):
    """A transverse cut can have no vertex inside either mesh."""
    i, j = np.asarray(hits).T
    x, y = a.xyz[a.triangles[i]], b.xyz[b.triangles[j]]
    u, v = np.roll(x, -1, axis=1) - x, np.roll(y, -1, axis=1) - y
    w = np.cross(u[:, :, None], v[:, None]).reshape(len(i), 9, 3)
    # A large sheet may meet another object in only a few of its faces.
    normals = np.stack((np.cross(u[:, 0], u[:, 1]), np.cross(v[:, 0], v[:, 1])), axis=1)
    axes = np.concatenate((normals, w), axis=1)
    return _overlap(x, y, axes).max()


def _edge_gap(a, b, near):
    """Closest points interior to two edges. Parallel edges and endpoints
    are covered by the vertex to face distances."""
    i, j = np.asarray(near).T
    start, end = a.xyz[a.edges[i]].transpose(1, 0, 2)
    y = b.xyz[b.triangles[j]]
    r = y - start[:, None]
    u, v = (end - start)[:, None], np.roll(y, -1, axis=1) - y
    w = np.cross(u, v)
    den = _dot(w, w)
    s, t = _dot(np.cross(r, u), w), _dot(np.cross(r, v), w)
    ok = (s > 0) & (s < den) & (t > 0) & (t < den)
    return (np.abs(_dot(r, w)[ok]) / np.sqrt(den[ok])).min(initial=np.inf)


def _gap(a, b, error):
    if len(a.points) > len(b.points):
        a, b = b, a
    best = np.inf
    for x, y in ((a, b), (b, a)):
        pts = x.points
        if best < np.inf:
            pts = pts[np.all((pts >= y.lo - best - error) & (pts <= y.hi + best + error), axis=1)]
        for p in pts.tolist():
            d = y.tree.find_nearest(p, best + error)[3]
            if d is not None:
                best = min(best, d)
                if best <= error:
                    return 0
    if len(a.edges) > len(b.edges):
        a, b = b, a
    # The line of nearest approach is perpendicular to the edge. Any face
    # that can beat best meets this sphere about the midpoint.
    start, end = a.xyz[a.edges].transpose(1, 0, 2)
    mids = (start + end) * .5
    radii = np.hypot(best, np.linalg.norm(start - end, axis=1) * .5) + error
    near = []
    active = np.all((mids >= b.lo - radii[:, None]) & (mids <= b.hi + radii[:, None]), axis=1)
    for i in np.flatnonzero(active):
        for hit in b.tree.find_nearest_range(mids[i].tolist(), radii[i]):
            near.append((i, hit[2]))
            if len(near) >= BATCH:
                best = min(best, _edge_gap(a, b, near))
                near.clear()
    return min(best, _edge_gap(a, b, near)) if near else best


def measure(a, b):
    """Measure both clearance and crossing depth, in millimetres."""
    error = max(a.error, b.error)
    depth, method, touch = 0., 'bounds', False
    if np.all((a.lo < b.hi) & (b.lo < a.hi)):
        # Bound the projections of the full convex test to 2 MiB each.
        axes = len(a.edges) * len(b.edges) + len(a.triangles) + len(b.triangles)
        small = axes * max(len(a.points), len(b.points)) <= 2**18
        if small and a.convex and b.convex:
            depth, method = _convex_depth(a, b), 'convex'
            if 0 < depth <= error:
                touch = bool(a.tree.overlap(b.tree))
        else:
            method = 'open'
            if a.closed and b.closed:
                depth, method = _common(a, b, error), 'mesh'
            hits = a.tree.overlap(b.tree)
            touch = bool(hits)
            for k in range(0, len(hits), BATCH):
                depth = max(depth, _cuts(a, b, hits[k:k + BATCH]))
            for i, (x, y) in enumerate(((a, b), (b, a))):
                if y.closed:
                    depth = _interior(x.points, y, depth)
                    if hits:
                        faces = np.unique([h[i] for h in hits])
                        depth = _interior(x.xyz[x.triangles[faces]].mean(1), y, depth)
    depth = float(depth) if depth > error else 0.
    gap = 0. if depth or touch else None
    if gap is None:
        d = _gap(a, b, error)
        if not np.isfinite(d):
            raise ValueError('could not measure a finite gap')
        gap = float(d * 1000) if d > error else 0.
    return dict(gap_mm=gap, depth_mm=depth * 1000, crossed=bool(depth),
                method=method, epsilon_mm=float(error * 1000))
