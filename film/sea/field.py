"""Scalar expressions for the Cycles condensation material."""

import bpy


class Field:
    def __init__(self, socket):
        self.socket = socket

    def __add__(self, other):
        return op("ADD", self, other)

    def __sub__(self, other):
        return op("SUBTRACT", self, other)

    def __mul__(self, other):
        return op("MULTIPLY", self, other)

    def __truediv__(self, other):
        return op("DIVIDE", self, other)

    def __rsub__(self, other):
        return op("SUBTRACT", other, self)

    def __neg__(self):
        return self * -1.0

    def __pow__(self, exponent):
        return op("POWER", self, exponent)

    __radd__ = __add__
    __rmul__ = __mul__


def reset(material):
    global tree
    material.use_nodes = True
    tree = material.node_tree
    tree.nodes.clear()


def plug(target, index, value):
    socket = target.inputs[index]
    if isinstance(value, Field):
        value = value.socket
    if isinstance(value, bpy.types.NodeSocket):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def node(kind, *inputs, **properties):
    result = tree.nodes.new("ShaderNode" + kind)
    for name, value in properties.items():
        setattr(result, name, value)
    for i, value in enumerate(inputs):
        plug(result, i, value)
    return result


def op(kind, *args):
    return Field(node("Math", *args, operation=kind).outputs[0])


def exp(value):
    return op("EXPONENT", value)


def smooth(low, high, value):
    mapper = node("MapRange", value, low, high, 0., 1., interpolation_type="SMOOTHSTEP", clamp=True)
    return Field(mapper.outputs[0])


def split(vector):
    return [Field(socket) for socket in node("SeparateXYZ", vector).outputs]


def noise(x, y, z, detail, roughness):
    vector = node("CombineXYZ", x, y, z).outputs[0]
    texture = node("TexNoise", vector)
    plug(texture, "Scale", 1.)
    plug(texture, "Detail", detail)
    plug(texture, "Roughness", roughness)
    return Field(texture.outputs[0])


def param(name):
    value = node("Value", label=name)
    value.name = name
    return Field(value.outputs[0])


def mix(factor, first, second):
    return node("MixRGB", factor, first, second).outputs[0]
