"""Thin, torn splines and discrete ballistic droplets just before contact. Units m, s."""

import numpy as np, bpy
from film import fade


def setup(c, lens):
    rng = np.random.default_rng(904)
    # Lobes of each bow curtain converge on the wetting line on the pane.
    c.gush = []
    for event in range(2):
        n = 47
        mid = rng.uniform(-0.68, 0.68, n)
        if event:
            mid = mid * 0.86 + 0.09
        lateral = rng.normal(0, 0.86, n)
        y = rng.uniform(0.046, 0.245, n) + 0.12 * np.abs(mid)
        impact = 0.005 + 0.30 * event + y / 11.7 + 0.006 * rng.normal(size=n)
        spread = rng.uniform(0.018, 0.073, n)
        vel = rng.uniform(8.0, 13.5, n)
        # Lamellae have linked lengths and break into short ligaments.
        j, k = np.meshgrid(np.arange(16), np.arange(15))
        j = j.ravel()
        k = k.ravel()
        a = k * 17 + j
        quads = np.stack([a, a + 1, a + 18, a + 17], axis=-1)
        x, s = np.meshgrid(np.linspace(-1, 1, 17), np.linspace(0, 1, 16))
        x = x.ravel()
        s = s.ravel()
        span = rng.uniform(0.036, 0.067, n)[:, None]
        phase = rng.uniform(-3, 3, n)[:, None]
        at = (
            impact[:, None]
            + span * (s - 0.13)
            + 0.006 * x
            + 0.002 * np.sin(9 * x + phase + 4 * s)
            + 0.0017 * np.sin(15 * x + 6 * s)
        )
        ix = (
            mid[:, None]
            + spread[:, None] * x * (0.53 + 0.35 * np.sin(phase + 8 * s) + s * 0.32)
            + 0.016 * np.sin(phase + 4 * s)
        )
        iy = y[:, None] + 0.19 * s + 0.017 * np.cos(phase + 5 * x + 6 * s) + 0.005 * np.sin(22 * s - 13 * x)
        vx = lateral[:, None]
        vy = vel[:, None] * (0.89 + 0.11 * np.sin(phase + 2 * x + 4 * s))
        vz = 0.55 * vy + 0.37 * np.cos(phase + 9 * x + 7 * s)
        # Thin the sheet near its rim and preserve an irregular, perforated silhouette.
        keep = (s[a] > 0.18 * x[a] ** 2 + 0.08 * np.sin(phase + 5 * x[a])) & (
            s[a] < 0.84 + 0.12 * np.cos(3 * x[a] + phase)
        )
        keep &= np.sin(12 * s[a] + phase - 3 * x[a]) * 0.6 + np.cos(4 * s[a] + 9 * x[a] + phase) < 1.36
        face = (quads[None, :, :] + np.arange(n)[:, None, None] * len(s))[keep]
        shader = lens("Outer wave crests", 0.86)

        def mesh(label, N, face, material):
            me = bpy.data.meshes.new(label)
            me.from_pydata(np.zeros((N, 3)).tolist(), [], face.tolist())
            me.materials.append(material)
            me.polygons.foreach_set("use_smooth", np.ones(len(face), np.bool_))
            ob = bpy.data.objects.new(label, me)
            c.s.collection.objects.link(ob)
            ob.parent = c.obj["GLASS_pane"]
            ob.visible_shadow = False
            ob.visible_glossy = False
            ob.visible_diffuse = False
            return ob

        wave = mesh("Wake in flight", ix.size, face, shader)
        # Small ejected beads share the velocity field of each lobe but precede its crest.
        count = 1140
        key = rng.integers(0, n, count)
        px = mid[key] + rng.standard_normal(count) * spread[key] * 0.89
        py = y[key] + rng.uniform(0.02, 0.26, count)
        ta = impact[key] + (py - y[key]) * 0.09 + rng.normal(0, 0.011, count)
        dy = vel[key] + rng.uniform(-1.8, 1.2, count)
        da = 0.49 * dy + rng.uniform(-0.7, 0.8, count)
        tx = lateral[key] + rng.normal(0, 0.33, count)
        rad = 0.0006 + 0.0041 * rng.random(count) ** 3.1
        lean = rng.uniform(1.1, 3.6, count)
        vv = np.array(
            [
                [np.cos(t) * np.sin(z), np.sin(t) * np.sin(z), np.cos(z)]
                for z in np.linspace(0.01, np.pi - 0.01, 6)
                for t in np.arange(8) * np.pi / 4
            ]
        )
        h = np.arange(40)
        w = (h % 8 + 1) % 8 + (h // 8) * 8
        quads = np.stack([h, w, w + 8, h + 8], axis=1)
        faces = (np.arange(count)[:, None, None] * 48 + quads).reshape(-1, 4)
        beads = mesh("Detached spray", count * 48, faces, lens("Droplets in air", 1.15))
        c.gush.append((wave, beads, ix, iy, vx, vy, vz, at, px, py, tx, dy, da, ta, rad, lean, vv))


def update(c, u, f):
    t = (f - 1.0) / 24.0 - 24.40863
    for k, (wave, beads, ix, iy, vx, vy, vz, at, px, py, tx, dy, da, ta, rad, lean, vv) in enumerate(c.gush):
        beads.hide_render = not (-0.016 < t - 0.30 * k < 0.135)
        wave.hide_render = True
        if beads.hide_render:
            continue
        d = ta - t
        q = np.maximum(0.0, d)
        rx = px - q * tx
        ry = py - q * dy + q * q * 15.0
        rz = -0.006 * (abs(rx) / 0.71) ** 3 + q * da - q * q * 32.0 + 0.0015
        r = rad * fade(d, -0.002, 0.0015) * fade(t - 0.30 * k, -0.015, 0.009)
        a, b, z = vv.T
        xyz = np.stack(
            [
                rx[:, None] + r[:, None] * a,
                ry[:, None] + r[:, None] * (b * lean[:, None] + 0.42 * z),
                rz[:, None] + r[:, None] * (z - 0.40 * lean[:, None] * b),
            ],
            axis=2,
        )
        beads.data.vertices.foreach_set("co", xyz.astype("f").ravel())
        beads.data.update()
