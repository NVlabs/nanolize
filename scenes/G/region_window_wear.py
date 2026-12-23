"""Surface changes from the assembly process and the use of the bar.
No generated maps or exterior dirt. Distances in the shader are LM metres.
"""
from math import sin,cos,pi,exp
from random import Random
import craft,shared
from region_window_optics import Graph

def noise(g,col,coords,scale,detail=2.):
    tex=g.node('TexNoise',col)
    g.set(tex,'Vector',coords)
    g.set(tex,'Scale',scale)
    g.set(tex,'Detail',detail)
    return tex.outputs['Fac']

def tint(g,col,weight,a,b):
    node=g.node('MixRGB',col,weight,a,b)
    return node.outputs[0]

def burnish(m,length):
    """Interrupted shoe tracks in the exposed 70 mm between the supports."""
    mat=m['shaft']
    bs=craft.principled(mat)
    g=Graph(mat,clear=False)
    co=g.node('TexCoord',3).outputs['Object']
    z=g.node('SeparateXYZ',4,co).outputs['Z']
    dist=g.math(6,'ABSOLUTE',g.math(5,'ADD',z,length/2-.055))
    contact=g.falloff(7,dist,.014,.008)
    scuffs=g.math(8,'ABSOLUTE',g.math(7,'SUBTRACT',dist,.0102))
    bands=g.falloff(9,scuffs,.0016,.00044)
    around=g.vector(4,'MULTIPLY',co,(135,135,1700))
    turned=noise(g,5,around,1.0)
    broken=noise(g,5,co,154.)
    patches=g.falloff(6,broken,.38,.645,.05,.98)
    ring=g.math(10,'MULTIPLY',bands,patches)
    change=g.math(9,'MULTIPLY',contact,g.falloff(8,turned,.29,.78,.035,.34))
    rubbed=g.math(11,'MAXIMUM',change,ring)
    raw=tint(g,11,g.falloff(10,turned,.28,.8),shared._rgba('5D5D5B'),shared._rgba('6B6966'))
    g.set(bs,'Base Color',tint(g,12,rubbed,raw,shared._rgba('A4A39D')))
    base=g.math(11,'ADD',g.falloff(7,turned,.18,.8,.298,.391),g.math(8,'MULTIPLY',patches,.042))
    g.set(bs,'Roughness',g.math(12,'MULTIPLY_ADD',rubbed,-.153,base))

def attributes(rim,line,profile,data):
    """Wear fades across the face from the inside edge of the land."""
    wear=[]
    for i,(_p,_q,j,u) in enumerate(line):
        # Clearance of a tool around the bar mount and heater connector.
        centres=([(.196,.024),(.275,.039),(.443,.024),(.61,.041)],
                 [(.17,.053),(.38,.025),(.847,.055)],
                 [(.32,.06),(.642,.034),(.773,.035),(.812,.043)])[j]
        a=min(1.,sum(exp(-((u-c)/r)**2) for c,r in centres))
        for k,(r,h,tag) in enumerate(profile):
            lip=exp(-((r-11.6)/3.9)**2-((h-43.6)/2.05)**2)
            land=exp(-((r-8.5)/1.2)**2-((h-24.)/1.44)**2)
            wear.append((.045+.61*a)*(lip+land))
    data.attributes.new('handling','FLOAT','POINT').data.foreach_set('value',wear)

def edge_finish(m):
    mat=m['frame']
    bs=craft.principled(mat)
    g=Graph(mat,clear=False)
    geo=g.node('TexCoord',5).outputs['Object']
    a=g.node('Attribute',6)
    a.attribute_name='handling'
    wear=a.outputs['Fac']
    chip=noise(g,6,geo,365.)
    broad=noise(g,6,geo,39.)
    drag=g.falloff(7,broad,.26,.73,.4,1.)
    breakup=g.falloff(7,chip,.49,.71,.033,.90)
    dye=g.math(9,'MULTIPLY',wear,g.math(8,'MULTIPLY',drag,breakup))
    tint0=craft._source(mat.node_tree,bs.inputs['Base Color'])
    rough=craft._source(mat.node_tree,bs.inputs['Roughness'],'VALUE')
    bare=tint(g,9,chip,shared._rgba('777872'),shared._rgba('A9A79E'))
    g.set(bs,'Base Color',tint(g,10,dye,tint0,bare))
    g.set(bs,'Metallic',g.math(10,'MULTIPLY_ADD',dye,.51,.33))
    g.set(bs,'Roughness',g.math(10,'MULTIPLY_ADD',dye,-.168,rough))

def rings(k,m,rim,win,j,u,r,seed):
    """A few discontinuous crescents of exposed undercoat under the three
    marked nuts. Match the machined flange surface within a few microns."""
    gen=Random(seed)
    v,faces=[],[]
    def height(w):
        return base_height(w)+.035
    def base_height(x):
        knots=((9.2,42.),(10,43.11),(11.52,43.84),(14.55,44.24),(34.8,44.52),(41.6,44.45))
        for (p,h),(q,z) in zip(knots,knots[1:]):
            if x<=q:return h+(z-h)*(x-p)/(q-p)
        return knots[-1][-1]
    for i in range(5):
        start=gen.uniform(-pi,pi)
        delta=gen.uniform(.14,1.39)
        size=gen.uniform(7.56,8.44)
        for l in range(19):
            t=l/18.
            a=start+t*delta
            b=len(v)
            for sign in (-1,1):
                radius=size+sign*gen.uniform(.16,.67)*sin(pi*(.04+.92*t))
                edge=r+radius*cos(a)
                v.append(rim.point(j,u,edge,height(edge))+rim.d[j]*(.001*radius*sin(a)))
            if l:faces.append((b-2,b-1,b+1,b))
    k.mesh('Bearing wear',v,faces,m['brushed'],win)

def finish(m,length):
    # Use enough large-scale variation to survive the focus pull. Small changes
    # of hue distinguish parts which were painted in different operations.
    for j,(name,val,freq,rough) in enumerate((
            ('frame',.28,31,.112),('body',.22,31,.127),('alloy',.17,54,.112),
            ('brushed',.26,41,.126),('hardware',.20,58,.13),('nut',.21,88,.129),
            ('rubber',.18,70,.091),('tape',.215,85,.115),('cuff',.23,62,.130),
            ('lead',.19,36,.083),('flock',.37,77,.123),('foil',.25,94,.133),
            ('sheath',.24,62,.114),('black',.22,64,.121),('bus',.18,72,.103),
            ('case',.245,48,.122))):
        craft.vary(m[name],hue=.005,value=val,rough=rough,scale=freq,seed=7.13*j+.353)
    burnish(m,length)
    edge_finish(m)
    # A deforming jacket must carry the grain with it during the snap.
    t=m['lead'].node_tree
    uv=t.nodes.new('ShaderNodeAttribute')
    uv.attribute_name='stock'
    uv.location=(-1250,70)
    for node in tuple(t.nodes):
        if node.type=='TEX_COORD':
            for link in tuple(node.outputs['Object'].links):t.links.new(uv.outputs['Vector'],link.to_socket)

def grip_finish(m,length):
    """Shallow diamond texture moulded into the dark rubber. The polished
    fingerprint-sized patches and the bare strip underneath keep their gloss.
    Everything moves with the sleeve as the end bearing shivers.
    """
    mat=m['sheath']
    bs=craft.principled(mat)
    g=Graph(mat,clear=False)
    co=g.node('TexCoord',1).outputs['Object']
    x,y,z=g.node('SeparateXYZ',2,co).outputs
    theta=g.math(3,'ARCTAN2',y,x)
    t=g.math(3,'ADD',z,length*.34)
    body=g.falloff(4,t,.013,.0185)
    field=g.math(5,'MULTIPLY',body,g.falloff(4,t,length*.68-.013,length*.68-.0175))
    info=g.node('Attribute',2)
    info.attribute_name='contact'
    smooth=info.outputs['Fac']
    # Tool pitch around the circumference is just over 4 mm, with a
    # flattened crown. Leave the mould split and end beads unpatterned.
    phi=g.math(4,'MULTIPLY',theta,21.)
    along=g.math(4,'MULTIPLY',t,1513.)
    plus=g.math(6,'SINE',g.math(5,'ADD',phi,along))
    minus=g.math(6,'SINE',g.math(5,'SUBTRACT',phi,along))
    low=g.math(7,'MINIMUM',plus,minus)
    groove=g.falloff(8,low,-.48,-.997)
    # A slight longitudinal mould mark interrupted by finger pressure.
    part=g.math(6,'ABSOLUTE',g.math(5,'ADD',theta,.53))
    line=g.falloff(7,part,.053,.013)
    openline=g.falloff(7,part,.111,.048)
    cut=g.math(8,'SUBTRACT',1.,openline)
    stain=noise(g,4,co,72.,2.3)
    thick=g.falloff(5,stain,.31,.69,.62,1.)
    pressure=g.math(7,'MULTIPLY',thick,g.falloff(6,smooth,.18,.82,1.,.135))
    strength=g.math(8,'MULTIPLY',pressure,field)
    valley=g.math(9,'MULTIPLY',cut,groove)
    height=g.math(10,'MULTIPLY',strength,g.math(9,'SUBTRACT',line,valley))
    old=bs.inputs['Normal'].links[0].from_socket
    bump=g.node('Bump',11)
    g.set(bump,'Height',height)
    g.set(bump,'Strength',.72)
    g.set(bump,'Distance',.000235)
    g.set(bump,'Normal',old)
    g.set(bs,'Normal',bump.outputs['Normal'])
    color=craft._source(mat.node_tree,bs.inputs['Base Color'])
    rough=craft._source(mat.node_tree,bs.inputs['Roughness'],'VALUE')
    contrast=g.math(11,'MULTIPLY_ADD',height,.62,1.)
    g.set(bs,'Base Color',g.vector(12,'SCALE',color,contrast))
    relief=g.math(12,'MULTIPLY_ADD',height,-.13,rough)
    g.set(bs,'Roughness',relief)
    g.set(bs,'Coat Roughness',g.math(12,'MULTIPLY_ADD',strength,.19,.142))
    g.set(bs,'Coat Weight',g.math(12,'MULTIPLY_ADD',smooth,.20,.081))
    # Make the tiny flat left by the old camera shoe a little less even.
    mat=m['seatline']
    bs=craft.principled(mat)
    g=Graph(mat,clear=False)
    co=g.node('TexCoord',4).outputs['Object']
    track=g.vector(5,'MULTIPLY',co,(618.,618.,53.))
    rubbed=noise(g,6,track,1.)
    g.set(bs,'Roughness',g.falloff(7,rubbed,.32,.72,.115,.245))
    g.set(bs,'Base Color',tint(g,8,g.falloff(7,rubbed,.33,.65),shared._rgba('7E8481'),shared._rgba('B7B7B1')))
    # The shoe wipes this surface in the long direction. Leave a little
    # of the darker oxide in wide breaks between points of contact.
    a=g.node('Attribute',4)
    a.attribute_name='contact'
    crossing=noise(g,6,g.vector(5,'MULTIPLY',co,(148.,148.,29.)),1.)
    islands=g.falloff(7,crossing,.315,.694,.025,.91)
    touch=g.math(8,'MAXIMUM',g.math(7,'MULTIPLY',a.outputs['Fac'],.95),islands)
    film=g.math(9,'MULTIPLY',g.falloff(8,rubbed,.16,.73,1.,.62),g.math(8,'SUBTRACT',1.,touch))
    bright=bs.inputs['Base Color'].links[0].from_socket
    satin=bs.inputs['Roughness'].links[0].from_socket
    g.set(bs,'Base Color',tint(g,10,film,bright,shared._rgba('474A49')))
    g.set(bs,'Roughness',g.math(10,'MULTIPLY_ADD',film,.184,satin))
