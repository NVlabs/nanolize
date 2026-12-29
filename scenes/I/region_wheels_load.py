"""Small secondary movements on both main trucks, after I001.Footprint.
The tread datum, steel, axle height, free profile and wheel phase stay shared.
The running ribs stay on the shared footprint. Distances in metres.
"""
from math import exp,sin
import bpy
import base

def response(f,front):
    # A tyre at rest gets a short tug aft as it hits the fast moving bed.
    # The sidewalls take up the additional lateral bow with the oleo stroke.
    t=max(0.,f-(base.FRONT if front else base.REAR))
    stroke=1.-base.extension(f)/base.TRAVEL
    drag=t*exp(1.-t/1.42)/1.42
    recovery=sin(t*1.25)*exp(-t/4.5)
    swell=(.0087 if front else .0101)*stroke+.0028*drag+.0011*recovery
    shear=(.0094 if front else .0116)*drag+.0027*recovery+.0014*stroke
    return swell,shear

def crease(front):
    tree=bpy.data.node_groups.new('WHEELS_Flex.'+('Fore' if front else 'Aft'),'GeometryNodeTree')
    tree.is_modifier=True
    for direction in ('INPUT','OUTPUT'):
        tree.interface.new_socket(name='Geometry',in_out=direction,socket_type='NodeSocketGeometry')
    def n(kind,x,y,*values,op=None):
        q=tree.nodes.new(kind)
        q.location=(x*202,y)
        if op: q.operation=op
        for i,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket): tree.links.new(v,q.inputs[i])
            elif v is not None: q.inputs[i].default_value=v
        return q
    def vec(op,x,y,*values):
        return n('ShaderNodeVectorMath',x,y,*values,op=op).outputs[int(op=='DOT_PRODUCT')]
    def math(op,x,y,*values):
        return n('ShaderNodeMath',x,y,*values,op=op).outputs[0]
    def ease(x,y,value,start,stop):
        e=n('ShaderNodeMapRange',x,y,value,start,stop,0.,1.)
        e.interpolation_type='SMOOTHSTEP'
        return e.outputs[0]
    level=n('GeometryNodeObjectInfo',0,420,base.level())
    level.transform_space='RELATIVE'
    down=n('FunctionNodeRotateVector',1,410,(0,0,-1),level.outputs['Rotation']).outputs[0]
    aft=n('FunctionNodeRotateVector',1,660,(1,0,0),level.outputs['Rotation']).outputs[0]
    p=n('GeometryNodeInputPosition',0,-135).outputs[0]
    depth=vec('DOT_PRODUCT',2,280,p,down)
    along=vec('DOT_PRODUCT',2,575,p,aft)
    cross=n('ShaderNodeSeparateXYZ',2,-328,p).outputs[1]
    # Loaded radius is 531.5 mm. Keep the bead seat rigid. Broaden the
    # shoulder most about 78 mm above the runway, tapering into the ribs.
    rise=ease(3,127,depth,.327,.451)
    return_to_tread=ease(3,-174,depth,.526,.462)
    low=math('MULTIPLY',4,76,rise,return_to_tread)
    distance=math('ABSOLUTE',3,525,along)
    width=ease(4,493,distance,.352,.012)
    side=math('MULTIPLY',4,-296,cross,4.73)
    shape=math('MULTIPLY',5,140,low,width)
    wall=math('MULTIPLY',6,65,shape,side)
    bulge=n('ShaderNodeValue',6,-196)
    bulge.label='Sidewall under load'
    drag=n('ShaderNodeValue',6,792)
    drag.label='Friction on touchdown'
    for f in range(base.REAR-1,205):
        for value,amount in zip((bulge,drag),response(f,front)):
            value.outputs[0].default_value=amount
            value.outputs[0].keyframe_insert(data_path='default_value',frame=f)
    tree.animation_data.action.name=tree.name
    for fc in tree.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    base.sync(tree)
    across=math('MULTIPLY',7,48,wall,bulge.outputs[0])
    swell=n('ShaderNodeCombineXYZ',8,-140,None,across).outputs[0]
    stretch=math('MULTIPLY',6,450,rise,width)
    lag=math('MULTIPLY',7,663,stretch,drag.outputs[0])
    shifted=vec('SCALE',8,465,aft,None,None,lag)
    delta=vec('ADD',9,255,shifted,swell)
    # The arc of the raised shoulder shortens under load. Let it settle
    # a little way round the outer rib instead of cutting all the mould
    # lines flat at the same angle. This falls to zero before the tread.
    skin=ease(5,-432,math('ABSOLUTE',4,-512,cross),.147,.197)
    # The sidewall recovers its curve earlier than the centre rib.
    # Ease its corners back up just inside the ends of the contact patch.
    # This small offset is zero across every running land.
    corner=ease(5,-680,distance,.014,.206)
    decay=ease(5,-915,distance,.348,.204)
    shoulder=math('MULTIPLY',6,-641,corner,decay)
    arc=math('MULTIPLY_ADD',7,-690,shoulder,-1.12,width)
    fold=math('MULTIPLY',7,-370,low,skin)
    face=math('MULTIPLY',8,-685,fold,arc)
    release=math('MULTIPLY',8,-474,face,bulge.outputs[0])
    bow=math('MULTIPLY',9,-395,release,1.32)
    settle=vec('SCALE',10,-359,down,None,None,bow)
    delta=vec('ADD',11,49,delta,settle)
    geo=n('NodeGroupInput',11,560).outputs[0]
    out=n('GeometryNodeSetPosition',12,530,geo,None,None,delta)
    n('NodeGroupOutput',13,530,out.outputs[0])
    return tree

def fit(tyre,tree):
    # Each mark uses its parent's deformation, on top of the unchanged
    # shared contact tree. The bearing, dish, bolts and valve do not flex.
    for ob in [tyre]+list(tyre.children):
        if ob==tyre or ob.modifiers.get('WHEELS_Load'):
            ob.modifiers.new('WHEELS_Carcass','NODES').node_group=tree

def pressed_dust(nt,link,tone,key):
    """Only the strained part of the shoulder shows fresh powder. The powder
    comes from the rotating UVs, the pressure envelope is fixed to the road.
    Use shading position here so the envelope stays put across the shutter.
    """
    def node(kind,x,y):
        q=nt.nodes.new('ShaderNode'+kind)
        q.location=(x,y)
        return q
    def calc(op,x,y,*a):
        q=node('Math',x,y)
        q.operation=op
        for i,v in enumerate(a):
            if isinstance(v,bpy.types.NodeSocket): link(v,q.inputs[i])
            else: q.inputs[i].default_value=v
        return q.outputs[0]
    surface=node('NewGeometry',-1840,-836)
    centre=node('ObjectInfo',-1840,-1222)
    z=node('SeparateXYZ',-1645,-880)
    c=node('SeparateXYZ',-1645,-1170)
    link(surface.outputs['Position'],z.inputs[0])
    link(centre.outputs['Location'],c.inputs[0])
    drop=calc('SUBTRACT',-1460,-975,c.outputs[2],z.outputs[2])
    gate=node('MapRange',-1260,-952)
    gate.interpolation_type='SMOOTHSTEP'
    gate.inputs['From Min'].default_value=.405
    gate.inputs['From Max'].default_value=.472
    link(drop,gate.inputs[0])
    weight=node('Value',-1030,-830)
    weight.label='Dust on flexed shoulder'
    for f in range(base.REAR-1,205):
        bow,shear=response(f,'.F.' in key)
        weight.outputs[0].default_value=max(0.,bow*24.+shear*2.)
        weight.outputs[0].keyframe_insert(data_path='default_value',frame=f)
    for fc in nt.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    dust=node('Attribute',-1060,-1110)
    dust.attribute_name='WHEELS_ShoulderDust'
    pressure=calc('MULTIPLY',-832,-923,gate.outputs[0],weight.outputs[0])
    powder=calc('MULTIPLY',-596,-1020,dust.outputs['Fac'],pressure)
    return calc('MULTIPLY_ADD',-342,-1000,powder,tone,tone)
