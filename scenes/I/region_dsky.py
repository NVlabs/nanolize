"""Eagle, Panel 4. Coordinates in mm on the face (+x right, +z up,
depth d measured OUT toward crew along -y). Scene times in I frames.
The shared factory owns the panel datums, all digits and switch centres.
"""
import math
from math import sin, cos, pi, tau
import random
import bpy
from mathutils import Vector, geometry
import base
import shared

PREFIX = 'DSKY_D'
SEED = 11051969
ATLAS_PX = 3072
ATLAS_MM = 204.8
MM = .001
BLANK = ('', '', '')
CODE_2 = ('01202', '00000', '00000')
CODE_1 = ('01201', '00000', '00000')
STRENGTH = {'Digits':1.10, 'EL':.30, 'Divider':.65, 'PROG':1.60}
POLISHED = ('VERB','NOUN','ENTR')
KEY_COUNT, TILE_COUNT, SCREW_COUNT = 19, 14, 12
CAP_HEIGHT = .00390  # local y offset in m from the stem centre
BORE_SIDES = 40
HEAD_ARC_STEPS = 21
SLIP_COUNTS = 21
WIPE_STREAKS = 26
ACTIVITY_POWER = .36
# A few landmarks for anyone adjusting the optics. These are the actual
# face planes in mm, measured out from the shared chassis.
FILTER_FACE, EL_FACE = 7.245, 7.402
BEZEL_W, BEZEL_H = 79.65, 115.20
REDESIGNATE_END = 2596  # estimated, GET seconds since 102:00:00


# Selected MIT descent log samples and intermediate estimates.
# I, speed in tenths of ft/s or sight line in degrees, sink in tenths,
# computed height in ft. The flight and the log use slightly different epochs.
BRAKING = (
    (19,18921,1176,28018), (31,17280,1097,26286), (49,15275,988,23916),
    (54,14811,967,23393), (63,12260,1168,19680), (72,9610,1369,15273),
    (81,7372,1321,11360), (87,5262,1257,7380))
APPROACH = (
    (89,66,1250,7129), (99,66,1214,6636), (114,59,982,4772),
    (124,57,880,4085), (142,54,720,3000), (153,52,602,2474),
    (221,47,380,1689), (230,42,337,1247), (258,36,269,819),
    (282,35,267,750), (335,33,229,700), (370,32,194,600),
    (388,31,174,562), (401,30,152,506), (423,28,118,430))
LANDING = (
    (423,590,118,430), (459,580,105,400), (493,563,67,337),
    (528,478,35,300), (542,411,29,286), (564,244,23,260),
    (571,190,28,250), (576,194,29,244), (582,174,39,220),
    (599,151,44,200), (616,126,47,160), (638,108,40,137),
    (669,90,35,100), (702,74,21,75), (723,62,22,66),
    (755,43,25,40), (777,38,25,30), (802,36,22,20), (844,33,7,19))

def readings(frame, samples):
    for a,b in zip(samples,samples[1:]):
        if frame <= b[0]:
            t = (frame-a[0])/(b[0]-a[0])
            return tuple(round(a[i]+t*(b[i]-a[i])) for i in (1,2,3))
    return samples[-1][1:]

def schedule():
    # GET and the trajectory are compressed between calls. Sample on screen
    # holds, retaining the cue frames even for the fastest parts of the cut.
    for f in (1,10):
        x,y,h,_,_,_,get = base.telemetry(f)
        slant = round(math.hypot(x,y,h)/185.2)
        mins,ss = divmod(round(2492-get),60)
        yield f,'63','16','68',(f'+{slant:05d}',f'{mins:02d} {ss:02d}', '-00084' if f==1 else '-00079'),False
    yield base.ALARM[0],'63','06','63',BLANK,True
    def guidance(f,program,noun,samples,alarm=False):
        v,s,h=readings(f,samples)
        return f,program,'06',noun,(f'+{v:05d}', f'-{s:05d}', f'+{h:05d}'),alarm
    for f in (24,31):
        yield guidance(f,'63','63',BRAKING,True)
    yield 38,'63','05','09',BLANK,True
    yield 39,'63','05','09',CODE_2,True
    for f in (49,base.THROTTLE,59,63,68,72,77,81,84,87):
        yield guidance(f,'63','63',BRAKING)

    def n64(f):
        # Estimate remaining redesignation time to the 500 ft gate, saturated
        # at the two-digit cell limit. The third cell has no strokes.
        angle,s,h = readings(f,APPROACH)
        t = min(99,max(0,round(REDESIGNATE_END-base.telemetry(f)[-1])))
        return f,'64','06','64',(f'{t:02d} {angle:02d}', f'-{s:05d}', f'+{h:05d}'),False
    for f in (base.P64,99,104,109,114,119,124,130,136,142,148):
        yield n64(f)
    yield 153,'64','','',BLANK,False
    yield base.ALARM[1],'64','06','64',BLANK,True
    # LOOK 28: start the digit in the left cell, accept as a padded
    # two-digit field with NOUN and ENTR respectively.
    for (f,_),(v,n) in zip(base.QUERY,(('','64'),('5 ','64'),('05',''),('05','9 '),('05','09'))):
        yield f,'64',v,n,BLANK,True
    yield base.QUERY_RESULT,'64','05','09',CODE_1,True
    for f in (218,221,226):
        yield n64(f)
    yield base.ALARM[2],'64','06','64',BLANK,True
    yield 241,'64','05','09',BLANK,True
    yield 242,'64','05','09',CODE_2,True
    yield n64(250)
    yield n64(255)
    yield base.ALARM[3],'64','06','64',BLANK,True
    for f in (274,282,301,318,335,353,370,388,397,405,413,419):
        yield n64(f)
    for f in sorted({a[0] for a in LANDING} | {431,440,449,475,510,554,653,737,789}):
        yield guidance(f,'66','60',LANDING)

def part(name):
    return bpy.data.objects[PREFIX+'.'+name]

def material(name):
    return bpy.data.materials[PREFIX+'.'+name]

def bsdf(m):
    return m.node_tree.nodes['Principled BSDF']

def steps(fc):
    # set_dsky writes every segment of every field at each cue, including
    # identical neighbours. Keep only genuine changes, plus the initial state.
    state=None
    keep=[]
    for key in fc.keyframe_points:
        value=key.co.y
        if value!=state:
            keep.append((key.co.x,value))
            state=value
    fc.keyframe_points.clear()
    fc.keyframe_points.add(len(keep))
    for pt,xy in zip(fc.keyframe_points,keep):
        pt.co=xy
        pt.interpolation='CONSTANT'
    fc.update()

def program(root):
    for cue in schedule():
        shared.set_dsky(root,*cue)
    for name,power in STRENGTH.items():
        m = material(name)
        m.name = 'DSKY_EMIT_'+name
        if name=='PROG':
            action=m.node_tree.animation_data.action
            action.name='DSKY_Caution'
            for fc in action.fcurves:
                for k in fc.keyframe_points:
                    k.co.y = power if k.co.y>0 else 0
                steps(fc)
            base.clock(m.node_tree)
        else:
            bsdf(m).inputs['Emission Strength'].default_value=power
    for o in root.children_recursive:
        if 'cell' in o:
            for fc in o.animation_data.action.fcurves:
                steps(fc)

def travel():
    for frame,legend in base.KEY_PRESSES:
        cap=part('Key.'+legend)
        x,y,z=base.KEYS[legend]
        assert abs(cap.location.x-x)<1e-6 and abs(cap.location.z-z)<1e-6
        for df,press in ((-2,0),(0,1),(2,0)):
            cap.location.y=y+CAP_HEIGHT+base.KEY_TRAVEL*press
            cap.keyframe_insert('location',index=1,frame=frame+df)

def mm(x,d,z):
    return x*MM,-d*MM,z*MM

# Mesh building ------------------------------------------------------------
def assign(o,m):
    o.material_slots[0].link='OBJECT'
    o.material_slots[0].material=m

def paint(m,colour=None,metal=None,rough=None):
    b=bsdf(m).inputs
    if colour:
        b['Base Color'].default_value=m.diffuse_color=shared._rgba(colour)
    if metal is not None:
        b['Metallic'].default_value=m.metallic=metal
    if rough is not None:
        b['Roughness'].default_value=m.roughness=rough
    return m

def ring(w,h,r,d,n):
    """Rounded rectangle, ccw seen from front. mm."""
    for sign_x,sign_z,start in ((1,1,0),(-1,1,1),(-1,-1,2),(1,-1,3)):
        for i in range(n+1):
            a=(start+i/n)*pi/2
            yield mm((w*.5-r)*sign_x+r*cos(a),d,(h*.5-r)*sign_z+r*sin(a))

def profile(k,name,parent,x,z,w,h,r,points,mats,n=7,closed=False,cap=False):
    """Loft a section around a rounded opening, sharp at shoulder rings.
    Each tuple is inset, projection, material of following band, hard corner.
    """
    vertices,faces,ids=[],[],[]
    count=4*(n+1)
    for i,(a,d,m,s) in enumerate(points):
        vertices.extend(ring(w-2*a,h-2*a,max(r-a,.29),d,n))
        if i==len(points)-1 and not closed:break
        j=(i+1)%len(points)
        for u in range(count):
            v=(u+1)%count
            faces.append((i*count+u,i*count+v,j*count+v,j*count+u))
            ids.append(m)
    if cap:
        faces.extend([tuple(range(count-1,-1,-1)),tuple(range(len(vertices)-count,len(vertices)))])
        ids.extend([0,points[-1][2]])
    o=k.mesh(name,vertices,faces,mats[0],parent,smooth=True)
    o.location=mm(x,0,z)
    mesh=o.data
    for mat in mats[1:]:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index',ids)
    sharp=[i for i,pt in enumerate(points) if pt[3]]
    for e in mesh.edges:
        a,b=e.vertices
        e.use_edge_sharp=(a//count==b//count and a//count in sharp)
    if cap:
        mesh.polygons[-1].use_smooth=False
        mesh.polygons[-2].use_smooth=False
    return o

def replace(original,new):
    """Keep the assembly, parents, animation, origin, and target names."""
    mesh=original.data
    original.modifiers.clear()
    original.data=new.data
    bpy.data.objects.remove(new,do_unlink=True)
    if not mesh.users:bpy.data.meshes.remove(mesh)

# Thin layered finishes ----------------------------------------------------
class Finish:
    def __init__(self,m):
        self.t=m.node_tree
        self.b=bsdf(m)
        self.i=0
    def node(self,typ,x=None,y=None):
        self.i+=1
        nd=self.t.nodes.new('ShaderNode'+typ)
        nd.location=(x if x is not None else -1500+220*((self.i-1)%6),
                     y if y is not None else 700-460*((self.i-1)//6))
        return nd
    def feed(self,out,sock):
        if isinstance(out,bpy.types.NodeSocket): self.t.links.new(out,sock)
        else: sock.default_value=out
    def set(self,key,out):
        self.feed(out,self.b.inputs[key])
    def math(self,op,x,y,clamp=False):
        nd=self.node('Math')
        nd.operation=op
        nd.use_clamp=clamp
        self.feed(x,nd.inputs[0])
        self.feed(y,nd.inputs[1])
        return nd.outputs[0]
    def ramp(self,x,v0,v1,u0=0,u1=1):
        nd=self.node('MapRange')
        for inp,val in zip(nd.inputs,[x,u0,u1,v0,v1]):
            self.feed(val,inp)
        return nd.outputs[0]
    def mix(self,a,b,f,op='MIX'):
        nd=self.node('MixRGB')
        nd.blend_type=op
        for v,s in zip((f,a,b),nd.inputs):
            self.feed(shared._rgba(v) if isinstance(v,str) else v,s)
        return nd.outputs[0]
    def mult(self,a,f):
        return self.mix(a,f,1,'MULTIPLY')
    def noise(self,coord,freq,detail=2):
        n=self.node('TexNoise')
        self.feed(coord,n.inputs[0])
        n.inputs['Scale'].default_value=freq
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]
    def bump(self,height,distance,strength=.45):
        n=self.node('Bump',-310,-320)
        n.inputs['Strength'].default_value=strength
        n.inputs['Distance'].default_value=distance*MM
        self.feed(height,n.inputs['Height'])
        self.set('Normal',n.outputs[0])

def texture(m,freq,relief,rough,albedo=.05,spread=.035):
    """Millimetre-scale orange peel with variation between pieces."""
    t=Finish(m)
    tex=t.node("TexCoord")
    tex.object=part("Guidance")
    coord=tex.outputs["Object"]
    grain=t.noise(coord,freq,2.3)
    dye=t.noise(coord,freq*.095,2.8)
    value=t.ramp(dye,1-albedo,1+albedo,.25,.75)
    if spread:
        rnd=t.node('ObjectInfo').outputs['Random']
        value=t.math('MULTIPLY',value,t.ramp(rnd,1-spread,1+spread))
    shade=t.mult(tuple(m.diffuse_color),value)
    t.set('Base Color',shade)
    t.set('Roughness',t.ramp(grain,*rough,.17,.83))
    t.bump(grain,relief)
    return t

def compressed_seal(k,p,x,w,h,r,depth,floor,seal,edge,glass):
    """One seated lip, scarf joint displaced from centre on the EL side.
    The piece curls slightly at the cut and is squeezed at opposite ends."""
    # Take small samples along the long edges to show the rubber sitting
    # a fraction high where it turns the corner.
    n=7
    profile_loops=[
        (3.13,depth-1.35,0),(3.44,depth-1.20,0),
        (3.70,depth-1.27,0),(3.83,depth-1.53,0),
        (3.83,floor+.32,1 if glass else 0),(4.07,floor+.09,0),
        (4.1,5.79,0)]
    points,faces,tags=[],[],[]
    for j,(a,d,m) in enumerate(profile_loops):
        pp=list(ring(w-2*a,h-2*a,max(r-a,.58),d,n))
        bottom=3*(n+1)
        zz=pp[bottom-1][2]/MM
        if glass:
            join=9.74+(a-3.7)*.375
            pp[bottom:bottom]=[mm(join+s,d+lift,zz+crimp) for s,lift,crimp in
                    ((-7.4,0,.014),(-1.74,-.025,.033),(-.37,.089,.041),
                     (-.135,.096,.052),(-.101,-.14,-.18),(.115,-.18,-.128),
                     (.149,.014,-.013),(.34,.032,0),(2.56,.061,.02),(8.49,0,0))]
        # Deliberately different seats, with a little squeeze in the corners.
        for u,v,z in pp:
            if glass:
                u+=.000114*math.exp(-((z+.048)/.023)**2)*min(0,u/.033)
            else:
                u-=.000137*math.exp(-((z-.038)/.02)**2)*max(0,u/.034)
            points.append((u,v,z))
        count=len(pp)
        if j==len(profile_loops)-1:break
        for i in range(count):
            a1=j*count+i
            b1=j*count+(i+1)%count
            faces.append((a1,b1,b1+count,a1+count))
            tags.append(2 if glass and bottom+3<=i<bottom+6 else m)
    o=k.mesh('Inner compression',points,faces,seal,p,smooth=True)
    o.location=mm(x,0,35.1)
    o.data.materials.append(edge)
    o.data.materials.append(material('Shadow'))
    o.data.polygons.foreach_set('material_index',tags)
    for e in o.data.edges:
        i,j=e.vertices
        if i//count==j//count and i//count in (4,5):
            e.use_edge_sharp=True

def witness_marks(t):
    # Two small installation witnesses where the tool kissed the lip.
    burn,cut,dirt=wear(t)
    base_col=t.b.inputs['Base Color'].links[0].from_socket
    rough=t.b.inputs['Roughness'].links[0].from_socket
    t.set('Base Color',t.mix(t.mix(base_col,'524F42',dirt),'DEDDD1',cut))
    # Roughened primer at the outside of the chip, glazed on the exposed edge.
    relief=t.math('ADD',t.math('MULTIPLY',dirt,.6),cut)
    grain=t.b.inputs['Normal'].links[0].from_node.inputs['Height'].links[0].from_socket
    t.bump(t.math('SUBTRACT',grain,t.math('MULTIPLY',relief,2.7)),.022,.52)
    t.set('Roughness',t.math('SUBTRACT',rough,t.math('MULTIPLY',cut,.174)))
    t.set('Metallic',t.ramp(cut,.41,.83))

def bezels(k,p):
    # Separate anodised retainers rim the EL and caution banks. The sill
    # catches the cabin flood, but the deep inner return is blackened.
    lip=k.mat('Bezel','ADADA2',.41,.39)
    witness_marks(texture(lip,3570,.027,(.263,.53),.095))
    clear=k.mat('Rubbed lip','B6BAB1',.58,.3)
    witness_marks(texture(clear,1820,.011,(.23,.44),.111))
    deep=k.mat('Return','53554B',.5,.44)
    seal=k.mat('Seal','242925',0,.61)
    texture(seal,1550,.032,(.52,.69),.12)
    edge=k.mat('Filter edge','797842',.43,.19)
    for x in (-40.8,40.3):
        glass=x>0
        w,h,r=BEZEL_W,BEZEL_H,3.65
        depth=9.46 if glass else 10.22
        profile(k,'Rubber flange',p,x,35.1,w+.67,h+.65,r+.34,
                [(.35,2.09,0,1),(.035,2.4,0,0),(0,2.77,0,0),(.085,3.13,0,0),
                 (.24,3.25,0,0),(1,3.34,0,0),(1.35,2.1,0,1)],
                [seal],closed=True)
        profile(k,'Retainer',p,x,35.1,w,h,r,[
            (.65,3.11,2,1),(.10,3.59,0,1),(0,4.57,0,1),
            (0,depth-1.14,0,0),(.067,depth-.82,0,0),
            (.41,depth-.27,0,0),(.60,depth-.097,0,0),(.84,depth,0,1),
            (2.29,depth,0,0),(2.39,depth-.012,0,0),
            (2.49,depth-.042,1,0),(2.74,depth-.119,1,0),
            (3.12,depth-.47,1,0),(3.24,depth-.75,2,1),
            (3.26,depth-1.28,2,1),(3.48,depth-1.42,2,1),(3.5,3.1,2,1)
        ],[lip,clear,deep],n=9,closed=True)
        floor=7.20 if glass else 8.10
        compressed_seal(k,p,x,w,h,r,depth,floor,seal,edge,glass)
    for o in p.children:
        if (o.name.startswith(PREFIX+'.Screw') or o.name.startswith(PREFIX+'.Driver')) and o.location.z>.091:
            o.location.x*=1.045
            o.location.z=.094

def tile_finish(mat,is_prog=False):
    # Frosted plastic mosaic. Screen-printed text is on the face. A pair
    # of diffused lamp pools behind the PROG tile leaves a slightly dimmer rim.
    t=Finish(mat)
    coords=t.node('TexCoord')
    g=coords.outputs['Generated']
    u=t.node('SeparateXYZ')
    t.feed(g,u.inputs[0])
    a,b=[t.math('ABSOLUTE',t.math('SUBTRACT',u.outputs[i],.5),0) for i in (0,2)]
    rim=t.math('MAXIMUM',a,b)
    border=t.ramp(rim,1,.62,.425,.50)
    # Slight uneven mould cooling, more amber through the long return,
    # polished crown and a darkening at the foot of the lens.
    corner=t.math('ADD',t.math('MULTIPLY',a,a),t.math('MULTIPLY',b,b))
    border=t.math('MULTIPLY',border,t.ramp(corner,1.045,.79,.07,.43))
    coords.object=part('Guidance')
    mottling=t.noise(coords.outputs['Object'],1360,2.5)
    t.set('Roughness',t.ramp(mottling,.25,.42))
    value=t.math('MULTIPLY',t.ramp(mottling,.889,1.095,.21,.81),border)
    if not is_prog:
        rnd=t.node('ObjectInfo').outputs['Random']
        value=t.math('MULTIPLY',value,t.ramp(rnd,.872,1.092))
        old=t.node('ObjectInfo').outputs['Color']
        plastic=t.mult(tuple(mat.diffuse_color),old)
    else:
        plastic=tuple(mat.diffuse_color)
    t.set('Base Color',t.mult(plastic,value))
    t.set('Coat Weight',.255)
    t.set('Coat Roughness',t.ramp(mottling,.09,.175))
    wiped(t,.38)
    touch,cut,soil=wear(t)
    clean=t.b.inputs['Base Color'].links[0].from_socket
    t.set('Base Color',t.mix(clean,'5C5038',soil))
    t.bump(t.math('SUBTRACT',mottling,t.math('MULTIPLY',cut,1.81)),.011,.47)
    if is_prog:
        d=t.math('SUBTRACT',t.math('SQRT',t.math('ADD',t.math('MULTIPLY',a,a),.009),0),.224)
        d=t.math('ADD',t.math('MULTIPLY',d,d), t.math('MULTIPLY',t.math('MULTIPLY',b,b),.29))
        colour=t.mix('FFDE02','FFA802',t.ramp(d,0,1,0,.115))
        brightness=t.ramp(d,.424,.121,0,.14)
        t.set('Emission Color',t.mult(colour,t.math('MULTIPLY',brightness,value)))

# Period silk screening ---------------------------------------------------
# Hand-drawn condensed grotesk masters in hundredths of cap height.
# Each tuple of four values is one quadratic. Counter loops follow the ink.
INK = {
'A':(72,[(0,0),(26,100),(46,100),(72,0),(54,0),(49,21),(23,21),(18,0)],
        [(27,37),(45,37),(36,79)]),
'B':(66,[(0,0),(0,100),(35,100),(63,100,63,75),(63,58,50,53),
         (66,48,66,29),(66,0,36,0)],
        [(17,85),(17,60),(33,60),(46,60,46,73),(46,85,33,85)],
        [(17,44),(17,15),(34,15),(48,15,48,30),(48,44,34,44)]),
'C':(67,[(67,32),(66,-1,34,-1),(0,-1,0,36),(0,64),(0,101,34,101),
         (65,101,67,69),(49,69),(48,85,34,85),(18,85,18,65),(18,35),
         (18,15,34,15),(48,15,49,32)]),
'E':(58,[(0,0),(0,100),(58,100),(58,84),(17,84),(17,60),(53,60),
         (53,44),(17,44),(17,16),(58,16),(58,0)]),
'G':(69,[(69,52),(69,0),(57,0),(55,9),(48,-1,32,-1),(0,-1,0,36),
         (0,64),(0,101,35,101),(66,101,69,70),(51,70),(49,85,35,85),
         (18,85,18,64),(18,35),(18,15,35,15),(52,15,52,34),
         (52,37),(34,37),(34,52)]),
'I':(18,[(0,0),(0,100),(18,100),(18,0)]),
'K':(70,[(0,0),(0,100),(17,100),(17,56),(48,100),(69,100),(39,60),
         (70,0),(50,0),(27,44),(17,31),(17,0)]),
'L':(57,[(0,0),(0,100),(18,100),(18,16),(57,16),(57,0)]),
'M':(86,[(0,0),(0,100),(25,100),(43,33),(61,100),(86,100),(86,0),
         (70,0),(70,72),(51,0),(35,0),(16,72),(16,0)]),
'N':(69,[(0,0),(0,100),(18,100),(52,34),(52,100),(69,100),(69,0),
         (52,0),(17,68),(17,0)]),
'O':(71,[(0,37),(0,63),(0,101,35.5,101),(71,101,71,63),(71,37),
         (71,-1,35.5,-1),(0,-1,0,37)],
        [(18,36),(18,15,35.5,15),(53,15,53,36),(53,64),
         (53,85,35.5,85),(18,85,18,64)]),
'P':(65,[(0,0),(0,100),(35,100),(65,100,65,69),(65,38,35,38),(18,38),(18,0)],
        [(18,84),(18,54),(33,54),(47,54,47,69),(47,84,33,84)]),
'R':(69,[(0,0),(0,100),(35,100),(65,100,65,70),(65,48,48,43),(69,0),
         (49,0),(30,40),(18,40),(18,0)],
        [(18,84),(18,56),(33,56),(47,56,47,70),(47,84,33,84)]),
'S':(66,[(0,31),(17,31),(18,14,34,14),(48,14,48,27),(48,37,32,42),
         (1,52,1,73),(1,101,33,101),(63,101,64,71),(47,71),(46,86,33,86),
         (19,86,19,74),(19,65,36,59),(66,50,66,29),(66,-1,33,-1),
         (1,-1,0,31)]),
'T':(66,[(0,84),(0,100),(66,100),(66,84),(42,84),(42,0),(24,0),(24,84)]),
'U':(68,[(0,100),(18,100),(18,31),(18,15,34,15),(50,15,50,31),
         (50,100),(68,100),(68,31),(68,-1,34,-1),(0,-1,0,31)]),
'V':(70,[(0,100),(19,100),(35,25),(52,100),(70,100),(45,0),(25,0)]),
'Y':(68,[(0,100),(20,100),(34,61),(49,100),(68,100),(43,42),(43,0),(25,0),(25,42)]),
' ':(26,)
}

def flatten(path,n=8):
    out=[]
    for q in path:
        if len(q)==2:
            out.append(q)
        else:
            x,y=out[-1]
            for j in range(1,n+1):
                u=j/n
                out.append(((1-u)**2*x+2*(1-u)*u*q[0]+u*u*q[2],
                            (1-u)**2*y+2*(1-u)*u*q[1]+u*u*q[3]))
    if out[0]==out[-1]:
        out.pop()
    return out

def lettering(k,old,word,h,sx,spacing=17):
    """Replace the factory type with flat vector stencils, leaving
    dimensions in mm. Thickening a font afterwards can choke small counters.
    """
    name=old.name
    data=bpy.data.curves.new(name,'CURVE')
    data.dimensions='2D'
    data.fill_mode='BOTH'
    lines=word.split('\n')
    scale=h*.01*MM
    for j,line in enumerate(lines):
        x=-.5*(sum(INK[c][0] for c in line)+spacing*(len(line)-1))
        y=-50+(len(lines)*.5-.5-j)*137
        for c in line:
            w,*loops=INK[c]
            for path in loops:
                points=flatten(path)
                s=data.splines.new('POLY')
                s.points.add(len(points)-1)
                s.points.foreach_set('co',[v for u,t in points
                   for v in ((u+x)*scale*sx,(t+y)*scale,0.,1.)])
                s.use_cyclic_u=True
            x+=w+spacing
    data.materials.append(old.active_material)
    o=k._obj('Ink',data,old.location,old.rotation_euler,old.parent)
    o['legend']=word
    font=old.data
    bpy.data.objects.remove(old,do_unlink=True)
    if not font.users:bpy.data.curves.remove(font)
    o.name=name
    data.name=name
    return o

def ground_edges(k,p):
    # The edge of the tinted glass is ground slightly proud of its seat.
    # Polished returns at the sill catch the actual green EL reflection.
    e=k.mat('Olive bevel','737548',.29,.142)
    clear=k.mat('Polished glass edge','747E5C',.63,.078)
    bsdf(clear).inputs['Coat Weight'].default_value=.68
    bsdf(clear).inputs['Coat Roughness'].default_value=.078
    profile(k,'Beveled filter',p,40.3,35.1,71.9,107.44,.72,[
        (0,7.305,0,1),(.093,7.286,1,1),(.27,7.051,1,0),
        (.387,6.567,0,0),(.486,6.14,0,0),(.53,5.92,0,1)
    ],[e,clear],n=6)
    # Tucked adhesive line at the outside foot of the compression gaskets.
    m=k.mat('Potting','555044',.12,.45)
    for x in (-40.8,40.3):
        profile(k,'Setting compound',p,x,35.1,80.14,115.81,4.03,[
            (0,6.549,0,0),(.087,6.997,0,0),(.22,7.126,0,0),(.341,7.18,0,0)
        ],[m],n=8)

def mosaic(k,p,grid,return_m,edge):
    # Common milled mask with 14 openings. One casting, no grid seams.
    holes=[outline(-40.8,35.1,73.46,109.86,1.68,7)]
    for o in p.children:
        if 'tile' in o:
            x,z=o.location.x*1000,o.location.z*1000
            holes.append(outline(x,z,32.88,13.0,.64,5))
    coords,tris,_=planar(holes)
    plane(k,'Recessed mask',p,grid,coords,tris,8.89)
    for x,z in [(o.location.x*1000,o.location.z*1000) for o in p.children if 'tile' in o]:
        profile(k,'Lens aperture',p,x,z,32.88,13,.64,[
            (0,8.89,0,0),(.085,8.881,0,0),(.183,8.83,1,0),
            (.256,8.736,1,0),(.32,8.56,2,0),(.343,8.23,2,1),(.356,7.97,2,1)
        ],[grid,return_m,edge],n=5)

def annunciators(k,p):
    # A common milky grid, shallow picture-frame reveals inside each cell.
    # All legends keep their shared order. Only the PROG tile lights.
    grid=k.mat('Matrix','BEBFB7',.12,.42)
    casting=texture(grid,2380,.018,(.32,.55),.075)
    grime=wear(casting)[2]
    face=casting.b.inputs['Base Color'].links[0].from_socket
    casting.set('Base Color',casting.mix(face,'675F49',grime))
    return_m=k.mat('White mask bevel','C7C8B9',.16,.32)
    edge=k.mat('Cell reveal','777467',.19,.39)
    ink=k.mat('Screen enamel','343732',.035,.39)
    texture(ink,3710,.006,(.32,.49),.16,.12)
    # A matte screen print keeps the letters dark in the cabin flood.
    bsdf(ink).inputs['Specular IOR Level'].default_value=.31
    texture(material('Type'),3110,.003,(.27,.46),.16,.048)
    mosaic(k,p,grid,return_m,edge)
    back=part('Annunciators')
    back.location.y=-.00583
    back.scale.x=.974
    back.scale.z=.983
    assign(back,k.mat('Louvre','6A6454',.04,.53))
    tile_finish(paint(material('White tile'),'B0B3B2',.03))
    tile_finish(paint(material('Yellow tile'),'B1AB9B',.02))
    tile_finish(paint(part('Tile.PROG').active_material,'AAA381',.02),True)
    rng=random.Random(SEED)
    seats={}
    # Set the lenses before the silk-screen in case object order changes.
    for o in sorted(tuple(p.children),key=lambda ob:'tile' not in ob):
        if 'tile' in o:
            x,z=o.location.x*1000,o.location.z*1000
            # A loose fit, within the rabbet. Locate the printed legends
            # with the actual lenses, including the slightly proud ones.
            dx,dz=rng.uniform(-.19,.19),rng.uniform(-.112,.112)
            twist=rng.uniform(-.009,.009)
            d=rng.uniform(8.22,8.51)
            o.scale.x=rng.uniform(31.52,31.73)/34.5
            o.scale.z=rng.uniform(11.65,11.75)/14.34
            o.location=mm(x+dx,d-1.65,z+dz)
            o.rotation_euler.y=twist
            o.modifiers[0].width=rng.uniform(.00021,.00033)
            o.modifiers[0].segments=4
            # A few phenolic windows from the warmer moulding lot.
            if o['tile'] in ('NO ATT','TRACKER','VEL'):
                o.color=(1.054,.958,.792,1)
            else:
                q=rng.uniform(-.046,.05)
                o.color=(.99+q,.982,.979-q,1)
            seats[o['tile']]=(dx,dz,twist,d)
        elif o.type=='FONT' and o.active_material==material('Type'):
            word=o.data.body
            if o.location.x<0:
                word={'GIMBAL LOCK':'GIMBAL\nLOCK','UPLINK ACTY':'UPLINK\nACTY'}.get(word,word)
                dx,dz,twist,d=seats[o.data.body]
                o.location.y=-(d+.018)*MM
                o.rotation_euler.y=twist+rng.uniform(-.004,.004)
                shift={'KEY REL':-.39,'TEMP':.435}.get(word,0)
                o.location.x+=MM*(dx+shift+rng.uniform(-.125,.13))
                o.location.z+=MM*(dz+rng.uniform(-.14,.155))
                legend=lettering(k,o,word,3.92 if word=='PROG' else 3.70,1.018)
                assign(legend,ink)
            else:
                o.location.y=-.007344
                lettering(k,o,word,4.08,1.12,22)
        elif o.type=='FONT' and o.data.body=='COMP\nACTY':
            o.location.y=-.007401
            lettering(k,o,o.data.body,3.81,1.08,23)
        elif o.name.startswith(PREFIX+'.Filter frame'):
            o.visible_shadow=False
            # The label mask is a film, without a bright raised wall.
            o.location.y=-.007303
            o.scale.y=.22
        elif o.name.startswith(PREFIX+'.Rule'):
            o.visible_shadow=False
            o.location.y=-.007372

# EL sandwich ------------------------------------------------------------
def inset(vs,d):
    """Parallel edges for the six-sided strokes of the shared mask."""
    path=[Vector((v[0],v[2])) for v in vs]
    result=[]
    for j,b in enumerate(path):
        a,c=path[j-1],path[(j+1)%len(path)]
        n1=(b-a).normalized()
        n2=(c-b).normalized()
        m=(n1+n2)*(d*MM/(1+n1.dot(n2)))
        result.append((b.x-m.y,b.y+m.x))
    return result

def bond_scatter(k):
    # Thin optical scatter in the adhesive immediately around the
    # luminous ink. Only the perimeter needs this lobe, on the same
    # driven mesh. One straight transparent ray, no refracted caustic.
    coat=k.mat('Diffusion','385B31')
    coat.name='DSKY_EMIT_Digits_Bond'
    coat.cycles.emission_sampling='NONE'
    tree=coat.node_tree
    tree.nodes.remove(bsdf(coat))
    n=tree.nodes.new
    link=tree.links.new
    through=n('ShaderNodeBsdfTransparent')
    through.location=(-80,120)
    halo=n('ShaderNodeEmission')
    halo.location=(-80,-60)
    halo.inputs['Color'].default_value=(.074,.93,.124,1)
    radius=n('ShaderNodeAttribute')
    radius.location=(-370,-170)
    radius.attribute_name='DSKY_Diffusion'
    link(radius.outputs['Fac'],halo.inputs['Strength'])
    add=n('ShaderNodeAddShader')
    add.location=(160,95)
    link(through.outputs[0],add.inputs[0])
    link(halo.outputs[0],add.inputs[1])
    target=tree.nodes['Material Output']
    target.location=(420,95)
    link(add.outputs[0],target.inputs[0])
    return coat

def el_strokes(k,p):
    # A very faint electrode remains in the brown dichroic filter when
    # unpowered. Keep those in one mesh, just behind the animated strokes.
    # The lit stroke falls off across ~.25 mm of diffusing dielectric.
    printed,paths=[],[]
    scattering=bond_scatter(k)
    # Phosphor in a printed mask. Feather the skirts along the long edges
    # but stop spreading at the pointed mitres so two adjacent strokes
    # do not obscure one another. Temper three much-used electrodes.
    layers=((-0.42,.002),(-.23,.036),(-.094,.097),(0,.213),(.11,.58),
            (.227,.84),(.384,.98),(.495,1.0))
    aged={'R22a':.78,'R35e':.755,'V0b':.805}
    for o in tuple(p.children):
        if 'cell' not in o:continue
        o.visible_shadow=False
        cross=o['cell'].endswith('h')
        src=[v.co.copy() for v in o.data.vertices]
        n=len(src)
        i=len(printed)
        paths.append(tuple(range(i,i+n)))
        printed.extend((v[0],-(FILTER_FACE+(.101 if cross else .062))*MM,v[2]) for v in src)
        luminous,radiance,faces=[],[],[]
        for step,(delta,brightness) in enumerate(layers):
            # Disperse a little at the tips, more at the sides.
            perimeter=inset(src,delta)
            if delta<0:
                # Hold 45 degree tips at every radius. The longest
                # extension along the axis is smaller than the half gap.
                reach=.137*(1.-math.exp(delta/.108))
                shift=-delta*math.sqrt(2.)-reach
                axis=Vector(perimeter[3])-Vector(perimeter[0])
                v=axis.normalized()*(shift*MM)
                perimeter=[Vector(pos)+(v if i in (0,1,5) else -v)
                           for i,pos in enumerate(perimeter)]
            luminous.extend((x,-(EL_FACE+(.041 if cross else 0))*MM,z) for x,z in perimeter)
            radiance.extend([brightness*aged.get(o['cell'],1.)]*n)
            if step:
                a=(step-1)*n
                for j in range(n):
                    m=(j+1)%n
                    faces.append((a+j,a+m,a+m+n,a+j+n))
        faces.append(tuple(range(len(luminous)-n,len(luminous))))
        field_start=len(faces)
        # Stagger successive edges within the bond. Preserve the narrow
        # unlit gaps between adjacent phosphor strokes.
        gap=.019*(1+'abcdefgh'.index(o['cell'][-1]))
        for step,(width,power) in enumerate(((-.32,0.),(-.025,.019),(.25,.011),
                                             (.49,.006),(.81,.002),(1.31,0.))):
            a=len(luminous)
            luminous.extend((x,-(EL_FACE+.055+gap)*MM,z) for x,z in inset(src,-width))
            radiance.extend([power]*n)
            if step:
                for j in range(n):
                    m=(j+1)%n
                    faces.append((a+j,a+m,a+m-n,a+j-n))
        mesh=o.data
        mesh.clear_geometry()
        mesh.from_pydata(luminous,[],faces)
        mesh.materials.append(scattering)
        mesh.polygons.foreach_set('material_index',[0]*field_start+[1]*(len(faces)-field_start))
        att=mesh.attributes.new('DSKY_Diffusion','FLOAT','POINT')
        att.data.foreach_set('value',radiance)
        mesh.update()
    ghost=k.mat('Electrodes','43482C',.045,.2)
    latent=k.mesh('Underprint',printed,paths,ghost,p)
    # This screen-printed conductor layer sits in contact with the EL sheet.
    latent.visible_shadow=False
    latent.visible_diffuse=False
    latent.visible_glossy=False
    m=bpy.data.materials['DSKY_EMIT_Digits']
    paint(m,'495333',.07,.15)
    t=Finish(m)
    a=t.node('Attribute')
    a.attribute_name='DSKY_Diffusion'
    v=a.outputs['Fac']
    rnd=t.node('ObjectInfo').outputs['Random']
    # The honey filter absorbs the shorter blue end of the emission.
    grit=t.noise(t.node('TexCoord').outputs['Object'],2930,2.1)
    peak=t.math('MULTIPLY',t.ramp(grit,.60,1.30,.20,.82),t.ramp(rnd,.845,1.129))
    # AC excitation stays almost steady through the long shutter.
    ripple=t.node('Value')
    ripple.label='EL supply'
    drive=ripple.outputs[0]
    rng=random.Random(SEED+106)
    for f in range(-2,847,2):
        drive.default_value=1.+rng.uniform(-.021,.017)
        drive.keyframe_insert('default_value',frame=f)
    t.t.animation_data.action.name='DSKY_Drive'
    base.clock(t.t)
    light=t.math('MULTIPLY',v,t.math('MULTIPLY',peak,drive))
    phosphor=t.mult(shared.PHOSPHOR,(.136,.86,.237,1))
    t.set('Emission Color',t.mult(phosphor,light))
    t.set('Base Color',t.mix('3B4025','639451',v))

def el_strips(k,p):
    # Three labels backed by dimmer EL and three illuminated rules.
    line=bpy.data.materials['DSKY_EMIT_Divider']
    t=Finish(paint(line,'50603A',.02,.145))
    v=t.node('TexCoord').outputs['Generated']
    xyz=t.node('SeparateXYZ')
    t.feed(v,xyz.inputs[0])
    a,b=[t.math('ABSOLUTE',t.math('SUBTRACT',xyz.outputs[j],.5),0) for j in (0,2)]
    dist=t.math('MAXIMUM',a,b)
    edge=t.ramp(dist,.96,.21,.364,.50)
    grit=t.noise(t.node('TexCoord').outputs['Object'],4000,1.6)
    glow=t.math('MULTIPLY',edge,t.ramp(grit,.64,1.32,.22,.79))
    t.set('Emission Color',t.mult('4FB35F',glow))
    comp=next(o for o in p.children if o.get('legend','').startswith('COMP'))
    panel=shared._emit(k,'Activity','5FDB64',ACTIVITY_POWER,'687758',.18)
    panel.name='DSKY_EMIT_Activity'
    assign(comp,panel)
    comp.visible_shadow=False
    # Busy during restart and the query. Interrupt only between cues.
    activity=bsdf(panel).inputs['Emission Strength']
    for start,span in ((9,4),(48,5),(74,3),(99,6),(141,4),(154,3),
                       (219,6),(250,4),(304,4),(368,6),(410,4),(439,5)):
        for df,v in ((-1,1.),(0,.14),(span,.105),(span+1,1.)):
            activity.default_value=v*ACTIVITY_POWER
            activity.keyframe_insert('default_value',frame=start+df)
    panel.node_tree.animation_data.action.name='DSKY_Activity'
    base.clock(panel.node_tree)
    for o in p.children:
        if o.name.startswith(PREFIX+'.Filter frame'):
            o.visible_shadow=False
            # Keep the three legends a little below the rules in luminance.
            o.scale.z=.938
        if o.name.startswith(PREFIX+'.Rule'):
            o.visible_shadow=False
            o.scale.z=.875
            o.scale.x=.94

def glass_coat(p):
    """Optical bond across the dark and light parts of the display.
    The cover is represented by a single continuous specular lobe on all
    the exposed substrates. No extra intersections over the type or digits.
    """
    page=material('Filter')
    comp=bpy.data.materials['DSKY_EMIT_Activity']
    digits=bpy.data.materials['DSKY_EMIT_Digits']
    ghost=bpy.data.materials['DSKY_Detail.Electrodes']
    rules=bpy.data.materials['DSKY_EMIT_Divider']
    for m in (page,ghost,digits,comp,rules):
        t=Finish(m)
        touch,cut,powder=wear(t)
        c=t.node('TexCoord')
        c.object=p
        deposit=t.noise(c.outputs['Object'],52,2)
        haze=t.math('ADD',t.ramp(deposit,.092,.138),
                    t.math('ADD',t.math('MULTIPLY',cut,.166),t.math('MULTIPLY',touch,.52)))
        # A faint woven transparent electrode behind the optical bond.
        # Resolve about 3.2 pixels per pitch in the close shot, soften it
        # in the wide shots with the filtered packed atlas.
        t.set('Coat Weight',t.ramp(touch,.67,.21,.04,.195))
        t.set('Coat IOR',1.39)
        t.set('Coat Roughness',haze)
        if m not in (page,ghost):
            e=t.b.inputs['Emission Color']
            origin=e.links[0].from_socket if e.is_linked else tuple(e.default_value)
            density=t.math('ADD',t.math('MULTIPLY',powder,.61),t.math('MULTIPLY',touch,.26))
            density=t.math('ADD',density,t.math('MULTIPLY',cut,.32))
            t.set('Emission Color',t.mult(origin,t.math('SUBTRACT',1,density,True)))
            continue
        # Even a little off normal the bandpass shifts towards amber.
        incident=t.node('LayerWeight')
        incident.inputs['Blend'].default_value=.5
        tint=t.ramp(incident.outputs['Facing'],.017,.197,0,.144)
        if m==page:
            # Raised inner edge of the bonded filter, visible in the
            # glancing rays at the retainer. Leave a slight amber line.
            f=t.node('SeparateXYZ')
            t.feed(c.outputs['Object'],f.inputs[0])
            dx=t.math('ABSOLUTE',t.math('SUBTRACT',f.outputs[0],.0403),0)
            dz=t.math('ABSOLUTE',t.math('SUBTRACT',f.outputs[2],.0351),0)
            inset=t.math('MINIMUM',t.math('SUBTRACT',.03595,dx),
                          t.math('SUBTRACT',.05364,dz))
            v=t.b.inputs['Base Color'].links[0].from_socket
        else:
            v=tuple(m.diffuse_color)
        col=t.mix(v,'86803B',tint)
        shade=t.math('ADD',t.ramp(deposit,.76,1.21),t.math('MULTIPLY',touch,1.71))
        if m==page:
            shade=t.math('MULTIPLY',shade,t.ramp(inset,.52,1,.0001,.00225))
            col=t.mix(col,'86773A',t.ramp(inset,.49,0.,.00024,.00076))
        tint=t.mult(col,shade)
        # Light collected by polish lines and fine cabin lint in the gasket.
        tint=t.mix(tint,'B3B295',t.math('MULTIPLY',cut,.37))
        t.set('Base Color',t.mix(tint,'AEAFA6',t.math('MULTIPLY',powder,.68)))

def filter_glass(k,p):
    glass=part('Glass')
    glass.location.y=-(FILTER_FACE-1.)*MM
    page=paint(material('Filter'),'373D25',.048)
    t=texture(page,73,.009,(.15,.229),.112,0)
    # The top coat below continues over both ink and glowing areas.
    # Small printed registration dots in the filter, like LOOK 28. Leave
    # daylight between them and the dividers, especially by the last digit.
    dots=k.mat('Glass index','969974',.113,.244)
    texture(dots,2980,.003,(.17,.31),.147,.059)
    for x,z in ([(40.3,z) for z in (84,71.7,60)] +
                [(x,z) for z in (38.99,20.37,1.75) for x in (6.96,73.64)]):
        k.cyl('Index',mm(x,7.293,z),.000416,.000034,dots,p,(pi/2,0,0),n=20).visible_shadow=False
    el_strokes(k,p)
    el_strips(k,p)
    glass_coat(p)

# Pressed and moulded parts -----------------------------------------------
# Machine real apertures for the keys, lamps and hardware, then inset the
# switch liners. Coordinates here are in the same mm as ring().

def outline(x,z,w,h,r,n):
    return [(x+a*1000,z+c*1000) for a,b,c in ring(w,h,r,0,n)]

def disc(x,z,r,n):
    return [(x+cos(tau*i/n)*r,z+sin(tau*i/n)*r) for i in range(n)]

def area(path):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(path,path[1:]+path[:1]))*.5

def planar(paths):
    """Return the two sides of a planar stencil. Handles nested counters."""
    coords,faces=[],[]
    for path in paths:
        order=list(range(len(coords),len(coords)+len(path)))
        coords.extend([Vector(c) for c in path])
        faces.append(order if area(path)>0 else order[::-1])
    verts,_,triangles,_,_,inside=geometry.delaunay_2d_cdt(coords,[],faces,1,.000015)
    outside_ink=[]
    inside_ink=[]
    for tri,ids in zip(triangles,inside):
        if 0 in ids:
            (outside_ink if len(ids)%2==1 else inside_ink).append(tri)
    return verts,outside_ink,inside_ink

def plane(k,tag,parent,mat,verts,tris,d):
    # Drop unused aperture vertices so the bounds match the visible object.
    live=sorted(set(i for tri in tris for i in tri))
    pivot={q:i for i,q in enumerate(live)}
    return k.mesh(tag,[mm(verts[i][0],d,verts[i][1]) for i in live],
                  [tuple(pivot[i] for i in tri) for tri in tris],mat,parent)

def switches(p):
    return sorted((o for o in p.children if o.name.startswith(PREFIX+'.Key.')),key=lambda o:o.name)

def studs(p):
    return sorted((o for o in p.children if o.name.startswith(PREFIX+'.Screw')),key=lambda o:o.name)

def keyhole(k,p,old,rng):
    # The narrow black phenolic liner sits below a lightly radiused lip.
    # Opening at the plunger is 20.87 x 19.51 mm. Catch light at its mouth.
    gasket=k.mat('Key boot','202221',.04,.495)
    trim=k.mat('Key reveal','878B87',.28,.36)
    dz=rng.uniform(-.017,.017)
    rim=profile(k,'Mouth',p,0,0,21.82,20.48,1.69,[
        (.00,6.55,0,1),(.02,7.18,0,0),(.082,7.50,0,0),
        (.13,7.62+dz,0,0),(.23,7.665+dz,0,0),(.316,7.61,0,0),
        (.40,7.51,1,1),(.47,7.29,2,0),(.475,4.10,2,1)
    ],[material('Plate'),trim,gasket],n=5)
    replace(old,rim)
    old.location.y=0.

def fascia(k,p):
    rng=random.Random(SEED+1)
    plate=material('Plate')
    plate_texture(plate)
    rim=k.mat('Cut edge','8F948D',.41,.397)
    return_m=k.mat('Recess','434840',.31,.48)
    # Covers most of the mounting shoulder. Leave a hairline joint.
    mounting=part('Faceplate')
    mounting.scale=(.996,1,.997)
    mounting.modifiers[0].width=.0014
    mounting.modifiers[0].segments=4
    assign(mounting,return_m)
    # Outer chamfers are flat, with a short softened arris.
    outline_plate=outline(0,0,204.4,200.6,5.2,1)
    apertures=[outline_plate]
    for x in (-40.8,40.3):
        apertures.append(outline(x,35.1,80.46,116.15,4.16,9))
    for o in studs(p):
        x,z=o.location.x*1000,o.location.z*1000
        if z>93:x=math.copysign(83.45,x)
        r=4.1 if abs(x)>87 else 3.02
        apertures.append(disc(x,z,r,BORE_SIDES))
        o.location=mm(x,6.28,z)
    for o in tuple(p.children):
        if o.name.startswith(PREFIX+'.Socket'):
            x,z=o.location.x*1000,o.location.z*1000
            apertures.append(outline(x,z,21.8,20.46,1.68,5))
            keyhole(k,p,o,rng)
    verts,skin,_=planar(apertures)
    plane(k,'Fascia',p,plate,verts,skin,7.16)
    profile(k,'Rails',p,0,0,206,202.2,6,[
        (1.82,1.92,2,1),(1.74,2.70,1,1),(.37,2.87,0,1),
        (.0,3.34,0,1),(.0,6.12,0,0),(.15,6.62,0,0),
        (.46,7.01,0,0),(.8,7.16,0,1)
    ],[plate,rim,return_m],n=1)
    # Fill the narrow flange behind each bezel, including the small bay
    # above the keyboard. Its inner wall stays in shadow.
    for x in (-40.8,40.3):
        profile(k,'Well',p,x,35.1,80.46,116.15,4.16,[
            (-.04,7.155,1,1),(.105,7.075,0,1),(.16,6.78,0,1),
            (.16,4.51,2,1),(.88,4.31,2,1)
        ],[return_m,rim,material('Shadow')],n=9)


# A wider and lighter set of figures for the EL light guides.
INLAYS={
'0':(67,[(0,50),(0,101,33.5,101),(67,101,67,50),(67,-1,33.5,-1),(0,-1,0,50)],
        [(13,50),(13,10,33.5,10),(54,10,54,50),(54,90,33.5,90),(13,90,13,50)]),
'1':(35,[(0,82),(22,100),(35,100),(35,0),(22,0),(22,85),(0,68)]),
'2':(65,[(0,10),(41,55),(52,67,52,75),(52,90,34,90),(15,90,14,69),
         (1,69),(3,101,34,101),(65,101,65,75),(65,61,51,47),(18,11),(65,11),(65,0),(0,0)]),
'3':(65,[(0,29),(13,29),(14,10,33,10),(52,10,52,30),(52,46,28,46),
         (24,46),(24,57),(29,57),(50,57,50,74),(50,90,33,90),(17,90,15,73),
         (2,73),(4,101,33,101),(63,101,63,74),(63,59,48,52),
         (65,45,65,29),(65,-1,33,-1),(1,-1,0,29)]),
'4':(71,[(0,24),(0,37),(46,100),(58,100),(58,35),(71,35),(71,24),
         (58,24),(58,0),(46,0),(46,24)],[(13,35),(46,35),(46,81)]),
'5':(65,[(0,26),(13,26),(15,10,32,10),(52,10,52,34),(52,56,33,56),
         (21,56,13,45),(2,46),(10,100),(60,100),(60,88),(20,88),(16,60),
         (23,67,35,67),(65,67,65,34),(65,-1,32,-1),(3,-1,0,26)]),
'6':(65,[(63,76),(51,76),(49,90,34,90),(14,90,13,55),(21,66,35,66),
         (65,66,65,33),(65,-1,33,-1),(0,-1,0,44),(0,101,34,101),(60,101,63,76)],
        [(14,32),(14,10,33,10),(52,10,52,33),(52,55,33,55),(14,55,14,32)]),
'7':(66,[(0,100),(66,100),(66,89),(31,38,25,0),(11,0),(20,44,52,88),(0,88)]),
'8':(66,[(0,28),(0,47,16,54),(3,60,3,76),(3,101,33,101),(63,101,63,76),
         (63,60,50,54),(66,47,66,28),(66,-1,33,-1),(0,-1,0,28)],
        [(16,75),(16,59,33,59),(50,59,50,75),(50,90,33,90),(16,90,16,75)],
        [(13,29),(13,10,33,10),(53,10,53,29),(53,48,33,48),(13,48,13,29)]),
'+':(86,[(0,44),(0,56),(37,56),(37,93),(49,93),(49,56),(86,56),
         (86,44),(49,44),(49,7),(37,7),(37,44)]),
'-':(77,[(0,44),(0,56),(77,56),(77,44)]),
}
INLAYS['9']=(65,*[[(65-a,100-b) for a,b in flatten(path)] for path in INLAYS['6'][1:]])

def key_print(name):
    scale=6.50/100 if len(name)==1 else 3.46/100
    glyphs=INLAYS if name in INLAYS else INK
    # 'KEY REL' appears on two lines. The half-step keys stay to the sides.
    lines=name.split(' ')
    for j,word in enumerate(lines):
        x=-.5*(sum(glyphs[c][0] for c in word)+19*(len(word)-1))
        y=-50+(len(lines)*.5-.5-j)*145
        for c in word:
            w,*loops=glyphs[c]
            for path in loops:
                yield [((u+x)*scale*1.035,(t+y)*scale) for u,t in flatten(path)]
            x+=w+19

def cap_shoulder(t):
    # Buffing on the rounded shoulders of the caps. More pronounced on
    # upward-facing edges where the index slides across a second switch.
    tc=t.node('TexCoord')
    n=t.node('SeparateXYZ')
    t.feed(tc.outputs['Normal'],n.inputs[0])
    edge=t.math('ABSOLUTE',t.math('ADD',n.outputs[1],.672),0.)
    curve=t.ramp(edge,1,0,.032,.326)
    up=t.ramp(n.outputs[2],.71,1.23,-.83,.83)
    rough=t.b.inputs['Roughness'].links[0].from_socket
    original=t.b.inputs['Base Color'].links[0].from_socket
    shoulder=t.math('MULTIPLY',t.math('MULTIPLY',curve,up),t.ramp(rough,1.14,.46,.22,.51))
    flat=t.node('VectorMath')
    flat.operation='MULTIPLY'
    t.feed(tc.outputs['Object'],flat.inputs[0])
    flat.inputs[1].default_value=(1.,0.,1.)
    film=t.noise(flat.outputs[0],374,2.2)
    grade=t.ramp(t.node('ObjectInfo').outputs['Random'],.81,1.33)
    scuff=t.math('MULTIPLY',t.ramp(film,.27,1.76,.26,.77),grade)
    gain=t.math('ADD',1.293,t.math('MULTIPLY',t.math('MULTIPLY',shoulder,scuff),2.27))
    t.set('Base Color',t.mult(original,gain))
    t.set('Roughness',t.math('SUBTRACT',rough,t.math('MULTIPLY',shoulder,.073)))

def cap_material(k,used):
    m=k.mat('Polished moulding' if used else 'Moulding','393B39' if used else '363836',.028,.484)
    t=Finish(m)
    coords=t.node('TexCoord')
    coords.object=part('Guidance')
    # Project the grain onto the face so it can't crawl during a stroke.
    flat=t.node('VectorMath')
    flat.operation='MULTIPLY'
    t.feed(coords.outputs['Object'],flat.inputs[0])
    flat.inputs[1].default_value=(1.,0.,1.)
    film=t.noise(flat.outputs[0],779,2.8)
    speck=t.noise(flat.outputs[0],3560,2.4)
    touch,cut,dull=wear(t)
    flecks=t.math('MULTIPLY',t.ramp(speck,.66,1.31),t.ramp(film,.76,1.23))
    substrate=t.mix('323639','545959' if used else '434849',touch)
    piece=t.ramp(t.node('ObjectInfo').outputs['Random'],.864,1.154)
    filled=t.mix(t.mix(substrate,'1F211F',dull),'929793',cut)
    t.set('Base Color',t.mult(filled,t.math('MULTIPLY',flecks,piece)))
    r=t.ramp(film,.38,.57,.18,.85)
    r=t.math('SUBTRACT',r,t.math('MULTIPLY',touch,.206 if used else .132))
    r=t.math('ADD',r,t.math('MULTIPLY',dull,.135))
    t.set('Roughness',r)
    t.set('Coat Weight',t.ramp(touch,.053,.53 if used else .304))
    t.set('Coat Roughness',t.ramp(film,.14,.27))
    t.bump(t.math('SUBTRACT',speck,t.math('MULTIPLY',cut,1.83)),.032,.43)
    cap_shoulder(t)
    return m

def plate_texture(plate):
    t=texture(paint(plate,'A4AAA8',.23),2360,.036,(.33,.578),.091,0)
    touch,cut,dull=wear(t)
    v=t.b.inputs['Base Color'].links[0].from_socket
    r=t.b.inputs['Roughness'].links[0].from_socket
    t.set('Base Color',t.mix(t.mix(v,'565445',dull),'DCDDD2',cut))
    t.set('Metallic',t.ramp(cut,.23,.79))
    grain=t.b.inputs['Normal'].links[0].from_node.inputs['Height'].links[0].from_socket
    t.bump(t.math('SUBTRACT',grain,t.math('MULTIPLY',cut,2.3)),.039,.46)
    t.set('Roughness',t.math('SUBTRACT',r,t.math('MULTIPLY',touch,.23)))

def wiped(t,level):
    touch,cut,dull=wear(t)
    v=t.b.inputs['Base Color'].links[0].from_socket
    r=t.b.inputs['Roughness'].links[0].from_socket
    bloom=t.math('MULTIPLY',touch,level*.185)
    t.set('Base Color',t.mix(t.mix(v,'8D9175',bloom),'ADA992',t.math('MULTIPLY',cut,.65)))
    t.set('Roughness',t.math('ADD',r,t.math('MULTIPLY',touch,.15)))

def close_cap(cap,verts,faces,paths,n):
    """Join the perforated face to the skirt. Turn the walls into the cut,
    giving the inlays real recesses and the glove a continuous strike plane.
    """
    import bmesh
    bm=bmesh.new()
    bm.from_mesh(cap.data)
    bm.verts.ensure_lookup_table()
    end=[bm.verts[i] for i in range(n)]
    floor=bm.faces.new(end[::-1])
    floor.material_index=1
    edge=[bm.verts[i] for i in range(len(bm.verts)-n,len(bm.verts))]
    def index(x,z):
        x,z=Vector((x,z))
        return round(x,4),round(z,4)
    crown={index(q.co.x/MM,q.co.z/MM):q for q in edge}
    top=[]
    for x,z in verts:
        v=crown.get(index(x,z))
        if v is None:
            v=bm.verts.new(mm(x,3.9,z))
            crown[index(x,z)]=v
        top.append(v)
    for tri in faces:
        f=bm.faces.new([top[idx] for idx in tri])
        f.material_index=0
    for border in paths:
        low=[bm.verts.new(mm(x,3.78,z)) for x,z in border]
        high=[crown[index(x,z)] for x,z in border]
        for i in range(len(high)):
            j=(i+1)%len(high)
            wall=bm.faces.new((high[j],high[i],low[i],low[j]))
            wall.material_index=2
    bm.normal_update()
    bm.to_mesh(cap.data)
    bm.free()

def engrave(k,cap,name,body,support,lip,letters):
    # A single black plunger with moulded parting line. Local face at d=3.9,
    # exactly 10.55 mm from the datum at rest, 8.05 mm at bottom of travel.
    w,h,r=20.35,19.01,1.385
    crown=profile(k,'Skirt '+name,cap,0,0,w,h,r,[
        (.34,-3.91,1,1),(.105,-3.21,1,1),(.085,-1.47,2,1),
        (0,-1.30,1,1),(.05,-1.175,0,1),(.10,2.88,0,0),
        (.15,3.20,0,0),(.23,3.445,0,0),(.38,3.646,0,0),
        (.57,3.81,0,0),(.79,3.88,0,0),(1.045,3.90,0,1)
    ],[body,support,lip],n=6)
    replace(cap,crown)
    path=[outline(0,0,w-2.09,h-2.09,r-1.045,6)]+list(key_print(name))
    verts,top,ink=planar(path)
    close_cap(cap,verts,top,path[1:],len(path[0]))
    letter=plane(k,'Inlay '+name,cap,letters,verts,ink,3.78)
    letter['legend']=name
    for ob in tuple(cap.children):
        if ob.type=='FONT':
            font=ob.data
            bpy.data.objects.remove(ob,do_unlink=True)
            if not font.users:bpy.data.curves.remove(font)

def keyboard(k,p):
    buttons=switches(p)
    normal,polished=cap_material(k,False),cap_material(k,True)
    base_m=k.mat('Skirt','1B1D1C',.02,.47)
    lip=k.mat('Cut resin','4E504B',.11,.355)
    letters=bpy.data.materials['DSKY_EMIT_EL']
    guide=Finish(letters)
    coord=guide.node('TexCoord')
    coord.object=part('Guidance')
    flat=guide.node('VectorMath')
    flat.operation='MULTIPLY'
    guide.feed(coord.outputs['Object'],flat.inputs[0])
    flat.inputs[1].default_value=(1.,0.,1.)
    grain=guide.noise(flat.outputs[0],2253,2.9)
    tint=guide.ramp(guide.node('ObjectInfo').outputs['Random'],.91,1.04)
    v=guide.math('MULTIPLY',guide.ramp(grain,.71,1.095,.2,.82),tint)
    contact,scar,dull=wear(guide)
    v=guide.math('MULTIPLY',v,guide.ramp(contact,1.,.81))
    guide.set('Base Color',guide.mix('C3CDC0','A6AE9C',contact))
    guide.set('Emission Color',guide.mult('D4E8D0',v))
    rng=random.Random(SEED+2)
    for cap in buttons:
        key=cap.name.split('.Key.')[1]
        if key not in base.KEYS:
            cap.rotation_euler.y=rng.uniform(-.012,.012)
            cap.location.y+=MM*rng.uniform(-.112,.142)
        engrave(k,cap,key,polished if key in POLISHED else normal,base_m,lip,letters)


# Hardware ----------------------------------------------------------------
def counterbore(k,p,x,z,outer,shaft,mats):
    # Enamel breaks at the chamfer and leaves a thin exposed shoulder.
    count=BORE_SIDES
    vv,ff,ids=[],[],[]
    for j,(rad,d,idx) in enumerate(((outer,7.16,0),(outer-.108,7.113,0),
        (outer-.345,6.87,1),(outer-.39,6.76,2),(outer-.39,5.97,2),(shaft*.77,5.85,2))):
        vv.extend(mm(a,d,b) for a,b in disc(0,0,rad,count))
        if j==5:break
        for i in range(count):
            a=j*count+i
            b=j*count+(i+1)%count
            ff.append((a,b,b+count,a+count))
            ids.append(idx)
    o=k.mesh('Countersink',vv,ff,mats[0],p,smooth=True)
    o.location=mm(x,0,z)
    for m in mats[1:]:o.data.materials.append(m)
    o.data.polygons.foreach_set('material_index',ids)

def slotted(k,p,o,driver,metal,rim,cut,tool,rad,w,stand,angle):
    # Loft the two sides of a turned head separately. The bevels along the
    # screwdriver cut are real mitres, terminating inside the counterbore.
    n=HEAD_ARC_STEPS
    vv,ff,ids=[],[],[]
    for half in (1,-1):
        edges=[]
        levels=((1,6.02),(1,6.86),(.98,7.055),(.927,7.211),(.815,7.339),
                (.652,7.463),(.433,7.563),(.276,7.608),(.18,7.62))
        for j,(s,d) in enumerate(levels):
            start=len(vv)
            rr=s*rad
            a=math.asin((w+.087)/rr)
            for i in range(n+1):
                u=a+(pi-2*a)*i/n
                vv.append(mm(rr*cos(u)*half,d,rr*sin(u)*half))
                if j and i:
                    b=len(vv)-1
                    ff.append((b-n-2,b-n-1,b,b-1))
                    ids.append(1 if j==3 else 0)
            edges.append((start,start+n))
        ff.append(tuple(range(start,start+n+1)))
        ids.append(0)
        inner=[q[0] for q in edges]+[q[1] for q in reversed(edges)]
        corner=[]
        for i in inner:
            a,d,b=vv[i]
            corner.append(len(vv))
            vv.append((a,min(-.006018,d+.000073),half*w*MM))
        for j in range(len(inner)-1):
            ff.append((inner[j+1],inner[j],corner[j],corner[j+1]))
            ids.append(1)
        ff.append(tuple(reversed(corner)))
        ids.append(2)
    head=k.mesh('Slotted',vv,ff,metal,p,smooth=True)
    head.data.materials.append(rim)
    head.data.materials.append(cut)
    for poly,idx in zip(head.data.polygons,ids):
        poly.material_index=idx
        if idx or len(poly.vertices)>4:poly.use_smooth=False
    replace(o,head)
    o.rotation_euler=(0,angle,0)
    o.location.y=-stand*MM
    # Steel bottom of the slot. Its position follows the installed depth.
    driver.location=mm(o.location.x/MM,6.097+stand,o.location.z/MM)
    driver.rotation_euler=(0,angle,0)
    driver.scale=(rad*1.92/((3.4 if rad>3 else 2.4)*1.5),.89,w*2.16/((3.4 if rad>3 else 2.4)*.24))
    assign(driver,tool)

def fasteners(k,p):
    steel=paint(material('Stainless'),'BDBEB6',.69)
    satin=texture(steel,3640,.019,(.19,.46),.116)
    # Arcs from final turning survive along the shoulders of the heads.
    local=satin.node('TexCoord').outputs['Object']
    proj=satin.node('VectorMath')
    proj.operation='MULTIPLY'
    satin.feed(local,proj.inputs[0])
    proj.inputs[1].default_value=(1.,0.,1.)
    length=satin.node('VectorMath')
    length.operation='LENGTH'
    satin.feed(proj.outputs[0],length.inputs[0])
    tracks=satin.math('SINE',satin.math('MULTIPLY',length.outputs['Value'],36540.),0.)
    r=satin.b.inputs['Roughness'].links[0].from_socket
    satin.set('Roughness',satin.math('ADD',r,satin.math('MULTIPLY',tracks,.032)))
    fresh=k.mat('New steel','CCD1CE',.56,.25)
    rim=k.mat('Slot burr','D6D6C9',.65,.22)
    dark=k.mat('Cold rolled edge','656560',.57,.52)
    shadow=k.mat('Slot well','20201F',.34,.51)
    bevel=k.mat('Chamfer','A4A395',.41,.39)
    recess=k.mat('Counterbore','393C39',.43,.45)
    rng=random.Random(SEED+3)
    for i,o in enumerate(studs(p)):
        x,z=o.location.x/MM,o.location.z/MM
        small=abs(x)<87
        r=2.365 if small else 3.366
        w=(.269 if small else .37)*rng.uniform(.903,1.103)
        driver=part('Driver'+o.name.split('Screw')[1])
        counterbore(k,p,x,z,3.02 if small else 4.10,r,[bevel,steel,recess])
        slotted(k,p,o,driver,fresh if i==6 else steel,rim,dark,shadow,
                r,w,rng.uniform(-.08,.096),rng.uniform(-pi/2,pi/2))
        if i in (2,6,7,10):
            # The driver peened over the leading lip, mostly at one end.
            scale=(.15,.104,.076,.18)[(2,6,7,10).index(i)]
            for v in o.data.vertices:
                x,y,z=v.co/MM
                if abs(z)<w+.11 and -y>7.15 and x*z>0:
                    dent=scale*math.exp(-((abs(x)/r-.68)/.188)**2)
                    if x<0:dent*=.5
                    v.co.z+=math.copysign(dent*MM,z)
                    v.co.y+=dent*.61*MM
            o.data.update()


# Tool and glove wear ----------------------------------------------------
# One deterministic XZ atlas for the whole fascia. Packed in the blend. The
# only motion of the switches is along Y, so the wear follows every press.
# Channels are burnish, scratches and dull transfer. No colour is baked in.
def usage_map(p):
    import numpy as np
    size=ATLAS_PX
    a=np.zeros((size,size,4),dtype='f')
    a[:,:,3]=1
    axis=(np.arange(size,dtype='f')+.5)*ATLAS_MM/size-ATLAS_MM/2
    rng=np.random.default_rng(SEED+4)
    rand=rng.uniform
    def field(x,z,r,angle):
        i,j=np.searchsorted(axis,(x-r,x+r))
        m,n=np.searchsorted(axis,(z-r,z+r))
        dx=axis[None,i:j]-x
        dz=axis[m:n,None]-z
        u=dx*cos(angle)+dz*sin(angle)
        v=-dx*sin(angle)+dz*cos(angle)
        return a[m:n,i:j,:],u,v
    def rub(x,z,w,h,angle,power,channel=0,ridges=False):
        patch,u,v=field(x,z,1.42*max(w,h),angle)
        u/=w
        v/=h
        r=np.hypot(u,v)
        grit=rng.random(u.shape,dtype='f')
        r+=.044*np.sin(u*7+2*v)*np.sin(v*8-u)+.036*np.sin(u*21+v*9)+.078*(grit-.5)
        halo=np.clip(1.57-r*1.51,0,1)*(.82+.13*np.sin(u*5+v**2*3)+.11*grit)
        if ridges:
            # Incomplete whorl. A pre-flight thumb drag on the paint, never
            # a loud print or a foreground decal on the indicator glass.
            wave=np.hypot(u*.68+.068*np.sin(2*v-u)+.16,v*1.63+.24)
            wave+=.01*np.sin(6*u)+.02*np.sin(4*v+2*u)-.068*v*u
            ridges=(np.sin(75*wave+np.sin(3*wave+2*u))*.5+.5)**3
            overlap=np.clip(1.75*v+.47+.55*np.sin(u*3+v),0,1)
            halo*=.3+.42*ridges*overlap*(grit-.04)
        patch[:,:,channel]+=power*halo
    def drag(x,z,x1,z1,w,power,channel=1,sag=0,fracture=.16):
        l=math.hypot(x-x1,z-z1)*.5
        patch,u,v=field((x+x1)*.5,(z+z1)*.5,l+abs(sag)+w+.20,math.atan2(z1-z,x1-x))
        u/=l
        t=np.maximum(0,1-u*u)
        jitter=rng.random(t.shape,dtype='f')
        edge=(v-sag*t)/w+.046*np.sin(19*u)+.07*np.cos(4*u)+.103*(jitter-.5)
        hit=np.clip(np.sqrt(t)*1.22-np.abs(edge),0,1)
        hit*=np.clip(1.04-fracture*jitter+.12*np.sin(14*u),0,1)
        patch[:,:,channel]+=power*hit

    for cap in switches(p):
        name=cap.name.split('.Key.')[1]
        x,z=cap.location.x/MM,cap.location.z/MM
        hot=name in POLISHED
        strength=1.05 if hot else (.736 if name in ('5','9','0','PRO','6') else rand(.12,.44))
        dx,dz=rand(-1.2,1.2),rand(-1.3,1.1)
        rub(x+dx,z+dz,rand(6.1,8.6),rand(6.5,8.2),rand(-1.,1.),strength)
        # Diffuse thumb witness and drag toward the free edge.
        if hot:
            rub(x+dx-2.1,z+dz-.4,4.8,4.6,rand(-.7,.5),.46)
            for _ in range(SLIP_COUNTS):
                hx,hz=x+rand(-7,6),z+rand(-6,6)
                drag(hx,hz,hx+rand(.15,1.78),hz+rand(-.55,.23),rand(.045,.13),rand(.076,.36),1,.026,.52)
        # Local grime in the recessed corners of each well.
        side=rng.choice([-1,1])
        rub(x+side*10.22,z-9.50,rand(1.08,2.06),rand(.9,1.72),.47,rand(.26,.66),2)
    x,_,z=(v/MM for v in base.KEYS['VERB'])
    drag(x-6.1,z-2.71,x+2.86,z-6.4,.66,.95,2,-1.32,.41)
    drag(x-5.8,z-3.22,x+.53,z-6.44,.19,.52,2,-.93,.49)
    # Two shallow tool scars across the moulding, away from the inlays.
    drag(63.49,-48.76,69.19,-49.48,.134,.86,1,-.071,.42)
    drag(63.75,-48.62,68.74,-49.36,.111,.49,2,-.055,.32)
    drag(25.62,-31.05,28.32,-33.57,.108,.81,1,.096,.38)
    # Partial fingerprint on paint beside ENTR.
    rub(86.07,-38.51,6.89,8.18,-.42,.57,2,True)
    rub(85.63,-39.22,7.7,9.99,-.62,.54)
    # A narrow flake at the outside corner of the ENTR opening. Expose
    # the satin aluminium through both primer and enamel in the chip.
    drag(80.33,-53.81,79.11,-56.14,.305,1.26,2,.36,.39)
    drag(80.16,-54.25,79.48,-55.93,.177,1.36,1,.219,.44)
    drag(80.28,-54.90,80.08,-55.37,.171,.98,1,.056,.22)
    drag(80.57,-54.10,80.48,-54.48,.099,.67,2,.015,.41)
    # A few quiet rubs where a cap corner runs by its guide. Draw in
    # panel coordinates, well away from the moving inlays and their wells.
    for x,z,dx,dz in ((-77.68,-40.46,.15,2.01),(60.05,-37.24,1.04,.15),
                     (31.69,-36.57,.04,1.21),(-59.48,-67.20,-.06,1.57)):
        drag(x,z,x+dx,z+dz,.174,.41,1,.062,.63)
    # Tool witnesses on two different sides of the display retainer.
    drag(2.33,33.04,2.42,35.56,.215,.82,2,.14,.48)
    drag(2.24,33.61,2.37,35.03,.172,.93,1,.148,.42)
    drag(1.54,33.98,1.84,35.27,.096,.82,1,.06,.4)
    drag(62.06,-20.72,63.94,-20.21,.225,.92,2,.093,.34)
    drag(62.48,-20.67,63.88,-20.25,.174,.96,1,.098,.45)
    # Short mottled traces at two corners of the elastomer. Packing
    # leaves a darker line here than on the clean straight reveals.
    for x,z,x1,z1 in ((1.87,-19.85,2.16,-15.13),(-78.78,-12.53,-78.87,-18.87),
                      (-78.41,-20.19,-72.75,-20.53),(4.14,-20.98,7.92,-21.1)):
        drag(x,z,x1,z1,.86,.36,2,.23,.65)
    # Glazing: hairlines near retaining rings and scattered wipe streaks.
    for x,z in [(6.43,25.48),(70.51,4.39),(9.2,67.3),(66.32,81.27),(-15.4,48.1),(-64.72,16.55)]:
        for i in range(rng.integers(1,5)):
            sx,sz=x+rand(-1,1),z+rand(-.54,.54)
            drag(sx,sz,sx+rand(1.5,4.0),sz+rand(.3,1.06),rand(.052,.115),rand(.13,.38),1,.027,.51)
    for i in range(WIPE_STREAKS):
        x=rand(8,46)
        z=.54*x+rand(-4,9)
        dx=rand(5,25)
        drag(x,z,x+dx,z+.53*dx,rand(.17,1.27),rand(.02,.082),0,rand(.18,.39))
    # Hairline traces where the worn wipe turned at a rim.
    for x,z in ((5.53,-16.23),(73.88,74.09),(74.50,74.86),(7.88,12.02),
                (72.91,6.43),(29.03,-17.65),(12.06,69.37),(-9.15,-12.41)):
        rub(x,z,.143,.103,rand(-pi,pi),rand(.25,.53),1)
    # Scuffs and screwdriver slips concentrate near the captive fixings.
    for i,s in enumerate(studs(p)):
        x,z=s.location.x/MM,s.location.z/MM
        rub(x,z,5.95,5.39,rand(-pi,pi),rand(.36,.78),2)
        if i in (1,2,5,9):
            sign=math.copysign(1,x)
            drag(x-3.1*sign,z-1.73,x-6.38*sign,z-2.21,.17,.82,1,.24,.32)
    # The fitted rectifiers were handled only a few times. A series
    # of short nicks along the machined recess, not a large area of rot.
    def flake(x,z,ang,length,width):
        u,v=math.cos(ang),math.sin(ang)
        for j in range(4):
            t=rand(-.47,.47)*length
            off=rand(-.7,.7)*width
            q,r=x+u*t-off*v,z+v*t+u*off
            rw,rh=rand(.17,.41)*length,width*rand(.57,1.08)
            rub(q,r,rw*1.19,rh*1.57,ang,.78,2)
            rub(q+v*.07,r-u*.07,rw,rh,ang,rand(.7,1.28),1)
    for o in studs(p):
        x,z=o.location.x/MM,o.location.z/MM
        # The top pair were moved out for the stepped retainer.
        if z>91:x,z=math.copysign(83.45,x),94.
        radius=4.1 if abs(x)>87 else 3.02
        patch,u,v=field(x,z,radius+2.6,0)
        ring=np.hypot(u,v)-radius
        wav=.11*np.sin(9*u+v)*np.sin(4*v)+.09*(rng.random(u.shape)-.5)
        ring+=wav
        layer=np.exp(-np.abs(ring)*1.73)
        patch[:,:,2]+=layer*(.54+.23*np.sin(u*1.23+v)+.43*wav)
        patch[:,:,0]+=np.exp(-((ring-.56)/.91)**2)*.46
        ang=rand(0,tau)
        flake(x+(radius+.17)*cos(ang),z+(radius+.17)*sin(ang),ang+pi/2,
              rand(.65,1.92),rand(.1,.31))
    for x,z,ang,length,w in ((2.3,34.71,1.29,1.82,.279),(1.45,32.9,1.45,.62,.127),
            (63.06,-20.72,.32,1.54,.29),(60.79,-20.46,.21,.81,.16),
            (77.78,85.89,1.48,1.46,.183),(78.91,84.65,1.46,.56,.092),
            (78.93,15.48,1.33,1.11,.177),(36.72,91.42,-.1,.97,.13),
            (-2.72,84.25,1.33,.98,.22),(-33.41,90.78,-.25,1.24,.17),
            (-70.11,-21.61,.32,2.13,.21),(-79.35,71.55,1.2,1.4,.26),
            (80.,-55.,1.3,1.14,.3)):
        flake(x,z,ang,length,w)
    for x in (-40.8,40.3):
        for i in (-1,1):
            for j in (-1,1):
                rub(x+i*37.37,35.1+j*55,rand(2.2,4.8),rand(2.5,4.9),
                    rand(-1,1),rand(.28,.655),2)
    # Polished lips and traces of chalky transfer where the rubber
    # glove brushed an exposed key on the way to its neighbour.
    for name in ('VERB','ENTR','PRO','0','5','9','6','NOUN'):
        o=part('Key.'+name)
        x,z=o.location.x/MM,o.location.z/MM
        drag(x-7.4,z+8.82,x+5.81,z+8.95,.363,rand(.27,.56),1,.13,.58)
        rub(x+rand(-3,4),z+8.88,rand(1.8,4.1),rand(.31,.63),-.11,.415,1)
    # Residue gathers against one or two corners of each aperture. The
    # lower blanks also show two tiny scars from handling during fit.
    for col,x in enumerate((-58.6,-23)):
        for i in range(7):
            z=80.6-15.2*i
            side=rng.choice([-1,1])
            rub(x+side*15.83,z-5.96,rand(1.45,4.1),rand(.65,1.8),.26*side,rand(.22,.49),2)
            drag(x-15.4,z-6.04,x+15.25,z-6.15,rand(.36,.68),rand(.24,.58),2,.087,.62)
            if i%3==col:
                drag(x+15.93,z-5.62,x+16.01,z+2.78,.462,.45,2,.09,.53)
    drag(-72.1,2.34,-64.3,3.71,.142,.96,1,.18,.55)
    drag(-71.8,2.55,-65.3,3.65,.195,.5,2,.18,.61)
    drag(-56.1,-13.25,-50.4,-11.1,.16,.86,1,.18,.49)
    drag(-35.8,47.2,-30.8,47.63,.099,.79,1,-.08,.42)
    # A technician wiped the centre clean. Traces of skin oil remain
    # outside the main readout, particularly where the cloth turned.
    for x,z,w,h,ang,depth in (
            (10.5,80,7.8,8.2,.42,.55),(15,85,6.2,8.4,.34,.48),
            (38,71,8.4,6.7,-.46,.338),(69,48,7.2,8.9,.64,.114),
            (11,17,7.1,9.1,-.7,.36),(65,-13,7.4,8.2,-.9,.237),
            (37,-15,6.5,7.9,.64,.125)):
        rub(x,z,w,h,ang,depth,0,True)
    for x,z,x1,z1 in ((6,12,71,49),(5,64,48,86),(31,-16,74,5),(8,24,60,54)):
        for j in range(13):
            off=rand(-2,2)
            drag(x,z+off,x1,z1+off+rand(-.54,.53),rand(.08,.62),rand(.013,.043),
                 0,rand(.65,1.14),.64)
    for x,z,x1,z1 in ((7,72,21,76),(14,84,19,85.7),(59,41.8,74,43.4),
                      (5.4,18.2,29.6,27.4),(63,-17,69,-13.3),
                      (46,7,63,14.8),(7,51,15,54.5)):
        drag(x,z,x1,z1,rand(.054,.094),rand(.21,.45),1,rand(.015,.28),.63)
    for i in range(206):
        x=rand(5.25,75.3)
        z=rand(-17.9,88.1)
        if i<86:z=-17.9+rand(0.,1.)**2*14
        elif i<140:x=rng.choice((5.25,75.3))+rand(-1.6,1.6)
        elif i<174:z=88.1-rand(0.,1.)**2*5
        r=rand(.060,.184)
        rub(x,z,r,r*rand(.61,1.86),rand(-pi,pi),rand(.18,.83),2)
    # Fine strands stay trapped on the undercut of the elastomer.
    for x,z in ((5.21,31.4),(73.7,-14.7),(74.4,86.1),(52,-17.1),
                (8.9,-14.3),(12.4,87.6),(59.2,-15.6),(43.5,83.5)):
        ang=rand(-pi,pi)
        for j in range(rng.integers(3,9)):
            ang+=rand(-.5,.44)
            length=rand(.19,.55)
            u,v=x+cos(ang)*length,z+sin(ang)*length
            drag(x,z,u,v,.074,rand(.21,.53),2,.024,.3)
            x,z=u,v
    # The conductor grid is embedded in the lacquer. 3-4 texels per
    # line pair, using the packed map's mip filtering for distance.
    ix,jx=np.searchsorted(axis,(4.6,76.))
    iz,jz=np.searchsorted(axis,(-18.4,88.75))
    v=axis[iz:jz,None]
    u=axis[None,ix:jx]
    pitch=tau/.234
    wire=(.5+.5*np.sin((v+.11*u)*pitch))**2+(.5+.5*np.cos((u-.11*v)*pitch))**2
    a[iz:jz,ix:jx,0]+=wire*.021
    # No external image files. Generate linear, quantize only on packing.
    im=bpy.data.images.new('DSKY_Touch',width=size,height=size,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(np.clip(a,0.,1.,out=a).ravel())
    im.update()
    im.pack()

def wear(t):
    channels=t.t.nodes.get('DSKY_Wear')
    if channels is not None:
        return tuple(channels.outputs[:3])
    atlas=t.node('TexImage')
    atlas.image=bpy.data.images['DSKY_Touch']
    tc=t.node('TexCoord')
    tc.object=part('Guidance')
    xyz=t.node('SeparateXYZ')
    t.feed(tc.outputs['Object'],xyz.inputs[0])
    xy=t.node('CombineXYZ')
    r=ATLAS_MM*.0005
    t.feed(t.ramp(xyz.outputs[0],0,1,-r,r),xy.inputs[0])
    t.feed(t.ramp(xyz.outputs[2],0,1,-r,r),xy.inputs[1])
    t.feed(xy.outputs[0],atlas.inputs['Vector'])
    ch=t.node('SeparateColor')
    ch.name='DSKY_Wear'
    t.feed(atlas.outputs['Color'],ch.inputs[0])
    return tuple(ch.outputs[:3])


def dress(k,root):
    usage_map(root)
    bezels(k,root)
    annunciators(k,root)
    filter_glass(k,root)
    ground_edges(k,root)
    fascia(k,root)
    keyboard(k,root)
    fasteners(k,root)


def build():
    with base.collection('DSKY'):
        root=shared.dsky(PREFIX,base.DSKY_POS,base.DSKY_ROT,
                         alarm=False,verb='16',noun='68',rows=BLANK)
        k=shared._Kit('DSKY_Detail')
        assert len(switches(root))==KEY_COUNT
        assert len(studs(root))==SCREW_COUNT
        assert sum('tile' in o for o in root.children)==TILE_COUNT
        program(root)
        travel()
        dress(k,root)
        base.clock(root,*root.children_recursive)
