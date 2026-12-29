from stage import mat, box, rod, bpy
import shared, observer


def build():
    crown = shared.crown(position=(-35.5, 0, 0), interior=True)
    zm = bpy.data.materials["Crown.zns"]
    nt = zm.node_tree
    ns = nt.nodes
    link = nt.links.new
    ns.clear()
    node = lambda x: ns.new("ShaderNode" + x)
    trans = node("BsdfTransparent")
    trans.inputs[0].default_value = (0.959, 0.977, 0.989, 1)
    bs = node("BsdfAnisotropic")
    bs.inputs["Roughness"].default_value = 0.066
    bs.inputs["Color"].default_value = (0.15, 0.22, 0.28, 1)
    mix = node("MixShader")
    mix.inputs[0].default_value = 0.065
    link(trans.outputs[0], mix.inputs[1])
    link(bs.outputs[0], mix.inputs[2])
    link(mix.outputs[0], node("OutputMaterial").inputs[0])
    for o in crown.children_recursive:
        if "IR.Optic" in o.name:
            o.visible_shadow = False
    cap = mat("Central stop", (0.022, 0.029, 0.042), 0.39, 0.82)
    rod("Bushing", (0, 0, 1.364), (0, 0, 1.386), 0.01595, cap)
    rod(
        "Mount",
        (0, 0, 1.362),
        (0, 0, 1.366),
        0.006,
        mat("Anodised", (0.14, 0.18, 0.235), 0.32, 0.72),
    )
    box("Slot", (0, 0, 1.361), (0.009, 0.0013, 0.002), cap)
    # scattering and small tooling traces on existing inner surface finishes
    for key in ("well", "steel", "dark"):
        m = bpy.data.materials.get("Crown." + key)
        if m and m.use_nodes and m.node_tree.nodes.get("Principled BSDF"):
            observer.surface(m, 180, 0.145, 0.00031)
    return crown
