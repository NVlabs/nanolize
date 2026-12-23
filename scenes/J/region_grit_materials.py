"""Shaders for the fixed stone's bed. Distances and coordinates in metres."""
import bpy
import assets
import base as B
from region_grit_fines import SPAN,grit_data

# Relief amplitude, not grain diameter. A mm on the ground is about three
# output pixels measured across the frame. The grazing key magnifies slopes.
COAST_HEIGHT = .0041
MACRO_HEIGHT = .00106
FLOUR_HEIGHT = .000236
PARTICLE_HEIGHT = .00139

class Network:
    def __init__(self,mat):
        self.tree=mat.node_tree
        self.link=self.tree.links.new

    def node(self,kind,x,y,label):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.label='GRIT_'+label
        n.location=(x,y)
        return n

    def put(self,target,value):
        if isinstance(value,bpy.types.NodeSocket):
            self.link(value,target)
        else:
            target.default_value=value

    def math(self,kind,a,b,x,y,label,c=None):
        n=self.node('Math',x,y,label)
        n.operation=kind
        self.put(n.inputs[0],a)
        self.put(n.inputs[1],b)
        if c is not None:self.put(n.inputs[2],c)
        return n.outputs[0]

    def linear(self,val,slope,offset,x,y,label):
        return self.math('MULTIPLY_ADD',val,slope,x,y,label,offset)

    def scale(self,val,mul,x,y,label):
        n=self.node('VectorMath',x,y,label)
        n.operation='SCALE'
        self.put(n.inputs[0],val)
        self.put(n.inputs['Scale'],mul)
        return n.outputs[0]

    def range(self,val,l,h,a,b,x,y,label):
        n=self.node('MapRange',x,y,label)
        n.interpolation_type='SMOOTHSTEP'
        for target,value in zip(n.inputs,(val,l,h,a,b)):self.put(target,value)
        return n.outputs[0]

    def noise(self,point,scale,detail,x,y,label,rough=.57):
        n=self.node('TexNoise',x,y,label)
        self.link(point,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=rough
        return n.outputs[0]

    def image(self,point,id,key,period,x,y,label,box=False):
        # The shared kit has already loaded two of the scalar maps.
        path=assets.path(id,key)
        im=next((i for i in bpy.data.images if i.filepath==path and
                 i.colorspace_settings.name=='Non-Color'),None)
        if im is None:
            im=bpy.data.images.load(path,check_existing=False)
            im.name='GRIT_'+id+'.'+key
            im.colorspace_settings.name='Non-Color'
        n=self.node('TexImage',x,y,label)
        n.image=im
        if box:n.projection='BOX';n.projection_blend=.32
        self.link(self.scale(point,1./period,x-184,y,label+' scale'),n.inputs[0])
        return n.outputs[0]

    def bump(self,height,distance,strength,prev,x,y,label):
        n=self.node('Bump',x,y,label)
        self.put(n.inputs['Distance'],distance)
        self.put(n.inputs['Strength'],strength)
        self.put(n.inputs['Height'],height)
        if prev is not None:self.link(prev,n.inputs['Normal'])
        return n.outputs[0]

    def principled(self,color,rough,normal,spec,x,y,label):
        p=self.node('BsdfPrincipled',x,y,label)
        self.link(color,p.inputs['Base Color'])
        self.put(p.inputs['Roughness'],rough)
        self.put(p.inputs['Specular IOR Level'],spec)
        self.link(normal,p.inputs['Normal'])
        return p.outputs[0]

    def phase(self,geo,amount,base,x,y):
        n=self.node('VectorMath',x,y,'Sun on viewing axis')
        n.operation='DOT_PRODUCT'
        self.link(geo.outputs['Incoming'],n.inputs[0])
        n.inputs[1].default_value=B.LM_SUN
        d=self.math('MAXIMUM',n.outputs[1],0.,x+179,y,'Backscatter')
        d=self.math('POWER',d,11.,x+358,y,'Opposition')
        return self.linear(d,amount,base,x+537,y,'Phase')

def bed_material(original):
    """A dedicated material slot on the local faces. Only the middle changes.
    Use the actual inherited shader in the overlap so neighbouring crews'
    treatment of the far slope is carried right through the joint.
    """
    m=original.copy()
    m.name='GRIT_Mare • undisturbed fines'
    g=Network(m)
    out=next(n for n in g.tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
    far=out.inputs['Surface'].links[0].from_socket
    tex=g.node('TexCoord',-2300,2270,'Metres').outputs['Object']
    geo=g.node('NewGeometry',-2300,3200,'Incidence')
    phase=g.phase(geo,1.49,.98,-2010,3200)
    patch=g.noise(tex,4.7,4,-2050,2750,'Mixed soil')
    mill=g.noise(tex,38.,3,-2050,2250,'Aggregates')
    fine=g.noise(tex,727.,2,-2050,1390,'Powder',.61)
    warp=g.node('VectorMath',-1820,2560,'Gently break repeat')
    warp.operation='MULTIPLY_ADD'
    g.link(patch.node.outputs['Color'],warp.inputs[0])
    warp.inputs[1].default_value=(.092,.092,0.)
    g.link(tex,warp.inputs[2])
    coast=g.image(warp.outputs[0],'coast_sand_01','disp',.806,-1340,2100,'Faint changes in packing')
    macro=g.image(warp.outputs[0],'moon_macro_01','disp',.219,-1340,1650,'Clotted fines')
    pocket=g.range(mill,.295,.641,.27,1.17,-1070,1860,'Sheltered flour')
    height=g.math('MULTIPLY',pocket,MACRO_HEIGHT,-855,1680,'Grain slope')
    uv=g.node('VectorMath',-2200,972,'Fixed footprint')
    uv.operation='MULTIPLY_ADD'
    g.link(tex,uv.inputs[0])
    uv.inputs[1].default_value=(1./SPAN,1./SPAN,0.)
    uv.inputs[2].default_value=(.5-B.STONE_XY[0]/SPAN,.5-B.STONE_XY[1]/SPAN,0.)
    map_node=g.node('TexImage',-1880,992,'Angular fines')
    map_node.image=grit_data()
    map_node.extension='EXTEND'
    g.link(uv.outputs[0],map_node.inputs[0])
    channels=g.node('SeparateXYZ',-1525,992,'Relief, mineral value, packing')
    g.link(map_node.outputs[0],channels.inputs[0])
    grains,tint,density=channels.outputs
    weight=g.linear(density,.69,.42,-1130,977,'Rough pockets')
    mheight=g.math('MULTIPLY',weight,height,-836,1090,'Coarser grains')
    n=g.bump(coast,COAST_HEIGHT,.77,None,-605,2130,'Worn depressions')
    n=g.bump(macro,mheight,.78,n,-402,1890,'Dry crumbs')
    n=g.bump(grains,PARTICLE_HEIGHT,.94,n,-517,1440,'Mineral fragments')
    n=g.bump(fine,FLOUR_HEIGHT,.78,n,-209,1650,'Silt')
    large=g.noise(tex,.27,4,-2110,3690,'Common mare variations',.64)
    mood=g.linear(large,.395,-.046,-1490,3450,'Continuity with plain')
    v=g.linear(patch,.319,mood,-1150,2890,'Broad differences')
    v=g.linear(coast,.26,v,-950,2780,'Darker lows')
    v=g.linear(mill,.33,v,-750,2670,'Fine deposits')
    v=g.linear(fine,.47,v,-550,2550,'Flour in aggregate')
    v=g.linear(macro,.22,v,-350,2430,'Clods')
    pocket_value=g.linear(density,-.18,-.491,-1136,692,'Basalt rich pockets')
    mineral=g.linear(tint,1.33,pocket_value,-888,867,'Mineral value')
    v=g.math('ADD',mineral,v,-310,2750,'Silt variation')
    v=g.math('MULTIPLY',v,phase,-140,2590,'Chalky down Sun')
    col=g.scale(original.diffuse_color[:3],v,95,2510,'Mare grey')
    r=g.range(mill,.14,.88,.8,.97,75,2190,'Compact to loose')
    local=g.principled(col,r,n,.082,343,2495,'Fine bed')
    distance=g.node('VectorMath',545,2940,'Distance to marker')
    distance.operation='DISTANCE'
    g.link(tex,distance.inputs[0])
    distance.inputs[1].default_value=(*B.STONE_XY,0.)
    w=g.range(distance.outputs[1],1.15,B.TALUS_RAD-.45,1.,0.,745,2910,'Blend to common terrain')
    mix=g.node('MixShader',990,1840,'Continuous bed')
    for s,val in zip(mix.inputs,(w,far,local)):g.link(val,s)
    out.location=(1270,1840)
    g.link(mix.outputs[0],out.inputs['Surface'])
    return m

def fragment_material(label,clod=False):
    """Sun-facing weathered surfaces and a cooler exposed interior.
    GRIT_Flour is set in geometry from height above the adjacent silt.
    """
    m=bpy.data.materials.new('GRIT_'+label)
    m.use_nodes=True
    m.node_tree.nodes.clear()
    g=Network(m)
    out=g.node('OutputMaterial',1100,0,'Finish')
    tex=g.node('TexCoord',-1800,-100,'Metres').outputs['Object']
    geo=g.node('NewGeometry',-1800,650,'Island')
    phase=g.phase(geo,1.29 if clod else .53,.98 if clod else .85,-1420,805)
    island=g.range(geo.outputs['Random Per Island'],0.,1.,.50 if clod else .54,1.16,-1415,503,'Glass to dusty grey')
    patch=g.noise(tex,87,4,-1410,-110,'Weathering')
    grain=g.noise(tex,795,2.7,-1410,-595,'Crystal')
    coat=g.node('Attribute',-1010,282,'Depth in silt')
    coat.attribute_name='GRIT_Flour'
    if clod:
        base=(.079,.073,.066)
        p=g.linear(patch,.73,.332,-847,416,'Blind pockets')
        n=g.bump(patch,.0017,.73,None,-635,-198,'Friable')
    else:
        base=(.062,.060,.058)
        rock=g.image(tex,'rock_boulder_dry','color',.212,-1035,-131,'Basalt fines',True)
        p=g.linear(rock,1.92,-.61,-687,208,'Mottled fracture')
        p=g.linear(patch,.36,p,-487,206,'Recesses')
        n=g.bump(rock,.00125,.65,None,-671,-105,'Mottled crust')
        n=g.bump(patch,.00238,.78,n,-443,-275,'Abraded plane')
    # Sparse light crystals and dark glassy points sit within the larger
    # aggregate. Fragments and the undisturbed bed share a scale of fines.
    crystals=g.noise(tex,451.,1.26,-1445,-1510,'Inclusions',.49)
    light=g.range(crystals,.696,.829,0.,.78,-1215,-1470,'Pale grains')
    dark=g.range(crystals,.219,.342,.62,1.,-1215,-1655,'Glassy grains')
    p=g.linear(grain,.35,p,-236,162,'Embedded crystals')
    p=g.math('ADD',p,light,-180,1003,'Bright inclusions')
    p=g.math('MULTIPLY',p,dark,13,1007,'Dark inclusions')
    v=g.math('MULTIPLY',p,island,-28,255,'Dust grade')
    v=g.math('MULTIPLY',v,phase,170,381,'Phase response')
    if not clod:
        crush=g.node('Attribute',-672,1006,'Interrupted skin')
        crush.attribute_name='GRIT_Cortex'
        a=g.linear(crush.outputs['Fac'],-.535,1.,-430,901,'Glass in the break')
        v=g.math('MULTIPLY',v,a,128,588,'Dark face')
        pore=g.range(grain,.29,.434,.44,1.,-343,-122,'Pitted matrix')
        v=g.math('MULTIPLY',v,pore,189,807,'Mafic inclusions')
        n=g.bump(pore,.00044,.74,n,-392,-656,'Small pits')
        # Signed distance to the actual broken lip. Only one step on
        # each of three spalls runs fine enough to need sub-pixel relief.
        attr=g.node('Attribute',-1540,-1030,'Chipped ledge')
        attr.attribute_name='GRIT_Step'
        separate=g.node('SeparateXYZ',-1300,-1030,'Distance, extent, width')
        g.link(attr.outputs['Vector'],separate.inputs[0])
        dist,extent,width=separate.outputs
        wobble=g.linear(grain,2.08,-1.04,-1090,-905,'Broken edge')
        x=g.math('ADD',dist,wobble,-898,-914,'Step')
        a=g.math('ABSOLUTE',x,0.,-713,-977,'Split shoulder')
        scale=g.linear(width,1.18,.17,-896,-1160,'Flake width')
        band=g.range(a,.04,scale,1.,0.,-519,-1030,'Broken faces')
        scar=g.math('MULTIPLY',band,extent,-316,-1030,'Discontinuous recess')
        dark=g.linear(scar,-.54,1.,8,-1193,'Darker glass')
        v=g.math('MULTIPLY',v,dark,336,743,'Exposed heart')
        b=g.linear(scar,-1.,1.,-98,-998,'Irregular lip')
        n=g.bump(b,.00092,.85,n,126,-894,'Fine edge of fracture')
    v=g.linear(coat.outputs['Fac'],.093 if clod else .174,v,364,363,'Lighter soil')
    col=g.scale(base,v,554,335,'Basalt')
    r=g.range(patch,.25,.74,.79 if clod else .68,.97,231,-59,'Dry skin')
    n=g.bump(grain,.00042 if clod else .00064,.74,n,-153,-422,'Grit')
    p=g.principled(col,r,n,.088 if clod else .118,778,277,'Fractured')
    g.link(p,out.inputs['Surface'])
    return m
