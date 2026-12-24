"""Shader construction and material assignment for the cockpit mesh view."""

PREFIX = "MV_"
GEOMETRY = {"MESH", "CURVE", "FONT", "META", "CURVES", "POINTCLOUD", "VOLUME", "SURFACE"}
import bpy


def upstream(socket, seen=None):
    """The nodes that feed a socket, those inside node groups included."""
    seen = [] if seen is None else seen
    for link in socket.links:
        n = link.from_node
        if n in seen:
            continue
        seen.append(n)
        if n.type == "GROUP" and n.node_tree:
            for inner in n.node_tree.nodes:
                if inner not in seen:
                    seen.append(inner)
        for s in n.inputs:
            upstream(s, seen)
    return seen


def outputs(mat):
    """The output nodes of a material that Cycles may use."""
    return [n for n in mat.node_tree.nodes if n.type == "OUTPUT_MATERIAL" and n.target in ("ALL", "CYCLES")]


def kind_of(mat, spec):
    """'solid' (a surface: its faces hide what is behind), 'clear' (glass, water: lines only), 'hide' (only a
    volume, or nothing but transparency: not drawn)."""
    for kind in ("clear", "hide", "solid"):
        if any(mat.name.startswith(p) for p in spec[kind]):
            return kind
    if not mat.use_nodes or mat.node_tree is None:
        return "solid"
    outs = outputs(mat)
    out = next((n for n in outs if n.is_active_output), outs[0] if outs else None)
    if out is None:
        return "solid"
    surface = out.inputs["Surface"]
    if not surface.is_linked:
        return "hide" if out.inputs["Volume"].is_linked else "solid"
    first = surface.links[0].from_node
    if first.type == "BSDF_TRANSPARENT":
        return "hide"
    for n in upstream(surface):
        if n.type in ("BSDF_GLASS", "BSDF_REFRACTION"):
            return "clear"
        if n.type == "BSDF_PRINCIPLED":
            t = n.inputs.get("Transmission Weight") or n.inputs.get("Transmission")
            a = n.inputs.get("Alpha")
            if t is not None and (t.is_linked or t.default_value >= 0.5):
                return "clear"
            if a is not None and not a.is_linked and a.default_value < 0.5:
                return "clear"
    return "solid"


# ---------------------------------------------------------------- the node groups that draw
def new(nt, kind, name, **props):
    n = nt.nodes.new(kind)
    n.name = n.label = name
    for k, v in props.items():
        setattr(n, k, v)
    return n


def math(nt, op, a, b=None, clamp=False):
    """A Math node; a and b are sockets or numbers."""
    n = new(nt, "ShaderNodeMath", op.lower(), operation=op, use_clamp=clamp)
    for i, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def ramp(nt, value, lo, hi, out_lo, out_hi):
    """`value` from lo..hi mapped to out_lo..out_hi and held there outside."""
    n = new(nt, "ShaderNodeMapRange", "range", clamp=True)
    nt.links.new(value, n.inputs["Value"])
    for name, v in (("From Min", lo), ("From Max", hi), ("To Min", out_lo), ("To Max", out_hi)):
        n.inputs[name].default_value = v
    return n.outputs["Result"]


def colour(nt, fac, a, b):
    """A colour between a and b; fac, a and b are sockets or values."""
    n = new(nt, "ShaderNodeMixRGB", "mix", blend_type="MIX")
    for sock, v in ((n.inputs["Fac"], fac), (n.inputs["Color1"], a), (n.inputs["Color2"], b)):
        if isinstance(v, (int, float)):
            sock.default_value = v
        elif isinstance(v, tuple):
            sock.default_value = v + (1.0,)
        else:
            nt.links.new(v, sock)
    return n.outputs["Color"]


def convert(mat, g):
    """Put the group in front of every output of a material; the displacement stays, a volume goes."""
    mat.use_nodes = True
    nt = mat.node_tree
    outs = outputs(mat)
    if not outs:
        outs = [nt.nodes.new("ShaderNodeOutputMaterial")]
    node = new(nt, "ShaderNodeGroup", PREFIX + "view")
    node.node_tree = g
    for out in outs:
        for link in list(out.inputs["Volume"].links):
            nt.links.remove(link)
        nt.links.new(node.outputs[0], out.inputs["Surface"])
    for n in nt.nodes:  # an output for another renderer must not become the active one
        if n.type == "OUTPUT_MATERIAL" and n not in outs:
            n.is_active_output = False
    mat.displacement_method = mat.displacement_method  # (kept as it is: true displacement is geometry)
    mat[PREFIX + "kind"] = g.name


def drawable():
    """Every object of the file that has geometry, in the scene or not: what a collection instance or a node tree
    scatters need not be linked into the scene, and it is drawn all the same. (Walking the instances of the
    evaluated scene would find the same objects, at the price of every one of ten million copies.)"""
    return [ob for ob in bpy.data.objects if ob.type in GEOMETRY]


def fill_bare(plain):
    """Give every surface without a material the plain one: an empty slot, and an object with no slot at all, are
    drawn by the renderer's default surface, which is not a mesh view. Returns (how many were filled, what could
    not be changed because it is linked from another file)."""
    bare, fixed = 0, []
    for ob in drawable():
        if ob.type == "VOLUME":
            continue
        data = ob.data
        if data is None or not hasattr(data, "materials"):
            continue
        empty = len(data.materials) == 0 or any(slot.material is None for slot in ob.material_slots)
        if not empty:
            continue
        if ob.library is not None or data.library is not None:
            fixed.append(ob.name)
            continue
        if len(data.materials) == 0:
            data.materials.append(plain)
            bare += 1
        for slot in ob.material_slots:
            if slot.material is None:
                slot.material = plain
                bare += 1
    return bare, fixed
