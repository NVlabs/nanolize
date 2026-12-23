"""Two backlit print masks in register on the card. Nothing overlays the camera."""
import base64
import zlib

import bpy
import numpy as np
import craft
import base
import plates
import shared


def _print_masks():
    # The two coverage maps share a gate. Store them as non-colour data.
    w, h = base.W - 2*plates.LEFT, base.H - 2*plates.TOP
    raw = zlib.decompress(base64.b64decode(plates.COVERAGE))
    ab = np.frombuffer(raw, dtype=np.uint8).reshape(h,w,2)
    rgba = np.zeros((h,w,4), dtype=np.float32)
    rgba[:,:,:2] = ab[::-1] / np.float32(255)
    rgba[:,:,3] = 1.
    img = bpy.data.images.new('Print masks • title and credits', w,h, is_data=True)
    img.colorspace_settings.name = 'Non-Color'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def _ease(t):
    # Same rise and fall as the caption printer. Six intermediate values
    # between the clear frame and the first frame of solid ink.
    return 4*t**3 if t < .5 else 1 - 4*(1-t)**3


def _key(socket, pairs):
    for frame, value in pairs:
        socket.default_value = value
        socket.keyframe_insert('default_value', frame=frame)


def _ink_transfer(ramp):
    # Porcelain over black, composited in the same display space as the
    # caption printer. Convert to scene-linear light before it reaches Cycles.
    rgb = np.array(tuple(bytes.fromhex(shared.PORCELAIN))) / 255.
    def colour(red):
        s = rgb * (red / (255*rgb[0]))
        return tuple(np.where(s <= .04045, s/12.92, ((s+.055)/1.055)**2.4)) + (1.,)
    ramp.interpolation = 'LINEAR'
    ramp.elements[0].color = colour(0)
    ramp.elements[1].color = colour(255)
    for red in [10, 14, 18, 23, 28, 33, 39, 45, 51, 58, 65, 72, 79, 87, 95,
                103, 111, 119, 128, 137, 146, 155, 165, 175, 185, 195, 206, 219, 232, 244]:
        ramp.elements.new(red/255).color = colour(red)


def _print_layer(mat, image, layer):
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, name, x, y):
        n = tree.nodes.new('ShaderNode'+kind)
        n.name = n.label = name
        n.location = (x,y)
        return n

    uv = node('UVMap', 'Gate', -1280, 90)
    uv.uv_map = 'Gate'
    atlas = node('TexImage','Print in register',-1060,90)
    atlas.image = image
    atlas.interpolation = 'Closest'
    atlas.extension = 'CLIP'
    link(uv.outputs[0], atlas.inputs[0])
    sep = node('SeparateColor','Masks',-700,90)
    sep.mode = 'RGB'
    link(atlas.outputs[0], sep.inputs[0])

    opacity = node('Math',('Title opacity','Credit opacity')[layer],-460,90)
    opacity.operation = 'MULTIPLY'
    link(sep.outputs[layer], opacity.inputs[0])
    if layer == 0:
        _key(opacity.inputs[1], [(f, _ease(f/7)) for f in range(1,8)] +
                               [(f, _ease((66-f)/7)) for f in range(59,67)])
    else:
        _key(opacity.inputs[1], [(f, _ease((f-70)/7)) for f in range(70,78)])
    for curve in craft.curves(tree):
        curve.extrapolation = 'CONSTANT'
        for key in curve.keyframe_points:
            key.interpolation = 'LINEAR'
    ink = node('ValToRGB','Porcelain • '+shared.PORCELAIN,-220,90)
    _ink_transfer(ink.color_ramp)
    link(opacity.outputs[0],ink.inputs[0])
    lamp = node('Emission','Diffuse backlight',100,90)
    link(ink.outputs[0],lamp.inputs['Color'])
    clear = node('BsdfTransparent','Clear film',100,-80)
    add = node('AddShader','Print',350,90)
    link(lamp.outputs[0],add.inputs[0])
    link(clear.outputs[0],add.inputs[1])
    out = node('OutputMaterial','Surface',570,90)
    link(add.outputs[0],out.inputs['Surface'])


def apply():
    image = _print_masks()
    for index, name in enumerate(base.FACES):
        _print_layer(bpy.data.materials[name], image, index)
    bpy.context.scene.frame_set(1)
