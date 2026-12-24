import bpy


FALLBACK_GROUND = ("VERGEL_ground_a", "VERGEL_ground_b", "VERGER_ground", "VERGER_ground_a", "VERGER_ground_b",
                   "TREES_floor_L", "TREES_floor_R")


def _is_rig(ob):
    """True for a bound rig object, a camera, or anything that hangs on one: finish() leaves these alone."""
    while ob is not None:
        if ob.name.startswith(("RIG_", "CAM_")):
            return True
        ob = ob.parent
    return False


def _course_ground():
    """The course's own ground pieces in the scene, by their part (never by name)."""
    return [ob for ob in bpy.data.objects if ob.get("part") in ("road", "left", "right", "land")]


def _fallback_ground():
    have = {ob.get("part") for ob in _course_ground()}
    gone = []
    for name in FALLBACK_GROUND:
        # a verge stand-in goes only when the course's verge strips are there, the forest floor only when its land is
        need = {"land"} if name.startswith("TREES_") else {"left", "right"}
        if not (need <= have):
            continue
        ob = bpy.data.objects.get(name)
        if ob is not None and not _is_rig(ob):
            ob.hide_render = True
            ob.hide_viewport = True
            gone.append(name)
    return "hidden %s" % gone if gone else "none hidden (course parts in the scene: %s)" % sorted(p for p in have if p)


def _standins_left():
    """Stand-in boxes of a package that loaded are deleted by build.py; say which are still there (a package that
    failed keeps its boxes on purpose: nothing is removed here)."""
    left = sorted(c.name for c in bpy.data.collections if c.name.startswith("PROXY_"))
    return "stand-ins still in the scene: %s" % left if left else "no stand-ins left"


TREE_FIELDS = ("TREES_spruce", "TREES_birch", "TREES_young", "TREES_closing", "TREES_singles")
LOW_FIELDS = ("VERGEL_boulders", "VERGEL_bramble", "VERGEL_stumps", "VERGER_boulder", "VERGER_bush", "TREES_stumps")
SOLID = ("FURNI_wall", "FURNI_culvert", "FURNI_gate", "FURNI_timber_stack", "FURNI_white_block", "FURNI_block")
ROADWAY = ("FURNI_junction_apron",)                  # a sheet on the ground: nothing tall grows in a road
LINES = ("FURNI_junction_tape", "FURNI_tape_run")    # a trunk must not stand in a tape
R_TRUNK, R_ROADWAY, R_LOW, DZ_LOW = 0.30, 0.45, 0.25, 1.0      # metres


def _world_verts(ob, most=60000):
    import numpy as np
    me = ob.data
    n = len(me.vertices)
    if n == 0:
        return None
    co = np.empty(n * 3, 'f')
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3).astype('d')
    M = np.array(ob.matrix_world)
    w = co @ M[:3, :3].T + M[:3, 3]
    return w[::n // most + 1] if n > most else w


def _plants_in_things():
    import numpy as np
    fields = []
    for ob in bpy.data.objects:
        if ob.type != 'MESH' or _is_rig(ob) or not ob.name.startswith(TREE_FIELDS + LOW_FIELDS):
            continue
        a = ob.data.attributes.get('show')
        if a is None or a.domain != 'POINT' or a.data_type != 'BOOLEAN' or len(ob.data.vertices) == 0:
            continue
        fields.append((ob, _world_verts(ob, most=10 ** 9), ob.name.startswith(TREE_FIELDS)))
    if not fields:
        return "no plant fields with the kit's `show` in the scene"
    things = [ob for ob in bpy.data.objects
              if ob.type == 'MESH' and ob.name.startswith(SOLID + ROADWAY + LINES) and 'loose' not in ob.name
              and not ob.hide_render and not _is_rig(ob)]
    if not things:
        return "no walls, apron or tapes in the scene"
    off = {}
    for th in things:
        w = _world_verts(th)
        if w is None:
            continue
        solid, roadway = th.name.startswith(SOLID), th.name.startswith(ROADWAY)
        lo, hi = w.min(0), w.max(0)
        for ob, P, tree in fields:
            if not tree and not solid:
                continue
            r = (R_ROADWAY if roadway else R_TRUNK) if tree else R_LOW
            near = np.nonzero((P[:, 0] > lo[0] - r) & (P[:, 0] < hi[0] + r) & (P[:, 1] > lo[1] - r) & (P[:, 1] < hi[1] + r))[0]
            for i in near:
                d2 = (w[:, 0] - P[i, 0]) ** 2 + (w[:, 1] - P[i, 1]) ** 2
                k = int(d2.argmin())
                if d2[k] < r * r and (tree or abs(w[k, 2] - P[i, 2]) < DZ_LOW):
                    off.setdefault(ob.name, {})[int(i)] = th.name
    said = []
    for ob, P, tree in fields:
        idx = off.get(ob.name)
        if not idx:
            continue
        a = ob.data.attributes['show']
        show = np.ones(len(ob.data.vertices), bool)
        a.data.foreach_get('value', show)
        was = int(show.sum())
        show[list(idx)] = False
        a.data.foreach_set('value', show)
        ob.data.update()
        said.append("%s %d (in %s)" % (ob.name, was - int(show.sum()), ", ".join(sorted(set(idx.values())))))
    return "switched off: " + "; ".join(said) if said else "nothing stands inside a made thing"


STEPS = (("fallback ground", _fallback_ground),
         ("plants in made things", _plants_in_things),
         ("stand-ins", _standins_left))


def finish():
    log = []
    for name, fn in STEPS:
        try:
            log.append("%s: %s" % (name, fn()))
        except Exception as e:                                  # a step that fails is skipped, the build goes on
            log.append("%s: skipped (%s: %s)" % (name, type(e).__name__, e))
    for line in log:
        print("FINISH " + line)
    try:
        bpy.context.scene["finish_log"] = "\n".join(log)
    except Exception:
        pass
    return log
