"""Still open | Upstairs by the lane. Local coordinates are world metres except for pivots.
The lower level is the one seen by S1. Batch groups meshes by finish and assembly.
Edit the dimensions below, then the named functions in build order. Tailor adds
a crease mask to Batch for folded cloth. deform samples motion to native shape
keys and pin_coordinates binds the procedural grain to its rest position.
Use an independent random.Random for new additions to preserve the current layout.
"""
import random
import bpy
import numpy as np
from math import sin, cos, pi, tau, exp, sqrt
from mathutils import Vector, Euler
import base, shared as s

SEED = 861809
LEVELS = base.UPPER_Z[1:3]
X0,X1 = base.SHOP_X
Y0,Y1 = base.SHOP_Y
EDGE = base.BALCONY_Y
RY = EDGE+.12
SPAN = 1.894
BAYS, PICKETS, SPOUTS, SUPPORTS = 7, 3, (5,4), 4
WINDOWS = ((-.97,1.32),(.813,1.39))
LOUVRES, BARS, CURTAINS = 6, 5, (1,2,1,1)
POLES = base.WASH_LINE
PEGS, HANGERS, WASHING = 21, 6, 6
CABLES, CLAMPS, PIPES = 8, 30, 4
POTS = ((1.52,-.59,.16,.287,27),(1.185,-1.003,.119,.18,19),
        (.388,-.61,.124,.216,21),(-1.69,-.434,.148,.202,15),(-.803,-.62,.101,.152,14))
TV_POWER = 8.6
TV_TIMES = ((-7,.46),(7,.54),(20,.94),(31,.76),(46,.37),(54,.43),(65,.72),(73,.61),(88,.98),(97,.9),(115,.52),(135,.79))
ZAX = Vector((0,0,1))
XYZ = s.ZERO
SHIRT_X, TROUSER_X = -.374, -1.161
BAKE_STEP = 5
TOWELS=((-1.706,0,.285,.966,'rose'),(-.88,1,.46,.677,'ochre'),(-1.57,2,.444,.864,'flax'),(.11,1,.29,.822,'moss'))
POT_LIFT=(.297,.287,.066,.108,.0)
BLINDS=((1.679,-1.069,6.014,.456,1.96),(-.874,-.314,6.01,1.41,1.073),(-1.031,-.786,8.973,1.631,1.771))
PIPE_SPEC=((1.941,-.232,.036,'downpipe'),(-1.948,-.237,.029,'iron'),(.032,-.159,.012,'copper'),(1.878,-.166,.016,'steel'))
SPOUT_X=(-1.79,-1.125,.221,1.045,1.782)
SPALLS=((-1.478,.099,.127),(-.924,.137,.022),(-.546,.073,.143),(.47,.145,.136),(1.095,.094,.024),(1.878,.058,.129))
LEAKS=SPOUT_X+(-.769,-.219,1.369)
PATCHES=((-1.713,-1.42),(-.378,-.174),(.616,.735),(1.447,1.733))
RAIL_BEADS=94
PRINT_RES=256
RUNNERS=( (.41,-.50,12),(-.244,-.294,7) )
SUPPORT_X=(-1.79,-.58,.69,1.79)
UNDER_RUNS=3
LINES=3
SLATS=32
MISSING=((0,5),(1,8),(1,9),(2,21),(5,7))
SHELF_JARS=8
WELDS=(0,3,5)
SUBSTITUTES=((0,0,1,0),(0,0,0,0),(0,1,0,1))
DRAPES=((0,0,-1,.783,0),(0,1,-1,.375,1),(0,1,1,.497,0),(1,0,1,.809,1),(1,1,-1,.509,0))
FASCIA_STEPS=503
LEAF_YAW=-.42
SPARE_PEGS=((-1.88,0),(-1.491,0),(-.804,0),(-.751,0),(.177,0),(.209,0),(.26,0),(-.149,1),(-.986,2))
HANGER_HOOKS=((SHIRT_X,0,0),(-.324,1,.99),(-.278,1,1.28),(-.231,1,.95),(-.192,2,-.42),(-.015,2,-.31))

def build():
    """Add only UPPER. Finish static materials before binding texture coordinates."""
    global rng, col, M
    rng=random.Random(SEED)
    M={}
    with base.package('UPPER') as col:
        finishes()
        structure()
        railings()
        windows()
        poles()
        water_finish()
        laundry()
        fastenings()
        curtains()
        louvres()
        clay()
        foliage()
        bamboo_blinds()
        household()
        drying_cage()
        services()
        cables()
        fascia()
        collected_water()
        spout_tips=rain_spouts()
        bracket_scars()
        soffit()
        showered()
        capillary_drops(spout_tips)
        creepers()
        old_ties()
        soft_leaves()
        floral_print()
        mending()
        house_gecko()
        pinstripes()
        drying_shoes()
        sprouting_tin()
        small_wash()
        lime_breaks()
        runoff_vegetation()
        underside()
        rail_storage()
        sparrow_nest()
        crooked_hooks()
        splice_flags()
        frame_shoes()
        pin_coordinates()

def U(a,b):
    return rng.uniform(a,b)

def material(tag,*args,**kw):
    M[tag]=s._mat('UPPER_'+tag,*args,**kw)
    return M[tag]

def finishes():
    M['lime']=s.plaster('UPPER_')
    material('parge','#94897B',.69,.0,6,.0022,(3,2,.64),'#615747',.08,.54)
    material('stone','#887D69',.58,.03,8,.0024,(1,1,1),'#47423B',.14,.66)
    material('mortar','#565045',.79,0,16,.003,var=.52)
    material('trim','#B1A68B',.46,.03,10,.001,(2,1,.81),'#535045',.24,.48)
    material('iron','#4A7069',.29,.42,14,.00085,(2,2,.59),'#814A30',.46,.64)
    material('rust','#784329',.51,.38,16,.0012,wear='#482E22',var=.65)
    material('steel','#747676',.28,.76,14,.00055,wear='#392E29',coat=.31)
    material('tar','#252327',.39,.16,22,wear='#534443',coat=.23)
    material('bronze','#BC9056',.31,.63,32,.0005,wear='#463828',coat=.18)
    material('jade','#478178',.46,.02,12,.001,(2,2,.36),'#724631',.15,.45)
    material('elm','#6D4532',.49,0,16,.00085,(1.8,1.8,.26),'#38271C',.13,.53)
    material('sill','#784B33',.4,0,16,.00056,(.18,2,2),'#B28963',.2,.49)
    material('cane','#A77B4A',.51,0,14,.0007,(.27,1,2),'#56341A',.24,.38)
    material('twine','#D3B886',.72,0,69,var=.59)
    material('milk','#DDD1B7',.27,0,19,.00013,coat=.31)
    material('pane','#415453',.16,.28,5,.00024,(2,1,.29),coat=.55)
    material('patch','#848159',.39,.19,11,.0005,wear='#5C5548')
    material('room','#DAA777',.39,0,3,emit=(s.linear('#E19E60'),.17))
    tv=material('television','#667980',.19,.21,5,.00044,(2,1,.55),coat=.21,emit=(s.linear('#A7CBDD'),.37))
    strength=tv.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    for f,a in TV_TIMES:
        strength.default_value=a*.285
        strength.keyframe_insert('default_value',frame=f)

class Batch:
    def __init__(self,name):
        self.name=name
        self.groups={}
    def add(self,m,v,f,bevel=0,smooth=False):
        points,faces,sm=self.groups.setdefault((m,bevel),([],[],[]))
        n=len(points)
        points.extend(v)
        faces.extend(tuple(n+i for i in face) for face in f)
        sm.extend([smooth]*len(f))
    def box(self,m,p,d,b=.0015,rot=None):
        v=s._cuboid(p,d)
        if rot:
            r=Euler(rot).to_matrix()
            v=[tuple(r@(Vector(q)-Vector(p))+Vector(p)) for q in v]
        self.add(m,v,s._FACES,b)
    def block(self,m,x0,x1,y0,y1,z0,z1,b=.004):
        self.box(m,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0),b)
    def path(self,m,path,r,n=7,loop=False,smooth=True,caps=True):
        # Parallel transport the ring frame. Allows tiny hand-formed bends in rod and wire.
        pp=[Vector(q) for q in path]
        count=len(pp)
        verts=[]
        u=None
        for i,p in enumerate(pp):
            t=(pp[(i+1)%count if loop else min(count-1,i+1)]-pp[i-1 if i or loop else 0]).normalized()
            if u is None: u=t.orthogonal().normalized()
            v=t.cross(u).normalized()
            u=v.cross(t)
            a=r if isinstance(r,(int,float)) else float(r[i])
            verts.extend(tuple(p+a*(cos(tau*j/n)*u+sin(tau*j/n)*v)) for j in range(n))
        f=[(i*n+j,i*n+(j+1)%n,((i+1)%count)*n+(j+1)%n,((i+1)%count)*n+j)
           for i in range(count-1+int(loop)) for j in range(n)]
        self.add(m,verts,f,smooth=smooth)
        if caps and not loop:
            self.add(m,verts[:n],[tuple(reversed(range(n)))])
            self.add(m,verts[-n:],[tuple(range(n))])
    def rod(self,m,p,q,r,n=9,**kw): self.path(m,[p,q],r,n,**kw)
    def wheel(self,m,p,r,w,n=20,k=6,flat=False):
        x,y,z=p
        self.path(m,[(x+r*cos(t),y+r*sin(t)*flat,z+r*sin(t)*(not flat)) for t in (tau*i/n for i in range(n))],w,k,True)
    def lathe(self,m,p,profile,n=18):
        x,y,z=p
        v=[(x+r*cos(i*tau/n),y+r*sin(i*tau/n),z+h) for r,h in profile for i in range(n)]
        f=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(profile)-1) for j in range(n)]
        self.add(m,v,f,smooth=True)
    def grid(self,m,fn,n,k,loop=False,smooth=True):
        w=n+(not loop)
        v=[fn(i/n,j/k) for j in range(k+1) for i in range(w)]
        f=[(j*w+i,j*w+(i+1)%w,(j+1)*w+(i+1)%w,(j+1)*w+i) for j in range(k) for i in range(n)]
        self.add(m,v,f,smooth=smooth)
    def finish(self,p=XYZ,rotation=XYZ,parent=None):
        result=[]
        for (m,b),(v,f,sm) in self.groups.items():
            ob=s._mesh('UPPER_'+self.name+' '+m,v,f,M[m],p,rotation,parent,col)
            ob.data.polygons.foreach_set('use_smooth',sm)
            if b:
                mod=ob.modifiers.new('Rounded arrises','BEVEL')
                mod.width=b
                mod.segments=2 if b>=.003 else 1
                mod.harden_normals=True
            result.append(ob)
        return result

def structure():
    a=Batch('Lime and cement')
    for floor,z in enumerate(LEVELS):
        bottom=z-.18 if floor else base.CEILING_Z
        top=base.UPPER_Z[floor+2]-.18
        wall='parge' if floor else 'lime'
        a.block('stone',X0,X1,Y0,Y1,bottom,z,.003)
        a.block(wall,X0,X0+.2,Y0,Y1,z,top)
        a.block(wall,X1-.2,X1,Y0,Y1,z,top)
        a.block(wall,X0+.2,X1-.2,Y1-.18,Y1,z,top)
        last=X0+.2
        for x,w in WINDOWS:
            l=x-w/2
            h=x+w/2
            a.block(wall,last,l,Y0,-Y0,z,top)
            a.block(wall,l,h,Y0,-Y0,z,z+.35)
            a.block(wall,l,h,Y0,-Y0,z+2.32,top)
            a.box('stone',(x,-.062,z+.35),(w+.18,.334,.094),.009)
            a.box('trim',(x,-.099,z+2.34),(w+.144,.14,.102),.008)
            last=h
        a.block(wall,last,X1-.2,Y0,-Y0,z,top)
        # Downstand lip, four ribs and recessed cast board soffit. All remain in
        # the thickness of the projecting slab, even directly above the hood.
        start=EDGE+.012 if not floor else EDGE
        a.block('stone',-1.96,1.96,start,Y0,bottom+.062,z-.028,.007)
        a.block('stone',-1.96,1.96,start,EDGE+.115,bottom,bottom+.064,.006)
        a.block('mortar',-1.959,1.959,EDGE-.009,Y0,z-.028,z,.004)
        if floor: a.box('trim',(0,EDGE-.013,z-.049),(3.946,.058,.046),.005)
        if floor: a.box('parge',(0,EDGE-.003,bottom+.024),(3.925,.044,.032),.005)
        for x in SUPPORT_X:
            a.box('stone',(x,-.48,bottom+.039),(.117,.764,.07),.006)
            a.box('parge',(x,-.204,bottom+.035),(.17,.24,.062),.006)
            a.box('trim' if x<0 else 'parge',(x,-.452,bottom+.006),(.093,.731,.012),.002)
        if not floor: continue
        for i in range(SPOUTS[floor]):
            x=SPOUT_X[i]
            a.rod('rust',(x,EDGE,z-.10),(x,EDGE-.102,z-.124),.026,12)
            a.rod('tar',(x,EDGE-.103,z-.124),(x,EDGE-.105,z-.125),.019,12)
    a.block('stone',X0,X1,-.68,Y1,base.UPPER_Z[-1]-.18,base.UPPER_Z[-1])
    a.finish()

def railings():
    material('downpipe','#837D6D',.36,.59,13,.001,(1.9,1.7,.364),'#804B38',.41,.64)
    material('copper','#8B6140',.46,.44,14,.001,(2,2,.49),'#62887B',.19,.57)
    material('verdigris','#648C81',.34,.37,22,.00065,(1,1,.72),'#874328',.4,.56)
    material('glaze','#B5B19A',.35,.17,16,.00052,(1.6,1,.53),'#79513D',.45,.43)
    material('solder','#81847A',.21,.79,38,.00049,wear='#473123',coat=.38)
    for level,z in enumerate(LEVELS):
        a=Batch('Gallery '+str(level+1))
        h=z+.887
        m='elm' if level else 'iron'
        y=RY
        d=2*SPAN/BAYS
        for i in range(BAYS+1):
            x=-SPAN+i*d
            a.box(m,(x,y,z+.441),(.045,.05,.885),.003)
            a.box('rust',(x,y,z+.026),(.089,.09,.05),.003)
            a.box('steel',(x,y,h-.064),(.055,.057,.032))
            a.box('steel',(x,y,z+.012),(.108,.121,.016),.002)
            for q in (z+.11,h-.052):
                a.rod('rust',(x,y-.018,q),(x,y-.029,q),.016,9)
                a.rod('bronze',(x,y-.024,q),(x,y-.038,q),.011,6,smooth=False)
            for q in (-1,1):
                a.rod('steel',(x+.04*q,y-.046,z+.008),(x+.04*q,y-.046,z+.029),.008,6,smooth=False)
            if i==BAYS: break
            for j in range(PICKETS):
                xx=x+(j+1)*d/4+U(-.004,.004)
                if level:
                    a.box('elm',(xx,y,z+.466),(.047,.044,.785),.003,(0,U(-.012,.012),0))
                    a.box('sill',(xx,y,z+.543),(.061,.062,.136),.004)
                    continue
                tag=('verdigris','iron','verdigris')[j] if i!=1 else 'iron'
                d1=.023 if (i,j)==(4,0) else U(-.004,.006)
                # A few replacement bars cut from older salvaged stock.
                tag={(0,2):'copper',(1,1):'rust',(3,2):'glaze',(4,2):'rust',
                     (5,1):'glaze',(6,1):'copper'}.get((i,j),tag)
                d1+={(5,0):-.021,(0,2):.018,(6,2):-.019}.get((i,j),0.)
                d2=U(-.003,.004)
                a.path(tag,[(xx,y,z+.094),(xx+d1,y+d2,z+.36),(xx+d2,y,z+.709),(xx+d2,y,z+.867)],.0125,8)
                # Sand cast feet and turned ferrules. The centre posts keep their ceramic collars.
                a.lathe('iron',(xx,y,z+.094),[(.024,0),(.024,.025),(.02,.031),(.017,.034),(.014,.077),(.012,.082)],8)
                a.lathe(('rust' if i in (1,6) else 'glaze') if j==1 else tag,(xx+d1,y+d2,z+.313+U(-.01,.014)),
                        [(.012,0),(.019,.008),(.019,.017),(.022,.028),(.021,.064),(.016,.08),(.012,.085)],8)
                a.rod('steel',(xx+d2,y,z+.671),(xx+d2,y,z+.704),.016,7)
            if level: continue
            mid=x+d/2
            # Flattened open lozenges with a brass boss. Two of the end loops have fallen out.
            for q in (-1,1):
                if (i,q) in ((1,-1),(5,1)): continue
                x1=mid+q*d*.372
                a.wheel('rust' if i==3 else 'verdigris',(x1,y,z+.781),.056,.007,14,5)
            for j in (-1,1):
                a.path('iron',[(mid,y-.01,z+.717),(mid+j*.127,y-.017,z+.775),
                               (mid,y-.017,z+.852)],.009,6)
            a.rod('bronze',(mid,y-.032,z+.779),(mid,y,z+.779),.017,8)
            # Three galvanized fishplates over failed joints.
            if i in WELDS:
                xx=mid+.086
                zz=z+(.096 if i in (0,3) else .707)
                a.box('downpipe' if i==3 else 'rust',(xx,y-.024,zz),(.155,.014,.052),.002,(0,.044,0))
                for off in (-.063,.066):
                    a.rod('steel',(xx+off,y-.026,zz),(xx+off,y-.038,zz),.009,6,smooth=False)
                for sign in (-1,1):
                    a.path('solder',[(xx-.069+.009*k,y-.033+U(-.002,.002),zz+sign*.022+U(-.003,.003)) for k in range(16)],.005,5)
        for dz in (.096,.706,.86):
            a.box(m,(0,y,z+dz),(3.82,.034,.024),.002)
        a.box('sill' if level else 'iron',(0,y,h),(3.871,.078,.051),.009)
        if not level:
            a.rod('verdigris',(-1.931,y-.037,h+.011),(1.936,y-.037,h+.011),.006,7)
            a.rod('steel',(-1.909,y-.017,z+.091),(1.901,y-.017,z+.091),.004,6)
        for x in (-SPAN,SPAN):
            for dz in (.096,.706,.887): a.box(m,(x,-.465,z+dz),(.048,.75,.039),.003)
            for j in range(5):
                a.rod(m,(x,y+.126*(1+j),z+.096),(x,y+.126*(1+j),h),.014,7)
        a.finish()

def glasswork():
    # Two faces per pane. Thin transparent shadow path through the window into the room.
    def thin(mat,amount):
        nt=mat.node_tree
        trans=nt.nodes.new('ShaderNodeBsdfTransparent')
        trans.location=(185,380)
        trans.inputs[0].default_value=(.92,.98,.97,1.)
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(465,310)
        mix.inputs[0].default_value=amount
        nt.links.new(nt.nodes['Principled BSDF'].outputs[0],mix.inputs[1])
        nt.links.new(trans.outputs[0],mix.inputs[2])
        nt.nodes['Material Output'].location=(700,290)
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    thin(M['television'],.809)
    thin(M['pane'],.645)
    thin(M['room'],.48)
    material('putty','#AE9F86',.55,0,15,wear='#746459')
    material('interior','#B2A886',.79,0,6,.00084,wear='#87745B')
    material('rose curtain','#976456',.69,0,16,.00046,(1,2,.29),emit=(s.linear('#E4A36B'),.105))
    material('screen','#A69473',.61,0,15,.00042,(2,2,.32),emit=(s.linear('#B8D3DA'),.21))
    material('gauze','#A5AAA2',.69,0,13,.00048,(2,2,.5),emit=(s.linear('#BBDBE9'),.19))
    # A luminous cotton lining picks up a broadcast changing in the room.
    for idx,m in enumerate(('screen','gauze')):
        nt=M[m].node_tree
        p=nt.nodes['Principled BSDF']
        p.inputs['Sheen Weight'].default_value=.23
        val=nt.nodes.new('ShaderNodeValue')
        val.location=(-350,-520)
        for f,a in TV_TIMES:
            val.outputs[0].default_value=(.47,.57)[idx]*a
            val.outputs[0].keyframe_insert('default_value',frame=f)
        mod=nt.nodes.new('ShaderNodeMath')
        mod.operation='MULTIPLY'
        mod.location=(-115,-570)
        nt.links.new(val.outputs[0],mod.inputs[0])
        maps=nt.nodes.new('ShaderNodeMapRange')
        maps.location=(-590,-560)
        maps.inputs['From Min'].default_value=.24
        maps.inputs['From Max'].default_value=.75
        maps.inputs['To Min'].default_value=.39
        maps.inputs['To Max'].default_value=1.16
        nt.links.new(next(n for n in nt.nodes if n.type=='TEX_NOISE').outputs[0],maps.inputs[0])
        nt.links.new(maps.outputs[0],mod.inputs[1])
        nt.links.new(mod.outputs[0],p.inputs['Emission Strength'])

def windows():
    glasswork()
    for level,z in enumerate(LEVELS):
        a=Batch('Casements '+str(level+1))
        for side,(x,w) in enumerate(WINDOWS):
            y=base.WALL_Y-.044
            wood='elm' if level or not side else 'jade'
            for j in range(4):
                a.box(wood,(x+w*(j/3-.5),y,z+1.34),(.046,.105,1.95),.003)
            for dz in (.394,2.272): a.box(wood,(x,y,z+dz),(w,.124,.061),.003)
            a.box('sill',(x,-.169,z+.408),(w+.124,.152,.05),.005)
            for j in range(3):
                # Each complete leaf turns out from a real hinge fixed to its stile.
                opening=(.31 if not side else LEAF_YAW) if j==side*2 else 0
                if level: opening*=1.64
                sign=-1 if not side else 1
                frame=Batch('Opening light') if opening else a
                pivot=(x+w*(j-1)/3+sign*(w/6-.022),y-.03,z+.426)
                def pt(dx,dy,dz):
                    target=(dx-sign*(w/6-.022),dy,dz)
                    return target if opening else tuple(Vector(pivot)+Vector(target))
                width=w/3-.046
                for q in (-1,1):
                    frame.box(wood,pt(q*(width/2-.014),0,.912),(.028,.053,1.821),.002)
                    frame.box('putty',pt(q*(width/2-.032),-.016,.912),(.008,.009,1.795),.001)
                for k in range(4):
                    frame.box(wood,pt(0,0,.016+k*.597),(width-.039,.053,.032),.002)
                for k in range(3):
                    m=('television' if side else 'pane') if not level else ('pane' if side else 'room')
                    if (level,side,j,k) in SUBSTITUTES:
                        m='patch' if not j and not side else 'pane' if side else 'room'
                    frame.box(m,pt(0,-.008,.315+k*.597),(width-.053,.004,.569),.0006)
                    frame.box('putty',pt(0,-.015,.035+k*.597),(width-.059,.012,.011))
                for k in (.147,1.643):
                    a.rod('bronze',(pivot[0],pivot[1]-.033,pivot[2]+k),(pivot[0],pivot[1]-.033,pivot[2]+k+.085),.009)
                    frame.box('bronze',pt(sign*(width/2-.012),-.028,k+.042),(.032,.006,.057),.001)
                px=-sign*(width/2-.022)
                frame.path('bronze',[pt(px,-.013,.64),pt(px,-.057,.64),pt(px,-.056,.753),pt(px,-.013,.753)],.007)
                if opening: frame.finish(pivot,(0,0,opening))
            for j in range(BARS):
                xx=x+w*((j+1)/6-.5)
                a.rod('tar',(xx,.047,z+.361),(xx,.047,z+2.34),.011,7)
            for dz in (.442,1.555,2.24): a.box('iron',(x,.044,z+dz),(w,.026,.022))
        a.finish()
    light=bpy.data.lights.new('UPPER_LAMP_TV','AREA')
    light.shape='RECTANGLE'
    light.size=.53
    light.size_y=.386
    light.color=(1.,.927,.812)
    here=(.918,1.275,4.32)
    s._obj(light.name,light,here,(Vector((.88,.09,4.36))-Vector(here)).to_track_quat('-Z','Y').to_euler(),None,col)
    for f,a in TV_TIMES:
        light.energy=TV_POWER*a
        light.keyframe_insert('energy',frame=f)

def curtains():
    # Swags are gathered tight at the tie and weighted at the hem.
    a=Batch('Linen')
    for idx,(storey,win,q,w,tied) in enumerate(DRAPES):
        x,width=WINDOWS[win]
        z=LEVELS[storey]
        base_x=x+q*(width/2+.025)
        tag='gauze' if win and not storey else 'rose curtain' if not win else 'binding'
        def cloth(u,v):
            gather=(.74 if tied else .16)*exp(-((v-.63)/(.224 if tied else .431))**2)
            t=(u*5.4+.26*sin(4*v+u*6+idx)+idx)*tau
            return (base_x-q*(u*w*(1-gather)-.036*gather),.217+(.036-.019*gather)*cos(t)+.012*sin(t*2)+.016*v,
                    z+2.365-2.026*v+(.028*sin(t)+.007*sin(2*t+.45)+.039*u)*v**6)
        a.grid(tag,cloth,28 if storey else 45,10 if storey else 18)
        for v in (.912,.952,.963):
            count=20 if storey else 29
            a.path('sill' if not win else 'jade',[cloth(u/count,v) for u in range(count+1)],.004,3)
        a.rod('elm',(x-width/2-.106,.218,z+2.363),(x+width/2+.106,.218,z+2.363),.016)
        if tied:
            a.box('rose curtain',(base_x-q*.038,.21,z+1.079),(.168,.114,.078),.008)
            a.path('twine',[(base_x,.156,z+1.098),(base_x-q*.133,.158,z+1.08),(base_x-q*.119,.226,z+1.076)],.01)
    a.finish()
    b=Batch('Room behind glass')
    # Leave a dark wedge beyond the western casements and a soft receiver reflection on the east.
    b.box('interior',(0,2.12,4.719),(3.77,.087,2.78),.006)
    b.box('elm',(-.16,.993,4.69),(.119,2.07,2.77),.006)
    b.box('screen',(.825,2.057,5.105),(1.609,.028,1.877),.004)
    for h in (4.409,5.068):
        b.box('sill',(1.154,1.771,h),(1.356,.391,.046),.003)
        for k in range(SHELF_JARS):
            x=.557+.147*k+U(-.017,.017)
            r=U(.034,.061)
            height=U(.078,.284)
            b.lathe(rng.choice(['elm','jade','milk','rust']),(x,U(1.665,1.874),h+.02),
                    [(r*.71,0),(r,.031),(r*.96,height*.6),(r*.72,height*.81),(r*.64,height),(r*.4,height)],10)
    b.finish()

def louvres():
    b=Batch('Slatted shutters')
    for idx in range(LOUVRES):
        level=idx//3
        x=(-1.767,-.164,1.725)[idx%3]
        z=LEVELS[level]+.341
        w=(.194,.192,.292)[idx%3]
        m='elm' if level else 'jade'
        b.box('tar',(x,-.119,z+.926),(w,.053,1.852),.003)
        for q in (-1,1):
            b.box(m,(x+q*(w/2-.017),-.167,z+.93),(.034,.077,1.865),.003)
        for i in range(SLATS):
            if (idx,i) in MISSING: continue
            b.box(m if i!=17 else 'sill',(x,-.162,z+.035+.0576*i),(w-.063,.018,.061),.0018,
                  (.54+U(-.14,.07),.125 if i==6 and idx==1 else 0,0))
        for j in (0,.868,1.835):
            b.box(m,(x,-.165,z+j),(w,.086,.048),.004)
    b.finish()

def linepoint(x,line=0):
    a,b=POLES
    t=(x-a[0])/(b[0]-a[0])
    return (x,a[1]+(.0,.39,.577)[line],a[2]+(b[2]-a[2])*t-(.4,.27,.21)[line]*t*(1-t)+(.0,.139,.204)[line])

def poles():
    a=Batch('Clothes airer')
    for x,y,z in POLES:
        a.rod('iron',(x,RY,LEVELS[0]),(x,RY,z+.288),.021,10)
        a.path('cane',[(x,-.183,z+.264),linepoint(x,2),linepoint(x,1),linepoint(x,0),(x,y-.075,z-.041)],.021,10)
        a.rod('rust',(x,RY,z-.262),(x,y,z),.012)
        for i in range(LINES):
            _,y1,z1=linepoint(x,i)
            for j in range(4):
                a.wheel('twine',(x,y1-.012+.008*j,z1-.006+.004*j),.024,.0035,7,3)
        a.box('rust',(x,RY,4.168),(.066,.085,.12))
        a.box('steel',(x,-.124,z+.265),(.076,.141,.082))
    for i in range(LINES):
        a.path('twine',[linepoint(POLES[0][0]+j/40*(POLES[1][0]-POLES[0][0]),i) for j in range(41)],.005)
    a.finish()

# --- Drying clothes. Every detail is warped by the same material-space field.
# Distance below the pegs sets the lag in the gust fronts.

def cotton(tag,color,dye,trans=.12):
    mat=material(tag,color,.73,0,23,.00026,(1.6,1,.52),var=.127)
    nt=mat.node_tree
    p=nt.nodes['Principled BSDF']
    p.inputs['Sheen Weight'].default_value=.18
    p.inputs['Sheen Roughness'].default_value=.58
    p.inputs['Specular IOR Level'].default_value=.245
    # Dye fades along the warp, coming through again where cloth is darkened by rain.
    cloudy=nt.nodes.new('ShaderNodeTexNoise')
    cloudy.location=(-860,720)
    cloudy.inputs['Scale'].default_value=3.4
    cloudy.inputs['Roughness'].default_value=.66
    cloudy.inputs['Detail'].default_value=6
    nt.links.new(next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Object'],cloudy.inputs[0])
    stain=nt.nodes.new('ShaderNodeValToRGB')
    stain.location=(-560,700)
    nt.links.new(cloudy.outputs[0],stain.inputs[0])
    stain.color_ramp.elements[0].position=.344
    stain.color_ramp.elements[0].color=(*s.linear(dye),1)
    stain.color_ramp.elements[1].position=.596
    blend=nt.nodes.new('ShaderNodeMixRGB')
    blend.blend_type='MULTIPLY'
    blend.location=(-245,540)
    blend.inputs[0].default_value=.636 if tag=='denim' else .465
    nt.links.new(p.inputs[0].links[0].from_socket,blend.inputs[1])
    nt.links.new(stain.outputs[0],blend.inputs[2])
    fold=nt.nodes.new('ShaderNodeAttribute')
    fold.attribute_name='UPPER_fold'
    fold.location=(-670,1050)
    tone=nt.nodes.new('ShaderNodeMapRange')
    tone.location=(-384,1066)
    tone.inputs['From Min'].default_value=-.13
    tone.inputs['From Max'].default_value=.81
    tone.inputs['To Min'].default_value=1.122
    tone.inputs['To Max'].default_value=.198
    nt.links.new(fold.outputs['Fac'],tone.inputs[0])
    result=nt.nodes.new('ShaderNodeMixRGB')
    result.blend_type='MULTIPLY'
    result.location=(-108,802)
    result.inputs[0].default_value=1.
    nt.links.new(blend.outputs[0],result.inputs[1])
    nt.links.new(tone.outputs[0],result.inputs[2])
    nt.links.new(result.outputs[0],p.inputs[0])
    wet=nt.nodes.new('ShaderNodeAttribute')
    wet.location=(-767,-847)
    wet.attribute_name='UPPER_damp'
    dark=nt.nodes.new('ShaderNodeMixRGB')
    dark.location=(116,682)
    dark.blend_type='MULTIPLY'
    dark.inputs[2].default_value=(.354,.394,.428,1)
    nt.links.new(result.outputs[0],dark.inputs[1])
    nt.links.new(wet.outputs['Fac'],dark.inputs[0])
    nt.links.new(dark.outputs[0],p.inputs[0])
    damp=nt.nodes.new('ShaderNodeMapRange')
    damp.location=(-115,-738)
    damp.inputs['To Min'].default_value=.173
    damp.inputs['To Max'].default_value=.041
    nt.links.new(wet.outputs['Fac'],damp.inputs[0])
    nt.links.new(damp.outputs[0],p.inputs['Sheen Weight'])
    nt.links.new(wet.outputs['Fac'],p.inputs['Coat Weight'])
    p.inputs['Coat Roughness'].default_value=.315
    p.inputs['Coat IOR'].default_value=1.333
    if trans:
        bs=nt.nodes.new('ShaderNodeBsdfTranslucent')
        mix=nt.nodes.new('ShaderNodeMixShader')
        bs.location=(120,370)
        mix.location=(440,350)
        nt.links.new(dark.outputs[0],bs.inputs[0])
        mix.inputs[0].default_value=trans
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(bs.outputs[0],mix.inputs[2])
        nt.nodes['Material Output'].location=(700,300)
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs['Surface'])
    return mat

def deform(objects,fn):
    # Absolute cardinal splines through sampled deformations, time mapped linearly.
    for ob in objects:
        src=np.array([v.co[:] for v in ob.data.vertices])
        if not len(src): continue
        basis=ob.shape_key_add(name='Wind -10',from_mix=False)
        sk=ob.data.shape_keys
        sk.use_relative=False
        for j,f in enumerate(range(-10,136,BAKE_STEP)):
            k=ob.shape_key_add(name='Wind %03d'%f,from_mix=False) if j else basis
            k.interpolation='KEY_CARDINAL'
            k.data.foreach_set('co',np.ascontiguousarray(fn(*src.T,f).T,dtype=np.float32).ravel())
        for f in (-10,135):
            sk.eval_time=10*(f+10)/BAKE_STEP
            sk.keyframe_insert('eval_time',frame=f)
        fc=sk.animation_data.action.fcurves[0]
        for key in fc.keyframe_points: key.interpolation='LINEAR'

def blow(a,x0,z0,length,weight=1,phase=0):
    def wind(x,y,z,f):
        d=np.clip((z0-z)/length,0,1.14)
        # Two broad alternating surges and a soft half-gust.
        t=f/24-.34*(x0+1.9)-d*.38-.21*(x-x0)
        gust=(1.14*np.exp(-((t-.63)/.52)**2)+.536*np.exp(-((t-1.724)/.31)**2)
              +1.38*np.exp(-((t-3.04)/.46)**2)+.76*np.exp(-((t-4.78)/.5)**2))
        swing=.006+.098*gust+.025*np.sin(4.61*t+phase)-.016*np.cos(6.65*t+phase/2)
        w=weight*d**1.46
        ripple=8.96*t-11*(x-x0)-3*d+phase
        kick=.4+gust*.67
        dx=w*(swing+.018*kick*np.sin(ripple))
        dy=w*(.027*np.sin(3.91*t+phase)+.012*gust+.023*kick*np.cos(ripple))
        dz=w*(.006+.013*gust**2+.013*kick*np.cos(ripple+1.4)+.009*kick*np.sin(16*t-18*x+5*d))
        if a.name=='Cotton shirt':
            # The sleeves are free at the wrists. Relax across the chest so the
            # buttons and pocket stay still a fraction longer in the lull.
            free=np.clip((np.abs(x-x0)-.285)/.074,0,1)*d**1.5
            dx+=free*(.025*np.sin(6.15*t-7*x)+.009*gust*np.cos(ripple))
            dy+=free*.022*np.sin(4.36*t+11*x)
            dz+=free*.009*np.sin(6.25*t+9*x)
        return np.array([x+dx,y+dy,z+dz])
    deform(a.finish(),wind)

def fringe(a,mat,edge,t0,t1,count):
    for i in range(count):
        x,y,z=edge(U(t0,t1))
        l=U(.006,.024)
        a.path(mat,[(x,y,z),(x+U(-.004,.004),y-.003,z-l*.49),(x+U(-.005,.01),y-.006,z-l)],.00095,4,caps=False)

def button(a,p,r=.0085):
    x,y,z=p
    a.rod('milk',(x,y,z),(x,y-.005,z),r,11)
    for q in (-.002,.002):
        a.rod('elm',(x+q,y-.0049,z),(x+q,y-.0054,z),.0013,5)

# Stitching, belt loops and cuffs have independent material batches but share
# exactly the warp of their neighbours. The crease mask rides with the fabric.
class Tailor(Batch):
    def __init__(self,name):
        super().__init__(name)
        self.mask={}
        self.damp={}
        self.warp=[]
    def panel(self,m,surface,n,k,loop=False,dye=None,fold=1.0):
        start=len(self.groups.get((m,0),[[]])[0])
        self.grid(m,surface,n,k,loop)
        end=len(self.groups[(m,0)][0])
        width=n+(not loop)
        pos=np.array(self.groups[(m,0)][0][start:]).reshape(k+1,width,3)
        if self.name=='Cotton shirt' and m=='flax':
            # Running distance across the unwrinkled panel. Keeps fine pinstripes
            # spaced evenly on the broad front, closer as it turns away from us.
            row=np.arange(width)/n
            if n>64: warp=row*53+2.92*np.sin(2*tau*row)
            elif n>20: warp=row*19
            else: warp=row*5.62+.17
            warp=np.tile(warp,k+1)
            self.warp.append((start,end,warp))
        # Concave tucks retain water. Estimate their signed turn across the warp.
        forward=np.roll(pos,-1,axis=1)-pos
        back=pos-np.roll(pos,1,axis=1)
        def norm(v): return v/(np.linalg.norm(v,axis=2,keepdims=True)+1e-8)
        front=norm(np.cross(np.gradient(pos,axis=0),forward+back))
        turn=(norm(forward)-norm(back))*front
        shadow=turn.sum(axis=2)
        if not loop: shadow[:,0]=shadow[:,-1]=.12
        stripe=0
        if dye: stripe=np.array([[dye(i/n,j/k) for i in range(width)] for j in range(k+1)])
        weights=np.clip(.36*fold*shadow+stripe,-.125,.78)
        # Different capillary fronts for long panels, cuffs and returned seams.
        xx,yy,zz=pos.transpose(2,0,1)
        zhi,zlo=zz.max(),zz.min()
        if zhi-zlo>.118 or zhi<3.73 or (self.name=='Cotton shirt' and zhi<3.9):
            height=max(.145,zhi-zlo)
            wet=np.clip(.7+(zlo+.169*height-zz)/(.234*height)+.14*np.sin(55*xx+9*zz)
                        +.11*np.cos(111*xx-63*yy)+.077*np.sin(179*zz+23*xx),0.,1.)
            if self.name=='Work trousers' and zhi-zlo<.3: wet*=.57
            if self.name=='Cotton shirt' and zhi-zlo<.25: wet*=.75
            self.damp.setdefault(m,[]).append((start,end,wet.ravel()*.85))
        self.mask.setdefault(m,[]).append((start,end,weights.ravel()))
    def finish(self):
        objs=super().finish()
        for ob,(m,b) in zip(objs,self.groups):
            if m not in self.mask or b: continue
            values=np.zeros(len(ob.data.vertices),dtype=np.float32)
            for start,end,v in self.mask[m]: values[start:end]=v
            ob.data.attributes.new('UPPER_fold','FLOAT','POINT').data.foreach_set('value',values)
            values.fill(0.)
            if self.name in ('Cotton shirt','Work trousers'):
                values[:]=np.array([min(.84,max(0,(3.634-v.co.z)*4.3)) for v in ob.data.vertices])
            for start,end,v in self.damp.get(m,[]): values[start:end]=v
            ob.data.attributes.new('UPPER_damp','FLOAT','POINT').data.foreach_set('value',values)
            if self.warp and m=='flax':
                values.fill(.67)
                for start,end,v in self.warp: values[start:end]=v
                ob.data.attributes.new('UPPER_stripe','FLOAT','POINT').data.foreach_set('value',values)
        return objs

def shirt():
    x0,y0,top=linepoint(SHIRT_X)
    z0=top-.149
    a=Tailor('Cotton shirt')
    # Open bottom, full back. The bottom corners curve away from a popped last button.
    def body(u,v,off=0):
        t=tau*u
        cuff=v**6
        side=sin(t)
        front=cos(t)
        # Folds fan out from pins at the shoulders, then tuck back toward the placket.
        phase=t+.202*sin(3.2*v+t+.61)+.032*sin(v*17-3*t)
        crease=sin(8*phase+v*2.7)
        waves=.023*crease+.008*sin(16*phase+5.4*v-.77)+.014*sin(13*phase-3*v)+.015*sin(4*t+4*v)
        waves+=.008*cos(2*t+6*v+2*sin(4*t-v*14))+.006*sin(28*v+7*t)*sin(6*v+t)**2
        waves+=.012*sin(43*v+13*t+3.8*sin(3*t))*(.45+.55*sin(3*t-5*v))**2
        waves*=.16+.84*min(v*5.8,1)
        width=.243+.048*v+.011*sin(6*v+1.8)
        neck=max(0,1-2.7*abs(side))*max(1-v/.162,0)**1.5
        x=x0+side*(width+.453*waves+off)-.043*v+.021*sin(v*6)*v
        opening=.049*max(0,(v-.762)/.238)**1.56+.05*neck
        x+=max(0,front)**3*opening*(-1 if u>.5 else 1)
        y=y0-.014-.05*sin(1.92*v)-front*(.021+.054*sin(min(v*6,pi/2))+waves+off)
        y+=side*(.006+.045*v)*sin(1.8+v*2.2)
        z=z0-.932*v-(.082*abs(side)+max(0,front)*.028)*(1-v)**4
        z+=cuff*(.062*side**4+.022*sin(t*3+.42)+.01*sin(12*t)-.034*front+.033*side)
        z+=.014*sin(4*v+2*t)*v-.065*(x-x0)
        return (x,y,z)
    def field(u,v):
        t=tau*u
        # Several old pressed lines and uneven capillary wetting from the bottom edge.
        hem=v+.021*cos(4*t)+.034*sin(9*t)+.009*sin(19*t)
        damp=.154*max(0,min(1,(hem-.851)*9))+.102*(hem>.932)
        return damp+.06*(1+sin(21*t+3*v))*.5+.137*abs(sin(t))**9
    a.panel('flax',body,116,71,False,field,1.07)
    for q in (-1,1):
        def shoulder(u,v):
            t=.047+.201*u
            p=Vector(body(t if q==1 else 1-t,0))
            e=Vector(body(.5-q*t,0))
            return tuple(p.lerp(e,v)+Vector((0,0,.013*sin(pi*v))))
        a.grid('flax',shoulder,17,7)
        def placket(u,v):
            x,y,z=body(u/58 if q==1 else 1-u/58,v,.006+.003*cos(u*6.28))
            return (x-q*.003*(1-u),y-.002*q-.002,z)
        a.panel('binding',placket,4,71,False,lambda u,v:.16*v**6,.47)
        a.path('thread',[placket(.84,j/71) for j in range(72)],.00135,4)
        def lapel(u,v):
            p=Vector(body(.059*u if q>0 else 1-.059*u,.004+v*(.092+.046*u),.017))
            return (p.x+q*(.031*v+.005*u),p.y-.004*(1-v)-.021*sin(v*pi)-.002*u,p.z+.024*(1-v))
        a.grid('binding',lapel,12,11)
        a.path('thread',[lapel(i/15,1) for i in range(16)],.0013,4)
        a.path('thread',[lapel(1,j/11) for j in range(12)],.0013,4)
        # Curved sleeve cap into low, asymmetric elbows. Bunch the right above the cuff.
        def sleeve(u,v,off=0):
            t=tau*u
            cap=.062+.938*sin(min(v/.172,1)*pi/2)**.663
            b=.008*sin(5*t+3*v)+.006*sin(3*t+10*v)+.005*sin(7*t-4*v)
            b+=.008*sin(46*v+3*cos(t+v*4)+q)*exp(-((v-.698)/.223)**2)
            elbow=.009*sin(39*v+5*t+1.87*q)*exp(-((v-.51)/.136)**2)
            r=.091-.028*v+b+elbow+off
            x=x0+q*(.209+.149*v+.03*sin(4*v+q*.64)*v+.016*sin(pi*v))+sin(t)*r*cap
            y=y0-.015-.05*cap-v*(.055+.021*q)-cos(t)*(.587*r+b*.27)*cap
            y+=.039*q*sin(5*v)*v-.046*cap*(1-v)**.6
            z=z0-.064-(.666 if q>0 else .776)*v+q*.021*sin(t+q*1.33)*cap+.024*cos(t)*v+.011*sin(4*t)*v
            # Empty sleeves fall flatter below each elbow. The west cuff twists
            # back, while the east one unrolls and catches the gusts.
            v1=max(0,(v-.49)/.51)
            y+=v1*(.018*cos(t)+.024*sin(t+.81*q)-.012)
            x+=v1*(.029*q+.017*sin(6*v+q))
            z+=.031*q*sin(t-.42)*v1+.006*sin(18*v-4*t)*v1
            z-=.065*(x-x0)
            return x,y,z
        a.panel('flax',sleeve,38,49,True,lambda u,v:.057+.11*exp(-((v-.15)/.119)**2)+.20*v**4)
        def cuff(u,v): return sleeve(u,(44+5*v)/49,.005+.003*sin(v*pi))
        a.panel('binding',cuff,38,7,True,lambda u,v:.04+.134*v**4)
        for cut in (.07,.918,.981):
            a.path('thread',[cuff(i/38,cut) for i in range(38)],.0014,4,True)
        a.path('thread',[sleeve(.125,i/48,.002) for i in range(49)],.00135,4)
        # Short mitred opening above cuff.
        a.grid('binding',lambda u,v:sleeve((u-.5)*.032+.053*q,.742+.162*v,.003),3,11)
        # Real returned hem inside the sleeve, compressed by an old cuff button.
        a.grid('binding',lambda u,v:sleeve(u,1-.043*v,-.002-.005*v),38,4,True)
        a.grid('thread',lambda u,v:sleeve(u,1,.005-.007*v),38,1,True)
        button(a,cuff(.032,.44))
        if q<0:
            for j in range(5):
                a.path('twill',[cuff(.937+.014*j,.35),cuff(.94+.014*j,.48)],.00155,4)
            fringe_rng=rng.getstate()
            fringe(a,'thread',lambda u:cuff(u,1),.814,.892,12)
            rng.setstate(fringe_rng)
        if q==1: fringe(a,'thread',lambda u:cuff(u,1),.125,.16,7)
    # Reworked top placket and understitching in the spots where the button pulls.
    for j in range(6):
        t=.155+j*.123
        a.path('thread',[placket(.16,t+.021*u/5-.009) for u in range(6)],.00179,4)
        if j in (2,5):
            for u in (.004,.007,.009):
                a.path('thread',[body(u,t-.014,.009),body(u-.001,t-.008,.011),body(u+.004,t-.006,.01)],.0011,4)
        button(a,body(.004,t,.011))
    # Patched breast pocket plus folded top turn.
    def pocket(u,v):
        return body(.031+.089*u,.177+.154*v-.017*abs(2*u-1)*v**6,.006+.006*sin(pi*u)*sin(pi*v))
    a.panel('flax',pocket,14,12,False,lambda u,v:.053+.09*(v<.169))
    for t in (.09,.16,1):
        a.path('thread',[pocket(i/14,t) for i in range(15)],.00138,4)
    for u in (0,1):
        a.path('thread',[pocket(u,i/12) for i in range(13)],.00136,4)
    a.panel('binding',lambda u,v:body(u,.977+.023*v,.002),116,3,False,lambda u,v:.137+.052*sin(u*67))
    for v in (.982,1): a.path('thread',[body(i/116,v,.003) for i in range(117)],.00145,4)
    fringe(a,'thread',lambda u:body(u,1),.759,.841,17)
    for j,t in enumerate((.012,.045,.107,.137,.217,.495,.655,.802,.898,.927,.947,.965)):
        bead(a,*body(t,1),.0027+.0007*cos(4*j),.0067+.003*sin(6*j))
    blow(a,x0,z0-.099,.851,1.03,.37)

def trousers():
    x0,y0,z0=linepoint(TROUSER_X)
    a=Tailor('Work trousers')
    # Taper the pelvic yoke into two half ovals. Each inseam starts at the same point.
    def waist(u,v,o=0):
        t=u*tau
        x=x0+(.24+.006*sin(4*t+4*v)+o)*sin(t)
        y=y0-.049*v-(.008+.046*v+o+.012*sin(7*t+1.3*v))*cos(t)
        y+=.011*sin(21*v+4*t)*sin(pi*v)
        z=z0-.321*v-.039*cos(t)**2*(1-v)+.015*sin(3*t)*v-.014*sin(t)
        return x,y,z
    a.panel('denim',waist,80,22,True)
    a.panel('faded',lambda u,v:waist(u,v*3/22,.004),80,3,True)
    for q in (-1,1):
        def leg(u,v,o=0):
            t=tau*u
            p=t+.131*sin(5*v+t+q)+.096*cos(3*v-2*t)
            r=.119-.026*v+.009*sin(5*p+v*5)+.007*sin(7*t-v*5)+o
            knee=exp(-((v-.466+.046*q)/.159)**2)
            b=.015*sin(4*p+2.4*v)+.011*sin(6*p-1.4*v)+.006*sin(25*v+5*t)+.004*cos(48*v+3*sin(t+v*5))
            b+=knee*(.018*sin(52*v+4*t+3*cos(2*t+v))+.007*sin(63*v-9*t+1.8*q))
            x=x0+q*(.122+.026*v)+sin(t)*r+.017*sin(8*v+q)*v+.008*sin(4*t+14*v)*knee
            y=y0-.05-.042*v+q*.028*v-(.062+o+b)*cos(t)+.009*q*sin(27*v+t)*knee
            z=z0-.321-(.833+.026*q)*v+.009*sin(5*t-2.3)*v+.019*cos(t+2*q)*v-.014*q*v
            # Front occupies the outward half of the waistband. The inside seam
            # is pulled tight below a shared centre, with no open crotch.
            if v<.17:
                # At u=.75 on the right and .25 on the left legs we close round centre.
                s1=(u+.25 if q>0 else .25-u)%1.
                mix=(1-v/.17)**2
                fraction=q*.5*min(1,max(0,(s1-.1)/.8))
                xb,yb,zb=waist(fraction,1)
                if s1<.10 or s1>.90:
                    yback=waist(.5,1)[1]
                    yfront=waist(0,1)[1]
                    yb=yback+(yfront-yback)*((s1+.1)%1)/.2
                x=x*(1-mix)+xb*mix
                y=y*(1-mix)+yb*mix
                z+=(zb-z0+.321)*mix
            # Skew the worn leg; hand-cut work trousers with a collapsed cuff.
            x+=v*v*(.023*q+.012*sin(7*v+q))
            y+=v*v*(.029*cos(t)+.013*sin(t*2+1.23*q))-.016*v
            z+=.016*v**3*sin(t+1.93*q)
            return x,y,z
        def wear(u,v):
            return .017+.119*v**7-.295*exp(-((v-.461+.064*q)/.109)**2)*max(0,cos(tau*u))**2
        a.panel('denim',leg,40,61,True,wear,1.08)
        a.panel('faded',lambda u,v:leg(u,.959+.041*v,.002),40,4,True,lambda u,v:.126+.14*v+.063*sin(17*u))
        for v in (.968,.994):
            a.path('twill',[leg(i/40,v,.003) for i in range(40)],.0016,4,True)
        for u in (.174,.181,.793):
            a.path('twill',[leg(u,i/52,.002) for i in range(53)],.00126,4)
        fringe(a,'twill',lambda u:leg(u,1),.056,.095,13)
        for j in range(16):
            t=(.013*j+.862+.059*q)%1
            x,y,z=leg(t,1)
            a.path('lace' if j%5==1 else 'faded',[(x,y,z+.003),(x+.005*sin(j),y-.004,z-.005),
                (x+.007*sin(j+.7),y-.006,z-.014-.009*sin(j*7))],.0014,3,caps=False)
        a.path('twill',[waist(.096*q+.071*q*j/12,.17+.43*j/12,.002) for j in range(13)],.002,5)
        for j in (.061,.214,.443):
            a.grid('faded',lambda u,v:waist(q*(j+.014*u),.171*v,.005+.004*sin(v*pi)),4,6)
        if q==-1:
            # Hand-darned patch, faded and slightly off grain, over the west knee.
            def repair(u,v):
                # Bilinear fit to the underlying fold. The work stitches pull up
                # the lower lip a little where the patch has begun to unravel.
                i=36.71+6.6*u+.43*v
                j=25.19+8.44*v+.85*u+.09*sin(13*u+v)
                x,y=int(i),int(j)
                s,t=i-x,j-y
                def row(k):
                    return Vector(leg(x/40,k/61)).lerp(Vector(leg((x+1)/40,k/61)),s)
                pt=row(y).lerp(row(y+1),t)
                pt.y-=.00245+.002*sin(11*v+u)**2+.0038*v**5*sin(17*u)
                return tuple(pt)
            a.panel('faded',repair,12,14,False,lambda u,v:.026+.066*sin(62*u))
            for k in range(4):
                def seam(t,d):
                    return repair(t,d) if k==0 else repair(t,1-d) if k==1 else repair(d,t) if k==2 else repair(1-d,t)
                a.path('denim',[seam(i/14,.057) for i in range(15)],.00191,4)
                for j in range(9):
                    t=(j+.21)/9
                    x,y,z=seam(t,-.016)
                    x2,y2,z2=seam(t+.016,.087)
                    a.rod('lace',(x,y-.001,z),(x2,y2-.0012,z2),.00166,4,caps=False)
        else:
            # Old split on the other knee darned with a lighter grey thread.
            for j in range(7):
                t=.934+.014*j
                v=.512+.043*sin(t*5)+.012*sin(j)
                a.path('faded',[leg(t,v,.002),leg(t+.009,v+.012,.003),leg(t-.003,v+.031,.003)],.0022,4)

    a.grid('faded',lambda u,v:waist(.024*u,.142+.538*v-.042*u**2,.003),6,19)
    button(a,waist(0,.089,.004),.011)
    blow(a,x0,z0-.031,1.125,.84,-.97)

# Small pieces on the primary and two lines further under cover.
def towel(i):
    x0,line,w,h,m=TOWELS[i]
    x,y,z=linepoint(x0,line)
    a=Tailor('Towelling '+str(i))
    def surface(u,v,o=0):
        t=tau*u
        ripple=.026*sin(3*t+.54*sin(v*5)+i)+.011*sin(6*t+v*3)+.017*sin(1.4*t+v*5)
        return (x+w*(u-.5)*(1-.05*sin(pi*v))+.017*sin(v*6+i)*v,
                y+min(1,v*8)*ripple-.046*v-.014*sin(v*8)*v-o,
                z-v*h+.02*sin(1.45*t+i)*v**4-.041*sin(u*pi)*(1-v)**3+.031*(.5-u))
    def motif(u,v):
        # Faded side borders and raised bands on the old red washcloth.
        edge=abs(u-.5)
        band=.07*(1+cos(21*u+1.3*sin(tau*v)))
        band+=.19 if .42<edge<.455 else 0
        band+=.123 if .773<v<.809 or .69<v<.704 else 0
        return band+.084*v**6
    a.panel(m,surface,26 if line else 36,26 if line else 41,False,motif)
    for v1,v2 in ((.695,.701),(.785,.792),(.816,.827),(.866,.902),(.915,.93),(.973,1)):
        a.grid('binding' if i!=2 else 'rose',lambda u,v:surface(u,v1+(v2-v1)*v,.0019),26 if line else 36,1 if line else 2)
    for u in (0,1):
        a.path('thread',[surface(u,j/26,.0016) for j in range(27)],.0013,4)
    if i!=3: fringe(a,'thread',lambda u:surface(u,1),.01,.99,35)
    blow(a,x,z-.033,h,.94 if not line else .62,i*2.27)

def laundry():
    cotton('flax','#DDD1B5','#A4ABB3',.16)
    cotton('binding','#C2B9A4','#B6B0A7',.09)
    cotton('denim','#58687C','#454345',.06)
    cotton('faded','#859091','#746D5F',.06)
    cotton('rose','#A25448','#956C67')
    cotton('ochre','#CC8E4D','#7B6D5A')
    cotton('moss','#516956','#A4BDA2')
    material('thread','#AEA394',.61,0,48)
    material('twill','#BC9960',.61,0,48)
    material('lace','#DBCCA5',.72,0,66,.00048,wear='#A89C78')
    shirt()
    trousers()
    for i in range(len(TOWELS)): towel(i)

def fastenings():
    a=Batch('Pegs')
    def peg(x,y,z,m='cane',r=0):
        for j in (-1,1):
            a.box(m,(x,y+j*.008,z+.018),(.014,.009,.076),.0013,(j*.074,r,.011))
        a.rod('steel',(x-.009,y,z+.019),(x+.009,y,z+.019),.006,7)
        a.rod('rust',(x,y-.015,z+.012),(x,y+.015,z+.026),.0017,5)
    for q in (-1,1):
        peg(*linepoint(TROUSER_X+q*.219),r=U(-.28,.28))
        tx,ty,tz=linepoint(SHIRT_X)
        peg(tx+.215*q,ty-.012,tz-.225-q*.014,'sill',q*.15)
        for xx,line,w,h,m in TOWELS:
            peg(*linepoint(xx+q*(w*.465),line),r=U(-.25,.25))
    # The pegged waistband slopes a little less than the line. Wads folded over the cord.
    for q in (-1,1):
        for x,l,w,m in [(TROUSER_X,0,.48,'denim')]+[(x,l,w,m) for x,l,w,h,m in TOWELS]:
            xx,y,z=linepoint(x+q*w*.46,l)
            _,_,mid=linepoint(x,l)
            a.path(m,[(xx,y+.016,z-.034),(xx,y+.008,z+.002),(xx,y,z+.007),(xx,y-.009,z),(xx,y-.012,mid-.037-q*.014)],.009,6)
    for i,(xx,l) in enumerate(SPARE_PEGS):
        peg(*linepoint(xx,l),'sill' if i%3==1 else 'cane',U(-.47,.43))
    a.finish()
    for i,(x,l,r) in enumerate(HANGER_HOOKS):
        a=Batch('Bent hanger '+str(i))
        h=.014 if i==0 else U(-.046,.035)
        a.path('steel',[(.023*sin(r)*cos(u),.023*cos(r)*cos(u),-.018+.026*sin(u)) for u in np.linspace(-.39,1.5*pi,10)]+[(.003,0,-.115),(-.001,0,-.156)],.0037,6)
        a.path('sill' if i==0 else 'steel',[(0,0,-.135),(-.217,-.012,-.228+h),(-.22,-.012,-.24+h),
                   (.218,-.012,-.24-h),(.215,-.012,-.228-h)],.009 if i==0 else .0038,7,True)
        items=a.finish(linepoint(x,l),(0,0,r))
        if i:
            for ob in items:
                for f in range(-6,135,6):
                    t=f/24-.43*x
                    ob.rotation_euler.z=r+.085*sin(4.32*t+i/3)+.041*sin(6.32*t+i*.5)
                    ob.rotation_euler.x=.053*sin(5.6*t+i)+.025*cos(6.07*t)
                    ob.keyframe_insert('rotation_euler',frame=f)

# --- On the gallery. Pots on wooden stands and one rehung on a wire rack.
def clay():
    for tag,c in [('pottery','#9D5841'),('red slip','#AC6848'),('salts','#CEAA81'),('smoke','#654638')]:
        material(tag,c,.52,0,14,.0014,(1,1,2),'#573831',.17,.39)
    material('soil','#352B20',.87,0,36,.0028,wear='#594334',var=.65)
    a=Batch('Flower pots')
    for i,(x,y,r,h,count) in enumerate(POTS):
        bottom=LEVELS[0]+POT_LIFT[i]
        if i in (0,2,3):
            b=LEVELS[0]
            a.box('sill',(x,y,bottom-.017),(r*1.89,1.72*r,.034),.005,(0,0,.084))
            for q in (-1,1):
                a.box('elm',(x+.645*r*q,y,(b+bottom)/2-.01),(.035,1.54*r,bottom-b-.018),.004)
                for j in (-1,1):
                    a.rod('steel',(x+.645*r*q,y+j*r*.61,bottom-.025),(x+.645*r*q,y+j*r*.61,bottom+.001),.006,6)
        if i==1:
            a.wheel('rust',(x,y,bottom-.007),r*.856,.009,16,6,True)
            a.wheel('iron',(x,y,bottom+.115),r*1.033,.006,16,6,True)
            for q in (-1,1):
                p=x+q*r*.756
                a.path('steel',[(x,y,bottom-.007),(p,y-.029,bottom-.007),(p,y-.085,bottom+.118),
                                (p,RY-.037,LEVELS[0]+.72),(p,RY+.028,LEVELS[0]+.727),(p,RY+.027,LEVELS[0]+.67)],.0055)
        m=('pottery','smoke','red slip','smoke','red slip')[i]
        a.lathe(m,(x,y,bottom),[(r*t,h*v) for t,v in ((0,0),(.687,0),(.69,.06),(.727,.08),(.94,.793),
                 (1.03,.807),(1.044,.846),(1.03,.982),(1.,1.),(.921,.997),(.874,.96),(.813,.679))],24)
        a.rod('soil',(x,y,bottom+h*.74),(x,y,bottom+h*.889),r*.858,19)
        for j in range(3):
            a.wheel('salts' if not j else m,(x,y,bottom+h*(.842+j*.041)),r*1.043,.0036,19,4,True)
        if i in (0,2):
            for offset in (0,.83):
                path=[]
                for j in range(12):
                    t=-1.7+offset+.03*j+.09*sin(2*j)
                    d=r*(1.051 if j<4 else .946-.015*(j-4))
                    path.append((x+d*cos(t),y+d*sin(t),bottom+h*(1.006-.053*j)))
                a.path('tar',path,.00281,4)
            a.wheel('steel',(x,y,bottom+.622*h),r*.899,.0029,19,4,True)
    a.finish()

def foliage():
    for tag,h,c in [('olive','#77903D','#A3A25A'),('dark leaf','#305537','#897034'),('shoot',s.SHOOT,'#D3C554'),
            ('leaf','#457045','#A2873E'),('wither','#AA7534','#562B1A'),('stem','#786036','#624326')]:
        m=material(tag,h,.4,0,14,.00039,(1,.8,1),c,.34,.42)
        m.node_tree.nodes['Principled BSDF'].inputs['Subsurface Weight'].default_value=.018
        m.node_tree.nodes['Principled BSDF'].inputs['Subsurface Scale'].default_value=.002
    for i,(x,y,r,h,count) in enumerate(POTS):
        a=Batch('Rain garden %d'%i)
        z=LEVELS[0]+POT_LIFT[i]+h*.88
        def blade(start,dir,length,fold,mat,kind=0):
            # Petiole into a pleated blade, with the rib held high and the end turned down.
            dr=Vector(dir).normalized()
            right=dr.cross(Vector((.02,.08,1))).normalized()
            along=right.cross(dr)
            t1=U(-.27,.33)
            rot=U(-.75,.64)
            wide=length*U(.167,.324) if not kind else length*U(.103,.18)
            def leaf(u,v):
                j=2*v-1
                w=wide*(.015+sin(pi*u)**.74)*(1+.34*cos(pi*u))*(1+.088*sin(16*u+2*j))
                roll=(abs(j)**1.27)*(.36+.11*sin(11*u))+rot*j*(u-.16)
                p=start+length*(u*dr+u*u*t1*right)-ZAX*length*fold*u**2.81+w*(j*right+roll*along)
                return tuple(p)
            a.grid(mat,leaf,7,4 if i<2 else 2)
            a.path('olive' if mat!='wither' else 'stem',[leaf(t/7,.5) for t in range(8)],
                   [.0029-.00031*j for j in range(8)],4,caps=False)
        if i==1:
            for j in range(3):
                direction=U(-.81,.91)
                def vine(t):
                    return Vector((x-.066+j*.059+direction*t*.146+.027*sin(t*9+j),y-.203*t-.077*sin(pi*t),z+.477*t-(.667+.055*j)*t*t))
                a.path('stem',[vine(t/15) for t in range(16)],.0036,5)
                for k in range(6+(j==1)):
                    t=.108+.137*k+U(0,.087)
                    blade(vine(t),((-1)**k,-.54,U(-.36,.88)),U(.091,.164),U(.21,.66),rng.choice(('dark leaf','olive','leaf','shoot','leaf')))
        else:
            for j in range(count):
                t=(j*.3819+i*.255+U(-.069,.069))*tau
                size=(1,.65,.82,.76,.78)[i]
                b=Vector((x+U(-.034,.034),y+U(-.032,.032),z-.01))
                tall=(.36+.18*sin(j*7+.45)) if i==0 else .26+.12*sin(j*2)
                length=U(.154,.252)*size
                v=Vector((cos(t),sin(t),U(.04,1.72)))
                root=b+Vector((.109*cos(t),.116*sin(t),tall))*size
                a.path('stem' if j%3 else 'olive',[b,b.lerp(root,.43)+Vector((.01,0,.036)),root],U(.002,.0038),5)
                m=rng.choice(('olive','dark leaf','leaf','leaf','dark leaf','olive','leaf'))
                if j%11==3: m='shoot'
                if j%17==6: m='wither'
                blade(root,v,length,U(.21,.89),m,int(i==2))
        def nod(X,Y,Z,f):
            t=f/24-.28*x
            w=np.clip((Z-z)/.536,0,1)
            if i==1: w=np.clip((y-Y)/.214,0,1)
            g=.57+.39*np.cos(t*2.7+.94)+.22*np.sin(t*5.8-i)
            sway=w*(.034*g+.028*np.sin(t*5.04+i-4*w+X*3))
            flutter=w*.012*np.sin(t*9.7+X*17-Y*19-Z*5)
            x2=X+sway+flutter
            y2=Y+.43*sway+flutter
            if i==2:
                edge=.543+.51*(y2+.56)**2
                x2-=np.maximum(x2-edge,0.)*.89*np.clip((Z-3.626)*15,0,1)
            return np.array([x2,y2,Z+flutter+.009*w*np.cos(3*t+8*Y)])
        deform(a.finish(),nod)

def bamboo_blinds():
    for m,c in (('split','#9B7450'),('mat','#756141'),('hide','#8B5630'),('gold','#C7945D')):
        material(m,c,.54,0,15,.00062,(.17,1,2),'#594530',.17,.51)
    b=Batch('Blind brackets')
    for i,(x,y,z,w,h) in enumerate(BLINDS):
        # Bottom roller is heavier, wind flexes the woven section before rolling a corner.
        a=Batch('Bamboo blind '+str(i+1))
        n=round(h/.024)
        phi=(.078,-.014,.021)[i]
        def bar(u,v):
            return (x+(u-.5)*w,y+.019*sin(pi*v)+.011*sin(8*v+u)*v,z-h*v+phi*(u-.5)*v)
        for j in range(n):
            v=j/n
            timber=rng.choice(('split','split','mat','mat','split','gold','hide'))
            width=w+U(-.008,.003)
            tilt=(U(-.2,.1),-phi*v/w+U(-.004,.004),0)
            if i==0 and j in (n-7,n-14):
                continue
            if i==0 and j in (n-4,n-13,n-17):
                u=.793 if j==n-4 else .331
                a.box('split',bar(.5*u,v),(width*u,.009,h/n*.88),.0015,tilt)
                if u<.5:
                    a.box('hide',bar(.784,v),(.433*width,.007,h/n*.81),.0015,(.034,tilt[1]-.048,.118))
                for k in range(3):
                    a.rod('gold',bar(u,v-.003+k*.003),bar(u+.072+.032*cos(7*k+j),v+.005*k),.0023,4)
            else: a.box(timber,bar(.5,v),(width,.007,h/n*.91),.0015,tilt)
        for u in (.057,.219,.771,.93):
            for dy in (-.005,.005):
                a.path('twine' if u<.1 or u>.8 else 'tar',[(p,q+dy,r) for p,q,r in
                       (bar(u,k/16) for k in range(17))],.0037,5)
            xx=x+w*(u-.5)
            b.box('iron',(xx,y,z+.028),(.021,.036,.083))
            if i==0: b.box('rust',(xx,y+.102,z+.037),(.034,.228,.025))
        b.rod('elm',bar(-.039,0),bar(1.039,0),.022)
        a.rod('gold',bar(-.045,1),bar(1.045,1),.047,14)
        for j in range(11):
            t=j*tau/11
            a.rod('mat' if not j%3 else 'split',Vector(bar(0,1))+Vector((0,.044*cos(t),.044*sin(t))),
                      Vector(bar(1,1))+Vector((0,.044*cos(t),.044*sin(t))),.007,6)
        for u in (.217,.77):
            xx,yy,zz=bar(u,1)
            path=[(xx,yy+.052*cos(t),zz+.052*sin(t)) for t in np.linspace(0,tau,13)]
            a.path('tar',path,.005,5)
        xx,yy,zz=bar(.929,1)
        a.path('twine',[(xx,yy-.05,zz),(xx+.033,yy-.046,zz-.126),(xx+.024,yy-.039,zz-.273)],.0038)
        a.lathe('rust',(xx+.024,yy-.039,zz-.3),[(.008,0),(.017,.01),(.012,.036),(.001,.041)],9)
        for j in range(6):
            a.rod('hide',(xx+.024,yy-.039,zz-.3),(xx+U(.011,.036),yy+U(-.048,-.03),zz-U(.32,.389)),.0026,4)
        def move(X,Y,Z,f):
            v=np.clip((z-Z)/h,0,1.2)
            t=f/24-.52*x
            wave=.023*np.sin(4*t-v+2*X)+.027*np.cos(2.55*t-2*v+i)
            flap=.016*np.sin(8*t-6*X-v)+.018*np.cos(3.68*t+i)
            return np.array([X+v*v*(.007+wave*.88),Y+wave*v**1.37+flap*v*v,Z+flap*v*v*.84])
        deform(a.finish(),move)
    b.finish()

def drying_cage():
    # Suspended domed double tray, stiff ribs tied through the bent rim.
    x,y,z=.741,-.558,3.707
    a=Batch('Drying basket')
    for h in (.012,.046,.196,.224):
        a.wheel('gold' if h<.1 else 'mat',(x,y,z+h),.166,.008,24,6,True)
    for h in (.027,.207):
        for j in range(13):
            dx=(j-6)*.0244
            r=sqrt(.165**2-dx**2)
            a.rod('split',(x+dx,y-r,z+h),(x+dx,y+r,z+h),.0036,4)
            a.rod('mat',(x-r,y+dx,z+h+.004),(x+r,y+dx,z+h+.004),.0039,4)
    for j in range(18):
        t=tau*j/18+.28
        def side(r,h): return (x+r*cos(t),y+r*sin(t),z+h)
        a.path('split' if j%4 else 'gold',[side(.161,.014),side(.164,.192),side(.154,.247),side(.106,.298),side(.02,.341)],.0048,5)
        if j%6==0:
            a.path('twine',[side(.181,.219),side(.167,.237),side(.029,.519),side(.007,.558)],.0042,5)
    for j in range(4):
        a.wheel('mat',(x,y,z+.247+.017*j),.156-.016*j,.004,17,4,True)
    a.wheel('bronze',(x,y,z+.562),.025,.004)
    a.path('twine',[(x,y,z+.589),(x+.003,y+.015,z+1.112),(x-.025,y+.027,6.058)],.0035,5)
    a.rod('rust',(x-.025,y+.027,6.011),(x-.025,y+.027,6.147),.013,6)
    for j in range(6):
        dx,dy=U(-.081,.081),U(-.075,.075)
        a.lathe('smoke' if j%2 else 'pottery',(x+dx,y+dy,z+.029),[(.022,0),(.03,.01),(.035,.043),(.018,.061),(.002,.065)],8)
    deform(a.finish(),basket_swing)

def household():
    material('china','#CEC29D',.24,0,7,.0003,wear='#746448',coat=.38)
    material('blue','#355E88',.3,.19,5,.0004,wear='#493A2A',coat=.33)
    material('jug','#9A402C',.32,.18,11,.00068,wear='#542E22',coat=.32)
    material('glass bottle','#314D3A',.165,.13,7,.00021,coat=.62)
    a=Batch('Domestic shelf')
    z=LEVELS[0]
    # Nested basins on blocks, old thermos and three returned bottles.
    x,y=.861,-.517
    for q in (-1,1):
        a.box('pottery',(x+q*.132,y,z+.054),(.125,.259,.109),.004,(0,0,.071*q))
    for j in range(2):
        a.lathe('blue' if j else 'china',(x+.014*j,y,z+.106+.062*j),
                [(.012,0),(.128,0),(.168,.031),(.209,.114),(.22,.126),(.219,.135),(.202,.13),(.156,.047),(.104,.017)],24)
        a.wheel('china' if j else 'blue',(x+.014*j,y,z+.238+.062*j),.214,.007,23,5,True)
    x,y=.62,-.298
    a.lathe('jug',(x,y,z),[(.078,0),(.085,.024),(.081,.338),(.069,.368),(.045,.389),(.041,.417)],21)
    for h,r in ((.027,.085),(.33,.082),(.381,.054),(.413,.043)):
        a.wheel('steel',(x,y,z+h),r,.007,17,5,True)
    a.rod('cane',(x,y,z+.413),(x,y,z+.44),.034,13)
    a.path('tar',[(x-.075,y,z+.111),(x-.114,y,z+.11),(x-.128,y,z+.31),(x-.074,y,z+.333)],.012,6)
    for x,y,r,h in ((1.192,-.338,.044,.308),(1.303,-.413,.035,.28),(-.021,-.677,.047,.319)):
        a.lathe('glass bottle',(x,y,z),[(.94*r,0),(r,.019),(.97*r,h*.647),(.86*r,h*.701),
                 (.393*r,h*.829),(.336*r,h),(.409*r,h+.008),(.419*r,h+.019),(.283*r,h+.019)],14)
        a.rod('putty',(x,y,z+h*.25),(x,y,z+h*.53),r*1.009,14)
    # Bucket, wire handle and cleaning brush tucked behind the shirt.
    x,y=-.408,-.53
    a.lathe('steel',(x,y,z),[(.093,0),(.125,.022),(.156,.249),(.158,.286),(.146,.281),(.141,.224)],22)
    for h,r in ((.031,.126),(.192,.15),(.281,.159)):
        a.wheel('iron',(x,y,z+h),r,.006,19,5,True)
    a.path('rust',[(x+.158*cos(t),y-.114*sin(t),z+.249+.126*sin(t)) for t in np.linspace(0,pi,15)],.004)
    a.box('sill',(x-.044,y,z+.071),(.121,.128,.066),.005)
    a.rod('cane',(x-.044,y,z+.053),(x-.343,y-.104,z+.84),.014)
    a.finish()

# --- Utility runs. Support hardware stays within this lot. The cross-lane lines are separate.
def services():
    material('tape','#453E37',.48,0,17,.00061,wear='#221C16',coat=.21)
    material('cord','#6A4B3B',.38,0,14,.00068,wear='#211F20',coat=.28)
    a=Batch('Soil stack and service pipes')
    for i,(x,y,r,m) in enumerate(PIPE_SPEC):
        z0=LEVELS[0]
        # Bent duct leaves the wall and turns up, waterproofing at the joint.
        if i<2:
            elbow=[(x,Y0+.028,z0+.102),(x,y+.053,z0+.102),(x,y+.029,z0+.108),
                   (x,y+.009,z0+.123),(x,y,z0+.145),(x,y,z0+.216)]
            a.path(m,elbow,r,12)
            a.rod(m,(x,y,z0+.203),(x,y,9.351),r,12)
            a.rod('rust',(x,y,9.28),(x,y,9.317),r+.008)
            for j in range(7):
                a.wheel('tape',(x,y+U(-.002,.002),z0+.149+.011*j),r+.003,.008,9,4,True)
            for j in range(5):
                a.wheel('tape',(x,y+.053+.012*j,z0+.102),r+.004,.0073,9,4)
        else: a.rod(m,(x,y,z0),(x,y,9.128),r,9)
        for h in (3.666,4.419,5.67,6.685,7.425,8.665):
            dz=h+U(-.04,.04)
            a.rod('rust',(x,y,dz-.017),(x,y,dz+.018),r+.007,10)
            a.box('steel',(x,(Y0+y)*.5,dz),(.022,Y0-y,.027))
            a.rod('bronze',(x,y-.007,dz),(x,y-r-.013,dz),.006,6,smooth=False)
            a.box('rust',(x,Y0-.007,dz),(.077,.018,.071))
        for h in (3.89,6.57,8.162):
            dz=h+U(-.12,.14)
            a.rod('downpipe',(x,y,dz-.024),(x,y,dz+.041),r+.005)
            for q in (-1,1): a.wheel('rust',(x,y,dz+.005+.034*q),r+.006,.004,9,5,True)
    a.finish()
    b=Batch('Service meter')
    x,y,z=.035,-.191,3.923
    b.box('elm',(x,-.132,z),(.169,.084,.402),.005)
    b.box('downpipe',(x,y,z),(.154,.118,.314),.006)
    b.box('iron',(x,y-.057,z+.019),(.152,.037,.221),.003)
    b.box('tape',(x,y-.077,z+.044),(.111,.012,.11),.004)
    b.box('milk',(x,y-.087,z+.053),(.084,.013,.057),.004)
    b.rod('tar',(x-.025,y-.095,z+.074),(x+.001,y-.095,z+.031),.0026,5)
    b.box('pane',(x,y-.097,z+.051),(.099,.008,.071),.002)
    b.box('steel',(x,y-.048,z+.169),(.19,.21,.022),.003,(.19,0,0))
    b.box('copper',(x+.024,y-.084,z-.053),(.069,.008,.028))
    for q in (-1,1):
        for p in (-1,1): b.rod('bronze',(x+q*.059,y-.067,z+p*.088+.018),(x+q*.059,y-.079,z+p*.088+.018),.007,6)
        b.path('tar',[(x+q*.041,y,z-.149),(x+q*.057,y-.029,z-.229),(x+q*.032,y-.063,z-.277),
                       (x+.023*q,y-.062,z-.355),(x+.019*q,y-.021,z-.389),(x+.016*q,y,z-.632)],.007)
    b.finish()

def cables():
    # Three exposed cables under the cantilever, attached to glazed bobbins.
    a=Batch('Bakelite and porcelain')
    h=base.CEILING_Z
    xs=(-1.913,-1.543,-1.116,-.728,-.382,.071,.499,.932,1.516,1.91)
    for i in range(UNDER_RUNS):
        y=(-.762,-.66,-.283)[i]
        anchors=[(x+U(-.014,.014)+(.091*sin(3.74*j+i*2.87) if j not in (0,9) else 0),
                  y+U(-.029,.029),h+U(.024,.034)) for j,x in enumerate(xs)]
        for j,(x,q,z) in enumerate(anchors):
            a.box('rust',(x,q,h+.054),(.05,.097,.022),.002)
            a.lathe('glaze' if (i,j) in ((2,2),(0,4),(1,5),(2,1)) else
                    'smoke' if (j+3*i)%5==2 else 'putty' if (i+j)%3==0 else 'milk',(x,q,h+.004),[(.011,0),(.018,.002),(.019,.009),(.011,.015),
                  (.011,.026),(.021,.034),(.02,.041)],8)
            a.rod('steel',(x,q,h+.002),(x,q,h+.047),.008,6,smooth=False)
            a.rod('rust',(x-.009,q-.043,h+.037),(x+.009,q-.043,h+.037),.007,6,smooth=False)
        lead=[]
        for j,(p,q) in enumerate(zip(anchors,anchors[1:])):
            sag=U(.006,.016)
            wiggle=U(-.057,.047)
            for k in range(7):
                t=k/7
                pp=Vector(p).lerp(Vector(q),t)+Vector((0,.014+4*wiggle*t*(1-t),-4*sag*t*(1-t)))
                lead.append(tuple(pp))
        x,q,z=anchors[-1]
        lead.append((x,q+.014,z))
        a.path(('tar','cord','tape')[i],lead,.0067 if i!=1 else .0056,6)
        for p in (anchors[0],anchors[-1]):
            x,q,z=p
            a.path('tar',[(x,q+.014,z),(x,q+.044,z-.007),(x,Y0,z+.01)],.0065)
    a.finish()
    b=Batch('Old telephone and power')
    for i in range(CABLES-UNDER_RUNS):
        # Recessed arcs against the dark return on two floors.
        z=(3.54,3.611,4.82,6.53,7.946)[i]
        y=(-.245,-.24,-.412,-.212,-.409)[i]
        # The high stand-offs land on stiles or solid wall.
        wx=WINDOWS[0][0]-WINDOWS[0][1]/6
        ex=WINDOWS[1][0]+WINDOWS[1][1]/6
        tips=[(-1.923,y,z),(wx,y,z-.042),(-.012,y,z+.011),(ex,y,z-.019),(1.913,y,z+.039)]
        for x,q,h in tips:
            b.rod('iron',(x,Y0+.012,h),(x,q-.014,h),.008,6)
            b.rod('rust',(x,Y0,h),(x,Y0-.027,h),.019,8)
            b.rod('bronze',(x,q-.012,h),(x,q-.021,h),.009,6,smooth=False)
            b.wheel('milk',(x,q,h),.013,.006,8,4)
        for p,q in zip(tips,tips[1:]):
            drop=U(.041,.091)
            b.path('tar' if i%2 else 'cord',[Vector(p).lerp(Vector(q),t)-Vector((0,.061*t*(1-t),4*drop*t*(1-t))) for t in np.linspace(0,1,10)],.0055,4)
    b.finish()

# --- The near edge is cast in one pour. Water has eaten away old pointing
# under the drains. Interpolated runoff masks follow every step of the moulding.

def damp_finish(tag,color,under):
    m=material(tag,color,.52,.04,14,.0021,(1.27,1,.76),under,.16,.61)
    nt=m.node_tree
    p=nt.nodes['Principled BSDF']
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='UPPER_runoff'
    attr.location=(-1150,762)
    rain=nt.nodes.new('ShaderNodeTexNoise')
    rain.location=(-866,771)
    rain.inputs['Scale'].default_value=62
    rain.inputs['Detail'].default_value=5.
    rain.inputs['Roughness'].default_value=.715
    nt.links.new(next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Object'],rain.inputs[0])
    mul=nt.nodes.new('ShaderNodeMath')
    mul.operation='MULTIPLY'
    mul.location=(-637,733)
    nt.links.new(attr.outputs['Fac'],mul.inputs[0])
    nt.links.new(rain.outputs['Fac'],mul.inputs[1])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-426,754)
    nt.links.new(mul.outputs[0],ramp.inputs[0])
    e=ramp.color_ramp.elements
    e[0].position=.021
    e[0].color=(1.,1.,1.,1)
    e[1].position=.521
    e[1].color=(.093,.111,.071,1)
    e.new(.156).color=(.853,.748,.62,1)
    e.new(.216).color=(.503,.437,.338,1)
    e.new(.427).color=(.19,.19,.09,1)
    stain=nt.nodes.new('ShaderNodeMixRGB')
    stain.location=(-151,466)
    stain.blend_type='MULTIPLY'
    stain.inputs[0].default_value=1.
    nt.links.new(p.inputs[0].links[0].from_socket,stain.inputs[1])
    nt.links.new(ramp.outputs[0],stain.inputs[2])
    nt.links.new(stain.outputs[0],p.inputs[0])
    rough=p.inputs['Roughness']
    mix=nt.nodes.new('ShaderNodeMixRGB')
    mix.location=(-138,-492)
    mix.inputs[2].default_value=(.088,.088,.088,1.)
    nt.links.new(attr.outputs['Fac'],mix.inputs[0])
    nt.links.new(rough.links[0].from_socket,mix.inputs[1])
    nt.links.new(mix.outputs[0],rough)
    return m

def fascia():
    mats=[damp_finish(*args) for args in (('edge','#B5AC96','#706357'),('reveal','#867865','#423B2F'),
            ('old paint','#889485','#5D5346'),('aggregate','#6C5D4B','#3B362D'),('efflorescence','#D0BE9E','#886A50'))]
    mats.append(damp_finish('moss stain','#717735','#464922'))
    mats.append(damp_finish('lichen stain','#585136','#363825'))
    profile=[(.026,.003),(-.008,.005),(-.023,.013),(-.025,.024),(-.025,.032),(-.021,.037),
             (.001,.041),(.001,.077),(.001,.104),(-.038,.109),(-.043,.117),(-.043,.127),(-.043,.14),(-.043,.149),(-.034,.155),(.016,.154)]
    n=len(profile)
    z=base.CEILING_Z
    v=[]
    f=[]
    mask=[]
    idx=[]
    # Narrow vertical staining flares at the mouldings. Vary each outlet.
    rivulets=[(x+d*(1+.29*sin(7*i+d*88)),.006+.004*cos(17*i+d*134))
              for i,x in enumerate(SPOUT_X) for d in (-.075,-.034,.011,.045,.058)]
    run=0
    steps=FASCIA_STEPS
    for i in range(steps+1):
        x=-1.96+3.92*(i+(U(-.27,.27) if 0<i<steps else 0))/steps
        run=.46*run+U(-.19,.19)
        water=sum(exp(-((x-t)/(.067+.036*cos(13*t)))**2) for t in LEAKS)
        spx,r,h=min(SPALLS,key=lambda a:abs(x-a[0]))
        spall=exp(-((x-spx)/(.67*r))**2)
        old=any(a<x<b for a,b in PATCHES)
        for j,(y,dz) in enumerate(profile):
            # Broken edges feather out diagonally into old repairs.
            offset=.011*sin(114*x+1.7)+.006*cos(178*x)
            decay=spall*exp(-((dz-h+offset)/.019)**2)*U(.56,1.26)
            split=exp(-((x+.657)/.20)**8-((dz-.081+.65*offset)/.063)**4)
            off=U(.0004,.00173)+.016*decay+split*(.018+.012*cos(229*x+j))
            xx=x+U(-.00138,.00138)+.00139*sin(17*j+170*x)
            yy=EDGE+y+off+.0013*sin(13*x)+.001*cos(29*x)
            breaks=U(-.0034,.0034) if j in (3,11,12) else U(-.0014,.0014)
            zz=z+dz+breaks+.0013*sin(9*x)+decay*.003*(-1 if dz>.092 else 1)
            v.append((xx,yy,max(z,zz)))
            runs=sum(exp(-((xx-a+.004*cos(30*dz+33*a))/w)**2) for a,w in rivulets if abs(a-xx)<.036)
            stain=water*(.64-dz*1.14)+run+U(-.099,.151)+.66*runs*(1. if dz<.107 else .39)
            moss=sum(exp(-((xx-c)/(.082+.32*(.15-dz)))**2) for c in (-1.121,1.335))
            if j in (5,6,8): stain+=.24
            mask.append(max(.007,min(1,stain)))
            if i and j:
                k=i*n+j
                f.append((k-n-1,k-1,k,k-n))
                mat=1 if j in (6,7,8,9) else 0
                if old and (j>=9 or j<=5) and U(0,1)>.09: mat=2
                if decay>.267: mat=3 if U(0,1)>.12 else 4
                if water>.67 and run>.11 and j>4 and U(0,1)<.31: mat=4
                if split>.27+run: mat=3 if j%4 else 1
                if moss>.443+run*.93+.194*sin(219*x+j): mat=5 if j>9 or cos(xx*181+j)>.21 else 6
                idx.append(mat)
                if decay>.143 and j in (3,4,10,11,12,13):
                    # Jagged split exposing aggregate along part of a facet.
                    f[-1]=(k-n-1,k-1,k)
                    f.append((k-n-1,k,k-n))
                    idx.append(3 if U(0,1)>.294 else 1)
    for k in (0,n*steps):
        f.append(tuple(k+i for i in (range(n) if not k else reversed(range(n)))))
        idx.append(1)
    ob=s._mesh('UPPER_Spalled lip',v,f,mats[0],col=col)
    for m in mats[1:]: ob.data.materials.append(m)
    ob.data.polygons.foreach_set('material_index',idx)
    attr=ob.data.attributes.new('UPPER_runoff','FLOAT','POINT')
    attr.data.foreach_set('value',mask)

def rain_spouts():
    a=Batch('Rain throats')
    retained=[]
    h=base.CEILING_Z+.08
    for i,x in enumerate(SPOUT_X):
        # Mouth is genuinely hollow. One newer piece of galvanized pipe.
        m=('copper','rust','downpipe','pottery','rust')[i]
        r=(.023,.019,.028,.026,.021)[i]
        drop=U(.007,.029)
        reach=(.127,.074,.108,.144,.084)[i]
        def tube(t): return Vector((x+.013*sin(3.84*i)*t,EDGE-reach*t,h-drop*t))
        # The pipe has been plastered in by hand.
        def gasket(u,v):
            t=tau*u
            r1=r+.013+.0058*cos(7*t+i)+.0023*sin(13*t+i)+.008*(1-v)
            return (x+r1*cos(t),EDGE+.006-(.024+.005*cos(3*t))*v,h+.77*r1*sin(t))
        a.grid('stone',gasket,25,2,True)
        a.rod('mortar',tube(-.17),tube(.156),r+.011,14)
        a.rod(m,tube(.012),tube(.98),r,14,caps=False)
        a.rod('tar',tube(.98),tube(.142),r-.004,14,caps=False)
        a.rod('tar',tube(.148),tube(.176),r-.003,14)
        a.rod('copper' if i%2 else 'steel',tube(.9),tube(1),r+.002,14,caps=False)
        # Transport the cut rim in its own plane.
        tng=(tube(1)-tube(0)).normalized()
        across=tng.cross(ZAX).normalized()
        up=across.cross(tng)
        a.path('steel' if i==2 else m,[tube(1)+(r-.001)*(cos(t)*across+sin(t)*up)
                for t in (tau*j/16 for j in range(16))],.0036,5,True)
        open_scupper(a,i,tube,r,across,up)
        tip=tube(.998)-up*r
        retained.append(tuple(tip))
        if i in (1,3):
            for t in (.42,.521): a.rod('copper',tube(t),tube(t+.069),r+.0029,12,caps=False)
        for q in (-1,1):
            a.rod('steel',(x+q*(r+.007),EDGE,h),(x+q*(r+.007),EDGE-.023,h),.005,6)
        for j in range(5):
            x1=x+U(-.019,.021)
            points=[(x1+U(-.003,.003),EDGE-.0013,h-.018-.005*j) for j in range(5)]
            a.path('rust' if j<4 else 'salts',points,U(.001,.0024),4)
    a.finish()
    return retained

def bracket_scars():
    a=Batch('Abandoned bolts')
    for n,x in enumerate((-1.641,-.045,.872)):
        # Raw holes and a rusty square shadow in the channel of the lip.
        h=base.CEILING_Z+.073
        if n!=1: a.box('rust' if not n else 'mortar',(x,EDGE-.001,h),(.079+.009*n,.006,.041+.008*n),.003,(0,U(-.077,.077),0))
        for q in (-1,1):
            xx=x+(.024+n*.005)*q
            a.rod('rust',(xx,EDGE,h),(xx,EDGE-.009,h),.014)
            a.rod('tar',(xx,EDGE-.008,h),(xx,EDGE-.011,h),.008,7)
        if n!=2: a.path('rust',[(xx,EDGE-.01,h),(xx+.004,EDGE-.018,h+.002),(xx-.003,EDGE-.029,h-.021)],.004,6)
    for sign in (-1,1):
        t=sign*1.579
        for i in range(3):
            t+=U(-.007,.011)
            a.path('mortar',[(t+U(-.009,.009),EDGE-.043,base.CEILING_Z+.151-j*.0036) for j in range(11)],.00143,4)
    a.finish()

def pin_coordinates():
    """Keep the dye, weave and little water marks in registration with animated meshes."""
    moving={m for ob in col.objects if ob.type=='MESH' and ob.data.shape_keys for m in ob.data.materials}
    for ob in col.objects:
        if ob.type!='MESH' or not moving.intersection(ob.data.materials): continue
        me=ob.data
        xyz=np.zeros(3*len(me.vertices),dtype=np.float32)
        me.vertices.foreach_get('co',xyz)
        me.attributes.new('UPPER_rest','FLOAT_VECTOR','POINT').data.foreach_set('vector',xyz)
    for m in moving:
        nt=m.node_tree
        for tc in list(nt.nodes):
            if tc.type!='TEX_COORD': continue
            links=[link.to_socket for link in tc.outputs['Object'].links]
            if not links: continue
            src=nt.nodes.new('ShaderNodeAttribute')
            src.location=(-1410,395)
            src.attribute_name='UPPER_rest'
            for inp in links: nt.links.new(src.outputs['Vector'],inp)


def soffit():
    """Plank grain in the poured underside. Shoe plates and a repaired service junction."""
    z=base.CEILING_Z
    material('cast lime','#E0D7BC',.58,0,10,.0017,(2.4,.41,1),'#675441',.18,.77)
    material('retouched','#BEBBA1',.57,0,17,.0014,(1.5,.72,1),'#B5AB93',.26,.64)
    material('gasket','#483A30',.61,.22,34,.00097,wear='#30281B')
    b=Batch('Formwork impressions')
    x=-1.949
    j=0
    while x<1.931:
        w=min(U(.128,.231),1.949-x)
        if w<.022: break
        y=-.843+U(-.009,.009)
        h=z+U(.051,.056)
        b.block('retouched' if j in (4,5,11,18) else 'cast lime',x,x+w-.003,y,Y0,h,z+.069,.0026)
        if j%3==0 or j in (14,16):
            # Rusty tie-rod plugs and remains of the shuttering.
            for q in (-.134,-.801):
                x1=x+.034+U(-.009,.011)
                b.rod('stone',(x1,q,h-.006),(x1,q,h+.009),.019,7)
                b.rod('rust',(x1,q,h-.007),(x1,q,h+.002),.009,6,smooth=False)
        for _ in range(3):
            x1=U(x+.005,x+w-.015)
            y1=U(-.801,-.451)
            b.rod('trim' if j%3 else 'stone',(x1,y1,h+.0004),(x1+U(-.004,.006),y1+U(.069,.285),h+.0007),U(.001,.0024),4)
        x+=w
        j+=1
    for i,x in enumerate(SUPPORT_X):
        for y in (-.812,-.333):
            b.box('downpipe' if i!=2 else 'rust',(x,y,z+.007),(.168,.089,.013),.0019)
            for side in (-1,1):
                xx=x+side*.068
                b.rod('steel',(xx,y,z+.001),(xx,y,z+.051),.009,6,smooth=False)
                b.rod('copper',(xx,y,z+.009),(xx,y,z+.052),.014,9)
        b.box('iron',(x,-.49,z+.006),(.035,.738,.011))
        for q in (-1,1):
            b.box('steel' if i!=2 else 'rust',(x+.039*q,-.48,z+.004),(.008,.677,.006),.001)
    b.finish()
    a=Batch('Porcelain junctions')
    x,y=1.288,-.253
    a.box('elm',(x,y,z+.041),(.279,.185,.037),.004)
    a.box('gasket',(x,y,z+.029),(.214,.144,.041),.004)
    a.box('downpipe',(x,y,z+.013),(.194,.137,.022),.004)
    for q in (-1,1):
        for t in (-1,1):
            xx=x+.082*q
            yy=y+.05*t
            a.rod('bronze',(xx,yy,z+.0004),(xx,yy,z+.03),.007,6,smooth=False)
        a.rod('milk',(x+.097*q,y,z+.021),(x+.146*q,y,z+.021),.019,10)
        a.rod('rust',(x+.124*q,y,z+.021),(x+.132*q,y,z+.021),.021,9)
        a.path('tar',[(x+.14*q,y,z+.021),(x+.18*q,y-.01,z+.025),(x+.19*q,y-.036,z+.027)],.006,6)
    # A coiled service tail, fixed to the formwork rather than hanging in mid-air.
    for i in range(3):
        a.path('cord' if i==2 else 'tar',[(.332+(.217+.006*i)*cos(t),-.459+(.106+.005*i)*sin(t),
             z+.026+.007*i+.003*cos(5*t)) for t in (j*tau/26 for j in range(26))],.0051,6,True)
    a.path('tar',[(.505,-.519,z+.027),(.518,-.596,z+.02),(.577,-.641,z+.023),(.771,-.63,z+.019),(.802,-.676,z+.022)],.006,5)
    for t in (0,1.62,3.17,4.7):
        xx,yy=.332+.223*cos(t),-.459+.113*sin(t)
        a.box('steel',(xx,yy,z+.016),(.017,.064,.012),.0015,(0,0,t+pi/2))
        for q in (-1,1):
            a.rod('steel',(xx+.027*q*cos(t),yy+.027*q*sin(t),z+.017),(xx+.027*q*cos(t),yy+.027*q*sin(t),z+.064),.005,6)
    a.finish()

# Water retained on the rail. No airborne drops in this package.
def showered():
    # Broad damp and individual chips. Keep the higher frequency detail on the coat.
    for tag in ('iron','verdigris','glaze','jade','rust','steel','downpipe','split','gold','mat',
                'red slip','pottery','salts','smoke','old paint'):
        m=M[tag]
        nt=m.node_tree
        p=nt.nodes['Principled BSDF']
        cord=next(n for n in nt.nodes if n.type=='TEX_COORD')
        def node(typ,x,y):
            n=nt.nodes.new('ShaderNode'+typ)
            n.location=(x,y)
            return n
        base_noise=node('TexNoise',-951,-720)
        base_noise.inputs['Scale'].default_value=5.7
        base_noise.inputs['Detail'].default_value=5.
        base_noise.inputs['Roughness'].default_value=.667
        nt.links.new(cord.outputs['Object'],base_noise.inputs[0])
        patch=node('MapRange',-712,-686)
        nt.links.new(base_noise.outputs[0],patch.inputs[0])
        patch.inputs['From Min'].default_value=.39
        patch.inputs['From Max'].default_value=.61
        patch.inputs['To Min'].default_value=.11
        patch.inputs['To Max'].default_value=.827
        nt.links.new(patch.outputs[0],p.inputs['Coat Weight'])
        p.inputs['Coat IOR'].default_value=1.333
        p.inputs['Coat Roughness'].default_value=.096
        geo=node('NewGeometry',-983,-1050)
        shift=node('MapRange',-693,-1000)
        shift.inputs['To Min'].default_value=.742
        shift.inputs['To Max'].default_value=1.34
        nt.links.new(geo.outputs['Random Per Island'],shift.inputs[0])
        shade=node('MixRGB',-351,-858)
        shade.blend_type='MULTIPLY'
        shade.inputs[0].default_value=.85
        nt.links.new(p.inputs[0].links[0].from_socket,shade.inputs[1])
        nt.links.new(shift.outputs[0],shade.inputs[2])
        nt.links.new(shade.outputs[0],p.inputs[0])
        if tag not in ('iron','verdigris','glaze','jade','downpipe'): continue
        # The original cool paint has lifted in pinholes and around the bosses.
        fleck=node('TexNoise',-971,807)
        nt.links.new(cord.outputs['Object'],fleck.inputs[0])
        fleck.inputs['Scale'].default_value=69
        fleck.inputs['Detail'].default_value=4
        fleck.inputs['Roughness'].default_value=.696
        pick=node('ValToRGB',-649,824)
        e=pick.color_ramp.elements
        e[0].position=.291
        e[0].color=(*s.linear('#A7845A'),1.)
        e[1].position=.377
        e[1].color=(1.,1.,1.,0.)
        e.new(.341).color=(*s.linear('#72452F'),.95)
        e.new(.349).color=(*s.linear('#DAC1A2'),.61)
        nt.links.new(fleck.outputs[0],pick.inputs[0])
        old=node('MixRGB',-185,686)
        nt.links.new(pick.outputs[1],old.inputs[0])
        nt.links.new(shade.outputs[0],old.inputs[1])
        nt.links.new(pick.outputs[0],old.inputs[2])
        nt.links.new(old.outputs[0],p.inputs[0])
        bump=node('Bump',-317,-1150)
        nt.links.new(fleck.outputs[0],bump.inputs['Height'])
        bump.inputs['Strength'].default_value=.42
        bump.inputs['Distance'].default_value=.0013
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])
    # A broken sheen of collected water and tiny beads on each window.
    for tag in ('pane','television'):
        nt=M[tag].node_tree
        p=nt.nodes['Principled BSDF']
        p.inputs['Coat IOR'].default_value=1.333
        coord=next(n for n in nt.nodes if n.type=='TEX_COORD')
        vec=nt.nodes.new('ShaderNodeVectorMath')
        vec.operation='MULTIPLY'
        vec.location=(-1186,-669)
        vec.inputs[1].default_value=(1,1,.61)
        nt.links.new(coord.outputs['Object'],vec.inputs[0])
        drops=nt.nodes.new('ShaderNodeTexVoronoi')
        drops.location=(-865,-728)
        drops.inputs['Scale'].default_value=57.
        nt.links.new(vec.outputs[0],drops.inputs[0])
        dots=nt.nodes.new('ShaderNodeMapRange')
        dots.location=(-575,-787)
        dots.inputs['From Max'].default_value=.195
        dots.inputs['To Min'].default_value=1.
        dots.inputs['To Max'].default_value=0.
        nt.links.new(drops.outputs['Distance'],dots.inputs[0])
        wet=nt.nodes.new('ShaderNodeBump')
        wet.location=(-259,-709)
        wet.inputs['Distance'].default_value=.0025
        wet.inputs['Strength'].default_value=.63
        nt.links.new(dots.outputs[0],wet.inputs['Height'])
        nt.links.new(p.inputs['Normal'].links[0].from_socket,wet.inputs['Normal'])
        nt.links.new(wet.outputs[0],p.inputs['Normal'])
        nt.links.new(wet.outputs[0],p.inputs['Coat Normal'])
        p.inputs['Coat Roughness'].default_value=.078
        p.inputs['Coat Weight'].default_value=.751

def bead(a,x,y,z,r,length,tag='rain glass'):
    a.lathe(tag,(x,y,z),[(.001,-length),(.91*r,-length*.77),(r,-length*.52),(.57*r,-length*.11),(.74*r,.0015)],5)

def water_finish():
    m=material('rain glass','#82929B',.055,0,0,coat=.31)
    p=m.node_tree.nodes['Principled BSDF']
    p.inputs['IOR'].default_value=1.333
    p.inputs['Transmission Weight'].default_value=.816
    p.inputs['Base Color'].default_value=(*s.linear('#B3CDD3'),1)
    p.inputs['Coat Roughness'].default_value=.058

def collected_water():
    a=Batch('Beaded rims')
    z=LEVELS[0]
    for i in range(RAIL_BEADS):
        if i%4==0:
            x=rng.choice((-.233,-1.456,1.38,.27,.758,1.746))+U(-.082,.067)
            y=EDGE-U(.029,.041)
            h=z-.07+U(-.002,.002)
        elif i%4==1:
            x=U(-1.89,1.89)
            y=RY-.018
            h=z+(.695 if i%3==0 else .087)
        else:
            x=U(-1.927,1.927)
            y=RY-.035
            h=z+.867
        r=U(.00197,.00451)
        bead(a,x,y,h,r,r*U(1.45,3.16))
    a.finish()

def soft_leaves():
    for tag in ('leaf','olive','dark leaf','shoot','wither'):
        nt=M[tag].node_tree
        p=nt.nodes['Principled BSDF']
        p.inputs['Coat IOR'].default_value=1.334
        p.inputs['Coat Weight'].default_value=.62
        p.inputs['Coat Roughness'].default_value=.146
        p.inputs['Subsurface Weight'].default_value=0
        tr=nt.nodes.new('ShaderNodeBsdfTranslucent')
        tr.location=(168,446)
        tint=nt.nodes.new('ShaderNodeMixRGB')
        tint.location=(-86,623)
        tint.inputs[0].default_value=.213
        tint.inputs[2].default_value=(*s.linear('#C9D679'),1)
        nt.links.new(p.inputs[0].links[0].from_socket,tint.inputs[1])
        nt.links.new(tint.outputs[0],tr.inputs[0])
        mix=nt.nodes.new('ShaderNodeMixShader')
        mix.location=(440,370)
        mix.inputs[0].default_value=.286
        nt.links.new(p.outputs[0],mix.inputs[1])
        nt.links.new(tr.outputs[0],mix.inputs[2])
        nt.nodes['Material Output'].location=(710,128)
        nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])

# The tenant mends clothes by this window. Faded cotton with a two-colour
# roller print, cut from a single repeat made here and packed in the file.
def floral_print():
    size=PRINT_RES
    rows,cols=np.mgrid[:size,:size]/size
    paint=np.zeros((size,size,4),dtype=np.float32)
    paint[:]=(.965,.955,.866,1.)
    def ellipse(x,y,w,h,t,color,density):
        dx=(cols-x+.5)%1-.5
        dy=(rows-y+.5)%1-.5
        dist=((dx*cos(t)+dy*sin(t))/w)**2+((dy*cos(t)-dx*sin(t))/h)**2
        alpha=np.clip((1-dist)*9.,0,1)[...,None]*density
        paint[:,:,:3]*=1-alpha
        paint[:,:,:3]+=alpha*color
    leaves=(.184,.28,.255)
    dark=(.17,.194,.245)
    rose=(.62,.24,.163)
    for cx,cy,k in ((.241,.254,.51),(.741,.754,2.474)):
        # Sprays of leaves disappear into the weave.
        for i in range(3):
            t=k+i*2.18
            ellipse(cx+.158*cos(t),cy+.158*sin(t),.16,.005,t,leaves,.66)
            for j in range(3):
                r=.157+.059*j
                tt=t+(-1)**j*.78
                ellipse(cx+r*cos(t)+.049*cos(tt),cy+r*sin(t)+.049*sin(tt),.076,.027,tt,leaves,.64)
        for radius,n,scale,shade in ((.080,9,1.,dark),(.042,6,.632,rose)):
            for j in range(n):
                t=tau*j/n+k
                x=cx+radius*cos(t)
                y=cy+radius*sin(t)
                ellipse(x,y,.058*scale,.034*scale,t+.22,shade,.782)
                ellipse(x,y,.049*scale,.016*scale,t+.34,(.96,.89,.78),.49)
        ellipse(cx,cy,.021,.021,0,rose,.89)
    print_rng=np.random.default_rng(SEED+902)
    grain=print_rng.uniform(.91,1.045,(size,size,1))
    paint[:,:,:3]*=(grain+.023*np.sin(rows*161*tau)[:,:,None]+.023*np.sin(cols*141*tau)[:,:,None])
    tile=bpy.data.images.new('UPPER_Roller printed muslin',width=size,height=size,alpha=False,float_buffer=False)
    tile.colorspace_settings.name='Non-Color'
    tile.pixels.foreach_set(paint.ravel())
    tile.update()
    tile.pack()
    nt=M['gauze'].node_tree
    p=nt.nodes['Principled BSDF']
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.image=tile
    tex.location=(-715,917)
    coord=nt.nodes.new('ShaderNodeAttribute')
    coord.attribute_name='UPPER_repeat'
    coord.location=(-1001,916)
    nt.links.new(coord.outputs['Vector'],tex.inputs[0])
    for key in ('Base Color','Emission Color'):
        sock=p.inputs[key]
        mod=nt.nodes.new('ShaderNodeMixRGB')
        mod.location=(-315,1152 if key=='Base Color' else 890)
        mod.blend_type='MULTIPLY'
        mod.inputs[0].default_value=.91
        if sock.is_linked: nt.links.new(sock.links[0].from_socket,mod.inputs[1])
        else: mod.inputs[1].default_value=sock.default_value
        nt.links.new(tex.outputs[0],mod.inputs[2])
        nt.links.new(mod.outputs[0],sock)
    ob=next(o for o in col.objects if o.name.startswith('UPPER_Linen gauze'))
    uv=[]
    for w in (DRAPES[1][3],DRAPES[2][3]):
        for j in range(19):
            v=j/18
            for i in range(46):
                u=i/45
                uv.extend([(u*w*1.61+.014*sin(v*7+u*5))/.335,(-2.026*v+.012*sin(tau*5*u))/.335,0])
    ob.data.attributes.new('UPPER_repeat','FLOAT_VECTOR','POINT').data.foreach_set('vector',uv)
    def stir(x,y,z,f):
        t=f/24-.84*x
        w=np.clip((5.656-z)/2.03,0,1)**1.41
        return np.array([x+.013*w*np.cos(t*3.6+y*5),y+.029*w*np.sin(t*2.87+9*x+z),z+.007*w*np.sin(t*5+4*z)])
    # Move the pair of street-facing drapes and their sewn-on hems together.
    deform([o for o in col.objects if o.name.startswith(('UPPER_Linen gauze','UPPER_Linen jade','UPPER_Linen rose curtain','UPPER_Linen sill','UPPER_Linen binding','UPPER_Linen twine'))],stir)

def mending():
    material('lacquer','#211F1C',.263,.38,24,.00051,wear='#977642',coat=.42)
    material('vermilion','#964131',.625,0,34,.0005,wear='#5B3121')
    a=Batch('Mending table')
    x,y,z=.901,.552,4.423
    # Fold-down table. Backlit casting, flywheel and spool below the shelf.
    a.box('sill',(x,y,z-.023),(.816,.414,.051),.006)
    for dx in (-.346,.346):
        a.box('elm',(x+dx,y,z-.569),(.065,.281,1.122),.005)
        a.box('elm',(x+dx,y,z-.095),(.087,.383,.115),.006)
    a.box('lacquer',(x,y,z+.014),(.459,.198,.027),.008)
    a.box('bronze',(x-.124,y,z+.029),(.119,.123,.004),.001)
    a.rod('lacquer',(x+.111,y,z+.058),(x+.111,y,z+.204),.046,12)
    a.lathe('lacquer',(x+.111,y,z+.018),[(.078,0),(.077,.015),(.061,.029),(.05,.056),(.047,.073)],13)
    a.path('lacquer',[(x+.113,y,z+.153),(x+.096,y,z+.192),(x+.061,y,z+.211),(x-.075,y,z+.216),
                      (x-.143,y,z+.212)], [.048,.047,.044,.035,.041],13)
    a.lathe('lacquer',(x-.138,y,z),[(.029,.104),(.039,.123),(.041,.178),(.047,.218),(.039,.245),(.001,.252)],12)
    a.rod('steel',(x-.158,y,z+.03),(x-.158,y,z+.136),.0045,7)
    a.rod('steel',(x-.131,y,z+.038),(x-.131,y,z+.284),.0054)
    a.rod('bronze',(x-.061,y,z+.241),(x-.061,y,z+.315),.0048)
    a.lathe('vermilion',(x-.061,y,z+.251),[(.02,0),(.024,.007),(.021,.01),(.021,.047),(.024,.052),(.022,.056),(.001,.056)],11)
    a.rod('steel',(x+.091,y,z+.198),(x+.211,y,z+.198),.013,9)
    def spoke(t): return (x+.191+.035*sin(t),y-.061*sin(t),z+.198+.071*cos(t))
    a.path('lacquer',[spoke(t*tau/21) for t in range(21)],.012,7,True)
    for j in range(6):
        a.rod('lacquer',(x+.191,y,z+.198),spoke(j*tau/6),.006,5)
    a.path('twine',[(x-.061,y,z+.297),(x-.131,y,z+.276),(x-.182,y-.013,z+.118),(x-.16,y-.009,z+.034)],.0013,4)
    # Cotton measuring tape slipping off the table. Just tick marks, no lettering.
    def tape(u,v):
        t=max(0,(v-.497)/.503)
        return (x+.24+.021*u+.016*sin(7*v),y-.056-.306*min(v,.5)-.031*t,
                z+.009-.186*t-.008*u*t)
    a.grid('twine',tape,3,24)
    for j in range(20):
        a.rod('tar',tape(0,j/20),tape(.69 if j%4==0 else .34,j/20),.00078,4)
    # Jammed tin and shallow reels.
    a.lathe('vermilion',(x+.304,y,z),[(.084,0),(.088,.056),(.09,.066),(.078,.071),(.002,.071)],17)
    a.wheel('bronze',(x+.304,y,z+.058),.088,.004,19,5,True)
    for dx in (-.265,-.317):
        a.rod('twine',(x+dx,y-.071,z),(x+dx,y-.071,z+.065),.019,10)
    a.finish()

def house_gecko():
    # A toe-to-toe span of 49 mm reads only as a tiny silhouette in the wide.
    # Keep the four pads stuck to the pane as the throat pumps and tail unfurls.
    material('lichen','#736C52',.49,0,92,.00019,(1,1,.7),'#413B31',.23,.61)
    material('pearl','#AD9E78',.47,0,82,.00016,wear='#80704F',coat=.19)
    material('eye','#332926',.091,0,79,.00011,coat=.74)
    a=Batch('House gecko')
    # Local glass is XZ, cold side toward -Y, head up.
    spine=[(.034,.0008,.0014,.0013),(.032,.0007,.0046,.0024),(.027,.0011,.007,.004),
           (.021,.0006,.0079,.0056),(.016,.0002,.0052,.0046),(.012,0,.0056,.0044),
           (.008,-.0005,.007,.0054),(.001,-.0003,.0082,.0061),(-.009,.0008,.0084,.0054),
           (-.015,.0012,.0066,.0052),(-.02,.0013,.0062,.0045),(-.025,.001,.0042,.0037)]
    n=11
    vs=[(x+r*cos(t),-d+.88*d*sin(t)-.0012,z) for z,x,r,d in spine for t in (tau*j/n for j in range(n))]
    a.add('lichen',vs,[(k*n+j,(k+1)*n+j,(k+1)*n+(j+1)%n,k*n+(j+1)%n) for k in range(len(spine)-1) for j in range(n)],smooth=True)
    for q in (-1,1):
        a.rod('eye',(.006*q,-.008,.024),(.0079*q,-.009,.024),.00176,7)
        for front in (True,False):
            start=.011 if front else -.018
            lift=(.008 if q==1 else .004) if front else (.002 if q==1 else -.006)
            xx=.021*q
            zz=start+lift
            elbow=start+(-.006 if front else .011)+lift*.58
            a.path('lichen',[(q*.003,-.0069,start),(q*.009,-.0063,.5*(elbow+start)),
                  (q*.015,-.0057,elbow),(q*.018,-.0037,.5*(elbow+zz)),(xx,-.0017,zz)],[.0029,.0035,.0022,.0026,.00161],7)
            for i in range(5):
                t=(i-1.6)*.46
                off=q*.0062*sin(t)
                up=(1 if front else -1)*.0062*cos(t)
                a.path('pearl',[(xx,-.0017,zz),(xx+off*.79,-.0011,zz+.7*up),
                       (xx+off,-.00044,zz+up)], [.00066,.00056,.00097],5)
        for j in range(5):
            a.rod('pearl',(q*.004,-.0108,.012-.006*j),(q*.0038,-.0117,.013-.006*j),.00081,5)
    a.path('lichen',[(.001+.023*sin(3.86*t)*t+.014*t,-.0043+.0034*t,-.022-.066*t) for t in np.linspace(0,1,29)],
           [.00446*(1-t)**1.1+.00044 for t in np.linspace(0,1,29)],8)
    win,w=WINDOWS[1]
    # The outer east leaf opens -0.42 radians about its right edge.
    yaw=LEAF_YAW
    pivot=Vector((win+w/2-.022,base.WALL_Y-.074,LEVELS[0]+.426))
    p=pivot+Euler((0,0,yaw)).to_matrix()@Vector((-.081-(w/6-.022),-.01,.455))
    def move(x,y,z,f):
        t=f/24
        tail=np.clip((-.024-z)/.064,0,1)
        look=np.clip((z-.016)/.018,0,1)**1.27
        watch=np.exp(-((t-1.837)/.349)**2)-.61*np.exp(-((t-3.618)/.297)**2)
        dx=tail**1.57*(.016*np.sin(4*t-tail*3)+.009*np.sin(t*2+1.1))-.005*look*watch
        head=(abs(x)<.009)*look
        dy=-(.00047+.00045*np.sin(t*10.16))*head-.0017*abs(watch)*head
        return np.array([x+dx,y+dy,z+.19*dx*tail+.00087*watch*head])
    deform(a.finish(p,(0,-.293,yaw)),move)

# Pothos finds its way out through the wire ring and catches on the foot of the rail.
def creepers():
    x,y,r,h,count=POTS[1]
    z=LEVELS[0]+POT_LIFT[1]+h*.89
    for i,(span,drop,n) in enumerate(RUNNERS):
        a=Batch('Trailing pothos '+str(i))
        def runner(t):
            arc=min(1,t*4)
            return Vector((x+span*(.45*t+.55*t**1.83)+.023*sin(8*t+2*i),
                y-.163*sin(1.371*arc)+.118*t*t+.023*sin(t*9+1.81*i),
                z+.038*sin(arc*pi)+drop*(.74*t+.26*t*t)+.032*sin(6.7*t)))
        a.path('olive',[runner(j/29) for j in range(30)],[.0041-.0027*j/29 for j in range(30)],5)
        for j in range(n):
            t=(j+U(.314,.73))/n
            sign=(-1)**j
            pt=runner(t)
            root=pt+Vector((sign*U(.026,.055),U(-.056,-.023),U(-.012,.032)))
            a.path('stem',[pt,(pt+root)/2+Vector((0,0,.009)),root],.002,5)
            length=U(.072,.126)*(1-.29*t)
            width=length*U(.363,.497)
            angle=sign*U(.257,1.622)+i*.19
            down=Vector((sin(angle),U(-.44,.18),-cos(angle))).normalized()
            across=Vector((cos(angle),U(-.65,.64),sin(angle))).normalized()
            def leaf(u,v):
                q=v*2-1
                half=width*(.007+sin(pi*u)**.82)*(1+.418*cos(pi*u))
                lobes=.201*sin(pi*u)**1.01*abs(q)**1.3*(1+cos(pi*u))**2
                return tuple(root+length*(u-lobes*.355)*down+q*half*across+
                    Vector((0,-.018*sin(pi*u)+half*q*q*.489-.017*u**2,-.027*u**3)))
            m=rng.choice(['leaf','dark leaf','leaf','olive'])
            if i==0 and j in (2,8):m='shoot'
            if j==5:m='wither'
            a.grid(m,leaf,8,6)
            a.path('olive' if m=='dark leaf' else 'shoot',[leaf(k/8,.5) for k in range(9)],.00106,4,caps=False)
            if j%3==1:
                bead(a,*leaf(1,.5),.0026,.006)
        def sway(X,Y,Z,f):
            t=f/24-.414*x-.34*(z-Z)
            w=np.clip((z-Z+.045)/.505,0,1)
            return np.array([X+w*(.013+.021*np.cos(t*4.9-X*6)+.008*np.sin(t*9.1+Z*9)),
                            Y+w*.016*np.cos(6.6*t+X*16),Z+w*.012*np.sin(6.12*t+Z*8+X*3)])
        deform(a.finish(),sway)

def old_ties():
    # Hand-wrapped ties over the newer welds, a slipped brush mark and a replaced strap.
    a=Batch('Rail lashings')
    z=LEVELS[0]
    m='copper'
    for k,(x,h) in enumerate(((-1.337,.101),(.354,.871),(1.316,.702),(-.263,.111))):
        for side in (-1,1):
            for j in range(3 if k!=1 else 4):
                t=x+side*(.0085*j+.031)
                y=RY
                r=.024 if k!=1 else .044
                a.path('tape' if k in (3,1) else m,[(t+.003*sin(3*u+k),y+r*cos(u),z+h+r*sin(u)) for u in
                        (q*tau/11 for q in range(11))],.0041 if k==1 else .0032,5,True)
        xx=x+.043
        a.path(m,[(xx,y-r,z+h),(xx+.003,y-r-.016,z+h-.008),(xx+.031,y-r-.018,z+h-.027),
                  (xx+.026,y-r-.027,z+h-.051)],.0029,5)
    a.finish()
    # A scrap of faded indigo once used to secure the blind.
    b=Batch('Torn binding')
    x,y,h=1.704,RY-.022,z+.701
    b.path('faded',[(x+.014*cos(t*3),RY+.037*cos(t),h+.024*sin(t)) for t in (j*tau/15 for j in range(15))],.013,6,True)
    for q in (-1,1):
        def tie(u,v):
            return (x+.023*(u-.5)+q*.055*v+.008*sin(8*v),y-.015-.061*v+.01*cos(7*u+q*2*v),
                    h-(.161+.073*q)*v+.023*u*v*v)
        b.grid('faded',tie,6,16)
        fringe(b,'twill',lambda u:tie(u,1),.033,.91,8)
    blow(b,x,h,.213,.34,.792)

def pinstripes():
    # Low contrast stripes, faded almost away after many washings.
    nt=M['flax'].node_tree
    p=nt.nodes['Principled BSDF']
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name='UPPER_stripe'
    attr.location=(-962,1466)
    repeat=nt.nodes.new('ShaderNodeMath')
    repeat.operation='FRACT'
    repeat.location=(-688,1467)
    nt.links.new(attr.outputs['Fac'],repeat.inputs[0])
    ramp=nt.nodes.new('ShaderNodeValToRGB')
    ramp.location=(-426,1475)
    nt.links.new(repeat.outputs[0],ramp.inputs[0])
    e=ramp.color_ramp.elements
    e[0].position=.16
    e[0].color=(1.,1.,1.,1.)
    e.new(.232).color=(.48,.581,.604,1.)
    e.new(.291).color=(.52,.601,.629,1.)
    e.new(.34).color=(.992,.99,.99,1.)
    e.new(.419).color=(.62,.68,.72,1.)
    e[5].position=.445
    stripe=nt.nodes.new('ShaderNodeMixRGB')
    stripe.location=(-117,1243)
    stripe.blend_type='MULTIPLY'
    stripe.inputs[0].default_value=.717
    nt.links.new(p.inputs[0].links[0].from_socket,stripe.inputs[1])
    nt.links.new(ramp.outputs[0],stripe.inputs[2])
    nt.links.new(stripe.outputs[0],p.inputs[0])

def capillary_drops(tips):
    # Clear beads caught at the underside of the pipe. Stationary contact,
    # with a shiver at the bottom. Falling water belongs to LIFE.
    for i,(x,y,z) in enumerate(tips):
        a=Batch('Rain lip '+str(i))
        radius=.0047+.00065*(i%4)
        for dx in (-.011,.011):
            bead(a,dx,0,.003,.00215,.005)
        a.lathe('rain glass',XYZ,[(.00001,-.012),(radius*.75,-.011),(radius,-.008),
                (radius*.67,-.005),(.0027,-.002),(.004,.002),(.005,.003)],9)
        for ob in a.finish((x,y,z)):
            for f in range(-6,131,2):
                t=f/24
                ob.scale.z=1.24+.47*sin(6.7*t+1.57*i)+.41*sin((15.4+i)*t+i*1.29)
                ob.rotation_euler.y=.077*sin(12*t+i+1.34)+.052*sin(6.7*t)
                ob.keyframe_insert('scale',index=2,frame=f)
                ob.keyframe_insert('rotation_euler',index=1,frame=f)

def drying_shoes():
    """A pair of olive canvas school shoes hung up by their own laces, toe down."""
    material('canvas','#777549',.68,0,41,.0006,(1.5,1.5,.73),'#493D31',.1,.49)
    material('gum','#865037',.54,0,36,.00067,wear='#462E23',var=.45)
    material('foxing','#D3BA87',.55,0,24,.00058,(1,1,.68),'#806347',.24,.53)
    for pair in (-1,1):
        a=Batch('Draining canvas '+str(pair))
        x=.486+pair*.026
        hook=Vector((x,RY-.037,LEVELS[0]+.915))
        # Heel to toe cross sections. The right shoe turns to show the foxing.
        r=Euler((-.088,-.047*pair,1.15 if pair>0 else -.37)).to_matrix()
        heel=Vector((.483+pair*.054,-1.008,3.994-.036*pair))
        def xyz(X,Y,Z):
            return tuple(heel+r@Vector((X,Y,Z)))
        def section(t):
            l=max(0,sin(pi*t))**.34
            width=(.0405-.009*exp(-((t-.35)/.18)**2)+.011*exp(-((t-.76)/.205)**2))*l+.001
            height=(.055+.049*exp(-((t-.395)/.225)**2)-.024*t)*min(1.,l*1.6)
            curve=.010*t**8
            return (.009*pair*sin(4.5*t),width,height,curve)
        def sole(u,v,extra=0):
            t=.5-.5*cos(tau*u)
            m,w,h,b=section(t)
            side=1 if u<.5 else -1
            return xyz(m+side*w*(1+extra),.013-.021*v-b,-.249*t)
        a.grid('foxing',sole,36,2,True)
        a.grid('jug',lambda u,v:sole(u,.26+.183*v,.018),36,1,True)
        def tread(u,t):
            m,w,h,b=section(t)
            return xyz(m+w*(2*u-1),.013-b,-.249*t)
        a.grid('gum',tread,2,24)
        for j in range(15):
            t=.072+.061*j
            a.path('gasket',[tread(.091,t),tread(.47,t+.027),tread(.91,t)],.0026,4,caps=False)
        def upper(q,t,u):
            m,w,h,b=section(t)
            cut=min(.923,max(.0,1.17*(.414-t)*6))
            if t>.414: cut=.293*max(0,1-((t-.446)/.241)**2)**.46
            ang=u*(pi/2-cut)
            return xyz(m+q*w*(.966*cos(ang)+.027*sin(39*t)*sin(pi*u)),
                      -.005-h*sin(ang)-b,-.249*t)
        for q in (-1,1):
            a.grid('canvas',lambda u,v:upper(q,v,u),6,23)
            a.grid('foxing',lambda u,v:upper(q,.799+v*.201,u),6,5)
            a.path('foxing',[upper(q,.813,k/6) for k in range(7)],.0022,4)
            a.path('lace',[upper(q,.70*k/20,1) for k in range(21)],.0026,5)
            a.path('canvas',[upper(q,.168+.591*k/10,.47) for k in range(11)],.003,4)
        def tongue(u,t):
            m,w,h,b=section(t)
            return xyz(m+w*.58*(2*u-1),-.002-h*.935-b+.006*(2*u-1)**2,-.249*t)
        a.grid('canvas',lambda u,v:tongue(u,.32+v*.405),5,9)
        def eye(q,t):
            return Vector(upper(q,t,1))
        for k in range(5):
            t=.436+.055*k
            for q in (-1,1):
                anchor=eye(q,t)
                a.rod('bronze',anchor,anchor+r@Vector((0,-.004,0)),.0055,7)
                if k:
                    end=eye(-q,t-.055)
                    a.path('lace',[anchor,(anchor+end)/2+r@Vector((0,-.009-.002*q,0)),end],.00345,5)
                else:
                    a.path('lace',[hook,hook+Vector((q*.006,-.046,-.003)),
                        (hook+anchor)/2+Vector((q*.004,-.024,-.013)),anchor],.0031,5)
        a.rod('canvas',xyz(0,-.007,-.002),xyz(0,-.049,-.009),.012,8)
        a.path('lace',[hook,hook+Vector((.006*pair,-.029,-.009)),hook+Vector((-.008,-.028,-.027)),
                 hook+Vector((-.011,-.006,-.006)),hook],.004,5)
        leak=hook+Vector((-.012,-.057,-.078-.05*pair))
        a.path('lace',[hook,hook+Vector((-.02,-.035,-.001)),leak],.0026,4)
        a.rod('gum',leak,leak+Vector((.002,-.002,-.016)),.003,5)
        def lean(X,Y,Z,f):
            t=f/24-.75
            d=(hook.z-Z)
            # Rock about the rail; lower ends are free to twist a little.
            k=.044+.063*np.sin(4.02*t)+.021*np.sin(7.41*t+pair*.51)
            l=.016*np.sin(5.21*t+pair*.79)-.014
            return np.array([X+k*d,Y+l*d,Z+k*(X-hook.x)+l*(Y-hook.y)+.5*d*(k*k+l*l)])
        deform(a.finish(),lean)
    a=Batch('Loop over handrail')
    a.path('lace',[(.515,RY-.04,4.215),(.493,RY+.032,4.222),(.471,RY+.035,4.204),(.458,RY-.04,4.212)],.004,5)
    a.path('lace',[(.49,RY-.01,4.219),(.503,RY-.031,4.235),(.524,RY-.024,4.229),(.493,RY-.01,4.217)],.004,5)
    a.finish()

def sprouting_tin():
    """Scallion ends stood in a salvaged tea tin, wired to the foot rail."""
    a=Batch('Scallion ends')
    x,y,z=-1.594,-.936,LEVELS[0]-.001
    a.lathe('jug',(x,y,z),[(0,0),(.061,0),(.059,.038),(.058,.132),(.062,.142),(.058,.147),(.055,.111)],18)
    for k in (.008,.132,.146):
        a.wheel('steel',(x,y,z+k),.06,.003,16,4,True)
    for k,h in ((.031,.004),(.04,.013),(.118,.006)):
        a.rod('salts',(x,y,z+k),(x,y,z+k+h),.0604,16,caps=False)
    for h in (.073,.083):
        a.path('copper',[(x-.129,RY+.018,z+h-.005),(x-.057,y-.042,z+h),(x-.004,y-.066,z+h+.006),
                          (x+.053,y-.039,z+h+.008),(x+.116,RY+.018,z+h+.002)],.0028,4,True)
    a.rod('soil',(x,y,z+.12),(x,y,z+.132),.056,12)
    a.finish()
    a=Batch('Regrowth')
    rand=random.Random(873)
    for j in range(7):
        xx=x+.035*cos(2.4*j)
        yy=y+.035*sin(2.4*j)
        a.rod('milk',(xx,yy,z+.122),(xx,yy,z+.166),[.012,.009],7)
        for k in range(2):
            d=rand.uniform(-.089,.086)
            s=rand.uniform(.053,.179)
            curl=.121 if j==2 else rand.uniform(.002,.047)
            a.path(('shoot','leaf','olive')[(2*j+k)%3],[(xx+d*t**1.55,yy-.029*t*sin(j+k*2),z+.153+s*t-curl*t**3)
                        for t in (0,.37,.79,1)], [.008,.0067,.004,.001],5)
    def wave(X,Y,Z,f):
        d=np.clip((Z-z-.14)/.155,0,1.4)**1.58
        dx=d*(.015+.021*np.sin(4.23*f/24+X*19)+.009*np.cos(7.8*f/24+Y*27))
        return np.array([X+dx,Y+dx*.28,Z-.32*dx])
    deform(a.finish(),wave)

def small_wash():
    """Front projection below the bamboo blind, with a clip hoop for small washing."""
    cotton('marigold','#C69954','#735D3F')
    cotton('claret','#813B36','#674547')
    cotton('coal knit','#575758','#56524E')
    cx,cy,cz=1.669,-1.26,3.777
    a=Batch('Airer bracket')
    a.box('rust',(1.602,RY-.03,3.998),(.086,.026,.083),.003,(0,.058,0))
    for x in (1.572,1.625):
        a.rod('bronze',(x,RY-.06,4.011),(x,RY-.034,4.015),.008,6)
    a.path('steel',[(1.602,RY-.04,4.003),(1.603,RY-.16,3.939),(cx,cy+.032,3.943),
                    (cx,cy,3.964),(cx,cy-.006,3.981)],.0075,7)
    a.finish()
    b=Batch('Clip ring')
    def rim(t):
        return (cx+.165*cos(t),cy+.076*sin(t),cz+.026*cos(t+.4))
    b.path('iron',[rim(j*tau/26) for j in range(26)],.0054,6,True)
    for t in (.754,3.44,5.24):
        b.rod('twine',rim(t),(cx,cy,3.971),.0035,4)
    for k,t in enumerate((3.26,4.41,5.30,.08,.79,1.83,2.37)):
        x,y,z=rim(t)
        for q in (-1,1):
            b.box(('cane','split','vermilion','jade','sill','mat','cane')[k],
                  (x,y+.007*q,z),(.013,.008,.053+.006*cos(t)),.0014,(q*.108,.2*sin(t*4),0))
        b.rod('solder',(x-.01,y,z),(x+.01,y,z),.0055,6)
    b.finish()
    for i,(t,tag,length) in enumerate(((3.26,'coal knit',.342),(4.41,'binding',.251),
                                        (5.30,'claret',.325),(.08,'binding',.234))):
        x,y,z=rim(t)
        a=Tailor('Peg wash '+str(i))
        if i!=2:
            # Tube sock. Narrow folded ankle, projecting heel then rounded cotton toe.
            def sock(u,v,d=0):
                q=tau*u
                flare=max(0,(v-.60)/.4)
                turn=1 if i==3 else -1
                top=.037-.017*min(1,v*2)+.014*exp(-((v-.59)/.089)**2)
                w=top*(max(0,1-v**11)**.45)+.001+d+.0023*sin(3*q+7*v)
                return (x+turn*(flare**1.45*.086-.012*sin(v*5))+.005*v+w*cos(q),
                        y+w*.57*sin(q)+.005*sin(5*q+11*v)+.007*sin(9*v)-(.056 if i==0 else .011)*v,z-.007-length*v+.039*flare**2+.007*cos(q)*v+.023*flare*cos(q)*turn*(1-v**10))
            a.panel(tag,sock,12,20,True)
            for j in range(2):
                a.grid('twill' if not i else 'blue',lambda u,v:sock(u,.069+.042*j+.022*v,.0016),12,1,True)
        else:
            def hanky(u,v):
                return (x+(.041+.103*v)*(u-.5)+.01*sin(8*v),y-.02-.016*sin(24*u+v*3)-.006*sin(v*12),
                        z-.007-v*length+.047*v*(u-.5)+.008*sin(u*7)*v)
            a.panel(tag,hanky,19,16)
            for v in (.916,.959):
                a.path('lace',[hanky(j/18,v) for j in range(19)],.0024,4)
            fringe(a,'lace',lambda u:hanky(u,1),.793,.93,5)
        blow(a,x,z-.015,length,.265+.027*i,i*1.58)
    # An older towel is pinned flat behind the primary washing. A narrow
    # ochre wash mitt has been wrung out and hung by its loop beside the basin.
    for i,(x,y,z,w,h,tag) in enumerate(((-1.808,-.908,4.012,.18,.646,'ochre'),(.377,-.931,3.613,.104,.181,'marigold'))):
        a=Tailor('Peg wash '+str(i+4))
        if i:
            a.path('twine',[(x-.024,y,z),(x-.016,RY-.009,z+.05),(x+.034,RY+.01,z+.054),(x+.06,y+.014,z+.043),(x+.024,y,z)],.004,5)
        else:
            for q in (-1,1):
                a.box('cane',(x+q*.06,y+.026,z+.009),(.018,.069,.033),.002,(.33,q*.23,0))
        def drape(u,v):
            return (x+w*(u-.5)*(.88+.1*sin(v*4+u*3))+.007*sin(6*v),y-.016*sin(23*u+2*v)-.005*v,
                    z-h*v+.023*(u-.5)*v+.007*sin(14*u)*v)
        a.panel(tag,drape,17,14)
        for v in (.093,.89,.934):
            a.grid('thread' if i else 'claret',lambda t,q:drape(t,v+q*.021),17,1)
        blow(a,x,z-.021,h,.153 if not i else .204,i*2.57)

def lime_breaks():
    """Corrosion has split the shallow cover along one of the reinforcing bars."""
    a=Batch('Burst cover')
    z=base.CEILING_Z
    rand=random.Random(803)
    R=rand.uniform
    x0,x1=-.872,-.441
    xmid=(x0+x1)/2
    def at(t):return (x0+(x1-x0)*t,EDGE-.012-.005*sin(pi*t),z+.089-.014*sin(pi*t)+.005*t)
    a.path('rust',[at(i/13) for i in range(14)],.0075,8)
    for j in range(18):
        p=at(.064+.051*j)
        a.rod('copper' if j%6==1 else 'gasket',p,(p[0]+.004,p[1],p[2]),.009,6,caps=False)
    for t in (.27,.76):
        x,y,h=at(t)
        a.path('rust',[(x-.025,y+.026,z+.118),(x-.013,y-.009,h+.008),(x-.011,y-.011,h-.012),
                       (x-.012,y+.014,z+.028)],.004,5)
    # Broken aggregate: shallow, split stone pyramids above and below the bar.
    for j in range(100):
        t=R(.005,.999)
        x,y,h=at(t)
        dz=R(.013,.057)*(-1 if j%3 else 1)
        H=h+dz
        Y=EDGE-(.038 if H>z+.105 else .018 if H<z+.041 else .002)
        width=R(.006,.022)
        v=[(x+width*cos(u),Y+R(-.006,.009),H+width*R(.33,.8)*sin(u)) for u in (0,1.38,3.37,4.4)]
        v.append((x+.004,Y-R(.008,.019),H-.004))
        a.add(rand.choice(('aggregate','stone','stone','rust','salts','mortar')),v,[(i,(i+1)%4,4) for i in range(4)])
    # Old mortar seams, visible hairline tangents at both ends of the patch.
    for x,q in ((x0,-1),(x1,1)):
        a.path('tar',[(x+t*q*.109,EDGE-.001,z+.087-.024*t+R(-.004,.006)) for t in np.linspace(0,1,10)],
               [.0026-.00019*j for j in range(10)],4,caps=False)
    a.finish()

def open_scupper(a,i,tube,r,across,up):
    # Worn wire mesh on two of the outlets and curled repair tape on two elbows.
    if i in (1,4):
        for j in (-1,0,1):
            d=j*r*.44
            w=sqrt((r-.002)**2-d*d)
            for q,u in ((across,up),(up,across)):
                p=tube(.994)+q*d
                a.path('copper' if i==1 else 'rust',[p+u*w,p+Vector((0,-.004,0)),p-u*w],.00163,4)
    if i in (0,3):
        def patch(t):
            return tube(.273+.421*t)+(r+.004)*(cos(7.4*pi*t)*across+sin(7.4*pi*t)*up)
        a.path('tape',[patch(j/34) for j in range(35)],.0083,5)
        a.rod('solder',tube(.714),tube(.802),r+.011,15,caps=False)
        a.box('steel',tube(.783)-up*(r+.012),(.034,.019,.013),.002,(.2,.1,.157*i))
        # Each is a short elbow, curving down behind the mouth flange.
        def bend(t):
            return tube(.814+.213*t)+up*(.0095*sin(pi*t))
        a.path('copper' if i==0 else 'pottery',[bend(j/6) for j in range(7)],r+.001,12,caps=False)
    if i==2:
        for j in (0,1):
            a.path('steel',[tube(.54+j*.222)+r*1.11*(cos(t)*across+sin(t)*up)
                            for t in np.linspace(0,tau,14)[:-1]],.003,4,True)
    # Crescent of retained water dark against the wet, irregular lip.
    if i in (0,2,3):
        a.path('rain glass',[tube(.918)-up*(r*.69)+across*(r*.57*j) for j in (-1,0,1)], [.0027,.007,.0035],6)

def runoff_vegetation():
    # Moss and volunteer ferns in two pockets. Only the fronds are free.
    rand=random.Random(8913)
    R=rand.uniform
    a=Batch('Moss')
    b=Batch('Wall fern')
    z=base.CEILING_Z
    for idx,x in enumerate((-1.121,1.335)):
        for j in range(65):
            t=R(-1,1)
            w=R(.002,.017)*(1-.61*abs(t))
            xx=x+t*.147
            yy=EDGE-.039
            h=z+.155+R(-.005,.009)
            p=[(xx+w*cos(t),yy+w*.58*sin(t),h+R(-.005,.003)) for t in (0,1.75,3.24,4.51)]
            p.append((xx+.001,yy-.006,h+w*.78))
            a.add(rand.choice(['dark leaf','olive','leaf','stem']),p,[(i,(i+1)%4,4) for i in range(4)],smooth=True)
        for j in range(11):
            xx=x+.075*(1-idx*2)+R(-.056,.031)
            w=R(.006,.019)
            length=R(.053,.151)
            theta=R(-1.35,1.32)
            dr=Vector((sin(theta),-.332,cos(theta)))
            side=Vector((cos(theta),-.185,-sin(theta)))
            root=Vector((xx,EDGE-.038,z+.152))
            def blade(u,v):
                return tuple(root+length*(dr*u-Vector((0,.096,u*.496))*u)+
                     w*(.008+sin(pi*u)**.61)*(side*(2*v-1)+Vector((0,(2*v-1)**2*.37,0))))
            b.grid(rand.choice(('dark leaf','shoot','leaf','olive','wither','leaf')),blade,5,2)
    def flutter(X,Y,Z,f):
        d=np.clip((Z-3.272)*7+(EDGE-Y-.038)*4,0,1)
        t=f/24-.33*X
        dx=(.016+.021*np.sin(5.4*t-11*X)+.008*np.sin(11.5*t+14*Z))*d*d
        return np.array([X+dx,Y+.28*dx,Z-.28*dx])
    deform(b.finish(),flutter)
    a.finish()

def underside():
    """The visible seam above the shop. Plaster feathered up to the foot of
    the slab, a beaten lead flashing and late electrical work, all above 3.12."""
    z=base.CEILING_Z
    a=Batch('Construction joint')
    rand=random.Random(6906)
    R=rand.uniform
    material('whitewash','#D5CDB6',.58,.01,14,.00153,(.68,2,1.4),'#685343',.06,.66)
    material('zinc','#A5ADA1',.45,.51,18,.00134,(.35,2,1.1),'#724328',.23,.56)
    material('cloth wire','#AD8451',.59,.06,26,.00068,(.51,1,1.06),'#56412A',.15,.65)
    # Thin irregular caulking over the inside wall joint.
    xs=[-1.945+i*.015 for i in range(260)]
    lo=0
    for j,x in enumerate(xs):
        if j==0:
            prev=[(x,Y0-.002,z+.001),(x,Y0-.014,z+.023),(x,Y0-.037,z+.052)]
            continue
        lo=.63*lo+R(-.005,.004)
        y=Y0+R(-.004,-.001)
        group=sin(4.17*x)+.38*sin(18*x)+.51*lo
        points=[(x,y,z+.001+abs(lo)*.72),(x,y-.017-lo,z+.024+lo),(x,y-.039+lo,z+.055)]
        a.add('whitewash' if group>-.45 else 'retouched' if group>-.9 else 'aggregate',
              prev+points,[(0,3,4,1),(1,4,5,2)])
        prev=points
    # Salvaged strips, overlapped and riveted instead of continuous metal.
    for x0,x1 in ((-.516,.097),(.073,.441),(.454,.593),(.811,1.108),(1.52,1.722)):
        y=Y0-.027+R(-.002,.002)
        h=z+.012
        a.box('zinc' if x0<.5 else 'downpipe',((x0+x1)/2,y,h),(x1-x0,.034,.017),.003,(R(-.1,.1),R(-.009,.009),0))
        for x in (x0+.028,x1-.023):
            a.rod('rust',(x,y,h),(x,y,z+.002),.012,8)
            a.rod('bronze' if x<0 else 'steel',(x,y,h),(x,y,z+.0007),.007,6,smooth=False)
            a.rod('rust',(x,y,h),(x,y-.019,h),.0065,6,smooth=False)
    for x,t in ((.061,-1),(.756,1),(1.414,1),(-1.057,-1)):
        # A star of cracks issuing from each corroded fixing.
        for j in range(3):
            dx=t*R(.051,.142)
            off=R(-.018,.019)
            yy=Y0-.063
            xx=x
            a.path('gasket',[(xx+dx*k/8+R(-.006,.006),yy-.018*j*k+off*sin(k*2.32),z+.049)
                             for k in range(9)], [.0018-.00014*k for k in range(9)],3,caps=False)
    a.finish()
    # Secondary paired cloth lead and copper splice straps behind the porcelain.
    b=Batch('Woven leads')
    xlist=(-1.701,-1.297,-.903,-.488,-.211,.13,.475,.837,1.046,1.297,1.603,1.765)
    for side in (0,1):
        p=[]
        for i,(x,xx) in enumerate(zip(xlist,xlist[1:])):
            for j in range(7):
                t=j/7
                x1=x+t*(xx-x)
                wiggle=sin(6.2*x1)
                y=-.179-.017*side+.021*wiggle-.053*4*t*(1-t)*(.71+.36*sin(5*i+side*.4))
                h=z+.035+.004*cos(i*tau*t)-.021*sin(pi*t)
                p.append((x1,y,h))
                if j or side: continue
                b.box('zinc' if i in (1,5,8) else 'rust',(x1,y-.012,z+.043),(.032,.085,.025),.002,(.0,0,.054*cos(i*3)))
                b.box('steel',(x1,y-.011,z+.024),(.019,.057,.008))
                for q in (-1,1):
                    b.rod('bronze',(x1,y-.011+.029*q,z+.019),(x1,y-.011+.029*q,z+.051),.006,6,smooth=False)
        p.extend([(xlist[-1],-.176,z+.027),(1.803,-.129,z+.019),(1.801,-.116,z+.005)])
        b.path('cloth wire' if side else 'gasket',p,.0065,5)
    for x in (.199,-.868,1.591):
        y=-.165+.011*sin(x)
        b.box('gasket',(x,y,z+.026),(.081,.083,.043),.005)
        b.box('zinc',(x,y,z+.009),(.08,.082,.013),.002)
        b.box('vermilion' if x<0 else 'twine',(x,y-.017,z+.002),(.056,.021,.002),.0005,(0,0,.113))
        for i in range(3):
            b.box('tape',(x-.017+.009*i,y-.02,z+.0008),(.003,.012,.001),.0002)
        for t in (-1,1):
            b.rod('rust',(x+t*.032,y+.022,z+.0006),(x+t*.032,y+.022,z+.024),.0067,7)
    # Hinged cover at the west end. One missing bolt, one heavily oxidised.
    x,y=-1.295,-.501
    b.box('elm',(x,y,z+.048),(.307,.224,.029),.004,(0,0,.074))
    b.box('zinc',(x,y,z+.028),(.243,.18,.036),.006)
    b.box('gasket',(x,y,z+.014),(.247,.181,.014),.003)
    b.box('iron',(x,y,z+.006),(.254,.192,.011),.003)
    b.box('milk',(x,y,z+.0015),(.117,.051,.0025),.001,(0,0,-.037))
    for k in range(4):
        b.box('smoke',(x-.035+k*.022,y,z+.0004),(.013,.027,.0006),.0002)
    for side in (-1,1):
        b.rod('milk',(x+.119*side,y,z+.029),(x+.154*side,y,z+.029),.02,9)
        b.rod('copper',(x+.132*side,y,z+.029),(x+.142*side,y,z+.029),.023,9)
        for j in (-1,1):
            if side==j==1: continue
            b.rod('rust' if side==j else 'bronze',(x+.105*side,y+.077*j,z+.0005),(x+.105*side,y+.077*j,z+.02),.01,6,smooth=False)
    for k in range(2):
        b.path('cord' if k else 'cloth wire',[(x+.155,y,z+.027),(-1.051,y-.021,z+.024),(-.965,y-.043-k*.014,z+.017),
                 (-.788,y-.015-k*.018,z+.014),(-.656,-.444,z+.034),(-.632,-.323,z+.021),(-.627,-.118,z+.026)],.007,5)
    b.path('tar',[(x-.15,y,z+.029),(x-.26,y,z+.021),(x-.313,y-.031,z+.034),(-1.626,-.674,z+.019)],.007,5)
    b.finish()

def basket_swing(X,Y,Z,f):
    """Pendulum from the long cord, scarcely perceptible twist at the basket."""
    d=np.maximum(0.,6.054-Z)
    t=f/24-.45
    theta=.0135+.017*np.sin(2.24*t-.19)+.0058*np.sin(3.81*t)
    phi=.0098*np.sin(2.11*t+.62)
    twist=.067*np.sin(2.41*t+.8)
    u=np.clip(d/1.65,0,1)
    return np.array([X+d*theta-u*twist*(Y+.558),Y+d*phi+u*twist*(X-.741),
                     Z+u*(theta*(X-.741)+phi*(Y+.558)+.5*d*(theta**2+phi**2))])

def rail_storage():
    """A broken flowerpot, jars, a stiff palm brush and returned glass."""
    rand=random.Random(813)
    z=LEVELS[0]
    a=Batch('Spare pots')
    # Small disused pot on its side, lodged against the return baluster.
    a.lathe('red slip',XYZ,[(.006,0),(.049,0),(.052,.014),(.083,.129),(.093,.131),(.093,.152),
                            (.076,.153),(.043,.016),(.006,.016)],18)
    for h,r in ((.125,.081),(.144,.093)):
        a.wheel('salts' if h>.13 else 'rust',(0,0,h),r,.0031,18,4,True)
    a.path('tar',[(-.004,.092,.152),(-.007,.094,.139),(-.019,.083,.115),(-.013,.074,.101),
                  (-.027,.066,.091),(-.026,.062,.06)],.003,4)
    a.finish((1.736,-.533,z+.049),(1.32,.083,.28))
    b=Batch('Jars for soaking')
    for i,(x,y) in enumerate(((-.988,-.711),(-1.12,-.695),(.153,-.687),(.035,-.413))):
        h=(.147,.183,.115,.248)[i]
        r=(.051,.043,.063,.052)[i]
        b.lathe(('china','glass bottle','jade','jug')[i],(x,y,z-.001),
                [(.72*r,0),(r,.009),(.96*r,h*.71),(.61*r,h*.89),(.58*r,h),(.43*r,h),(.43*r,h-.018)],14)
        b.wheel('blue' if not i else 'salts',(x,y,z+h),r*.589,.004,13,4,True)
        if i in (1,3):
            b.rod('cane',(x,y,z+h-.014),(x,y,z+h+.02),.021,9)
            b.rod('twine',(x,y,z+h*.306),(x,y,z+h*.51),r,13,caps=False)
        if not i:
            for k in range(5):
                b.rod('cane',(x,y,z+h-.04),(x+rand.uniform(-.06,.02),y+rand.uniform(-.039,.038),
                                z+h+rand.uniform(.084,.164)),.006,6)
    # A scrub brush in the blue basin, its handle leaning out to the right.
    b.rod('sill',(.957,-.552,z+.23),(1.086,-.519,z+.497),.017,9)
    for j in range(21):
        t=tau*j/21
        p=(1.066+.014*cos(t),-.519+.014*sin(t),z+.456)
        b.rod('gold' if j%4 else 'cane',p,(1.091+.047*cos(t),-.519+.047*sin(t),
            z+.566+rand.uniform(-.024,.011)),.0055,4)
    b.wheel('copper',(1.08,-.519,z+.491),.026,.005,12,4,True)
    b.finish()
    # A spare bottle laid down between the feet of the clothes airer.
    c=Batch('Empty bottle')
    c.lathe('glass bottle',XYZ,[(0,0),(.035,0),(.036,.158),(.029,.189),(.013,.211),(.012,.264),(.017,.265),(.017,.276),(.009,.276)],12)
    c.rod('twine',(0,0,.054),(0,0,.139),.0363,12,caps=False)
    c.finish((-.238,-.741,z+.036),(.08,1.571,-.08))

def sparrow_nest():
    """An old ring bracket holds a handful of interwoven stems and fibres."""
    x,y,z=1.676,-.95,3.407
    a=Batch('Abandoned sparrow nest')
    a.wheel('rust',(x,y,z-.012),.081,.0067,16,5,True)
    for q in (-1,1):
        a.path('iron',[(x+q*.052,y-.062,z-.012),(x+q*.069,y-.012,z-.021),(x+q*.069,RY,z-.017)],.007,5)
    a.lathe('elm',(x,y,z-.046),[(.003,0),(.051,.011),(.086,.042),(.103,.081),(.085,.079),(.031,.032)],13)
    rand=random.Random(434)
    R=rand.uniform
    for j in range(76):
        t=j*2.39
        dr=R(.047,.079)
        h=R(-.024,.048)
        dt=R(.54,1.83)
        points=[]
        for i in range(5):
            angle=t+i*dt*.25
            r=.079+.29*h+R(-.006,.011)+(.014 if i in (0,4) else 0)
            points.append((x+r*cos(angle),y+r*sin(angle),z+h+R(-.011,.011)+dr*.27*sin(3*angle)))
        a.path(rand.choice(('twine','hide','elm','mat','cane','split')),points,R(.0013,.0037),3,caps=False)
    a.finish()

def crooked_hooks():
    for i,(x,theta) in enumerate(((.858,-.04),(.874,.19),(.902,.34))):
        a=Batch('Rail hanger '+str(i))
        a.path('copper' if i==1 else 'steel',[(0,.053,-.025),(0,.051,.012),(0,.021,.024),(0,-.008,.007),
                (0,-.012,-.047),(.002,-.037,-.082)],.0034,5)
        m=('copper','solder','rust')[i]
        a.path(m,[(.001,-.037,-.076),(-.132,-.044,-.157+.009*i),(-.159,-.044,-.162+.009*i),
                  (-.153,-.046,-.183+.009*i),(.072,-.056,-.179),(.168,-.05,-.18-.014*i),(.133,-.04,-.159-.01*i)],.003,5,True)
        items=a.finish((x,RY-.029,4.008))
        for ob in items:
            for f in range(-6,135,5):
                t=f/24-.34*x
                ob.rotation_euler.z=theta+.076*sin(t*4.7+i*.45)+.034*sin(t*9.5)
                ob.rotation_euler.x=-.224-.077*i-.084*cos(4.7*t+.36*i)
                ob.rotation_euler.y=.067*sin(5.4*t+.58*i)+.044
                ob.keyframe_insert('rotation_euler',frame=f)

def splice_flags():
    # Frayed remnants of the old cloth wire binding, kept up in the recess.
    z=base.CEILING_Z
    for k,(x,w,m) in enumerate(((1.603,.153,'salts'),(.475,.098,'vermilion'))):
        y=-.195+.021*sin(6.2*x)
        a=Batch('Cloth splice '+str(k))
        a.box('tape',(x,y,z+.027),(.039,.052,.027),.004,(0,0,.117))
        def strip(u,v):
            return (x+u*w+.006*sin(v*5+u*9)*u,y+.031*(v-.5)-u*(.046+.049*k),
                    z+.023-.01*sin(2*u)+.005*sin(6*u+4*v)*u+.003*sin(u*8))
        a.grid(m,strip,17,4)
        for u in (.28,.36,.83):
            a.grid('gasket' if not k else 'cane',lambda s,v:strip(u+.029*s,v),2,4)
        for j in range(10):
            pt=Vector(strip(1,j/10))
            a.rod('twine' if j%4==2 else m,pt,pt+Vector((.01+.009*sin(41*j),-.012,.003*cos(j*5))),.0013,4)
        def move(X,Y,Z,f):
            t=f/24-.38*x
            u=np.clip((X-x-.019)/w,0.,1.13)
            v=.87*np.sin(7.46*t-3*u)+.47*np.sin(13.51*t-6*u+2*k)
            return np.array([X+.011*v*u,Y+.021*u*v,Z+.0052*u*np.sin(7.46*t-5*u+1.8)])
        deform(a.finish(),move)

def frame_shoes():
    # Old cast toe plates on the foremost edge of the cantilever supports.
    a=Batch('Soffit anchors')
    z=base.CEILING_Z
    for j,x in enumerate(SUPPORT_X):
        a.box('downpipe' if j!=2 else 'rust',(x,-.845,z+.006),(.117,.079,.011),.002)
        for q in (-1,1):
            a.rod('bronze' if j==1 else 'solder',(x+.035*q,-.857,z+.0005),(x+.035*q,-.857,z+.021),.009,6,smooth=False)
    a.finish()
