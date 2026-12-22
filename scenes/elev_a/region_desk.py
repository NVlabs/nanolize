"""The first mark | steel watch office. All dimensions in metres.
Local space is the hall floor at DESK_FRONT, looking north into the office.
The board and the glazing have their own local coordinates, relative to
the datums provided by the lead. All cues are in first-row (S2) time.
"""
import math
import random
from math import pi, sin, cos, tau, radians
import bpy
from mathutils import Vector
import base
import shared

SEED = 12030606
PANES = 3
MULLIONS = (-1.44, 1.46)
SCREWS = 24
CLIPS = 10
WASHERS = 3
BLIND_LEAVES = (16,18)
CLOCK_MARKS = 12
ROOF_RUNS = (-2.777,-2.711,1.456)
GLASS_ROWS = 25
CORD_TURNS = 26
SLAT_SEED = 7881
GUARDS = 4
WATCH_FLOOR = .89
LIGHT_WATTS = (88,72)
LETTER_POWER = 1.08
CROSSING = (12,55)
STRIDES = 2.17
LEG_LENGTH = .449
PFX = 'DESK_'

def local(pt):
    return tuple(Vector(pt)-Vector(base.DESK_FRONT))

class Office(shared._Build):
    """Use the same machined edges and material convention as 07."""
    def __init__(self):
        self.p, self.root = PFX, None
        self.collection = bpy.data.collections.new('DESK')
        bpy.context.scene.collection.children.link(self.collection)
        self.root = self.empty('Watch office',base.DESK_FRONT)
        self.m = {}
        self.rnd = random.Random(SEED)
        self.size = base.DESK_SIZE
        self.board = local(base.BOARD)
        self.glass = local(base.GLASS)
        self.sill = self.glass[2] - base.GLASS_SIZE[2]*.5

class Batch(shared._Fittings):
    def finish(self,name,bevel=0,parent=None):
        for mat,(v,f,s) in self.groups.items():
            ob=self.b.mesh(name,v,f,mat,bevel,parent)
            ob.data.polygons.foreach_set('use_smooth',s)
        self.groups.clear()

def emitter(b,name,color,power):
    mat=b.mat('EMIT_'+name,color,.015,.43)
    p=mat.node_tree.nodes.get('Principled BSDF')
    p.inputs['Emission Color'].default_value=shared.linear(color)
    p.inputs['Emission Strength'].default_value=power
    mat.cycles.emission_sampling='NONE'
    return mat

def materials(b):
    m=b.m
    for name in ('ivory','ink','graphite','rubber','copper','alloy'):
        m[name]=shared.material(name,PFX)
    m['paint']=shared._finish(b.mat('Storm enamel','#63747B',.32,.365),(2.9,1,.6),.39,'#625649',.652)
    m['rail']=shared._finish(b.mat('Pressed zinc','#7B8586',.66,.34),(.75,1,7),.41)
    m['trim']=shared._finish(b.mat('Coaming','#364650',.33,.38),(1.8,1,.5),.3,'#847D6F',.636)
    m['seal']=shared._finish(b.mat('Perished butyl','#7C6847',.035,.57),(1.5,1.,1.1),.42,'#453F36',.57)
    m['case']=b.mat('Recess','#111721',.09,.55)
    m['back']=b.mat('Limewash','#DDDCD8',.035,.69)
    m['coat']=b.mat('Waxed cotton','#262A32',.02,.79)
    m['helm']=b.mat('Hard hat','#634627',.12,.47)
    m['letter']=emitter(b,'First departure','#FFE6B4',LETTER_POWER)
    m['opal']=emitter(b,'Opaline shade','#FFB171',1.35)
    m['cards']=[shared._finish(b.mat('Vitreous flap '+str(i),col,.143,.288+.037*i),
                               (.82,1.,2.13),.29,'#595145',.693) for i,col in
                enumerate(('#24282E','#1C2225','#2C343B','#171F22','#292E31','#3F484B'))]
    m['detent']=shared._finish(b.mat('Aged catches','#766D56',.67,.318),(.83,1.,2.9),.58)
    m['axle']=b.mat('Pivot barrels','#50575B',.56,.31)

def shell(b):
    w,d,h=b.size
    m=b.m
    x,y,z=b.glass
    gw,gd,gh=base.GLASS_SIZE
    lo,hi=z-gh/2,z+gh/2
    b.box('Plinth',(0,.08,lo/2),(w-.08,.16,lo),m['trim'],.018)
    b.box('Header',(0,.08,(hi+h)/2),(w-.08,.16,h-hi),m['paint'],.015)
    b.box('Gutter',(0,d*.5-.13,h-.081),(w,d+.25,.162),m['trim'],.024)
    b.box('Roof welt',(0,-.258,h-.026),(w-.018,.045,.051),m['rail'],.009)
    b.box('North casing',(0,d-.08,h/2),(w-.04,.16,h),m['paint'],.021)
    b.box('Warm lining',(0,d-.191,2.54),(w-.24,.072,4.63),m['back'],.018)
    for s in (-1,1):
        b.box('Return',(s*(w/2-.098),d/2,h/2+.033),(.171,d-.02,h-.076),m['paint'],.018)
        b.box('Door post',(s*(w+gw)/4,.064,h/2),((w-gw)/2,.208,h-.01),m['paint'],.022)
        b.box('Angle iron',(s*(w/2-.05),-.042,h/2),(.094,.084,h-.02),m['trim'],.013)
        b.box('Side liner',(s*(w/2-.2),d/2,2.5),(.046,d-.3,4.8),m['back'],.01)
    # Raised watch stand clears the equator strip below.
    b.box('Watch stand',(0,2.35,WATCH_FLOOR-.091),(w-.44,4.49,.182),m['trim'],.018)
    b.box('Door leaf',(1.57,d-.25,2.07),(1.03,.078,2.36),m['paint'],.024)
    b.box('Door light',(1.57,d-.297,2.53),(.62,.019,.76),m['ink'],.008)
    b.box('Push bar',(1.57,d-.352,1.89),(.8,.086,.072),m['rail'],.013)
    b.box('Signing shelf',(-.322,-.096,lo-.061),(gw-.484,.46,.102),m['zinc'],.015)
    b.box('Sill cutback',(2.751,.005,lo-.061),(.639,.258,.102),m['rail'],.009)

def consolidate(letters):
    """Union stroke intersections before applying the translucent transfers.

    The lettering shares a plane on each pair of flaps. Retain one triangle
    at an intersection so that opposed faces cannot flicker as the shot moves.
    """
    from mathutils.geometry import delaunay_2d_cdt
    for mat,(verts,faces,smooth) in letters.groups.items():
        y=verts[0][1]
        coords=[Vector((p[0],p[2])) for p in verts]
        def ccw(q):
            p=[coords[i] for i in q]
            cross=sum(a.x*c.y-c.x*a.y for a,c in zip(p,p[1:]+p[:1]))
            return q if cross>=0 else tuple(reversed(q))
        xy,_,tris,_,_,origin=delaunay_2d_cdt(coords,[],list(map(ccw,faces)),1,.000033)
        # CDT fills counters. Keep only triangles with a centroid on the ink.
        def inside(q,u,v):
            n=0
            for i,j in zip(q,q[1:]+q[:1]):
                a,c=coords[i],coords[j]
                if (a.y>v)!=(c.y>v) and a.x+(v-a.y)*(c.x-a.x)/(c.y-a.y)>u:
                    n+=1
            return n%2
        bounds=[(min(coords[k].x for k in face),max(coords[k].x for k in face),face) for face in faces]
        result=[]
        for q in tris:
            u,v=sum((xy[k] for k in q),Vector((0,0)))/len(q)
            if any(lo<=u<=hi and inside(face,u,v) for lo,hi,face in bounds):result.append(q)
        letters.groups[mat]=([(p.x,y,p.y) for p in xy],result,[False]*len(result))

def escapement(b,front):
    """Cartridge runners and individual clips in the dark between the rows."""
    x,y,z=b.board
    w,d,h=base.BOARD_SIZE
    m=b.m
    f=Batch(b)
    for v in (.47,-.073,-.491):
        # Two layers of returned steel and a dark recess.
        f.block(m['case'],(x,front-.046,z+v),(w-.194,.025,.015))
        f.block(m['graphite'],(x,front-.059,z+v+.004),(w-.194,.008,.006))
    for s in (-1,1):
        u=x+s*(w/2-.113)
        f.block(m['ink'],(u,front-.035,z),(.053,.042,h-.159))
        f.block(m['rail'],(u,front-.051,z),(.012,.017,h-.151))
        for v in (-.388,-.134,.053,.356):
            disc(f,m['case'],u,front-.05,z+v,.016,.009,10)
            disc(f,m['blued'],u,front-.057,z+v,.011,.007,6)
    f.finish('Board tracks')

def lamp_variation(b):
    # Flame-resistant ivory masks, slightly dim in the corners.
    m=b.m
    mat=m['letter']
    tree=mat.node_tree
    node=tree.nodes
    links=tree.links
    coord=node.new('ShaderNodeTexCoord')
    mul=node.new('ShaderNodeVectorMath')
    mul.operation='MULTIPLY'
    mul.inputs[1].default_value=(3.5,1.,.52)
    links.new(coord.outputs['Object'],mul.inputs[0])
    grain=node.new('ShaderNodeTexNoise')
    grain.inputs['Scale'].default_value=1.29
    grain.inputs['Detail'].default_value=4
    links.new(mul.outputs[0],grain.inputs['Vector'])
    ramp=node.new('ShaderNodeValToRGB')
    a,d=ramp.color_ramp.elements
    a.position=.281
    a.color=shared.linear('#D2AB75')
    d.position=.716
    d.color=shared.linear('#FFECBC')
    links.new(grain.outputs[0],ramp.inputs[0])
    p=node.get('Principled BSDF')
    # Salt flecks on transfers, most apparent on an older underlit leaf.
    spots=node.new('ShaderNodeTexNoise')
    spots.inputs['Scale'].default_value=76.
    spots.inputs['Detail'].default_value=2.8
    links.new(coord.outputs['Object'],spots.inputs[0])
    fleck=node.new('ShaderNodeMapRange')
    links.new(spots.outputs[0],fleck.inputs[0])
    for i,v in enumerate((.626,.723,0.,.79),1): fleck.inputs[i].default_value=v
    ink=node.new('ShaderNodeMixRGB')
    links.new(fleck.outputs[0],ink.inputs[0])
    links.new(ramp.outputs[0],ink.inputs[1])
    ink.inputs[2].default_value=shared.linear('#654327')
    links.new(ink.outputs[0],p.inputs['Emission Color'])
    links.new(ink.outputs[0],p.inputs['Base Color'])
    # Mask behind each block of the row was relamped at a different date.
    b.m['type']=[mat]
    for field,strength in (('Date',.91),('Time',.99),('Car',1.18),('Dock',.937)):
        lit=mat.copy()
        lit.name=PFX+'EMIT_'+field
        lit.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=strength
        b.m['type'].append(lit)

def timetable(b):
    """Two rows of split flaps. Baseline, spacing and face stay in BOARD_SIZE."""
    x,y,z=b.board
    w,d,h=base.BOARD_SIZE
    m=b.m
    front=y-d*.5+.0765
    b.box('Recessed timetable',(x,y+.03825,z),(w,d-.0765,h),m['trim'],.031)
    b.box('Cartridge tray',(x,front-.003,z),(w-.13,.025,h-.12),m['case'],.012)
    # Front bezel, 12 screws to each strip.
    f=Batch(b)
    for side in (-1,1):
        zz=z+side*(h/2-.041)
        b.box('Board rim',(x,front-.028,zz),(w-.052,.069,.073),m['zinc'],.012)
        b.box('Cap strip',(x+side*(w/2-.055),front-.024,z),(.086,.065,h-.119),m['trim'],.01)
        for i in range(SCREWS//2):
            a=x+(w-.24)*(i/(SCREWS/2-1)-.5)
            f.rod(m['ink'],(a,front-.062,zz),(a,front-.068,zz),.016,12)
            f.rod(m['alloy'],(a,front-.067,zz),(a,front-.075,zz),.011,6)
            f.block(m['graphite'],(a,front-.0754,zz),(.014,.002,.003),(0,b.rnd.uniform(-2,2),0))
    f.finish('Captive screws')
    escapement(b,front)
    lamp_variation(b)
    row=base.BOARD_ROW
    cells=[(.609 if i in (2,len(row)-5) else .378 if ch==' ' else .56 if ch==':' else .79 if ch=='I' else 1.11 if ch=='M' else 1.) for i,ch in enumerate(row)]
    pitch=(w-.33)/sum(cells)
    run=x-(w-.33)*.5
    catches=random.Random(SEED+618)
    pins=Batch(b)
    leaves=Batch(b)
    typeface=Batch(b)
    for i,(ch,scale) in enumerate(zip(row,cells)):
        cw=pitch*scale
        a=run+cw*.5
        run+=cw
        for j,(centre,height) in enumerate(((.191,.515),(-.278,.386))):
            zz=z+centre+b.rnd.uniform(-.0018,.0018)
            stuck=j and i==10
            r=-.091 if stuck else b.rnd.uniform(-.003,.003)
            # Replacement cassettes on the lower row. Three hanging leaves
            # lift away from the rest by up to 29 mm at their lower corners.
            drop={4:.132,10:.087,23:.104}.get(i,0.) if j else 0.
            for s in (-1,1):
                u=a+s*(cw*.5-.006)
                t=-drop if s<0 else 0.
                card=m['cards'][-1] if stuck else b.rnd.choice(m['cards'][:5])
                if j and i in (4,23) and s==-1:card=m['cards'][-1]
                leaves.block(card,(a+r*s*height*.25,front-.03-s*sin(t)*height*.25,zz+s*cos(t)*height*.25),
                             (cw-(.042 if stuck else .009),.026,height*.5-.007),(t,r,0))
                f.rod(m['rail'],(u-.008,front-.048,zz),(u+.008,front-.048,zz),.011,8)
                if cw>.16 and (j or (s<0 and i%4!=0)):
                    col=m['axle'] if catches.random()>.22 else m['detent']
                    pins.rod(col,(u-.015*s,front-.047,zz),(u-.003*s,front-.047,zz),.013,8)
                    pins.block(m['ink'],(u-.01*s,front-.061,zz),(.004,.003,.011))
            f.block(m['case'],(a,front-.048,zz),(cw-.008,.006,.0086),(0,r,0))
            for s in (-1,1):
                f.block(m['graphite'],(a,front-.043,zz+s*(height*.5-.006)),(cw-.011,.009,.005))
                tab=m['blued'] if (i+3*j+s)%8 else m['detent']
                f.block(tab,(a-cw*.296,front-.049,zz+s*(height*.5-.011)),(.027,.01,.019))
            if cw>.2 and j:
                f.block(m['case'],(a+cw*.359,front-.046,zz+.042),(.008,.004,.013))
                if i in (4,10,23):
                    for k in range(3):
                        pins.block(m['graphite'],(a,front-.044-k*.004,zz-.178-.006*k),(cw-.058,.009,.005))
            if not j and ch!=' ':
                index=(1 if i<7 else 2 if i<15 else 3 if i<20 else 4 if i>25 else 0)
                glyph(typeface,m['type'][index],ch,a,front-.044,zz,cw*.808,.374)
    pins.finish('Axles and catches')
    leaves.finish('Split leaves',.0025)
    f.finish('Hinge trunnions')
    consolidate(typeface)
    typeface.finish('First departure')
    b.root['timetable']=row

def glyph(f,mat,ch,x,y,z,w,h):
    """Hand-drawn narrow grotesque. Centreline grid 100 by 180 units."""
    def arc(cx,cz,rx,rz,start,end,n=12):
        return [(cx+rx*cos(radians(start+(end-start)*j/n)),
                 cz+rz*sin(radians(start+(end-start)*j/n))) for j in range(n+1)]
    def line(*seq,t=22):
        # Stroke with mitred corners, square terminals.
        points=[Vector(p) for p in seq]
        closed=(points[0]-points[-1]).length<1e-4
        axes=[(b-a).normalized() for a,b in zip(points,points[1:])]
        verts=[]
        for i,p in enumerate(points):
            a=axes[i-1] if i or closed else axes[0]
            b=axes[i] if i<len(axes) else axes[0] if closed else axes[-1]
            n=(a+b)/max(.5,1+a.dot(b))
            for s in (-1,1):
                u,v=p+Vector((-n.y,n.x))*(t*s*.5)
                verts.append((x+(u/100-.5)*w,y,z+(v/180-.5)*h))
        f.add(mat,verts,[(i,i+2,i+3,i+1) for i in range(0,len(verts)-2,2)])
    if ch in 'O0':
        rad=40 if ch=='0' else 35
        line(*arc(50,169-rad,39,rad,0,180),*arc(50,11+rad,39,rad,180,360),(89,169-rad))
    if ch=='6':
        line(*arc(50,133,38,36,6,180),(12,53),*arc(50,52,38,41,180,540,24))
    if ch=='1':
        line((17,139),(53,167),(58,167),(58,0),t=24)
    if ch=='2':
        line(*arc(50,128,39,41,180,-37),(13,20),(13,11),(100,11))
    if ch=='7': line((1,169),(86,169),(86,153),(28,1))
    if ch==':':
        for v in [58,120]: line((50,v-14),(50,v+14),t=50)
    if ch=='M':
        line((10,0),(10,169),(14,169),(50,71),(86,169),(90,169),(90,0),t=20)
    if ch=='A':
        line((10,2),(46,169),(54,169),(90,2))
        line((21,49),(79,49),t=19)
    if ch=='R':
        line((12,0),(12,169),*arc(51,128,37,41,90,-90),(11,87))
        line((54,86),(91,3))
    if ch=='H':
        line((12,0),(12,180))
        line((88,0),(88,180))
        line((11,94),(89,94))
    if ch=='I': line((50,0),(50,180),t=31)
    if ch in 'GC':
        line(*arc(50,131,39,38,0,180),*arc(50,49,39,38,180,360),
             *([(89,85),(52,85)] if ch=='G' else []))
    if ch=='D':
        line((12,11),(12,169),*arc(46,126,42,43,90,0),*arc(46,54,42,43,0,-90),(12,11))
    if ch=='K':
        line((12,0),(12,180))
        line((91,175),(12,62))
        line((50,114),(92,4))

def safety(b,replacement=False):
    """One optical surface, with a reflective coat and scattered backlight."""
    mat=b.mat('New lite' if replacement else 'Old flutes','#313A3C',.06,.27)
    nt=mat.node_tree
    add=lambda name:nt.nodes.new('ShaderNode'+name)
    link=nt.links.new
    p=nt.nodes.get('Principled BSDF')
    out=nt.nodes.get('Material Output')
    rib=add('TexWave')
    rib.inputs['Scale'].default_value=8.4 if replacement else 10.8
    rib.inputs['Distortion'].default_value=.24 if replacement else .51
    link(add('TexCoord').outputs['Object'],rib.inputs['Vector'])
    bump=add('Bump')
    bump.inputs['Strength'].default_value=.58
    bump.inputs['Distance'].default_value=.00169 if replacement else .00219
    link(rib.outputs['Fac'],bump.inputs['Height'])
    lens=add('BsdfRefraction')
    lens.inputs['IOR'].default_value=1.15
    lens.inputs['Roughness'].default_value=.277 if replacement else .385
    lens.inputs['Color'].default_value=(.84,.89,.91,1) if replacement else (.81,.854,.882,1)
    scatter=add('BsdfTranslucent')
    scatter.inputs['Color'].default_value=(.59,.61,.62,1)
    for node in (p,lens):
        link(bump.outputs[0],node.inputs['Normal'])
    def mix(a,c,fac):
        n=add('MixShader')
        n.inputs[0].default_value=fac
        link(a.outputs[0],n.inputs[1])
        link(c.outputs[0],n.inputs[2])
        return n
    surface=mix(mix(lens,scatter,.125 if replacement else .208),p,.146)
    link(film_on_glass(mat,p,lens,replacement),surface.inputs[0])
    link(surface.outputs[0],out.inputs['Surface'])
    return mat

def window(b):
    m=b.m
    x,y,z=b.glass
    w,d,h=base.GLASS_SIZE
    edges=[-w*.5,*MULLIONS,w*.5]
    y-=d*.5
    mats=safety(b),safety(b,True)
    inner=clear_laminate(b)
    f=Batch(b)
    for i,(a,c) in enumerate(zip(edges,edges[1:])):
        span=c-a
        wired_lite(b,i,a,c,mats[i==PANES-1],inner)
        # Wire screen embedded at the hall face.
        for j in range(1,round(span/.086)):
            u=x+a+span*j/round(span/.086)
            f.block(m['ink'],(u,y-.00061,z),(.00104,.00104,h))
        for j in range(1,GLASS_ROWS):
            f.block(m['ink'],(x+(a+c)/2,y-.00061,z+h*(j/GLASS_ROWS-.5)),(span,.00104,.00104))
    f.finish('Welded guard wires')
    for i,u in enumerate(edges):
        b.box('Butyl',(x+u,y+.014,z),(.125,.122,h+.064),m['seal' if i==1 else 'rubber'],.017)
        b.box('Mullion',(x+u,y-.032,z),(.086,.113,h+.072),m['paint'],.01)
        b.box('Spline',(x+u,y-.092,z),(.032,.017,h+.012),m['rail'],.004)
    for s in (-1,1):
        b.box('Channel seal',(x,y+.009,z+s*h*.5),(w,.112,.112),m['rubber'],.016)
        b.box('Glazing bar',(x,y-.042,z+s*h*.5),(w+.127,.106,.077),m['paint'],.009)
    glazing_beads(b,edges)
    blinds(b)

def lighting(b):
    m=b.m
    for i,power in enumerate(LIGHT_WATTS):
        loc=((-1.43,1.748,3.724),(.648,2.614,3.692))[i]
        label='LAMP_Watch '+str(i+1)
        lamp=bpy.data.lights.new(PFX+label,'AREA')
        lamp.shape='RECTANGLE'
        lamp.size,lamp.size_y=1.35,.28
        lamp.energy=power
        lamp.color=(1,.406,.119)
        obj=b._obj(label,lamp,loc,None)
        obj.rotation_euler=(1.04,0,0)
        x,y,z=loc
        light_shields(b,loc)
        b.box('Reflector',(x,y-.104,z+.059),(1.6,.43,.145),m['graphite'],.039,(1.04,0,0))
        b.box('Opal lens',(x,y-.039,z+.024),(1.39,.32,.048),m['opal'],.012,(1.04,0,0))
        for s in (-1,1):
            b.cyl('Drop rod',(x+s*.61,y-.164,(z+4.85)/2),.016,4.85-z,m['rail'],n=10)

def form(b,name,parent,profile,material,segments=24):
    """Horizontal, elliptical sections given by z, rx, ry, shift x."""
    vertices=[]
    for h,rx,ry,x in profile:
        for i in range(segments):
            t=i*tau/segments
            vertices.append((x+rx*cos(t),ry*sin(t),h))
    n=segments
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
           for i in range(len(profile)-1) for j in range(n)]
    faces.extend([tuple(reversed(range(n))),tuple(range(len(vertices)-n,len(vertices)))])
    ob=b.mesh(name,vertices,faces,material,parent=parent)
    for p in ob.data.polygons:p.use_smooth=True
    return ob

def limbs(b,p):
    """Sleeves swing past the ledge. The lower body is behind the writing desk."""
    m=b.m
    arms=[]
    legs=[]
    for s in (-1,1):
        shoulder=b.empty('Sleeve pivot',(.006,s*.209,1.367),p)
        elbow=b.empty('Elbow',(-.014,s*.016,-.313),shoulder)
        arms.append((shoulder,elbow))
        form(b,'Oilskin shoulder',shoulder,[(-.374,.057,.066,-.008),(-.315,.089,.077,-.015),
             (-.294,.088,.086,-.019),(-.24,.078,.078,-.006),(-.213,.083,.082,-.007),
             (-.014,.096,.091,0),(.059,.085,.071,.004),(.093,.045,.041,.01)],m['coat'],16)
        form(b,'Bellows cuff',elbow,[(-.272,.05,.044,.02),(-.237,.063,.053,.021),
             (-.21,.057,.052,.02),(-.19,.073,.059,.016),(-.106,.078,.065,.003),
             (-.07,.082,.071,.003),(-.045,.078,.084,0),(-.012,.079,.071,0),(.053,.061,.056,-.002)],m['coat'],16)
        form(b,'Gauntlet',elbow,[(-.444,.017,.013,.067),(-.424,.039,.026,.052),
             (-.387,.052,.026,.036),(-.336,.048,.03,.018),(-.291,.042,.032,.018),
             (-.273,.036,.027,.02),(-.24,.046,.036,.021)],m['ink'],16)
        form(b,'Thumb',elbow,[(-.378,.009,.013,.078),(-.361,.019,.012,.08),(-.337,.021,.017,.067),
                              (-.311,.021,.017,.046)],m['ink'],10)
        hip=b.empty('Hip',(-.041,s*.096,.903),p)
        knee=b.empty('Knee',(0,0,-LEG_LENGTH),hip)
        ankle=b.empty('Ankle',(0,0,-LEG_LENGTH),knee)
        legs.append((hip,knee,ankle))
        form(b,'Dungarees',hip,[(-.488,.079,.07,.021),(-.41,.091,.082,.016),
                (-.34,.108,.094,.006),(-.28,.112,.091,.004),(-.12,.128,.11,-.009),
                (-.053,.142,.119,0),(.036,.148,.115,0)],m['coat'],16)
        form(b,'Leg',knee,[(-.371,.075,.069,-.05),(-.283,.084,.071,-.041),
             (-.171,.088,.077,-.039),(-.047,.081,.077,-.022),(.053,.083,.073,-.009)],m['coat'],12)
        b.box('Boot upper',(.048,0,-.014),(.274,.137,.141),m['ink'],.046,parent=ankle)
        b.box('Boot sole',(.051,0,-.07),(.287,.144,.036),m['rubber'],.016,parent=ankle)
        form(b,'Boot cuff',ankle,[(-.031,.074,.066,0),(.096,.081,.068,-.018),(.109,.079,.072,-.017)],m['ink'],12)
    return arms,legs

def dispatcher(b):
    m=b.m
    p=b.empty('Night watch',(0,0,0))
    head=b.empty('Glance towards aisle',(.053,0,1.528),p)
    form(b,'Oilskin',p,[(.721,.173,.205,-.024),(.776,.171,.214,-.034),(.827,.155,.199,-.027),
                       (.882,.168,.206,-.021),(.95,.16,.197,-.024),(1.01,.154,.19,-.029),
                       (1.081,.147,.194,-.017),(1.26,.175,.222,-.008),
                       (1.376,.172,.245,.009),(1.433,.151,.23,.002),(1.49,.094,.121,.03),
                       (1.57,.08,.084,.041)],m['coat'])
    form(b,'Turned collar',p,[(1.39,.149,.165,.016),(1.49,.137,.139,-.005),(1.523,.131,.122,-.012),(1.549,.104,.108,-.006),(1.557,.086,.096,.003)],m['ink'])
    form(b,'Profile',head,[(.009,.068,.064,0),(.054,.073,.066,.009),(.064,.076,.072,.042),
        (.081,.094,.08,.036),(.104,.102,.084,.022),(.128,.109,.089,.015),(.174,.112,.094,.006),
        (.184,.111,.099,.009),(.245,.095,.086,.003),
        (.279,.067,.061,0)],m['coat'])
    form(b,'Brow',head,[(.119,.021,.024,.116),(.135,.026,.022,.127),(.156,.022,.018,.114),(.181,.012,.011,.105)],m['coat'])
    form(b,'Cape hard hat',head,[(.196,.155,.132,-.006),(.211,.152,.134,-.006),(.218,.137,.123,.002),
        (.252,.136,.122,-.002),(.298,.12,.109,-.004),(.339,.086,.083,-.002),(.355,.054,.053,0),(.362,.018,.018,0)],m['helm'])
    form(b,'Peak',head,[(.181,.19,.176,.027),(.211,.196,.178,.027),(.222,.152,.136,.005)],m['helm'])
    b.box('Helmet ridge',(-.008,0,.349),(.148,.05,.036),m['helm'],.014,parent=head)
    for s in (-1,1):
        b.cyl('Ear defender',(.008,s*.09,.119),.051,.044,m['ink'],'Y',.014,20,parent=head)
    arms,legs=limbs(b,p)
    # Left glove carries the departure docket. Keep the clutch and spring
    # rigid relative to the forearm when the worker turns to the aisle.
    docket=b.empty('Signed manifest',(.072,-.014,-.397),arms[1][1])
    docket.rotation_euler=(.147,.841,.284)
    b.box('Fibre backing',(.004,0,0),(.397,.264,.017),m['press'],.005,parent=docket)
    b.box('Folded docket',(.015,.005,.014),(.37,.253,.027),m['paper'],.005,
          (0,-.017,.041),docket)
    b.box('Manifest clip',(.17,0,.033),(.045,.147,.018),m['rail'],.006,parent=docket)
    walk_keys(b,p,head,arms,legs)

def walk_path(frame):
    """A little weight transfer at each step, and a shoulder leading a glance.

    The slower middle of the crossing occurs while looking at the aisle.
    """
    t=(frame-CROSSING[0])/(CROSSING[1]-CROSSING[0])
    phase=t*tau*STRIDES+.37
    turn=math.exp(-((t-.374)/.168)**2)
    return Vector((-1.776+3.376*t+.071*sin(t*tau+.37)+.005*sin(phase*2),
                   .692-.059*turn+.028*sin(phase),
                   WATCH_FLOOR-.026*cos(phase*2+.14)-.009*turn+.007*sin(phase+.4))),phase,turn

def stride(p,leg,phase,frame,side):
    """Plant successive boots on the raised ironwork. Analytic two-link
    solution sampled once per frame here, ordinary keys in the blend."""
    from mathutils import Euler
    hip,knee,ankle=leg
    rot=p.rotation_euler.to_matrix()
    period=(CROSSING[1]-CROSSING[0])/STRIDES
    u=(phase/tau+side*.5)%1.
    mid=frame+(.25-u)*period
    push=max(0.,2*u-1.)
    lift=sin(pi*push)**2
    alpha=push*push*(3.-2.*push)
    x0=walk_path(mid)[0].x
    x1=walk_path(mid+period)[0].x
    planted_x=x0+(x1-x0)*alpha
    boot=Vector((planted_x,(.573,.773)[side],WATCH_FLOOR+.088+.126*lift))
    pos=p.location+rot@hip.location
    step=boot-pos
    yaw=math.atan2(step.y,-step.z)
    rise=math.hypot(step.y,step.z)
    pitch=-math.atan2(step.x,rise)
    flexion=math.acos(min(1.,step.length/(2*LEG_LENGTH)))
    thigh=Euler((yaw,0,0)).to_matrix()@Euler((0,pitch-flexion,0)).to_matrix()
    hip.rotation_euler=(rot.transposed()@thigh).to_euler()
    knee.rotation_euler.y=flexion*2.
    level=thigh@knee.rotation_euler.to_matrix()
    foot=Euler((0,.27*lift+.12*sin(pi*push*2)*lift,0)).to_matrix()
    ankle.rotation_euler=(level.transposed()@foot).to_euler()

def walk_keys(b,p,head,arms,legs):
    # Extra handles are behind the two blinds. The release itself belongs
    # to a different action, so cue all the joints together here.
    start,end=CROSSING
    pivots=[p,head]+[o for chain in arms+legs for o in chain]
    for frame in range(start-9,end+10):
        p.location,phase,turn=walk_path(frame)
        p.rotation_euler=(.018*cos(phase+.16),.045+.013*sin(phase*2),.106*sin(phase)-.335*turn)
        head.rotation_euler=(.038*cos(phase+.19),
                             .179+.03*cos(phase*2+.3)-.293*turn+.082*sin(phase*.5+.23),
                             -.925*turn+.049*sin(phase))
        p.keyframe_insert('location',frame=frame)
        for j,((shoulder,elbow),leg) in enumerate(zip(arms,legs)):
            swing=(1-2*j)*cos(phase-.236)
            if j:
                # The paper dips and steadies as the head comes round.
                shoulder.rotation_euler.y=.119+.105*swing-.097*turn
                elbow.rotation_euler.y=-1.889-.044*swing-.039*sin(phase*2)+.213*turn
            else:
                shoulder.rotation_euler.y=.381*swing+.092-.026*turn
                elbow.rotation_euler.y=-.369+.113*swing-.122*turn
            stride(p,leg,phase,frame,j)
        for ob in pivots:
            ob.keyframe_insert('rotation_euler',frame=frame)
    for ob in pivots:
        for fc in ob.animation_data.action.fcurves:
            for k in fc.keyframe_points:k.interpolation='LINEAR'
        base.cue(ob,'S2')

def details_palette(b):
    m=b.m
    for key,name,color,metal,rough in [
        ('ceramic','Dove enamel','#C7CDCC',.15,.245),
        ('coffee','Night shift coffee','#20140E',.06,.126),
        ('brass','Manganese bronze','#BA8B49',.72,.301),
        ('aged','Old nickel','#998C67',.69,.348),
        ('grime','Baked oil','#423D31',.25,.45),
        ('oxide','Seam bleed','#884C2E',.21,.66),
        ('stamp','Faded stamp','#6C4436',.04,.84),
        ('press','Pressboard','#6D5241',.05,.58),
        ('paper','Carbons','#CBC2A7',0,.81),
        ('paper2','Watch book','#E3D7BE',.01,.68),
        ('phone','Radio case','#B5AA80',.115,.363),
        ('plug','Bakelite','#201F1C',.025,.262),
        ('lead','Pencil','#B89341',.04,.45),
        ('salt','Dried salts','#ACAAA0',.03,.68),
        ('glasswipe','Dress marks','#687478',.15,.54),
        ('teal','Service label','#597073',.08,.61),
        ('blued','Blued steel','#535F6C',.67,.29)]:
        m[key]=b.mat(name,color,metal,rough)
    shared._finish(m['phone'],(1.35,1,.97),.29,'#504836',.633)
    shared._finish(m['brass'],(1.,1.,2.),.28,'#826548',.652)
    shared._finish(m['ceramic'],(.72,1.,1.),.115)
    shared._finish(m['back'],(.8,1.,.42),.27)

def disc(f,mat,x,y,z,r,d,n=16):
    f.rod(mat,(x,y,z),(x,y-d,z),r,n)

def log(b):
    """Inspector's clipboard, bent carbons and pencil tied to the spring."""
    m=b.m
    x,y,z=-3.09,-.165,b.sill+.367
    book=b.empty('Sign off',(x,y,z))
    book.rotation_euler=(.083,-.072,.047)
    b.cyl('Thumb hook',(x+.013,-.112,z+.202),.011,.158,m['rail'],'Y',.001,12)
    b.cyl('Peg end',(x+.013,-.195,z+.202),.019,.016,m['alloy'],'Y',.003,12)
    b.box('Fibreboard',(0,0,0),(.277,.014,.389),m['press'],.005,parent=book)
    b.box('Log book',(-.003,-.0115,.001),(.25,.013,.352),m['paper'],.003,(0,-.017,0),book)
    # Curl away from the fibreboard at the two lower corners.
    f=Batch(b)
    for i,(a,v) in enumerate(((.117,.164),(.114,.16))):
        left=.038+i*.011
        right=.027+i*.0071
        yy=-.019-i*.0019
        pts=[(-a,yy,v),(-a,yy,-v+left),(-a+left,yy,-v),(a-right,yy,-v),(a,yy,-v+right),
             (a,yy,v),(-a+.007,yy-.032,-v+.011),(a-.006,yy-.022,-v+.008)]
        f.add(m['paper2' if i else 'paper'],pts,[(0,1,2,3,4,5),(1,6,2),(3,7,4)])
    def mark(x,z,w,h,c='teal',rot=0):
        f.block(m[c],(x,-.02164,z),(w,.0005,h),(0,rot,0))
    mark(-.042,.112,.112,.009,'ink')
    mark(-.063,.096,.07,.003)
    for i in range(9):
        mark(-.001,.08-.021*i,.196,.0013)
    for u in (-.099,-.037,.01,.029,.099):
        mark(u,-.004,.001,.168)
    rnd=random.Random(SEED+89)
    for i in range(6):
        z0=.069-i*.021
        for x0 in (-.091,-.031):
            for j in range(4):
                mark(x0+.008*j,z0+rnd.uniform(-.001,.001),.005,.0038,'ink',rnd.uniform(-.4,.4))
        # A different shorthand signature on each completed entry.
        points=[(.036+j*.004,-.022,z0+(.008 if j<5 else .003)*sin(j*rnd.uniform(1.,1.7))+.001*j-.004)
                 for j in range(rnd.randint(10,15))]
        f.tube(m['ink'],points,.001,4)
        f.tube(m['ink'],[(.013,-.022,z0),(.018,-.022,z0-.004),(.026,-.022,z0+.006)],.0014,4)
    f.tube(m['ink'],[(-.093,-.023,-.118),(-.081,-.023,-.105),(-.074,-.023,-.132),(-.069,-.023,-.093),
        (-.078,-.023,-.138),(-.033,-.023,-.107),(-.05,-.023,-.126),(-.031,-.023,-.116),
        (-.018,-.023,-.125),(-.006,-.023,-.119),(.028,-.023,-.11),(-.075,-.023,-.13)],.0018,5)
    f.tube(m['stamp'],[(.066+.021*cos(i*tau/24),-.022,-.113+.021*sin(i*tau/24)) for i in range(25)],.0018,5)
    mark(.067,-.115,.052,.009,'stamp',-.18)
    f.block(m['ink'],(0,-.024,.146),(.142,.007,.024))
    f.block(m['rail'],(0,-.031,.161),(.119,.01,.053))
    f.rod(m['alloy'],(-.069,-.033,.143),(.069,-.033,.143),.008)
    f.tube(m['alloy'],[(-.049,-.038,.142),(-.046,-.042,.182),(-.018,-.038,.211),
        (.02,-.038,.211),(.046,-.042,.182),(.049,-.038,.142)],.004)
    for side in (-1,1):
        disc(f,m['graphite'],.046*side,-.032,.173,.006,.008,8)
    f.rod(m['lead'],(.128,-.018,.107),(.137,-.018,-.07),.006,6)
    for v in (.043,.057):f.rod(m['alloy'],(.115,-.018,v),(.141,-.018,v),.003)
    f.tube(m['grime'],[(.121,-.018,.105),(.152,-.044,.067),(.161,-.051,-.061),(.174,-.03,-.096),
        (.187,-.023,-.085),(.178,-.036,.121),(.117,-.034,.16),(.041,-.039,.171)],.002,6)
    f.finish('Spring and carbon copies',parent=book)

def charms(b):
    """Coins from three departures, the bores stretched by the pinch."""
    m=b.m
    f=Batch(b)
    x=-3.092
    b.box('Trip strip',(x,-.088,b.sill+.715),(.239,.103,.119),m['trim'],.007)
    for j in range(WASHERS):
        u=x+(-.072,.01,.079)[j]
        v=b.sill+.711+[.023,-.008,.007][j]
        r=(.034,.029,.033)[j]
        tilt=(.51,-.28,-.03)[j]
        pts=[]
        faces=[]
        n=28
        for yy,rr in [(-.06,1),(-.069,.955),(-.069,.42),(-.06,.359)]:
            for i in range(n):
                t=tau*i/n
                a=(cos(t)*1.13+.09*sin(t*3))*r*rr
                c=sin(t)*.83*r*rr
                pts.append((u+cos(tilt)*a+sin(tilt)*c, yy-.082+.001*sin(4*t+j),
                            v+cos(tilt)*c-sin(tilt)*a))
        for i in range(n):
            for k in range(4):
                q=(k+1)%4
                faces.append((k*n+i,k*n+(i+1)%n,q*n+(i+1)%n,q*n+i))
        f.add((m['aged'],m['copper'],m['brass'])[j],pts,faces)
        disc(f,m['ink'],u,-.137,v+.008,.004,.029)
        disc(f,m['alloy'],u,-.156,v+.008,.008,.006,8)
    f.finish('Three trips')

def mug(b):
    m=b.m
    # Turned tin section, the dark coffee surface recessed below a chipped rim.
    x,y,z=-2.266,-.223,b.sill-.0115
    rings=[(.002,.039),(.005,.045),(.011,.045),(.012,.043),(.109,.049),(.111,.052),(.117,.052),
           (.118,.049),(.116,.0465),(.013,.04)]
    mats=[m['ink'],m['ink'],m['ceramic'],m['ceramic'],m['ink'],m['ink'],m['ink'],m['ink'],m['ceramic']]
    f=Batch(b)
    n=36
    for j,(low,hi) in enumerate(zip(rings,rings[1:])):
        for i in range(n):
            pts=[]
            for (h,r),k in ((low,i),(low,i+1),(hi,i+1),(hi,i)):
                a=k*tau/n
                loss=(k in (27,28) and h>.1)
                pts.append((x+r*cos(a),y+r*sin(a),z+h-(.009 if loss else 0)))
            mat=m['grime'] if i in (25,26,27,28) and j in range(4,8) else mats[j]
            if j==3 and i in (26,27):
                for k in (2,3):
                    a=pts[k]
                    pts[k]=(a[0],a[1],a[2]-.009)
                f.add(m['ink'],[pts[3],pts[2],(pts[2][0],pts[2][1],pts[2][2]+.009),
                           (pts[3][0],pts[3][1],pts[3][2]+.009)],[(0,1,2,3)])
            f.add(mat,pts,[(0,1,2,3)],[True])
    f.rod(m['coffee'],(x,y,z+.073),(x,y,z+.075),.045,32)
    f.tube(m['ceramic'],[(x+u,y-.22*u,z+v) for u,v in
           [(.04,.094),(.07,.097),(.082,.088),(.085,.061),(.075,.044),(.041,.028)]],.0074,10)
    f.finish('Night shift enamel mug')

def radio(b):
    m=b.m
    x,y,z=2.755,-.132,b.sill+.367
    b.box('Call box',(x,y,z),(.356,.113,.567),m['phone'],.023)
    b.box('Call box mount',(x,-.029,z),(.39,.138,.637),m['trim'],.017)
    b.box('Cast handset',(x-.042,y-.112,z+.022),(.071,.061,.286),m['plug'],.029,(0,-.061,0))
    f=Batch(b)
    for s in (-1,1):
        u=x-.042-s*.009
        v=z+.022+s*.134
        b.box('Bakelite horn',(u,y-.099,v),(.125,.122,.101),m['plug'],.039,(.33*s,-.061,0))
        b.box('Earpiece trim',(u,y-.069,v),(.129,.031,.11),m['rail'],.013,(.33*s,-.061,0))
        f.block(m['alloy'],(u,y-.072,v-s*.05),(.147,.056,.026))
        for t in (-1,1):
            disc(f,m['rail'],x+.149*t,y-.056,z+.249*s,.011,.007,8)
    for j in range(7):
        f.block(m['ink'],(x+.095,y-.057,z+.153-j*.015),(.083,.005,.009))
    disc(f,m['ink'],x+.085,y-.057,z-.037,.034,.038,16)
    disc(f,m['rail'],x+.085,y-.094,z-.037,.023,.008,16)
    f.block(m['ink'],(x+.085,y-.104,z-.037),(.009,.004,.041),(0,-.514,0))
    # Counter-worn scales on the selector ring.
    for i in range(7):
        a=(i-3)*.58
        f.block(m['paper'],(x+.085+.044*sin(a),y-.058,z-.037+.044*cos(a)),(.004,.002,.011),(0,a,0))
    for i in (-1,1):
        u=x-.042-i*.009
        v=z+.022+i*.134
        f.rod(m['aged'],(u-.049,y-.151,v+.005*i),(u+.049,y-.151,v+.005*i),.005,8)
    # The cord drops below the counter and returns to the same socket.
    # There is a cutback in the sill under this section.
    pts=[(x-.034,y-.13,z-.157),(x-.045,-.257,z-.232),(x-.07,-.283,z-.265)]
    for j in range(209):
        t=j/208
        a=pi*t
        b0=CORD_TURNS*tau*t
        pts.append((x-.152+.082*cos(a)+.013*cos(b0)*cos(a),
                    -.285+.013*sin(b0),z-.267-.228*sin(a)-.013*cos(b0)*sin(a)))
    pts.extend([(x-.254,-.262,z-.176),(x-.227,-.19,z-.135),(x-.171,-.133,z-.139)])
    f.finish('Receiver fittings')
    f.tube(m['blued'],pts,.0049,6)
    f.finish('Coiled receiver')
    cord=b.collection.objects[PFX+'Coiled receiver']
    cord.shape_key_add(name=PFX+'Basis')
    arc=cord.shape_key_add(name=PFX+'Receiver sway')
    for pt in arc.data:
        q=min(1.,max(0.,(z-.238-pt.co.z)/.257))
        pt.co.x+=.025*q
        pt.co.y-=.008*q
        pt.co.z+=.0016*q
    cord.data.shape_keys.name=PFX+'Receiver cord'
    arc.slider_min=-1.
    for t in range(-8,228,2):
        arc.value=(.59+.25*sin(.089*t)) * sin(.287*t+.52) + .115*cos(.433*t)
        arc.keyframe_insert('value',frame=t)

def controls(b):
    m=b.m
    x,y,z=2.061,-.18,b.sill+.055
    b.box('Guards plate',(x,y+.031,z),(.56,.179,.138),m['ink'],.012)
    b.box('Brushed plate',(x,y-.064,z),(.529,.017,.114),m['rail'],.005)
    f=Batch(b)
    for j in range(GUARDS):
        u=x+(j-1.5)*.121
        disc(f,m['graphite'],u,y-.072,z,.029,.014,8)
        disc(f,m['plug'],u,y-.081,z,.018,.014,12)
        f.rod(m['alloy'],(u,y-.093,z),(u,y-.134,z+(.031 if j!=2 else -.032)),.009,10)
        f.tube(m['aged'],[(u-.043,y-.066,z-.029),(u-.043,y-.13,z-.029),(u-.039,y-.138,z-.024),
            (u+.039,y-.138,z-.024),(u+.043,y-.13,z-.029),(u+.043,y-.066,z-.029)],.006)
    f.finish('Toggle cages')

def wall_clock(b):
    m=b.m
    x,y,z=-1.238,b.size[1]-.31,2.624
    b.cyl('Station clock',(x,y,z),.297,.145,m['trim'],'Y',.018,48)
    b.cyl('Bezel',(x,y-.071,z),.277,.017,m['aged'],'Y',.006,48)
    b.cyl('Dial',(x,y-.08,z),.249,.011,m['paper'],'Y',.004,48)
    f=Batch(b)
    for i in range(CLOCK_MARKS):
        a=i*tau/CLOCK_MARKS
        f.block(m['ink'],(x+.207*sin(a),y-.088,z+.207*cos(a)),(.017,.007,.044),(0,a,0))
    for a,length in [(tau*(6.1/12),.134),(tau*6/60,.189)]:
        f.block(m['ink'],(x+.5*length*sin(a),y-.095,z+.5*length*cos(a)),(.02,.013,length),(0,a,0))
    disc(f,m['ink'],x,y-.096,z,.022,.017)
    f.finish('Hands at six past')
    pivot=b.empty('Sweep spindle',(x,y-.108,z))
    b.box('Second hand',(0,0,.082),(.008,.006,.253),m['stamp'],.001,parent=pivot)
    for frame in [0,1500]:
        pivot.rotation_euler.y=tau*(frame-1+base.OFFSET['S2'])/(base.FPS*60)
        pivot.keyframe_insert('rotation_euler',index=1,frame=frame)
    for k in pivot.animation_data.action.fcurves[0].keyframe_points:k.interpolation='LINEAR'
    base.cue(pivot,'S2')

def conduit(b):
    m=b.m
    f=Batch(b)
    x=3.113
    for i in range(2):
        u=x+.036*i
        f.tube(m['plug' if i else 'blued'],[(u,-.081,.111),(u,-.081,2.92),(u-.006,-.082,3.37),
              (u-.024,-.085,3.444),(u-.071,-.078,3.47),(2.862,-.049,3.47)],.012+i*.002)
    for j in range(CLIPS):
        v=.238+j*.336+b.rnd.uniform(-.023,.023)
        f.block(m['trim'],(x+.017,-.061,v),(.132,.049,.033))
        f.block(m['rail'],(x+.017,-.089,v),(.094,.025,.025))
        disc(f,m['alloy'],x+.07,-.073,v,.009,.019,8)
    f.finish('Twin power feed and cleats')

def support(b):
    """Folded skirt, kick plates, supports and narrowed corner ventilation."""
    m=b.m
    w,d,h=b.size
    f=Batch(b)
    f.block(m['rubber'],(0,-.023,.061),(w-.34,.068,.122))
    b.box('Bumper',(0,-.05,.144),(w-.36,.092,.12),m['rail'],.013)
    b.box('Apron',(0,-.036,1.073),(w-.35,.096,.125),m['paint'],.011)
    b.box('Rolled edge',(-.322,-.317,b.sill-.048),(5.5,.038,.076),m['shelf'],.008)
    b.box('Threshold',(0,-.053,.2),(w-.34,.027,.067),m['ink'],.007)
    for x,width in [(-2.31,1.50),(-.401,2.29),(1.911,2.31)]:
        b.box('Apron plate',(x,-.026,.612),(width,.035,.775),m['replacement' if x>0 else 'kick'],.009)
        for side in (-1,1):
            for v in (.269,.945):
                disc(f,m['rail'],x+side*(width/2-.059),-.042,v,.016,.011,8)
                disc(f,m['ink'],x+side*(width/2-.059),-.052,v,.006,.004,6)
    for x in (-2.94,-1.46,.748,2.309):
        b.box('Counter foot',(x,-.081,1.031),(.066,.074,.267),m['trim'],.009)
        b.rod('Counter bracket',(x,-.091,.913),(x,-.279,1.121),.028,m['rail'])
        f.rod(m['blued'],(x-.041,-.107,.948),(x+.041,-.107,.948),.025,8)
    b.box('Intake reveal',(-2.31,-.054,.561),(1.208,.031,.447),m['case'],.012)
    for j in range(7):
        f.block(m['trim'],(-2.31,-.082,.385+.059*j),(1.147,.069,.025),(.51,0,0))
    # Raised watch stand on short feet, with clear air over the brass strip.
    for x in (-2.98,0.,2.98):
        for y in (.26,1.911,3.58):
            f.block(m['trim'],(x,y,.375),(.112,.117,.75))
            f.block(m['rail'],(x,y,.055),(.227,.204,.11))
    for s in (-1,1):
        for i in range(7):
            f.block(m['trim'],(s*(w*.5-.017),.29+i*.687,2.432),(.03,.087,4.713))
    f.finish('Support steel')
    f=Batch(b)
    for i in range(3):
        f.block(m['rail'],(1.58+i*.061,4.458,WATCH_FLOOR+.021),(.018,.227,.044))
    # Support for the slim cassette standoff.
    for x in (-2.93,-1.482,1.447,3.04):
        f.block(m['blued'],(x,-.028,4.045),(.096,.065,1.288))
    for i in range(8):
        disc(f,m['graphite'],-2.912+.83*i,-.096,b.sill+.008,.012,.008,10)
    f.finish('Treads and board seats')

def blinds(b):
    m=b.m
    rnd=random.Random(SLAT_SEED)
    x,y,z=b.glass
    w,d,h=base.GLASS_SIZE
    f=Batch(b)
    for side in (-1,1):
        u=MULLIONS[side>0]
        span=w/2-abs(u)
        count=BLIND_LEAVES[side>0]
        tilt=.592 if side==-1 else .63
        center=x+u+side*span/2
        for i in range(count):
            roll=.008*side+i*(.00032 if side==1 else .0017)+rnd.uniform(-.002,.002)
            if side==-1 and i==13:roll=-.012
            if side==1 and i==9:roll=-.022
            # Slight bow between the two woven tapes. The loose outer
            # corners twist more than the part supported by the braid.
            angle=tilt+.073*sin(.63*i+side)+rnd.uniform(-.032,.032)
            damaged=(i==6 and side==-1) or (i==9 and side==1)
            if damaged:angle-=.197
            phase=i*1.621+side*.668
            bow=.011+.005*cos(phase)+.003*sin(i*.43)
            verts=[]
            faces=[]
            segments=12
            for j in range(segments+1):
                t=2*j/segments-1
                u=t*(span-.02)/2
                angle1=angle+.048*t*sin(phase)+(.163*max(0.,side*t)**3 if damaged else 0.)
                dip=bow*min(1.,(t/.673)**2-1.)-.021*max(0.,abs(t)-.673)
                for v0,w0 in ((-.069,-.00675),(.069,-.00675),(.069,.00675),(-.069,.00675)):
                    verts.append((u,v0*cos(angle1)-w0*sin(angle1),dip+v0*sin(angle1)+w0*cos(angle1)))
                if j:
                    k=4*(j-1)
                    faces.extend((k+q,k+(q+1)%4,k+4+(q+1)%4,k+4+q) for q in range(4))
            faces.extend([(3,2,1,0),tuple(range(4*segments,4*segments+4))])
            slat=b.mesh('Slat',verts,faces,m['rail' if side==-1 else 'paint'],.003)
            slat.location=(center,.119,z+h*.5-.057-i*.107)
            slat.rotation_euler.y=roll
        v=z+h*.5-.033-count*.107
        for k in (-1,1):
            for a in (-1,1):
                px=center+k*(span/2-.255)
                f.tube(m['aged'],[(px+.009*sin(t*6.0+.71*k),.119+a*.051,
                       z+h*.5+.014-(count*.107+.067)*t/24) for t in range(25)],.004,5)
        b.box('Blind shoe',(center,.112,v),(span-.013,.092,.042),m['graphite'],.008,(0,roll,0))
        dx=center+side*(span/2-.139)
        f.tube(m['paper'],[(dx,.08,z+h*.5),(dx-.016,.052,z+.58),(dx-.011,.049,z-.273)],.0036,5)
        f.rod(m['aged'],(dx-.011,.049,z-.269),(dx-.017,.049,z-.325),.012,8)
    f.finish('Slat tapes')

def backroom(b):
    """Horizontal shadow of the filing counter and a panelled back wall."""
    m=b.m
    f=Batch(b)
    d=b.size[1]
    for x in (-2.1,-1.44,-.401,.918,2.238):
        f.block(m['rail'],(x,d-.24,2.464),(.028,.034,2.863))
    f.block(m['paper'],(-.772,d-.242,1.751),(3.449,.042,.043))
    f.block(m['rail'],(0,d-.246,3.39),(5.976,.068,.092))
    # Separate the rear door from the liner. The half-glazed upper leaf
    # and the washed partitions should show only faintly through the ribs.
    for side in (-1,1):
        f.block(m['trim'],(1.57+side*.528,d-.284,2.07),(.068,.113,2.397))
    f.block(m['trim'],(1.57,d-.284,3.258),(1.103,.113,.109))
    b.box('Record drawers',(-2.154,d-.656,1.274),(1.296,.714,.782),m['rail'],.017)
    b.box('Timber top',(-2.154,d-.655,1.695),(1.393,.85,.078),m['press'],.016)
    for x in (-2.473,-1.836):
        for j in range(3):
            z=1.024+j*.248
            f.block(m['paint'],(x,d-1.021,z),(.627,.035,.239))
            f.block(m['ink'],(x,d-1.045,z+.028),(.211,.019,.07))
            f.block(m['rail'],(x,d-1.062,z+.049),(.227,.053,.031))
    for i in range(9):
        q=b.rnd.uniform(-.043,.043)
        f.block(b.rnd.choice([m['ink'],m['paper'],m['phone'],m['graphite']]),
                (-2.468+i*.088,d-.664,1.896),(.08,.306,.326+b.rnd.uniform(0,.063)),(0,q,0))
    for i in range(3):
        f.block(m['press'],(-1.678,d-.398,1.768+.065*i),(.49,.314,.064),(0,0,b.rnd.uniform(-.131,.131)))
    f.finish('Wall relief')
    # A low return inside each blind. The stand-off keeps the walker clear.
    for x,w in ((-2.313,1.454),(2.35,1.371)):
        b.box('Document return',(x,.198,1.653),(w,.184,.062),m['trim'],.006)

def deck_wear(b):
    m=b.m
    f=Batch(b)
    # Jamb polished in three places by the clipboard and the back of a hand.
    for j,(u,v,width,height) in enumerate(((-3.098,1.435,.076,.26),(-3.039,1.768,.044,.125),
                                           (3.066,1.641,.052,.207))):
        erosion(b,f,u,-.041,v,width,height,m['rail'],m['blued'])
    # Long spent screw bleeds on the front face of the roof return.
    for u,v in ((-2.777,.116),(-2.711,.09),(1.456,.088)):
        erosion(b,f,u,-.256,4.945-v*.5,.033,v,m['oxide'],m['grime'])
        disc(f,m['aged'],u,-.257,4.964,.011,.012,8)
    # Ragged shelf edge directly under the call box.
    erosion(b,f,2.209,-.337,b.sill-.057,.433,.025,m['rail'],m['alloy'])
    erosion(b,f,1.879,-.337,b.sill-.066,.122,.019,m['alloy'],m['rail'])
    # Three polished spots on proud metal, flush to the viewer-facing edge.
    for u,v,height in ((-3.247,1.641,.422),(-3.175,1.731,.157),(3.254,1.493,.245)):
        erosion(b,f,u,-.0851,v,.039,height,m['alloy'],m['aged'])
    # Small turned-up corner on an overdue service label. No display lettering.
    x=2.753
    y=-.191
    z=b.sill+.166
    f.add(m['paper'],[(x+u,y,z+v) for u,v in
                  [(-.129,-.036),(.058,-.032),(.072,-.014),(.094,.033),(-.13,.029)]],[(0,1,2,3,4)])
    f.add(m['ceramic'],[(x+.058,y,z-.032),(x+.113,y-.031,z-.014),
           (x+.109,y-.026,z+.032),(x+.094,y,z+.033)],[(0,1,2,3)])
    for i in range(8):
        f.block(m['teal'],(x-.108+.019*i,y-.002,z),(.009,.001,.024 if i==1 else .016))
    erosion(b,f,2.614,-.19,1.592,.031,.237,m['bare'],m['rail'])
    erosion(b,f,2.832,-.19,1.447,.085,.01,m['aged'],m['rail'])
    erosion(b,f,2.746,-.24,b.sill+.691,.211,.019,m['alloy'],m['aged'])
    erosion(b,f,2.855,-.208,b.sill+.622,.093,.012,m['alloy'],m['aged'])
    f.finish('Bare edges and service seal')

def erosion(b,f,x,y,z,w,h,a,c):
    """Torn ribbons of exposed finish, aligned to the edge or leak."""
    n=max(8,round(max(w,h)*63))
    for j in range(3):
        vs=[]
        r=b.rnd
        start=r.uniform(-.5,-.26)
        end=r.uniform(.18,.5)
        for i in range(n+1):
            t=i/n
            along=start+t*(end-start)
            height=sin(pi*t)**.5
            center=.207*(j-1)+.054*sin(18*t+j)+r.uniform(-.058,.058)
            radius=r.uniform(.02,.187)*height+.001
            for side in (-1,1):
                across=center+radius*side
                u,v=(along,across) if w>h else (across,along)
                vs.append((x+w*u,y-.00034*j,z+h*v))
        f.add(a if j!=1 else c,vs,[(i,i+2,i+3,i+1) for i in range(0,n*2,2)])

def grease(b):
    """Two rubbed fans on the outer face at the lower clips."""
    m=b.m
    mat=m['glasswipe']
    p=mat.node_tree.nodes.get('Principled BSDF')
    # Irregular drag, fading to isolated deposits at the end of the sweep.
    nt=mat.node_tree
    coord=nt.nodes.new('ShaderNodeTexCoord')
    noise=nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value=56.
    noise.inputs['Detail'].default_value=1.8
    nt.links.new(coord.outputs['Object'],noise.inputs[0])
    fade=nt.nodes.new('ShaderNodeMapRange')
    nt.links.new(noise.outputs[0],fade.inputs[0])
    for i,v in enumerate((.341,.676,.048,.392),1):fade.inputs[i].default_value=v
    nt.links.new(fade.outputs[0],p.inputs['Alpha'])
    f=Batch(b)
    for hand,(x,z,turn) in enumerate(((1.27,1.905,-.72),(-1.294,1.499,.715))):
        y=b.glass[1]-base.GLASS_SIZE[1]/2-.003
        for j in range(4):
            r=.211+.019*j
            shift=b.rnd.uniform(-.128,.132)
            pts=[]
            for k in range(11):
                a=turn+shift+(k-5)*(.034+.008*j)*(1.24 if hand else 1.)
                for s in (-1,1):
                    radius=r+s*.0082*(.04+sin(pi*k/10))*b.rnd.uniform(.43,1.13)+.002*sin(j+.4*k)
                    pts.append((x+radius*sin(a),y,z+radius*cos(a)))
            f.add(mat,pts,[(i,i+2,i+3,i+1) for i in range(0,20,2)])
    f.finish('Palm streaks')

def archive_mask(name,channel):
    """Reuse the two CC0 monochrome masks if the hall already carries them."""
    import assets
    existing=set(bpy.data.images)
    im=assets.image(assets.info(name)['files'][channel],'Non-Color')
    if im not in existing:
        im.name=PFX+name+'_'+channel
    return im

def planar_mask(mat,mask,scale,shift):
    tree=mat.node_tree
    node=tree.nodes
    links=tree.links
    tex=node.new('ShaderNodeTexCoord')
    mp=node.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value=scale
    mp.inputs['Location'].default_value=shift
    links.new(tex.outputs['Object'],mp.inputs[0])
    teximage=node.new('ShaderNodeTexImage')
    teximage.image=mask
    teximage.projection='BOX'
    teximage.projection_blend=.16
    # An offset per sheet and gentle warping avoid matching scratches on
    # the two aluminium channels or a regular repeat along the sill.
    offset=node.new('ShaderNodeVectorMath')
    offset.operation='SCALE'
    offset.inputs[0].default_value=(4.71,2.317,3.481)
    links.new(node.new('ShaderNodeObjectInfo').outputs['Random'],offset.inputs['Scale'])
    shifted=node.new('ShaderNodeVectorMath')
    shifted.operation='ADD'
    links.new(mp.outputs[0],shifted.inputs[0])
    links.new(offset.outputs[0],shifted.inputs[1])
    wave=node.new('ShaderNodeTexNoise')
    wave.inputs['Scale'].default_value=.736
    wave.inputs['Detail'].default_value=1.3
    links.new(shifted.outputs[0],wave.inputs[0])
    vec=node.new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY_ADD'
    links.new(wave.outputs['Color'],vec.inputs[0])
    vec.inputs[1].default_value=(.287,.519,1.12)
    links.new(shifted.outputs[0],vec.inputs[2])
    links.new(vec.outputs[0],teximage.inputs[0])
    return teximage.outputs[0]

def weathered_metal(b):
    """Paint loss on the kick panels, rubbed zinc on the counter."""
    image=archive_mask('acg_paintedmetal004','metal')
    for key,source,scale,amount,substrate in (
             ('kick','paint',(1.011,.713,.695),.501,'#ACA494'),
             ('zinc','rail',(.893,.832,1.939),.336,'#CECBC1'),
             ('shelf','paint',(.92,1.19,1.394),.582,'#C4C4B8')):
        mat=b.m[source].copy()
        mat.name=PFX+key
        b.m[key]=mat
        nt=mat.node_tree
        p=nt.nodes.get('Principled BSDF')
        mask=planar_mask(mat,image,scale,(.128,.088,.308))
        # Bias the chips towards the pale exposed sides, away from mid-panel.
        pos=nt.nodes.new('ShaderNodeTexCoord')
        sep=nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(pos.outputs['Generated'],sep.inputs[0])
        val=nt.nodes.new('ShaderNodeMapRange')
        val.inputs['From Min'].default_value=.08
        val.inputs['From Max'].default_value=.81
        val.inputs['To Min'].default_value=amount
        val.inputs['To Max'].default_value=amount*(.36 if key=='kick' else .85)
        nt.links.new(sep.outputs[2],val.inputs[0])
        hit=nt.nodes.new('ShaderNodeMath')
        hit.operation='MULTIPLY'
        if key=='kick':
            # Only leave scuffs where short bursts of contact reach the paint.
            grouping=nt.nodes.new('ShaderNodeTexNoise')
            grouping.inputs['Scale'].default_value=1.44
            grouping.inputs['Detail'].default_value=3.6
            nt.links.new(pos.outputs['Object'],grouping.inputs['Vector'])
            level=nt.nodes.new('ShaderNodeMapRange')
            level.inputs['From Min'].default_value=.388
            level.inputs['From Max'].default_value=.652
            level.inputs['To Min'].default_value=.073
            level.inputs['To Max'].default_value=1.18
            nt.links.new(grouping.outputs[0],level.inputs[0])
            loss=nt.nodes.new('ShaderNodeMath')
            loss.operation='MULTIPLY'
            nt.links.new(level.outputs[0],loss.inputs[0])
            nt.links.new(mask,loss.inputs[1])
            mask=loss.outputs[0]
        nt.links.new(mask,hit.inputs[0])
        nt.links.new(val.outputs[0],hit.inputs[1])
        for socket,value in [('Base Color',shared.linear(substrate)),('Roughness',(.25,.25,.25,1))]:
            a=p.inputs[socket]
            mix=nt.nodes.new('ShaderNodeMixRGB')
            nt.links.new(hit.outputs[0],mix.inputs[0])
            nt.links.new(a.links[0].from_socket,mix.inputs[1])
            mix.inputs[2].default_value=value
            nt.links.new(mix.outputs[0],a)
        bump=nt.nodes.new('ShaderNodeBump')
        bump.invert=True
        bump.inputs['Distance'].default_value=.0009
        bump.inputs['Strength'].default_value=.56
        nt.links.new(p.inputs['Normal'].links[0].from_socket,bump.inputs['Normal'])
        nt.links.new(hit.outputs[0],bump.inputs['Height'])
        nt.links.new(bump.outputs[0],p.inputs['Normal'])

def film_on_glass(mat,p,lens,replacement):
    """Mottled transmission from salt wiped up the flutes."""
    nt=mat.node_tree
    im=archive_mask('acg_surfaceimperfections003','opacity')
    opacity=planar_mask(mat,im,(.705,.78,.657),(.125,.071,.151))
    def map_range(a,b):
        val=nt.nodes.new('ShaderNodeMapRange')
        val.inputs['From Min'].default_value=.016
        val.inputs['From Max'].default_value=.392
        val.inputs['To Min'].default_value=a
        val.inputs['To Max'].default_value=b
        nt.links.new(opacity,val.inputs[0])
        return val.outputs[0]
    nt.links.new(map_range(.105,.487),p.inputs['Roughness'])
    nt.links.new(map_range(.215,.303) if replacement else map_range(.316,.438),lens.inputs['Roughness'])
    # Salt haze collects beside the channels. The cleaning cloth stops short of
    # the moulding. Vary the width of the unwiped strip with long vertical runs.
    n,l=nt.nodes,nt.links
    def op(kind,a,b):
        t=n.new('ShaderNodeMath')
        t.operation=kind
        for socket,source in zip(t.inputs,(a,b)):
            if isinstance(source,(float,int)):socket.default_value=source
            else:l.new(source,socket)
        return t.outputs[0]
    uv=n.new('ShaderNodeTexCoord')
    xyz=n.new('ShaderNodeSeparateXYZ')
    l.new(uv.outputs['Generated'],xyz.inputs[0])
    a,bz=xyz.outputs['X'],xyz.outputs['Z']
    width=op('MINIMUM',a,op('SUBTRACT',1.,a))
    border=op('MINIMUM',op('MULTIPLY',width,1.16),op('MINIMUM',bz,op('SUBTRACT',1.,bz)))
    vec=n.new('ShaderNodeVectorMath')
    vec.operation='MULTIPLY'
    vec.inputs[1].default_value=(14.,1.,2.75)
    l.new(uv.outputs['Object'],vec.inputs[0])
    runs=n.new('ShaderNodeTexNoise')
    runs.inputs['Scale'].default_value=1.
    runs.inputs['Detail'].default_value=3.1
    l.new(vec.outputs[0],runs.inputs[0])
    edge=n.new('ShaderNodeMapRange')
    edge.inputs['From Min'].default_value=.061
    edge.inputs['From Max'].default_value=.221
    edge.inputs['To Min'].default_value=.28 if replacement else .51
    edge.inputs['To Max'].default_value=0.
    l.new(op('ADD',border,op('MULTIPLY',runs.outputs[0],.114)),edge.inputs[0])
    return op('ADD',edge.outputs[0],map_range(.058,.15) if replacement else map_range(.079,.436))

def writing_desk(b):
    """Short ledge and the edge of the outgoing file, seen in backlight."""
    m=b.m
    h=1.562
    b.box('Desk writing edge',(0,.188,h),(5.965,.15,.052),m['trim'],.009)
    b.box('Desk apron',(0,.227,h-.219),(5.88,.046,.412),m['paint'],.015)
    f=Batch(b)
    for i,(shift,w,hh) in enumerate(((1.321,.622,.036),(1.289,.561,.031),(1.413,.648,.019))):
        f.block(m['press' if i!=1 else 'paper'],(shift,.191,h+.026+.5*hh),(w,.127,hh),
                (0,-.008*i,.011))
        h+=hh
    f.finish('To be filed')

def glazing_beads(b,edges):
    """Radiused mouldings around the safety glass. Gutter below each lite."""
    m=b.m
    f=Batch(b)
    x,y,z=b.glass
    w,d,h=base.GLASS_SIZE
    y-=.5*d
    for index,(a,c) in enumerate(zip(edges,edges[1:])):
        # Four rounded-off corners on the inside of an otherwise square outer frame.
        radius=(.115,.132,.095)[index]
        seal=m['seal'] if index==0 else m['rubber']
        def rect(rad,dy):
            ring=[]
            for u,v,offset in [(c-.07-radius,h/2-.065-radius,0),
                               (a+.07+radius,h/2-.065-radius,pi/2),
                               (a+.07+radius,-h/2+.065+radius,pi),
                               (c-.07-radius,-h/2+.065+radius,3*pi/2)]:
                for j in range(9):
                    angle=offset+j*pi/16
                    ring.append((x+u+rad*cos(angle),y+dy,z+v+rad*sin(angle)))
            return ring
        for r0,r1,v0,v1,mat in [
            (.003,-.014,.018,-.002,seal),(-.014,-.01,-.002,-.023,seal),
            (-.01,.006,-.023,-.032,seal),(.006,.014,-.032,-.029,m['blued']),
            (.014,.024,-.029,-.061,m['rail']),(.024,.029,-.061,-.067,m['zinc']),
            (.029,.039,-.067,-.067,m['paint'])]:
            f.add(mat,rect(radius+r0,v0)+rect(radius+r1,v1),
                   [(i,(i+1)%36,(i+1)%36+36,i+36) for i in range(36)])
        for u,s in ((a,1),(c,-1)):
            for t in (-1,1):
                corner=(x+u+s*.028,y-.065,z+(h*.5-.026)*t)
                arc=[(x+u+s*(.07+radius-(radius+.037)*cos(i*pi/20)),
                      y-.066,z+t*(h*.5-.065-radius+(radius+.037)*sin(i*pi/20))) for i in range(11)]
                f.add(m['paint'],[corner]+arc,[(0,i+1,i+2) for i in range(10)])
                disc(f,m['blued'],x+u+s*.074,y-.065,z+t*(h*.5-.069),.013,.009,10)
                disc(f,m['alloy'],x+u+s*.074,y-.073,z+t*(h*.5-.069),.009,.006,6)
        f.block(m['blued'],((a+c)/2,y-.066,z-h*.5+.042),(c-a-.114,.051,.018))
        for u in (a+.219,c-.239):
            f.block(m['rubber'],(u,y-.095,z-h*.5+.042),(.099,.018,.022))
    f.finish('Rolled glazing beads')
    for j,u in enumerate(edges):
        for i in range(1,8):
            v=z+h*(i/8-.5)
            disc(f,m['graphite'],u,y-.097,v,.014,.009,12)
            if i!=6 or j!=2:disc(f,m['alloy'],u,y-.104,v,.009,.006,6)
    f.finish('Mullion retainers')

def hardware(b):
    m=b.m
    f=Batch(b)
    # Bowed stainless corner kickers riveted over the weld.
    for j,s in enumerate((-1,1)):
        x=s*3.236
        b.box('Corner guard',(x,-.071,.663),(.119,.073,1.299),m['zinc'],.014)
        for k in range(5):
            disc(f,m['case'],x,-.103,.119+.256*k,.014,.008,10)
            disc(f,m['alloy'],x,-.11,.119+.256*k,.011,.009,6)
        b.box('Foot cap',(x,-.068,.066),(.119,.148,.129),m['trim'],.012)
        # Welded pad eye on each top corner. No new silhouette over 200 mm.
        for v in (.093,4.45):
            u=s*3.011
            ret=[]
            n=24
            for rad,dy in ((.063,-.017),(.022,-.017),(.022,.017),(.063,.017)):
                for i in range(n):
                    a=tau*i/n
                    ret.append((u+rad*cos(a),v+dy,5.079+rad*sin(a)))
            f.add(m['rail'],ret,[(j*n+i,j*n+(i+1)%n,((j+1)%4)*n+(i+1)%n,((j+1)%4)*n+i)
                              for i in range(n) for j in range(4)])
            f.block(m['trim'],(u,v,5.015),(.226,.126,.039))
            f.block(m['rail'],(u,v,5.047),(.114,.038,.04))
            for t in (-1,1):
                f.rod(m['rail'],(u+t*.089,v,5.021),(u+t*.089,v,5.053),.017,6)
        # Bar catches at the two tray ends.
        u=s*3.165
        for v in (3.767,4.451):
            f.block(m['graphite'],(u,-.106,v),(.077,.052,.199))
            f.rod(m['rail'],(u,-.143,v-.08),(u,-.143,v+.08),.018)
            for t in (-1,1):
                f.rod(m['blued'],(u,-.143,v+t*.031),(u,-.143,v+t*.064),.022,8)
                f.block(m['rail'],(u+s*.017,-.123,v+t*.041),(.049,.026,.029))
    f.finish('Corner hardware')
    # Folded top cover, mechanical stops and two repaired seams.
    b.box('Drip bead',(0,-.253,4.853),(6.522,.039,.024),m['rail'],.006)
    b.box('Drip rebate',(0,-.267,4.93),(6.484,.043,.047),m['paint'],.006)
    for s in (-1,1):
        x=s*(2.809 if s<0 else 1.451)
        b.box('Seam patch',(x,-.293,4.923),(.189 if s<0 else .106,.017,.128),m['rail'],.004)
        for t in (-1,1):
            disc(f,m['aged'],x+t*.036,-.301,4.95,.012,.013,8)
    for i in range(20):
        disc(f,m['blued'],-3.076+i*.321,-.287,4.923,.009,.008,8)
    f.finish('Seam rivets')

def switchgear(b):
    m=b.m
    f=Batch(b)
    # Emergency call unit, the device occupies the cut-back end of the sill.
    for s in (-1,1):
        x=2.753+s*.175
        b.box('Lug',(x,-.189,b.sill+.361),(.022,.037,.51),m['rail'],.006)
        for i in range(2):
            v=b.sill+.15+.427*i
            disc(f,m['ink'],x,-.204,v,.009,.005)
            disc(f,m['alloy'],x,-.209,v,.007,.007,6)
    f.block(m['aged'],(2.755,-.199,b.sill+.619),(.336,.034,.014))
    # Punched shield, the top return deliberately longer than the side cheeks.
    b.box('Phone hood',(2.75,-.145,b.sill+.694),(.468,.188,.031),m['zinc'],.009,(.025,0,0))
    for u in (2.529,2.971):
        b.box('Phone ear',(u,-.112,b.sill+.611),(.024,.202,.15),m['trim'],.01)
    f.block(m['ink'],(2.746,-.171,b.sill+.102),(.204,.021,.045))
    f.block(m['alloy'],(2.751,-.183,b.sill+.104),(.114,.012,.021))
    for u,v,a in ((2.586,1.45,.17),(2.726,1.422,-.13)):
        f.rod(m['blued'],(u,-.107,v),(u,-.186,v),.017,8)
    f.finish('Hood catches')

def overhead(b):
    """Shielded wireway installed after the original roof weld."""
    m=b.m
    w,d,h=b.size
    f=Batch(b)
    b.box('Top elbow',(1.982,.324,h+.053),(1.59,.429,.113),m['trim'],.033)
    b.box('Elbow lid',(1.982,.324,h+.111),(1.62,.444,.049),m['paint'],.013)
    for j in range(2):
        y=.306+j*.061
        x=1.22
        f.tube(m['plug' if j else 'blued'],[(x,y,h+.061),(.942,y,h+.039),(.693,y,h+.038),
             (.477,y+.064,h+.065),(.317,y+.097,h+.073),(-.771,y+.098,h+.028),
             (-1.834,y+.098,h+.056),(-2.199,y+.104,h+.074),(-2.292,y+.11,h+.049),
             (-2.318,y+.112,h+.006)],.019,9)
        f.rod(m['aged'],(x-.088,y,h+.056),(x+.07,y,h+.056),.029,8)
    for x in (-1.874,.331):
        f.block(m['rail'],(x,.43,h+.049),(.033,.139,.103))
    f.finish('Roof flex')

def wired_lite(b,k,left,right,coat,exit_mat):
    # Full 35 mm rebate. Only one sheet changes the direction of a ray,
    # so the second surface transmits what has already scattered.
    x,y,z=b.glass
    w,d,h=base.GLASS_SIZE
    faces=[(0,1,2,3),(4,7,6,5)]+[(i,i+4,(i+1)%4+4,(i+1)%4) for i in range(4)]
    verts=[(x+u,y+s*d/2,z+v*h/2) for s in (-1,1)
           for u,v in ((left,-1),(right,-1),(right,1),(left,1))]
    ob=b.mesh('Wired pane '+str(k+1),verts,faces,coat)
    ob.data.materials.append(exit_mat)
    ob.data.materials.append(b.m['seal'])
    ob.data.polygons.foreach_set('material_index',[0,1,2,2,2,2])
    ob['fitted_later']=bool(k==PANES-1)

def clear_laminate(b):
    mat=bpy.data.materials.new(PFX+'Inner face')
    mat.use_nodes=True
    tree=mat.node_tree
    tree.nodes.clear()
    glass=tree.nodes.new('ShaderNodeBsdfTransparent')
    glass.inputs[0].default_value=(.989,.991,.988,1)
    target=tree.nodes.new('ShaderNodeOutputMaterial')
    tree.links.new(glass.outputs[0],target.inputs[0])
    return mat

def cable_entry(b):
    """Smaller armoured jumper from the voice circuit to the board."""
    m=b.m
    f=Batch(b)
    for s in range(2):
        x=3.07+s*.026
        f.tube(m['blued' if s else 'plug'],[(x,-.115,2.62),(x+.006,-.115,2.343),
              (x-.018,-.139,2.297),(x-.07,-.141,2.258),(x-.197,-.158,2.226),
              (x-.243,-.162,2.212),(x-.291,-.158,2.149),(x-.281,-.15,1.91)],.009+s*.003,8)
        f.rod(m['rail'],(x-.281,-.15,1.917),(x-.281,-.15,1.999),.017,8)
    f.block(m['zinc'],(3.071,-.11,2.56),(.144,.074,.143))
    f.block(m['trim'],(3.075,-.147,2.56),(.148,.031,.13))
    for u in (3.035,3.114):
        disc(f,m['alloy'],u,-.162,2.56,.011,.012,6)
    f.finish('Handset feed')

def hard_use(b):
    """Three leaky paths below the cap seam, and primer on the post corners."""
    m=b.m
    f=Batch(b)
    # Where the water passes a folded edge, follow its changing depth.
    for x,length in zip(ROOF_RUNS,(.146,.103,.121)):
        erosion(b,f,x,-.29,4.931,.027,.046,m['oxide'],m['grime'])
        erosion(b,f,x,-.275,4.856,.037,.021,m['aged'],m['oxide'])
        erosion(b,f,x+.006,-.002,4.821-length*.5,.047,length,m['oxide'],m['grime'])
        erosion(b,f,x-.021,-.002,4.819-length*.36,.015,length*.72,m['aged'],m['oxide'])
    # Flattened hands rub the edge but the recessed paint stays dark.
    for x,y,z,w,h in [(-3.196,-.042,1.868,.023,.193),(-3.241,-.085,1.435,.027,.207),
                      (3.238,-.086,1.522,.028,.447)]:
        erosion(b,f,x,y,z,w,h,m['zinc'],m['aged'])
    for x,z,w in [(-1.992,1.183,.141),(-2.793,1.158,.291),(-1.43,1.152,.067)]:
        erosion(b,f,x,-.337,z,w,.016,m['blued'],m['zinc'])
    # Very short flakes across the dark post shoulders and along the threshold.
    for x in (-2.989,-1.449,1.451,2.99):
        for z in (1.342,3.207):
            erosion(b,f,x-.022,-.1168,z,.013,b.rnd.uniform(.052,.119),m['rail'],m['blued'])
    for x in (-3.036,-2.846,-1.838,-1.681,-.43,.915,2.277):
        erosion(b,f,x,-.097,.164,b.rnd.uniform(.16,.376),.026,m['graphite'],m['grime'])
    f.finish('Drains and worn returns')

def table_use(b):
    """One small dog-eared duplicate ticket jammed under the cup."""
    m=b.m
    z=b.sill-.0091
    # The raised corner is the free one over the sill.
    f=Batch(b)
    x=-2.182
    y=-.246
    f.add(m['paper'],[(x+u,y+v,z+h) for u,v,h in [(-.105,-.029,0),(.029,-.079,0),
          (.093,-.073,.004),(.124,-.037,0),(.082,.065,0),(-.088,.092,0)]],
          [(0,1,3,4,5),(1,2,3)])
    for i in range(6):
        f.block(m['teal'],(x+.011+i*.008,y-.017,z+.0005),(.004,.045,.0004),(0,0,-.237))
    # A few partial rings, the remains of yesterday's coffee.
    for u,v in ((-.154,.023),(-.147,.037)):
        f.tube(m['grime'],[(x+u+.047*cos(i*tau/24),y+v+.047*sin(i*tau/24),z-.001)
               for i in range(1,19)],.0013,5)
    f.finish('Carbon slip and cup marks')

def footings(b):
    """Welded shoe pairs sit clear of the brass inlay, inside the office."""
    w,d,h=b.size
    y0=base.BRASS_Y-base.DESK_FRONT[1]
    m=b.m
    f=Batch(b)
    gap=.5*base.BRASS_W+.038
    for side in (-1,1):
        u=side*(.5*w-.103)
        for a,c in ((.11,y0-gap),(y0+gap,d-.08)):
            f.block(m['trim'],(u,(a+c)*.5,.045),(.164,c-a,.09))
            for v in (a+.103,c-.103):
                f.block(m['rail'],(u-side*.066,v,.032),(.254,.172,.064))
                f.rod(m['graphite'],(u-side*.142,v,.051),(u-side*.142,v,.086),.028,6)
        f.block(m['blued'],(u,y0,.105),(.17,2*gap+.111,.097))
    f.finish('Bridge shoes')
    # Seafastening at the ends of the bumper. Welded returns terminate
    # short of the aisle edge. Rubber packing goes right down to the deck.
    for i,x in enumerate((-3.022,2.995)):
        b.box('Resilient pad',(x,-.132,.011),(.296,.272,.024),m['rubber'],.006)
        b.box('Hold down',(x,-.132,.04),(.284,.262,.039),m['trim'],.007)
        b.box('Seat heel',(x,-.103,.114),(.272,.039,.164),m['zinc'],.007)
        for sign in (-1,1):
            u=x+sign*.092
            f.rod(m['ink'],(u,-.203,.056),(u,-.203,.071),.035,12)
            f.rod(m['rail' if i else 'blued'],(u,-.203,.067),(u,-.203,.095),.024,6)
            f.rod(m['aged'],(u,-.203,.091),(u,-.203,.098),.014,9)
            disc(f,m['ink'],u,-.117,.15,.024,.012,10)
            disc(f,m['alloy'],u,-.128,.15,.015,.011,6)
        pts=[(x+s*.013,y,z) for s in (-1,1) for y,z in
             ((-.119,.166),(-.147,.166),(-.239,.076),(-.239,.058),(-.119,.058))]
        f.add(m['trim'],pts,[(4,3,2,1,0),(5,6,7,8,9)]+
              [(j,(j+1)%5,(j+1)%5+5,j+5) for j in range(5)])
        erosion(b,f,x,-.1236,.134,.112,.026,m['bare'],m['blued'])
    f.finish('Heel braces')

def light_shields(b,loc):
    """Turned-down lips and end plates keep the light off the window."""
    m=b.m
    x,y,z=loc
    # Lamp local coordinates, along the shade and across the glass.
    f=Batch(b)
    for s in (-1,1):
        u=x+s*.784
        f.block(m['trim'],(u,y-.068,z+.038),(.039,.446,.212),(1.04,0,0))
        f.rod(m['rail'],(u-.024,y-.085,z+.073),(u+.024,y-.085,z+.073),.027,8)
        f.block(m['paint'],(x,y+.202*s*cos(1.04)-.064,z+.202*s*sin(1.04)+.034),
                (1.593,.021,.244),(1.04,0,0))
        f.block(m['rail'],(x+s*.61,y-.164,4.826),(.154,.105,.05))
    f.finish('Enclosed fixture')

def shelf_fasteners(b):
    """Low clips at the return and rivets on the intake."""
    f=Batch(b)
    m=b.m
    for u in (-2.86,-1.747):
        for z in (.366,.756):
            disc(f,m['blued'],u,-.084,z,.016,.012,8)
            disc(f,m['rail'],u,-.096,z,.01,.008,6)
    for u in (-2.913,-1.468,.734,2.356):
        f.block(m['blued'],(u,-.306,b.sill-.085),(.091,.058,.029))
        disc(f,m['graphite'],u,-.327,b.sill-.051,.012,.011,8)
        disc(f,m['rail'],u,-.336,b.sill-.051,.008,.003,6)
    f.finish('Retaining dogs')

def watch_counter(b):
    """Silhouettes at two distances. Keep the floor clear behind the shallow desk."""
    m=b.m
    f=Batch(b)
    # A folded aluminium task light clamped to the far left end of the
    # writing ledge. Turned off. Gooseneck and reflector sit close to the lite.
    x,y,z=-1.236,.14,1.588
    f.block(m['graphite'],(x,y,z+.021),(.164,.068,.062),(0,.01,.062))
    f.rod(m['rail'],(x,y,z-.018),(x,y,z+.092),.035)
    f.tube(m['ink'],[(x+dx,y+dy,z+dz) for dx,dy,dz in
        [(0,0,.057),(-.026,.006,.176),(-.039,.01,.277),(-.031,.011,.351),
         (.006,.012,.417),(.128,.014,.521),(.176,.016,.546),
         (.225,.015,.544),(.27,.013,.497)]],.019,10)
    cap=b.empty('Clamp light head',(x+.271,y+.012,z+.496))
    cap.rotation_euler=(.011,-.57,-.074)
    form(b,'Black shade',cap,[(-.162,.126,.118,0),(-.147,.128,.12,0),
        (-.072,.086,.082,0),(-.059,.054,.049,0),(.012,.041,.039,0)],m['trim'])
    b.cyl('Reflector rim',(0,0,-.157),.13,.012,m['rail'],bevel=.003,n=24,parent=cap)
    f.rod(m['plug'],(x+.033,y,z+.057),(x+.046,y,z+.087),.012,8)
    # Desk items form an uneven group near the clamp.
    f.rod(m['press'],(-.981,.184,z),(-.981,.184,z+.126),.049,16)
    for i,(dx,h) in enumerate(((-.066,.24),(-.019,.266),(.045,.21),(.072,.253))):
        f.rod(m['lead' if i%2 else 'ink'],(-.981,.175+i*.006,z+.048),
              (-.981+dx,.163+i*.008,z+h),.0075,7)
    # Staggered outgoing file beside the far stop, held in a folded tray.
    for i in range(4):
        x1=1.084+i*.072
        h=.218+(.024,.119,.056,.028)[i]
        f.block(m['press' if i%2 else 'phone'],(x1,.183,z+.091+h/2),(.061,.118,h),
                (0,(.15,.035,.016,-.037)[i],-.032*i))
    f.block(m['blued'],(1.348,.189,z+.219),(.038,.164,.266))
    f.block(m['blued'],(1.227,.189,z+.092),(.253,.159,.014))
    f.finish('In tray and pens')
    # Backing panels and cable chase below the rear wall lamp.
    b.box('Lower lining',(-.697,4.538,1.291),(3.457,.051,.83),b.mat('Old lining','#B4AF98',.031,.62),.012)
    b.box('Switched trunking',(.799,4.502,2.62),(.045,.095,1.702),m['trim'],.008)
    b.box('Trunking return',(-.049,4.498,3.119),(1.711,.092,.055),m['rail'],.007)
    b.box('Fuse cover',(.828,4.452,2.499),(.204,.136,.264),m['rail'],.012)

def apron_finish(b):
    # Dirt splashes below the bumper and is scoured off in bands by boots.
    # Generated Z is local to each panel, Object keeps the spots at real scale.
    m=b.m
    repl=m['kick'].copy()
    repl.name=PFX+'Replacement locker'
    m['replacement']=repl
    for mat,is_new in ((repl,True),(m['kick'],False)):
        nt=mat.node_tree
        n,l=nt.nodes,nt.links
        uv=n.new('ShaderNodeTexCoord')
        sep=n.new('ShaderNodeSeparateXYZ')
        l.new(uv.outputs['Generated'],sep.inputs[0])
        noise=n.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=6.4
        noise.inputs['Roughness'].default_value=.62
        noise.inputs['Detail'].default_value=5.5
        l.new(uv.outputs['Object'],noise.inputs['Vector'])
        height=n.new('ShaderNodeMath')
        height.operation='MULTIPLY_ADD'
        l.new(noise.outputs[0],height.inputs[0])
        height.inputs[1].default_value=.687
        l.new(sep.outputs['Z'],height.inputs[2])
        dirt=n.new('ShaderNodeMapRange')
        l.new(height.outputs[0],dirt.inputs[0])
        for i,v in enumerate((.254,.608,.629 if is_new else .95,0.),1):
            dirt.inputs[i].default_value=v
        p=n.get('Principled BSDF')
        for socket,value in [('Base Color',shared.linear('#39332A')),('Roughness',(.674,.674,.674,1))]:
            a=p.inputs[socket]
            source=a.links[0].from_socket
            if is_new and socket=='Base Color':
                tint=n.new('ShaderNodeMixRGB')
                tint.inputs[0].default_value=.574
                tint.inputs[2].default_value=shared.linear('#536D60')
                l.new(source,tint.inputs[1])
                source=tint.outputs[0]
            mix=n.new('ShaderNodeMixRGB')
            l.new(dirt.outputs[0],mix.inputs[0])
            l.new(source,mix.inputs[1])
            mix.inputs[2].default_value=value
            l.new(mix.outputs[0],a)
    m['rust']=shared._finish(b.mat('Old leak','#934824',.206,.59),(2.1,1.,.48),.6,'#B77840',.573)
    m['bare']=shared._finish(b.mat('Undercoat','#AA976F',.328,.452),(1.,1.,4.),.513,'#644937',.584)
    m['boot']=b.mat('Rubber streaks','#37352E',.074,.51)
    m['bloom']=shared._finish(b.mat('Copper stain','#756653',.169,.666),(1.1,1.,.53),.51,'#54423A',.497)
    for key,amt in (('bloom',.56),('rust',.83)):
        p=m[key].node_tree.nodes.get('Principled BSDF')
        p.inputs['Alpha'].default_value=amt

def access_covers(b):
    m=b.m
    f=Batch(b)
    # Inset pull rings at the adjoining edges of two access panels.
    for sign in (-1,1):
        x=.751+sign*.197
        z=.767+sign*.007
        disc(f,m['case'],x,-.042,z,.068,.008,24)
        disc(f,m['rail'],x,-.047,z,.061,.01,24)
        disc(f,m['ink'],x,-.055,z,.047,.008,24)
        disc(f,m['aged'],x,-.061,z,.022,.008,12)
        f.block(m['grime'],(x,-.069,z),(.007,.002,.03),(0,sign*.37,0))
        off=.032 if sign<0 else .01
        f.tube(m['alloy' if sign<0 else 'rail'],
               [(x+.041*cos(t*pi/12),-.066-off*sin(t*pi/12),z-(.026 if sign<0 else .041)*sin(t*pi/12))
                for t in range(13)],.007,7)
        for t in (-1,1):
            xx=x+t*.039
            f.block(m['rail'],(xx,-.068,z+.002),(.016,.018,.022))
            xx=.751+sign*(2.223 if sign<0 else 2.237)
            zz=.596+t*.228
            f.block(m['blued'],(xx,-.049,zz),(.134,.017,.084))
            f.rod(m['rail'],(xx,-.064,zz-.048),(xx,-.064,zz+.051),.015,10)
            f.rod(m['aged'],(xx,-.064,zz-.015),(xx,-.064,zz+.015),.017,10)
            for s in (-1,1):
                disc(f,m['ink'],xx+s*.041,-.055,zz,.013,.008,8)
                disc(f,m['rail'],xx+s*.041,-.061,zz,.0075,.006,6)
    # One removable louvre panel near the cable entrance. A short grille
    # balances the long ventilation slots under the log without repeating them.
    x,z=2.595,.598
    b.box('Filter flange',(x,-.047,z),(.473,.019,.326),m['trim'],.008)
    for i in range(5):
        zz=z-.097+i*.049
        f.block(m['ink'],(x,-.058,zz),(.376,.012,.031))
        f.block(m['paint'],(x,-.07,zz+.013),(.39,.058,.016),(.46-.27*(i==1),0,0))
    for s in (-1,1):
        for t in (-1,1):
            disc(f,m['rail'],x+.208*s,-.056,z+.133*t,.01,.009,6)
    # Half-sunk flashing and rivets over an old repair.
    for x in (-2.97,-1.576,-.212,.771,2.941):
        f.block(m['trim'],(x,-.096,.131),(.121,.011,.091))
        for dx in (-.033,.033):
            disc(f,m['blued'],x+dx,-.099,.138,.014,.014,8)
    f.finish('Inspection flaps and rings')

def drainage(b):
    m=b.m
    f=Batch(b)
    rnd=random.Random(SEED+464)
    # Irregular runnels taper downhill. Keep the rust core towards the screw
    # and a fan of dissolved oxide wider than the fresh colour at the top.
    def stain(x,y,z,length,width,mat,drift):
        n=max(7,round(length*86))
        pts=[]
        k=rnd.random()*6
        for i in range(n+1):
            t=i/n
            shift=drift*t+width*(.084*sin(k+18*t)+rnd.uniform(-.069,.069))
            half=width*((1.-t)**.83)*rnd.uniform(.152,.414)
            if i==n:half=.00035
            for s in (-1,1):
                pts.append((x+shift+s*half,y,z-length*t))
        f.add(mat,pts,[(i,i+1,i+3,i+2) for i in range(0,n*2,2)])
    # Bleeds from the three damaged roof patches down the cap, across
    # the return below the eave and onto the rolled rim of the timetable.
    for i,x in enumerate(ROOF_RUNS):
        u=x+(.004,-.003,-.011)[i]
        y=(-.3024,-.2892,-.3024)[i]
        end=(.137,.094,.126)[i]
        stain(u,y,4.948,.083,.049,m['bloom'],.009)
        stain(u+.006,y-.00052,4.938,.076,.023,m['rust'],.008)
        stain(u+.009,-.0034,4.837,end,.067,m['bloom'],.002)
        stain(u+.008,-.0041,4.832,end*.92,.023,m['rust'],.007)
        stain(u+.022,-.0037,4.829,end*.63,.016,m['rust'],-.004)
        if i!=1:stain(u+.009,-.1567,4.674,.062,.034,m['bloom'],.004)
    # Three streaks below worn fasteners, broken at the seams.
    for x,z,length in ((-1.377,.958,.215),(.687,.937,.135),(2.969,.945,.274)):
        disc(f,m['grime'],x,-.043,z,.019,.006,9)
        disc(f,m['aged'],x,-.048,z,.011,.006,6)
        stain(x,-.0441,z,length,.071,m['bloom'],.008)
        stain(x-.006,-.0444,z-.01,length*.63,.02,m['rust'],.011)
        stain(x+.01,-.0449,z-.011,length*.44,.013,m['bloom'],-.004)
    for x in (-2.927,-1.473,2.308):
        stain(x+.026,-.0852,1.09,.068,.048,m['oxide'],.004)
    # Fanned boot marks dragged over dry salt just above the rubber bumper.
    for x,z,angle in ((-.876,.348,-.125),(-.526,.283,.12),(1.47,.322,.217),
                      (1.72,.409,-.192),(2.783,.277,-.08),(-2.874,.282,.164)):
        for j in range(rnd.randint(2,5)):
            u=x+rnd.uniform(-.065,.091)
            w=rnd.uniform(.06,.238)
            v=z+rnd.uniform(-.032,.023)
            h=rnd.uniform(.004,.017)
            pts=[]
            for k in range(11):
                t=k/10
                p=(t-.5)*w
                for s in (-1,1):
                    pts.append((u+p,-.044-.00029*j,v+angle*p+s*h*sin(t*pi)*rnd.uniform(.07,.77)))
            f.add(rnd.choice([m['boot'],m['boot'],m['bare'],m['rail']]),pts,
                  [(k,k+2,k+3,k+1) for k in range(0,20,2)])
    f.finish('Wick lines and boot drag')

def roof_detail(b):
    # The S3 view skims the weather cover and the west return. No loose
    # objects on this roof. Overlap the joints with folded standing seams.
    m=b.m
    f=Batch(b)
    for i,x in enumerate((-2.674,-1.103,.46,2.034)):
        for y,d in ((.092,.613),(2.715,4.053)):
            f.block(m['blued'],(x,y,5.006),(.082,d,.016))
            f.block(m['rail'],(x-.008,y,5.022),(.023,d,.025))
        for y in (.183,1.145,2.271,3.438,4.612):
            f.block(m['trim'],(x,y,5.019),(.093,.048,.044))
            f.rod(m['aged'],(x+.026,y,5.031),(x+.026,y,5.052),.009,6)
    # Shallow access lid with folded edges and a conduit leading to it.
    b.box('Weather gasket',(-1.783,1.723,5.012),(1.163,1.062,.033),m['rubber'],.014)
    b.box('Air return lid',(-1.783,1.723,5.038),(1.207,1.124,.057),m['paint'],.017)
    for s in (-1,1):
        for y in (1.329,2.143):
            x=-1.783+s*.58
            f.block(m['trim'],(x,y,5.046),(.117,.112,.059))
            f.block(m['rail'],(x,y,5.076),(.121,.037,.015))
            f.rod(m['blued'],(x,y,5.076),(x,y,5.101),.019,6)
    f.tube(m['graphite'],[(-2.313,.464,5.015),(-2.347,.51,5.048),
            (-2.312,.656,5.055),(-2.188,.803,5.036),(-2.09,.909,5.03),
            (-2.036,1.016,5.031),(-2.028,1.166,5.032)],.027,9)
    for u in (-2.957,-2.654,-2.272,-1.904,-1.597):
        f.block(m['rail'],(u,4.112,5.004),(.022,.821,.014))
    # Louvres under the western eave. An offset duct and the clips
    # underneath have to remain inside the west wall line.
    for y in (.68,4.054):
        f.block(m['blued'],(-3.277,y,4.608),(.04,.427,.341))
        for i in range(6):
            f.block(m['ink'],(-3.297,y,4.482+i*.05),(.005,.364,.034))
            f.block(m['trim'],(-3.281,y,4.505+i*.05),(.031,.383,.016),(0,-.49,0))
        for s in (-1,1):
            f.rod(m['rail'],(-3.291,y+s*.198,4.602),(-3.3,y+s*.198,4.602),.013,6)
    f.finish('Roof cover and cleats')

def tea_break(b):
    # Hammer-tone vacuum flask in the logbook corner, repaired strap and
    # the handle of a spoon partly hidden by the white tin cup.
    m=b.m
    x,y,z=-2.477,-.161,b.sill-.010
    f=Batch(b)
    green=shared._finish(b.mat('Bottle green','#465E50',.62,.267),(1.,1.,.81),.44,'#BCAC92',.587)
    base=b.empty('Flask on shelf',(x,y,z))
    base.rotation_euler.z=-.34
    form(b,'Vacuum flask',base,[(.01,.053,.053,0),(.017,.061,.061,0),(.269,.06,.06,0),
            (.286,.058,.058,0),(.309,.049,.049,0),(.313,.042,.042,0)],green,24)
    for z1,z2,r,key in [(0,.031,.062,'rail'),(.03,.035,.062,'alloy'),(.307,.321,.046,'rubber'),
                        (.319,.391,.052,'rail'),(.321,.329,.053,'alloy'),(.388,.393,.047,'graphite')]:
        f.rod(m[key],(0,0,z1),(0,0,z2),r,24)
    for z1 in (.061,.229):
        f.rod(m['blued'],(0,0,z1),(0,0,z1+.012),.0615,24)
    f.tube(m['plug'],[(-.047,0,.238),(-.091,0,.233),(-.107,0,.216),(-.107,0,.106),
                     (-.092,0,.068),(-.059,0,.062)],.011,8)
    f.rod(m['aged'],(-.107,0,.108),(-.107,0,.144),.0125,10)
    f.block(m['paper'],(.002,-.061,.196),(.043,.0017,.019),(0,.11,0))
    f.finish('Patched handle and cap',parent=base)
    f.rod(m['alloy'],(-2.282,-.216,z+.074),(-2.335,-.218,z+.172),.0046,8)
    f.rod(m['rail'],(-2.326,-.218,z+.15),(-2.344,-.218,z+.181),.0073,8)
    f.finish('Teaspoon')

def pinned_slips(b):
    # The ruled watch order and the worn folded switch diagram are
    # taped to the outside. Only the lower, untaped edge catches the draught.
    m=b.m
    m['kraft']=shared._finish(b.mat('Old buff card','#867550',.015,.761),(1.,1.,1.),.234)
    m['tape']=b.mat('Cloth tape','#8C836B',.031,.579)
    m['slip']=b.mat('Faded order','#757E79',.02,.57)
    rnd=random.Random(SEED+156)
    f=Batch(b)
    for j,(x,z,w,h,tilt) in enumerate(((-2.706,2.266,.237,.312,-.124),
                                       (1.908,1.978,.319,.214,.079))):
        clip=b.empty('Watch notice',(x,-.032,z))
        # Set the register at the top edge to make it the rotation pivot.
        clip.rotation_euler=(0.,tilt,0.)
        a=w*.5
        mat=m['kraft' if j==0 else 'slip']
        b.box('Work slip',(0,0,-h*.5), (w,.0015,h),mat,.0005,parent=clip)
        def rule(u,v,ww,height,ink):
            f.block(m[ink],(u,-.0013,-v),(ww,.00053,height))
        rule(-.12*w,.029,.54*w,.014,'ink')
        rule(-.212*w,.047,.34*w,.004,'stamp')
        for k in range(6 if j else 9):
            y=.072+k*.021
            rule(-.018*w,y,.815*w,.0019,'teal')
            for q in range(3):
                if rnd.random()<.14:continue
                length=rnd.uniform(.074,.195)*w
                rule(w*(-.41+.255*q)+length/2,y+.008,length,.0036,'ink')
        if j==0:
            for u in (-.422,-.167,.084,.39):
                rule(u*w,.169,.0021,.194,'teal')
            rule(.145*w,.281,.29*w,.011,'stamp')
        else:
            for u in (.281,.372):
                disc(f,m['ink'],u*w,-.0009,-.035,.011,.0016,9)
                disc(f,m['kraft'],u*w,-.0022,-.035,.006,.001,8)
        # Tear and dog-ear, dark on the inner face.
        f.add(m['paper'],[(a,-.002,-h+.042),(a-.046,-.002,-h+.001),
                         (a-.006,-.028,-h+.011)],[(0,1,2)])
        f.block(m['tape'],(-.133*w,-.0009,.002),(.094,.0036,.042),(-.206,.078-.223*j,0))
        if j:f.block(m['tape'],(.353*w,-.0012,-.003),(.049,.003,.043),(-.216,-.25,0))
        f.finish('Carbon tables and tabs',parent=clip)
        for t in range(-8,230,3):
            breathe=sin(.194*t+j+.61*sin(.12*t))*(.027+.012*sin(.289*t+1.21*j))
            clip.rotation_euler.x=-.053+breathe-.014*cos(.371*t+.88*j)
            clip.keyframe_insert('rotation_euler',index=0,frame=t)
    # A folded duplicate behind the slats of the old pane, almost in shadow.
    b.box('Cancelled duplicate',(-2.516,.032,2.124),(.169,.0017,.236),m['paper'],.0006,
          (0,.213,.002))
    b.box('Inside tape',(-2.487,.029,2.24),(.094,.003,.038),m['tape'],.001,(0,-.308,.003))

def build():
    # Only entry point. Lamps and film cues are self-contained in DESK.
    # If the glass angle changes, check the glance at 28 and the profile at 34.
    b=Office()
    materials(b)
    details_palette(b)
    weathered_metal(b)
    apron_finish(b)
    shell(b)
    timetable(b)
    window(b)
    lighting(b)
    dispatcher(b)
    log(b)
    charms(b)
    mug(b)
    radio(b)
    controls(b)
    wall_clock(b)
    conduit(b)
    support(b)
    backroom(b)
    deck_wear(b)
    grease(b)
    writing_desk(b)
    hardware(b)
    overhead(b)
    switchgear(b)
    hard_use(b)
    table_use(b)
    cable_entry(b)
    footings(b)
    shelf_fasteners(b)
    watch_counter(b)
    access_covers(b)
    drainage(b)
    roof_detail(b)
    tea_break(b)
    pinned_slips(b)
