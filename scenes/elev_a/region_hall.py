"""Loading house. All dimensions in metres ENU. The throat is open at every level.
The layout and population tables are together below. Entry point build() groups
the work by trade. A Batch is static world geometry with shared fittings and a
small material table, except for the local rotor. S2 faces northwest. Critical
zones are the southwest floor, underside of slide D and the fan at the lintel.
Motion is baked on the local mechanisms and wet surfaces. The roof has two glazed runs and one clear opening.
"""
import math, random
from math import cos, sin, pi, tau
import bpy
from mathutils import Vector as V, Matrix, Euler
import base, shared, craft, sim, assets

SEED = 120306
X,Y = (w/2 for w in base.HALL_SIZE[:2])
DX,DY = (w/2 for w in base.THROAT)
Z,TOP = base.DECK_Z, base.ROOF_Z
BAY,HEAD = base.BAY_W/2, Z+base.BAY_H
Y0,BW = base.BRASS_Y,base.BRASS_W
TRUSSES = (-22,-13,-6.45,6.45,13,22)
LEVELS = (11.2,16.4,21.6)
STAGES = ((22.12,7.35,3.6),(25.1,6.3,5.6),(28.36,8.55,4.7),(31.21,5.86,5.26))
SIDE = (-1,1)
FAN_BLADES, FAN_RATE = 5,.108
# Service galleries. Stair tuples give start and end height, start and end X, centre Y.
STAIRS=((Z,8.6,-18.1,-22.2,17.32),(8.6,11.2,-22.2,-18.1,18.79),
        (11.2,16.4,-15.85,-23.82,18.92),(16.4,21.6,13.5,21.42,18.77))
RACKS=((-25.8,-7.9,21,10.27),(-25.8,13.19,21.6,15.48),(-16.3,27.9,21,20.63))
LEADS=((-20.1,-14.56,10.27,20.72),(-6.32,.42,15.52,21.34),
       (1.25,6.43,15.5,21.43),(1.26,5.96,15.47,21.4))
TRACKS=((-7.65,.011, .25),(-5.43,.011,.245),(-2.47,.025,.32),(-.68,.025,.31),(3.03,.015,.39))
DRAINS=((-12.22,-4.26),(-12.22,4.26))
LASHES=((-11.76,-7.61),(-11.72,-2.24),(-9.32,-4.71),(-4.39,-6.4),
        (1.9,-6.47),(6.83,-5.54),(-11.69,2.34),(-9.42,4.77))
SCARS=((-13.7,-5.85,3.9,-.186),(-8.32,-7.58,2.25,.164),(-3.63,-5.35,1.58,-.45),
       (2.53,-5.29,1.51,.062))
RUBS=((-18.64,1.24),(-12.72,.91),(6.42,1.08))
WEIRS=((-18.61,-3.15,2.62,1.11),(-7.82,-5.99,1.82,.54))
STAMP_X=-14.61

FANCARD=(-26.66,14.04,22.39)
WARM_AIM=(-29.,7.34,22.9)
WEATHER_RUNS=((-18.43,2.3),(-4.62,4.3),(2.64,2.82),(9.39,3.52),(10.95,2.76),(16.13,4.39))

FACADE_DOOR=-17.3
INTAKES=((-25.37,3.87),(-7.26,7.42),(14.63,5.19),(20.72,4.92))
FIRE_X=(-24.83,-13.75,-12.98,6.87,7.23,22.95)
WALK_BREAKS=(((-17.87,-16.7),(-15.7,-14.49)),((-25.18,-23.94),(12.09,13.35)),
             ((16.34,18.10),(21.57,22.88)))

# The two paired inspection banks enclose one area each.
# RGB approximations of shared.LAMP_K at inspection and deck temperatures.
FLOOD_W,WALK_W=1800.,350.
FLOOD_RGB,WALK_RGB=(1,.69,.475),(1,.493,.205)
OLD_LAMPS=((-27.4,12.76,9.49),(-10.5,20.43,15.51),(-21.86,20.4,10.36),
         (-17.51,20.42,15.66),(8.72,20.48,15.5),(19.75,20.38,20.86),
         (FACADE_DOOR,-Y+.263,9.29),(-26.4,18.4,15.56),FANCARD,
         (-26.33,14.1,15.58),(-13.62,20.48,10.38),(1.71,20.46,15.58))
N_STAIRS,N_BRACKETS,N_LINES,N_RACKS,N_LEADS=len(STAIRS),4*(len(STAGES)-1),len(FIRE_X),len(RACKS),len(LEADS)
N_OLDS,N_INSPECT,N_LASH,N_SCARS,N_TRACK=len(OLD_LAMPS),2*len(base.HALL_FLOODS),len(LASHES),len(SCARS),len(TRACKS)
M={}
C=None

def link(data):
    ob=bpy.data.objects.new(data.name,data)
    C.objects.link(ob)
    return ob

class Batch(shared._Fittings):
    def __init__(self,name):
        super().__init__(None)
        self.name='HALL_'+name
    def box(self,m,p,d,rot=None):
        if rot is None:
            x,y,z=p
            a,b,c=[i/2 for i in d]
            self.add(m,[(x+i*a,y+j*b,z+k*c) for i,j,k in shared._SIGNS],shared._BOX_FACES)
        else:
            R=rot if isinstance(rot,Matrix) else Euler(rot).to_matrix()
            v=V(p)
            a,b,c=[i/2 for i in d]
            self.add(m,[tuple(v+R@V((i*a,j*b,k*c))) for i,j,k in shared._SIGNS],shared._BOX_FACES)
    def beam(self,m,a,b,w,h=None):
        a,b=V(a),V(b)
        t=b-a
        self.box(m,(a+b)/2,(w,h or w,t.length),t.to_track_quat('Z','Y').to_matrix())
    def flush(self,bev=0):
        vs,fs,ms,sm=[],[],[],[]
        me=bpy.data.meshes.new(self.name)
        for i,(mat,(v,f,s)) in enumerate(self.groups.items()):
            me.materials.append(M[mat])
            j=len(vs)
            vs.extend(v)
            fs.extend(tuple(k+j for k in face) for face in f)
            ms.extend([i]*len(f))
            sm.extend(s)
        me.from_pydata(vs,[],fs)
        me.polygons.foreach_set('material_index',ms)
        me.polygons.foreach_set('use_smooth',sm)
        ob=link(me)
        if bev:
            mod=ob.modifiers.new('HALL_Rolled edge','BEVEL')
            mod.width=bev
            mod.segments=1
            mod.harden_normals=True
            mod.use_clamp_overlap=False
        return ob

def mat(name,color,metal,rough,emit=0):
    m=bpy.data.materials.new('HALL_'+name)
    m.use_nodes=True
    M[name]=m
    m.diffuse_color=shared.linear(color)
    p=craft.principled(m)
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    if emit:
        p.inputs['Emission Color'].default_value=m.diffuse_color
        p.inputs['Emission Strength'].default_value=emit
        m.cycles.emission_sampling='NONE'
    return m

def surfaces():
    for k,c,metal,rough in (
        ('zinc','#95a3a8',.59,.41),('fresh','#bac3c1',.65,.35),('panel','#848e94',.6,.43),
        ('stringer','#586674',.47,.39),('steel','#707b81',.42,.42),('web','#919896',.33,.4),
        ('soot','#303a43',.39,.51),('jet',shared.INK,.16,.49),('lip',shared.SATIN_ALLOY,.82,.31),
        ('mark','#c6c3af',.15,.45),('prime','#753c30',.23,.54),('pipe','#79463c',.19,.534),
        ('grip','#ad8041',.2,.43),('iron','#464f57',.57,.48),('stain','#4c3f35',.22,.62)):
        m=mat(k,c,metal,rough)
        craft.vary(m,hue=.013,value=.19,rough=.16,scale=1.25,seed=SEED%23+len(M))
        if k in ('zinc','panel','steel','web','grip'):
            craft.grime(m,amount=.72,height=10,seed=len(M))
    craft.grime(craft.vary(mat('liner','#56616b',.47,.49),.014,.21,.14,1.4),amount=.89,height=11)
    for k,c,p in [('EMIT_Inspection','#ffd9b6',5.6),('EMIT_Old','#ffb87a',4.25),('EMIT_Amber','#ffaf69',3.1)]:
        mat(k,c,.02,.25,p)
    for k,t in enumerate((.32,.24,.38,.15)):
        m=mat('pane'+str(k),'#495765',.25,.26)
        nt=m.node_tree
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=t
        tr=nt.nodes.new('ShaderNodeBsdfTransparent')
        tr.inputs[0].default_value=(.68,.82,.9,1)
        nt.links.new(craft.principled(m).outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])
    # Rolled sheet from several different refits of the weather wall.
    for i,c in enumerate(('#606c73','#485561','#6b7374','#544949','#48515a','#80898a','#575f61')):
        m=craft.vary(mat('press'+str(i),c,.43 if i!=3 else .3,.39+i*.018),.017,.26,.17,1.22,i+2)
        salt_pan(m)
    salt_pan(M['liner'])
    craft.vary(mat('return','#974133',.23,.46),.012,.23,.17,1.25,26)
    craft.vary(mat('rust','#823f24',.16,.68),.021,.4,.13,4,2)
    craft.vary(mat('chalk','#b19f81',.22,.51),.014,.27,.14,3,4)
    before=set(bpy.data.images)
    M['deck']=assets.pbr('HALL_Deck','blue_metal_plate',scale_m=8.75,mapping='object',relief_mm=2.2,
        variation=.23,per_object=False,saturation=.48,value=1.58,rough_scale=.92,metallic=.38,seed=32)
    craft.wet(M['deck'],puddles=.283,scale=.78,seed=2)
    M['brass']=assets.pbr('HALL_Latitude','acg_metal007',scale_m=1.22,mapping='object',relief_mm=.55,
        variation=.39,saturation=1.27,value=1.79,metallic=.69,rough_scale=.51,rough_add=.206,seed=34)
    for im in set(bpy.data.images)-before: im.name='HALL_'+im.name

def halves(b,m,z,depth):
    for s in SIDE:
        b.box(m,((X+DX)/2*s,0,z),(X-DX,2*Y,depth))
        b.box(m,(0,(Y+DY)/2*s,z),(2*DX,Y-DY,depth))

def slabs():
    floor=Batch('Load deck')
    halves(floor,'deck',Z-.3,.6)
    floor.flush(.006)
    roof=Batch('Roof')
    daylight_material()
    roof_lights(roof)
    for s in SIDE:
        for i in range(1,37):
            x=s*.8*i
            if abs(x)<DX:
                for t in SIDE:
                    roof.box('steel',(x,t*(Y+DY)/2,TOP-.05),(.064,Y-DY,.10))
            else: roof.box('steel',(x,0,TOP-.05),(.064,2*Y,.10))
        for z in (TOP-.45,Z-.095):
            roof.box('iron',(s*(DX+.1),0,z),(.2,2*DY+.4,.19))
            roof.box('steel',(0,s*(DY+.1),z),(2*DX,.2,.19))
    roof.flush()

def wall(axis,s):
    """axis=0 on north/south, 1 on west/east. u is a horizontal station."""
    L,R=(X,Y) if not axis else (Y-.18,X)
    if axis==0 and s<0:R-=.44
    def pos(u,d,z):return (u,s*(R-d),z) if not axis else (s*(R-d),u,z)
    def dim(w,d,h):return (w,d,h) if not axis else (d,w,h)
    b=Batch(('N' if s==1 else 'S') if not axis else ('E' if s==1 else 'W'))
    def bar(m,u,z,w,h,d=.24,t=.15):
        b.box(m,pos(u,d,z),dim(w,t,h))
    def sheet(lo,hi,bot,top):
        if hi-lo<.01 or top<=bot:return
        n=max(1,round((hi-lo)/.32))
        pitch=(hi-lo)/n
        for i in range(n):
            u=lo+i*pitch
            prof=((0,.119),(.52,.119),(.655,.035),(.865,.035),(1,.119))
            v=[pos(u+k*pitch,d,z) for z in (bot,top) for k,d in prof]
            code='panel' if (i//9+axis+int(lo))%5==0 else 'zinc'
            if axis==0 and s==1 and bot==Z:
                code='liner' if -19<u<22 else 'panel'
            if not axis and s==1 and bot==Z and -21<u<-19.15:code='fresh'
            if axis and s==-1 and bot==Z and 13.4<u<14.92:code='fresh'
            # The lower shelves are rolled in three-rib widths. Keep a common
            # edge on adjacent presses even where a strop has buckled the pan.
            if not axis and s==1 and bot==Z and -18.99<u<22:
                idx=i//3
                refit={28:3,29:5,34:2,37:3,41:5,44:1,46:2,49:1,51:2,52:5}
                code='press'+str(refit.get(idx,(0,6,0,4,1,0,6,1,0)[idx%9]))
                dent={84:8.7,85:8.62,88:12.3,89:12.24,103:11.42,105:11.63,
                      117:17.3,118:17.4,130:19.1,146:12.26}.get(i)
                if dent:
                    v=[]
                    heights=[bot]+[dent+t for t in (-.83,-.44,-.24,-.091,-.043,.052,.22,.58,.77)]+[top]
                    for h in heights:
                        for j,(k,d) in enumerate(prof):
                            ds=h-dent+.138*(k-.5)
                            q=sin(pi*k)*(.057*math.exp(-(ds/.132)**2)-.025*math.exp(-((ds-.24)/.21)**2))
                            v.append(pos(u+k*pitch+q*.41,d+.89*q,h))
            if not axis and s<0 and bot==10.74:
                code='panel' if i//5 in (3,8,13,14,24,29,33) else 'zinc'
                if i//5 in (6,22,32):code='fresh'
                if i//5 in (7,30):code='steel'
            b.add(code,v,[(j,j+1,6+j,5+j) for j in range(len(v)-5) if j%5<4])
        for z in ((bot+.072,) if top-bot<.19 else (bot+.07,top-.07)):
            bar('stringer',(lo+hi)/2,z,hi-lo,.14,.115,.218)
    gl,gh=26.36,28.3
    if axis and s==-1:
        fx,fy,fz=base.FAN
        r=2.09
        for t in SIDE: sheet(-L,-BAY,Z,gl) if t<0 else sheet(BAY,L,Z,gl)
        sheet(-BAY,fy-r,HEAD,gl)
        sheet(fy+r,BAY,HEAD,gl)
        sheet(fy-r,fy+r,HEAD,fz-r)
        sheet(fy-r,fy+r,fz+r,gl)
    elif axis==0 and s<0:
        sheet(-L,L,10.74,gl)
    else:
        sheet(-L,L,Z,gl)
    sheet(-L,L,gh,TOP-.11)
    w=L-1.8
    for t in SIDE:
        sheet(-L,-w,gl,gh) if t<0 else sheet(w,L,gl,gh)
        bar('iron',t*(L-.12),20,.24,28,.22,.4)
    n=round(2*w/1.76)
    for i in range(n):
        u=-w+(i+.5)*(2*w)/n
        pane={(0,1,6):1,(0,1,23):2,(1,-1,7):3}.get((axis,s,i),0)
        if not axis and s>0:
            pane={12:3,13:1,15:2,16:1,18:1,20:3,22:1,24:2,25:3,26:1}.get(i,pane)
            sash=gl+.60
            # Upper awnings, two left ajar at different ratchet settings.
            angle=math.radians({13:15,21:11}.get(i,0))
            drop=gh-(gh-sash)*cos(angle)
            toe=.138+(gh-sash)*sin(angle)
            corners=[pos(u+t*w/n,d,h) for t,d,h in ((-1,toe,drop),(1,toe,drop),(1,.138,gh),(-1,.138,gh))]
            b.add('pane'+str(pane),corners,[(0,1,2,3)])
            b.add('pane'+str(1 if i%4!=0 else 3),[pos(u+a*w/n,.138,z) for a,z in [(-1,gl),(1,gl),(1,sash),(-1,sash)]],[(0,1,2,3)])
            if 9<=i<=28:
                bar('stringer',u,sash-.066,2*w/n,.048,.241,.079)
                bar('steel',u,drop+.041,2*w/n,.082,toe+.052,.089)
                for t in SIDE:
                    px=u+t*(w/n-.068)
                    b.beam('stringer',pos(px,toe+.04,drop),pos(px,.18,gh),.05,.079)
                    if angle:
                        b.beam('iron',pos(px,.21,sash-.11),pos(px,toe+.07,drop+.16),.036)
                if i%3!=1:
                    bar('iron',u-.1,drop+.122,.31,.074,toe+.08,.063)
                    bar('galv',u-.09,drop+.086,.161,.036,toe+.14,.073)
        else:
            b.add('pane'+str(pane),[pos(u+a*w/n,.138,z) for a,z in [(-1,gl),(1,gl),(1,gh),(-1,gh)]],[(0,1,2,3)])
        bar('iron',u-w/n,(gl+gh)/2,.092,gh-gl,.16,.27)
    bar('steel',0,gl+.6,w*2,.052,.139,.12)
    for z in (gl,gh):bar('iron',0,z,L*2,.21,.20,.38)
    for z in (Z+.37,10.3,14.6,18.86,22.1,25.63,29.4,33):
        if not axis and s<0 and z<10.74:continue
        if axis and s<0 and z<25.63:
            for t in SIDE:bar('iron',(L+BAY)*.5*t,z,L-BAY,.24,.216,.2)
        else:bar('stringer',0,z,2*L,.21,.215,.20)
    b.flush()
    f=Batch('Wall frames')
    for u in (TRUSSES if axis==0 else (-21.4,-12.36,12.36,21.4)):
        for d in (.37,.99):
            f.box('stringer',pos(u,d,19.9),dim(.78,.082,27.8))
        f.box('steel',pos(u,.68,19.9),dim(.13,.57,27.8))
        f.box('soot',pos(u,.73,Z+.32),dim(1.04,1.13,.64))
        for z in (10.44,18.9,26.34,32.6):
            f.box('iron',pos(u,.69,z),dim(.67,.72,.11))
    f.flush(.012)

def shutter():
    b=Batch('Cargo gate')
    for s in SIDE:
        for x in (-X+.23,-X+.62,-X+1.25):
            b.box('iron',(x,s*(BAY+.21),Z+base.BAY_H/2),(.138,.42,base.BAY_H))
        b.box('soot',(-X+.75,s*(BAY+.29),Z+base.BAY_H/2),(1.16,.22,base.BAY_H))
        b.box('lip',(-X+.88,s*(BAY+.081),Z+base.BAY_H/2),(.084,.12,base.BAY_H))
        b.box('iron',(-X+1.32,s*(BAY+.22),Z+1.3),(.22,.39,2.6))
    b.box('iron',(-X+.69,0,HEAD+.1),(1.36,2*BAY+.6,.19))

    b.flush(.009)

def extractor():
    x,y,z=base.FAN
    cage=Batch('West exhaust')
    r=2.09
    for s in SIDE:
        cage.box('iron',(x-.28,y+s*(r+.105),z),(.96,.21,2*r+.207))
        cage.box('steel',(x-.25,y,z+s*(r+.066)),(.92,2*r,.125))
    n=80
    for i in range(n):
        a,b=tau*i/n,tau*(i+1)/n
        def point(t,k,d):return (x+d,y+k*cos(t),z+k*sin(t))
        def corner(t):return point(t,r/max(abs(cos(t)),abs(sin(t))),.22)
        cage.add('iron',[point(a,1.98,.22),point(b,1.98,.22),corner(b),corner(a),
                     point(a,1.98,-.77),point(b,1.98,-.77)],[(0,1,2,3),(0,4,5,1)])
    for i in range(-4,5):
        cage.box('stringer',(x-.79,y,z+.452*i),(.30,4.16,.043),(-.16,0,0))
    for t in range(3):
        a=t*tau/3+.14
        cage.beam('soot',(x+.26,y,z),(x+.26,y+2.05*cos(a),z+2.05*sin(a)),.067)
    cage.rod('jet',(x-.39,y,z),(x+.41,y,z),.328,24)
    cage.rod('steel',(x+.4,y,z),(x+.49,y,z),.27,24)
    cage.flush()
    wheel=Batch('Extractor rotor')
    exhaust_blades(wheel)
    rolled_cover()
    o=wheel.flush()
    o.location=base.FAN
    craft.drift(o,'rotation_euler',0,FAN_RATE)
    o.animation_data.action.name='HALL_Extract constant rpm'

def area(name,loc,target,power,size,warm=False):
    d=bpy.data.lights.new('HALL_LAMP_'+name,'AREA')
    d.shape='RECTANGLE'
    d.size,d.size_y=size
    d.energy=power
    d.color=WALK_RGB if warm else FLOOD_RGB
    d.spread=math.radians(116 if warm else 144)
    ob=link(d)
    ob.location=loc
    ob.rotation_euler=(V(target)-V(loc)).to_track_quat('-Z','Y').to_euler()
    return ob

def lights():
    b=Batch('Inspection banks')
    for i,pt in enumerate(base.HALL_FLOODS):
        ob=area('Inspect_'+('East' if i else 'West'),pt,base.HALL_AIM,FLOOD_W,(2.62,1.13))
        R=ob.rotation_euler.to_matrix()
        def p(a,b,c):return V(pt)+R@V((a,b,c))
        for s in SIDE:
            b.box('iron',p(1.35*s,0,.22),(.07,1.27,.416),R)
            b.box('iron',p(0,.599*s,.226),(2.69,.084,.429),R)
            b.box('soot',p(s*.69,0,.464),(1.34,1.23,.4),R)
            b.box('lip',p(s*.69,0,.281),(1.27,1.16,.09),R)
            for j in range(4):
                b.box('EMIT_Inspection',p(s*.69,(j-1.5)*.26,.229),(1.065,.195,.045),R)
            for j in range(3):
                b.box('iron',p(s*.69,(j-1)*.26,.138),(1.282,.029,.236),R)
                b.box('soot',p(s*(.38+j*.32),0,.112),(.036,1.134,.207),R)
            b.beam('iron',p(s*1.42,0,.3),(pt[0],pt[1],22.46),.13)
        b.box('iron',(pt[0],pt[1],22.41),(2.91,.5,.19))
    b.flush(.013)
    for name,p,t in [('Quay',(-27.4,12.76,9.49),(-25.95,10.76,Z)),('Walk',FANCARD,WARM_AIM)]:
        area(name,p,t,WALK_W,(1.23,.43),True)

def letter_level(text,pt,size,normal=(0,-1,0),color='mark',up=(0,0,1),squash=.81):
    curve=bpy.data.curves.new('HALL_Level '+text,'FONT')
    curve.body=text
    curve.size=size
    curve.resolution_u=4
    curve.align_x='CENTER'
    curve.align_y='CENTER'
    curve.materials.append(M[color])
    o=link(curve)
    o.location=pt
    o.scale.x=squash
    o.rotation_euler=Matrix((V(up).cross(V(normal)),V(up),V(normal))).transposed().to_euler()
    return o

def trusses():
    # Six three-metre-deep Warren trusses, bearing over the wide wall pilasters.
    for x in TRUSSES:
        b=Batch('Queen posts %g'%x)
        for z in (30.45,33.19):
            b.box('steel',(x,0,z),(.22,46,.48))
            for k in SIDE:b.box('stringer',(x,0,z+k*.25),(.63,46,.05))
        for j in range(16):
            if abs(x)<14 and 6<=j<10: continue  # clear aisle on level A
            y=-23+2.875*j
            a=30.56 if j%2==0 else 33.03
            b.beam('steel',(x,y,a),(x,y+2.875,63.59-a),.23,.25)
            b.box('iron',(x,y,a),(.36,.54,.45))
            if j%2==0:b.box('stringer',(x,y,31.82),(.17,.23,2.24))
        for s in SIDE:
            b.beam('steel',(x,23*s,27.57),(x,19.95*s,30.34),.34,.43)
        b.flush(.009)
    b=Batch('Purlins')
    for i in range(12):
        y=(i-5.5)*3.94
        if abs(y)<DY:
            for s in SIDE: b.box('steel',(s*(X+DX)/2,y,33.45),(X-DX,.18,.21))
        else:b.box('steel',(0,y,33.45),(2*X,.18,.21))
    # South flood gantry, isolated from the moving edges.
    for s in SIDE:
        for x in (6.45,13):
            b.box('iron',(s*x,-8,26.33),(.27,.33,8.7))
        b.box('stringer',(s*9.7,-8,22.58),(6.8,.49,.37))
        b.beam('steel',(s*6.45,-8,22.7),(s*13,-8,26.7),.22)
        b.beam('steel',(s*6.45,-8,30.22),(s*13,-8,26.7),.22)
    b.flush()

def rail(b,a,q,repair=False,finish='steel'):
    a,q=V(a),V(q)
    n=max(1,math.ceil((q-a).length/1.84))
    for h,r in ((1.09,.032),(.53,.019)):
        z=V((0,0,h))
        if repair and q.x-a.x>20:
            # Local bend between stanchions just west of the top stair.
            start=(q.x-a.x)*(n-3)/n
            span=(q.x-a.x)/n
            mid=[a+z+V((start+span*k/10,-.071*sin(k*pi/10)**2,-.052*sin(k*pi/10)**2))
                 for k in range(11)]
            b.tube(finish,[a+z]+mid+[q+z],r,8)
        else:
            b.rod(finish,a+z,q+z,r,8)
    b.beam('iron',a+V((0,0,.077)),q+V((0,0,.077)),.04,.15)
    for j in range(n+1):
        p=a.lerp(q,j/n)
        b.rod('steel',p,p+V((0,0,1.092)),.026,7)
        b.box('iron',p+V((0,0,.082)),(.106,.103,.167))
    if repair:
        # Stainless slip sleeve with dark cinch collars on either end.
        for f,g,r,m in ((.33,.54,.039,'fresh'),(.325,.34,.045,'iron'),(.532,.547,.045,'prime')):
            b.rod(m,a.lerp(q,f)+V((0,0,1.09)),a.lerp(q,g)+V((0,0,1.09)),r,10)

def web(b,p,span,height,norm,thick=.095):
    """A tapered diaphragm, ring of quads bridging each circular opening.
    Local u positive from root toward outer end. norm is the normal of the web."""
    u=V(norm).cross(V((0,0,1)))
    z=V((0,0,1))
    def pt(x,d,t):return tuple(V(p)+u*x-z*d+V(norm)*t)
    def h(x):return height*(1-.76*x/span)
    cuts=(0,.435*span,.765*span,span)
    for i in range(3):
        a,c=cuts[i:i+2]
        mid=(a+c)*.5
        r=min((c-a)*.35,h(mid)*.316)
        n=24
        def ring(t,d):
            co,si=cos(t),sin(t)
            return pt(mid+r*co,h(mid)*.5+r*si,d)
        def edge(t,d):
            k=t*4/n
            f=k%1
            xx=(c,c-(c-a)*f,a,a+(c-a)*f)[int(k)%4]
            yy=(h(c)*f,h(xx),h(a)*(1-f),0)[int(k)%4]
            return pt(xx,yy,d)
        v=[]
        f=[]
        for j in range(n):
            for t in SIDE: v.extend((ring(tau*(j/n-.125),t*thick/2),edge(j,t*thick/2)))
            a0=j*4
            a1=(j+1)%n*4
            f.extend([(a0,a0+1,a1+1,a1),(a0+2,a1+2,a1+3,a0+3),(a0,a1,a1+2,a0+2)])
        b.add('steel',v,f)
    for d0,d1 in ((0,0),(height,h(span))):
        b.beam('web',pt(0,d0,0),pt(span,d1,0),.22,.068)
    for x in cuts:
        b.beam('stringer',pt(x,0,0),pt(x,h(x),0),.16,.10)

def platforms():
    b=Batch('Cantilever columns')
    for s in SIDE:
        for t in SIDE:
            b.box('stringer',(13*s,5.97*t,25.61),(.57,.38,9.31))
            b.box('iron',(13.3*s,5.97*t,25.61),(.11,.76,9.31))
            b.box('web',(12.7*s,5.97*t,25.61),(.108,.76,9.31))
            b.beam('iron',(13*s,5.97*t,21.42),(13*s,11.5*t,30.38),.36)
            b.beam('steel',(13*s,5.97*t,21.42),(21.95*s,5.97*t,30.35),.33)
        b.box('steel',(13*s,0,21.22),(.78,12,.67))
    b.flush(.022)
    for idx,(z,inner,half) in enumerate(STAGES):
        for s in SIDE:
            b=Batch('Slide %s %s'%('ABCD'[3-idx],'E' if s>0 else 'W'))
            # Mandrel plates with flat nose and clipped shoulders
            root=13.1
            for k in range(3):
                a=inner+(.0,.64,1.69)[k]
                lo=(0,.61*half,.84*half)[k]
                hi=(.61*half,.84*half,half)[k]
                for t in SIDE:
                    b.box('stringer',(s*(a+root)/2,t*(lo+hi)/2,z-.074),(root-a,hi-lo,.148))
                    b.box('steel',(s*(a+.094),t*(lo+hi)/2,z-.287),(.19,hi-lo,.53))
                    b.box('web',(s*(a+.1),t*(lo+hi)/2,z-.53),(.29,hi-lo,.052))
                    b.box('iron',(s*(a+root)/2,t*hi,z-.275),(root-a,.12,.34))
            for t in SIDE:
                # Deep carriage stowed under the walking surface.
                b.box('iron',(s*12.92,t*3,z-.27),(.46,6.07,.51))
                b.box('iron',(s*10.45,t*half*.49,z-.49),(8.1,.33,.28))
                b.box('lip',(s*10.58,t*half*.49,z-.635),(7.85,.21,.043))
                rail(b,(s*(inner+1.75),t*half,z),(s*root,t*half,z))
                rail(b,(s*(inner+.11),0,z),(s*(inner+.11),t*half*.59,z),finish='grip')
            for j in range(6):
                a=inner+1.89+(root-inner-2.15)*j/5
                b.box('steel',(s*a,0,z-.25),(.11,2*half,.31))
                b.box('web',(s*a,0,z-.404),(.18,2*half,.037))
            if idx<3:
                for t in SIDE:
                    web(b,(s*12.72,t*half*.43,z-.52),12.53-inner,1.13,(0,-s,0))
            # Egress along fixed east/west service concourses from support towers
            b.box('stringer',(s*15.16,0,z-.14),(4.12,2.6,.28))
            for t in SIDE:rail(b,(s*13.13,t*1.25,z),(s*17.2,t*1.25,z))
            b.flush(.006 if idx==0 and s<0 else 0)
            if s<0:
                letter_level('ABCD'[3-idx],(s*inner+.005,-.04,z-.274),.48,(1,0,0))
    b=Batch('Transfer wells')
    for s in SIDE:
        for t in SIDE:
            b.box('stringer',(s*17.2,1.25*t,26.77),(.28,.26,9.716))
            b.beam('steel',(s*17.2,1.25*t,22.12),(s*21.98,1.25*t,30.34),.26)
        for x in (16.95,17.61):
            b.rod('steel',(s*x,1.36,21.8),(s*x,1.36,32.3),.048)
        for i in range(33):
            b.rod('lip',(s*16.95,1.36,21.96+.307*i),(s*17.61,1.36,21.96+.307*i),.019,7)
    b.flush()

def galleries():
    """Break the north horizontal bands at stair landings. West return starts
    clear of the door and carries the lower inspection circuits."""
    for j,(z,end) in enumerate(zip(LEVELS,(-7.6,15.5,27.8))):
        b=Batch('North gallery '+str(j+1))
        a=-26.15
        b.box('iron',((a+end)/2,21.61,z-.117),(end-a,2.79,.23))
        for y in (20.3,22.89):
            b.box('stringer',((a+end)/2,y,z-.335),(end-a,.18,.43))
            b.box('steel',((a+end)/2,y,z-.564),(end-a,.315,.058))
        for x in [i for i in TRUSSES if i<end]:
            b.beam('stringer',(x,22.94,z-2.23),(x,20.36,z-.45),.19,.29)
            b.box('iron',(x,21.57,z-.496),(.31,3.24,.28))
        for k in range(1,int((end-a)/.92)):
            b.box('steel',(a+.92*k,21.61,z-.295),(.107,2.69,.138))
        rail(b,(end,20.29,z),(end,22.91,z))
        start=a
        for k,(lo,hi) in enumerate(WALK_BREAKS[j]):
            rail(b,(start,20.29,z),(lo,20.29,z),j==1 and k==1)
            start=hi
        rail(b,(start,20.29,z),(end,20.29,z))
        # right angle return
        lo=12.48 if j==0 else 14.51
        b.box('stringer',(-27.55,(23.05+lo)/2,z-.17),(2.8,23.05-lo,.34))
        b.box('iron',(-26.21,(23.05+lo)/2,z-.4),(.2,23.05-lo,.45))
        rail(b,(-26.21,lo,z),(-26.21,20.2,z),j==0)
        rail(b,(-26.21,lo,z),(-28.9,lo,z))
        for k in (15.,19.,21.48):
            b.beam('steel',(-28.88,k,z-1.94),(-26.3,k,z-.29),.16,.21)
        b.flush()

def stairs():
    # Two switchbacks from floor to gallery 1, then north return flights.
    for j,(z0,z1,x1,x2,y) in enumerate(STAIRS):
        b=Batch('Rise '+str(j+1))
        steps=round((z1-z0)/.174)
        pitch=(x2-x1)/steps
        dh=(z1-z0)/steps
        for i in range(steps):
            x=x1+(i+.5)*pitch
            z=z0+(i+1)*dh
            b.box('iron',(x,y,z-.053),(.32,1.34,.10))
            b.box('lip',(x-.133*(1 if pitch>0 else -1),y,z-.021),(.038,1.36,.047))
        for s in SIDE:
            v=y+s*.69
            b.beam('stringer',(x1,v,z0-.088),(x2,v,z1-.088),.11,.27)
            for h in (.61,1.14):
                b.rod('steel' if h<1 else 'grip',(x1,v,z0+h),(x2,v,z1+h),.028,8)
            for t in range(0,steps+1,5):
                x=x1+pitch*t
                b.rod('steel',(x,v,z0+dh*t),(x,v,z0+dh*t+1.14),.025,8)
        for x,z,d in ((x1,z0,-1),(x2,z1,1)):
            if z<=Z or (z==8.6 and j==1):continue
            cx=x+d*math.copysign(.8,pitch)
            b.box('stringer',(cx,18.4,z-.14),(1.6,3.7,.28))
            for t in SIDE:
                b.box('iron',(cx+t*.71,18.4,z-.28),(.14,3.7,.22))
                b.box('steel',(cx+t*.71,16.67,(Z+z)/2),(.12,.12,z-Z))
            rail(b,(cx-.78,16.63,z),(cx+.78,16.63,z))
        b.flush()

def pendants():
    b=Batch('Bay lights')
    tired=mat('EMIT_Tired strip','#ffb578',.03,.26,3.06)
    craft.flicker_socket(tired.node_tree,craft.principled(tired).inputs['Emission Strength'],.18,4.7,seed=13)
    tired.node_tree.animation_data.action.name='HALL_Starting ballast'
    for i,(x,y,z) in enumerate(OLD_LAMPS):
        if i in (6,8):continue  # exterior doorway and directional unit at the rail
        m='jet' if i==7 else ('EMIT_Old' if i in (0,1,4,8,11) else 'EMIT_Amber')
        if i==4:m='EMIT_Tired strip'
        h=min(k for k in LEVELS if k>z)
        for t in SIDE:b.rod('iron',(x+t*.48,y,z+.32),(x+t*.48,y,h-.19),.028,8)
        b.box('soot',(x,y,z+.28),(1.55,.62,.27))
        b.box('steel',(x,y,z+.16),(1.63,.65,.071))
        # Shallow reflector lip, two dark porcelain ends, protective whiskers.
        for t in SIDE:
            b.box('iron',(x,y+t*.25,z+.119),(1.38,.034,.102),(.27*t,0,0))
            b.rod(m,(x-.65,y+t*.12,z+.1),(x+.65,y+t*.12,z+.1),.059,10)
            b.rod('soot',(x-.691,y+t*.12,z+.1),(x-.586,y+t*.12,z+.1),.079,8)
            for k in range(6):
                dx=-.55+k*.22
                b.rod('iron',(x+dx,y+t*.234,z+.028),(x+dx,y+t*.266,z+.14),.011,6)
            b.box('iron',(x+t*.71,y,z+.11),(.13,.54,.15))
        for j in range(5):
            b.box('iron',(x-.56+.28*j,y,z+.033),(.023,.52,.022))
    b.flush()

def services():
    b=Batch('Fire risers')
    for j,x in enumerate(FIRE_X):
        y=22.74-.24*(j%2)
        z=12.28+(j%3)*5.2
        u=x+(4.57 if j<4 else -4.82)
        r=(.083,.139,.092)[j%3]
        pipe_fittings(b,x,u,y,z,r,j)
        for h in [7.2,7.38,10.6,16.05,21.19,26.39,31.18]:
            a=x if h<z else u
            b.rod('prime' if h==7.38 else 'iron',(a,y,h-.045),(a,y,h+.052),r+.043,10)
            b.box('stringer',(a,(y+23.85)/2,h),(.085,23.85-y,.084))
    b.flush()
    b=Batch('Cable ladders')
    for j,(a,c,y,z) in enumerate(RACKS):
        for t in SIDE:b.box('iron',((a+c)*.5,y+.35*t,z),(c-a,.067,.18))
        for i in range(int((c-a)/.63)):
            b.box('steel',(a+i*.63,y,z-.08),(.071,.71,.04))
            if i%6==0:b.box('stringer',(a+i*.63,y+.36,z+.35),(.09,.08,.74))
        for k in range(5):
            b.rod('jet' if k!=2 else 'soot',(a,y-.26+.13*k,z+.016),(c,y-.26+.13*k,z+.016),.061,8)
    b.flush()
    for j,(a,c,z,y) in enumerate(LEADS):
        lead=sim.hang('HALL_Feeder %d'%j,(a,y,z),(c,y,z),sag=(.08,.068,.092,.135)[j],
            radius=.037 if j<2 else .025,kink=.002,material=M['jet'],collection=C,seed=SEED+j)
        lead.data.bevel_resolution=1


# ----- Load-bearing deck. Wheel tracks are part of the coating, not overlays.

def floor_finish():
    for k,c,m,r in (
        ('burnish','#e9b450',.76,.35),('verdigris','#675637',.39,.55),
        ('galv','#768484',.69,.42),('drag','#818c8a',.69,.33),('grease','#191b1c',.07,.67),
        ('glaze','#293741',.16,.201),('lining','#8a7854',.12,.54)):
        craft.vary(mat(k,c,m,r),.011,.29,.14,1.8,SEED%19+len(M))
    p=craft.principled(M['deck'])
    nt=M['deck'].node_tree
    def op(name,a,b=None,clip=False):return craft._math(nt,name,a,b,clamp=clip)
    def mul(a,b):return op('MULTIPLY',a,b)
    def sub(a,b):return op('SUBTRACT',a,b)
    def add(a,b):return op('ADD',a,b)
    def noise(v,s,d):return craft._noise(nt,s,d,coords=v).outputs[0]
    geo=nt.nodes.new('ShaderNodeNewGeometry')
    v=geo.outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(v,sep.inputs[0])
    x,y,z=sep.outputs
    mp=nt.nodes.new('ShaderNodeMapping')
    nt.links.new(v,mp.inputs[0])
    mp.inputs['Scale'].default_value=(.86,18.,1.)
    # Broken edges left by pneumatic tyres. Two parallel pairs separate at the turn.
    gr= noise(mp.outputs[0],1.7,3.)
    bend=op('MAXIMUM',add(x,16),0)
    d=mul(bend,bend)
    waver=add(y,add(mul(sub(noise(v,.39,3.),.5),.45),mul(sub(gr,.5),.102)))
    influence=0
    for center,k,width in TRACKS:
        dist=op('ABSOLUTE',sub(add(waver,mul(d,k)),center))
        track=op('MULTIPLY',sub(width,dist),6,True)
        influence=op('MAXIMUM',influence,track)
    fade=op('MULTIPLY',sub(4,x),.2,True)
    tyre=mul(mul(influence,fade),add(.22,gr))
    paint=craft._source(nt,p.inputs['Base Color'])
    rough=craft._source(nt,p.inputs['Roughness'],'VALUE')
    nt.links.new(craft._mix_color(nt,tyre,paint,(.009,.009,.008)),p.inputs['Base Color'])
    # Bare metal under the crust. Dull inside tracks, with occasional wet patches.
    grain=noise(v,19.3,3.)
    micro=mul(sub(grain,.48),.214)
    diffuse=op('ADD',add(add(rough,.063),micro),mul(tyre,.191),True)
    nt.links.new(diffuse,p.inputs['Roughness'])
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.34
    bump.inputs['Distance'].default_value=.0021
    nt.links.new(grain,bump.inputs['Height'])
    nt.links.new(craft._source(nt,p.inputs['Normal']),bump.inputs['Normal'])
    nt.links.new(bump.outputs[0],p.inputs['Normal'])

def drain_grates():
    g=Batch('Scupper frames')
    b=Batch('Drains and combs')
    for x,y in DRAINS:
        g.box('grease',(x,y,Z-.0005),(.59,3.26,.007))
        for s in SIDE:
            g.box('iron',(x+.268*s,y,Z+.0035),(.067,3.32,.01))
            g.box('galv',(x+.23*s,y,Z+.004),(.016,3.2,.011))
            g.box('steel',(x,y+1.63*s,Z+.0035),(.54,.061,.008))
            g.box('iron',(x+s*.089,y,Z+.004),(.026,3.26,.003))
            for j in range(7):
                a=y+(j-3)*.51
                b.rod('lip',(x+s*.27,a,Z+.006),(x+s*.27,a,Z+.012),.021,7)
        for j in range(49):
            b.box('galv' if j not in (1,27,48) else 'prime',(x,y+(j-24)*.065,Z+.0067),(.462,.026,.009))
    g.flush(.001)
    b.flush()

def pit_edge():
    b=Batch('Pit flashing')
    for t in SIDE:
        for k in range(5):
            x=(k-2)*2
            b.box('stringer',(x,t*(DY+.172),Z-.003),(1.992,.344,.018))
            b.box('iron',(x,t*(DY+.329),Z+.003),(1.995,.047,.012))
            b.box('lip',(x,t*(DY+.022),Z+.005),(1.994,.043,.012))
            for j in range(4):
                px=x+.518*(j-1.5)
                b.rod('jet',(px,t*(DY+.235),Z+.005),(px,t*(DY+.235),Z+.011),.04,12)
                b.rod('lip',(px,t*(DY+.235),Z+.01),(px,t*(DY+.235),Z+.017),.027,6)
            for s in SIDE:
                b.box('soot',(x+.852*s,t*(DY+.134),Z+.006),(.087,.112,.008))
    for s in SIDE:
        for t in SIDE:
            b.box('iron',(s*(DX+.088),t*(DY+.18)/2,Z-.004),(.175,DY-.18,.017))
    b.flush()
    b=Batch('Worn warning line')
    rng=random.Random(SEED+51)
    for t in SIDE:
        for y in (DY+.493,DY+.59):
            for i in range(62):
                a=-5.52+i*.178
                width=.023 if y>DY+.5 else .073
                if rng.random()<.063:continue
                for j in range(6):
                    x=a+.0296*j
                    if rng.random()<.096:continue
                    b.box('lining' if rng.random()<.77 else 'verdigris',(x,y*t,Z+.0013),
                          (.0295,width*rng.uniform(.54,1),.0011))
    b.flush()

def lashings():
    b=Batch('Tie-down sockets')
    rng=random.Random(SEED+2)
    for x,y in LASHES:
        theta=rng.uniform(-.15,.15)
        for z,r,m in ((.003,.228,'iron'),(.005,.198,'galv'),(.006,.154,'grease')):
            b.rod(m,(x,y,Z-.003),(x,y,Z+z),r,24)
        for s in SIDE:
            b.box('iron',(x+s*.09,y,Z+.005),(.048,.23,.008),(0,0,theta))
        b.rod('drag',(x-.12,y,Z+.003),(x+.12,y,Z+.003),.021,9)
        for j in range(6):
            a=tau*j/6+theta
            px,py=x+.175*cos(a),y+.175*sin(a)
            b.rod('jet',(px,py,Z+.004),(px,py,Z+.007),.012,7)
    b.flush()

def drag_marks():
    rng=random.Random(SEED+246)
    b=Batch('Pallet wounds')
    for x,y,span,tilt in SCARS:
        for k in range(rng.randint(4,10)):
            start=rng.uniform(0,.68)
            end=rng.uniform(start+.08,1)
            off=rng.uniform(-.119,.119)
            width=rng.uniform(.0035,.033)
            count=round((end-start)*31)+1
            for i in range(count):
                t=start+(end-start)*i/count
                xx=x+(t-.5)*span
                yy=y+(t-.5)*span*tilt+off+rng.uniform(-.014,.014)
                if rng.random()<.18: continue
                b.box(rng.choice(['drag','iron','stain','grease','galv']),(xx,yy,Z+.0018),
                      (span*(end-start)/count,width*rng.uniform(.36,1),.001),(0,0,tilt))
    b.flush()

def water():
    # Two shallow spills lent their shape by grate coamings and worn paint.
    rng=random.Random(SEED+441)
    b=Batch('Standing rain')
    # Secondary tongues of water lead off from the threshold and under D.
    # Interior water carries a faint, slow change in the reflected bay.
    m=M['glaze']
    nt=m.node_tree
    v=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    mapping=nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value=(.75,2.8,1.)
    nt.links.new(v,mapping.inputs[0])
    texture=craft._noise(nt,4.7,1.76,coords=mapping.outputs[0],dims='4D')
    craft.drift(texture.inputs['W'],'default_value',None,.031)
    nt.animation_data.action.name='HALL_Draught over rain'
    bump=nt.nodes.new('ShaderNodeBump')
    bump.inputs['Distance'].default_value=.0028
    bump.inputs['Strength'].default_value=.42
    nt.links.new(texture.outputs[0],bump.inputs['Height'])
    nt.links.new(bump.outputs[0],craft.principled(m).inputs['Normal'])
    def island(x,y,a,d,z):
        v=[(x,y,z)]
        n=112 if a>.7 else 16
        start=rng.uniform(-3,3)
        for i in range(n):
            t=tau*i/n
            r=(1+.14*cos(t*3+start)+.109*cos(t*5+start)+.041*sin(11*t-start)
               +.052*sin(t*7+start)+rng.uniform(-.035,.035))
            # The outside of each pool spreads into the fine scored grain
            # of the steel, with longer tongues in the direction of traffic.
            if a>.7:r+=.043*sin(t*21+start)
            v.append((x+a*cos(t)*r,y+d*sin(t)*r,z))
        b.add('glaze',v,[(0,i+1,(i+1)%n+1) for i in range(n)])
    for x,y,a,d in WEIRS+((-10.88,-1.11,.831,.58),(-1.63,-8.04,1.24,.513)):
        island(x,y,a,d,Z+.0021)
        for i in range(39):
            t=tau*rng.random()
            r=rng.uniform(.99,1.36)
            l=.021+.174*rng.random()**2
            island(x+a*r*cos(t),y+d*r*sin(t),l,l*rng.uniform(.18,.62),Z+.0023+.000006*i)
    b.flush()

def stamp():
    """Lightly cambered milled strip, captive screws, worn corners and dark punches.
    The 0°00′ numerals, degree and prime are punched from linework."""
    rng=random.Random(SEED+17)
    b=Batch('Brass equator')
    for s in SIDE:
        b.box('grease',(s*(DX+X)/2,Y0,Z+.0002),(X-DX,BW+.105,.0036))
        # crowned rolled edges. nominal walking height +7 mm
        edge=((-BW/2,.002),(-BW/2+.014,.006),(-BW/2+.042,.007),
              (BW/2-.042,.007),(BW/2-.014,.006),(BW/2,.002))
        for j in range(10):
            x1=s*(DX+(X-DX)*j/10+.003)
            x2=s*(DX+(X-DX)*(j+1)/10-.003)
            verts=[(x,Y0+y,Z+z) for x in (x1,x2) for y,z in edge]
            b.add('brass',verts,[(k,k+6,k+7,k+1) for k in range(5)])
            for x in (x1+.075*s,x2-.075*s):
                for t in SIDE:
                    y=Y0+.074*t
                    b.rod('verdigris',(x,y,Z+.006),(x,y,Z+.0074),.020,10)
                    b.rod('burnish',(x,y,Z+.007),(x,y,Z+.0081),.014,10)
        for t in SIDE:b.box('burnish',(s*(DX+X)/2,Y0+.09*t,Z+.0065),(X-DX,.012,.001))
    b.flush()
    b=Batch('Three boot polishes')
    for x,length in RUBS:
        for j in range(64):
            a=x+rng.uniform(-.5,.5)*length
            v=Y0+rng.uniform(-.092,.092)
            b.box(rng.choice(('burnish','drag','verdigris','burnish','drag')),(a,v,Z+.00735+j*.000009),
                  (length*rng.uniform(.02,.27),rng.uniform(.006,.044),.00054),(0,0,rng.uniform(-.22,.22)))
    b.flush()
    g=Batch('Neptune punch')
    x=STAMP_X
    def stroke(points,w):
        points=[(px*1.87-.28*py,py*1.147) for px,py in points]
        w*=1.43
        for a,c in zip(points,points[1:]):
            px,py=a
            qx,qy=c
            theta=math.atan2(qy-py,qx-px)
            g.box('jet',(x+(px+qx)*.5,Y0+(py+qy)*.5,Z+.00756),
                 (math.dist(a,c)+w*.16,w,.00081),(0,0,theta))
    def oval(cx,cy,a,h,w):
        stroke([(cx+a*cos(i*tau/18),cy+h*sin(i*tau/18)) for i in range(19)],w)
    for p in (-.216,.032,.197):oval(p,0,.055,.078,.027)
    oval(-.097,.059,.023,.023,.012)
    stroke([(.299,.025),(.321,.086)],.02)
    for t in SIDE:
        stroke([(-.516,.086),(-.516,-.085)],.017)
        stroke([(-.516,-.031),(-.516+.066*t,-.006),(-.516+.066*t,.061)],.016)
        for u in (0,.066*t):
            stroke([(-.516+u-.018,.037),(-.516+u,.075),(-.516+u+.018,.037)],.012)
    g.flush()

# ---- The harbour end. Door leaves run horizontally into the side pockets.

def bolts(b,p,normal,xdir,step,n,r=.029,material='galv'):
    p,normal,xdir=V(p),V(normal),V(xdir)
    for i in range(n):
        a=p+i*xdir*step
        b.rod(material,a-normal*.002,a+normal*r*.67,r,6)

def dented_cheek(b,s):
    # Cold formed kick guard, crumpled by a passing skid. Lower edge polished clean.
    rng=random.Random(SEED+3*s)
    v=[]
    n=42
    for i in range(n+1):
        z=2.99*i/n
        c=.84 if s==1 else 1.27
        depth=.158*math.exp(-((z-c)/.21)**2)+.04*math.exp(-((z-c-.51)/.087)**2)
        k=rng.uniform(-.009,.008)+depth*(1+.21*cos(z*59))
        for x,y,weight in ((1.23,.013,0),(1.49,.013,.38),(1.59,.126,1),(1.59,.492,.46),(1.47,.57,.07)):
            v.append((-X+x-weight*k,s*(BAY+y+k*weight*.3),Z+z))
    for i in range(n):
        for j in range(4):
            a=i*5+j
            c='grip' if rng.random()>.058 else 'prime'
            if i in (1,3,4) or (abs(i*.071-(.84 if s==1 else 1.27))<.27 and rng.random()<.62):
                c=rng.choice(('prime','iron','galv'))
            b.add(c,[v[a],v[a+1],v[a+6],v[a+5]],[(0,1,2,3)])
    for j in (0,2.51,2.83):
        b.box('iron',(-X+1.39,s*(BAY+.29),Z+j+.044),(.42,.56,.088))
    bolts(b,(-X+1.591,s*(BAY+.375),Z+.31),(1,0,0),(0,0,1),.54,5,.041)

def freight_doors():
    b=Batch('West rolled leaves')
    o=Batch('Guide rollers')
    for s in SIDE:
        dented_cheek(o,s)
        for j in range(8):
            u=s*(BAY+.735+j*1.412)
            # Each parked shutter is taller than the opening by the head overlap.
            b.box('panel',(-X+.75,u,(Z+HEAD)/2+.04),(.23,1.391,15.25))
            for t in SIDE:b.box('stringer',(-X+.89,u+t*.661,(Z+HEAD)/2+.07),(.119,.086,15.29))
            for k in range(7):
                b.box('steel',(-X+.94,u,Z+.23+k*2.39),(.167,1.34,.14))
            o.rod('jet',(-X+.66,u,HEAD+.4),(-X+1.02,u,HEAD+.4),.253,14)
            o.rod('lip',(-X+1,u,HEAD+.4),(-X+1.08,u,HEAD+.4),.101,10)
        # Bolted keeper, seal & brown fibre buffer.
        b.box('prime',(-X+1.289,s*(BAY+.35),Z+9.28),(.126,.41,11.72))
        b.box('grease',(-X+1.36,s*(BAY+.063),Z+9.18),(.08,.114,11.9))
        for h in (3.41,4.16,6.75,10.82,13.58,14.7):
            b.box('steel',(-X+1.36,s*(BAY+.291),Z+h),(.18,.535,.43))
            for t in SIDE:
                bolts(o,(-X+1.45,s*(BAY+.13),Z+h+t*.144),(1,0,0),(0,s,0),.305,2,.046)
        b.box('soot',(-X+.66,s*16.6,HEAD+.472),(1.22,12.72,.54))
        b.box('lip',(-X+1.044,s*16.53,HEAD+.244),(.19,12.54,.053))
        b.box('iron',(-X+1.21,s*12.1,HEAD+.712),(.66,1.36,1.03))
        o.rod('stringer',(-X+1.47,s*12.1,HEAD+.68),(-X+1.69,s*12.1,HEAD+.68),.32,18)
        o.rod('lip',(-X+1.68,s*12.1,HEAD+.68),(-X+1.72,s*12.1,HEAD+.68),.16,18)
        for k in range(3):
            dx=k*.132
            o.tube('jet',[(-X+1.54,s*(12+dx),Z+.31),(-X+1.54,s*(12+dx),HEAD-1.6),
                (-X+1.54,s*(12.03+dx),HEAD-1.46),(-X+1.54,s*(12.14+dx),HEAD-1.37),
                (-X+1.54,s*(12.5+dx),HEAD-1.31),(-X+1.54,s*(12.59+dx),HEAD-1.07),
                (-X+1.54,s*(12.59+dx),HEAD+.62)],.042,8)
        for z in (7.05,9.27,11.8,16.06,18.63):
            b.box('galv',(-X+1.55,s*12.14,z),(.138,.53,.095))
    for x in (-X+.36,-X+1.13):
        b.box('lip',(x,0,HEAD+.203),(.133,2*BAY,.082))
    b.box('soot',(-X+1.31,0,HEAD+.211),(.086,2*BAY,.176))
    b.box('jet',(-X+.33,0,HEAD+.044),(.491,2*BAY,.076))
    for k in range(28):
        u=-BAY+.38+.811*k
        b.box('iron',(-X+1.39,u,HEAD+.124),(.14,.087,.22))
        o.rod('steel',(-X+1.45,u,HEAD+.164),(-X+1.49,u,HEAD+.164),.026,8)
    b.flush(.009)
    o.flush()

def former_cabinet():
    # A ghost on old ochre primer behind the shutter control junction.
    b=Batch('Decommissioned station')
    y=13.82
    b.box('steel',(-28.935,y,8.11),(.186,2.16,3.32))
    b.box('prime',(-28.835,y,8.061),(.022,1.674,2.73))
    b.box('panel',(-28.81,y,8.057),(.04,1.578,2.62))
    for t in SIDE:
        b.box('iron',(-28.793,y+.686*t,8.06),(.08,.048,2.47))
        for z in (6.93,9.22):
            b.rod('jet',(-28.751,y+.686*t,z),(-28.739,y+.686*t,z),.039,8)
            b.box('stain',(-28.778,y+.686*t,z-.084),(.065,.023,.143))
    b.box('iron',(-28.56,12.71,7.54),(.53,.61,.91))
    b.box('steel',(-28.291,12.71,7.54),(.11,.53,.8))
    for j in range(3):
        b.rod(('jet','grip','pipe')[j],(-28.247,12.71,7.78-.21*j),(-28.197,12.71,7.78-.21*j),.062,11)
    for k in range(2):
        b.tube('jet',[(-28.51,12.62+k*.17,7.92),(-28.51,12.62+k*.17,8.44+k*.13),
            (-28.51,12.57+k*.17,8.58+k*.13),(-28.51,12.44+k*.17,8.61+k*.13),
            (-28.51,12.08,8.61+k*.13)],.037,9)
    b.flush(.0055)

def fan_details():
    x,y,z=base.FAN
    b=Batch('Circular casing and guard')
    # Deep rolled trumpet, inner baffle and safety rings forward of the rotor.
    for d,r,t,m in ((.18,1.975,.057,'lip'),(.26,2.011,.065,'stringer'),(.29,2.017,.028,'zinc'),
                    (.33,1.64,.014,'iron'),(.33,.94,.013,'iron'),(.33,1.29,.012,'iron')):
        b.tube(m,[(x+d,y+r*cos(tau*j/96),z+r*sin(tau*j/96)) for j in range(97)],t,7)
    for i in range(24):
        a=tau*i/24+.14
        if i%2==0:
            b.rod('iron',(x+.35,y+.34*cos(a),z+.34*sin(a)),(x+.32,y+2.01*cos(a),z+2.01*sin(a)),.014,6)
        b.rod('lip',(x+.304,y+2.022*cos(a),z+2.022*sin(a)),(x+.348,y+2.022*cos(a),z+2.022*sin(a)),.028,6)
    for s in SIDE:
        for t in SIDE:
            b.box('stringer',(x+.263,y+s*1.89,z+t*1.92),(.126,.39,.404))
            bolts(b,(x+.326,y+s*1.78,z+t*1.78),(1,0,0),(0,s,0),.152,2)
    b.rod('iron',(x+.47,y,z),(x+.602,y,z),.19,16)
    b.rod('mark',(x+.603,y,z),(x+.631,y,z),.116,12)
    b.tube('jet',[(x+.49,y,z),(x+.44,y+.1,z+.43),(x+.46,y+.52,z+1.18),
                (x+.37,y+1.24,z+1.81),(x+.29,y+2.08,z+1.82),(x+.48,y+2.61,z+1.82),
                (x+.51,y+2.61,z+.87)],.033,8)
    b.box('iron',(x+.14,y+2.68,z+.76),(.83,.61,.98))
    b.box('steel',(x+.558,y+2.68,z+.76),(.086,.542,.9))
    for k in range(6):b.box('soot',(x+.607,y+2.68,z+.51+k*.057),(.026,.359,.031))
    b.flush()

def walk_spot():
    b=Batch('Gimbal at walk turn')
    p=V(FANCARD)
    R=(V(WARM_AIM)-p).to_track_quat('-Z','Y').to_matrix()
    def spot(a,d,h):return p+R@V((a,d,h))
    b.box('iron',spot(0,0,.245),(1.41,.667,.32),R)
    b.box('galv',spot(0,0,.1),(1.44,.68,.08),R)
    for t in SIDE:
        b.box('EMIT_Old',spot(0,t*.113,.06),(1.264,.201,.06),R)
        b.rod('iron',spot(t*.74,0,.266),(-26.65+t*.58,14.52,21.63),.059,8)
        b.rod('lip',spot(t*.692,0,.24),spot(t*.78,0,.24),.122,12)
    b.flush(.012)

def weathering():
    b=Batch('Sill drips')
    rng=random.Random(SEED+4)
    # Creep down a rib under each of six weep holes. Match the ribbed profile.
    pitch=2*X/round(2*X/.32)
    for roughx,h in WEATHER_RUNS:
        i=round((roughx+X)/pitch)
        x=-X+i*pitch
        for k in range(10):
            x0=x+rng.uniform(.018,.138)
            dz=h*rng.uniform(.19,1)
            width=rng.uniform(.003,.031)
            # keep narrow dribbles inside the pan of the corrugation
            n=12
            v=[]
            for j in range(n+1):
                t=j/n
                w=width*pow(1-t,.56)*rng.uniform(.5,1.42)
                xc=x0+rng.uniform(-.007,.007)
                v.extend([(xc+s*w,Y-.123-.0004*k,26.25-dz*t) for s in SIDE])
            b.add(rng.choice(('stain','iron','panel')),v,[(j,j+1,j+3,j+2) for j in range(0,n*2,2)])
    b.flush()

def smudged_glass():
    # Thin salt crust and scattered droplets in the old roof lights.
    for k,t in enumerate((.306,.188,.438,.094)):
        m=M['pane'+str(k)]
        nt=m.node_tree
        v=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
        coord=nt.nodes.new('ShaderNodeMapping')
        nt.links.new(v,coord.inputs[0])
        coord.inputs['Scale'].default_value=(2.23,2.23,.6)
        streak=craft._noise(nt,2.2,5,coords=coord.outputs[0]).outputs[0]
        grit=craft._noise(nt,18,2.1,coords=v).outputs[0]
        a=craft._math(nt,'MULTIPLY',streak,.63)
        b=craft._math(nt,'MULTIPLY',grit,.37)
        c=craft._math(nt,'ADD',a,b)
        fade=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',c,-1.65),1.83,clamp=False)
        geom=nt.nodes.new('ShaderNodeNewGeometry')
        off=craft._math(nt,'ADD',craft._math(nt,'MULTIPLY',geom.outputs['Random Per Island'],.42),.77)
        edge=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(geom.outputs['Position'],edge.inputs[0])
        bot=craft._math(nt,'MULTIPLY',craft._math(nt,'SUBTRACT',27.32,edge.outputs[2]),1.98,clamp=True)
        wear=craft._math(nt,'SUBTRACT',off,craft._math(nt,'MULTIPLY',bot,.24))
        fade=craft._math(nt,'MULTIPLY',fade,wear)
        mix=next(n for n in nt.nodes if n.type=='MIX_SHADER')
        nt.links.new(craft._math(nt,'MULTIPLY',fade,t,clamp=True),mix.inputs[0])


# ---- Seaward face. Keep the door shadow, freeboard and flashing readable from 900 m.

def facade():
    b=Batch('South break and flashing')
    # Deeper anti-impact lining below the rain flashing.
    for x1,x2 in ((-X,FACADE_DOOR-1.34),(FACADE_DOOR+1.34,X)):
        count=round((x2-x1)/2.19)
        w=(x2-x1)/count
        for j in range(count):
            x=x1+(j+.5)*w
            b.box('stringer' if j%4 else 'iron',(x,-Y+.98,Z+2.43),(w-.016,.22,4.86))
            b.box('iron',(max(-X+.03,x-w/2),-Y+.77,Z+2.38),(.053,.186,4.76))
    for x in (-X+.42,-22.14,-12.82,-6.38,6.38,12.97,22.5,X-.42):
        b.box('iron',(x,-Y+.561,8.38),(.61,.92,4.76))
        b.box('steel',(x,-Y+.423,7.34),(.67,.83,2.68))
        b.box('iron',(x,-Y+.36,6.23),(.774,.71,.46))
    for left,right in ((-X,FACADE_DOOR-1.36),(FACADE_DOOR+1.36,X)):
        b.box('iron',((left+right)/2,-Y+.58,Z+.34),(right-left,1.13,.64))
    for z in (10.76,26.32,28.39,33.59):
        b.box('iron',(0,-Y+.317,z),(2*X,.602,.26))
        b.box('galv',(0,-Y+.311,z+.143),(2*X,.618,.074))
    b.box('panel',(0,-Y+.711,10.81),(2*X,1.366,.198))
    b.box('iron',(0,-Y+.14,33.79),(2*X,.27,.412))
    for x,w in INTAKES:
        b.box('soot',(x,-Y+.692,8.7),(w,.49,2.35))
        b.box('jet',(x,-Y+.396,8.7),(w-.21,.138,2.13))
        for i in range(9):
            b.box('steel',(x,-Y+.224,7.81+i*.22),(w-.18,.292,.047),(.23,0,0))
        for t in SIDE:
            b.box('iron',(x+(w-.12)/2*t,-Y+.353,8.7),(.15,.58,2.41))
            b.box('steel',(x,-Y+.338,8.7+t*1.23),(w+.13,.55,.135))
        b.box('stringer',(x,-Y+.233,8.71),(.097,.361,2.4))
    # Downpipes feeding ballast treatment, not scuppers projecting into Port.
    for x in (-28.73,-21.32,-4.83,11.97,24.47,29.26):
        b.rod('steel',(x,-Y+.243,Z+.23),(x,-Y+.243,TOP-.26),.145,10)
        b.rod('iron',(x,-Y+.246,Z+.16),(x,-Y+.246,Z+2.1),.22,10)
        for j in range(7):
            b.box('iron',(x,-Y+.327,9.6+3.44*j),(.411,.61,.12))
    b.flush(.009)
    b=Batch('Storm doors')
    x=FACADE_DOOR
    b.box('jet',(x,-Y+.93,7.8),(2.8,.27,3.62))
    for t in SIDE:
        b.box('steel',(x+.636*t,-Y+.771,7.74),(1.25,.129,3.44))
        b.box('soot',(x+.636*t,-Y+.677,8.22),(.719,.108,.98))
        b.box('iron',(x+1.37*t,-Y+.55,7.75),(.199,.823,3.5))
        b.box('lip',(x+.29*t,-Y+.575,7.22),(.396,.121,.087))
        b.rod('grip',(x+1.85*t,-Y+.23,Z),(x+1.85*t,-Y+.23,Z+1.21),.18)
    b.box('iron',(x,-Y+.47,9.57),(3.61,.914,.182))
    b.box('jet',(x,-Y+.31,9.44),(1.8,.55,.228))
    b.box('EMIT_Amber',(x,-Y+.263,9.29),(1.46,.363,.16))
    b.flush(.009)
    # South-side eave gutters and split louvre bank maintenance hatches.
    b=Batch('South hoods')
    for x in (-28.7,-4.83,24.47):
        b.box('stringer',(x,-Y+.24,32.92),(.85,.46,1.38))
    for x in (-17.65,17.38):
        b.box('iron',(x,-Y+.37,29.79),(7.68,.32,1.51))
        for j in range(6):
            b.box('panel',(x,-Y+.146,29.27+j*.209),(7.4,.198,.073),(.36,0,0))
        for t in SIDE:b.box('stringer',(x+1.26*t,-Y+.15,29.79),(.092,.23,1.58))
    for x in (-29.5,-21.2,-12.64,4.18,17.24,23.17):
        b.box('steel',(x,-Y+.413,18.51),(.177,.285,15.28))
    b.flush()
    # Exterior bolt stains travelling down from the sill and meeting patched sheets.
    b=Batch('Eave stains')
    rng=random.Random(SEED+12)
    pitch=X*2/round(X*2/.32)
    for i in (2,6,27,31,54,58,71,119,123,139,150,171,180):
        x=-X+i*pitch
        h=rng.uniform(1.39,5.6)
        for k in range(4):
            x0=x+pitch*rng.uniform(.14,.42)
            length=h*rng.uniform(.44,1)
            w=.032*rng.uniform(.33,1.52)
            v=[(x0-w,-Y+.5524+k*.0004,26.41),(x0+w,-Y+.5524+k*.0004,26.41),
               (x0-.004,-Y+.5524+k*.0004,26.41-length)]
            b.add(('stringer','panel','iron','prime')[k],v,[(0,1,2)])
    b.flush()

# ------ Climbing inspection stages. All drives are pinned at full retract.
def carriage_details():
    for idx,(z,inner,half) in enumerate(STAGES):
        for s in SIDE:
            b=Batch('Stage retainers')
            for t in SIDE:
                # Seal the dogleg between the three pulled-back leaves.
                for k,f in enumerate((.61,.84,1)):
                    a=inner+(.0,.64,1.69)[k]
                    y=half*t*f
                    if k<2:
                        span=(.64,1.05)[k]
                        b.box('stringer',((a+span*.5)*s,y,z-.321),(span,.168,.425))
                        b.box('steel',((a+span*.5)*s,y,z-.529),(span,.254,.057))
                        # Small splice and matched rivets on the turned end.
                        b.box('iron',((a+.108)*s,y+t*.123,z-.282),(.218,.067,.44))
                        for side in (-.052,.052):
                            bolts(b,((a+.107+side)*s,y+t*.158,z-.439),(0,t,0),(0,0,1),.258,2,.026)
                    else:
                        span=13.07-a
                        b.box('iron',((a+span*.5)*s,y+t*.063,z-.311),(span,.032,.36))
                        b.box('web',((a+span*.5)*s,y,z-.524),(span,.217,.071))
                        for j in range(4):
                            tx=s*(a+.155+j*(span-.31)/3)
                            b.box('stringer',(tx,y+t*.103,z-.324),(.096,.12,.39))
                points=[(s*(inner+.11),t*half*.59,z),(s*(inner+.74),t*half*.63,z),
                        (s*(inner+.74),t*half*.837,z),(s*(inner+1.78),t*half*.85,z),
                        (s*(inner+1.78),t*half,z)]
                for dz in (.51,1.075):
                    b.tube('steel',[V(pt)+V((0,0,dz)) for pt in points],.022,7)
                for px,py,pz in points[1::2]:
                    b.rod('iron',(px,py,pz-.038),(px,py,pz+1.08),.032,7)
                # Full-depth galvanized track stops, capture cheeks and cotter pins
                y=t*half*.49
                b.box('iron',(s*6.39,y,z-.452),(.104,.429,.472))
                b.box('prime' if idx==1 else 'grip',(s*6.32,y,z-.437),(.055,.312,.341))
                b.rod('jet',(s*6.31,y,z-.47),(s*6.23,y,z-.47),.113,10)
                for j in SIDE:
                    b.box('galv',(s*6.79,y+j*.172,z-.495),(.687,.052,.193))
                    bolts(b,(s*6.57,y+j*.196,z-.495),(0,j,0),(s,0,0),.22,3,.031)
                b.box('steel',(s*12.68,y,z-.41),(.48,.81,.81))
                for j in range(4):
                    b.box('iron',(s*(12.53+.11*j),y,z-.831),(.043,.79,.052))
            b.flush()
            if idx<2:
                slide_drive(s,z,half,inner,idx)
    # A landing and fixed ladder from the east head of the top gallery.
    b=Batch('Transfer from north')
    x=17.22
    b.box('stringer',(x,10.78,21.49),(1.89,18.92,.22))
    for t in SIDE:
        u=x+t*.9
        rail(b,(u,1.41,21.61),(u,20.22,21.61))
        b.box('iron',(u,10.78,21.226),(.16,18.92,.31))
        for y in (7.26,15.31):
            b.rod('stringer',(u,y,21.25),(u,y,33.46),.057,9)
            b.rod('iron',(u,y,22.41),(u,y,22.83),.102,9)
    b.flush()

def slide_drive(s,z,half,inner,idx):
    """Chain drives and their brake lines. Keep the deep underside clear of all contact gear."""
    b=Batch('Screw drive and return')
    y=-half*.85
    if idx==1:y=half*.73
    # gear case, oil level plug and cooling fins on the motor
    x=s*11.88
    zc=z-.741
    b.box('iron',(x,y,zc),(.954,.77,.76))
    b.box('stringer',(x,y,zc+.26),(1.22,.94,.162))
    b.rod('steel',(x,y-.373,zc),(x,y-.469,zc),.324,18)
    b.rod('iron',(x,y-.43,zc),(x,y-.534,zc),.251,18)
    b.rod('galv',(x,y-.49,zc),(x,y-.601,zc),.128,14)
    for j in range(7):
        a=tau*j/7
        bolts(b,(x+.286*cos(a),y-.466,zc+.286*sin(a)),(0,-1,0),(1,0,0),0,1,.028)
    b.rod('soot',(x+s*.412,y,zc),(x+s*1.49,y,zc),.306,14)
    for j in range(8):
        tx=x+s*(.62+j*.088)
        b.rod('stringer',(tx,y,zc),(tx+s*.043,y,zc),.339,14)
    b.rod('steel',(x+s*1.38,y,zc),(x+s*1.58,y,zc),.311,14)
    b.rod('jet',(x+s*1.582,y,zc),(x+s*1.62,y,zc),.221,14)
    b.box('iron',(x+s*1.12,y-.28,zc+.044),(.487,.35,.42))
    # Enclosed rack and an exposed row of chain pins under its torn bottom seal
    r0,r1=inner+.36,11.57
    span=r1-r0
    b.box('soot',(s*(r0+r1)/2,y,zc+.013),(span,.242,.285))
    b.box('galv',(s*(r0+r1)/2,y-.147,zc+.075),(span,.078,.088))
    for j in range(int(span/.13)):
        q=s*(r0+.089+j*.13)
        b.box('iron',(q,y-.13,zc-.108),(.123,.087,.113))
        if idx==0: b.rod('lip',(q,y-.158,zc-.106),(q,y-.193,zc-.106),.029,7)
    # Return guides attached to the framing.
    for xx in (r0+.23,(r0+r1)/2):
        b.box('stringer',(s*xx,y,z-.526),(.32,.32,.67))
        b.box('iron',(s*xx,y,z-.59),(.44,.398,.086))
    # Rigid line takes two elbows to the motor. Looped power and braided return.
    for j in (0,1):
        offset=j*.155
        yy=y+(.81 if idx==0 else .66)+offset
        valve=inner+(.75 if idx==0 else 1.86)
        b.box('iron',(s*valve,yy,z-.245),(.322,.154,.34))
        b.rod('steel',(s*valve,yy,z-.309),(s*valve,yy,z-.497),.085,10)
        b.rod('lip',(s*valve,yy,z-.478),(s*valve,yy,z-.521),.096,8)
        b.tube('return' if not j else 'iron',[(s*valve,yy,z-.476),(s*valve,yy,z-.566),
            (s*(valve+.047),yy,z-.642),(s*(valve+.135),yy,z-.694),(s*10.85,yy,z-.694),
            (s*10.97,yy,z-.731),(s*11.07,yy,z-.823),(s*11.11,yy,z-.987),
            (s*11.16,yy,z-1.164),(s*11.223,yy,z-1.254),(s*11.318,yy,z-1.284),
            (s*(11.65+.211*j),yy,z-1.284),(s*(11.727+.211*j),yy-.036,z-1.284),
            (s*(11.76+.211*j),yy-.119,z-1.284),(s*(11.76+.211*j),y+.354,z-1.284),
            (s*(11.76+.211*j),y+.28,z-1.247),(s*(11.76+.211*j),y+.239,z-1.168),
            (s*(11.76+.211*j),y+.239,z-1.079)],.059 if j==0 else .041,9)
        # End the return against the motor sole with a visible compression nut.
        xx=s*(11.76+.211*j)
        b.rod('galv',(xx,y+.239,z-1.19),(xx,y+.239,z-1.094),.088,6)
        for xx in (valve+.49,10.42):
            b.box('iron',(s*xx,yy,z-.5),(.078,.095,.56))
            b.rod('galv',(s*xx,yy,z-.694),(s*(xx+.09),yy,z-.694),.079,9)
        a=V((s*13.22,y-.434,zc+.094))
        q=V((s*10.04,y-.15,z-.40))
        b.tube('jet',[a.lerp(q,i/17)+V((0,-.124,-.34-.23*j))*sin(i*pi/17) for i in range(18)],.037+j*.013,8)
    b.flush()

def web_stiffeners():
    """Changes of plate thickness need butt straps. A little weld proud around each bore."""
    for z,inner,half in STAGES[:3]:
        b=Batch('Diaphragm doublers')
        for s in SIDE:
            span=12.53-inner
            for t in SIDE:
                y=t*half*.43
                def ht(x):return 1.13*(1-.76*x/span)
                def u(x):return s*(12.72-x)
                codes=(0,.435*span,.765*span,span)
                for j in range(3):
                    a,c=codes[j:j+2]
                    mid=(a+c)*.5
                    r=min((c-a)*.35,ht(mid)*.316)
                    zc=z-.52-ht(mid)*.5
                    if z==STAGES[0][0] and j<2:
                        # Rolled lip on the punched opening.
                        for side in SIDE:
                            b.tube('steel',[(u(mid)+(r+.015)*cos(tau*k/27),y+side*.051,zc+(r+.015)*sin(tau*k/27)) for k in range(28)],.017,6)
                    th=ht(a)
                    n=4-j
                    b.box('iron',(u(a+.051),y-.084,z-.52-th*.51),(.236,.041,th*.772))
                    b.box('stringer',(u(a-.027),y-.138,z-.52-th*.49),(.054,.119,th*.843))
                    bolts(b,(u(a+.119),y-.105,z-.52-th*.212),(0,-1,0),(0,0,-1),th*.531/(n-1),n,.031)
                for j in (0,1):
                    x=span*(.21+j*.43)
                    b.beam('iron',(u(x-.16),y,z-.546-ht(x-.16)),(u(x+.16),y,z-.546-ht(x+.16)),.263,.081)
                    for v in (-.083,.083):
                        bolts(b,(u(x+v),y-.05,z-.587-ht(x+v)),(0,0,-1),(0,1,0),.1,2,.029)
        b.flush()

# ------ Fire main and connections on the north wall.

def valve_hand(b,x,y,z,r):
    b.rod('soot',(x,y,z),(x,y-.496,z),r*.22,10)
    b.rod('iron',(x,y-.411,z),(x,y-.503,z),r*.32,8)
    b.tube('pipe',[(x+r*cos(tau*i/27),y-.48,z+r*sin(tau*i/27)) for i in range(28)],r*.092,7)
    for j in range(4):
        a=j*pi*.5+.36
        b.rod('prime',(x,y-.455,z),(x+r*cos(a),y-.481,z+r*sin(a)),.022,7)
    b.rod('galv',(x,y-.497,z),(x,y-.53,z),.048,6)

def dogleg(a,dist=.245):
    # Radiused pipe bends with straight tails.
    pts=list(map(V,a))
    res=[pts[0]]
    for i in range(1,len(pts)-1):
        c=pts[i]
        a=c+(pts[i-1]-c).normalized()*dist
        b=c+(pts[i+1]-c).normalized()*dist
        for j in range(6):
            t=j/5.
            res.append(a*((1-t)**2)+c*(2*t*(1-t))+b*t*t)
    return res+[pts[-1]]

def pipe_fittings(b,x,u,y,z,r,idx):
    direction=1 if u>x else -1
    b.tube('pipe',dogleg([(x,y,Z),(x,y,z),(u,y,z),(u,y,33.46)],r*1.95),r,12)
    for a,t in ((x,1),(u,-1)):
        for v in (-.08,.065):
            q=a+direction*t*.51+v
            b.rod('prime',(q-.052,y,z),(q+.052,y,z),r+.035,10)
        h=z-.47*t
        b.rod('iron',(a,y,h-.04),(a,y,h+.07),r+.055,12)
        b.rod('steel',(a,y,h+.07),(a,y,h+.095),r+.03,12)
    mid=(x+u)/2
    b.box('iron',(mid,23.27,z),(.156,1.14,.106))
    b.rod('iron',(mid-.08,y,z),(mid+.08,y,z),r+.023,10)
    # Sleeve and a dark projecting valve; none on the proof sightline.
    if idx in (0,2,4):
        a=x-(1 if x>u else -1)*1.21
        b.rod('prime',(a-.205,y,z),(a+.205,y,z),r*1.27,12)
        for t in SIDE:
            w=a+t*.226
            b.rod('iron',(w-.038,y,z),(w+.038,y,z),r*1.68,14)
            for j in range(6):
                phi=j*tau/6
                bolts(b,(w+t*.034,y+r*1.37*cos(phi),z+r*1.37*sin(phi)),(t,0,0),(0,0,1),0,1,.027)
        valve_hand(b,a,y,z,.239)
    for h in (z-.62,z-.82):
        b.rod('lining' if idx%2 else 'web',(x,y,h-.029),(x,y,h+.028),r+.005,12)

def stair_joints():
    b=Batch('Stairwork')
    for x,z,start in ((-23,8.6,True),(-17.3,11.2,False),(-15.05,11.2,True),
                  (-24.62,16.4,False),(12.7,16.4,True),(22.22,21.6,False)):
        for s in SIDE:
            px=x+.71*s
            b.box('stringer',(px,16.67,z-.43),(.263,.287,.51))
            b.box('iron',(px,16.67,z-.72),(.236,.224,.093))
            bolts(b,(px,16.516,z-.593),(0,-1,0),(0,0,1),.257,2,.031)
            # triangulated unloading on the stanchions
            b.beam('steel',(px,16.67,z-1.46),(px,17.85,z-.325),.127,.156)
            b.box('soot',(px,16.67,Z+.14),(.29,.27,.28))
            b.box('iron',(px,16.67,Z+.062),(.44,.43,.116))
            b.box('iron',(px,16.67,z+.083),(.12,.12,.264))
            for h in (1.07,.5):
                b.rod('steel',(px,16.64,z+h),(px,18.05,z+h),.032,7)
            b.rod('iron',(px,18.05,z),(px,18.05,z+1.07),.031,7)
        b.box('iron',(x,16.614,z-.331),(1.59,.142,.318))
        b.box('steel',(x,16.591,z-.487),(1.63,.246,.065))
    for j,(x,z) in enumerate(((13.5,16.4),(21.42,21.6))):
        for v in (18.08,19.46):
            b.box('iron',(x,v,z+.062),(.128,.128,.258))
            b.tube('grip',dogleg([(x,v,z+1.14),(x+(-1,1)[j]*.284,v,z+1.14),
                               (x+(-1,1)[j]*.284,v,z+.49)],.127),.034,8)
        for t in (-1,1):
            b.box('stringer',(x+.186*t,18.038,z-.085),(.201,.082,.25))
    for k in range(29):
        t=(k+.53)/30
        h=16.4+5.2*t
        x=13.5+7.92*t
        b.rod('galv',(x,18.036,h-.06),(x,17.995,h-.06),.035,6)
        if k%5==0:
            b.rod('steel',(x-.14,18.08,h-.22),(x-.14,18.08,h+.234),.043,8)
    b.flush()

def north_fixings():
    b=Batch('North girder joints')
    o=Batch('Rail bosses')
    for j,z in enumerate(LEVELS):
        end=(-7.6,15.5,27.8)[j]
        for x in [i for i in TRUSSES if i<end]:
            for y,depth in ((20.2,.32),(22.88,.37)):
                b.box('iron',(x,y,z-.307),(.65,.164,.476))
                for t in SIDE:
                    b.box('stringer',(x+t*.168,y-.111,z-.31),(.086,.19,.481))
                    bolts(o,(x+t*.252,y-.084,z-.466),(0,-1,0),(0,0,1),.151,3,.031)
            b.box('iron',(x,22.881,z-2.18),(.641,.249,.86))
            for t in SIDE:
                bolts(o,(x+t*.241,22.752,z-2.43),(0,-1,0),(0,0,1),.215,3,.039)
                b.box('stringer',(x+t*.335,22.935,z-2.12),(.077,.216,.994))
            b.box('iron',(x,22.855,z+1.27),(.887,.288,.231))
        for k in range(int((end+26.15)/1.932)):
            x=-26.04+k*1.932
            b.box('iron',(x,20.184,z-.32),(.073,.133,.429))
            if k%3:
                o.rod('galv',(x,20.13,z-.353),(x,20.088,z-.353),.024,7)
        # weatherproof unions and drip loop at each lit ladder
        for x in ((-23.81,-15.04),(-16.21,3.17,10.26),(7.11,16.92))[j]:
            b.box('soot',(x,20.124,z-.316),(.63,.281,.415))
            b.box('iron',(x,19.973,z-.304),(.588,.086,.359))
            for t in SIDE:
                bolts(o,(x+t*.231,19.934,z-.418),(0,-1,0),(0,0,1),.218,2,.025)
                o.rod('steel',(x-.368,20.126,z-.336+t*.084),(x-.287,20.126,z-.336+t*.084),.054,8)
                # Cables take a drip loop and turn through the outer flange.
                run=1.41+.39*math.sin(x*1.37+t*.136)+.086*t
                dip=.059+.043*math.cos(x*3.33+t*.21)
                path=[]
                for k in range(14):
                    f=k/13
                    path.append((x-.31-(run-.31)*f,20.127-.052*sin(pi*f),
                                 z-.322+t*.082-dip*sin(pi*f)**2))
                u=x-run
                h=z-.322+t*.082
                path.extend([(u-.048,20.136,h),(u-.092,20.176,h),(u-.105,20.239,h)])
                o.tube('jet',path,.027,8)
                o.rod('iron',(u-.104,20.171,h),(u-.104,20.234,h),.062,9)
                o.rod('galv',(u-.104,20.162,h),(u-.104,20.179,h),.041,8)
    b.flush(.007)
    o.flush()

def switchgear():
    """One maintained corner at the stair landing. Connections gather at the pier."""
    b=Batch('Stair isolation')
    x,y,z=13,22.843,18.066
    b.box('soot',(x,y-.065,z),(1.32,.41,1.917))
    b.box('stringer',(x,y-.379,z),(1.209,.27,1.79))
    b.box('iron',(x,y-.465,z+.911),(1.419,.51,.121))
    for s in SIDE:
        xx=x+.286*s
        b.box('steel',(xx,y-.527,z),(.552,.081,1.692))
        b.box('jet',(xx-.16*s,y-.591,z-.054),(.065,.062,.296))
        b.box('galv',(xx-.162*s,y-.613,z+.043),(.052,.052,.129))
        for k in range(5):
            b.box('iron',(xx,y-.582,z-.469-.053*k),(.378,.04,.029))
    b.box('stain',(x-.263,y-.576,z+.539),(.387,.026,.326))
    b.box('lining',(x-.264,y-.597,z+.541),(.331,.022,.274))
    for j in range(3):
        xx=x+(j-1)*.30
        b.rod('iron',(xx,y-.363,z-1.097),(xx,y-.363,z-.832),.097,8)
        b.tube('jet',dogleg([(xx,y-.36,z-1.031),(xx,y-.38,z-1.326-j*.134),
            (x-.841-j*.121,y-.38,z-1.326-j*.134),(x-.841-j*.121,y-.38,15.554),
            (x-.841-j*.121,21.909,15.5)],.151),.044,9)
    b.flush(.008)

def roof_lights(b):
    """Sealed north lights. The only opening to weather remains the central throat.
    Short return pieces beside each run carry hatch surrounds and rain curbs."""
    a,c=7.42,11.78
    for s in SIDE:
        y=(a+c)/2*s
        b.box('zinc',(0,s*(a+DY)*.5,TOP-.28),(2*X,a-DY,.38))
        b.box('zinc',(0,s*(Y+c)*.5,TOP-.28),(2*X,Y-c,.38))
        b.box('zinc',(s*(X+DX)/2,0,TOP-.28),(X-DX,2*DY,.38))
        for t in SIDE:
            b.box('zinc',(t*(X+19.2)/2,y,TOP-.28),(X-19.2,c-a,.38))
            b.box('iron',(t*19.21,y,TOP-.31),(.26,c-a,.54))
            b.box('iron',(0,y+t*(c-a)*.5,TOP-.341),(38.62,.23,.537))
        for j in range(24):
            x=-19.2+1.6*(j+.5)
            b.add('skylight',[(x+i*.8,y+h*(c-a)*.5,TOP-.17) for i,h in
                               ((-1,-1),(1,-1),(1,1),(-1,1))],[(0,1,2,3)])
            b.box('stringer',(x-.8,y,TOP-.213),(.097,c-a,.37))
        b.box('steel',(0,y,TOP-.197),(38.4,.123,.23))

def daylight_material():
    m=mat('skylight','#7f8d91',.21,.49)
    nt=m.node_tree
    mix=nt.nodes.new('ShaderNodeMixShader')
    mix.inputs[0].default_value=.69
    tr=nt.nodes.new('ShaderNodeBsdfTransparent')
    tr.inputs[0].default_value=(.78,.855,.96,1)
    nt.links.new(craft.principled(m).outputs[0],mix.inputs[1])
    nt.links.new(tr.outputs[0],mix.inputs[2])
    nt.links.new(mix.outputs[0],nt.nodes.get('Material Output').inputs[0])

def exhaust_blades(wheel):
    """Form closed cambered blades with a weld crease. One new galvanized foil."""
    for i in range(FAN_BLADES):
        a=tau*i/FAN_BLADES
        def pos(f,g,s):
            angle=a+.182*f*f
            width=.127+.193*(sin(f*pi*.77)**.54)
            if f>.92:width-=.043*((f-.92)/.08)**2
            sweep=width*g
            r=.284+1.61*f-.018*g*g
            pitch=g*(.105-.071*f)+.043*(1-g*g)+s*.008
            return (pitch,r*cos(angle)-sweep*sin(angle),r*sin(angle)+sweep*cos(angle))
        n=18
        m=6
        verts=[pos(j/n,k*2/m-1,s) for s in SIDE for j in range(n+1) for k in range(m+1)]
        faces=[]
        offset=(n+1)*(m+1)
        for j in range(n):
            for k in range(m):
                t=j*(m+1)+k
                f=(t,t+1,t+m+2,t+m+1)
                faces.extend((f,tuple(u+offset for u in reversed(f))))
        wheel.add('iron' if i==2 else 'soot',verts,faces,[True]*len(faces))
        edges=[]
        for j in range(n):
            t=j*(m+1)
            for k in (0,m):
                p=t+k
                edges.append((p,p+offset,p+offset+m+1,p+m+1))
        for k in range(m):
            p=n*(m+1)+k
            edges.append((p,p+offset,p+offset+1,p+1))
        wheel.add('steel',verts,edges)
        # Uneven remnants of old tip paint, interrupted at the replacement foil.
        upper=1.51
        tint=('chalk','grip','fresh','grip','grip')[i]
        for k in range(10):
            for j in range(2):
                if (i*7+k*3+j*13)%17==0:continue
                frac=.855+j*.051
                left=k*.2-.995
                wheel.add(tint,[pos(f,g,upper) for f,g in ((frac,left),(frac+.051,left),
                        (frac+.051,left+.197),(frac,left+.197))],[(0,1,2,3)])
        wheel.tube('stringer',[pos(j/n,-.37,1) for j in range(1,n)],.014,6)
        for t in (-.44,.44):
            p=V(pos(.113,t,1))
            wheel.rod('galv',p,p+V((.034,0,0)),.024,7)
    wheel.rod('jet',(-.156,0,0),(.175,0,0),.455,32)
    for j in range(12):
        a=j*tau/12
        y,z=.392*cos(a),.392*sin(a)
        wheel.rod('galv',(.163,y,z),(.209,y,z),.029,6)

def rolled_cover():
    b=Batch('Motor hood')
    x,y,z=base.FAN
    # Sill angles, the drain gland and the hinge row at the louvre.
    for t in SIDE:
        b.box('iron',(x+.19,y+t*2.115,z),(.14,.063,4.18))
        for j in range(9):
            b.box('galv',(x+.292,y+t*2.087,z+(j-4)*.447),(.065,.162,.121))
            b.rod('iron',(x+.32,y+t*2.087,z+(j-4)*.447),(x+.373,y+t*2.087,z+(j-4)*.447),.036,8)
    for j in range(5):
        b.rod('iron',(x+.408+j*.036,y,z),(x+.431+j*.036,y,z),.244,18)
    b.box('iron',(x+.235,y+2.695,z+1.331),(.931,.752,.085))
    b.box('galv',(x+.64,y+2.706,z+.968),(.023,.376,.184))
    b.box('soot',(x+.653,y+2.661,z+.97),(.012,.115,.113))
    for k in range(2):b.box('jet',(x+.654,y+2.802,z+.935+k*.054),(.015,.145,.018))
    b.rod('jet',(x+.381,y+2.652,z+.055),(x+.381,y+2.652,z+.296),.074,12)
    b.tube('jet',dogleg([(x+.381,y+2.652,z+.168),(x+.381,y+2.652,z-.591),
               (x+.381,y+3.223,z-.591),(x+.381,y+3.223,z-1.373),
               (x+.494,y+4.06,z-1.373)],.142),.041,8)
    b.flush()

def latch_bearings():
    b=Batch('End carriage caps')
    for s in SIDE:
        q=(-X+1.74,BAY*s+.60*s,HEAD+.68)
        x,y,z=q
        b.rod('soot',(x-.04,y,z),(x+.075,y,z),.218,18)
        b.rod('iron',(x+.068,y,z),(x+.104,y,z),.135,14)
        b.rod('jet',(x+.097,y,z),(x+.136,y,z),.077,6)
        for k in range(6):
            t=tau*k/6+.23
            a,bz=y+.266*cos(t),z+.266*sin(t)
            b.rod('iron',(x-.072,a,bz),(x-.022,a,bz),.036,7)
        for t in SIDE:
            b.box('stringer',(-X+1.56,y+.574*t,z),(.102,.107,1))
            for j in range(4):
                b.rod('iron',(-X+1.597,y+.58*t,z-.362+j*.237),(-X+1.64,y+.58*t,z-.362+j*.237),.033,7)
        b.box('iron',(x-.278,y,z+.563),(.689,1.5,.087))
        b.box('soot',(x+.044,y,z+.475),(.076,1.5,.131))
    b.flush()

def lap_seams():
    # Rows fasten through the valleys to actual horizontal girts. Break at the posts.
    rng=random.Random(SEED+541)
    b=Batch('Rib screws and lap seals')
    n=round((2*X)/.32)
    pitch=(2*X)/n
    for j in range(1,n-1):
        x=-X+(j+.258)*pitch
        if min(abs(x-p) for p in TRUSSES)<.46:continue
        if j%3==0:
            b.box('iron',(x-.053,Y-.131,16.18),(.041,.032,20.07))
            if 65<j<156:
                b.box('steel',(x-.032,Y-.15,16.18),(.014,.014,20.07))
                for h in (7.02,9.3,12.55,16.06,19.38,23.92):
                    z=h+rng.uniform(-.045,.045)
                    b.rod(rng.choice(('steel','iron','stain','galv')),(x-.052,Y-.142,z),(x-.052,Y-.166,z),.026,6)
        for h in (10.3,14.6,18.86,22.1,25.63):
            if j%2==1 and j%5:continue
            if rng.random()<.043:continue
            y=Y-.312
            z=h+rng.uniform(-.016,.016)
            b.rod('iron',(x,y+.009,z),(x,y-.013,z),.041,7)
            b.rod('steel' if rng.random()>.23 else 'stain',(x,y-.011,z),(x,y-.039,z),.025,6)
    b.flush()

def chipped_stages():
    """Localized scuffs where the guide bars retract and the platform bottoms meet pins."""
    b=Batch('Traces on the running shoes')
    rng=random.Random(SEED+202)
    for z,inner,half in STAGES[:2]:
        for s in SIDE:
            for t in SIDE:
                y=t*half*.49
                for j in range(34):
                    x=s*rng.uniform(6.72,12.48)
                    yy=y+rng.uniform(-.09,.09)
                    b.box(rng.choice(('grease','iron','drag')),(x,yy,z-.6571),(
                        rng.uniform(.169,.61),rng.uniform(.005,.019),.001), (0,0,rng.uniform(-.015,.015)))
                for j in range(14):
                    pos=V((s*6.291,y+rng.uniform(-.15,.15),z-.301+rng.uniform(-.047,.014)))
                    b.box(rng.choice(('prime','lip','iron')),pos,(.003,rng.uniform(.012,.07),rng.uniform(.007,.024)))
                for j in range(4):
                    x=inner+1.9+j*(10.94-inner)/3
                    b.box('iron',(s*x,t*half,z-.515),(.17,.31,.155))
                    bolts(b,(s*x,t*half-.084,z-.593),(0,0,-1),(0,1,0),.16,2,.034)
    b.flush()

def pit_dirt():
    # Exposed edges of the embedded thresholds have been kissed by more than one fork.
    rng=random.Random(SEED+19)
    b=Batch('Fork strikes')
    for s in SIDE:
        for cx in (-4.62,-2.6,-2.43,-2.02,1.47,1.67,4.08):
            for j in range(rng.randrange(7,24)):
                x=cx+rng.uniform(-.185,.197)
                y=s*(DY+rng.uniform(.064,.203))
                m=rng.choice(('stain','jet','grease','drag','iron'))
                b.box(m,(x,y,Z+.0065+.00001*j),(rng.uniform(.003,.017),
                      rng.uniform(.023,.105),.0007),(0,0,rng.uniform(-.25,.34)))
            for j in range(rng.randrange(4,13)):
                x=cx+rng.uniform(-.254,.256)
                y=s*(DY+.026)
                b.box(rng.choice(('iron','grease','prime')),(x,y,Z+.0115+.000012*j),(
                    rng.uniform(.004,.035),rng.uniform(.007,.04),.00065),(0,0,rng.uniform(-.25,.34)))
    b.flush()


def threshold():
    """Wheel channel and bolted bronze guides into the side pockets. Leave the
    equator strip intact through the sill."""
    b=Batch('Door runner')
    rng=random.Random(SEED+42)
    x=-X+.762
    for s in SIDE:
        # Flush steel guide rails either side of the dark wheel groove.
        for j in range(8):
            lo=.169+j*1.456
            y=(lo+.717)*s
            b.box('grease',(x,y,Z-.003),(.43,1.453,.011))
            for t in SIDE:
                b.box('iron',(x+t*.138,y,Z+.0025),(.142,1.434,.0057))
                b.box('galv' if j!=6 else 'drag',(x+t*.079,y,Z+.004),(.041,1.417,.0067))
                for i in SIDE:
                    u,v=x+t*.162,y+i*.58
                    b.rod('soot',(u,v,Z+.004),(u,v,Z+.0068),.037,9)
                    b.rod('steel',(u,v,Z+.006),(u,v,Z+.0092),.021,6)
            for i in range(rng.randint(7,12)):
                y0=y+rng.uniform(-.69,.69)
                x0=x+rng.choice(SIDE)*rng.uniform(.087,.19)
                b.box(rng.choice(('drag','prime','lip')),(x0,y0,Z+.0064),
                      (.066,rng.uniform(.009,.03),.0016),(0,0,rng.uniform(-.27,.24)))
    b.flush()

def panel_scuffs():
    """Light rub and gravity streaks sit on bolt heads and drain channels."""
    b=Batch('Paint below the ferrules')
    rng=random.Random(SEED+27)
    for z,stop in zip(LEVELS,(-7.6,15.5,27.8)):
        for x in TRUSSES:
            if x>stop:continue
            for t in SIDE:
                for k in range(4):
                    px=x+t*.252+rng.uniform(-.025,.025)
                    h=z-.163
                    w=rng.uniform(.005,.019)
                    v=[(px-w,20.115-k*.0003,h),(px+w,20.115-k*.0003,h),
                       (px+.004,20.115-k*.0003,h-rng.uniform(.131,.34))]
                    b.add('stain' if k%2 else 'soot',v,[(0,1,2)])
        for x in (2.23,4.12,9.41,11.34,12.96):
            if x>stop or any(lo-.7<x<hi+.7 for lo,hi in WALK_BREAKS[LEVELS.index(z)]):continue
            for j in range(18):
                # missing paint on the rail of the landing and exposed toe flange
                dx=rng.uniform(-.704,.704)
                b.box(rng.choice(('iron','lip','stain','soot')),(x+dx,20.143,z-.564+rng.uniform(-.019,.019)),
                      (rng.uniform(.012,.081),.004,rng.uniform(.007,.017)))
                if j%3==0:b.rod('galv',(x+dx,20.29,z+1.09),(x+dx+.061,20.29,z+1.09),.034,8)
    b.flush()

def build():
    global C
    C=bpy.data.collections.new('HALL')
    bpy.context.scene.collection.children.link(C)
    M.clear()
    surfaces()
    floor_finish()
    slabs()
    stamp()
    drag_marks()
    drain_grates()
    water()
    pit_edge()
    lashings()
    for axis in (0,1):
        for s in SIDE: wall(axis,s)
    facade()
    smudged_glass()
    weathering()
    shutter()
    freight_doors()
    former_cabinet()
    fan_details()
    walk_spot()
    extractor()
    lights()
    trusses()
    platforms()
    carriage_details()
    web_stiffeners()
    galleries()
    stairs()
    north_fixings()
    stair_joints()
    switchgear()
    pendants()
    services()
    latch_bearings()
    lap_seams()
    rust_blooms()
    chipped_stages()
    pit_dirt()
    threshold()
    panel_scuffs()
    west_end_covers()
    service_wall()
    walk_tools()
    latitude_wear()
    traffic()
    drips()
    rain_gate()
    dock_station()
    storm_services()
    feed_ends()


def salt_pan(m):
    """Driven salt spray dies away just above the upstand. Vertical bleeds
    collect above and below joints at the shelf angles."""
    nt=m.node_tree
    p=craft.principled(m)
    geo=nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    sep=nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(geo,sep.inputs[0])
    mapped=nt.nodes.new('ShaderNodeMapping')
    nt.links.new(geo,mapped.inputs[0])
    mapped.inputs['Scale'].default_value=(5.8,3.,.38)
    run=craft._noise(nt,1,3,coords=mapped.outputs[0]).outputs[0]
    salt=craft._noise(nt,6.5,3.2,coords=geo).outputs[0]
    def op(o,a,b,limit=False):return craft._math(nt,o,a,b,clamp=limit)
    foot=op('MULTIPLY',op('SUBTRACT',op('ADD',6.47,salt),sep.outputs[2]),1.56,True)
    oxide=op('MULTIPLY',op('SUBTRACT',run,.516),4.7,True)
    base=craft._source(nt,p.inputs['Base Color'])
    old=craft._mix_color(nt,op('MULTIPLY',oxide,.53),base,shared.linear('#3e3530'))
    nt.links.new(craft._mix_color(nt,op('MULTIPLY',foot,.87),old,shared.linear('#23211e')),p.inputs['Base Color'])
    nt.links.new(op('ADD',craft._source(nt,p.inputs['Roughness'],'VALUE'),op('MULTIPLY',oxide,.26),True),p.inputs['Roughness'])

def rust_blooms():
    """Iron discolouration on the aluminium below failing girt screws."""
    b=Batch('Bleeding girt screws')
    rng=random.Random(SEED+879)
    pitch=X*2/round(X*2/.32)
    for j,h in ((82,10.3),(86,10.3),(88,14.6),(90,14.6),(92,10.3),(74,22.1),
                (78,22.1),(84,22.1),(88,18.86),(94,22.1),(96,14.6),(100,14.6),
                (104,18.86),(110,25.63),(114,18.86),(120,25.63),(122,14.6),
                (124,18.86),(132,14.6),(134,22.1),(142,22.1),(144,25.63),(146,18.86)):
        x=-X+(j+.258)*pitch
        a=rng.uniform(.39,2.)
        # One fleck behind the washer, two or three dried trails on the flat.
        for k in range(5):
            dz=.102 if k==0 else a*rng.uniform(.25,1.)
            y=Y-.3161 if k==0 else Y-.122-.00042*k
            u=x if k==0 else x+rng.uniform(-.042,.042)
            w=.045 if k==0 else rng.uniform(.005,.023)
            h0=h+.008 if k==0 else h-.096
            v=[]
            for i in range(12):
                t=i/11
                px=u+rng.uniform(-.006,.006)+sin(t*4)*.009
                width=(1-t*.96)*w*rng.uniform(.6,1.39)
                v.extend([(px+s*width,y,h0-t*dz) for s in SIDE])
            b.add(rng.choice(('stain','rust','prime','soot')),v,[(i,i+1,i+3,i+2) for i in range(0,22,2)])
    b.flush()


def west_end_covers():
    # Reinforce the cut end of the inspection platform. A dark rubber cord
    # and its paired ferrules hang below the rear of the shuttle.
    z,inner,half=STAGES[0]
    x=-inner
    b=Batch('D nose splice')
    f=Batch('D nose fittings')
    for side in SIDE:
        y=side*1.892
        b.box('iron',(x+.03,y,z-.285),(.059,.294,.469))
        b.box('steel',(x+.062,y,z-.287),(.042,.168,.458))
        b.box('galv',(x+.078,y,z-.431),(.048,.284,.055))
        for t in SIDE:
            bolts(f,(x+.086,y+t*.056,z-.161),(1,0,0),(0,0,-1),.191,2,.026)
        b.box('soot',(x+.013,y*.572,z-.32),(.052,.091,.31))
        b.box('stringer',(x+.026,y*.564,z-.30),(.072,.085,.336))
        b.box('steel',(x+.013,y*.598,z-.172),(.043,.077,.209))
        for k in range(4):
            h=z-.152-.088*k
            bolts(f,(x+.002,side*.684,h),(1,0,0),(0,1,0),.16,2,.022)
        # Compensating turn on the hydraulic pair just below the deck edge.
        yy=side*half*.49
        for i in SIDE:
            px=-6.304
            f.rod('galv',(px,yy+i*.104,z-.341),(px+.05,yy+i*.104,z-.341),.029,6)
        for k in range(6):
            xx=-9.24-(13.1-inner-2.15)*k/5
            b.box('stringer',(xx,side*2.835,z-.421),(.28,.432,.052))
            for t in SIDE:
                bolts(f,(xx,side*2.835+t*.148,z-.446),(0,0,-1),(0,0,1),0,1,.033)
    b.box('steel',(-13.0,0,20.915),(.957,11.97,.086))
    for y in (-5.71,-4.08,-2.234,1.3,3.19,5.7):
        b.box('iron',(-12.59,y,21.202),(.196,.105,.582))
        b.box('iron',(-12.552,y,21.166),(.211,.373,.243))
        for k in SIDE:
            bolts(f,(-12.446,y+k*.098,21.15),(1,0,0),(0,0,1),.11,2,.035)
    b.box('soot',(-11.83,3.38,21.522),(1.14,.624,.498))
    b.box('stringer',(-11.83,3.38,21.246),(1.21,.694,.069))
    for j in range(2):
        path=[]
        for k in range(22):
            t=k/21
            path.append((-11.53+t*2.58,3.283+j*.207+sin(t*pi)*.052,
                         21.23+.5*t-(.624-.19*j)*sin(pi*t)**.67))
        f.tube('jet',path,.043-.009*j,8)
        f.rod('iron',path[0],V(path[0])+V((0,0,-.136)),.09,8)
        f.rod('galv',V(path[0])+V((0,0,-.057)),V(path[0])+V((0,0,-.093)),.095,8)
    b.flush(.008)
    f.flush()
    d=Batch('D skid scars and wash')
    rng=random.Random(SEED-35)
    for a in (-1.96,-1.11,-.73,.72,1.76,1.907):
        h=rng.uniform(.127,.394)
        for j in range(9):
            px=x+.004+j*.00014
            u=a+rng.uniform(-.116,.116)
            v=z-.054
            r=rng.uniform(.002,.012)
            d.add(rng.choice(('stain','iron','panel','galv')),
                [(px,u-r,v),(px,u+r,v),(px,u+.013,v-h*rng.random())],[(0,1,2)])
    for a in (-1.91,-1.17,-.318,.44,.981,1.874):
        for k in range(14):
            y=a+rng.uniform(-.237,.172)
            d.box(rng.choice(('prime','galv','iron','stain')),(x+.045,y,z-.541+rng.uniform(-.011,.014)),
                 (.002,rng.uniform(.009,.091),rng.uniform(.008,.024)),(rng.uniform(-.24,.24),0,0))
    d.flush()

def service_wall():
    b=Batch('Conduit bank')
    # Two conduit banks, tying the vertical feeders into the gallery trunk.
    for idx,(cx,low,high) in enumerate(((-2.63,6.17,22.4),(11.18,11.1,25.62))):
        y=23.36
        for k,(r,m) in enumerate(((.048,'steel'),(.073,'iron'),(.035,'prime'))):
            x=cx+k*.185
            b.tube(m,dogleg([(x,y,low),(x,y,high-.184*k),
                (x+1.11+.068*k,y,high-.184*k),(x+1.11+.068*k,22.42,high-.184*k)],.238),r,8)
            for h in (7.,10.38,14.63,18.9,21.4,24.72):
                if h<low or h>high-.7:continue
                b.rod('iron',(x,y,h-.04),(x,y,h+.04),r+.028,8)
                if not k:b.box('steel',(cx+.169,y+.168,h),(.682,.289,.076))
        for h in ((8.61,17.88) if not idx else (18.52,)):
            b.box('iron',(cx+.17,y-.089,h),(.72,.363,.889))
            b.box('stringer',(cx+.17,y-.278,h),(.651,.092,.795))
            b.box('soot',(cx+.188,y-.334,h+.159),(.311,.038,.152))
            for t in SIDE:bolts(b,(cx+.17+.262*t,y-.327,h-.313),(0,-1,0),(0,0,1),.624,2,.029)
            b.box('galv',(cx+.193,y-.356,h+.171),(.228,.019,.057))
            for k in range(4):
                b.box('soot',(cx+.11,y-.329,h-.115-k*.046),(.361,.034,.021))
    for a,q,h in ((-6.34,-.45,20.63),(2.06,6.44,20.61),(6.45,13.03,20.62),(9.92,12.7,15.47)):
        for j in range(3):
            y=20.564+.044*j
            dip=.25+.127*(1+sin(a*j+q))+.151*j
            cord=[(a+(q-a)*k/12,y+.17*sin(k*pi/12),h-dip*sin(k*pi/12)**.95) for k in range(13)]
            b.tube(('soot','jet','prime')[j],cord,.029 if j==2 else .037,6)
        for x in (a,q):
            b.box('iron',(x,20.605,h+.268),(.176,.28,.654))
            b.box('galv',(x,20.599,h+.04),(.215,.295,.067))
    b.flush()

def hose_hook(pt,r,seed,matname='jet',turn=0):
    # Hoses carried by the rounded saddle. Three turns, the loose end
    # and its union hang irregularly below the last loop.
    b=Batch('Hose on saddle')
    rng=random.Random(SEED+seed)
    path=[]
    for j in range(73):
        t=j*tau/24
        q=r*(1+.062*sin(t*1.5+.31)+.033*sin(t*1.21))
        path.append((q*sin(t)+.061*sin(t*.384),-.029-j*.0032+.015*cos(t*2),q*1.14*(cos(t)-1)))
    end=path[-1]
    for j in range(1,14):
        t=pi*j/13
        path.append((end[0]+r*sin(t*.61),end[1]-.04*sin(t),r*1.41*(cos(t)-1)))
    b.tube(matname,path,.032,6)
    x,y,z=path[-1]
    for m,d,l,rad in (('iron',.03,.13,.059),('galv',-.04,.042,.054),('grip',-.077,.061,.048)):
        b.rod(m,(x,y,z+d),(x,y,z+d+l),rad,8)
    for k in (2,24,49):
        b.rod(rng.choice(('grip','iron','galv')),path[k],path[k+1],.037,8)
    b.box('iron',(0,-.126,-.082),(.205,.378,.077))
    b.box('steel',(0,-.3,-.027),(.198,.059,.157))
    o=b.flush()
    o.location=pt
    o.rotation_euler.z=turn
    return o

def walk_tools():
    # Mount the gear at uprights, keeping crossing points and stairways open.
    b=Batch('Rail safety stations')
    for k,(x,z) in enumerate(((-1.87,21.6),(5.65,16.4),(12.18,21.6))):
        y=20.18
        b.box('iron',(x,y,z+.649),(.18,.24,1.23))
        b.box('stringer',(x,y-.13,z+.62),(.412,.076,.929))
        b.box('prime',(x,y-.147,z+1.245),(.377,.052,.252))
        b.box('chalk',(x,y-.182,z+1.248),(.132,.024,.056))
        b.rod('pipe',(x,y-.261,z+.194),(x,y-.261,z+.978),.127,12)
        for matn,h,r,d in (('jet',.207,.135,.052),('iron',.47,.132,.073),('prime',.956,.102,.052),
                           ('galv',.999,.056,.077),('chalk',.752,.137,.123)):
            b.rod(matn,(x,y-.261,z+h),(x,y-.261,z+h+d),r,10)
        b.box('jet',(x+.06,y-.27,z+1.08),(.215,.081,.048),(0,.164,0))
        b.tube('jet',[(x-.025,y-.27,z+1.055),(x-.108,y-.271,z+1.066),
            (x-.187,y-.253,z+.94),(x-.169,y-.29,z+.476)],.018,6)
    for x,z,r,seed in ((-4.79,21.6,.356,1),(4.26,16.4,.328,2),(10.77,21.6,.419,3)):
        b.box('steel',(x,20.242,z+.763),(.123,.185,.756))
        hose_hook((x,20.143,z+1.12),r,seed,'jet' if seed!=1 else 'prime')
    # Splice shoes below two repaired runs, plus a dull chalked rail cap.
    for x,z in ((-5.01,21.6),(3.64,16.4),(8.42,16.4),(9.86,21.6)):
        b.box('stringer',(x,20.26,z+.671),(.068,.108,.931))
        b.box('steel',(x,20.172,z+.271),(.174,.095,.496))
        bolts(b,(x,20.118,z+.161),(0,-1,0),(0,0,1),.228,2,.036)
        b.rod('grip' if x<3 else 'galv',(x-.54,20.29,z+1.09),(x+.225,20.29,z+1.09),.045,8)
        for u in (x-.54,x+.225):
            b.rod('iron',(u-.025,20.29,z+1.09),(u+.025,20.29,z+1.09),.053,8)
    b.flush()
    for i,(x,z) in enumerate(((-3.21,21.6),(5.92,21.6),(7.38,16.4))):
        # Both ends fixed to a pair of clamp eyes on the same pivot line.
        a=Batch('Slack return loop')
        for j in range(2):
            w=.36+j*.035
            path=[]
            for k in range(25):
                t=k/24
                path.append((-w*cos(pi*t),-.055*j-.044*sin(t*pi),-(1.15+.21*i+.14*j)*sin(t*pi)))
            a.tube('jet' if not j else 'iron',path,.029-.005*j,7)
            for t in SIDE:
                a.rod('steel',(w*t,-.055*j,0),(w*t,-.055*j,-.112),.057,8)
                a.rod('iron',(w*t,-.055*j,-.083),(w*t,.124,-.083),.041,7)
        a.box('stain',(.162,-.065,-1.058-.21*i),(.128,.144,.206),(0,-.26,.08))
        ob=a.flush()
        ob.location=(x,20.079,z-.329)
        ob.rotation_euler.x=-.19
        # Rusty clamps let the rubber move only in the hinge plane.
        craft.sway(ob,'rotation_euler',0,.234,13+i*3,63+i)
        ob.animation_data.action.name='HALL_Cable sway %d'%i


def latitude_wear():
    # Brass is a non-slip tread interrupted by wet caulk, relief grooves
    # and two chamfered running edges. Dirt lodges by the slotted screws.
    b=Batch('Datum plugs and caulk')
    rng=random.Random(SEED+35)
    for j in range(10):
        x=-DX-2.5*j
        for t in SIDE:
            b.box('verdigris',(x-1.25,.112*t,Z+.0043),(2.475,.012,.0017))
            b.box('burnish',(x-1.25,.102*t,Z+.006),(2.472,.009,.0018))
            for k in range(15):
                u=x-rng.uniform(.022,2.47)
                b.box(rng.choice(('iron','grease','verdigris')),(u,t*rng.uniform(.119,.148),Z+.0028+k*.000028),
                      (rng.uniform(.028,.21),rng.uniform(.008,.069),.00091),(0,0,rng.uniform(-.15,.15)))
            for p in (x-.078,x-2.422):
                b.rod('verdigris',(p,.074*t,Z+.0068),(p,.074*t,Z+.00747),.033,10)
                b.box('jet',(p,.074*t,Z+.00848),(.031,.009,.0009),(0,0,rng.uniform(-1.4,1.28)))
        # Bituminous expansion joint and machine-cut lip at each plate end.
        if j:
            b.box('grease',(x,0,Z+.0071),(.015,.231,.001))
            b.box('burnish',(x-.016,0,Z+.007),(.018,.201,.001))
    for x,width in ((-19.16,.42),(-18.81,.69),(-16.6,.64),(-12.348,.63),(-9.11,1.38),(-8.92,.48)):
        for i in range(36):
            y=rng.uniform(-.097,.097)
            b.box(rng.choice(('verdigris','burnish','grip','burnish')),(x+width*rng.uniform(-.5,.5),y,Z+.0077+i*.000008),
                  (rng.uniform(.017,.158),rng.uniform(.003,.019),.00053),(0,0,rng.uniform(-.387,.205)))
    b.flush()
    # Short bright registration marks to either side of the station,
    # sheared by boots. Both stay inside the width of the brass insert.
    b=Batch('Latitude witness')
    for x in (STAMP_X-1.262,STAMP_X+.834):
        for t in SIDE:
            for j in range(3):
                b.box('grease',(x+t*j*.084,.071*t,Z+.0081),(.028,.058,.00101))
        b.box('burnish',(x+.022,0,Z+.0081),(.025,.154,.00103))
    b.flush()
    # A darker, oil-filled punch keeps the grazing reflection off the characters.
    dark=mat('engraved','#1d1710',.08,.83)
    craft.principled(dark).inputs['Specular IOR Level'].default_value=.087
    C.objects['HALL_Neptune punch'].data.materials[0]=dark

def traffic():
    # Fine broken sled scores continue across the seam. The deck is clear
    # for the cradle and the tug lane. No loose items in the working aisle.
    b=Batch('Broken caster tracks')
    rng=random.Random(SEED+4101)
    for k,c,r in (('tread','#23282a',.488),('swipe','#46535c',.264),('plating','#636b6c',.44),
                  ('oil','#202832',.207),('mud','#373531',.616)):
        craft.vary(mat(k,c,.223,r),.014,.26,.21,4,1+len(M))
    for x,y,l,t,bend in ((-12.62,-3.38,4.1,-.06,-.068),(-13.02,-2.86,4.26,-.071,-.066),
                    (-8.34,-7.73,5.86,.235,.044),(-7.7,-7.24,5.1,.229,.046),
                    (-5.24,-8.83,5.44,-.144,-.037),(-7.33,-6.158,1.32,.745,.057),
                    (-1.95,-6.14,2.12,-.681,-.148),(-.49,-6.39,1.45,-.79,-.129),
                    (-18.3,2.,7.43,-.118,.061),(-18.3,2.65,7.49,-.113,.066),
                    (-11.44,-2.006,1.84,.524,-.05),(-9.73,-1.61,1.49,.412,-.116),
                    (1.51,-7.86,3.95,-.24,.034),(2.04,-8.21,4.23,-.28,.031)):
        for k in range(5):
            n=max(12,round(l*11))
            w=rng.uniform(.007,.033) if k else rng.uniform(.036,.058)
            off=rng.uniform(-.089,.084) if k else .0
            v=[]
            for i in range(n+1):
                u=i/n
                f=(u-.5)*l
                r=w*(sin(pi*u)**.47)*rng.uniform(.3,1.54)
                h=y+f*t+f*f*bend+off+.009*sin(4.8*f)+rng.uniform(-.004,.004)
                v.extend([(x+f,h+r*s,Z+.001+(.000102*k)) for s in SIDE])
            m='swipe' if k==0 else rng.choice(('tread','oil','mud','plating','swipe'))
            b.add(m,v,[(a,a+2,a+3,a+1) for a in range(0,2*n,2) if rng.random()<.72-.04*k])
    # Footfalls laid down beside the release, sparse broken chevrons. Wet
    # soles print in the powder and dry as they leave the open door.
    for i in range(13):
        u=-10.52+i*.687
        t=(-1)**i
        v=-4.79-.262*i+.16*t-.35*sin(.43*i)
        R=Euler((0,0,-.327-.17*cos(.47*i)+.165*t)).to_matrix()
        point=V((u,v,Z+.00272))
        for j in range(-4,5):
            if j==-1:continue
            for side in SIDE:
                if rng.random()<.118+.038*i:continue
                length=(.042 if j in (-4,4) else .059)*rng.uniform(.62,1.19)
                p=point+R@V((j*.037,.029*side,0))
                b.box(rng.choice(('tread','mud','oil','swipe')),p,(rng.uniform(.012,.029),length,.00061),
                      R@Euler((0,0,.396*side)).to_matrix())
    b.flush()
    d=Batch('Weather deck seams')
    for x in (-16.74,-8.94,-2.41,4.65):
        for y,l in ((-7.38,5.67),(-2.26,4.19)):
            if abs(x)<5 and y>-4.6:continue
            d.box('iron',(x,y,Z+.00045),(.018,l,.00062))
            for j in range(28):
                dy=rng.uniform(-l/2,l/2)
                d.box(rng.choice(('drag','jet','plating','swipe')),(x+.011,y+dy,Z+.00068+j*.000008),
                    (rng.uniform(.005,.012),rng.uniform(.026,.185),.00071))
    # Displaced rings of scuff, grease and old touchup at the eyes.
    for x,y in LASHES:
        offset=rng.random()*tau
        for k in range(33):
            a=offset+rng.gauss(.0,1.39)
            r=rng.uniform(.229,.296)
            d.box(rng.choice(('tread','oil','swipe','mud','iron')),(x+r*cos(a),y+r*sin(a),Z+.00109+k*.000024),
                (rng.uniform(.007,.062),rng.uniform(.014,.089),.0006),(0,0,a))
    d.flush()

def drips():
    # A few residual drops from wet gear. Mesh wavelets descend into
    # the surrounding sheet as they broaden. The loop resets out of sight.
    for j,(x,y,size,offset,period) in enumerate(((-10.87,-1.127,.412,3,51),(-7.77,-6.164,.295,14,69),
                       (-1.72,-8.06,.354,37,72))):
        b=Batch('Capillary wake')
        n=44
        profile=((.35,-.001),(.46,.00015),(.51,.00094),(.601,.00016),(.72,-.0003),
                  (.765,.00031),(.848,.00154),(.921,.00026),(1,-.0013))
        verts=[]
        for r,z in profile:
            for k in range(n):
                a=k*tau/n
                R=size*r*(1+.009*sin(a*7)+.018*sin(a*3+j))
                verts.append((R*cos(a),R*sin(a),z))
        b.add('glaze',verts,[(h*n+k,(h+1)*n+k,(h+1)*n+(k+1)%n,h*n+(k+1)%n)
                  for h in range(len(profile)-1) for k in range(n)],[True]*(n*(len(profile)-1)))
        ob=b.flush()
        ob.location=(x,y,Z+.0021)
        for frame,scale,depth,dh in ((0,.01,.001,-.004),(1,.089,.52,.00003),(5,.28,1.07,.00005),
                    (13,.63,.733,.00004),(20,.883,.418,.00001),(26,1,.078,-.00015),
                    (28,1.04,.04,-.003),(period-1,.01,.001,-.004),(period,.01,.001,-.004)):
            ob.scale=(scale,scale,depth)
            ob.location.z=Z+.0021+dh
            ob.keyframe_insert('scale',frame=offset+frame)
            ob.keyframe_insert('location',index=2,frame=offset+frame)
        act=ob.animation_data.action
        act.name='HALL_Drip rings %d'%j
        for fc in act.fcurves:
            fc.modifiers.new('CYCLES')
            for key in fc.keyframe_points:
                key.interpolation='LINEAR'
        drop=Batch('Falling bead')
        drop.rod('glaze',(0,0,-.012),(0,0,.008),.008,7)
        bead=drop.flush()
        bead.location=(x,y,6.)
        # From a wet foot flange, the south truss and the roof light.
        head=(21.73,30.172,33.6)[j]
        duration=math.sqrt(2*(head-Z)/9.81)
        n=math.ceil(duration*24)
        for f in (*range(-n,2),2,period-n-2,period-n):
            t=max(0.,duration+f/24)
            bead.location.z=max(Z-.24,head-4.905*t*t) if f<2 else head
            bead.scale=(1,1,1+.37*t) if -n<f<1 else (.0001,)*3
            bead.keyframe_insert('location',index=2,frame=offset+f)
            bead.keyframe_insert('scale',frame=offset+f)
        act=bead.animation_data.action
        act.name='HALL_Runoff %d'%j
        for fc in act.fcurves:
            fc.modifiers.new('CYCLES')
            for key in fc.keyframe_points:key.interpolation='LINEAR'


def rain_gate():
    # Return flange, doubler plates and the paired hoses running across
    # the exposed west beam above the extractor, seen from below.
    b=Batch('Gantry girder soles')
    g=Batch('Short pipe clips')
    for y in (-5.5,-3.66,-2.01,2.37,4.8):
        b.box('iron',(-13,y,20.851),(.839,.404,.056))
        b.box('steel',(-13,y+.011,20.816),(.878,.098,.049))
        for t in SIDE:
            bolts(g,(-13+t*.328,y-.125,20.824),(0,0,-1),(0,1,0),.248,2,.039)
    for k in (0,1):
        x=-12.85-.196*k
        g.tube(('iron','soot')[k],dogleg([(x,-5.85,21.24),(x,-5.85,20.712),(x,-3.47,20.712),
            (x,-3.241,20.502),(x,-1.618,20.502),(x,-1.618,21.025)],.119),.052,8)
        for y,z in ((-5.51,20.712),(-3.661,20.712),(-2.02,20.502)):
            g.rod('iron',(x,y-.068,z),(x,y+.066,z),.084,8)
            g.rod('galv',(x,y-.023,z),(x,y+.027,z),.093,8)
            b.box('iron',(x,y,(20.85+z)/2),(.061,.087,20.85-z))
        g.rod('steel',(-11.442,-2.25+.155*k,20.836),(-11.533,-2.25+.155*k,20.836),.094,10)
    # The older frame has been patched on three corners. Grease and
    # black oxide under the lip, rubbed metal where the hinge turns.
    x,y,z=base.FAN
    for side in SIDE:
        b.box('soot',(x+.201,y+side*2.28,z),(.178,.122,4.58))
        for t in SIDE:
            v=y+side*2.09
            h=z+t*2.13
            b.box('steel',(x+.332,v,h),(.094,.424,.28))
            for k in SIDE:
                bolts(g,(x+.379,v+.125*k,h-.062),(1,0,0),(0,0,1),.124,2,.033,'iron')
        # Drain channels crest the side plates and carry a cap flashing.
        b.box('iron',(x+.248,y+side*2.19,z+.29),(.191,.086,3.3))
        g.rod('steel',(x+.361,y+side*2.211,z-.72),(x+.361,y+side*2.211,z+.88),.034,8)
    b.box('stringer',(x+.013,y,z+2.223),(.962,4.94,.097),(0,.076,0))
    g.rod('lip',(x+.471,y-2.43,z+2.17),(x+.471,y+2.43,z+2.17),.039,9)
    b.box('soot',(x+.611,y+2.694,z+.943),(.041,.53,.27))
    b.box('chalk',(x+.637,y+2.678,z+.976),(.007,.37,.167))
    g.rod('iron',(x+.607,y+2.703,z+.213),(x+.607,y+2.703,z+.379),.083,8)
    for i in range(9):
        h=z+.452*(i-4)
        for t in SIDE:
            g.rod('galv',(x-.789, y+2.04*t,h),(x-.789, y+2.17*t,h),.061,8)
    rng=random.Random(SEED+561)
    for x0,y0,z0 in ((x+.381,y+2.11,z+2.13),(-28.232,12.056,22.23),
                     (-28.54,11.642,19.73),(-28.537,11.68,16.82),(-28.527,11.719,9.41),
                     (-28.407,11.68,8.56),(-28.397,11.76,6.78)):
        for j in range(18):
            u=y0+rng.uniform(-.11,.095)
            q=x0+j*.00021
            w=rng.uniform(.002,.021)
            h=z0+rng.uniform(-.055,.063)
            g.add(rng.choice(('rust','stain','iron','galv')),[(q,u-w,h),(q,u+w,h),
                  (q,u+.008,h-rng.uniform(.022,.21))],[(0,1,2)])
    b.flush(.006)
    g.flush()

def dock_station():
    # The hook beside the west return carries a life ring over the outline
    # of the old cabinet. A short ladder and wash bucket live below.
    for name,color,m,rough in (('buoy','#ba5431',.054,.518),('tarred','#36302a',.03,.65),
                              ('spun','#958364',.07,.714),('hose','#344542',.06,.468),
                              ('pail','#69756a',.23,.471),('handle','#936b4a',.094,.512)):
        craft.vary(mat(name,color,m,rough),.018,.3,.19,2.74,len(M))
    b=Batch('Grab rope')
    a=Batch('West return brackets')
    x,y,z=-28.451,13.988,7.797
    a.box('iron',(x-.16,y,z+.321),(.406,.237,.091))
    a.box('steel',(x+.033,y,z+.386),(.083,.166,.233))
    a.box('prime',(x-.074,y,z+.581),(.156,.161,.055))
    for t in SIDE:
        a.box('iron',(x-.137,y+t*.241,z-.332),(.392,.12,.074))
        a.box('stringer',(x+.051,y+t*.241,z-.301),(.044,.073,.129))
    p=lambda u,r,dx:(x+dx,y+r*cos(u),z+r*sin(u))
    for i in range(4):
        angle=tau*i/4+.59
        b.tube('mark',[p(angle-.196+.392*j/5,.36,0) for j in range(6)],.096,9)
        b.tube('buoy',[p(angle+.195+(pi/2-.39)*j/14,.36,0) for j in range(15)],.093,10)
        b.tube('spun',[p(angle+pi/2*j/14,.449+.083*sin(pi*j/14),.023*sin(j*.57+i)) for j in range(15)],.017,6)
        b.rod('steel',p(angle,.398,.005),p(angle,.482,.005),.027,8)
    # A pair of wheel stops, left untidily with their lanyard.
    pts=[]
    for j,(cx,cy,angle) in enumerate(((-27.44,11.941,-.28),(-27.118,12.47,.46))):
        d=Batch('Skid stop')
        shape=((-.28,.0),(.299,0),(.299,.255),(.149,.26),(-.28,.039))
        v=[(u,t*.129,h) for t in SIDE for u,h in shape]
        d.add('grip' if not j else 'prime',v,[(0,1,2,3,4),(9,8,7,6,5)]+[(k,k+5,(k+1)%5+5,(k+1)%5) for k in range(5)])
        d.box('jet',(.008,0,.022),(.604,.272,.043))
        for k in range(4):
            d.box('iron',(-.166+k*.081,0,.104+k*.042),(.019,.266,.02),(0,-.473,0))
        for t in SIDE:d.box('chalk',(.194,t*.13,.159),(.078,.013,.171),(0,.346,0))
        o=d.flush(.005)
        o.rotation_euler.z=angle
        o.location=(cx,cy,Z)
        pts.append(V(o.location)+o.rotation_euler.to_matrix()@V((.292,0,.103)))
    b.tube('tarred',[pts[0],pts[0]+V((.123,0,.029)),pts[0]+V((.236,.043,-.009)),
          (-26.83,12.05,6.023),(-26.67,12.24,6.021),(-26.69,12.506,6.021),
          (-26.748,12.571,6.071),pts[1]],.018,6)
    # Short ladder stood against the shutter. Feet converge on two
    # steel rungs, patch of faded paint on one stile.
    foot=V((-28.12,15.115,Z))
    R=Euler((.031,-.212,.092)).to_matrix()
    def L(u,t,v):return foot+R@V((u,t,v))
    for t in SIDE:
        a.box('galv' if t==1 else 'steel',L(0,.333*t,1.796),(.113,.079,3.593),R)
        a.box('jet',L(0,.333*t,.087),(.144,.106,.211),R)
        a.box('iron',L(0,.333*t,3.545),(.133,.093,.144),R)
        for v in (.068,.738,2.915):
            a.box('prime' if t<0 else 'lining',L(.056,.333*t,v),(.011,.079,.169),R)
    for i in range(11):
        h=.241+.304*i
        b.rod('steel',L(0,-.378,h),L(0,.378,h),.032,8)
    # Mix pail with a folded wire bail and a squeegee.
    for j,(xx,yy,r) in enumerate(((-27.76,14.55,.206),(-27.335,14.79,.167))):
        h=r*2.049
        b.rod(('pail','stain')[j],(xx,yy,Z),(xx,yy,Z+h),r,14)
        for dz in (.046,h-.018,h-.081):
            b.rod('steel',(xx,yy,Z+dz),(xx,yy,Z+dz+.019),r+.014,16)
        b.rod('grease',(xx,yy,Z+h-.02),(xx,yy,Z+h+.002),r-.009,16)
        b.tube('galv',[(xx+(r+.021)*sin(pi*k/15),yy+(r+.025)*cos(pi*k/15),
                        Z+h-.078+(-.07 if j else r)*sin(pi*k/15)) for k in range(16)],.009,6)
    b.rod('handle',(-28.085,15.768,6.022),(-28.928,15.609,8.11),.036,9)
    a.box('tarred',(-28.068,15.735,6.064),(.17,.762,.126),(0,0,-.29))
    a.box('galv',(-28.068,15.735,6.131),(.116,.671,.045),(0,0,-.29))
    hose_hook((-28.68,16.66,7.748),.46,8,'hose',pi/2)
    a.box('iron',(-28.862,16.66,7.622),(.497,.175,.41))
    # Shutter sockets and scarred conduit, patched steel switch bezel.
    for t in SIDE:
        a.box('iron',(-28.182,12.71+t*.242,7.53),(.049,.037,.843))
        for h in (7.208,7.862):
            bolts(b,(-28.147,12.71+t*.227,h),(1,0,0),(0,1,0),0,1,.029)
    a.box('jet',(-28.219,12.711,7.883),(.047,.297,.076))
    b.rod('soot',(-28.314,12.742,6.97),(-28.314,12.742,7.103),.084,10)
    b.tube('jet',dogleg([(-28.314,12.742,7.01),(-28.314,12.742,6.66),
        (-28.413,12.224,6.66),(-28.413,12.224,6.17)],.141),.038,8)
    a.flush(.005)
    b.flush()
    # An oilskin wiper flutters at the free end on the ladder.
    rag=Batch('Ladder wiper')
    folds=[]
    N=12
    for i in range(21):
        t=i/20
        for k in range(N+1):
            u=k/N
            c=sin(17*u+1.53*t)+.4*sin(24*u-4*t)
            folds.append((.042*sin(t*6)+.022*c*(.5+t),.422*(u-.48)-.065*t,
                         -.63*t*(.84+.137*sin(5*u)+.032*c)))
    rag.add('spun',folds,[(j,j+1,j+N+2,j+N+1) for j in range(20*(N+1)) if j%(N+1)<N],[True]*(20*N))
    o=rag.flush()
    o.location=L(.033,-.062,2.07)
    o.rotation_euler.y=-.327
    o.modifiers.new('HALL_Rag hem','SOLIDIFY').thickness=.002
    craft.sway(o,'rotation_euler',1,.22,9,123)
    craft.sway(o,'rotation_euler',0,.117,6,411)
    o.animation_data.action.name='HALL_Bay air'


def storm_services():
    # Shallow recesses between the sheeting and drip edge. Keep the hard
    # limit of the deck footprint and hold the silhouette of the hall.
    b=Batch('South filter cabinets')
    o=Batch('Storm catchments')
    rng=random.Random(SEED+904)
    for x,w,z,h in ((-23.98,3.18,14.464,2.56),(-19.88,3.09,14.44,2.58),
                      (8.04,2.11,22.809,2.13),(15.471,4.37,16.11,3.438)):
        b.box('iron',(x,-23.64,z),(w+.216,.329,h+.253))
        b.box('jet',(x,-23.825,z),(w,.072,h))
        for t in SIDE:
            b.box('steel',(x+t*(w+.036)*.5,-23.842,z),(.135,.276,h+.254))
            b.box('panel',(x,-23.747,z+t*(h+.175)*.5),(w+.278,.451,.16))
        n=round(h/.26)
        for k in range(n):
            d=z-h/2+(k+.48)*h/n
            b.box('stringer' if k%6 or x>0 else 'iron',(x,-23.903,d),(w,.164,.11),(.42,0,0))
        b.box('iron',(x-.153,-23.902,z),(.12,.163,h))
        for t in SIDE:
            u=x+t*w*.421
            o.rod('iron',(u,-23.681,10.8),(u,-23.681,z-h*.48),.077,8)
            for j in range(3):
                o.box('steel',(u,-23.664,11.04+j*.81),(.201,.357,.114))
    # Paired collector pipes on asymmetric saddles. The downhill lengths
    # converge at a large rectangular rainwater head.
    for x,z,u in ((-13.31,24.88,-9.11),(18.96,23.961,22.45),(-2.756,17.547,3.398)):
        for j in (0,1):
            d=x+j*.341
            h=z+.374*j
            o.tube('steel' if j==0 else 'iron',dogleg([(d,-23.74,10.81),(d,-23.74,h),
                   (u+j*.327,-23.74,h),(u+j*.327,-23.74,26.26)],.487),.122-j*.041,8)
            for i in range(int((h-10.84)/3.3)):
                o.box('iron',(d,-23.691,11.65+3.3*i),(.332,.402,.152))
            b.box('steel',(u+j*.327,-23.692,25.749),(.512,.52,.765))
        b.box('stringer',(x+.145,-23.731,11.741),(.892,.479,1.487))
    for x in (-27.11,5.65):
        for t in SIDE:
            b.box('steel',(x+.38*t,-23.861,21.674),(.099,.14,22.69))
            for k in range(8):
                o.box('iron',(x+.38*t,-23.699,11.05+2.99*k),(.153,.49,.205))
        for k in range(66):
            z=10.637+.341*k
            o.rod('galv',(x-.388,-23.851,z),(x+.388,-23.851,z),.033,6)
        b.box('iron',(x,-23.884,11.805),(.836,.113,2.03))
        b.box('steel',(x,-23.958,12.243),(.47,.04,.492))
    # Corrosion follows the projecting shelf brackets, fading across ribs.
    pitch=2*X/round(2*X/.32)
    for u,h in ((-27.,5.34),(-26.,3.73),(-23.,2.19),(-14.11,3.75),(-9.78,4.82),
                (-3.868,1.812),(2.31,5.76),(5.78,6.13),(11.38,2.27),(20.969,4.75),(27.6,4.16)):
        xx=round((u+X)/pitch)*pitch-X
        for j in range(11):
            x=xx+rng.uniform(-.625,.579)
            d=h*rng.uniform(.41,1.18)
            width=rng.uniform(.017,.124)
            y=-23.56-j*.0003
            v=[]
            for i in range(11):
                t=i*.1
                a=width*rng.uniform(.62,1.3)*(1-.96*t)
                v.extend([(x+side*a+rng.uniform(-.016,.016),y,26.248-d*t) for side in SIDE])
            o.add(rng.choice(('stringer','panel','steel','prime','stain')),v,
                [(i,i+1,i+3,i+2) for i in range(0,20,2)])
    b.flush(.009)
    o.flush()


def feed_ends():
    # Seat conduit tails in sealed boxes. The far end dives into a
    # divided terminal housing fixed back to the nearest girt.
    b=Batch('Feeder boots')
    f=Batch('Isolator screws')
    for cx,low,high in ((-2.63,6.17,22.4),(11.18,11.1,25.62)):
        b.box('iron',(cx+.172,23.493,low-.041),(.853,.731,.253))
        if low>Z+1:
            b.box('stringer',(cx+.172,23.54,low-.487),(.912,.706,.739))
            b.box('steel',(cx+.172,23.181,low-.487),(.821,.054,.684))
        else:
            b.box('soot',(cx+.172,23.403,6.046),(.97,.726,.093))
        for k,r in enumerate((.048,.073,.035)):
            x=cx+.185*k
            f.rod('iron',(x,23.36,low+.068),(x,23.36,low+.238),r+.039,9)
            f.rod('galv',(x,23.36,low+.164),(x,23.36,low+.221),r+.046,6)
            u=x+1.11+.068*k
            h=high-.184*k
            f.rod('iron',(u,22.552,h),(u,22.704,h),r+.04,9)
            f.rod('steel',(u,22.66,h),(u,22.714,h),r+.049,6)
        x=cx+1.371
        b.box('stringer',(x,22.328,high-.164),(1.221,.548,.836))
        b.box('iron',(x,22.036,high-.164),(1.128,.142,.774))
        b.box('steel',(x,21.968,high-.164),(1.055,.045,.713))
        b.box('soot',(x,21.934,high-.149),(.443,.024,.134))
        for t in SIDE:
            b.box('iron',(x+.529*t,22.925,high-.486),(.103,1.63,.099))
            bolts(f,(x+.446*t,21.94,high-.392),(0,-1,0),(0,0,1),.452,2,.027)
        # Glands, split conduit saddles, washers and real bolt-through ties.
        for h in (7.,10.38,14.63,18.9,21.4,24.72):
            if not low<h<high-.7:continue
            b.box('steel',(cx+.169,23.757,h),(.691,.198,.15))
            for t in SIDE:
                x=cx+.169+t*.296
                b.box('iron',(x,23.399,h),(.09,.317,.119))
                f.rod('steel',(x,23.243,h),(x,23.204,h),.044,8)
                f.rod('stain' if h<9 else 'galv',(x,23.216,h),(x,23.184,h),.028,6)
        for h in ((8.61,17.88) if low<10 else (18.52,)):
            for t in SIDE:
                a=cx+.17+.244*t
                b.box('iron',(a,23.134,h),(.076,.113,.927))
                for k in SIDE:
                    b.box('stringer',(a,23.591,h+.277*k),(.126,.548,.099))
                    f.rod('steel',(a,23.064,h+.27*k),(a,23.025,h+.27*k),.034,8)
            f.rod('iron',(cx+.456,23.021,h-.09),(cx+.456,22.97,h-.09),.042,8)
            f.rod('galv',(cx+.456,22.969,h-.112),(cx+.456,22.969,h+.076),.018,7)
            b.box('prime',(cx+.41,23.018,h+.293),(.116,.027,.067))
    b.flush(.006)
    f.flush()
    # The adjoining 6 m steel lengths are joined with doublers. Water
    # leaves a shadow under the splice, strongest below the bottom bolts.
    b=Batch('Expansion straps')
    g=Batch('Expansion pins')
    rng=random.Random(SEED+1903)
    for j,h in enumerate(LEVELS[1:]):
        points=((-4.318,-1.326,4.72,11.46),(-6.96,-2.397,1.71,5.069,11.95,15.92))[j]
        for x in points:
            b.box('iron',(x,20.18,h-.33),(.422,.075,.407))
            b.box('stringer',(x,20.135,h-.34),(.393,.048,.345))
            b.box('iron',(x,20.219,h-.017),(.116,.07,.223))
            for t in SIDE:
                a=x+t*.123
                for k in SIDE:
                    z=h-.34+k*.106
                    g.rod('soot',(a,20.116,z),(a,20.101,z),.054,8)
                    g.rod('galv' if rng.random()<.73 else 'stain',(a,20.102,z),(a,20.064,z),.034,6)
                for k in range(3):
                    xx=a+rng.uniform(-.034,.036)
                    y=20.109-k*.00032
                    g.add(rng.choice(('prime','iron','stain')),[(xx-.013,y,h-.26),(xx+.014,y,h-.26),
                        (xx+.006,y,h-rng.uniform(.337,.513))],[(0,1,2)])
            for k in range(6):
                dx=rng.uniform(-.4,.4)
                g.box(rng.choice(('drag','galv','prime','stain')),(x+dx,20.142,h-.559+rng.uniform(-.017,.008)),
                      (rng.uniform(.022,.113),.003,rng.uniform(.009,.021)),(0,rng.uniform(-.19,.22),0))
    b.flush(.004)
    g.flush()
