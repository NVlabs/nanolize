"""Local changes to the regolith shader, reusing its original map data.
The grain texture of pushed soil travels with the soil."""
import numpy as np

def make_node(tree,kind,x,y):
    node=tree.nodes.new('ShaderNode'+kind)
    node.location=(x,y)
    return node


def value(tree,kind,a,b,x,y):
    m=make_node(tree,'Math',x,y)
    m.operation=kind
    for s,v in zip(m.inputs,(a,b)):
        if isinstance(v,(float,int)):s.default_value=v
        else:tree.links.new(v,s)
    return m.outputs[0]


def scale_color(tree,factor):
    bsdf=tree.nodes['Principled BSDF']
    base=bsdf.inputs['Base Color']
    vs=make_node(tree,'VectorMath',310,410)
    vs.operation='SCALE'
    tree.links.new(base.links[0].from_socket,vs.inputs[0])
    if isinstance(factor,float):
        vs.inputs['Scale'].default_value=factor
    else:
        tree.links.new(factor,vs.inputs['Scale'])
    tree.links.new(vs.outputs[0],base)
    bsdf.location=(568,100)
    tree.nodes.get("Material Output").location=(889,100)


def bed_material(source):
    m=source.copy()
    m.name='PRESS_Fresh section'
    tree=m.node_tree
    link=tree.links.new
    powder=make_node(tree,'Attribute',-1740,-1880)
    powder.attribute_name='PRESS_Powder'
    weight=powder.outputs['Fac']
    # Keep the underlying physical colour and opposition response. Feather
    # the correction exactly to zero at the patch edges.
    for i,n in enumerate(sorted((n for n in tree.nodes if n.type=='BUMP'),key=lambda n:n.location.x)):
        level=n.inputs['Strength']
        damping=(0.,.39,.44,.89,.61)[min(i,4)]
        if damping:
            fall=value(tree,'MULTIPLY',weight,-damping*level.default_value,-1460+190*i,-1840)
            strength=value(tree,'ADD',fall,level.default_value,-1440+190*i,-2060)
            link(strength,level)
    # Some of the finer, lighter weathered skin is physically peeled off by
    # the exhaust or scratched away by a tip. Read the actual vertical change.
    cut=make_node(tree,'Attribute',-1505,1380)
    cut.attribute_name='PRESS_Initial height'
    xyz=make_node(tree,'SeparateXYZ',-1505,1100)
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    link(tex.outputs['Object'],xyz.inputs[0])
    dep=value(tree,'SUBTRACT',cut.outputs['Fac'],xyz.outputs['Z'],-1190,1230)
    mag=value(tree,'ABSOLUTE',dep,0.,-995,1230)
    tint=make_node(tree,'MapRange',-755,1240)
    tint.inputs['From Max'].default_value=.010
    tint.inputs['To Min'].default_value=1.
    tint.inputs['To Max'].default_value=.613
    link(mag,tint.inputs[0])
    old=make_node(tree,'Attribute',-775,894)
    old.attribute_name='PRESS_Patina'
    bias=value(tree,'ADD',1.,old.outputs['Fac'],-485,930)
    shade=value(tree,'MULTIPLY',tint.outputs[0],bias,-210,1155)
    scale_color(tree,shade)
    return m


def fixed_texture(material):
    """Use the carried coordinates on each fracture, down to the grain."""
    tree=material.node_tree
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    rest=make_node(tree,'Attribute',-1753,-42)
    rest.attribute_name='PRESS_Crust'
    # A steep fault exposes the fine aggregate on its side. Let the maps
    # follow the fracture in three dimensions instead of smearing vertically.
    for n in tree.nodes:
        if n.type=='TEX_IMAGE':
            n.projection='BOX'
            n.projection_blend=.38
    for link in list(tex.outputs['Object'].links):
        tree.links.new(rest.outputs['Vector'],link.to_socket)


def moving_material(source):
    m=source.copy()
    m.name='PRESS_Folded silt'
    tree=m.node_tree
    # Freshly exposed pockets vary across one fold as well as from one
    # clod to the next. Carry the same fleck of mineral through the skid.
    noise=make_node(tree,'TexNoise',-811,1170)
    noise.inputs['Scale'].default_value=34.
    noise.inputs['Detail'].default_value=2.6
    noise.inputs['Roughness'].default_value=.65
    tex=next(n for n in tree.nodes if n.type=='TEX_COORD')
    tree.links.new(tex.outputs['Object'],noise.inputs['Vector'])
    d=value(tree,'MULTIPLY',noise.outputs[0],1.03,-567,1210)
    scale_color(tree,value(tree,'ADD',d,.265,-318,1190))
    r=value(tree,'MULTIPLY',noise.outputs[0],-.25,-564,978)
    tree.links.new(value(tree,'ADD',r,.992,-322,967),tree.nodes['Principled BSDF'].inputs['Roughness'])
    fixed_texture(m)
    for node in tree.nodes:
        if node.type=='BUMP':
            node.inputs['Strength'].default_value*=.56
    return m


def record(mesh,xyz):
    dst=mesh.attributes.new('PRESS_Crust','FLOAT_VECTOR','POINT')
    dst.data.foreach_set('vector',np.ascontiguousarray(xyz,dtype='f').ravel())
