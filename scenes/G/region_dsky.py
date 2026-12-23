"""Panel four, LM-5 • display keyboard.
The clocks, face datum, pivots, contacts, segment identities and states come
from base + shared. Dimensions in the workshop below are mm (x, z, stand-off).
Stand-off is measured towards the crew, along minus local Y.
"""
import bpy
from math import sin, cos, pi, tau, radians, sqrt, atan2, hypot, exp
from random import Random
import base, shared
from region_dsky_type import print_part

SEED = 692007
MM = .001
ANN_X, FILTER_X, BANK_Z = -40.8, 40.3, 35.10
BEZEL_W, BEZEL_H = 79.7, 114.6
KEY_COUNT, TILE_COUNT, SIDE_BOLTS, END_BOLTS = 19,14,8,4
PRESSED = tuple(name for name,fr in base.PRESSES)
LIME, LINE, LEGENDS = 2.4, 1.28, .66
PROG_TINT, PROG_SCALE = (.65,.382,.004,1),.71
# Unresolved activity in the separate COMP ACTY wafer. It never goes dark.
# A lower duty cycle briefly after restart, more work during data entry,
# then two small changes during the hold, away from the alarm beat.
ACTIVITY = ((1,1.72),(222,1.72),(230,1.81),(235,1.29),(241,1.84),
            (257,1.74),(266,1.48),(274,1.81),(297,1.83),(307,1.52),
            (310,1.43),(315,1.68),(324,1.84),(331,1.50),(342,1.82),
            (361,1.82),(367,1.34),(370,1.43),(376,1.81),(389,1.74),
            (395,1.89),(401,1.78),(407,1.41),(414,1.75),(422,1.79))
STAMP = 'DSKY_LM.'
# Vertical edge, distance along edge, distance across, grain count
FINES = ((0,67.28,-16.90,6),(1,64.57,5.43,3),(1,9.6,75.07,5),
         (0,-51.8,-16.74,7),(1,31.72,-6.29,5),(1,82.41,-75.6,4),
         (0,12.3,-15.7,8),(0,70.1,-15.1,5),(0,40.8,-16.69,4),
         (1,2.77,74.93,6),(1,76.7,5.81,6),(1,44.03,5.3,5),
         (0,-17.02,-16.82,8),(1,-11.19,-75.3,6),(1,55.83,-6.31,5))

def xyz(x,z,d):
    return (x*MM,-d*MM,z*MM)

def principal(m):
    return m.node_tree.nodes['Principled BSDF'].inputs

def change(m,hex6=None,rough=None,metal=None):
    s=principal(m)
    if hex6: s['Base Color'].default_value=m.diffuse_color=shared._rgba(hex6)
    for which,v in (('Roughness',rough),('Metallic',metal)):
        if v is None: continue
        for l in list(s[which].links): m.node_tree.links.remove(l)
        s[which].default_value=v
    return m

def rr(w,h,r,n=7):
    """Four radiused corners in order as seen from the equipment bay aisle."""
    x,z=w/2-r,h/2-r
    return [(sx*x+r*cos(t),sz*z+r*sin(t))
            for k,(sx,sz) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1)))
            for j in range(n+1) for t in ((k+j/n)*pi/2,)]

def profile(k,p,name,x,z,sections,mat,*,n=7,solid=False,seal=False):
    """Screw, bezel or casting from rounded rectangles in (w,h,r,d).
    Sweep up the outside, across the lip, then back down the bore.
    """
    vs=[]; fs=[]
    for w,h,r,d in sections:
        vs.extend(xyz(a,b,d) for a,b in rr(w,h,r,n))
    count=4*(n+1)
    for j in range(len(sections)-1+int(seal)):
        a,b=j*count,((j+1)%len(sections))*count
        for i in range(count):
            i1=(i+1)%count
            fs.append((a+i,a+i1,b+i1,b+i))
    if solid:
        fs+=[tuple(reversed(range(count))),tuple(range(len(vs)-count,len(vs)))]
    o=k.mesh(name,vs,fs,mat,p,smooth=True)
    if solid:
        o.data.polygons[-1].use_smooth=False
        o.data.polygons[-2].use_smooth=False
    o.location=xyz(x,z,0)
    return o

def patina(mesh,chin,oil):
    for key,data in [('Enamel loss',chin),('Edge film',oil)]:
        vals=mesh.attributes.new(name=key,type='FLOAT',domain='POINT')
        vals.data.foreach_set('value',data)


def retaining_ring(k,p,name,x,z,sections,mat,n):
    """The exposed faces bow slightly under preload. Machine two rolled
    lips, connected by the flat enamel land. Small knocks in the paint are
    deepest on the shoulders. Section depths from the panel face in mm.
    """
    rng=Random(SEED+int(5*x))
    # Side, point along, inside or outside shoulder, length, severity.
    chafe=(
        ((3, 13.1,1,.69,1.12),(3,14.4,1,.18,.96),(2,20.3,0,1.87,.81),
         (1, 22.7,0,.71,.99),(3,-31.8,0,.52,1.),(2,-12,1,.63,1.12)),
        ((1, -18.9,0,.81,.96),(1,-17.3,0,.24,1.13),(1,20.58,1,.42,.87),
         (3,  4.1,1,.84,.937),(3,5.32,1,.24,.983),(2,-18.5,1,1.36,.821)),
    )[int(x>0)]
    specs=[]
    counts=(96,138,96,138)
    for j,steps in enumerate(counts):
        for t in range(n+1):specs.append((j,t/n,True))
        zz=52.87 if j%2 else 35.42
        along=[2*i/steps-1 for i in range(1,steps)]
        for band,at,_,size,_ in chafe:
            if j!=band:continue
            along+=[(at+size*a*.24)/zz for a in range(-6,7)]
        if j in (0,1):along=[-a for a in along]
        for t in sorted(along):
            if abs(t)<.999:specs.append((j,t,False))
    vs=[];fs=[];loss=[];oil=[]
    count=len(specs)
    for level,(w,h,r,d) in enumerate(sections):
        upper=level>5
        # Interior lip carries a little more embedded grit.
        file=(0,.46,.83,1,.89,.52,.07,.06,.61,.915,1,.83,.48,0)[level]
        for j,t,corner in specs:
            sx,sz=((1,1),(-1,1),(-1,-1),(1,-1))[j]
            if corner:
                a=(j+t)*pi/2.
                u,v=sx*(w*.5-r)+r*cos(a),sz*(h*.5-r)+r*sin(a)
            elif j%2:
                u,v=sx*w*.5,-sz*t*(h*.5-r)
            else:
                u,v=-sx*t*(w*.5-r),sz*h*.5
            q=v if j%2 else u
            chip=0
            if not corner:
                for band,at,inside,width,amount in chafe:
                    if j==band and inside==upper:
                        chip+=amount*exp(-((q-at)/width)**2)
            handling=.174+.11*sin(.17*q+2*j+x)+.071*sin(.89*q+.199*x)
            exposure=max(0,handling+.032*rng.random()+chip*rng.uniform(.674,1.112))*file
            stress=.022*sin(u*.093+v*.063+x*.19)
            depth=d+stress-min(.087,exposure*.047)
            vs.append(xyz(u,v,depth))
            loss.append(exposure)
            oil.append((0,.7,.44,.195,.06,.03,.007,.028,.07,.15,.30,.62,1,1)[level])
        for i in range(count):
            a=level*count
            b=((level+1)%len(sections))*count
            j=(i+1)%count
            fs.append((a+i,a+j,b+j,b+i))
    ret=k.mesh(name,vs,fs,mat,p,smooth=True)
    ret.location=xyz(x,z,0)
    patina(ret.data,loss,oil)
    return ret


def rim(k,p,name,x,z,w,h,r,back,top,t,bevel,mat,n=7):
    b=bevel
    sections=[(w,h,r,back),(w,h,r,top-b)]
    for f in (.20,.45,.7,1):
        delta=b*(1-cos(pi/2*f))
        sections.append((w-2*delta,h-2*delta,r-delta,top-b+b*sin(pi/2*f)))
    if name=='Retainer':
        for delta in (b+.322,t-b-.367):
            sections.append((w-2*delta,h-2*delta,r-delta,top))
    for f in (1,.7,.45,.2,0):
        delta=t-b*(1-cos(pi/2*f))
        sections.append((w-2*delta,h-2*delta,max(.11,r-delta),top-b+b*sin(pi/2*f)))
    sections.append((w-2*t,h-2*t,max(.11,r-t),back))
    if name=='Retainer':return retaining_ring(k,p,name,x,z,sections,mat,n)
    return profile(k,p,name,x,z,sections,mat,n=n,seal=True)

def wipe_texture(k,mat):
    """One dedicated CC0 roughness mask across both covers and handling areas.
    Separate image ID so that assets loaded by another package are untouched.
    """
    import assets
    im=bpy.data.images.load(assets.path('acg_surfaceimperfections003','opacity'),check_existing=False)
    im.name='DSKY_Cloth traces'
    im.colorspace_settings.name='Non-Color'
    im.pack()
    mat['wipe']=im
    marks=bpy.data.images.load(assets.path('acg_fingerprints009','opacity'),check_existing=False)
    marks.name='DSKY_Handling'
    marks.colorspace_settings.name='Non-Color'
    marks.pack()
    mat['prints']=marks

def damp(s,co,im,mm,angle=0,at=(.5,.5)):
    # Orthographic face projection in local x/z. Coords in metres.
    rotate=s.nd('VectorRotate')
    rotate.rotation_type='Y_AXIS'
    s.set(rotate.inputs['Vector'],co)
    s.set(rotate.inputs['Angle'],radians(angle))
    x,z=s.xz(rotate.outputs[0])
    uv=s.nd('CombineXYZ')
    s.set(uv.inputs[0],s.aff(x,1/(mm*MM),at[0]))
    s.set(uv.inputs[1],s.aff(z,1/(mm*MM),at[1]))
    tex=s.nd('TexImage','Lifted by the cleaning cloth')
    tex.image=im
    s.set(tex.inputs['Vector'],uv.outputs[0])
    return tex.outputs['Color']

def wiped_edge(s,co,which):
    # Two light passes across the margins. Achieved through surface
    # scatter and roughness, with intact specular reflection off the glass.
    x,z=s.xz(co)
    reference=s.noise(co,115,2,.67,'Uneven pressure')
    def trace(x0,z0,r,halfwidth):
        xx=s.aff(x,1000,-x0); zz=s.aff(z,1000,-z0)
        rad=s.op('SQRT',s.add(s.mult(xx,xx),s.mult(zz,zz)))
        q=s.add(s.add(rad,-r),s.aff(reference,1.3,-.65))
        ribbon=s.smooth(s.op('ABSOLUTE',q),0,halfwidth,1,0)
        thread=s.noise(s.scale((.936,.13,.325),q),5.04,2.2,.54,'Wipe striations')
        return s.mult(ribbon,s.power(thread,2))
    if which:
        traces=s.add(trace(37,31,67.4,4.35),trace(-31,22,70.2,5.12))
    else:
        traces=s.mult(trace(24,-29,66,3.53),.44)
    rim=s.add(s.power(s.mult(x,27.52),8),s.power(s.mult(z,18.61),8))
    edge=s.smooth(rim,.035,1.09)
    margin=s.add(s.power(s.mult(x,27.92),12),s.power(s.mult(z,18.936),19))
    return edge,s.mult(traces,s.smooth(margin,.203,.53))

def edge_film(s,co,marks,right):
    """Traces from fitting the covers and from cleaning around the gasket.
    One patch of the photograph per pane, at original fingertip scale.
    Choose three partial contacts, keeping the active reading area clear.
    """
    x,z=s.xz(co)
    def pad(u,v,across,along):
        a=s.aff(x,1000/across,-u/across)
        b=s.aff(z,1000/along,-v/along)
        return s.smooth(s.add(s.mult(a,a),s.mult(b,b)),.11,1.18,1,0)
    if right:
        patina=damp(s,co,marks,95,0,(.444,.503))
        touch=s.add(pad(-34,35,10,17),pad(34,-30,11,16))
        touch=s.add(touch,pad(-36,-51,18,14))
    else:
        patina=damp(s,co,marks,104,13,(.42,.55))
        touch=s.add(pad(-32,12,11,24),pad(29,-49,15,14))
    return s.mult(patina,touch)


def edge_coat(s,co,glass,motes,rough):
    # A slightly more reflective margin runs into the blackened
    # seal. The return is visible only near the glass edge.
    x,z=s.xz(co)
    u=s.aff(s.op('ABSOLUTE',x),1000,-32.0)
    v=s.aff(s.op('ABSOLUTE',z),1000,-48.56)
    coat=s.smooth(s.op('MAXIMUM',u,v),.17,3.14,0,.17)
    shine=s.nd('BsdfAnisotropic')
    shine.inputs['Color'].default_value=(.884,.919,.912,1)
    s.set(shine.inputs['Roughness'],s.mult(rough,.66))
    mix=s.nd('MixShader')
    s.set(mix.inputs[0],coat)
    s.set(mix.inputs[1],glass.outputs[0])
    s.set(mix.inputs[2],shine.outputs[0])
    s.set(motes.inputs[1],mix.outputs[0])


def ground_back(k,tint,right):
    """The inside surface never sees a cleaning cloth. Keep the same
    filter tint and shadow transmission without sampling the touch marks
    and scatter again on a ray leaving the rear of the plate.
    """
    rear=k.mat('Filter inner' if right else 'Annunciator inner','D7E2BE',0,.101)
    s=Surface(rear)
    s.nt.nodes.remove(s.bsdf)
    glass=s.nd('BsdfGlass')
    glass.inputs['IOR'].default_value=1.509
    glass.inputs['Roughness'].default_value=.101 if right else .092
    glass.inputs['Color'].default_value=tint
    path=s.nd('LightPath')
    shadow=s.nd('BsdfTransparent')
    shadow.inputs[0].default_value=(.89,.95,.81,1) if right else (.95,.95,.94,1)
    mix=s.nd('MixShader')
    s.set(mix.inputs[0],path.outputs['Is Shadow Ray'])
    s.set(mix.inputs[1],glass.outputs[0])
    s.set(mix.inputs[2],shadow.outputs[0])
    s.set(s.nt.nodes['Material Output'].inputs[0],mix.outputs[0])
    return rear


def cover(k,p,m,right):
    """Actual glass front and rear, a polished edge and an olive-selective
    transmission on the EL side. All numerals and bars sit behind this.
    """
    x=FILTER_X if right else ANN_X
    tint=(.662,.961,.732,1) if right else (.937,.94,.966,1)
    clear=k.mat('Olive laminate' if right else 'Annunciator face','D7E2BE',0,.095)
    s=Surface(clear)
    co=s.coords()
    edge,wipes=wiped_edge(s,co,right)
    caught=damp(s,co,m['wipe'],132,18 if right else -32,(.53,.49) if right else (.48,.44))
    # Cleaning film sits only on the outer face. Keep the bonded side
    # smooth and the middle of both covers very nearly clean.
    finger=edge_film(s,co,m['prints'],right)
    clean=s.add(s.mult(wipes,.846),s.mult(caught,s.aff(edge,1.06,.109)))
    oily=s.add(clean,s.mult(finger,.583 if right else .971))
    haze=s.op('MINIMUM',oily,.682)
    rough=s.add(s.aff(haze,.166,.091 if right else .093),s.mult(edge,.008))
    glass=s.nd('BsdfGlass')
    glass.location=(40,420)
    glass.inputs['IOR'].default_value=1.509
    s.set(glass.inputs['Roughness'],rough)
    s.set(glass.inputs['Color'],s.scale(tint,s.aff(haze,-.19,1)))
    path=s.nd('LightPath')
    path.location=(40,875)
    shadow=s.nd('BsdfTransparent')
    shadow.inputs[0].default_value=(.89,.95,.81,1) if right else (.95,.95,.94,1)
    shadow.location=(260,0)
    mix=s.nd('MixShader')
    mix.location=(660,480)
    s.nt.nodes['Material Output'].location=(980,480)
    s.set(mix.inputs[0],path.outputs['Is Shadow Ray'])
    s.set(mix.inputs[2],shadow.outputs[0])
    scatter=s.nd('BsdfDiffuse')
    scatter.inputs['Color'].default_value=(.382,.43,.443,1)
    scatter.inputs['Roughness'].default_value=.5
    scatter.location=(50,205)
    motes=s.nd('MixShader')
    motes.location=(390,480)
    s.set(motes.inputs[0],s.mult(haze,.537 if right else .404))
    if right:
        edge_coat(s,co,glass,motes,rough)
    else:
        s.set(motes.inputs[1],glass.outputs[0])
    s.set(motes.inputs[2],scatter.outputs[0])
    s.set(mix.inputs[1],motes.outputs[0])
    s.nt.links.new(mix.outputs[0],s.nt.nodes['Material Output'].inputs[0])
    s.nt.nodes.remove(s.bsdf)
    rear,top=(7.59,9.63) if right else (8.975,9.777)
    # A very shallow rolled margin, ground into the front for the seat.
    # The active area stays optically flat. The last few millimetres
    # turn the real reflections of the ceiling and departing glove.
    drop=.168 if right else .117
    shape=[(72.12,107.024,1.052,rear),(72.41,107.301,1.246,rear+.125),
           (72.51,107.404,1.32,rear+.202),(72.51,107.404,1.32,top-.491),
           (72.434,107.328,1.292,top-.415),(72.046,106.94,1.10,top-drop-.099),
           (71.841,106.735,1.022,top-drop-.056),(71.526,106.42,.844,top-drop-.019)]
    shape.extend((71.12-6.42*(1-f),106.014-9.8*(1-f),.646+.234*f,top-drop*f*f)
                 for f in (1,.87,.70,.53,.32,.12,0))
    o=profile(k,p,'Laminated filter' if right else 'Clear plate',x,BANK_Z,shape,clear,n=9,solid=True)
    o.data.materials.append(ground_back(k,tint,right))
    for poly in o.data.polygons:
        if poly.index<120 or poly.index==len(o.data.polygons)-2:
            poly.material_index=1
    # Use the finished profile to place deposits on the surface.
    from mathutils.bvhtree import BVHTree
    m['plate surface',right]=BVHTree.FromPolygons(
        [v.co for v in o.data.vertices],[list(f.vertices) for f in o.data.polygons])


def glass_depth(m,x,z):
    right=x>0
    u=x-(FILTER_X if right else ANN_X)
    hit=m['plate surface',right].ray_cast(xyz(u,z-BANK_Z,16),(0,1,0))[0]
    return -hit.y/MM if hit is not None else (9.63 if right else 9.777)

def optics(k,p,m):
    change(m['Filter'],'4D4236',.455,.025)
    principal(m['Filter'])['Specular IOR Level'].default_value=.18
    backglass(k,p,m)
    cover(k,p,m,True)
    cover(k,p,m,False)

def bezels(k,p,m):
    satin=k.mat('Retainers','B5B5AF',.18,.438,noise=1300,bump=.000024)
    seal=k.mat('Neoprene','252821',0,.58,noise=2200,bump=.000034)
    for i,x in enumerate((ANN_X,FILTER_X)):
        rim(k,p,'Panel seal',x,BANK_Z,80.5,114.93,4.27,4.34,5.18,2.25,.26,seal)
        rim(k,p,'Retainer',x,BANK_Z,BEZEL_W,BEZEL_H,4.43,5.04,10.85 if i else 10.42,2.95,.691,satin)
        gasket(k,p,x,i,seal)
    lacquer(satin,m,0)
    m['shadow']=seal
    m['bezel']=satin

def punched(k,p,name,x,z,outline,holes,bottom,top,mat):
    """A single casting, with through holes and rolled lips. Entries use
    (x,z,w,h,r, fillet, steps). Edges of neighbouring apertures must clear.
    No booleans or overlapping bars in the grid.
    """
    from mathutils.geometry import delaunay_2d_cdt
    from mathutils import Vector
    vs=[]; fs=[]; bs=[]; ts=[]; loss=[]; oil=[]
    rng=Random(SEED+116)
    # Witnesses of the driver at the four bores in the close cut.
    # Angular centre, half-width in radians and depth of paint loss.
    chips={(-1,89):((-.87,.13,1.13),(-1.12,.05,.912)),
           (1,89):((-1.68,.124,1.04),),
           (-1,37):((.531,.136,1.045),(.811,.062,.94),(2.296,.162,.711)),
           (1,37):((-2.254,.163,1.084),(-2.504,.069,.964),(.804,.126,.817)),
           (1,-22):((.492,.21,1.01),),(-1,-89):((2.33,.19,1.13),)}
    for j,(u,v,w,h,r,b,n) in enumerate([outline]+holes):
        sign=1 if j else -1
        offset=len(vs)
        screw=j>0 and name=='Perimeter'
        strikes=chips.get((1 if u>0 else -1,round(v)),()) if screw else ()
        if strikes:n=35
        count=4*(n+1)
        rings=[(0,bottom),(0,top-b)]
        rings.extend((sign*b*(1-cos(t)),top-b*(1-sin(t))) for t in (.37,.78,1.20,pi*.5))
        if j:
            extra=(.964 if r>4 else .344) if screw else .529 if name=='Switch sockets' else .319
            if screw:rings.append((b+.26*extra,top))
            rings.append((b+extra,top))
        for m,(delta,d) in enumerate(rings):
            start=len(vs)
            if screw:
                points=[((w*.5+delta)*cos(u0*tau/count),(h*.5+delta)*sin(u0*tau/count))
                        for u0 in range(count)]
            else:
                points=rr(w+delta*2,h+delta*2,r+delta,n)
            for a,c in points:
                compress=0
                if strikes:
                    angle=atan2(c,a)
                    for pressure,width,strength in strikes:
                        compress+=strength*exp(-((angle-pressure)/width)**2)
                edge=(0,.55,.769,.966,1,.842,.524,0)[m] if j and m<len(rings)-1 else 0.
                chipped=edge*(compress*rng.uniform(.681,1.23)+rng.uniform(.051,.174))
                loss.append(chipped)
                oil.append((1,1,.85,.622,.39,.29,.154,0)[m] if edge else 0)
                vs.append(xyz(u+a,v+c,d-.053*chipped))
            if m:
                for i in range(count):
                    a=start+i;c=start+(i+1)%count
                    edge=(a-count,c-count,c,a)
                    fs.append(edge[::-1] if j else edge)
        bs.append(range(offset,offset+count))
        ts.append(range(start,start+count))
    smooth_count=len(fs)
    for loops,orient in ((bs,-1),(ts,1)):
        coords=[]; faces=[]; flat=[]
        for indices in loops:
            faces.append(list(range(len(coords),len(coords)+len(indices))))
            flat.extend(indices)
            coords.extend(Vector((vs[t][0]/MM,vs[t][2]/MM)) for t in indices)
        _,_,tri,source,_,who=delaunay_2d_cdt(coords,[],faces,1,.00001)
        indices=[flat[s[0]] for s in source]
        fs.extend(tuple(indices[a] for a in t[::orient]) for t,s in zip(tri,who) if s==[0])
    o=k.mesh(name,vs,fs,mat,p)
    o.location=xyz(x,z,0)
    o.data.polygons.foreach_set('use_smooth',[True]*smooth_count+[False]*(len(fs)-smooth_count))
    patina(o.data,loss,oil)
    return o

# Materials. Keep a straight connection to the seed's keyed Strength sockets.
class Surface:
    def __init__(self,m):
        self.m=m
        self.nt=m.node_tree
        self.bsdf=self.nt.nodes.get('Principled BSDF')
        self.i=0
        if self.bsdf:
            self.bsdf.location=(580,185)
            self.nt.nodes.get('Material Output').location=(900,185)
    def nd(self,kind,label=''):
        n=self.nt.nodes.new('ShaderNode'+kind)
        n.location=(-2060+205*(self.i%11),500-325*(self.i//11))
        self.i+=1
        if label:n.label=label
        return n
    def set(self,slot,v):
        if isinstance(v,bpy.types.NodeSocket): self.nt.links.new(v,slot)
        else: slot.default_value=v
    def out(self,s,v):
        self.set(self.bsdf.inputs[s],v)
    def op(self,kind,*args):
        n=self.nd('Math')
        n.operation=kind
        for s,v in zip(n.inputs,args):self.set(s,v)
        return n.outputs[0]
    def mult(self,a,b):return self.op('MULTIPLY',a,b)
    def add(self,a,b):return self.op('ADD',a,b)
    def aff(self,a,g,b):return self.op('MULTIPLY_ADD',a,g,b)
    def power(self,a,n):return self.op('POWER',self.op('ABSOLUTE',a),n)
    def smooth(self,a,lo,hi,v=0,w=1):
        n=self.nd('MapRange')
        n.interpolation_type='SMOOTHSTEP'
        self.set(n.inputs[0],a)
        for i,u in enumerate((lo,hi,v,w),1):self.set(n.inputs[i],u)
        return n.outputs[0]
    def coords(self,kind='Object'):
        return self.nd('TexCoord').outputs[kind]
    def xz(self,co):
        n=self.nd('SeparateXYZ'); self.set(n.inputs[0],co)
        return n.outputs[0],n.outputs[2]
    def noise(self,co,scale,detail=2.0,rough=.57,label=''):
        a=self.nd('TexNoise',label)
        for k,v in (('Vector',co),('Scale',scale),('Detail',detail),('Roughness',rough)):
            self.set(a.inputs[k],v)
        return a.outputs['Fac']
    def scale(self,color,f):
        n=self.nd('VectorMath');n.operation='SCALE'
        self.set(n.inputs[0],color[:3] if type(color) in (list,tuple) else color)
        self.set(n.inputs['Scale'],f)
        return n.outputs[0]
    def tint(self,a,b):
        n=self.nd('VectorMath')
        n.operation='MULTIPLY'
        for socket,c in zip(n.inputs,(a,b)):
            self.set(socket,c[:3] if type(c) in (list,tuple) else c)
        return n.outputs[0]
    def mix(self,color_a,color_b,fac):
        n=self.nd('MixRGB')
        self.set(n.inputs[0],fac); self.set(n.inputs[1],color_a); self.set(n.inputs[2],color_b)
        return n.outputs[0]
    def bump(self,fac,d,strength=.4):
        n=self.nd('Bump')
        n.inputs['Strength'].default_value=strength
        n.inputs['Distance'].default_value=d*MM
        self.set(n.inputs['Height'],fac)
        self.out('Normal',n.outputs[0])
    def shifted(self,co):
        rand=self.nd('ObjectInfo').outputs['Random']
        move=self.nd('VectorMath');move.operation='ADD'
        self.set(move.inputs[0],co)
        self.set(move.inputs[1],self.scale((.0723,.0131,.0693),rand))
        return move.outputs[0]
    def vary(self,amount=.12):
        return self.aff(self.nd('ObjectInfo').outputs['Random'],2*amount,1-amount)

def milk(m,alarm=False):
    """Ground opal face in an individual lamphouse. The back of the opal
    sees two blind wells, with a little warm return through the web between
    them. Only the PROG part has power. Never modulate its keyed strength.
    """
    s=Surface(m)
    co=s.coords()
    x,z=s.xz(co)
    x=s.mult(x,1000); z=s.mult(z,1000)
    spot=s.shifted(co)
    grit=s.noise(spot,3177,2.2,.54,'Etched face')
    resin=s.noise(spot,413,3,.67,'Opal suspension')
    flow=s.noise(spot,135,2.6,.54,'Pigment carried in the resin')
    x0=s.op('ABSOLUTE',x)
    z0=s.op('ABSOLUTE',z)
    # Wall of the lamp box seen through the diffuser. Coordinates in mm.
    hx=s.smooth(s.add(x0,s.aff(flow,.68,-.34)),13.95,16.65,1,0)
    hz=s.smooth(s.add(z0,s.aff(resin,.51,-.255)),4.03,6.68,1,0)
    through=s.mult(hx,hz)
    shade=s.aff(through,.405,.595)
    # Resin thickness and socket alignment vary across the bank. The
    # opal over the two spare positions also catches a little return.
    house=s.nd('ObjectInfo','Lamphouse batch')
    depth=house.outputs['Alpha']
    dx=s.aff(house.outputs['Random'],1.28,-.64)
    dz=s.aff(depth,-.94,.47)
    def well(a,b):
        u=s.aff(x,.132,-a*.132)
        v=s.aff(z,.166,-b*.166)
        if not alarm:
            u=s.add(u,s.mult(dx,.132))
            v=s.add(v,s.mult(dz,.166 if a>0 else -.166))
        return s.add(s.power(u,2),s.power(v,2))
    west=well(-8.57,.71)
    east=well(7.19,-.44)
    rad=s.op('MINIMUM',west,east)
    scatter=s.aff(flow,.573,-.2865)
    rad=s.add(s.mult(rad,s.aff(depth,-.49,1.245)),scatter)
    return_light=s.smooth(rad,.1,1.12,1,0)
    bank=s.smooth(rad,.64,1.22,1,0)
    base=s.add(s.mult(flow,.319),s.mult(resin,.31))
    value=s.mult(s.aff(base,.68,.786),s.aff(grit,.34,.83))
    tint=house.outputs['Color']
    if alarm:
        # Overlapping lamp contributions with a hot core just to the left
        # of the stencil. The screen still glows under the pigment.
        hotspot=s.add(s.power(s.aff(x,.085,.24),2),s.power(s.aff(z,.168,-.17),2))
        spill=s.add(s.smooth(west,0,1.54,.27,0),s.smooth(east,0,1.43,.24,0))
        beam=s.add(s.smooth(hotspot,0,1.71,.90,.629),spill)
        fall=s.aff(through,.443,.557)
        watts=s.mult(s.mult(s.aff(value,.62,.38),fall),beam)
        s.out('Emission Color',s.scale(PROG_TINT,s.mult(watts,.695)))
    # A cool ring around each cup and a warm centre in the return from
    # the cabinet. This effect remains visible on passive blank windows.
    return_gain=s.aff(depth,-.159,.329)
    path=s.add(s.aff(bank,-.065,.906),s.mult(return_light,return_gain))
    # Cure tint is strongest in the corners against the mask. Preserve
    # an otherwise cool opal on the unlit white lenses.
    edge=s.mult(s.aff(through,-1,1),s.smooth(flow,.355,.657))
    tint=s.tint(tint,s.mix((1,1,1,1),(1.056,.875,.656,1),edge))
    s.out('Base Color',s.scale(tint,s.mult(s.mult(shade,value),path)))
    s.out('Roughness',s.aff(resin,.32,.179))
    s.out('Coat Weight',s.aff(grit,.185,.093))
    s.out('Coat Roughness',.23)
    s.bump(grit,.022,.55)


# In assembly order. Three warmer lenses in older resin batches.
OPAL=(('9DA2A2','949A9A','9C9B8E','A6ABAB','8A9292','A9ABA4','989E9E'),
      ('9F977F','91846B','938D78','8F8B79','9F967E','9B9889','8D8976'))

def light_pipe(k,p,o,lining):
    """Keep the actual numbered tile, including the animated material.
    Cast it with a shoulder behind the mask, a small chamfer and a narrow
    exposed wall. The bezel takes a thin folded return in each cutout.
    """
    x,z=o.location.x/MM,o.location.z/MM
    i,j=int(x>ANN_X),round((80.6-z)/15.2)
    # Alpha carries the density of the suspension, never transparency.
    depth=((.34,.58,.376,.82,.513,.238,.89),(.588,.32,.436,.61,.762,.421,.343))
    o.color=(*shared._rgba(OPAL[i][j])[:3],depth[i][j])
    u=Random(SEED+61+i*7+j)
    top=8.40
    dz=u.uniform(-.045,.045)
    dx=u.uniform(-.057,.057)
    # Positions are relative to the same physical window as the legend.
    sections=[(33.07,13.12,.84,5.10),(33.07,13.12,.84,6.04),
              (32.52,12.60,.79,6.36),(32.52,12.60,.79,top-.36),
              (32.47,12.55,.77,top-.23),(32.31,12.39,.71,top-.111),
              (32.08,12.16,.63,top-.036),(31.78,11.86,.58,top-.004),
              (31.33,11.41,.48,top)]
    draw=Random(SEED+228+i*7+j)
    dr=draw.uniform(-.043,.052)
    slope=draw.uniform(.89,1.132)
    sections=[(w,h,r+dr,d if d<7 else top-(top-d)*slope) for w,h,r,d in sections]
    mould=profile(k,p,'Opal casting',x,z,sections,o.active_material,n=8,solid=True)
    o.modifiers.clear()
    o.data=mould.data
    o.location=xyz(x+dx,z+dz,0)
    o.rotation_euler.y=u.uniform(-.0016,.0016)
    bpy.data.objects.remove(mould,do_unlink=True)
    # A little bare aluminium in the throat of the aperture, visible
    # in near-normal incidence as the thin line carrying the lens.
    waist=8.737+u.uniform(-.041,.026)
    section=[(32.96,13.0,.68,6.17),(32.96,13.0,.68,waist-.102),
             (32.87,12.91,.647,waist-.028),(32.80,12.84,.612,waist),
             (32.754,12.794,.599,waist-.015),(32.688,12.728,.568,waist-.055),
             (32.666,12.706,.56,waist-.133),(32.666,12.706,.56,6.29)]
    profile(k,p,'Mask return',x,z,section,lining,n=6,seal=True)


def tile_bank(k,p,src,m):
    for name,col in (('White tile','838887'),('Yellow tile','807C69'),('PROG','807C69')):
        milk(change(m[name],col,.38,0),name=='PROG')
    ink=change(m['Type'],'14170F',.49,.01)
    principal(ink)['Specular IOR Level'].default_value=.19
    caution=m['PROG']
    principal(caution)['Emission Color'].default_value=PROG_TINT
    for fc in caution.node_tree.animation_data.action.fcurves:
        for pt in fc.keyframe_points:
            pt.co.y*=PROG_SCALE
            pt.interpolation='CONSTANT'
    bank=bpy.data.objects[STAMP+'Annunciators']
    bank.scale=(.973,.91,.97)
    bank.location.y=-.00411
    grid=k.mat('Milk divider','92968E',.04,.44,noise=1820,bump=.000018)
    lacquer(grid,m,3)
    lining=k.mat('Aperture wall','767365',.47,.341,noise=2077,bump=.000019)
    holes=[]
    for o in src:
        if o.get('tile') is None:continue
        holes.append((o.location.x/MM-ANN_X,o.location.z/MM-BANK_Z,32.84,12.88,.61,.195,6))
        light_pipe(k,p,o,lining)
    assert len(holes)==TILE_COUNT
    punched(k,p,'Annunciator matrix',ANN_X,BANK_Z,(0,0,74.3,109.3,2.12,.28,7),
            holes,6.05,8.825,grid)

# The segmented wafer, under the filter --------------------------------------
def segment_ring(h,t,shrink):
    """A plan-view contour of a single pressed EL phosphor pad.
    Keep the shared six-sided aperture. Round the points and the joins.
    """
    from mathutils import Vector
    d=shrink
    a,b=h-d*sqrt(2),t-d
    poly=[Vector(v) for v in ((-a,0),(-a+b,-b),(a-b,-b),(a,0),(a-b,b),(-a+b,b))]
    for j,q in enumerate(poly):
        before=q-poly[j-1]; after=poly[(j+1)%6]-q
        amount=min(.38*min(before.length,after.length),(.334 if j%3==0 else .19)-d*.25)
        A=q-amount*before.normalized()
        B=q+amount*after.normalized()
        for f in (0,.24,.5,.76,1):
            yield A*(1-f)**2+q*(2*f*(1-f))+B*f*f

def electrodes(k,p,src,m):
    """Do the die-cutting *on* each keyed segment. The latent electrode
    remains when the energized pad is switched off. Never key a second set.
    """
    from mathutils import Vector
    dark=k.mat('Unpowered pad','665543',.06,.46)
    principal(dark)['Specular IOR Level'].default_value=.16
    sign=k.mat('Unpowered polarity','655648',.055,.464)
    principal(sign)['Specular IOR Level'].default_value=.16
    blanks=[([],[]),([],[])]
    rng=Random(SEED+28)
    # Differences between phosphor lots, not a change in drive voltage.
    # Slightly softer light from the two lower rows of the stack.
    efficiency={'R1':1.05,'R2':.841,'R3':.805,'P':.896,'V':.902,'N':.918}
    screen=Random(SEED+39)
    for o in src:
        if 'cell' not in o:continue
        cell=o['cell']
        vs,fs=[],[]
        q=[Vector((v.co.x/MM,v.co.z/MM)) for v in o.data.vertices]
        U=(q[3]-q[0])*.5
        h=U.length
        U.normalize()
        V=Vector((-U.y,U.x))
        C=(q[0]+q[3])*.5
        t=V.dot(q[5]-q[1])*.5
        # Compensation in the screen mesh, tens of microns. Stationary.
        h+=rng.uniform(-.039,.031)
        t+=rng.uniform(-.033,.026)
        dc=efficiency[cell[:-2]]*screen.uniform(.908,1.095)
        if cell in ('P1c','R22d','R34f'):dc*=.861
        def contour(offset,depth):
            for u,v in segment_ring(h,t,offset):
                x,z=C+U*u+V*v
                yield xyz(x,z,depth)
        plus=(cell[0]=='R' and cell[-2]=='0')
        mv,mf=blanks[int(plus)]
        start=len(mv)
        # A bonded inactive print against the 7 mm backing. A wider
        # separation casts a stray hook-shaped shadow in an empty sign.
        mv.extend(contour(-.065,7.023 if cell[-1]=='h' else 7.014))
        mf.append(tuple(range(start,len(mv))))
        # A fine feather *within* each stroke. The outer toe of the
        # print falls on the wafer, leaving clear dark gaps at the mitres.
        data=o.data
        weight=[]
        pad=((-0.103,.012),(-.014,.088),(.060,.394),
             (.162,.786),(.302,1.005),(.488,1.122))
        d=7.38 if cell[-1]!='h' else 7.39
        for j,(offset,value) in enumerate(pad):
            start=len(vs)
            vs.extend(contour(offset,d+min(0.,(offset-.185)*.155)))
            count=len(vs)-start
            weight.extend([value*dc*screen.uniform(.967,1.033) for _ in range(count)])
            if j:
                for i in range(count):
                    a=start+i; b=start+(i+1)%count
                    fs.append((a-count,b-count,b,a))
        fs.append(tuple(range(start,len(vs))))
        data.clear_geometry()
        data.from_pydata(vs,[],fs)
        data.update()
        att=data.attributes.new(name='EL_Density',type='FLOAT',domain='POINT')
        att.data.foreach_set('value',weight)
    for (vs,fs),mat in zip(blanks,(dark,sign)):
        # Unlit powder under the same bond as the substrate. The edges
        # under the mask should fall away with it, even when rows clear.
        s=Surface(mat)
        x,z=s.xz(s.coords())
        dist=s.add(s.power(s.aff(x,27.58,-.0403*27.58),7),s.power(s.aff(z,18.54,-.0351*18.54),8))
        fade=s.smooth(dist,.096,1.17,1,.576)
        s.out('Base Color',s.scale(mat.diffuse_color[:],fade))
        k.mesh('Electrode',vs,fs,mat,p)

def divider_ink(k,p,src,m):
    """Screen the legends and dividers onto the wafer. The edges lose
    density in a band about two pixels wide at the S5 magnification.
    """
    rng=Random(SEED+5)
    for o in src:
        is_rule=o.name.startswith(STAMP+'Rule')
        if not is_rule and not o.name.startswith(STAMP+'Filter frame'):continue
        if is_rule:
            w,h,r=66.46,.761,.275
            contours=[(0,.043),(.075,.47),(.147,.898),(.29,1.07)]
            shade=(.907 if o.location.z<.015 else 1.02)
        else:
            w,h,r=22.93,6.88,.41
            contours=[(0,.041),(.119,.344),(.261,.698),(.473,.879),(.942,1.001)]
            shade=(1.02 if o.location.x<.035 else .96)
        # Depth and location are those of the shared part. Rebuild its face.
        vs=[];fs=[];weights=[]
        for j,(b,value) in enumerate(contours):
            pts=rr(w-2*b,h-2*b,max(.094,r-b*.72),6)
            ring=[]
            for (x,z),(u,v) in zip(pts,pts[1:]+pts[:1]):
                ring.append((x,z))
                if abs(x-u)>5:
                    for a in range(1,32):
                        ring.append((x+(u-x)*(a/32),z+rng.uniform(-.019,.019)))
            off=len(vs)
            n=len(ring)
            vs.extend(xyz(x,z,.081 if is_rule else .106) for x,z in ring)
            weights.extend(shade*value*rng.uniform(.939,1.06) for i in range(n))
            if j:
                for i in range(n):
                    a=off+i;c=off+(i+1)%n
                    fs.append((a-n,c-n,c,a))
        fs.append(tuple(range(off,off+n)))
        o.data=k._geo('EL strip',vs,fs,m['Divider'],False)
        o.modifiers.clear()
        att=o.data.attributes.new(name='EL_Density',type='FLOAT',domain='POINT')
        att.data.foreach_set('value',weights)

def backglass(k,p,m):
    """Blackened edges and slightly uneven backing of the EL sandwich."""
    mat=m['Filter']
    s=Surface(mat)
    co=s.coords()
    x,z=s.xz(co)
    dist=s.add(s.power(s.mult(x,27.58),7),s.power(s.mult(z,18.54),8))
    ink=s.noise(co,2146,2,.57,'Pigment')
    age=s.noise(co,94,3.8,.64,'Bond')
    fade=s.smooth(dist,.069,1.16,1,.526)
    stain=s.aff(s.add(s.mult(age,.66),s.mult(ink,.34)),.568,.71)
    tone=s.mix(shared._rgba('4E4032'),shared._rgba('71553C'),s.smooth(z,-.05,.04,.652,.061))
    s.out('Base Color',s.scale(tone,s.mult(fade,stain)))
    s.out('Roughness',s.aff(age,.151,.374))

def phosphor(m,layer,gain):
    s=Surface(m); co=s.coords()
    co=s.shifted(co)
    dust=s.noise(co,2882,1.4,.62,'Phosphor grains')
    ink=s.noise(co,541,2.6,.60,'Screen ink')
    # Powder in the binder, a local thin spot, and the falloff of the
    # individual screen. Speckle stays registered to the fixed wafer.
    sediment=s.noise(co,189,2.5,.69,'Slurry')
    power=s.mult(s.aff(dust,1.08,.46),s.aff(ink,.456,.772))
    power=s.mult(power,s.smooth(sediment,.23,.71,.832,1.149))
    power=s.mult(power,s.smooth(dust,.175,.418,.744,1.019))
    if layer:
        a=s.nd('Attribute','Pad feather')
        a.attribute_name='EL_Density'
        density=a.outputs['Fac']
        power=s.mult(power,density)
        s.out('Base Color',s.mix(shared._rgba('534639'),shared._rgba('56864A'),density))
    r,g,b,_=shared._rgba(shared.PHOSPHOR)
    tint=(r*.812,g,b*.801,1)
    s.out('Emission Color',s.scale(tint,s.mult(power,gain)))

def glass_marks(k,p,m):
    # Tiny inactive tie points on the periphery. They lie outside every
    # numeral and rule, as seen on the physical filter, never decimal points.
    cement=k.mat('Frit','938E70',.27,.395)
    for x,z in [(40.3,87.4),(40.3,65.6),(40.3,42.06)]+[
             (FILTER_X+s*34.47,z) for s in (-1,1) for z in (39.0,20.38,1.76,-13.86)]:
        k.cyl('Frit',xyz(x,z,7.046),.000438,.000042,cement,p,(pi/2,0,0),n=20)
    # Narrow blind areas where the edges of the filter return into the bead.
    for sx in (-1,1):
        for sz in (-1,1):
            coords=[(35.82,53.82),(33.11,53.82),(35.82,51.12)]
            v=[xyz(FILTER_X+a*sx,BANK_Z+b*sz,d) for d in (6.8,7.53) for a,b in coords]
            f=[(2,1,0),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]
            if sx*sz<0:f=[u[::-1] for u in f]
            k.mesh('Corner baffle',v,f,m['Shadow'],p,bevel=.000063)

def electronics(k,p,src,m):
    principal(m['Digits'])['Emission Strength'].default_value=LIME
    principal(m['Divider'])['Emission Strength'].default_value=LINE
    principal(m['EL'])['Emission Strength'].default_value=LEGENDS
    for o in src:
        if o.type=='FONT' and o.data.body=='COMP\nACTY':
            activity=m['Digits'].copy()
            activity.name=STAMP+'Activity'
            o.active_material=activity
            s=principal(activity)['Emission Strength']
            for f,w in ACTIVITY:
                s.default_value=w
                s.keyframe_insert('default_value',frame=f)
    m['dense']=k.mat('Caution ink','34362D',.03,.53)
    principal(m['dense'])['Specular IOR Level'].default_value=.12
    m['ink']=k.mat('Fired ink','333630',.03,.53)
    principal(m['ink'])['Specular IOR Level'].default_value=.23
    electrodes(k,p,src,m)
    divider_ink(k,p,src,m)
    phosphor(m['Digits'],True,.851)
    phosphor(m['Divider'],True,.497)
    phosphor(activity,False,.608)
    glass_marks(k,p,m)
    printing(k,p,src,m)

def screened_ink(m,muted_tint,hero=False):
    """Light burnishing and varying coverage of black enamel deposited
    against opal resin. Keep the caution legend opaque at every frame.
    """
    s=Surface(m)
    co=s.shifted(s.coords())
    grain=s.noise(co,4450,2.12,.57,'Carbon pigment')
    paste=s.noise(co,742,2.36,.641,'Density of the ink')
    thin=s.smooth(s.add(s.mult(grain,.549),s.mult(paste,.451)),.493,.728)
    shade=s.mix(m.diffuse_color[:],shared._rgba(muted_tint),s.mult(thin,.984 if hero else .694))
    s.out('Base Color',s.scale(shade,s.vary(.09 if hero else .18)))
    s.out('Roughness',s.aff(grain,.343,.28))
    s.bump(grain,.008,.49)

def printing(k,p,src,m):
    """Exchange the seed's placeholder text curves for die-cut artwork."""
    screened_ink(m['dense'],'706548',True)
    screened_ink(m['ink'],'74746E')
    screened_ink(m['Type'],'394737')
    rng=Random(SEED+1)
    remove=[]
    for o in src:
        if o.type!='FONT': continue
        body=o.data.body
        x,z=o.location.x/MM,o.location.z/MM
        if x<0:
            alarm=body=='PROG'
            if len(body)>8: body=body.replace(' ','\n')
            # Condensed black ink. A cut over each milk diffuser.
            pigment=m['dense'] if alarm else m['ink']
            pos=xyz(x+rng.uniform(-.402,.39),z+rng.uniform(-.326,.292),8.437)
            h=4.14 if alarm else (3.70 if '\n' in body else 3.75)
            piece=print_part(k,p,'Legend',body,pos,pigment,h,weight=2.07 if alarm else rng.uniform(1.83,2.05),
                             stretch=.96 if alarm else .89,space=2.19,leading=1.23,depth=.044)
            piece.rotation_euler.y=rng.uniform(-.012,.012)
        elif body=='COMP\nACTY':
            print_part(k,p,'Activity',body,xyz(x,z,7.36),o.active_material,4.15,
                       space=2.13,weight=1.59,stretch=1.04,leading=1.36)
        else:
            print_part(k,p,'Mask',body,xyz(x,z,7.285),m['Type'],4.11,stretch=1.075,
                       weight=1.83,space=2.21)
        remove.append(o)
    for o in remove: bpy.data.objects.remove(o,do_unlink=True)

# Keyboard ------------------------------------------------------------------
def key_surfaces(k,m):
    change(m['EL'],'B3B2A1',.39,.03)
    s=Surface(m['EL'])
    age=s.nd('ObjectInfo').outputs['Alpha']
    co=s.shifted(s.coords())
    enamel=s.noise(co,2428,2.7,.64,'Filled legend')
    scuff=s.noise(co,388,2.7,.57,'Rub-through')
    ground=s.smooth(s.add(s.mult(scuff,.51),s.mult(enamel,.49)),.434,.703)
    faint=s.mult(age,s.aff(ground,.444,.054))
    watts=s.mult(s.aff(enamel,.828,.586),s.aff(scuff,.639,.714))
    s.out('Emission Color',s.scale(shared._rgba('D9E1D4'),
            s.mult(s.vary(.136),s.mult(watts,s.aff(faint,-1,1)))))
    s.out('Base Color',s.mix(shared._rgba('DAD8C5'),shared._rgba('716C60'),faint))
    s.bump(enamel,.034,.54)
    for active in (True,False):
        mat=m['Bakelite']
        if active:
            mat=mat.copy()
            mat.name=STAMP+'Worn phenolic'
            m['worn']=mat
        change(mat,'3D3E3E',.47,.033)
        s=Surface(mat)
        co=s.coords()
        info=s.nd('ObjectInfo','Compound and handling')
        age=info.outputs['Alpha']
        spot=s.shifted(co)
        smears=damp(s,spot,m['wipe'],93,-55)
        fleck=s.noise(spot,2125,2.1,.62,'Pressing grain')
        haze=s.noise(spot,546,3,.593,'High spots')
        wear=s.noise(spot,136,2.7,.47,'Repeated use')
        x,z=s.xz(co)
        x=s.mult(x,100);z=s.mult(z,107)
        # A flattened, off-centre oval darkened at the very heart of the
        # stroke. Each cap has a different contact history. A second,
        # narrower pressure band runs around the shoulder of its mould.
        off=s.aff(info.outputs['Random'],.35,-.175)
        u=s.add(x,off)
        v=s.add(s.add(z,s.mult(u,.15)),s.mult(off,-.51))
        dist=s.add(s.power(u,2),s.mult(s.power(v,2),1.375))
        perimeter=s.op('MAXIMUM',s.op('ABSOLUTE',x),s.op('ABSOLUTE',z))
        disco=s.add(dist,s.add(s.aff(wear,.773,-.3865),s.aff(haze,.225,-.1125)))
        oval=s.smooth(disco,-.05,.632,1,0)
        rub=s.mult(s.smooth(disco,-.035,.22),s.smooth(disco,.205,.498,1,0))
        shoulder=s.smooth(perimeter,.825,.957)
        polish=s.mult(s.add(s.mult(oval,.924),s.mult(shoulder,.766)),s.aff(wear,.71,.645))
        polish=s.mult(polish,s.aff(age,.721,.28))
        tint=s.aff(s.add(fleck,haze),.576,.445)
        abrasion=s.mult(s.add(s.mult(rub,.115),s.mult(oval,.382)),s.aff(age,.555,.153))
        resin=s.mix(info.outputs['Color'],shared._rgba('707170'),abrasion)
        ell=s.smooth(s.add(haze,s.mult(fleck,.27)),.668,.902)
        marks=s.mult(s.mult(shoulder,ell),s.aff(age,.237,.011))
        resin=s.mix(resin,shared._rgba('928979'),marks)
        bloom=s.mix(resin,shared._rgba('726C5F'),s.mult(smears,.315 if active else .168))
        s.out('Base Color',s.scale(bloom,tint))
        rough=s.add(s.aff(haze,.319,.367),s.aff(smears,.44,-.021))
        s.out('Roughness',s.op('MAXIMUM',.155,s.add(rough,s.mult(polish,-.349))))
        s.out('Specular IOR Level',.466)
        s.out('Coat Weight',s.mult(polish,.671 if active else .307))
        s.out('Coat Roughness',s.aff(haze,.211,.098 if active else .157))
        s.bump(s.add(fleck,s.mult(smears,.71)),.061,.71)
    m['kerf']=k.mat('Legend wall','474842',.03,.41,noise=1861,bump=.000011)


def switch_fines(k,p,m):
    """The two narrow landings where cable ties and the check card brush
    the keyboard. A little debris stays caught against the dust boots.
    """
    rng=Random(SEED+89)
    felt=k.mat('Felt fibres','AAA188',.042,.615,noise=1788,bump=.000017)
    dark=k.mat('Moulding dust','373834',.09,.581)
    for x,z,length,slant in ((-61.32,-34.75,4.224,.258),(39.41,-67.17,3.53,-.123)):
        pts=[]
        for j in range(29):
            u=j/28
            pts.append((x+u*length,z+.201*sin(5.36*u)+slant*u+.033*sin(13.46*u),
                        7.468+.009*sin(pi*u),.047*(.021+sin(pi*u)**.42)*rng.uniform(.77,1.2)))
        spline_stamp(k,p,'Deck lint',pts,felt)
    vs=[];fs=[];idx=[]
    for x,z,number in ((-58.98,-34.91,4),(38.6,-67,5),(-22.81,-45.48,4),
                       (-68.48,-77.48,3),(66.41,-34.33,3),(27.78,-23.93,3)):
        for q in range(number):
            xx=x+rng.gauss(0,2.11)
            zz=z+rng.gauss(0,.161)
            r=rng.uniform(.054,.18)
            j0=len(vs)
            vs.append(xyz(xx,zz,7.47+.49*r))
            for i in range(5):
                a=tau*i/5
                v=r*rng.uniform(.61,1.2)
                vs.append(xyz(xx+v*cos(a),zz+.756*v*sin(a),7.442))
            for i in range(5):
                fs.append((j0,j0+1+i,j0+1+(i+1)%5))
                idx.append(1 if q%3 else 0)
    o=k.mesh('Switch dust',vs,fs,felt,p,smooth=True)
    o.data.materials.append(dark)
    o.data.polygons.foreach_set('material_index',idx)


def keycap(k,o,m,t):
    """Roll a shoulder into the cap, then mill the legend into the *same*
    moving mesh. The bearing surface stays at the shared contact height.
    """
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    face=abs(base.KEY_FACE)/MM-6.65
    one=len(t)==1
    batch=Random('1969-DSKY-'+t)
    press=t in PRESSED
    weight=1.111 if one else 1.32
    weight+=batch.uniform(-.052,.064)
    stamp=print_part(k,o,'Master',t,(0,0,0),m['EL'],6.72 if one else 3.395,
                   stretch=1.064 if one else 1.072,weight=weight,
                   space=1.75,leading=1.27,rounding=True)
    # Mould release, seam around skirt, rolled front. All measured from
    # the original moving pivot. Uneven gloss where the rubber has passed.
    skirt=((19.85,18.60,1.43,.53),(20.04,18.76,1.46,.61),(20.17,18.88,1.52,.74),
           (20.17,18.88,1.52,1.96),(20.16,18.865,1.52,2.38),
           (20.07,18.785,1.49,2.52),(20.09,18.79,1.49,2.66),
           (20.044,18.73,1.46,3.164),(19.975,18.674,1.45,3.415),
           (19.823,18.514,1.392,3.594),(19.593,18.293,1.325,3.743),
           (19.31,18.01,1.226,3.833),(18.843,17.542,1.166,3.889),
           (18.204,16.91,1.094,face),(17.86,16.56,1.04,face))
    vs=[];fs=[]
    for j,(w,h,r,d) in enumerate(skirt):
        off=len(vs)
        loop=rr(w,h,r,7)
        n=len(loop)
        vs.extend(xyz(x,z,d) for x,z in loop)
        if j:
            for i in range(n):
                a=off+i;b=off+(i+1)%n
                fs.append((a-n,b-n,b,a))
    smooth=len(fs)
    fs.append(tuple(reversed(range(n))))
    coords=[Vector(q) for q in loop]
    offset=Vector((batch.uniform(-.134,.162),batch.uniform(-.142,.129)))
    coords.extend(Vector((v.co.x/MM,v.co.z/MM))+offset for v in stamp.data.vertices)
    polygons=[list(range(n))]+[[n+j for j in po.vertices] for po in stamp.data.polygons]
    # Re-triangulate the cap and the legend together. Derive the lip of
    # each milled stroke from the actual boundary of its fill.
    from mathutils.geometry import intersect_point_tri_2d
    links=[(n+edge.vertices[0],n+edge.vertices[1]) for edge in stamp.data.edges]
    coverage=[(coords[a],coords[b],coords[c]) for a,b,c in polygons[1:]]
    uv,_,triangles,src,_,regions=delaunay_2d_cdt(coords,links,polygons[:1],1,.00012)
    stampdata=stamp.data
    bpy.data.objects.remove(stamp,do_unlink=True)
    bpy.data.meshes.remove(stampdata)
    A=[];B=[]
    for q,source in zip(uv,src):
        if source and source[0]<n:
            A.append(off+source[0]);B.append(None)
        else:
            A.append(len(vs));B.append(len(vs)+1)
            vs.extend([xyz(q.x,q.y,face),xyz(q.x,q.y,face-.193)])
    boundary=set(); ink=[]
    for tri,who in zip(triangles,regions):
        center=(uv[tri[0]]+uv[tri[1]]+uv[tri[2]])/3
        if all(B[u] is not None for u in tri) and any(intersect_point_tri_2d(center,*f) for f in coverage):
            for i,j in zip(tri,tri[1:]+tri[:1]):
                if (j,i) in boundary:boundary.remove((j,i))
                else:boundary.add((i,j))
            ink.append(tuple(B[u] for u in tri))
        else:
            fs.append(tuple(A[u] for u in tri))
    end_top=len(fs)
    fs.extend((A[i],A[j],B[j],B[i]) for i,j in sorted(boundary))
    fs.extend(ink)
    mat=m['worn'] if t in PRESSED else m['Bakelite']
    # CDT supplies both top and recessed candidates. Compact unused points.
    used=sorted({j for f in fs for j in f})
    local={i:j for j,i in enumerate(used)}
    data=k._geo('Key mould',[vs[j] for j in used],[tuple(local[i] for i in f) for f in fs],mat,False)
    data.materials.append(m['kerf']); data.materials.append(m['EL'])
    data.polygons.foreach_set('use_smooth',[True]*smooth+[False]*(len(fs)-smooth))
    data.polygons.foreach_set('material_index',[0]*end_top+[1]*len(boundary)+[2]*len(ink))
    o.modifiers.clear();o.data=data
    o['legend']=t
    tint=batch.choice(('343534','333435','373738','3A3A37','303235','363735','35383B'))
    age=batch.uniform(.847,1.) if press else (.646 if t in ('0','1','PRO') else batch.uniform(.062,.33))
    o.color=(*shared._rgba(tint)[:3],age)

def keys(k,p,m):
    caps=[o for o in p.children if o.name.startswith(STAMP+'Key.')]
    assert len(caps)==KEY_COUNT
    key_surfaces(k,m)
    keyrim=k.mat('Key surround','BCC0BB',.14,.46,noise=1600,bump=.000022)
    lacquer(keyrim,m,2)
    sockets=[a for a in p.children if a.name.startswith(STAMP+'Socket')]
    assert len(sockets)==KEY_COUNT
    wells=[]
    rng=Random(SEED+8)
    for o in caps:
        x,z=o.location.x/MM,o.location.z/MM
        wells.append((x,z+56.16,20.88,19.64,1.73,.26,7))
        old=o.children[0]
        t=old.data.body
        keycap(k,o,m,t)
        if t in PRESSED:
            # Keep every position and frame set by key_dsky. Match the
            # piecewise-linear wrist path in index_target between frames
            # too, so the cap follows the pad through the shutter interval.
            for channel in o.animation_data.action.fcurves:
                if channel.data_path=='location' and channel.array_index==1:
                    for point in channel.keyframe_points:
                        point.interpolation='LINEAR'
                    channel.update()
        else:
            o.rotation_euler.y=rng.uniform(-.014,.014)
            o.location.x+=rng.uniform(-.082,.073)*MM
            o.location.z+=rng.uniform(-.084,.086)*MM
            o.location.y+=rng.uniform(-.177,.181)*MM
        bpy.data.objects.remove(old,do_unlink=True)
        socket=next(a for a in sockets if abs(a.location.x/MM-x)+abs(a.location.z/MM-z)<.01)
        socket.location.y=-.004075
        socket.scale.y=.428
        socket.scale.x=.979; socket.scale.z=.98
        socket.modifiers[0].segments=4
        # Tapered rubber dust skirt under the socket lip.
        rim(k,p,'Boot',x,z,21.26,19.98,1.92,5.54,6.41,.462,.104,m['shadow'],n=4)
    punched(k,p,'Switch sockets',0,-56.16,(0,0,166.24,67.54,1.62,.45,9),wells,
            4.46,7.47,keyrim)
    switch_fines(k,p,m)

# Edge flange, cast shroud & fasteners --------------------------------------
def turn(k,p,name,x,z,shape,mat,n=48,closed=True):
    """Small round work, path up the outside then down the inside."""
    vs=[]; fs=[]
    for r,d in shape:
        vs.extend(xyz(r*cos(tau*i/n),r*sin(tau*i/n),d) for i in range(n))
    for j in range(len(shape)-1+int(closed)):
        a=j*n; b=((j+1)%len(shape))*n
        for i in range(n):
            r=(i+1)%n
            fs.append((a+i,a+r,b+r,b+i))
    if not closed: fs.extend((tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))))
    o=k.mesh(name,vs,fs,mat,p,smooth=True)
    if not closed:
        o.data.polygons[-1].use_smooth=o.data.polygons[-2].use_smooth=False
    o.location=xyz(x,z,0)
    return o

def screw_head(k,p,m,x,z,d,r,gap,angle):
    """A dished washer with a low fillister head. Form each cheek as an
    arc ending tangent to a rolled slot lip. The driver has peened just
    the two leading edges of that lip. Distances are in mm before scaling.
    """
    f=r/3.48
    shoulder=[(2.99*f,d-1.48*f),(3.28*f,d-1.43*f),(3.43*f,d-1.30*f),
              (3.48*f,d-1.14*f),(3.48*f,d-.97*f),(3.45*f,d-.945*f)]
    baseplate=turn(k,p,'Slot floor',x,z,shoulder,m['slot'],n=64,closed=False)
    baseplate.rotation_euler.y=angle
    n=40
    crown=[(3.452,-.96),(3.455,-.835),(3.435,-.701),(3.41,-.61),
           (3.30,-.45),(3.10,-.30),(2.94,-.236),(2.82,-.19),
           (2.68,-.154),(2.55,-.127),(2.42,-.101),(2.31,-.087),
           (2.2,-.074),(2.1,-.062),(2.0,-.053),(1.86,-.043),
           (1.69,-.033),(1.48,-.023),(1.22,-.014),(.97,-.006),(.74,-.002)]
    vs=[];fs=[];ids=[]
    rng=Random(SEED+int((100+x)*139+z*1719))
    width=rng.uniform(.086,.136)
    bases=[]
    for sign in (1,-1):
        first=len(vs)
        # Clockwise load leaves a small lip, and a rounded entrance to
        # the slot. The opposite corner keeps a narrow factory chamfer.
        at=rng.uniform(2.16,2.65)
        pressure=rng.uniform(.033,.105)
        sides=[[],[]]
        for j,(rad,h) in enumerate(crown):
            start=len(vs)
            a=atan2(gap+width,sqrt(rad**2-(gap+width)**2))
            for i in range(n+1):
                t=a+(pi-2*a)*i/n
                u,v=rad*cos(t),rad*sin(t)
                if i in (0,n): sides[int(i==n)].append(start+i)
                vs.append(xyz(sign*f*u,sign*f*v,d+h*f))
            if j:
                for i in range(n):
                    b=start+i
                    fs.append((b-n-1,b-n,b+1,b))
                    ids.append(0)
        fs.append(tuple(range(start,start+n+1)))
        ids.append(0)
        seam=sides[0]+sides[1][::-1]
        prior=seam
        near=[];far=[]
        # Sweep from crown down the inside of the driver slot. The
        # small blend at the outer edge dies into the cylinder.
        for j,(depth,inset,mul) in enumerate((
                (.05,.59,.42),(.37,.18,.98),(.88,.036,.72),(1.6,.004,.39),(9.7,0,.17))):
            row=[]
            for idx in seam:
                a,b,c=vs[idx]
                u=a/(f*MM)*sign
                h=(-b/MM-d)/f
                q=pressure*(exp(-((u-at)*4.9)**2)+.4*exp(-((u-at+.29)*12)**2))
                q*=rng.uniform(.872,1.16)
                fade=min(1,max(0,(h+.96)/.32))
                v=gap+width*inset+q*mul
                dh=depth*width if j<4 else (h+.96)
                H=h-min(dh*fade,h+.96) + q*(.49 if j==0 else .11 if j==1 else 0)
                if j==4:H=-.969
                row.append(len(vs))
                vs.append(xyz(sign*u*f,sign*v*f,d+H*f))
            for i in range(len(prior)-1):
                fs.append((prior[i],prior[i+1],row[i+1],row[i]))
                ids.append(1 if j>2 else 0)
            near.append(row[0]);far.append(row[-1])
            prior=row
        # Seat the underside just below the floor of the slot.
        bottom=list(range(first,first+n+1))+far+prior[-2:0:-1]+near[::-1]
        c=len(vs)
        vs.append(xyz(0,1.66*sign*f,d-.969*f))
        for left,right in zip(bottom,bottom[1:]+bottom[:1]):
            bases.append(len(fs))
            fs.append((right,left,c));ids.append(1)
    head=k.mesh('Slotted fillister',vs,fs,m['metal'],p,smooth=True)
    head.data.materials.append(m['cut'])
    head.data.polygons.foreach_set('material_index',ids)
    head.location=xyz(x,z,0)
    for idx in bases:head.data.polygons[idx].use_smooth=False
    head.rotation_euler.y=angle

def screws(k,p,m):
    rng=Random(SEED+12)
    steel=change(m['Stainless'],'BCBEB9',.269,.83)
    s=Surface(steel)
    co=s.coords()
    x,z=s.xz(co)
    spot=s.shifted(co)
    oxide=s.noise(spot,1854,2.2,.54,'Deposits')
    haze=s.noise(spot,459,3.8,.61,'Tool oil')
    radius=s.op('SQRT',s.add(s.mult(x,x),s.mult(z,z)))
    tool_path=s.add(s.mult(radius,36796),s.mult(oxide,2.4))
    stria=s.add(s.mult(s.op('SINE',tool_path),.156),oxide)
    grime=s.smooth(s.add(s.mult(oxide,.436),s.mult(haze,.564)),.38,.677)
    shade=s.mix(steel.diffuse_color[:],shared._rgba('828179'),s.mult(grime,.719))
    s.out('Base Color',s.scale(shade,s.vary(.138)))
    s.out('Roughness',s.add(s.aff(stria,.134,.099),s.mult(grime,.193)))
    s.bump(stria,.0039,.352)
    m['metal']=steel
    m['slot']=k.mat('Recess oxide','5F605C',.757,.43,noise=2240,bump=.000021)
    m['cut']=k.mat('Driver face','8C8D87',.756,.389,noise=2650,bump=.000010)
    seat=k.mat('Phosphate seat','9A958A',.64,.36,noise=1310,bump=.000018)
    dark=m['Shadow']
    # Preserve all eight side stations. Pull end pair into the scallops.
    stock=[a for a in p.children if a.name.startswith(STAMP+'Screw')]
    side=[(o.location.x/MM,o.location.z/MM) for o in stock if abs(o.location.x)>.09]
    end=[(81.46*s,95.72*v) for s in (-1,1) for v in (-1,1)]
    assert len(side)==SIDE_BOLTS and len(end)==END_BOLTS
    for o in list(p.children):
        if o.name.startswith((STAMP+'Screw',STAMP+'Driver')):
            bpy.data.objects.remove(o,do_unlink=True)
    recesses={0:.36,3:.49,5:.31,6:.60}
    holes=[]
    for j,(x,z) in enumerate(side+end):
        small=j>=SIDE_BOLTS
        R=3.28 if small else 4.86
        # A round gasket is deliberately below the polished head.
        d=3.83-recesses.get(j,0)+rng.uniform(-.062,.042)
        shim=R/4.86
        holes.append((x,z,2*R,2*R,R-.001,.30,12))
        k.cyl('Bore',xyz(x,z,.81),R*MM,.00152,dark,p,(pi/2,0,0),n=48)
        shape=[(4.58,2.61),(4.58,1.99),(4.51,1.90),(4.34,1.87),
               (3.82,1.87),(3.73,1.92),(3.68,2.05),(3.68,2.61)]
        turn(k,p,'Captive seat',x,z,[(r*shim,d-(h-.69)*shim) for r,h in shape],seat,n=52)
        screw_head(k,p,m,x+rng.uniform(-.066,.07),z+rng.uniform(-.075,.056),d,3.48*shim,
                   rng.uniform(.448,.525),rng.uniform(-1.55,1.55))
    return holes

def shroud(k,p,m):
    # Corner scallops around the smaller end screws. Flange on two steps.
    def shape(inset):
        v=[]
        for i in range(4):
            u=1 if i in (0,3) else -1
            w=1 if i in (0,1) else -1
            x=81.46;z=95.72
            a=3.5+inset
            b=[(84.32-inset,z-a),(83.32,z-a)]
            for j in range(19):
                t=pi/2+pi*j/36
                # Small knock at the lower right mounting scallop.
                depth=.366*exp(-((j-8.22)/.97)**2) if i==3 else 0
                b.append((x+(a+depth)*cos(t),z-(a+depth)*sin(t)))
            b.extend([(x-a,98.04),(x-a,99.23-inset)])
            if i%2:b.reverse()
            v.extend([(X*u,Z*w) for X,Z in b])
        return v
    vs=[];fs=[]
    for j,(inset,height) in enumerate(((.2,2.92),(.04,3.27),(0,3.43),(0,4.16),
                                      (.048,4.32),(.184,4.45),(.327,4.51),(.49,4.53))):
        pts=shape(inset)
        n=len(pts); a=len(vs)
        vs.extend(xyz(x,z,height) for x,z in pts)
        if j:
            for i in range(n):
                b=a+i;c=a+(i+1)%n
                fs.append((b-n,c-n,c,b))
    fs.append(tuple(reversed(range(n))))
    fs.append(tuple(range(a,a+n)))
    cast=k.mesh('Cast mask',vs,fs,m['plate'],p,smooth=True)
    bare=k.mat('Scallop nickel','C4C2B1',.564,.373,noise=3700,bump=.000017)
    cast.data.materials.append(bare)
    for step in (3,4,5):
        for idx in (7,8):
            cast.data.polygons[n*step+3*(n//4)+(n//4)-4-idx].material_index=1
    cast.data.polygons[-1].use_smooth=cast.data.polygons[-2].use_smooth=False
    for ed in cast.data.edges:
        u,v=ed.vertices
        if u%n==v%n and u%(n//4) in (0,n//4-1):ed.use_edge_sharp=True

def enclosure(k,p,m):
    # Exchange the seed slab for a radiused casting with twelve through bores.
    # The full closed 175 mm chassis stays in place behind it.
    plate=m['plate']=change(m['Plate'],'AEB1AE',.434,.156)
    lacquer(plate,m,1)
    holes=screws(k,p,m)
    origin=bpy.data.objects[STAMP+'Faceplate']
    o=punched(k,p,'Perimeter',0,0,(0,0,204.7,201.7,6.2,.86,13),holes,-.52,3.56,plate)
    origin.data=o.data;origin.location=o.location
    origin.modifiers.clear()
    bpy.data.objects.remove(o,do_unlink=True)
    shroud(k,p,m)
    contact_rail(k,p,m)

def lacquer(m,images,variant):
    """Thin stove enamel. A relatively clean casting with handling bloom
    near the lower edges, polish around the sockets and oil by the fasteners.
    """
    s=Surface(m)
    co=s.coords()
    x,z=s.xz(co)
    co=s.shifted(co)
    grain=s.noise(co,2365,2.4,.61,'Orange peel')
    mottled=s.noise(co,355,3.25,.64,'Spray')
    old=s.noise(co,59,3.75,.65,'Handled areas')
    track=damp(s,co,images['wipe'],219,(-8,14,-2,31)[variant],(.54,.49))
    lower=s.smooth(z,-.046,.073,1,.23)
    outer=s.smooth(s.op('ABSOLUTE',x),.030,.101)
    profile=s.add(s.mult(lower,.61),s.mult(outer,.39))
    roughness=s.add(s.add(s.aff(old,.344,.228),s.aff(grain,.192,-.087)),s.mult(track,.304))
    wear=s.mult(s.aff(old,.823,.581),profile)
    intensity=s.mult(s.aff(grain,.359,.82),s.aff(mottled,.281,.859))
    intensity=s.mult(intensity,s.mult(s.aff(old,.223,.89),s.aff(track,-.421,1.026)))
    value=m.diffuse_color[:]
    shop=tuple(v*t for v,t in zip(value,(.932,.885,.801,1)))
    sprayed=s.scale(s.mix(value,shop,wear),intensity)
    # Roll the paint around each opening. Uneven pressure leaves a dull
    # rubbed zone, then a thin line of chromate around the bare alloy.
    a=s.nd('Attribute');a.attribute_name='Enamel loss'
    rubbed=s.mult(a.outputs['Fac'],s.add(s.aff(grain,1.506,-.091),s.mult(mottled,.713)))
    b=s.nd('Attribute');b.attribute_name='Edge film'
    oil=s.mult(b.outputs['Fac'],s.add(s.mult(old,.75),s.mult(mottled,.85)))
    if variant==1:
        # Recesses where the two flanges meet retain a narrow deposit.
        line=s.op('ABSOLUTE',s.add(s.op('ABSOLUTE',x),-.084325))
        shoulder=s.smooth(s.op('ABSOLUTE',x),.0799,.0823,1,0)
        caught=s.add(s.smooth(line,0,.0016,.564,0),shoulder)
        oil=s.add(oil,s.mult(caught,s.aff(mottled,.97,.19)))
    bare=s.smooth(rubbed,.659,.806)
    exposed=s.smooth(rubbed,.374,.571)
    primer=s.mix(shared._rgba('6C6351'),shared._rgba('ACA588'),grain)
    satin=s.scale(shared._rgba('B9BABA'),s.aff(mottled,.634,.684))
    worn=s.mix(sprayed,s.mix(primer,satin,bare),exposed)
    s.out('Base Color',s.mix(worn,shared._rgba('473F35'),s.mult(oil,.728)))
    s.out('Roughness',s.add(s.mult(roughness,s.aff(rubbed,-.397,1)),s.mult(oil,.159)))
    s.out('Metallic',s.aff(bare,.583,m.metallic))
    s.out('Coat Weight',s.mult(wear,s.aff(exposed,-.19,.232)))
    s.out('Coat Roughness',s.aff(old,.21,.21))
    height=s.add(s.add(grain,s.mult(mottled,.612)),s.mult(exposed,-.66))
    s.bump(height,.046,.552)

def spline_stamp(k,p,name,points,mat):
    """Narrow tapered section of wear or sealant. Locations and half widths
    in mm. The added centre ridge and sunk edges catch a graze of light.
    """
    vs=[];fs=[]
    for j,(x,z,d,w) in enumerate(points):
        a,b=points[max(0,j-1)],points[min(j+1,len(points)-1)]
        tx,tz=b[0]-a[0],b[1]-a[1]
        nx,nz=-tz/hypot(tx,tz),tx/hypot(tx,tz)
        for f,g in ((-1,-.02),(-.57,.29),(.037,.39),(.64,.27),(1,-.02)):
            vs.append(xyz(x+f*w*nx,z+f*w*nz,d+g*w))
        if j:
            for i in range(4):
                a=(j-1)*5+i
                fs.append((a,a+5,a+6,a+1))
    return k.mesh(name,vs,fs,mat,p,smooth=True)

def worn_spots(k,p,m):
    rng=Random(SEED+11)
    alloy=k.mat('Burnished edge','B9BBB6',.668,.348,noise=3670,bump=.000009)
    primer=k.mat('Chromate','9B8E6B',.23,.452,noise=2100,bump=.000012)
    line=k.mat('Press line','9C9F98',.25,.476,noise=2080,bump=.000017)
    # Two short driver slips cut into the right-side flange. Both begin
    # at the same shoulder and die out well inside its edge.
    for ang,da,length,width in ((-2.19,.17,3.33,.101),(-2.31,.21,2.09,.071)):
        v=[]
        for i in range(13):
            u=i/12
            r=5.06+u*length
            a=ang+u*da+rng.uniform(-.002,.002)
            v.append((92.5+r*cos(a),37+r*sin(a),3.559-.045*exp(-19*u),
                      width*(.055+sin(pi*u)**.51)*rng.uniform(.64,1.27)))
        spline_stamp(k,p,'Cam-out',v,alloy)
    # Rubbed lower retainer corners in the path of a raised fingertip.
    for x,sgn,a0,a1 in ((ANN_X,1,.92,1.54),(FILTER_X,-1,.14,.95)):
        cx=x+sgn*(BEZEL_W/2-4.43)
        cz=BANK_Z-BEZEL_H/2+4.43
        crest=10.42 if x<0 else 10.85
        for j,mat in enumerate((primer,alloy)):
            pts=[]
            for i in range(23):
                u=i/22
                a=a0+(a1-a0)*u
                r=3.874+.044*sin(3.13*u)+rng.uniform(-.021,.021)
                w=(.20 if not j else .139)*(.025+sin(pi*u)**.73)*rng.uniform(.55,1.07)
                pts.append((cx+sgn*r*cos(a),cz-r*sin(a),crest-.002+.021*j,w))
            spline_stamp(k,p,'Polished enamel',pts,mat)
    # Faint edges of the dies, lost and found in the paint.
    for x,z,d,dx,dz in [(-82.986,-47.7,4.529,0,38.61),
                        (83.112,5.4,4.529,0,75.214),(-30.92,-89.335,7.469,43.61,0)]:
        pts=[]
        for j in range(24):
            u=j/23
            pts.append((x+dx*u,z+dz*u,d,.101*(.018+sin(pi*u)**.59)*rng.uniform(.70,1.12)))
        spline_stamp(k,p,'Draw line',pts,line)
    # Thin uneven lip of adhesive where the lens was bedded in the gasket.
    gom=k.mat('Lens cement','65583F',.047,.387,noise=1641,bump=.000023)
    principal(gom)['Coat Weight'].default_value=.21
    pts=[]
    for j in range(40):
        u=j/39
        w=.115*(.05+sin(pi*u)**.45)*rng.uniform(.7,1.37)
        pts.append((FILTER_X-36.188+.023*sin(u*13)+rng.uniform(-.021,.018),
                    BANK_Z+26.31+u*6.17,9.495+.05*sin(u*19),w))
    spline_stamp(k,p,'Sealant',pts,gom)

# The compressible inner edging has two slightly oblique butt joins
# and three pinches under the cast retainers.
COMPRESS = (((0,.265),(1,.684)),((3,.788),))
JOINS = ((3,.736),(1,.863))
def gasket(k,p,x,side,mat):
    top=9.431 if side else 9.591
    # Cross section through the rubber. Sides numbered top, left, bottom, right.
    sections=((.00,4.18),(.00,top-.27),(.072,top-.121),(.221,top-.026),
              (.356,top),(.720,top),(.881,top-.035),(1,top-.142),
              (1.068,top-.341),(1.068,4.18))
    vs=[];fs=[]
    loc,cut=JOINS[side]
    for inset,d in sections:
        ring=[]
        for j,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            r=2.25-inset
            for i in range(12):
                t=(j+i/11)*pi/2
                ring.append((35.05*u+r*cos(t),52.5*v+r*sin(t),d))
            values=[.1,.2,.3,.4,.5,.6,.7,.8,.9]
            if j==loc:
                values.extend([cut+h for h in (-.0045,-.0024,-.00088,.00088,.0024,.0045)])
            for place,frac in COMPRESS[side]:
                if j==place:values.extend(frac+i*.003 for i in range(-8,9))
            for a in sorted(set(values)):
                s=a
                if j==loc:s+=(inset-.5)*.0031*exp(-((a-cut)/.009)**2)
                q=0.
                for place,frac in COMPRESS[side]:
                    if j==place:
                        q+=.33*exp(-((a-frac)/.013)**2)*max(0,min((d-7)/1.6,1))
                hh=.134*exp(-((a-cut)/.00123)**2) if j==loc else 0
                height=d-q-hh+.047*sin(42*s+j+side) if d>6 else d
                if j%2==0:ring.append((u*35.05*(1-2*s),v*(52.5+r-.70*q),height))
                else:ring.append((u*(35.05+r-.70*q),v*52.5*(1-2*s),height))
        n=len(ring)
        vs.extend(xyz(*v) for v in ring)
    for i in range(len(sections)):
        a=i*n;b=(i+1)%len(sections)*n
        for j in range(n):
            c=(j+1)%n
            fs.append((a+j,a+c,b+c,b+j))
    o=k.mesh('Seal bead',vs,fs,mat,p,smooth=True)
    o.location=xyz(x,BANK_Z,0)

def contact_rail(k,p,m):
    """The shadow under the keyboard is a recessed return channel. Two
    stamped end tabs below the switch deck bury the ends of the seam.
    """
    channel=k.mat('Return oxide','363435',.464,.43,noise=872,bump=.000012)
    clip=k.mat('Tab stock','AEB0A7',.643,.35,noise=1720,bump=.000014)
    profile(k,p,'Inset rail',0,-92.4,
            [(153.49,3.74,1.135,4.35),(153.49,3.74,1.135,4.74),
             (153.31,3.56,1.025,4.92),(153.07,3.32,.903,4.976),
             (152.78,3.04,.764,4.98)],channel,solid=True)
    # Extruded lower stop with a rolled leading edge.
    profile(k,p,'Stop lip',0,-94.13,
            [(153.67,1.92,.783,4.24),(153.67,1.92,.783,4.86),
             (153.61,1.84,.74,5.18),(153.44,1.71,.68,5.42),
             (153.14,1.43,.536,5.58),(152.83,1.102,.415,5.623),
             (152.68,.954,.342,5.627)],m['bezel'],solid=True)
    for side in (-1,1):
        o=k.box('Rail retainer',xyz(side*74.7,-91.76,5.33),(.00285,.00089,.0028),clip,p,bevel=.00022)
        o.rotation_euler.x=radians(6.28)
        o.modifiers[0].segments=4
    # Thin bare edge exposed at the near corner of the stop.
    spline_stamp(k,p,'Stop edge',[(x,-93.53,5.619,r) for x,r in
            [(45.9,.012),(46.5,.066),(47.8,.072),(48.7,.033),(49,.058),(49.79,.01)]],clip)

def bond_line(k,p,m):
    # Absorbing edges of a thin bond layer, seated down against the
    # four light traps. This is only exposed at the edge of the wafer.
    bond=k.mat('Bonding varnish','534231',.11,.29,noise=1947,bump=.000018)
    principal(bond)['Coat Weight'].default_value=.352
    rim(k,p,'Blackened edge',FILTER_X,BANK_Z,72.526,107.301,1.42,6.93,7.362,.645,.116,bond)
    lip=k.mat('Cut edge','AFAF91',.44,.391,noise=3620,bump=.000011)
    # Thin exposed edges of the label grid through the clear cover.
    rim(k,p,'Shear',ANN_X,BANK_Z,72.314,107.15,1.32,8.624,8.918,.228,.086,lip)

def trapped_grit(k,p,m):
    # A few grains along the two protected edges. All are bound to the
    # outer plane of the sheet. None cross a letter, stroke or data pad.
    rng=Random(SEED+35)
    mineral=k.mat('Ceramic fines','A59D82',.052,.436)
    ash=k.mat('Swarf','463E2E',.32,.418)
    vs=[];fs=[];indices=[]
    for side,x,z,num in FINES:
        for i in range(num):
            xx=x+rng.gauss(0,2.37)
            zz=z+rng.gauss(0,.373)
            if side:xx,zz=zz,xx
            center=FILTER_X if xx>0 else ANN_X
            if abs(xx-center)>35.32:xx=center+(70.64-abs(xx-center))*(1 if xx>center else -1)
            if abs(zz-BANK_Z)>52.705:zz=BANK_Z+(105.41-abs(zz-BANK_Z))*(1 if zz>BANK_Z else -1)
            size=rng.uniform(.051,.125)
            if i==1:size*=1.31
            d=glass_depth(m,xx,zz)-.002
            start=len(vs);r=size
            for j in range(6):
                a=tau*j/6
                v=r*rng.uniform(.66,1.156)
                vs.append(xyz(xx+v*cos(a),zz+.831*v*sin(a),d-.025))
            vs.append(xyz(xx+.23*r,zz+.308*r,d+.77*r))
            for j in range(6):
                fs.append((start+j,start+(j+1)%6,start+6))
                indices.append(0 if i%3 else 1)
    dust=k.mesh('Fines',vs,fs,mineral,p,smooth=True)
    dust.data.materials.append(ash)
    dust.data.polygons.foreach_set('material_index',indices)
    # One fibre caught on the left-hand gasket. Flattened into the groove.
    lint=k.mat('Cotton residue','ABA99E',.02,.618)
    path=[]
    for i in range(24):
        f=i/23
        x=-65.8+2.24*f
        z=-17.579+.162*sin(2.84*f)+.03*sin(f*11)
        path.append((x,z,glass_depth(m,x,z)-.002,.033*(.008+sin(pi*f)**.32)))
    spline_stamp(k,p,'Trapped fibre',path,lint)

def build():
    with base.package('DSKY'):
        p=base.seed('DSKY')
        base.key_dsky(p)
        k=shared._Kit('DSKY_Face')
        src=list(p.children)
        mats={m.name[len(STAMP):]:m for m in bpy.data.materials if m.name.startswith(STAMP)}
        wipe_texture(k,mats)
        bezels(k,p,mats)
        optics(k,p,mats)
        tile_bank(k,p,src,mats)
        electronics(k,p,src,mats)
        keys(k,p,mats)
        enclosure(k,p,mats)
        worn_spots(k,p,mats)
        bond_line(k,p,mats)
        trapped_grit(k,p,mats)
