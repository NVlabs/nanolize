"""AS-506 at rest. Regional details live in the datum of their stage.

The shared vehicle, its lettering, and all pivots stay in place. In particular
the tall S-IC conduits and upper LOX skins keep their shared finishes wherever
they continue into FROST. The foam cover, hoist and two tethers belong to LUT.
"""
from math import atan2, cos, sin, pi, tau, radians
import random

import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
import base
import shared as s

SEED = 50639
BARREL_SEGMENTS = 192
PRINT_FILM = .0012
STROKE_SIC, STROKE_SII = .176, .169
RIB_PANEL = 12  # Approximate group between seams on the low intertank
FIN_IDS = 'ABCD'
FIN_LAST_LAP = base.FINS*.5 - .022
TAPER_RIBS = 192
IU_RIBS = 152
TAPER_CHEEK = 69.86
TAPER_PROFILE = ((base.TAPER[0],base.RADIUS),(TAPER_CHEEK,4.148),
                 (base.TAPER[1],s.SV_III_DIAMETER/2))
SECTOR_STEPS = 8
LAP_INTERVAL = 24
MAIN_RADIUS = base.RADIUS
UPPER_RADIUS = s.SV_III_DIAMETER / 2
DRUM_RADIUS = s.CSM_DIAMETER / 2
CABIN_BANKS = (80, 260)  # local angle from -Y, as in shared.columbia
POWER_BANKS = 8
COVER_BAYS = 4
LEG_SILL = 100.532
TRUSS_NODES = (101.387,102.263,103.88)
MOTOR_COUPLINGS = (104.63,107.96,108.41,109.43)
HEADER_FEET = 8
TUBE_COUNT = 7
CHASE_DEG = (2.8, 182.8)
CHANGES = (1.00, .964, 1.012, .986, .954, .993)
# L11, L23: flight hardware has a few readable accents, long quiet panels.
# Don't add any new stencilling. Keep the coverage of the narrow red strokes.
REPAIRS = ((-48.,60.36,.65,.33),(-6.,56.78,.35,.54),(-88.,62.7,1.1,.39))
TOOL_SITES = (3,4,5,6)
# (Outer radius, Z of underside, bore radius, segments).
FOOT_BANDS = ((5.062,11.900,5.026,224),(5.052,18.6575,5.028,216),
              (5.057,49.075,5.025,224),(5.055,64.553,5.027,192),
              (3.329,74.519,3.294,152),(3.329,81.929,3.298,152))
RUBBED_RINGS = (0,3,5)
TUBE_WIDTH = 1.468
# Lower edge of S-IVB, paired ullage cases (FACTS 85, clocking and
# dimensions inferred from L11). Do not confuse with the four S-II retros.
ULLAGE = (-31.,149.)
RELIEF_CENTRE = (.61,3.72,83.72)  # shared.launch_gas('relief')
SHORT_HOOPS = (48.24,49.48,51.79)
INTERTANK_FLUTES = 216
INTERTANK_PORTS = (19, 83, 118, 177, 199)
LAP_AZ = (-112.5, -22.5, 67.5, 157.5)
PANEL_AZ = (-49.,131.)
COWL_FOLDS = 10
JACKET_SECTORS = 16
SPAR_STUDS = 9


def _label(ob):
    name = ob.name.partition('.')[2]
    if name.rsplit('.',1)[-1].isdigit():
        name = name.rsplit('.',1)[0]
    return name


def _members(parent, name):
    return [ob for ob in parent.children if _label(ob) == name]


def _point(r, a, z):
    return (r*cos(a),r*sin(a),z)


def _assign(ob, finish, slot=0):
    # Object override. Even identical linked meshes in another stage retain
    # their slots and all shared material datablocks are left untouched.
    target=ob.material_slots[slot]
    target.link='OBJECT'
    target.material=finish


class _Stack:
    def __init__(self):
        self.coll=base.collection('STACK')
        root=base.root(base.VEHICLE)
        self.prefix=root['stack_prefix']+'.'
        def part(name):
            return base.root(self.prefix+name)
        self.low=part('SIC.Datum')
        self.mid=part('SII.Datum')
        self.high=part('SIVB.Datum')
        self.adapter=part('SLA')
        self.sm=part('CSM.SM')
        self.cover=part('CSM.BPC')
        self.escape=part('LES.Datum')
        self.rng=random.Random(SEED)
        self.m={}

    def finish(self,name,source,rough,metal=None,*,tone=1.,color=None,
               size=1.,depth=.0005,variation=.12,level=.42):
        """A local copy of a flown finish. Object-space measurements in m.
        Retain the kit's roughness and bump, give paint a longer roll."""
        old=bpy.data.materials[self.prefix+source]
        m=old.copy()
        m.name='STACK_'+name
        self.m[name]=m
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        paint=s._rgba(color) if color else tuple(old.diffuse_color)
        col=tuple(c*tone for c in paint[:3])+(1.,)
        if metal is None:
            metal=m.metallic
        m.diffuse_color=col
        m.roughness=rough
        m.metallic=metal
        for key,val in (('Base Color',col),('Metallic',metal),('Roughness',rough),
                        ('Specular IOR Level',level)):
            p.inputs[key].default_value=val
        for n in tree.nodes:
            if n.type=='TEX_NOISE':
                n.inputs['Scale'].default_value=size
                n.inputs['Detail'].default_value=3.2
            elif n.type=='MAP_RANGE':
                n.inputs[3].default_value=max(.04,rough-variation)
                n.inputs[4].default_value=min(.96,rough+variation)
            elif n.type=='BUMP':
                n.inputs['Distance'].default_value=depth
        return m


class _Batch:
    """Static, small parts with one local basis and distinct finish slots."""
    def __init__(self,stack,parent,name):
        self.stack=stack
        self.parent=parent
        self.name='STACK_'+name
        self.v=[]
        self.f=[]
        self.indices=[]
        self.materials={}

    def face(self,mat,*indices):
        self.f.append(indices)
        self.indices.append(self.materials.setdefault(mat,len(self.materials)))

    def patch(self,mat,*pts):
        j=len(self.v)
        self.v.extend(pts)
        self.face(mat,*range(j,len(self.v)))

    def sweep(self,mats,rings,caps=None):
        """Loft successive sections. Points are CCW looking from the end."""
        j=len(self.v)
        n=len(rings[0])
        for row,ring in enumerate(rings):
            self.v.extend(ring)
            if row:
                m=mats[row-1] if isinstance(mats,(list,tuple)) else mats
                for i in range(n):
                    a=j+(row-1)*n
                    b=a+i
                    c=a+(i+1)%n
                    self.face(m[i] if isinstance(m,tuple) else m,b,c,c+n,b+n)
        if caps:
            self.face(caps[0],*reversed(range(j,j+n)))
            self.face(caps[1],*range(len(self.v)-n,len(self.v)))

    def bush(self,mats,a,b,r,n=10,r2=None,caps=None):
        a,b=Vector(a),Vector(b)
        d=(b-a).normalized()
        u=d.orthogonal().normalized()
        v=d.cross(u)
        if r2 is None: r2=r
        rings=[[p+t*(u*cos(i*tau/n)+v*sin(i*tau/n)) for i in range(n)]
               for p,t in ((a,r),(b,r2))]
        self.sweep(mats,rings,caps or (mats,mats))

    def box(self,mat,a,r,z,depth,width,height,front=None):
        rings=[]
        for dz in (-height*.5,height*.5):
            ring=[]
            for x,y in ((-1,-1),(1,-1),(1,1),(-1,1)):
                rad=r+x*depth*.5
                w=y*width*.5
                ring.append((cos(a)*rad-sin(a)*w,sin(a)*rad+cos(a)*w,z+dz))
            rings.append(ring)
        self.sweep([(mat,front or mat,mat,mat)],rings,(mat,mat))

    def arc(self,mat,z0,z1,r,a=0.,span=tau,n=144,*,r2=None,x=0.):
        """A skin strip on a barrel or a conical panel."""
        end=r if r2 is None else r2
        j=len(self.v)
        for i in range(n+1):
            t=a+span*(i/n-.5)
            self.v.extend(((x+r*cos(t),r*sin(t),z0),
                           (x+end*cos(t),end*sin(t),z1)))
            if i:
                k=j+2*i
                self.face(mat,k-2,k,k+1,k-1)

    def flush(self):
        if not self.f: return
        me=bpy.data.meshes.new(self.name)
        me.from_pydata(self.v,[],self.f)
        for mat in self.materials:
            me.materials.append(self.stack.m[mat])
        me.polygons.foreach_set('material_index',self.indices)
        me.update()
        ob=bpy.data.objects.new(self.name,me)
        ob.parent=self.parent
        self.stack.coll.objects.link(ob)
        return ob


def _enamels(st):
    make=st.finish
    make('Rolled ivory','Enamel',.405,.045,size=1.12,variation=.21)
    make('Second stage','Enamel',.474,.035,size=1.65,variation=.19)
    make('Intertank','Enamel',.52,.08,tone=.898,size=2.1)
    make('Shoulder','Enamel',.465,.047,tone=.972,size=1.32)
    make('Lapped paint','Enamel',.538,.064,tone=.79,size=2.1)
    make('Flute shadows','Enamel',.57,.045,tone=.50,size=2.)
    make('Deep checks','Roll',.505,.05,size=.87,variation=.17,level=.28)
    make('Black returns','Roll',.6,.06,tone=.74,level=.22)
    make('Satin drum','CSM.Brushed shell',.26,.935,tone=.585,size=1.62,depth=.0011)
    make('Grey facet','CSM.Anodized sheet',.35,.91,tone=.59,size=2.5)
    make('Radiator fold','CSM.Dull tooling',.48,.65,color='616768')
    make('Rubbing','Titanium',.25,.88,tone=1.14,size=7.)
    make('Tooling','CSM.Dull tooling',.47,.68)
    make('Gasket','CSM.Sealant',.57,.07)
    make('Bed','Titanium',.54,.50,color='787572',size=3.5)
    make('Ring','Titanium',.34,.60,color='B0AFA7',size=2.)
    make('Touched in','Enamel',.32,.08,color='EEEADE',size=2.27)
    make('Older batch','Enamel',.56,.04,color='DBD8CA',size=.94)
    make('Enamel edge','Enamel',.45,.12,color='D1D0C9',size=2.4)
    make('Wash marks','Enamel',.41,.06,color='B7B7AB',size=2.9)
    make('Back of rib','Enamel',.52,.10,color='959590',size=2.2)
    make('Nickel tabs','Titanium',.31,.72,color='AEA591',size=2.2)
    make('Cut face','Titanium',.30,.69,color='545351',size=2.7)
    make('Dry glass cloth','CSM.Glass cloth',.62,.02,size=5.,depth=.0011)
    make('Legs','Enamel',.36,.12,tone=.98,size=4.)
    make('Motor','Enamel',.435,.06,tone=1.025,size=1.44)
    make('Foil','Blanket',.355,.79,size=8.,depth=.008)
    make('Hot sheet','HeatShield',.4,.66,tone=.89,size=3.,depth=.002)
    make('Fin skin','Titanium',.355,.72,tone=.93,size=2.,depth=.001)
    make('Legend','Legend',.515,.045,level=.24)
    for i,(r,t) in enumerate(((.346,.982),(.39,.88),(.425,.954),(.465,.824))):
        make('Tile'+str(i),'CSM.Radiator',r,.12,tone=t,size=4.,depth=.00025)


def _rolled_finish(st):
    """Soft variation within a paint pass and, on the CSM only, directional
    highlights across the sheets. Keep both the dye and the finish local."""
    for key,scale,width in (
        ('Satin drum',(5.,5.,1.16),.30), ('Grey facet',(8.,8.,.94),.25),
        ('Rolled ivory',(.86,.86,.24),.12),('Second stage',(.7,.7,.19),.13),
        ('Shoulder',(.84,.84,.37),.145),('Intertank',(1.41,1.41,.28),.14),
        ('Deep checks',(1.25,1.25,.23),.21),('Fin skin',(.72,1.8,1.29),.26)):
        m=st.m[key]
        tree=m.node_tree
        p=tree.nodes.get('Principled BSDF')
        src=next(n for n in tree.nodes if n.type=='TEX_COORD')
        link=tree.links.new
        nodes=tree.nodes
        direction=nodes.new('ShaderNodeVectorMath')
        direction.location=(-905,730)
        direction.operation='MULTIPLY'
        direction.inputs[1].default_value=scale
        link(src.outputs['Object'],direction.inputs[0])
        roll=nodes.new('ShaderNodeTexNoise')
        roll.location=(-686,770)
        roll.inputs['Scale'].default_value=1.
        roll.inputs['Detail'].default_value=3.
        roll.inputs['Roughness'].default_value=.63
        link(direction.outputs[0],roll.inputs[0])
        weather=nodes.new('ShaderNodeMapRange')
        weather.location=(-464,740)
        weather.inputs[3].default_value=1.-width
        weather.inputs[4].default_value=1.+width
        link(roll.outputs[0],weather.inputs[0])
        finish=nodes.new('ShaderNodeMixRGB')
        finish.location=(-172,460)
        finish.label='Rolled finish'
        finish.blend_type='MULTIPLY'
        finish.inputs[0].default_value=1.
        color=p.inputs['Base Color']
        if color.is_linked:
            link(color.links[0].from_socket,finish.inputs[1])
        else:
            finish.inputs[1].default_value=m.diffuse_color
        link(weather.outputs[0],finish.inputs[2])
        link(finish.outputs[0],color)
        if key in ('Satin drum','Grey facet'):
            tangent=nodes.new('ShaderNodeTangent')
            tangent.location=(-356,-508)
            tangent.direction_type='RADIAL'
            tangent.axis='Z'
            link(tangent.outputs[0],p.inputs['Tangent'])
            p.inputs['Anisotropic'].default_value=.55
            p.inputs['Anisotropic Rotation'].default_value=.25


def _rib_returns(st,ob):
    """Darken the narrow returns between sheet and rib, preserving all roll
    boundaries. Work on local geometry and only on the existing fluted parts."""
    me=ob.data.copy()
    me.name='STACK_'+ob.name[len(st.prefix):]
    ob.data=me
    white=len(me.materials)
    me.materials.append(st.m['Flute shadows'])
    me.materials.append(st.m['Black returns'])
    lap=(_label(ob) in ('Intertank','Flange','Forward skirt'))
    if lap:
        me.materials.append(st.m['Lapped paint'])
    for face in me.polygons:
        if face.index%4 in (0,2):
            black=ob.material_slots[face.material_index].material==st.m['Deep checks']
            face.material_index=white+int(black)
        elif lap:
            # Flat immediately behind the rib. Give a few adjoining pieces
            # of formed sheet slightly different sheen, along whole runs.
            j=face.index//4
            if j%RIB_PANEL==0 or ((j//RIB_PANEL)%9 in (2,6) and face.index%4==3):
                face.material_index=white+2


def _factory_panels(st):
    """S-II drum, subtle changes at the original barrel seams."""
    m=st.m['Second stage']
    tree=m.node_tree
    p=tree.nodes.get('Principled BSDF')
    def node(typ,loc):
        n=tree.nodes.new('ShaderNode'+typ)
        n.location=loc
        return n
    link=tree.links.new
    coord=next(n for n in tree.nodes if n.type=='TEX_COORD')
    sep=node('SeparateXYZ',(-755,435))
    ramp=node('ValToRGB',(-565,480))
    ramp.label='Factory panel tones'
    ramp.color_ramp.interpolation='CONSTANT'
    stops=ramp.color_ramp.elements
    stops.remove(stops[1])
    for i,(z,v) in enumerate(zip((49.12,52.03,53.68,56.98,60.28,63.58),CHANGES)):
        el=stops.new((z-49.12)/(64.63-49.12)) if i else stops[0]
        el.color=tuple(c*v for c in m.diffuse_color[:3])+(1.,)
    link(coord.outputs['Generated'],sep.inputs[0])
    link(sep.outputs['Z'],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    for parent,choices in (
        (st.low,{'Thrust skirt':'Rolled ivory','RP-1':'Rolled ivory','Intertank':'Intertank'}),
        (st.mid,{'Aft skirt':'Intertank','Flange':'Intertank','Tank':'Second stage',
                 'Taper':'Shoulder','Taper crown':'Shoulder','Crossbelt':'Deep checks'}),
        (st.high,{'Hydrogen':'Rolled ivory','Aft skirt':'Intertank','Forward skirt':'Intertank',
                  'Instrument unit':'Deep checks','Roll band':'Deep checks','Collar':'Shoulder'})):
        for ob in parent.children:
            name=_label(ob)
            if name not in choices: continue
            for i,slot in enumerate(ob.material_slots):
                _assign(ob,st.m['Deep checks' if slot.material.name==st.prefix+'Roll' else choices[name]],i)
            if name in ('Thrust skirt','Intertank','Aft skirt','Forward skirt','Crossbelt','Flange'):
                _rib_returns(st,ob)
    for ob in st.adapter.children_recursive:
        if _label(ob)=='SLA panel':
            _assign(ob,st.m['Shoulder'])
        elif _label(ob)=='Joint':
            _assign(ob,st.m['Cut face'])


def _corners(x,y,r,start,end,n=4):
    return [(x+r*cos(a),y+r*sin(a)) for a in
            (radians(start+(end-start)*i/n) for i in range(n+1))]


def _round_s():
    """The lower stage has rounder signwriter's curves than S-II, L10."""
    path=[(.348,.765)]
    def cubic(b,c,d):
        a=path[-1]
        for i in range(1,7):
            t=i/6
            u=1-t
            path.append(tuple(u*u*u*a[k]+3*u*u*t*b[k]+3*u*t*t*c[k]+t*t*t*d[k]
                              for k in (0,1)))
    cubic((.32,.935),(.16,1.),(-.017,1.))
    cubic((-.227,1.),(-.355,.89),(-.355,.729))
    cubic((-.355,.38),(.186,.516),(.186,.287))
    cubic((.186,.214),(.116,.164),(-.014,.164))
    cubic((-.121,.164),(-.188,.216),(-.213,.310))
    path.append((-.372,.264))
    cubic((-.334,.093),(-.231,0),(-.012,0))
    cubic((.19,0),(.365,.098),(.365,.295))
    cubic((.365,.65),(-.179,.532),(-.179,.737))
    cubic((-.179,.807),(-.104,.848),(-.011,.848))
    cubic((.089,.848),(.148,.81),(.179,.732))
    return [path]


def _outlines(letter,low):
    """Unit height outlines of the existing legends. L10 and L11 show
    the different corner radii on the two drums, especially U, D and S."""
    c=_corners
    w=STROKE_SIC if low else STROKE_SII
    x=.343
    if letter=='U':
        x=.384 if low else .342
        r=.37 if low else .197
        n=8 if low else 4
        return [[(-x,1)]+c(-x+r,r,r,180,270,n)+c(x-r,r,r,270,360,n)+
                [(x,1),(x-w,1)]+c(x-r,r,r-w,0,-90,n)+
                c(-x+r,r,r-w,270,180,n)+[(-x+w,1)]]
    if letter=='N':
        return [[(-x,0),(-x+w,0),(-x+w,.692),(x-w+.013,0),(x,0),
                 (x,1),(x-w,1),(x-w,.312),(-x+w-.013,1),(-x,1)]]
    if letter=='I':
        return [[(-w/2,0),(w/2,0),(w/2,1),(-w/2,1)]]
    if letter=='T':
        return [[(-w/2,0),(w/2,0),(w/2,1-w),(x,1-w),(x,1),
                 (-x,1),(-x,1-w),(-w/2,1-w)]]
    if letter=='E':
        return [[(-x,0),(x,0),(x,w),(-x+w,w),(-x+w,.519-.5*w),
                 (x-.078,.519-.5*w),(x-.078,.519+.5*w),(-x+w,.519+.5*w),
                 (-x+w,1-w),(x,1-w),(x,1),(-x,1)]]
    if letter=='D':
        r=.213
        def loop(d):
            return [(-x+d,d)]+c(x-r,r,r-d,270,360)+c(x-r,1-r,r-d,0,90)+[(-x+d,1-d)]
        return [loop(0),list(reversed(loop(w)))]
    if letter=='S':
        if low: return _round_s()
        r=.193
        cap=.266
        b=.5-w*.5+r
        t=1-b
        return [[(x,1-cap)]+c(x-r,1-r,r,0,90)+c(-x+r,1-r,r,90,180)+
                c(-x+r,b,r,180,270)+c(x-r,t,r-w,90,0)+c(x-r,r,r-w,0,-90)+
                c(-x+r,r,r-w,270,180)+[(-x+w,cap),(-x,cap)]+
                c(-x+r,r,r,180,270)+c(x-r,r,r,270,360)+c(x-r,t,r,0,90)+
                c(-x+r,b,r-w,270,180)+c(-x+r,1-r,r-w,180,90)+
                c(x-r,1-r,r-w,90,0)+[(x-w,1-cap)]]
    if letter=='A':
        x=.379 if low else .368
        b=.251
        tip=w*.595
        t=x-(x-tip)*b-w
        return [[(-x,0),(-x+w,0),(-t,b),(t,b),(x-w,0),(x,0),(tip,1),(-tip,1)],
                [(-.098,b+w),(.0,.748),(.098,b+w)]]
    raise ValueError(letter)


def _split(shape,axis,v):
    """Clip one convex paint polygon at a tank facet or turned edge."""
    a=shape[-1]
    left,right=[],[]
    for b in shape:
        if (a[axis]-v)*(b[axis]-v)<0:
            t=(v-a[axis])/(b[axis]-a[axis])
            p=tuple(x+t*(y-x) for x,y in zip(a,b))
            left.append(p)
            right.append(p)
        if b[axis]<=v: left.append(b)
        if b[axis]>=v: right.append(b)
        a=b
    return [p for p in (left,right) if len(p)>=3]


def _transfer(batch,ob,low):
    """Developed arc length and height on the same facets as saturn.skin.
    Split the paint where it crosses a weld to prevent floating edges and
    raised letters throwing shadows. No camera-space projection."""
    h=ob.data.size*.71
    a=atan2(ob.location.y,ob.location.x)
    z=ob.location.z
    contours=[[Vector((x*h,(y-.5)*h,0.)) for x,y in loop]
              for loop in _outlines(ob.data.body,low)]
    tris=tessellate_polygon(contours)
    pts=[tuple(p.xy) for group in contours for p in group]
    faces=[[pts[i] for i in tri] for tri in tris]
    # Break along generatrices, then across any turned part of a joint.
    step=tau/BARREL_SEGMENTS
    for i in range(-3,4):
        cut=i*step*MAIN_RADIUS
        if abs(cut)<.4*h:
            faces=[f for face in faces for f in _split(face,0,cut)]
    joints,width,rise=((13.56,16.89),.026,.008) if low else (
        tuple(50.38+j*1.65 for j in range(9)),.028,.009)
    y=min(joints,key=lambda j:abs(j-z))-z
    flat=width*(.5-.27)
    edge=flat+rise/1.8
    for cut in (y-edge,y-flat,y+flat,y+edge):
        if abs(cut)<.5*h:
            faces=[f for face in faces for f in _split(face,1,cut)]
    # A little separation above the enamel for the long-lens ray origin.
    index={}
    def vertex(x,dz):
        k=round(x,7),round(dz,7)
        if k not in index:
            turn=max(0.,min(rise,1.8*(edge-abs(dz-y))))
            r=MAIN_RADIUS+turn+PRINT_FILM
            t=x/MAIN_RADIUS
            r*=cos(step/2)/cos(t%step-step/2)
            index[k]=len(batch.v)
            batch.v.append(_point(r,a+t,z+dz))
        return index[k]
    for face in faces:
        area=sum(x*v-y*u for (x,y),(u,v) in zip(face,face[1:]+face[:1]))
        if abs(area)<1.e-8: continue
        if area<0: face.reverse()
        corners=list(dict.fromkeys(vertex(*p) for p in face))
        if len(corners)>2:
            batch.face('Legend',*corners)


def _legends(st):
    # Re-seat only the visible paint. The same 60 bodies provide the
    # spelling, grouping, register, station and height. Keep the source
    # objects and all of their parent transforms in the file.
    flat=[]
    for par,low,label in ((st.low,True,'S-IC'),(st.mid,False,'S-II')):
        b=_Batch(st,par,label+' wrapped legends')
        for ob in _members(par,'Ink'):
            _transfer(b,ob,low)
            flat.append(ob)
        painted=b.flush()
        mesh=painted.data
        mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
        mesh.normals_split_custom_set_from_vertices(
            [Vector((x,y,0)).normalized() for x,y,z in b.v])
    for ob in flat:
        ob.hide_render=True
        ob.hide_set(True)


def _joints(st):
    # The separation flanges already have rolled edges, bolts and relief.
    # Expose a narrow gasket just under them, then change the return finish.
    for j,par in enumerate((st.low,st.mid,st.high)):
        b=_Batch(st,par,_label(par)+' flanges')
        for idx in (2*j,2*j+1):
            rad,z,bore,n=FOOT_BANDS[idx]
            section=((bore,-.038),(rad-.002,-.03),(rad,-.006),
                     (rad+.003,.006),(bore,.012))
            b.sweep(('Bed','Bed','Ring','Ring'),
                    [[_point(r,tau*k/n,z+h) for k in range(n)] for r,h in section])
            if idx in RUBBED_RINGS:
                # Short burnished and discoloured portions along the outer
                # arris of a rolled lip, interrupted at the tool marks.
                for i in range(17):
                    a=st.rng.uniform(-pi,pi)
                    w=st.rng.uniform(.021,.20)
                    h=st.rng.uniform(.009,.028)
                    b.arc('Nickel tabs' if i%3 else 'Rubbing',z-h,z+.004,
                          rad+.003,a,w,10,r2=rad+.005)
        b.flush()


def _taper(st):
    """L11. Folded stringer caps follow the taper all the way from S-II.
    Match the two actual taper profiles and their 3 of 8 painted sectors.
    The closing side of each section sits just inside the smooth skin."""
    b=_Batch(st,st.mid,'Taper flutes')
    for j in range(TAPER_RIBS):
        black=4 <= j*SECTOR_STEPS//TAPER_RIBS < 7
        top='Shoulder' if j%LAP_INTERVAL else 'Rolled ivory'
        white=('Flute shadows',top,'Flute shadows','Shoulder')
        dark=('Black returns','Deep checks','Black returns','Deep checks')
        section=[]
        for z,r in TAPER_PROFILE:
            section.append([_point(r+dr,tau*(j+dt)/TAPER_RIBS,z)
                       for dt,dr in ((.07,-.003),(.20,.024),(.43,.024),(.56,-.003))])
        b.sweep((dark if black else white,white),section,
                ('Black returns' if black else 'Enamel edge','Enamel edge'))
    # Small flange, outlet, collar below the S-IVB skirt.
    z=base.TAPER[1]
    b.arc('Bed',z-.132,z-.091,UPPER_RADIUS+.061,r2=UPPER_RADIUS+.048,n=TAPER_RIBS)
    for i in range(4):
        a=pi/4+i*pi/2
        outlet=Vector(_point(3.55,a,72.36))
        axis=(outlet-Vector(_point(3.597,a,72.197))).normalized()
        b.bush('Ring',outlet-axis*.027,outlet+axis*.006,.154,n=16)
        b.bush('Gasket',outlet+axis*.004,outlet+axis*.008,.123,n=16)
        foot=Vector(_point(4.256,a,70.02))
        # Two straps on each S-II retro case. Recessed at the sill.
        for t in (.13,.86):
            c=foot.lerp(outlet-axis*.168,t)
            b.bush('Enamel edge',c-.055*axis,c+.055*axis,.197,n=16)
            b.bush('Ring',c-.058*axis,c-.037*axis,.201,n=16)
        b.bush('Enamel edge',foot-.106*axis,foot+.012*axis,.114,n=16,r2=.19)
    b.flush()


def _iu(st):
    """Fluted skirt continues above the colour break. The instrument unit
    itself stays a smooth, separate piece; no added paint/registration marks."""
    b=_Batch(st,st.high,'Skirt above roll break')
    for j in range(IU_RIBS):
        # Terminate short of the rolled edge, bury feet under the skin.
        rings=[]
        for z in (83.411,base.IU[0]-.019):
            rings.append([_point(UPPER_RADIUS+dr,tau*(j+d)/IU_RIBS,z)
                         for d,dr in ((.0,-.004),(.12,.024),(.33,.024),(.45,-.004))])
        b.sweep([('Black returns','Deep checks','Black returns','Deep checks')],
                rings,('Deep checks','Black returns'))
    b.arc('Black returns',base.IU[0]+.035,base.IU[0]+.063,UPPER_RADIUS+.008)
    # Ivory access cover at the rim of the instrument band (L11, L13,
    # L23). Shallow curved plate with a lower latch; no extra markings.
    a=radians(-64.)
    z=base.IU[1]
    r=UPPER_RADIUS+.019
    for t,w,lo,hi,k in (('Gasket',.298,.86,.02,0),('Enamel edge',.289,.837,.025,.006),
                        ('Rolled ivory',.276,.81,.034,.011)):
        b.arc(t,z-lo,z-hi,r+k,a,w,26)
    b.box('Tooling',a,r+.02,z-.644,.023,.136,.137,'Cut face')
    b.box('Rubbing',a,r+.042,z-.597,.03,.151,.039)
    for d in (-1,1):
        b.box('Ring',a+d*.14,r+.022,z-.27,.044,.060,.213,'Rubbing')
    # The small white mounting plates under this rim are shared
    # hardware. Give their metal inserts a narrower highlight.
    for ob in _members(st.high,'IU aerial'):
        _assign(ob,st.m['Rubbing'])
    b.flush()


def _ullage(st):
    """Pair of outboard cases, fixed and unlit, between the APS modules."""
    b=_Batch(st,st.high,'S-IVB ullage')
    for az in ULLAGE:
        a=radians(az)
        rim=base.TAPER[1]
        # Polar positions at the centres of the nozzle end and forward plug.
        lo=Vector(_point(UPPER_RADIUS+.416,a,rim+.075))
        hi=Vector(_point(UPPER_RADIUS+.21,a,rim+1.153))
        axis=(hi-lo).normalized()
        b.bush('Rolled ivory',lo,hi,.148,n=20)
        b.bush('Touched in',hi-.004*axis,hi+.104*axis,.148,20,.083)
        b.bush('Rolled ivory',hi+.104*axis,hi+.125*axis,.083,16,.043)
        b.bush('Ring',lo-axis*.079,lo+axis*.009,.096,16,.15)
        b.bush('Enamel edge',lo-axis*.186,lo-axis*.071,.135,16,.089)
        b.bush('Gasket',lo-axis*.191,lo-axis*.184,.108,n=16)
        for t in (.237,.846):
            c=lo.lerp(hi,t)
            b.bush('Enamel edge',c-.048*axis,c+.048*axis,.161,n=16)
            r=c.xy.length
            b.box('Enamel edge',a,(r+UPPER_RADIUS-.07)*.5,c.z,
                   r-UPPER_RADIUS-.064,.151,.116)
            b.box('Ring',a,UPPER_RADIUS+.019,c.z,.056,.25,.189,'Wash marks')
    b.flush()


def _auxiliary(st):
    for i,unit in enumerate(_members(st.high,'Auxiliary unit')):
        b=_Batch(st,unit,'APS saddle '+str(i+1))
        _assign(_members(unit,'APS shroud')[0],st.m['Older batch'])
        _assign(_members(unit,'APS inset')[0],st.m['Rolled ivory'])
        # Blend the top of the casing into the barrel with a small raked
        # heel. The change in section can be seen against the sky in L11.
        b.sweep(('Enamel edge','Rolled ivory','Rolled ivory'),
            [[(r+off*w,y*.268,z) for off,y in
             ((-1,-.75),(.3,-1),(.88,-.71),(1,0),(.88,.71),(.3,1),(-1,.75))]
             for r,w,z in ((.12,.383,.641),(.123,.317,.878),(.039,.192,1.093),
                           (-.018,.042,1.204))],('Bed','Enamel edge'))
        b.box('Ring',0,.46,.714,.071,.373,.077,'Enamel edge')
        # The APS boxes already have attitude jets on both cheeks. Add
        # the glazing strips and the retaining clips at the inset edges.
        for d in (-1,1):
            y=d*.263
            b.patch('Enamel edge',(.543,y-.021,-.681),(.543,y+.021,-.681),
                    (.543,y+.021,.53),(.543,y-.021,.53))
            for z in (-.592,.462):
                b.bush('Tooling',(.537,y,z),(.562,y,z),.037,8)
                b.bush('Rubbing',(.559,y,z),(.579,y,z),.022,6)
            for z in (-.51,.513):
                # Shoes land on the existing ribbed barrel.
                b.patch('Ring',(.012,d*.397,z-.059),(.311,d*.397,z-.059),
                        (.311,d*.397,z+.059),(.012,d*.397,z+.059))
        for z in (-.61,.59):
            b.box('Bed',0,.058,z,.06,.87,.104,'Enamel edge')
        for z in (-.708,.557):
            b.box('Ring',0,.54,z,.018,.566,.038,'Enamel edge')
        b.flush()
    # The relief opens just east of the shared forward service plate. Stay
    # clear of the carrier and put the tip inside the existing source width.
    z=RELIEF_CENTRE[2]
    a=atan2(3.26,.739)
    foot=Vector(_point(UPPER_RADIUS+.037,a,z+.048))
    bend=Vector((.811,3.516,z+.022))
    lip=Vector((.916,3.578,z))
    axis=(lip-bend).normalized()
    b=_Batch(st,st.high,'S-IVB relief elbow')
    b.box('Tooling',a,UPPER_RADIUS+.018,z,.078,.311,.347,'Enamel edge')
    b.bush('Ring',foot,bend,.102,16)
    b.bush('Tooling',bend-axis*.046,lip,.106,16)
    b.bush('Rubbing',lip-axis*.035,lip+axis*.012,.117,16)
    b.bush('Gasket',lip+axis*.009,lip+axis*.015,.091,16)
    b.flush()


def _short_chases(st):
    """Insulated feed-line saddles and the raked tops of the short white
    S-II fairings in L10/11/23. Stay above the interstage release plane."""
    b=_Batch(st,st.mid,'S-II chase flashings')
    for i in range(4):
        a=i*pi/2
        # Shared conduit is .32 wide, crown R5.19. Local coordinates here
        # are radial and tangential distances on the stage.
        def p(r,y,z):
            return (r*cos(a)-y*sin(a),r*sin(a)+y*cos(a),z)
        def section(z,hw,r):
            return [p(rr,t*hw,z) for rr,t in
                    ((5.021,-1),(r-.043,-1),(r,-.793),
                     (r,.793),(r-.043,1),(5.021,1))]
        levels=[(base.RING[1]+.091,.180,5.103),(48.16,.23,5.24),
                (49.10,.23,5.24),(49.518,.229,5.231),(51.80,.22,5.231)]
        # Shared station 4 at 53 m terminates through the north chase.
        if i==1:
            levels.append((52.485,.178,5.196))
        else:
            levels.extend(((52.27,.213,5.230),(53.44,.176,5.213),
                           (53.998,.094,5.102),(54.36,.031,5.038)))
        b.sweep([('Enamel edge','Rolled ivory','Rolled ivory','Touched in',
                  'Enamel edge','Bed')]*(len(levels)-1),
                [section(*u) for u in levels],('Enamel edge','Enamel edge'))
        for z in SHORT_HOOPS:
            w=.239 if z<50. else .224
            r=5.249 if z<49.2 else 5.240
            b.sweep(('Flute shadows','Enamel edge','Ring'),
                    [section(z+dz,w+dw,r+dr) for dz,dw,dr in
                        ((-.063,-.008,-.01),(-.048,.003,.01),(.041,.003,.01),(.054,-.01,0))],
                    ('Enamel edge','Enamel edge'))
            # The adjacent run is on the far side of the chase.
            ang=a+.055
            b.bush('Enamel edge',_point(MAIN_RADIUS,ang,z-.038),_point(MAIN_RADIUS,ang,z+.038),
                   .115,n=12)
        for side in (-1,1):
            y=side*.152
            for z in (48.189,49.423,51.735):
                b.bush('Nickel tabs',p(5.227,y,z),p(5.265,y,z),.027,6)
    b.flush()


def _raised_run(b,az,z,span):
    """A lap that wraps the barrel. Lower face turns back onto the skin."""
    n=max(3,round(abs(span)*48))
    r=MAIN_RADIUS
    profile=((-0.039,-.002),(-.024,.027),(.012,.031),(.031,-.002))
    for mat,(dz,dr),(dh,dd) in zip(
            ('Flute shadows','Enamel edge','Touched in'),profile,profile[1:]):
        b.arc(mat,z+dz,z+dh,r+dr,az+.5*span,span,n,r2=r+dd)


def _tank_laps(st):
    """Stepped runs of lapped insulation on S-II. In L11 the lap
    ends short of the red legend. It follows the turned joint under the E,
    branches up, then returns toward the next conduit. Keep the plain fields."""
    b=_Batch(st,st.mid,'S-II tank laps')
    for bearing in LAP_AZ:
        a=radians(bearing)
        # The shared circumferential beads cross these two stations.
        z=60.28
        _raised_run(b,a,z,.697)
        _raised_run(b,a-.122,z,.118)
        _raised_run(b,a-.095,z+1.533,.098)
        def leg(t,lo,hi):
            profile=((-.036,-.001),(-.021,.031),(.014,.034),(.038,-.001))
            rings=[[_point(MAIN_RADIUS+dr,t+dt/MAIN_RADIUS,u) for dt,dr in profile]
                   for u in (lo,hi)]
            b.sweep([('Enamel edge','Touched in','Enamel edge','Older batch')],
                    rings,('Flute shadows','Enamel edge'))
        leg(a,z+.017,z+1.534)
        leg(a-.120,z+.011,z+.502)
        leg(a+.047,54.67,56.993)
        _raised_run(b,a-.663,56.98,.711)
        for h in (54.717,56.923,60.358,61.751):
            p=a if h>60 else a+.047
            b.box('Enamel edge',p,MAIN_RADIUS+.019,h,.046,.123,.064,'Touched in')
    # A recessed maintenance panel in a short interruption of the ribs just
    # under the taper. The lips seat on the flutes, and the cut edges read
    # cooler than the replacement cover. Locations estimated from L11.
    for bearing in PANEL_AZ:
        a=radians(bearing)
        z=base.TAPER[0]-.966
        r=MAIN_RADIUS+.026
        b.box('Enamel edge',a,r,z,.018,.526,.791,'Bed')
        b.box('Older batch',a,r+.011,z+.004,.018,.495,.76,'Rolled ivory')
        b.box('Ring',a,r+.025,z+.082,.017,.273,.078,'Wash marks')
        for side in (-1,1):
            t=a+side*.038
            b.box('Enamel edge',t,r+.021,z-.19,.038,.074,.192,'Older batch')
            for h in (z-.306,z+.299):
                b.bush('Tooling',_point(r+.021,t,h),_point(r+.033,t,h),.026,8)
    b.flush()


def _repairs(st):
    b=_Batch(st,st.mid,'Small enamel repairs')
    for j,(az,z,w,h) in enumerate(REPAIRS):
        a=radians(az)
        r=MAIN_RADIUS+.002
        b.arc('Touched in' if j!=1 else 'Older batch',z,z+h,r,a,w/r,12)
        b.arc('Enamel edge',z-.011,z,r,a+.002,.91*w/r,12)
    b.flush()


def _raceways(st):
    for i,az in enumerate(CHASE_DEG):
        chase=min(_members(st.low,'Conduit'),key=lambda ob:abs(ob.rotation_euler.z-radians(az)))
        b=_Batch(st,chase,'Cable chase '+str(i+1))
        half=(.31,.205)[i]*.5
        for j,splice in enumerate(sorted(_members(chase,'Splice'),key=lambda ob:ob.location.z)):
            z=splice.location.z
            if z>base.FROST[0]-.1: continue
            _assign(splice,st.m['Ring' if j%3 else 'Rubbing'])
            # Little joggled fasteners over the standing edges of the strip.
            for side in (-1,1):
                y=side*half
                b.bush('Bed',(.132,y,z),(.171,y,z),.041,10)
                b.bush('Rubbing',(.17,y,z),(.186,y,z),.028,6)
                if j in (1,5,6):
                    b.patch('Enamel edge',(.109,y*1.012,z-.057),(.131,y*1.012,z-.26),
                            (.141,y*1.012,z-.061),(.137,y*1.012,z-.022))
            if j in (3,7):
                w=.058 if i else .082
                y=half*.45
                d=st.rng.uniform(.37,.82)
                b.patch('Wash marks',(.142,y-w*.37,z-d),(.142,y+w*.21,z-d*.86),
                        (.142,y+w*.46,z-.018),(.142,y-w*.63,z-.018))
        b.flush()


def _intertank(st):
    """L09/10. The little tied feet interrupt the tops and bottoms of
    the long vertical stringers. No added structure above Z25.33."""
    b=_Batch(st,st.low,'Intertank rib feet')
    r=MAIN_RADIUS+.018
    pitch=tau/INTERTANK_FLUTES
    for j in range(INTERTANK_FLUTES):
        a=(j+.225)*pitch
        for k,(z0,z1) in enumerate(((18.779,18.914),(25.079,25.265))):
            dz=st.rng.uniform(-.007,.01)
            z=z0 if k else z1+dz
            mat='Flute shadows' if j%4 else 'Enamel edge'
            b.arc(mat,z0,z1+dz,r+.006,a,.503*pitch,1)
            b.arc('Older batch',z0+.015,z1-.015+dz,r+.008,a,.296*pitch,1)
            if j%2==0:
                b.arc('Ring',z-.018,z+.012,r+.0085,a,.407*pitch,1)
    for j in INTERTANK_PORTS:
        # Small flush fittings in the gaps as on the dry tank, L10.
        a=(j+.715)*pitch
        z=21.58
        b.bush('Enamel edge',_point(r-.032,a,z),_point(r+.027,a,z),.106,16)
        b.bush('Ring',_point(r+.025,a,z),_point(r+.039,a,z),.076,16)
        b.bush('Cut face',_point(r+.039,a,z),_point(r+.042,a,z),.053,12)
        b.arc('Wash marks',z-.225,z-.080,r-.027,a,.008,3)
    b.flush()


def _engines(st):
    for i in range(len(base.EXITS)):
        engine=base.root(st.prefix+'F1.'+str(i+1))
        for ob in _members(engine,'Quilt'):
            _assign(ob,st.m['Foil'])
        if i==len(FIN_IDS): continue
        # Compressed turned-under edge below the shoulder hoop. The
        # centre jacket retains the original quilt and welt pattern.
        b=_Batch(st,engine,'Jacket lip '+str(i+1))
        n=JACKET_SECTORS*8
        profile=((1.365,1.557),(1.388,1.588),(1.403,1.590),(1.423,1.573),(1.438,1.553))
        rings=[]
        for z,r in profile:
            ring=[]
            for j in range(n):
                # Draw the turn down at the vertical seams.
                pinch=max(0.,1.-min(j%8,8-j%8)*.45)
                dr=st.rng.uniform(-.003,.004)-.012*pinch
                dz=st.rng.uniform(-.006,.006)-.011*pinch
                ring.append(_point(r+dr,tau*j/n,z+dz))
            rings.append(ring)
        b.sweep(('Tooling','Foil','Foil','Bed'),rings)
        b.flush()


def _fin_root(st,par,letter):
    """The titanium faces step into the hotter trailing strip. Keep the
    chisel profile, tip, and the original fin letters at their datums."""
    b=_Batch(st,par,'Fin root '+letter)
    for d in (-1,1):
        # Back the painted ID field against the angled spar. The shared
        # patch itself sits on a tangent at a constant Y.
        for z in (5.795,6.645):
            b.patch('Enamel edge',(7.936,d*.03,z),(8.644,d*.03,z),
                    (8.644,d*.087,z),(7.936,d*.087,z))
        for x in (7.936,8.644):
            b.patch('Enamel edge',(x,d*.03,5.795),(x,d*.088,5.795),
                    (x,d*.088,6.645),(x,d*.03,6.645))
        # Lower skin lap. The foil return tapers to the fin tip.
        b.patch('Ring',(6.695,d*.117,5.138),(FIN_LAST_LAP,d*.109,5.138),
                (FIN_LAST_LAP,d*.057,5.372),(6.695,d*.103,5.372))
        for j in range(SPAR_STUDS):
            x=6.88+j*.306
            b.bush('Tooling',(x,d*.096,5.044),(x,d*.111,5.044),.034,8)
        # Tangent closure where the leading edge enters the fairing.
        b.patch('Tooling',(6.771,d*.143,5.445),(6.825,d*.121,5.497),
                (6.272,d*.071,7.952),(6.149,d*.064,8.307))
        b.patch('Nickel tabs',(6.772,d*.139,5.532),(6.934,d*.118,5.616),
                (6.405,d*.082,7.614),(6.316,d*.063,7.729))
        b.bush('Ring',(6.757,d*.097,5.623),(6.385,d*.067,7.448),.046,10)
    for ob in _members(par,'Letter'):
        data=ob.data.copy()
        data.name='STACK_'+ob.name[len(st.prefix):]
        data.offset=.012
        ob.data=data
    b.flush()


def _fairings(st):
    for i,letter in enumerate(FIN_IDS):
        par=base.root(st.prefix+'Fairing.'+letter)
        _assign(_members(par,'Fin.'+letter)[0],st.m['Fin skin'])
        _assign(_members(par,'Trailing strip')[0],st.m['Hot sheet'])
        for ob in _members(par,'Engine cowl'):
            if len(ob.material_slots)==2:
                _assign(ob,st.m['Deep checks'])
                _assign(ob,st.m['Rolled ivory'],1)
        b=_Batch(st,par,'Aft fairing '+letter)
        x=s.SV_F1_RING
        # Sector join lines around the heat-shield skirt. The skins
        # slope inboard by .316 from Z4.18 to Z5.52 (shared.shroud).
        def rad(z):
            return 2.44-(z-4.18)*.316/1.34
        for j in range(COWL_FOLDS):
            a=(j+.5)*pi/COWL_FOLDS-pi/2
            if j in (1,5,8):
                b.arc(('Cut face','Hot sheet','Bed')[(i+j)%3],4.215,5.385,rad(4.215)+.004,
                      a,pi/COWL_FOLDS-.018,12,r2=rad(5.385)+.004,x=x)
            t=a-pi/(2*COWL_FOLDS)
            b.arc('Nickel tabs' if j%3 else 'Tooling',4.198,5.399,rad(4.198)+.009,
                  t,.019,2,r2=rad(5.399)+.009,x=x)
            for z in (4.329,5.244):
                r=rad(z)
                b.bush('Rubbing',(x+(r+.004)*cos(t),(r+.004)*sin(t),z),
                       (x+(r+.029)*cos(t),(r+.029)*sin(t),z+.006),.037,6)
        b.arc('Gasket' if i in (2,3) else 'Bed',5.37,5.425,2.164,
              span=pi,n=80,r2=2.152,x=x)
        b.arc('Ring',4.189,4.222,2.442,span=pi,n=80,r2=2.434,x=x)
        # The paired retro blisters get narrow closed-out mouth surrounds.
        for d in (-1,1):
            p=Vector((5.59,d*.32,10.23))
            axis=Vector((-.05,0,.11)).normalized()
            b.bush('Tooling',p-.085*axis,p-.025*axis,.149,14)
            b.bush('Rubbing',p-.027*axis,p-.006*axis,.151,14)
            for z in (6.23,8.612):
                r=2.117-(z-5.5)*.867/3.82
                t=.59*d
                b.arc('Black returns' if d<0 else 'Enamel edge',z,z+.084,r+.004,
                      t,.791,23,r2=r-.015,x=x)
        b.flush()
        _fin_root(st,par,letter)


def _radiators(st):
    for ob in st.sm.children:
        label=_label(ob)
        if label.startswith('CSM.Sector ') or label=='CSM.Fairing sheet':
            grey=ob.material_slots[0].material.name.endswith('Anodized sheet')
            _assign(ob,st.m['Grey facet' if grey else 'Satin drum'])
        if label in ('CSM.Power radiator','CSM.Cabin radiator','CSM.Heat tube','CSM.Forward cell'):
            tile=st.rng.randrange(4)
            if label=='CSM.Cabin radiator':
                tile=3  # Shaded wells beneath the folds.
            _assign(ob,st.m['Tile'+str(tile)])
        if label in ('CSM.Tube edge','CSM.Cell shadow','CSM.Service hatch'):
            _assign(ob,st.m['Gasket'])
    # Arc angles here are expressed in local X/Y, to sit on the rotated SM.
    b=_Batch(st,st.sm,'Cabin and power radiator returns')
    for az in CABIN_BANKS:
        a=radians(az-90)
        for z in (.334,1.444):
            b.arc('Tooling',z-.015,z+.015,DRUM_RADIUS+.015,a,1.49,84)
        for d in (-1,1):
            b.arc('Ring',.334,1.45,DRUM_RADIUS+.023,a+d*.741,.012,2)
        for j in range(TUBE_COUNT):
            z=.368+.151*j
            # A folded sheet projects from the face of each of the seven
            # heat tubes. Slightly duller where it turns under.
            for dz,dr,dz2,dr2,mat in ((-.018,.011,.019,.044,'Radiator fold'),
                                     (.019,.044,.068,.040,'Tile'+str(j%4)),
                                     (.068,.040,.094,.011,'Enamel edge')):
                b.arc(mat,z+dz,z+dz2,DRUM_RADIUS+dr,a,TUBE_WIDTH,84,r2=DRUM_RADIUS+dr2)
            for d in (-1,1):
                b.box('Enamel edge',a+d*(TUBE_WIDTH/2),DRUM_RADIUS+.019,z+.037,
                       .044,.031,.097,'Tile1')
    for j in range(POWER_BANKS):
        a=(j+.25)*tau/POWER_BANKS-pi/2
        for d in (-1,1):
            b.arc('Tooling',3.989,4.535,1.986,a+d*.192,.01,2)
    b.flush()


def _hatches(st):
    b=_Batch(st,st.sm,'Hatch surround tool rubs')
    for i in TOOL_SITES:
        a=(i+.5)*pi/4-pi/2
        for z in (1.718,1.947):
            for j in range(3):
                t=a+.046+st.rng.uniform(-.008,.014)
                h=z+st.rng.uniform(-.022,.025)
                b.arc('Rubbing',h,h+.005,DRUM_RADIUS+.009,t,.023,j+2)
    b.flush()


def _bonnet(st):
    """Raised laps in glass cloth, an aft ring overlapping the drum and
    the four reinforced patches under the pyrotechnic escape-tower feet.
    Use the actual slope of the boost cover and leave the cone straight."""
    b=_Batch(st,st.cover,'Boost cover folds')
    def rad(z):
        return 1.994-(z-4.68)*.54
    # The thin seam in LOOK 04 comes from the turned-under return. Profile
    # is in CSM coordinates, measured from the service-module rim.
    for z,w in ((4.735,.044),(6.30,.078),(7.44,.041)):
        profile=((-w*.50,-.004),(-w*.31,.026),(w*.22,.029),(w*.59,-.004))
        b.sweep(('Back of rib','Enamel edge','Dry glass cloth'),
                [[_point(rad(z+h)+dr,tau*i/128,z+h) for i in range(128)]
                 for h,dr in profile])
    # A thin exposed alloy skirt and its fastened overlap strips.
    b.arc('Ring',4.552,4.595,1.999,n=128,r2=2.001)
    b.arc('Tooling',4.534,4.558,1.992,n=128,r2=1.998)
    for i in range(HEADER_FEET):
        a=i*tau/HEADER_FEET+pi/8
        for z in (4.762,6.27):
            r=rad(z)
            b.bush('Enamel edge',_point(r-.01,a,z-.013),
                   _point(r+.038,a,z+.012),.053,10)
        for side in (-1,1):
            z0,z1=4.807,6.243
            t=a+.018*side
            b.arc('Enamel edge',z0,z1,rad(z0)+.005,t,.014,2,r2=rad(z1)+.005)
    for i in range(COVER_BAYS):
        a=pi/4+i*pi/2
        z0=LEG_SILL-base.SM_BASE+.06
        z1=z0+.325
        # Gradually widen the local glass reinforcement towards the foot.
        for w,d,col in ((.161,.009,'Enamel edge'),(.12,.013,'Rolled ivory')):
            b.arc(col,z0,z1,rad(z0)+d,a,w*2.,12,r2=rad(z1)+d)
        for d in (-.124,.124):
            z=z0+.102
            b.bush('Ring',_point(rad(z),a+d,z),
                   _point(rad(z)+.028,a+d,z+.01),.033,8)
    b.flush()


def _escape_frame(st):
    """Keep air in every bay. Only the real intersections get collars."""
    b=_Batch(st,st.escape,'LES leg shoes and joint collars')
    def leg(i,z):
        return Vector(_point(1.03-(z-LEG_SILL)*.093,pi/4+i*pi/2,z))
    for i in range(COVER_BAYS):
        foot=leg(i,LEG_SILL+.085)
        shoulder=leg(i,LEG_SILL+.29)
        b.bush('Enamel edge',foot,shoulder,.103,12,.079)
        b.bush('Ring',leg(i,LEG_SILL+.287),leg(i,LEG_SILL+.319),.085,12)
        for z in TRUSS_NODES:
            b.bush('Legs',leg(i,z-.064),leg(i,z+.067),.073,12)
        for lo,hi in zip(TRUSS_NODES,TRUSS_NODES[1:]):
            # Intersections above mid-height because of the inward rake.
            ratio=leg(i,lo).xy.length/(leg(i,lo).xy.length+leg(i,hi).xy.length)
            c=leg(i,lo).lerp(leg(i+1,hi),ratio)
            dr=Vector(_point(.046,i*pi/2+pi/2,0))
            b.bush('Enamel edge',c-dr,c+dr,.061,8)
        top=leg(i,103.924)
        b.bush('Ring',top-Vector((0,0,.04)),top+Vector((0,0,.037)),.10,12)
    b.flush()


def _motor_details(st):
    """Collars, closeout covers on the flared skirt, and a narrow conduit.
    The split cap and its retrieval wire are already part of the tower."""
    b=_Batch(st,st.escape,'Escape motor joints')
    for j,z in enumerate(MOTOR_COUPLINGS):
        b.arc('Enamel edge' if j!=2 else 'Ring',z-.044,z-.02,.34,n=64)
    # Edge returns, no added hull over the open lattice.
    b.arc('Cut face',103.938,103.961,.808,n=80)
    b.arc('Ring',104.532,104.558,.354,n=72)
    def flare(z):
        return .809-(z-103.957)*(.809-.338)/.586
    for i in range(COVER_BAYS):
        a=pi/4+i*pi/2
        b.arc('Enamel edge',104.052,104.359,flare(104.052)+.006,
              a,.191,5,r2=flare(104.359)+.006)
        b.arc('Motor',104.083,104.337,flare(104.083)+.011,
              a,.123,4,r2=flare(104.337)+.011)
        b.bush('Tooling',_point(flare(104.412)-.003,a,104.412),
               _point(flare(104.412)+.024,a,104.433),.031,8)
    a=radians(-80.)
    b.bush('Enamel edge',_point(.329,a,104.576),_point(.329,a,109.78),.036,8)
    for z in MOTOR_COUPLINGS:
        b.bush('Rubbing',_point(.333,a,z-.016),_point(.333,a,z+.019),.04,8)
    b.flush()


def _adapter(st):
    """Hairline joins and the hinge blocks at the foot of the four
    spacecraft adapter panels. st.adapter is at the panel release plane."""
    b=_Batch(st,st.adapter,'Adapter joints')
    r=UPPER_RADIUS
    h=base.SM_BASE-s.SV_CUTS[3]
    def rad(z):
        return r-(r-DRUM_RADIUS)*z/h
    for i in range(4):
        a=pi/4+i*pi/2
        # A metal bed under the narrow separation joint.
        for side in (-1,1):
            lo,hi=.128,h-.183
            offsets=(.008,.042) if side>0 else (-.042,-.008)
            b.patch('Tooling',*(_point(rad(z)+.003,a+x/rad(z),z) for z,x in
                      ((lo,offsets[0]),(lo,offsets[1]),(hi,offsets[1]),(hi,offsets[0]))))
        for z in (.23,1.31,3.67,5.236,h-.289):
            b.arc('Nickel tabs',z,z+.078,rad(z)+.019,a,.076/rad(z),3,r2=rad(z+.078)+.018)
        # Two sprung latch ends flank each hinge axis.
        for d in (-1,1):
            mid=i*pi/2+d*.24
            b.arc('Bed',.022,.38,r+.009,mid,.075,7,r2=rad(.38)+.01)
            b.arc('Rolled ivory',.071,.367,r+.011,mid,.061,6,r2=rad(.367)+.015)
            b.bush('Rubbing',_point(r+.027,mid-.041,.051),
                   _point(r+.027,mid+.041,.051),.042,n=10)
        b.box('Enamel edge',i*pi/2,r+.021,.127,.119,.205,.204,'Touched in')
        # Shallow flush inspection covers and raised latches by the feet
        # of the adapter doors. Shadow is just the seam under the cover.
        if i in (0,2):
            for off,z,rr in ((-.343,h-.693,.159),(-.368,.596,.128)):
                t=i*pi/2+off
                p=Vector(_point(rad(z),t,z))
                normal=Vector((cos(t),sin(t),(r-DRUM_RADIUS)/h)).normalized()
                b.bush('Bed',p-normal*.01,p+normal*.012,rr,24)
                b.bush('Tooling',p+normal*.009,p+normal*.019,rr*.908,24)
                b.bush('Touched in',p+normal*.016,p+normal*.022,rr*.741,24)
                for sgn in (-1,1):
                    q=p+normal*.022+Vector((-sin(t),cos(t),0))*sgn*(rr*.79)
                    b.bush('Rubbing',q-normal*.006,q+normal*.004,.012,6)
        for side in (-1,1):
            t=a+side*.049
            b.arc('Tooling',h-.83,h-.637,rad(h-.83)+.009,t,.061,6,
                  r2=rad(h-.637)+.009)
            b.arc('Older batch',h-.8,h-.653,rad(h-.8)+.014,t,.049,6,
                  r2=rad(h-.653)+.014)
            b.arc('Enamel edge',.518,.744,rad(.518)+.007,t,.068,8,
                  r2=rad(.744)+.007)
            b.arc('Shoulder',.543,.726,rad(.543)+.012,t,.057,7,
                  r2=rad(.726)+.012)
    b.arc('Ring',h-.115,h-.051,rad(h-.115)+.013,r2=rad(h-.051)+.014)
    b.flush()


def _escape(st):
    # Four crossed bays over the white fibreglass. Preserve the thin legs
    # and dark LES outlets, all shared tapers and the Q-ball at base.TIP.
    for ob in st.escape.children:
        name=_label(ob)
        if name in ('Girt','Truss','Longeron'):
            _assign(ob,st.m['Legs'])
        elif name in ('Escape motor','Ball cone','Nozzle fairing'):
            _assign(ob,st.m['Motor'])
        elif name=='LES nozzle':
            _assign(ob,st.m['Hot sheet'])
    for ob in _members(st.cover,'CSM.Boost protection'):
        _assign(ob,st.m['Dry glass cloth'])
    _bonnet(st)
    _escape_frame(st)
    _motor_details(st)


def build():
    st=_Stack()
    _enamels(st)
    _factory_panels(st)
    _rolled_finish(st)
    _joints(st)
    _taper(st)
    _iu(st)
    _adapter(st)
    _short_chases(st)
    _tank_laps(st)
    _ullage(st)
    _auxiliary(st)
    _repairs(st)
    _raceways(st)
    _intertank(st)
    _engines(st)
    _fairings(st)
    _radiators(st)
    _hatches(st)
    _escape(st)
    _legends(st)
