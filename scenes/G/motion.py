"""Motion pass: secondary motion of the place. Everything is keyframes + F-curve noise (no Python at render)."""
import bpy, sys


def _animated(idb):
    ad = getattr(idb, 'animation_data', None)
    return bool(ad and ad.action)


def _strength_sockets(nt):
    """Unlinked emission-strength sockets of a node tree."""
    out = []
    for n in nt.nodes:
        s = None
        if n.bl_idname in ('ShaderNodeEmission', 'ShaderNodeBackground'):
            s = n.inputs.get('Strength')
        elif n.bl_idname == 'ShaderNodeBsdfPrincipled':
            s = n.inputs.get('Emission Strength')
        if s is not None and not s.is_linked and s.default_value > 1e-6:
            out.append(s)
    return out


def _breathe(nt, amount, frames, seed):
    import craft
    n = 0
    for s in _strength_sockets(nt):
        craft.flicker_socket(nt, s, amount, frames, seed=seed + n)
        n += 1
    return n


def apply():
    # 1 slow and large: the dust veils far below breathe, each at its own pace (periods that do not divide)
    try:
        periods = [67, 83, 101, 113, 131, 149, 163, 181]
        n = 0
        mats = sorted((m for m in bpy.data.materials if m.name.startswith('LIFE_') and m.node_tree
                       and not _animated(m.node_tree)), key=lambda m: m.name)
        for i, m in enumerate(mats):
            k = _breathe(m.node_tree, .16, periods[i % len(periods)], 11 + 7 * i)
            for nd in m.node_tree.nodes:   # the veils expose a Value node 'Radiance' (and 'Opacity')
                if nd.bl_idname == 'ShaderNodeValue' and 'Radiance' in (nd.name, nd.label):
                    import craft
                    craft.flicker_socket(m.node_tree, nd.outputs[0], .22, periods[i % len(periods)], seed=11 + 7 * i)
                    k += 1
                elif nd.bl_idname == 'ShaderNodeValue' and 'Opacity' in (nd.name, nd.label):
                    import craft
                    craft.flicker_socket(m.node_tree, nd.outputs[0], .12, periods[(i + 3) % len(periods)], seed=5 + 3 * i)
                    k += 1
            n += 1 if k else 0
        print('MOTION dust veils breathing: %d materials' % n)
    except Exception as e:
        print('MOTION dust veils failed:', e)

    # 2 steady: the blue fill of the sky drifts by a few percent as the umbra moves over
    try:
        n = 0
        w = bpy.context.scene.world
        if w and w.node_tree and not _animated(w.node_tree):
            n = _breathe(w.node_tree, .05, 140, 3)
        print('MOTION sky fill drift: %d sockets' % n)
    except Exception as e:
        print('MOTION sky fill failed:', e)

    # 3 small and quick: position lamps on a 115 V bus shimmer a little, each differently
    try:
        n = 0
        for i, m in enumerate(sorted((m for m in bpy.data.materials if 'light' in m.name.lower()
                                      and 'EMIT' in m.name and m.node_tree and not _animated(m.node_tree)),
                                     key=lambda m: m.name)):
            n += 1 if _breathe(m.node_tree, .10, 5 + 2 * i, 31 + 5 * i) else 0
        print('MOTION position lamps shimmer: %d materials' % n)
    except Exception as e:
        print('MOTION position lamps failed:', e)

    # 4 lamps of the set that nobody animated: a slow change, never the same phase as another
    try:
        n = 0
        for i, o in enumerate(sorted((o for o in bpy.data.objects if o.type == 'LIGHT' and o.data
                                      and o.data.type != 'SUN' and not _animated(o) and not _animated(o.data)),
                                     key=lambda o: o.name)):
            import craft
            craft.flicker(o, amount=.07, frames_per_change=59 + 13 * i, seed=50 + i)
            n += 1
        print('MOTION lamp breathing: %d lamps' % n)
    except Exception as e:
        print('MOTION lamp breathing failed:', e)
