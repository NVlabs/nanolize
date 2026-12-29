"""Concorde Chases the Sun | 001, 30 June 1973 | Blender 4.5 | no scene work on import.

All public builders take position in metres, XYZ rotation in radians and a unique prefix.
They return the parent Empty (or a Material for finish). All geometry is local.
concorde() looks down -X. x = distance aft from raised white tip, +Y starboard,
Z up from the main tube axis. At rest use position=(0,0,5.15). Example:
    import shared
    jet = shared.concorde((0,0,5.15), prefix='Gando', state='park')
    # in flight, about local origin; set location to put mains / camera where needed
    jet2 = shared.concorde(prefix='Transit',state='cruise')
Local assemblies and materials are independent between calls. Use a short prefix.
This is an exterior, with opaque reflective glazing. Place aircraft mounts just
outside. For the separate cabin use crown(...,interior=True) under an open roof.
"""
import math
import bpy
from mathutils import Vector, Matrix

# All strings here are sRGB, converted once inside finish().
ENAMEL = '#E9E9E1'
TEST_RED = '#A31D32'
FIN_BLUE = '#172E55'
INK = '#141820'
UMBER = '#302623'
LAGOON = '#96D6D6'
COPPER = '#DC8754'
AMBER = '#FFBC68'
PALETTE = dict(enamel=ENAMEL, test_red=TEST_RED, fin_blue=FIN_BLUE, ink=INK,
               umber=UMBER, lagoon=LAGOON, copper=COPPER, amber=AMBER)
LENGTH, SPAN, HEIGHT = 56.24, 25.56, 12.11
DIAMETER, BORE, HEADROOM = 2.88, 2.63, 1.96
GROUND, PROBE = -5.15, 1.0
NOSE_JOINT, MAIN_X, MAIN_TRACK, WHEELBASE = 5.5, 35., 7.68, 17.05
WINDOW_W, WINDOW_H = .18, .26
WINDOW_Z, WINDOW_R = .327, .068
# Indices in the 42-place row count from zero on both sides of the cabin.
WINDOW_X = tuple(13.885+k*.533 for k in
                (0,2,3,4,5,6,7,8,9,10,11,12,13,16,17,18,19,20,21,22,23,24,26,27,
                 28,29,30,31,32,33,34,35,36,37,38,39,41,43,45,48,50,52))
PLUGS = (0,7,15,21,26,33,36,39)
STRIPE_H = .62
CROWN_X = (33.,35.5,38.,41.5)
PORT_D = (.12,.10,.136,.12)
SUN_DEG, MOON_RATIO = .524, 1.0785
MOON_DEG = SUN_DEG * MOON_RATIO
FLIGHT_LOOM_D, TEST_LEAD_D = .022, .009
WING_MOUNT = (37.87,1.47,.40)
WING_AFT_DEG, WING_DOWN_DEG, WING_LENS_MM = 23.,7.5,50.
# The G/H common wing mount: for a level horizon at trim use
#     camera.location = jet.matrix_world @ Vector(WING_MOUNT)
#     a, d = map(math.radians,(WING_AFT_DEG,WING_DOWN_DEG))
#     ray = jet.matrix_world.to_3x3() @ Vector((math.sin(a),math.cos(a),-math.tan(d)))
#     camera.rotation_euler = ray.to_track_quat('-Z','Y').to_euler()
#     camera.data.sensor_width, camera.data.lens = 36, WING_LENS_MM
# Call bpy.context.view_layer.update() before reading the matrix.
# Camera in world coordinates for checking the G / H eclipse scale:
# O = jet.matrix_world @ Vector((34,0,0)) after view_layer.update().
# u = _bearing(49,83) in G, _bearing(297,74) in H.
# Q = (-u).to_track_quat('Z','Y')      # local axes right, zenith, toward lens
# (R,x,y,tx,ty,roll,lens) in metres/degrees/mm:
# G (660,9,14,6,-.5,-22,300)    H (2800,31,10,14,6,0,830)
# camera.location = O - R*u + Q @ Vector((x,y,0))
# aim = Vector((0,0,-1)).rotation_difference(Vector((tx-x,ty-y,-R)))
# camera.rotation_euler = (Q.to_matrix() @ aim.to_matrix() @
#                          Matrix.Rotation(math.radians(roll),3,'Z')).to_euler()
# The solar root stays camera.location + 100000*u, rotation Q, not camera roll.
# These check alignments are starting points. Leads choose their cameras.
EARTH_RADIUS = 6371000.

def _linear(s):
    v = [int(s[i:i+2],16)/255 for i in (1,3,5)]
    return tuple(a/12.92 if a<=.04045 else ((a+.055)/1.055)**2.4 for a in v)+(1.,)

# sRGB, roughness, metal, clear coat, self-emission.
_FINISHES = {
    'white': (ENAMEL,.276,.055,.56,0), 'red': (TEST_RED,.297,.06,.26,0),
    'navy': (FIN_BLUE,.29,.08,.24,0), 'ink': (INK,.35,.06,.09,0),
    'glass': ('#1D2C38',.115,.38,.55,0), 'alloy': ('#B2B6B8',.30,.84,.04,0),
    'steel': ('#616370',.33,.84,0,0), 'rubber': ('#222227',.69,0,0,0),
    'dark': ('#16161B',.45,.45,0,0), 'hot': ('#FF773D',.4,.25,0,.92),
    'seam': ('#8C8B88',.46,.22,0,0), 'greenlight': ('#31E8B8',.16,.2,.4,7),
    'redlight': ('#FF2027',.16,.2,.4,8), 'whitelight': ('#FFF1DB',.15,.2,.4,5),
    'lining': ('#DDD6C7',.52,0,0,0), 'rack': ('#899097',.41,.15,.1,0),
    'loom': ('#807D78',.46,0,.15,0), 'testlead': ('#C94D23',.41,0,.19,0),
    'chrome': ('#CCD3D9',.149,.94,.03,0),
    'well': ('#212126',.58,.18,0,0), 'quartz': ('#DFEFF9',.063,.015,.03,0),
    'silica': ('#E1F2F4',.063,.015,.03,0), 'zns': ('#F3EBD6',.063,.015,.03,0),
    'scorch': ('#4C423A',.54,.72,0,0), 'gasket': ('#424048',.57,.12,0,0), 'paper': ('#E9E1CE',.64,0,0,0),
}
def finish(key='white',prefix='001',*,lit=True,position=(0,0,0),rotation=(0,0,0)):
    """Return a NEW named finish, in scene-linear units. Keys in _FINISHES.
    Optional position and rotation offset the procedural roughness in object space."""
    col, rough, metal, coat, power = _FINISHES[key]
    m=bpy.data.materials.new(prefix+'.'+key)
    m.diffuse_color=_linear(col)
    m.use_nodes=True
    t=m.node_tree
    p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=m.diffuse_color
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.050 if key=='white' else .16
    if power:
        p.inputs['Emission Color'].default_value=m.diffuse_color
        p.inputs['Emission Strength'].default_value=power if lit else 0
    if key in ('hot','scorch'):
        # Soot variation and heat staining break up the grazing reflections.
        co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-1050,360)
        noise=t.nodes.new('ShaderNodeTexNoise'); noise.location=(-830,360)
        noise.inputs['Scale'].default_value=7.7 if power else 16.
        noise.inputs['Detail'].default_value=5.
        noise.inputs['Roughness'].default_value=.69
        t.links.new(co.outputs['Object'],noise.inputs[0])
        ramp=t.nodes.new('ShaderNodeValToRGB'); ramp.location=(-560,360)
        t.links.new(noise.outputs[0],ramp.inputs[0])
        a,c=ramp.color_ramp.elements
        a.position=.31; c.position=.71
        a.color=(.17,.025,.014,1) if power else (.018,.017,.023,1)
        c.color=(1.,.37,.091,1) if power else (.123,.079,.046,1)
        t.links.new(ramp.outputs[0],p.inputs['Emission Color' if power else 'Base Color'])
    if key in ('quartz','silica','zns'):
        # The spectra differ. A faint buff in the IR windows is interpretive.
        p.inputs['Transmission Weight'].default_value=.985
        p.inputs['IOR'].default_value={'quartz':1.54,'silica':1.46,'zns':2.33}[key]
        # Wipe arcs seen only where a bright source crosses the reflection.
        co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-1350,370)
        shift=t.nodes.new('ShaderNodeVectorMath'); shift.operation='ADD'
        shift.location=(-1140,370); shift.inputs[1].default_value=(.133,-.048,0)
        dist=t.nodes.new('ShaderNodeVectorMath'); dist.operation='LENGTH'
        dist.location=(-942,370)
        arc=t.nodes.new('ShaderNodeTexNoise'); arc.noise_dimensions='1D'
        arc.location=(-740,370)
        arc.inputs['Scale'].default_value=690.
        arc.inputs['Detail'].default_value=2.
        t.links.new(co.outputs['Object'],shift.inputs[0])
        t.links.new(shift.outputs[0],dist.inputs[0])
        t.links.new(dist.outputs['Value'],arc.inputs['W'])
        remap=t.nodes.new('ShaderNodeMapRange'); remap.location=(-448,370)
        remap.inputs['To Min'].default_value=.028
        remap.inputs['To Max'].default_value=.081
        t.links.new(arc.outputs['Fac'],remap.inputs[0])
        t.links.new(remap.outputs[0],p.inputs['Roughness'])
    if key in ('red','white','navy','steel','rubber','alloy','well'):
        co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-950,370)
        noise=t.nodes.new('ShaderNodeTexNoise'); noise.location=(-720,370)
        noise.inputs['Scale'].default_value=8 if key!='rubber' else 130
        noise.inputs['Detail'].default_value=4
        texture=co.outputs['Object']
        if any(position) or any(rotation):
            mapping=t.nodes.new('ShaderNodeMapping'); mapping.location=(-945,370)
            co.location=(-1150,370)
            mapping.inputs['Location'].default_value=position
            mapping.inputs['Rotation'].default_value=rotation
            t.links.new(texture,mapping.inputs['Vector'])
            texture=mapping.outputs['Vector']
        t.links.new(texture,noise.inputs['Vector'])
        remap=t.nodes.new('ShaderNodeMapRange'); remap.location=(-480,370)
        delta=.022 if key in ('white','red','navy') else .058
        remap.inputs['To Min'].default_value=rough-delta
        remap.inputs['To Max'].default_value=rough+delta
        t.links.new(noise.outputs['Fac'],remap.inputs[0])
        t.links.new(remap.outputs[0],p.inputs['Roughness'])
    return m

class _Build:
    """Local mesh helpers. No operators, selection or mode changes."""
    def __init__(self, prefix, position, rotation, name, lights=True, parent=None):
        self.prefix=prefix
        self.materials={}
        self.lights=lights
        self.root=None
        self.root=self.empty(name,position,parent)
        self.root.rotation_euler=rotation
    def mat(self,key):
        if not isinstance(key,str): return key
        if key not in self.materials:
            self.materials[key]=finish(key,self.prefix,lit=self.lights or not key.endswith('light'))
        return self.materials[key]
    def _add(self,name,data,parent):
        o=bpy.data.objects.new(self.prefix+'.'+name,data)
        bpy.context.collection.objects.link(o)
        o.parent=parent if parent is not None else self.root
        return o
    def empty(self,name,position=(0,0,0),parent=None):
        o=self._add(name,None,parent); o.location=position; o.empty_display_size=.2
        return o
    def mesh(self,name,verts,faces,mat,smooth=False,bevel=0,parent=None):
        m=bpy.data.meshes.new(self.prefix+'.'+name)
        m.from_pydata(verts,[],faces); m.update()
        if smooth:
            m.polygons.foreach_set('use_smooth',[True]*len(m.polygons))
        if mat is not None: m.materials.append(self.mat(mat))
        o=self._add(name,m,parent)
        if bevel>0:
            mod=o.modifiers.new(self.prefix+'.edge','BEVEL')
            mod.width=bevel; mod.segments=3; mod.limit_method='ANGLE'
            mod.harden_normals=True
        return o
    def box(self,name,centre,size,mat,bevel=0,parent=None):
        v=[(i*size[0]*.5,j*size[1]*.5,k*size[2]*.5) for k in (-1,1)
           for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
        f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
        o=self.mesh(name,v,f,mat,bevel=bevel,parent=parent); o.location=centre
        return o
    def rod(self,name,a,c,r,mat,n=16,r2=None,parent=None):
        d=Vector(c)-Vector(a)
        rr=r if r2 is None else r2
        v=[(w*math.cos(math.tau*i/n),w*math.sin(math.tau*i/n),z)
           for z,w in ((0,r),(d.length,rr)) for i in range(n)]
        f=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
        f.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
        o=self.mesh(name,v,f,mat,True,parent=parent)
        o.data.polygons[-1].use_smooth=False; o.data.polygons[-2].use_smooth=False
        o.location=a; o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
        return o
    def line(self,name,points,r,mat,cyclic=False,parent=None):
        cv=bpy.data.curves.new(self.prefix+'.'+name,'CURVE')
        cv.dimensions='3D'; cv.resolution_u=1; cv.bevel_depth=r; cv.bevel_resolution=2
        cv.use_fill_caps=True
        s=cv.splines.new('POLY'); s.points.add(len(points)-1)
        for p,pt in zip(s.points,points): p.co=(*pt,1.)
        s.use_cyclic_u=cyclic
        cv.materials.append(self.mat(mat))
        return self._add(name,cv,parent)

def _registration(b,name,place,width,height,mat='ink'):
    """One coat of paint on a curved skin. Slice the outlines across the
    stroke junctions so the W has sharp mitres without overlapping faces."""
    v=[]; f=[]
    def glyph(offset,points):
        levels=sorted(set(q for p,q in points))
        for y,z in zip(levels,levels[1:]):
            sides=[]
            for (u,a),(w,c) in zip(points,points[1:]+points[:1]):
                if min(a,c)<(y+z)*.5<max(a,c):
                    sides.append(tuple(offset+u+(w-u)*(t-a)/(c-a) for t in (y,z)))
            sides.sort(key=sum)
            for (l,L),(r,R) in zip(sides[::2],sides[1::2]):
                nx=max(1,math.ceil(max(r-l,R-L)*width/5/.045))
                ny=max(1,math.ceil((z-y)*height/.045))
                for j in range(ny+1):
                    t=j/ny
                    for i in range(nx+1):
                        x=(l+(r-l)*i/nx)*(1-t)+(L+(R-L)*i/nx)*t
                        v.append(place(x*width/5,(y+(z-y)*t)*height))
                        k=len(v)-1
                        if i and j:
                            q=(k-nx-2,k-nx-1,k,k-1)
                            if j==1 and abs(r-l)<1e-6: q=q[1:]
                            if j==ny and abs(R-L)<1e-6: q=q[:-1]
                            f.append(q)
    glyph(0,[(0,0),(.15,0),(.15,.436),(.57,.436),(.57,.58),(.15,.58),
             (.15,.853),(.69,.853),(.69,1),(0,1)])
    glyph(.78,[(0,.419),(.36,.419),(.36,.56),(0,.56)])
    glyph(0,[(1.18,1),(1.33,1),(1.47,.304),(1.62,.83),(1.76,.83),(1.91,.304),
             (2.05,1),(2.20,1),(1.986,0),(1.845,0),(1.69,.54),(1.535,0),(1.394,0)])
    glyph(2.245,[(0,1),(.715,1),(.715,.853),(.43,.853),(.43,0),(.285,0),(.285,.853),(0,.853)])
    for x in (3.12,4.13):
        glyph(x,[(0,1),(.75,1),(.75,.72),(.604,.72),(.604,.854),(.146,.854),
                 (.146,.573),(.75,.573),(.75,0),(0,0),(0,.28),(.146,.28),
                 (.146,.146),(.604,.146),(.604,.427),(0,.427)])
    return b.mesh(name,v,f,mat)


def _flush_heads(b,tag,items,finish='alloy'):
    """A row of recessed screw heads, turned lips and slots in two small meshes.
    Each tuple is the panel point, normal and counterbore radius in metres."""
    from math import sin,cos,tau
    v,f,dark,edges=[],[],[],[]
    n=20
    for i,(centre,normal,r) in enumerate(items):
        z=Vector(normal).normalized()
        x=z.orthogonal().normalized()
        y=z.cross(x)
        origin=Vector(centre)
        def p(a,c,h):
            return tuple(origin + r*(a*x+c*y+h*z))
        def ring(verts,faces,profile):
            for j,(radius,height) in enumerate(profile):
                k=len(verts)
                verts.extend(p(radius*cos(tau*t/n),radius*sin(tau*t/n),height) for t in range(n))
                if j:
                    for u in range(n):
                        q=k+(u+1)%n
                        faces.append((k+u-n,q-n,q,k+u))
            if profile[-1][0]<.76: faces.append(tuple(range(k,k+n)))
        ring(dark,edges,[(1.,-.13),(.97,.022),(.81,.045),(.64,.05)])
        ring(v,f,[(.85,.018),(.852,.055),(.814,.109),(.736,.141)])
        a=1.324+2.405*i+.6*cos(i*5.123)
        k=len(dark)
        for u,w in ((-.68,-.092),(.68,-.092),(.68,.092),(-.68,.092)):
            dark.append(p(u*cos(a)-w*sin(a),w*cos(a)+u*sin(a),.153))
        edges.append(tuple(range(k,k+4)))
    b.mesh(tag+'.Heads',v,f,finish)
    b.mesh(tag+'.Slots',dark,edges,'dark')


# --- Flush experimental glazing and the inside of the crown ---
CLOVER_OFFSET, CLOVER_CENTRE = .090, .032
LINER_Z, FLOOR_Z = 1.24, -.72
WELL_D = (.48, .70, .48, .48)

def _ringmesh(b, name, x, y, profile, mat, n=80, smooth=True):
    """Surface of revolution, following (radius,z)."""
    v = [(x+r*math.cos(i*math.tau/n), y+r*math.sin(i*math.tau/n), z)
         for r,z in profile for i in range(n)]
    faces = []
    for k in range(0,len(v)-n,n):
        for i in range(n):
            a,c=k+i,k+(i+1)%n
            faces.append((a,c,c+n,a+n))
    return b.mesh(name,v,faces,mat,smooth)

def _ports(b,interior):
    from mathutils.geometry import tessellate_polygon
    from math import sin,cos,tau
    for idx,(x,d) in enumerate(zip(CROWN_X,PORT_D)):
        tag=('QMC.','IR.','IAP.','LANL.')[idx]
        clover=idx==1
        optical=('quartz','zns','silica','silica')[idx]
        holes=[(x,0,d*.5)]
        if clover:
            holes=[(x+a*CLOVER_OFFSET,c*CLOVER_OFFSET,d*.5)
                   for a,c in ((1,0),(0,1),(-1,0),(0,-1))]
            holes.append((x,0,CLOVER_CENTRE/2))
        if interior:
            # Black conical reveal from the ceiling trim to an open retaining plate.
            ro=WELL_D[idx]/2
            ri=.174 if clover else .099
            _ringmesh(b,tag+'Baffle',x,0,[(ro,1.249),(ro,1.235),(ro-.004,1.232),
                (ro-.020,1.232),(ro-.025,1.234),(ri+.039,1.305),(ri+.016,1.322),
                (ri+.011,1.323),(ri+.010,1.331),(ri+.013,1.336),
                (ri,1.338),(ri-.004,1.347),(ri-.004,1.388)],'well',112)
            _ringmesh(b,tag+'Seat',x,0,[(ri+.012,1.33),(ri+.006,1.33),
                (ri+.003,1.332),(ri+.003,1.336)],'gasket',96)
            # Eight recessed metallic screws and their darker sockets.
            for i in range(8):
                a=tau*(i+.5)/8
                px,py=x+(ri+.024)*cos(a),(ri+.024)*sin(a)
                b.rod(tag+'Countersink',(px,py,1.311),(px,py,1.320),.007,'dark',24)
                b.rod(tag+'Head',(px,py,1.314),(px,py,1.309),.0054,'alloy',20,.0049)
                b.rod(tag+'Driver',(px,py,1.3092),(px,py,1.3088),.002,'steel',6)
            for s in (-1,1):
                b.box(tag+'Tab',(x+s*(ro-.016),0,1.230),(.043,.088,.010),'steel',.002)
            def path(u,v,r,n):
                return [Vector((u+r*cos(tau*j/n),v+r*sin(tau*j/n),0)) for j in range(n)]
            loops=[path(x,0,ri,128)]+[path(u,v,r,64)[::-1] for u,v,r in holes]
            faces=tessellate_polygon(loops)
            b.mesh(tag+'PressureFrame',[(p.x,p.y,1.37) for loop in loops for p in loop],
                   [f[::-1] for f in faces],'well')
            if clover:
                # Thin, four-armed retaining plate seen from inside on 001.
                r=.062
                quarter=[(.090+r*cos(tau*i/72),r*sin(tau*i/72)) for i in range(19)]
                quarter.extend((.084+.022*cos(tau*i/40),.084+.022*sin(tau*i/40))
                               for i in range(30,19,-1))
                quarter.extend((r*cos(tau*i/72),.090+r*sin(tau*i/72)) for i in range(18))
                edge=[]
                for k in range(4):
                    edge.extend(quarter)
                    quarter=[(-c,a) for a,c in quarter]
                loops[0]=[Vector((x+u,v,0)) for u,v in edge]
                faces=tessellate_polygon(loops)
                b.mesh(tag+'Cross',[(p.x,p.y,1.367) for loop in loops for p in loop],
                       [f[::-1] for f in faces],'dark')
                b.line(tag+'Clover.lip',[(x+u,v,1.3666) for u,v in edge],.00058,'steel',True)
                _flush_heads(b,tag+'Cross', [((x+a*.025,c*.025,1.367),(0,0,-1),.0032)
                    for a in (-1,1) for c in (-1,1)],'steel')
        for k,(u,v,r) in enumerate(holes):
            if interior:
                dz=.004 if r<.03 else .010
                _ringmesh(b,tag+'Ferrule',u,v,[(r+dz,1.371),(r+dz,1.364),
                    (r+dz-.001,1.362),(r+.001,1.362),(r,1.364),(r,1.381)],'dark',80)
                if r>.03:
                    for j in range(6):
                        a=tau*(j+.5)/6
                        px,py=u+(r+.005)*cos(a),v+(r+.005)*sin(a)
                        b.rod(tag+'Pin',(px,py,1.3625),(px,py,1.3605),.0026,'steel',8)
                b.rod(tag+'Optic',(u,v,1.380),(u,v,1.392),r+.001,optical,96)
            else:
                # Local tangent planes buried in the white tube under each seal.
                z=math.sqrt(1.44**2-v*v)
                normal=Vector((0,v/1.44,z/1.44))
                pt=Vector((u,v,z))
                def disc(label,lo,hi,rad,mat,n=72):
                    return b.rod(tag+label,pt+lo*normal,pt+hi*normal,rad,mat,n)
                dr=.009 if r>.03 else .003
                collar=_ringmesh(b,tag+'Retainer',0.,0.,[
                    (r+dr,-.005),(r+dr,.0008),(r+dr-.00034,.00137),
                    (r+dr-.00082,.00171),(r+dr-.0011,.0018),(r+dr*.50,.0018),
                    (r+.42*dr,.00155),(r+.40*dr,.001),(r+.40*dr,-.003)],'alloy',112)
                collar.location=pt
                collar.rotation_euler=normal.to_track_quat('Z','Y').to_euler()
                disc('Packing',.0015,.0020,r+.45*dr,'gasket')
                disc('Backing',.0019,.0022,r,'glass')
                disc('Pane',.0023,.0036,r,optical,96)
                if r>.03:
                    screws=[]
                    for j in range(8):
                        a=tau*(j+.5)/8
                        p=pt+Vector((cos(a),normal.z*sin(a),-normal.y*sin(a)))*(r+.0061)
                        screws.append((p+.0018*normal,normal,.00170))
                    _flush_heads(b,tag+'Retainer',screws,'chrome')
    if not interior:
        for x in (39.13,40.19):
            b.box('Crown.access',(x,0,1.433),(.297,.29,.019),'seam',.006)
            b.box('Crown.lid',(x,0,1.441),(.283,.275,.004),'alloy' if x<40 else 'white',.001)

def crown(position=(0,0,0),rotation=(0,0,0),prefix='Crown',interior=True):
    """Four units in aircraft coordinates, same root as concorde(). Includes glazing.
    Inside: ceiling z=1.24, floor −.72. Leave circular cutouts of WELL_D minus .02
    in your liner at CROWN_X. Exterior trim already included in concorde()."""
    b=_Build(prefix,position,rotation,'Crown')
    _ports(b,interior)
    return b.root

# --- Pressure body, forebody, marking templates and tail ---
# Station x, half-breadth, keel and upper contour. The drooped nose is a
# distinct loft forward of a fixed flight deck. The 1973 opaque shield
# and the bare front windscreens have different openings and silhouettes.
_BODY = (
    (0.,.016,-.927,-.895),(.38,.102,-.960,-.759),(1.5,.349,-1.066,-.402),
    (2.25,.506,-1.115,-.169),(3.62,.757,-1.214,.215),(4.65,.917,-1.266,.463),
    (5.50,1.019,-1.300,.655),(6.60,1.123,-1.338,.871),
    (8.,1.238,-1.371,1.074),(10.,1.344,-1.404,1.264),
    (13.,1.417,-1.432,1.396),(16.,1.44,-1.44,1.44),
    (43.,1.44,-1.44,1.44),(44.5,1.416,-1.42,1.433),
    (46.,1.353,-1.333,1.396),(47.5,1.246,-1.172,1.329),
    (49.,1.091,-.922,1.241),(51.,.827,-.513,1.083),
    (53.,.532,-.082,.912),(55.,.217,.33,.744),(56.24,.023,.587,.633))
_LOW = tuple((x,w,k,{2.25:-.205,3.62:.084,4.65:.226,5.5:.351,
                     6.6:.876}.get(x,t)) for x,w,k,t in _BODY)

def _hermite(rows,x):
    # Shape-preserving cubic interpolation using the local secant slopes.
    i=1
    while i<len(rows)-1 and rows[i][0]<x: i+=1
    a,c=rows[i-1],rows[i]
    p,q=rows[max(0,i-2)],rows[min(i+1,len(rows)-1)]
    dx=c[0]-a[0]; t=max(0.,min(1.,(x-a[0])/dx))
    def slope(a,c,j):
        return (c[j]-a[j])/(c[0]-a[0])
    def mean(u,v):
        return 2*u*v/(u+v) if u*v>0 else 0.
    out=[]
    for j in range(1,len(a)):
        d=slope(a,c,j)
        m=mean(slope(p,a,j),d) if p!=a else d
        n=mean(d,slope(c,q,j)) if c!=q else d
        out.append(a[j]+(c[j]-a[j])*t*t*(3-2*t)+dx*t*(t-1)*((m+n)*t-m))
    return out

def _perimeter(cx,cy,w,h,r,n=6):
    from math import sin,cos,pi
    return [(cx+sx*(w/2-r)+r*cos((k+i/n)*pi/2),
             cy+sy*(h/2-r)+r*sin((k+i/n)*pi/2))
            for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for i in range(n+1)]

def _tesspatch(b,name,fn,nu,nv,mat,side=1,smooth=True):
    v=[fn(i/nu,j/nv) for j in range(nv+1) for i in range(nu+1)]
    f=[(k,k+1,k+nu+2,k+nu+1)[::side] for j in range(nv)
       for k in range(j*(nu+1),j*(nu+1)+nu)]
    return b.mesh(name,v,f,mat,smooth)

def _belly(b,polar,gear):
    """Service panels as seen on 001 from below. Placement estimated from photos.
    Use developed distances across the keel, positive towards port."""
    from math import pi
    def at(x,q,d=.002):
        return polar(x,pi+q/1.44,d)
    # Flush ribbons conform to the transverse curvature even at the rear taper.
    batches={}
    def ribbon(key,outer,inner,d):
        verts,faces=batches.setdefault(key,([],[]))
        start=len(verts)
        for j,p in enumerate(outer):
            a,c=outer[(j+1)%len(outer)],inner[(j+1)%len(inner)]
            u,v=inner[j]
            n=max(1,math.ceil(math.hypot(a[0]-p[0],a[1]-p[1])/.052))
            for k in range(n):
                t=k/n
                verts.extend((at(p[0]+t*(a[0]-p[0]),p[1]+t*(a[1]-p[1]),d),
                              at(u+t*(c[0]-u),v+t*(c[1]-v),d)))
        for i in range(start,len(verts),2):
            j=i+2 if i+2<len(verts) else start
            faces.append((i,j,j+1,i+1))
    def panel(x,q,w,h,r,t,key,d=.002):
        ribbon(key,_perimeter(x,q,w,h,r),_perimeter(x,q,w-2*t,h-2*t,r-t),d)
    # Two dark-rimmed doors and a smaller cover just aft of the elevon hinge.
    for x,q,w,h,t in ((12.04,-.27,1.29,1.34,.102),(26.56,-.16,1.12,1.39,.091),
                      (46.33,.0,1.03,.92,.053)):
        panel(x,q,w,h,.193,t,'gasket')
        panel(x,q,w-.035,h-.035,.175,.009,'steel',.0028)
        for s in (-1,1):
            panel(x,q+s*.117,.245,.109,.040,.019,'steel',.003)
            for k in (-1,1):
                panel(x+k*.301,q+s*(h*.5-t-.045),.075,.039,.014,.010,'seam')
    for s in (-1,1):
        # Lines disappear into the wing fillets. Leave the nose-wheel bay clear.
        for start,end in ((8.2,11.15),(12.80,18.96),(19.08,45.75)):
            b.line('Keel.joint',[at(start+(end-start)*k/128,s*.96,.0007)
                                for k in range(129)],.0045,'seam')
        for x in (21.87,22.92,28.84,29.42,32.76,38.51,40.64,43.78):
            q=s*(.704 if x>23 else .329)
            panel(x,q,.136,.119,.055,.037,'steel')
        for x in (20.59,24.31,30.04,39.42,42.49):
            panel(x,s*.362,.432,.301,.064,.012,'seam')
        for j in range(6):
            x,q=33.28+j*.073,s*.738
            b.line('Keel.slot',[at(x,q+k*.022,.001) for k in range(-4,5)],.011,'steel')
        if not gear:
            # Inboard ends of the closed undercarriage panels.
            panel(35.45,s*.514,2.49,.894,.101,.018,'steel')
    for key,(verts,faces) in batches.items():
        b.mesh('Keel.'+key,verts,faces,key,True)

def _loft(b,droop,gear):
    from math import sin,cos,pi,tau
    rows = _LOW if droop else _BODY
    def polar(x,t,d=0):
        w,k,h=_hermite(rows,x)
        return (x,(w+d)*sin(t),(k+h)*.5+((h-k)*.5+d)*cos(t))
    def side(x,z,s,d=0):
        w,k,h=_hermite(rows,x)
        v=(2*z-k-h)/(h-k)
        return (x,s*(d+w*math.sqrt(max(.0,1-v*v))),z)
    # Use one welded surface through the lower cheek. Close the sliding wedge
    # between the inclined radome and the fixed windscreen sill at each setting.
    pivot=Vector((NOSE_JOINT,0,-1.3))
    rot=Matrix.Rotation(-math.radians(droop),3,'Y')
    def nose(x,t,d=0):
        return tuple(pivot+rot@(Vector(polar(x,t,d))-pivot))
    def probe(x,z):
        return tuple(pivot+rot@(Vector((x,0,z))-pivot))
    n=160
    verts=[]; faces=[]
    def add_ring(x,fn):
        offset=len(verts)
        verts.extend(fn(x,j*tau/n) for j in range(n))
        if offset:
            for j in range(n):
                a=offset+j; c=offset+(j+1)%n
                faces.append((a-n,a,c,c-n))
    for i in range(59): add_ring(NOSE_JOINT*i/58,nose)
    if droop:
        # The bottom pivot lies exactly on the lower contour. Use a narrow
        # seam at the sill instead of coincident rows.
        add_ring(NOSE_JOINT+.002,polar)
    for x1,x2,steps in ((5.5,8,52),(8,16,48),(16,43,27),(43,LENGTH,86)):
        for i in range(1,steps+1): add_ring(x1+(x2-x1)*i/steps,polar)
    faces += [tuple(range(n)),tuple(range(len(verts)-1,len(verts)-n-1,-1))]
    skin=b.mesh('Monocoque',verts,faces,'white',True)
    for i in (-1,-2): skin.data.polygons[i].use_smooth=False
    skin['nose_down_degrees']=droop
    def ring(x,r,mat='seam',nosepart=False):
        fn=nose if nosepart else polar
        b.line('Frame', [fn(x,i*tau/n,.0005) for i in range(n)],r,mat,True)
    if droop:
        ring(5.497,.010,'gasket',True)
    else:
        b.line('Nose.joint',[polar(5.50,1.14+(tau-2.28)*j/154,.001) for j in range(155)],.006,'steel')
    ring(2.16,.004,'seam',True)
    if droop: ring(5.512,.005,'steel')
    for x in (8.02,10.97,12.375,15.58,18.78,22.,25.19,28.39,31.58,34.79,
              37.98,41.18,44.38,46.51,48.62,51.,53.27):
        ring(x,.0027)
    for x,X,r,R,m in ((.02,-.07,.024,.017,'steel'),(-.07,-.57,.017,.012,'alloy'),
                     (-.57,-.65,.014,.013,'steel'),(-.65,-1.,.011,.006,'alloy')):
        b.rod('Probe',probe(x,-.911),probe(X,-.911),r,m,24,R)
    for s in (-1,1):
        b.rod('Probe.vane',probe(-.57,-.911),probe(-.586,-.911+s*.075),.006,'steel',12,.003)
        # Visor tracks, seams and inset glass. Coordinates on each half are
        # longitudinal station and angle from crown. Broad screens when down.
        edges=[]
        for i in range(17):
            a=i/16
            edges.append(nose(2.16+.38*a*a,s*(.015+1.048*math.sin(a*1.571)),.004))
        for i in range(1,37):
            a=i/36
            edges.append(nose(2.54+a*2.96,s*(1.063+.077*a),.004))
        if not droop:
            # Re-evaluate on the changing surface of the forebody.
            controls=[(5.5,1.14),(6.12,1.151),(6.44,.736),(6.55,.548),(6.25,.13),(6.34,0)]
            for (x,t),(X,T) in zip(controls,controls[1:]):
                edges.extend(polar(x+(X-x)*k/20,s*(t+(T-t)*k/20),.004) for k in range(1,21))
        b.line('Visor.track',edges,.006,'steel')
        for x,t in ((4.809,.635),(3.41,1.402)):
            pt=Vector(nose(x,s*t,.003))
            b.rod('PressureTap',pt,pt+Vector((0,s*.015,.002)),.018,'steel',16,.011)
        def window(tag,corners):
            # Rounded quadrilateral in two curvilinear parameters.
            def pt(u,v,d):
                # Ordered front/top, rear/top, rear/bottom, front/bottom.
                a,c,e,g=corners
                x=(1-v)*((1-u)*a[0]+u*c[0])+v*((1-u)*g[0]+u*e[0])
                t=(1-v)*((1-u)*a[1]+u*c[1])+v*((1-u)*g[1]+u*e[1])
                if tag in ('SlidingLight','AftLight'):
                    z=.196+.020*(x-6.294)
                    top=.545+.072*(x-6.294)
                    return side(x,z+(top-z)*(1-v),s,d)
                return polar(x,s*t,d)
            # Rounded corners without a large n-gon crossing a curved hull.
            def rounded(u,v,d=.007):
                if v<.1 or v>.9:
                    k=.060*(1-math.sqrt(max(0,1-((abs(v-.5)-.4)*10)**2)))
                    u=k+(1-2*k)*u
                return pt(u,v,d)
            pane=_tesspatch(b,tag,rounded,18,24,'glass',s)
            # Almost flat triplex on the flight deck. Preserve some edge roll
            # in the reflection but suppress the fuselage's barrel highlight.
            normals=[v.normal.copy() for v in pane.data.vertices]
            mean=sum(normals,Vector()).normalized()
            pane.data.normals_split_custom_set_from_vertices(
                [mean.lerp(n,.19 if tag!='HighLight' else .5).normalized() for n in normals])
            border=[rounded(i/24,0) for i in range(24)]+[rounded(1,i/32) for i in range(32)]
            border+=[rounded(1-i/24,1) for i in range(24)]+[rounded(0,1-i/32) for i in range(32)]
            b.line(tag+'.seal',border,.016,'ink',True)
            b.line(tag+'.rim',[pt(u,v,.008) for u,v in _perimeter(.5,.5,1.070,1.094,.115,10)],.004,'alloy',True)
            if tag in ('HighLight', 'Windscreen', 'SlidingLight', 'AftLight'):
                # Turned heads in the painted visor surrounds. The paired tracks
                # go round the corner on the real compound surface of the nose.
                taps=[]
                shape=_perimeter(.5,.5,1.101,1.193,.145,4)
                for k,(u,v) in enumerate(shape):
                    a,c=shape[(k+1)%len(shape)]
                    count=max(1,round((Vector(pt(u,v,0))-Vector(pt(a,c,0))).length/.081))
                    for j in range(count):
                        h,w=u+(a-u)*j/count,v+(c-v)*j/count
                        at=Vector(pt(h,w,.00052))
                        normal=(at-Vector(pt(h,w,-.012))).normalized()
                        taps.append((at,normal,.00465))
                _flush_heads(b,tag+'.Trim',taps)
        if droop:
            window('Windscreen',[(5.63,.040),(6.38,.033),(6.415,.684),(5.73,1.034)])
            b.line('Glass.bar',[polar(5.6+i*.023,0,.008) for i in range(36)],.017,'alloy')
        else:
            window('HighLight',[(5.134,.118),(6.141,.139),(6.276,.616),(5.175,.674)])
            b.line('Shield.break',[polar(5.036,s*i*.032,.003) for i in range(36)],.004,'seam')
        window('SlidingLight',[(6.542,.731),(7.132,.748),(7.05,1.126),(6.294,1.141)])
        window('AftLight',[(7.274,.754),(7.54,.776),(7.93,1.095),(7.184,1.124)])
        # The ledge under the side lights is an actual triangular section.
        p=[(5.89,0.),(6.45,.115),(7.22,.213),(7.92,.229)]
        v=[]
        for x,a in p:
            z=-.343+.014*(x-6)
            v.extend([side(x,z+.047,s,-.025),side(x,z,s,a+.004),side(x,z-.057,s,-.025)])
        faces=[]
        for j in range(3):
            for k in range(3):
                a=3*j+k; c=3*j+(k+1)%3
                faces.append((a,c,c+3,a+3)[::s])
        faces+=[(0,2,1),(9,10,11)]
        b.mesh('Strake',v,faces,'white',bevel=.004)
        # Long raked red band, with room for the door and clean tail.
        def ribbon(u,v):
            return side(12.22+.33*v+32.84*u,.327+(v-.5)*STRIPE_H,s,.003)
        _tesspatch(b,'Cheatline',ribbon,126,22,'red',-s)
        def outline(tag,x,z,w,h,r,width,mat):
            p=[]
            pts=_perimeter(x,z,w,h,r,8)
            for j,(u,v) in enumerate(pts):
                a,c=pts[(j+1)%len(pts)]
                count=max(1,int(math.hypot(a-u,c-v)*20))
                p.extend(side(u+(a-u)*i/count,v+(c-v)*i/count,s,.007) for i in range(count))
            b.line(tag,p,width,mat,True)
        # Batch the 42 individual rounded windows and the narrow seals into
        # two meshes per side. Some of the large prototype openings were blanked.
        vv=[]; ff=[]; sm=[]; edgev=[]; edgef=[]
        def pane(x,z,w,h,plug):
            pts=_perimeter(x,z,w,h,WINDOW_R,8)
            boundary=_perimeter(x,z,w+.024,h+.024,.080,8)
            a=len(vv)
            # Concentric loops reduce error from the curvature near the bottom.
            vv.append(side(x,z,s,.008))
            for j in range(1,6):
                for u,v in pts:
                    vv.append(side(x+(u-x)*j/5,z+(v-z)*j/5,s,.008))
            off=len(edgev)
            edgev.extend(side(u,v,s,.009) for u,v in pts+boundary)
            l=len(pts)
            for i in range(l):
                j=(i+1)%l
                ff.append((a,a+1+i,a+1+j)[::-s]); sm.append(plug)
                for k in range(4):
                    q=a+1+k*l
                    ff.append((q+i,q+i+l,q+j+l,q+j)[::-s]); sm.append(plug)
                edgef.append((off+i,off+l+i,off+l+j,off+j)[::-s])
        for i,x in enumerate(WINDOW_X):
            pane(x,WINDOW_Z,WINDOW_W,WINDOW_H,int(i in PLUGS))
        glass=b.mesh('Windows',vv,ff,'glass',True)
        glass.data.materials.append(b.mat('red'))
        glass.data.polygons.foreach_set('material_index',sm)
        b.mesh('Window.rubber',edgev,edgef,'gasket',True)
        outline('Entry',11.50,.234,.95,1.80,.152,.018 if s<0 else .006,'gasket' if s<0 else 'seam')
        if s<0:
            outline('Entry.lip',11.50,.234,.905,1.755,.132,.006,'alloy')
            for x in (11.29,11.71):
                _tesspatch(b,'Entry.tab',lambda u,v:side(x+(u-.5)*.254,.48+v*.114,s,.005),
                           2,6,'red',-s)
            b.rod('Entry.handle',side(11.453,.234,s,.024),side(11.586,.19,s,.024),.017,'alloy',18)
            b.rod('Entry.boss',side(11.45,.234,s,.001),side(11.45,.234,s,.031),.055,'steel',24)
        for k in ((29,) if s<0 else (29,36)):
            x=13.885+k*.533
            outline('Exit.lip',x,.031,.54,1.163,.128,.019,'white')
            outline('Exit',x,.031,.553,1.18,.134,.011,'ink')
        for x,z in ((7.63,-.82),(9.57,-.94),(10.70,-.863),(11.47,-.972),(46.7,.46)):
            outline('Latch',x,z,.284,.112,.044,.009,'steel')
            b.rod('Latch.tab',side(x-.08,z,s,.019),side(x+.08,z,s,.019),.016,'seam')
        outline('Airbrake',48.5,.052,1.226,.535,.055,.009,'seam')
        # Doors under the nose; a dark socket around the deployed strut.
        for x,X in ((13.844,17.55),(17.55,18.87)):
            v=[polar(u,pi+s*t,.003) for u,t in _perimeter((x+X)*.5,.164,
                                                      X-x,.325,.045)]
            b.line('NoseDoor',v,.006,'steel',True)
        _cheek_title(b,s,side)
    _belly(b,polar,gear)
    if gear:
        _tesspatch(b,'NoseBay',lambda u,v:polar(17.57+1.27*u,pi+(v-.5)*.64,.004),
                   6,22,'dark')
    for x,s in ((16,1),(23,1),(23,-1)):
        zz=s*1.417
        v=[(x+u,i*.027,zz+s*z) for i in (-1,1)
           for u,z in ((-.175,0),(.267,.306),(.456,.306),(.357,0))]
        b.mesh('Blade',v,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),
                          (2,6,7,3),(3,7,4,0)],'white' if s>0 else 'seam',bevel=.009)
    b.rod('Tail.lamp',(56.204,0,.61),(56.24,0,.61),.037,'whitelight',24,.021)

def _cheek_title(b,s,side):
    """Sloping serif name drawn directly on the shell. No linked fonts."""
    from math import sin,cos,pi
    verts=[]; faces=[]
    left=8.102
    def point(x,y):
        a=(x+.238*y)*2.8/6.085
        return side(left+(a if s<0 else 2.8-a),.455+.226*y,s,.007)
    def quad(p,q,r,t):
        k=len(verts)
        verts.extend(point(x,y) for x,y in (p,q,r,t))
        faces.append((k,k+1,k+2,k+3))
    def stroke(x,ys,ws):
        for i in range(len(ys)-1):
            u,v=ys[i:i+2]; l,r=ws[i:i+2]
            n=max(1,math.ceil((v-u)*16))
            for j in range(n):
                a,c=u+(v-u)*j/n,u+(v-u)*(j+1)/n
                p,q=l+(r-l)*j/n,l+(r-l)*(j+1)/n
                quad((x-p,a),(x+p,a),(x+q,c),(x-q,c))
    def bowl(x,y,w,h,alpha,beta,t=.106):
        # Stroke contrast at shoulders, fine hairlines above and below.
        prev=None
        for i in range(55):
            a=alpha+(beta-alpha)*i/54
            outer=(x+w*cos(a),y+h*sin(a))
            inner=(x+(w-t)*cos(a)+.017*sin(a),y+(h-.039)*sin(a))
            if prev: quad(prev[0],outer,inner,prev[1])
            prev=(outer,inner)
    bowl(.47,.49,.465,.50,.555,2*pi-.574,.136)
    quad((.731,.172),(.859,.220),(.936,.375),(.859,.292))
    quad((.756,.884),(.969,1.062),(.851,.65),(.779,.808))
    bowl(1.28,.326,.333,.337,0,2*pi)
    stroke(1.806,[0,.027,.051,.570,.604,.632,.66],[.153,.135,.054,.054,.086,.114,0])
    bowl(2.067,.426,.246,.238,-.056,pi-.18,.111)
    stroke(2.258,[.0,.027,.059,.439],[.142,.119,.057,.055])
    bowl(2.824,.323,.331,.336,.534,2*pi-.588,.112)
    stroke(3.102,[.472,.487,.517,.564,.579],[.012,.044,.051,.04,.015])
    bowl(3.54,.326,.333,.337,0,2*pi)
    stroke(4.066,[0,.026,.046,.55,.603,.636,.653],[.151,.138,.055,.057,.11,.108,0])
    bowl(4.282,.436,.20,.23,.454,pi-.19,.095)
    stroke(4.444,[.510,.531,.581,.62,.641],[.011,.05,.061,.055,.015])
    bowl(4.872,.326,.307,.337,.0,2*pi)
    stroke(5.134,[.0,.027,.059,.915,.957,.977,1.0],[.135,.119,.051,.051,.091,.128,0])
    bowl(5.63,.326,.322,.337,.016,2*pi-.543,.113)
    quad((5.404,.324),(5.952,.324),(5.952,.365),(5.404,.365))
    b.mesh('Concorde',verts,faces,'ink',True)

_FIN = ((.31,43.0,54.97,.267),(1.24,41.25,54.85,.308),
        (1.46,42.82,54.815,.306),(1.72,44.086,54.77,.278),
        (2.17,45.34,54.684,.239),(2.95,46.417,54.528,.2),
        (5.82,49.63,53.911,.127),(6.79,50.71,53.709,.108),
        (6.96,50.96,53.625,.085))
def _fin(b):
    from math import sin,cos,pi
    def place(z,u,s,d=0.):
        a,c,t=_hermite(_FIN,z)
        y=t*(.051+1.16*math.sqrt(max(.0,4*u*(1-u)))*(1.24-.70*u))
        return (a+(c-a)*u,s*(d+y),z)
    def decal(x,z,s,d=.002):
        a,c,t=_hermite(_FIN,z)
        return place(z,(x-a)/(c-a),s,d)
    z0=2.598
    bands=[z0+.057*i for i in (0,3,10,34,41,44)]
    levels=sorted({round(z,5) for z in [a[0] for a in _FIN]+bands+
                   [.31+i*(6.96-.31)/112 for i in range(113)]})
    v=[]; f=[]; marks=[]
    n=72
    for z in levels:
        for s in (-1,1):
            v.extend(place(z,.5-.5*cos(i*pi/n),s) for i in (range(n+1) if s<0 else range(n,-1,-1)))
    nr=(n+1)*2
    for i in range(len(levels)-1):
        z=(levels[i]+levels[i+1])*.5
        blue=int(any(a<=z<=c for a,c in zip(bands[::2],bands[1::2])))
        for j in range(nr):
            a=i*nr+j; c=i*nr+(j+1)%nr
            f.append((a,c,c+nr,a+nr)); marks.append(blue)
    f.extend([tuple(reversed(range(nr))),tuple(range(len(v)-nr,len(v)))])
    o=b.mesh('Vertical.stabilizer',v,f,'white',True)
    o.data.materials.append(b.mat('navy'))
    o.data.polygons.foreach_set('material_index',marks+[0,0])
    for i in (-1,-2): o.data.polygons[i].use_smooth=False
    for s in (-1,1):
        _registration(b,'Fin.reg',lambda u,v: decal(49.04+u if s<0 else 50.99-u,1.927+v,s,.0035),
                      1.95,.374)
        # Red and black triangles meeting at the centre of the tracking target.
        x,z=51.664,6.553
        corn=[(x-.323,z-.322),(x+.323,z-.322),(x+.323,z+.322),(x-.323,z+.322)]
        for j in range(4):
            p,q=corn[j],corn[(j+1)%4]
            def pt(u,v):
                return decal(x+(p[0]+(q[0]-p[0])*u-x)*v,
                             z+(p[1]+(q[1]-p[1])*u-z)*v,s,.005)
            _tesspatch(b,'Target',pt,8,8,'red' if j%2==0 else 'ink',s)
        # Little horizontal outrigged fitting ahead of the fin target.
        b.rod('Target.boss',decal(x-.247,z,s),decal(x-.247,z,s,.13),.047,'alloy',18,.025)
        b.rod('Target.pin',decal(x-.247,z,s,.13),decal(x-.67,z,s,.17),.021,'steel',18,.012)
        def hinge(z): return 52.054-.019*(z-5.)
        b.line('Rudder.hinge',[decal(hinge(z),z,s,.003) for z in levels if z>1.16],.009,'gasket')
        for z in (1.23,3.973,6.194):
            x=hinge(z); length=_hermite(_FIN,z)[1]-x
            b.line('Rudder.break',[decal(x+length*i/32,z,s,.002) for i in range(33)],.009,'gasket')
        # Raised hinge fairing on 001.
        for z in (3.94,):
            a,c=51.1,53.264
            b.rod('Fairing',decal(a,z,s),decal(52.11,z,s,.021),.011,'navy',20,.095)
            b.rod('Fairing',decal(52.11,z,s,.021),decal(c,z,s),.091,'navy',20,.009)

def concorde(position=(0,0,0),rotation=(0,0,0),prefix='001',state='cruise',
             lights=None,extended=None,reheat=None):
    """Build the exterior of prototype 001. See top of module for axes.
    state       nose | gear       | default emission
    park          5  | down       | off
    takeoff       5  | down       | reheat only
    climb         0  | stowed     | off
    cruise        0  | stowed     | navigation lights
    approach     17.5| extended   | navigation lights
    Change a light via prefix+'.redlight', '.greenlight' or '.whitelight'
    Principled Emission Strength. Cut between configurations. Key gear
    pivots and wheel spin yourself. Tyre deflection follows Oleo.* travel.
    Reheat alone includes animation, the four Flow values on frames 1–280.
    """
    droop={'park':5,'takeoff':5,'climb':0,'cruise':0,'approach':17.5}[state]
    down=state in ('park','takeoff','approach')
    if lights is None: lights=state in ('cruise','approach')
    if extended is None: extended=state=='approach'
    if reheat is None: reheat=state=='takeoff'
    b=_Build(prefix,position,rotation,'F-WTSS',lights)
    b.root['configuration']=state
    _loft(b,droop,down)
    _fin(b)
    _ports(b,False)
    _wings(b,reheat,down)
    if down: _gear(b,extended)
    return b.root

# --- 001 ogive, RR58 skins, detachable controls and paired 593-3B installations ---
# Stations and slopes dx/dy, metres. The last few cm close on a tight tip radius.
_WING_LE = ((.70, 15.40, 3.75), (1.50, 18.23, 3.57), (3.10,24.10,3.70),
            (3.90,27.00,3.40), (4.90,30.00,2.57), (6.20,33.00,2.12),
            (7.70,36.00,1.83), (8.90,38.04,1.72), (10.,40.,1.73),
            (11.2,42.,1.84), (12.1,44.,2.65), (12.6,45.5,3.35),
            (12.76,46.11,4.86), (12.78,46.27,12.5))
_WING_HINGE = 44.64
_WING_PIPES = (4.90, 6.30)
_WING_REG = (42.26, 7.32, 3.56, .80)


def _wing_le(y):
    """X of leading edge at absolute station |y| in aircraft space."""
    y = abs(y)
    for i in range(1,len(_WING_LE)):
        d,e,f = _WING_LE[i]
        if y <= d:
            a,l,m = _WING_LE[i-1]
            t = (y-a)/(d-a)
            return l+(e-l)*t*t*(3-2*t)+(d-a)*t*(t-1)*((m+f)*t-m)
    return _WING_LE[-1][1]


def _wing_te(y):
    y = abs(y)
    return 47.03 - .00290*y*y - .06*max((y-12.68)*10,0)**2


def _wing_z(x,y,top=True):
    """Local white skin z at a point in plan. Valid LE..TE except engine cutouts."""
    y = abs(y)
    a = _wing_le(y)
    chord = _wing_te(y)-a
    t = min(1.,max(0.,(x-a)/chord))
    # Reflex and washout. Drooped leading edge over the outer panels.
    k = max((y-4.0)/8.78,0.)
    # Fade the twist at the very tip as the chord tends to zero.
    fade = min(1.,chord/1.95)
    fade = fade*fade*(3.-2.*fade)
    c = (-.676 - .65*k**1.65 - .058*(1.-fade) + .075*t*(1.-t)*(1.-k)
         + (.112-.29*k**1.45)*fade*(1.-t)**2)
    # Give the short tip chord a finite rolled edge.
    thick = (.022+.008*max(0.,min(1.,(7.0-y)/5.5)))*chord + .014
    h = 5*thick*(.2969*t**.5 + t*(-.126 + t*(-.3516 + t*(.2843 - .1015)))) + .007*t
    return c + (h if top else -h)


def _wing_shell(b,sgn,side):
    """A machined wing skin and three hinged elevons, all Y-axis pivots."""
    def panel(name,stations,part):
        verts,faces=[],[]
        ctrl = part == 'control'
        hinge = _WING_HINGE
        z0 = (_wing_z(hinge,(stations[0]+stations[-1])*.5,True)+
              _wing_z(hinge,(stations[0]+stations[-1])*.5,False))*.5
        pivot = (hinge,0,z0) if ctrl else (0,0,0)
        tip = part == 'tip'
        nu = 18 if ctrl else (98 if tip else 80)
        split = (hinge-.010-_wing_le(11.72))/(_wing_te(11.72)-_wing_le(11.72))
        for y in stations:
            a = hinge+.010 if ctrl else _wing_le(y)
            end = hinge-.010 if part=='main' else _wing_te(y)
            # Quadratic spacing at the leading edge resolves both its radius
            # and the narrow travelling reflection seen from the side windows.
            if tip:
                # Match the inboard grid point-for-point along the shared edge,
                # with eighteen extra nodes beyond the elevon hinge.
                mid = a+(end-a)*split
                nodes = [a+(mid-a)*(j/80)**2 for j in range(81)]
                nodes += [mid+(end-mid)*j/18 for j in range(1,19)]
            else:
                nodes = [a+(end-a)*(j/nu)**(1. if ctrl else 2.) for j in range(nu+1)]
            lower_nodes = nodes[::-1] if ctrl else nodes[:0:-1]
            for top,run in ((True,nodes),(False,lower_nodes)):
                for x in run:
                    verts.append((x-pivot[0],sgn*y,_wing_z(x,y,top)-pivot[2]))
        n = (nu+1)*2-(0 if ctrl else 1)
        nrow = len(stations)
        hard = []
        for k in range(0,(nrow-1)*n,n):
            for j in range(n):
                if j==nu or (ctrl and j==n-1):
                    hard.append(len(faces))
                j0,j1 = k+j,k+(j+1)%n
                faces.append((j0,j1,j1+n,j0+n))
        # End surfaces as strips rather than one non-convex cap.
        soft_count = len(faces)
        for base in (0,(nrow-1)*n):
            if base and part=='main': continue
            for j in range(nu):
                if not base and tip and j<80: continue
                lower = n-1 if ctrl else n
                quad = (j, j+1, lower-j-1, lower-j) if j or ctrl else (0,1,n-1)
                faces.append(tuple(base+q for q in (quad if base else quad[::-1])))
        if sgn<0:
            faces = [f[::-1] for f in faces]
        ob=b.mesh(side+name,verts,faces,'white',smooth=True)
        ob.location=pivot
        for i in hard+list(range(soft_count,len(faces))):
            ob.data.polygons[i].use_smooth=False
        if ctrl:
            ob['hinge_axis'] = 'local Y, negative rotation raises trailing edge'
        return ob
    def between(a,d,n):
        return [a+(d-a)*i/n for i in range(n+1)]
    panel('Ogive',between(.70,11.711,188)+[11.72],'main')
    panel('Tip',[11.72]+between(11.729,12.6,28)+between(12.6,12.78,23)[1:],'tip')
    # Recessed hinge seal under the 20 mm joint. Prevent a bright leak when
    # silhouetting 001 against the solar corona.
    seal=[]
    for y in between(.70,11.72,100):
        z=(_wing_z(_WING_HINGE,y,True)+_wing_z(_WING_HINGE,y,False))*.5
        seal.extend(((_WING_HINGE-.021,sgn*y,z),(_WING_HINGE+.037,sgn*y,z)))
    b.mesh(side+'HingeSeal',seal,[(i,i+1,i+3,i+2)[::sgn] for i in range(0,200,2)],'gasket')
    for i,(a,d) in enumerate(((.70,4.182),(7.018,9.59),(9.61,11.703)),1):
        ctrl=panel('Elevon'+str(i),between(a,d,36),'control')
        # Fine panel joint across each independently poseable control.
        y=(a+d)*.5
        for top in (True,False):
            points=[]
            for x in between(_WING_HINGE+.018,_wing_te(y)-.015,16):
                z=_wing_z(x,y,top)
                points.append((x-ctrl.location.x,sgn*y,z-ctrl.location.z))
            b.line(side+'TrimJoint'+str(i),points,.0035,'seam',parent=ctrl)
    # Paint follows the wing, including the exposed aperture fasteners.
    x0,y0,w,h = _WING_REG
    def place(u,v):
        x=x0+h*.5-v
        y=sgn*(y0+u)
        return (x,y,_wing_z(x,y,sgn>0)+sgn*.0018)
    _registration(b,side+'WingReg',place,w,h)
    _wing_markings(b,sgn,side)


def _wing_markings(b,sgn,side):
    """Batch fine paint and fasteners, to keep the aircraft cheap to instance."""
    from math import pi, sin, cos
    batches={}
    def face(key,pts,top=True,h=.0009):
        verts,faces=batches.setdefault(key,([],[]))
        pts=pts if (sgn>0)==top else pts[::-1]
        faces.append(tuple(range(len(verts),len(verts)+len(pts))))
        verts.extend((x,sgn*y,_wing_z(x,y,top)+(h if top else -h)) for x,y in pts)
    def rule(key,a,d,width,top=True,height=.0009):
        x,y=a
        u,v=d
        l=((u-x)**2+(v-y)**2)**.5
        cx,cy=(y-v)*width/(2*l),(u-x)*width/(2*l)
        n=max(1,int(l/.105))
        for j in range(n):
            p,q=x+(u-x)*j/n,y+(v-y)*j/n
            r,s=x+(u-x)*(j+1)/n,y+(v-y)*(j+1)/n
            face(key,[(p-cx,q-cy),(r-cx,s-cy),(r+cx,s+cy),(p+cx,q+cy)],top,height)
    def ring(x,y,r,w,top):
        for j in range(30):
            a,d=2*pi*j/30,2*pi*(j+1)/30
            face('seam',[(x+k*cos(t),y+k*sin(t)) for t,k in
                         ((a,r-w),(a,r),(d,r),(d,r-w))],top)
    def screw(x,y,angle,top):
        face('alloy',[(x+.007*cos(i*pi/5),y+.007*sin(i*pi/5)) for i in range(10)],top,.0012)
        d,e=.0047*cos(angle),.0047*sin(angle)
        rule('steel',(x-d,y-e),(x+d,y+e),.0018,top,.0015)
    # Black dashes indicate the walk zone on top, with a small break at the root.
    walk=((37.72,1.37),(37.72,3.37),(37.15,3.37),(37.15,3.95),
          (40.02,3.95),(40.02,3.37),(39.56,3.37),(38.75,1.37))
    for (x,y),(u,v) in zip(walk,walk[1:]):
        n=max(1,round(((u-x)**2+(v-y)**2)**.5/.205))
        def at(t):
            return x+(u-x)*t/n,y+(v-y)*t/n
        for j in range(n):
            rule('ink',at(j),at(j+.56),.032,True,.00145)
    for top in (True,False):
        # Removable outer leading-edge sections and long chordwise skin joins.
        for y in (2.48,3.95,7.95,8.04,10.75):
            rule('seam',(_wing_le(y)+.6,y),(44.60,y),.006,top)
        for y in (1.75,2.065,2.38,2.69,3.0,3.32,3.64,3.98,4.35,4.77,5.23,
                  5.71,6.21,6.74,7.30,7.88,8.49,9.08,9.68,10.28,10.88,11.41,
                  11.87,12.27,12.60):
            rule('seam',(_wing_le(y)+.042,y),(_wing_le(y)+.57,y),.006,top)
        for j in range(207):
            a,d=1.6+j*.053,1.6+(j+1)*.053
            rule('seam',(_wing_le(a)+.575,a),(_wing_le(d)+.575,d),.0042,top)
        for x in (27.5,31.73,35.90,40.05,43.28):
            y=1.58
            while _wing_le(y+.10)<x-.60:
                if top or y<4 or y>7.05:
                    rule('seam',(x,y),(x,y+.1),.0042,top)
                y+=.10
        for y in (1.96,3.47,5.07,6.76,8.43,9.98):
            for j in range(25):
                x=20.3+j*.975
                if x>43.8 or x<_wing_le(y)+1.1 or (not top and 4<y<7 and x>34): continue
                ring(x,y,.110 if j%3 else .147,.005,top)
                if j%3==0:
                    face('steel',[(x+.015*cos(i*pi/6),y+.015*sin(i*pi/6)) for i in range(12)],top)
                    for k in range(8):
                        a=pi*k/4
                        screw(x+.124*cos(a),y+.124*sin(a),a*1.7+j,top)
                    rule('alloy',(x-.012,y+.006),(x+.012,y-.006),.005,top,.00145)
        # Sparse countersunk heads, double rows straddling the skin joint.
        for y in (2.45,2.51,3.92,3.98,7.92,8.07,10.72,10.78):
            for j in range(160):
                x=19.31+.16*j
                if x>44.53 or x<_wing_le(y)+.65: continue
                face('seam',[(x+.006*cos(i*pi/4),y+.006*sin(i*pi/4)) for i in range(8)],top)
    for mat,(verts,faces) in batches.items():
        b.mesh(side+'Skin.'+mat,verts,faces,mat)
    # Recessed position lamps on the outer leading edge.
    y=12.28
    x=_wing_le(y)
    z=_wing_z(x,y)
    b.rod(side+'NavSeat',(x-.096,sgn*(y-.033),z),(x+.120,sgn*(y+.040),z),
          .046,'alloy',24)
    b.rod(side+'Nav',(x-.070,sgn*(y-.029),z),(x+.093,sgn*(y+.026),z),
          .049,'greenlight' if sgn>0 else 'redlight',24)


def _afterburner(b,side,y,z):
    """Two optically thin sheets within the pipe, seen through the moving gas.
    The ring is physical. These add line-of-sight radiance in front of it."""
    from math import sin, cos, tau
    g=_Graph(b.prefix+'.'+side+'Reheat'+str(int(y*10)))
    g.mat.cycles.emission_sampling='NONE'
    co=g.node('TexCoord',0).outputs['Object']
    d=g.vec('LENGTH',g.vec('MULTIPLY',co,(0,1,1),1),None,2)
    rad=g.ramp(d,[(0,(.016,.009,.025)),(.21,(.042,.022,.056)),
                  (.32,(.39,.11,.10)),(.39,(1.,.38,.16)),
                  (.47,(.57,.17,.14)),(.52,(.14,.065,.06)),
                  (.57,(0,0,0))],3,'Reheat zone')
    t=g.value('Flow',y,0)
    # Native movement over the entire takeoff passage, in the aircraft frame.
    for frame in (1,280):
        t.default_value=y+frame*.021
        t.keyframe_insert('default_value',frame=frame)
    action=g.tree.animation_data.action
    action.name=g.mat.name+'.flow'
    for fc in action.fcurves:
        for k in fc.keyframe_points: k.interpolation='LINEAR'
    t.default_value=y+.021
    n=g.node('TexNoise',2)
    n.noise_dimensions='4D'
    turb=g.bind(n,[('Vector',co),('W',t),('Scale',7.5),('Detail',5.),
                  ('Roughness',.65),('Distortion',.58)])
    flame=g.ramp(turb,[(.19,(.08,.08,.23)),(.38,(.33,.27,.64)),(.52,(.94,.64,.51)),
                       (.64,(1.75,2.,1.15)),(.8,(3.2,4.5,3.))],3,'Flame')
    col=g.vec('MULTIPLY',rad,flame,4)
    em=g.bind(g.node('Emission',5),[(0,col),(1,.57)])
    g.to_surface(g.bind(g.node('AddShader',6),[(0,em),(1,g.node('BsdfTransparent',5).outputs[0])]),7)
    ring=[(x,.577*cos(tau*j/96),.577*sin(tau*j/96)) for x in (0,.39) for j in range(96)]
    o=b.mesh(side+'Reheat',ring,[tuple(range(i,i+96)) for i in (0,96)],g.mat)
    o.location=(45.786,y,z)
    o.visible_shadow=o.visible_diffuse=o.visible_volume_scatter=False


def _wing_pod(b,sgn,side,reheat,low_speed):
    """Pair of variable inlets. Twin round exits and grille reversers on 001."""
    from math import cos, sin, pi, tau
    verts,faces,mids,keys,smooth=[],[],[],[],[]
    def add(f,key,sm=False):
        if key not in keys: keys.append(key)
        faces.append(f if sgn>0 else f[::-1])
        mids.append(keys.index(key))
        smooth.append(sm)
    def poly(pts,key):
        k=len(verts)
        verts.extend((x,sgn*y,z) for x,y,z in pts)
        add(tuple(range(k,len(verts))),key)
    def extrude(path,y,width,key):
        # Section (x,z), CCW as seen from -Y
        k=len(verts)
        n=len(path)
        for v in (y-width/2,y+width/2):
            verts.extend((x,sgn*v,z) for x,z in path)
        add(tuple(range(k,k+n)),key)
        add(tuple(reversed(range(k+n,k+2*n))),key)
        for j in range(n):
            j0,j1=k+j,k+(j+1)%n
            add((j0,j0+n,j1+n,j1),key)
    def bar(x,y,z,dx,dy,dz,key):
        a,d=x-dx/2,x+dx/2
        u,v=z-dz/2,z+dz/2
        extrude(((a,u),(d,u),(d,v),(a,v)),y,dy,key)
    def belt(rings,mats,soft=False):
        k=len(verts)
        n=len(rings[0])
        for ring in rings:
            verts.extend((x,sgn*y,z) for x,y,z in ring)
        for j,mat in enumerate(mats):
            for i in range(n):
                p,q=k+n*j+i,k+n*j+(i+1)%n
                add((p,q,q+n,p+n),mat,soft)
    def stencil(y,depth):
        # DANGER, viewed from ahead and below. Reverse the layout on the
        # second blank before mirroring the whole nacelle across the spine.
        paths=(((0,0),(4,0),(5,1),(5,6),(4,7),(0,7),(0,0)),
               ((0,7),(2.5,0),(5,7),None,(1,4.6),(4,4.6)),
               ((0,7),(0,0),(5,7),(5,0)),
               ((5,1.5),(5,.8),(4,0),(1,0),(0,1),(0,6),(1,7),(4,7),(5,6),(5,4),(2.6,4)),
               ((5,0),(0,0),(0,7),(5,7),None,(0,3.4),(4,3.4)),
               ((0,7),(0,0),(4,0),(5,1),(5,2.7),(4,3.7),(0,3.7),None,(2,3.7),(5,7)))
        for i,path in enumerate(paths):
            for j,(p,q) in enumerate(zip(path,path[1:])):
                if p is None or q is None: continue
                u,t=p
                v,r=q
                scale=.48/((v-u)**2+(r-t)**2)**.5
                du,dt=(v-u)*scale,(r-t)*scale
                def at(a,d):
                    x=35.347+.0118*d
                    return (x,y-sgn*.0118*(i*7.6+a-21.5),
                            -1.105-.00003*j-depth*(x-35.2)/1.27)
                poly((at(u-.7*du-dt,t-.7*dt+du),at(v+.7*du-dt,r+.7*dt+du),
                      at(v+.7*du+dt,r+.7*dt-du),at(u-.7*du+dt,t-.7*dt-du)),'red')
    rim_bolts=[]
    # Boundary layer diverter, rails and three sharp inlet fences.
    bar(36.86,5.60,-1.047,3.62,2.80,.086,'white')
    bar(35.122,5.60,-1.046,.155,2.802,.091,'steel')
    bar(36.14,5.60,-.930,.88,2.726,.17,'dark')
    bar(37.865,5.60,-.89,2.36,2.80,.31,'white')
    for y in (4.243,5.60,6.957):
        bar(35.56,y,-.943,.68,.042,.235,'steel')
        fence=((35.05,-1.085),(36.55,-2.23),(37.45,-2.302),
               (39.53,-2.27),(39.54,-1.037),(35.05,-1.037))
        extrude(fence,y,.086,'steel' if y==5.60 else 'white')
        extrude(((35.032,-1.08),(36.527,-2.245),(36.625,-2.245),
                 (35.144,-1.073)),y,.089,'steel' if y==5.60 else 'alloy')
    for y in _WING_PIPES:
        # Pale compression ramp. Aft portion descends for cruise.
        depth=.403 if low_speed else .578
        ramp=((35.20,-1.104),(36.47,-1.104-depth),(37.66,-1.192-depth),
              (37.66,-1.062),(35.20,-1.062))
        extrude(ramp,y,1.316,'seam')
        bar(37.68,y,-1.634,.093,1.32,1.105,'dark')
        stencil(y,depth)
        for i in (-1,1):
            for j in range(13):
                xc=35.304+.094*j
                poly([(xc+.008*sin(a*pi/6),y+i*.629+.008*cos(a*pi/6),
                       -1.105-depth*(xc+.008*sin(a*pi/6)-35.2)/1.27)
                      for a in range(12)],'steel')
        poly([(36.22+.061*sin(a*pi/12),y-.29+.033*cos(a*pi/12),
               -1.107-depth*(1.02+.061*sin(a*pi/12))/1.27) for a in range(24)],'dark')
        extrude(((36.54,-2.239),(37.255,-2.30),(39.55,-2.27),
                 (39.55,-2.156),(36.535,-2.171)),y,1.323,'white')
        bar(36.59,y,-2.208,.122,1.328,.072,'alloy')
        # Auxiliary intake under each trunk, hinge aft.
        bar(38.915,y,-2.29,1.13,1.164,.048,'dark')
        drop=.19 if low_speed else .0
        extrude(((38.399,-2.346-drop),(39.476,-2.333),
                 (39.476,-2.269),(38.399,-2.286-drop)),y,1.108,'white')
        bar(39.41,y,-2.343,.052,1.156,.035,'steel')
        if low_speed:
            for i in (-1,1):
                extrude(((38.399,-2.286-drop),(39.42,-2.279),
                         (38.399,-2.279)),y+i*.531,.035,'gasket')
        # Blend each rectangular trunk into a circular jetpipe. Reverser
        # cascades sit in the wing cutout, above and below the hot section.
        zc=-1.494-.032*(y-4.90)
        def rounded(x,w,h,z,r):
            ring=[]
            for i in range(4):
                dy=1 if i in (0,3) else -1
                dz=1 if i in (0,1) else -1
                for j in range(10):
                    a=(i+j/9)*pi/2
                    ring.append((x,y+dy*(w-r)+r*cos(a),z+dz*(h-r)+r*sin(a)))
            return ring
        stations=((39.452,.699,.786,-1.521,.046),(39.655,.699,.784,-1.521,.069),
                  (40.310,.699,.768,-1.520,.133),(40.343,.699,.767,-1.520,.134),
                  (41.926,.699,.753,-1.521,.178),(41.960,.699,.752,-1.521,.179),
                  (43.958,.699,.742,-1.514,.184),(43.985,.699,.740,-1.515,.181),
                  (44.636,.699,.736,-1.504,.140),(45.280,.699,.718,zc,.111),
                  (46.271,.699,.718,zc,.161),(46.704,.695,.705,zc,.541),
                  (46.858,.692,.692,zc,.686))
        belt([rounded(*r) for r in stations],('steel','scorch','dark','steel','dark',
             'scorch','dark','steel','scorch','scorch','steel','scorch'),True)
        for v in (-1,1):
            z=zc+v*.739
            bar(45.506,y,z,1.737,1.328,.067,'steel')
            bar(44.972,y,z+v*.042,.521,1.142,.029,'scorch')
            for i in (-1,1):
                bar(44.975,y+i*.286,z+v*.062,.419,.044,.024,'dark')
            bar(45.823,y,z+v*.050,.944,1.116,.038,'dark')
            for i in range(-4,5):
                x=45.822+i*.100
                extrude(((x-.036,z+v*.067),(x-.010,z+v*.067),
                         (x+.038,z+v*.123),(x+.012,z+v*.123))[::v],y,1.088,'steel')
            for i in range(-3,4):
                bar(45.822,y+i*.151,z+v*.092,.938,.017,.056,'scorch')
        # Fine recessed panels and heat-darkened fasteners down each cheek.
        outs=1 if y>5.6 else -1
        for x in (40.86,42.72,44.20):
            bar(x,y+outs*.70,-1.62,.49,.009,.349,'dark')
            bar(x,y+outs*.706,-1.62,.457,.006,.315,'scorch')
            for i in (-1,1):
                for j in (-1,1):
                    bar(x+i*.195,y+outs*.712,-1.62+j*.121,.035,.009,.022,'steel')
        # 20 linked variable-area petals. Dark gaps reveal a continuous
        # sleeve behind them, with the hot ring sunk deep inside the pipe.
        def circ(x,r):
            return [(x,y+r*cos(tau*j/100),zc+r*sin(tau*j/100)) for j in range(100)]
        r=.614 if reheat else .573
        belt([circ(x,a) for x,a in ((46.815,.687),(46.876,.690),(47.61,r),
             (47.61,r-.019),(47.48,r-.024),(46.972,.586),(46.938,.574),
             (46.886,.575),(46.855,.586),(46.316,.578),(46.286,.565),
             (46.227,.565),(46.194,.578),(45.685,.575))],
             ('alloy','dark','scorch','steel','scorch','dark','scorch',
              'steel','dark','gasket','scorch','steel','dark'))
        for j in range(20):
            angle=tau*j/20
            def pt(x,rad,f):
                t=angle+f*pi/20
                return (x,y+rad*cos(t),zc+rad*sin(t))
            for a,c in ((-.947,0),(0,.947)):
                for x1,r1,x2,r2,shader in ((46.875,.705,47.51,r+.044,'scorch'),
                      (47.51,r+.044,47.623,r+.020,'steel'),
                      (47.623,r+.020,47.623,r-.001,'alloy')):
                    poly((pt(x1,r1,a),pt(x1,r1,c),pt(x2,r2,c),pt(x2,r2,a)),shader)
            for x1,r1,x2,r2,w in ((46.76,.707,47.037,.718,.148),
                                  (47.037,.718,47.422,r+.068,.073)):
                poly((pt(x1,r1,-w),pt(x1,r1,w),pt(x2,r2,w),pt(x2,r2,-w)),'steel')
            # Overlapping leaf edges seen from inside the nozzle.
            poly((pt(47.582,r-.025,-.961),pt(47.582,r-.025,-.872),
                  pt(46.99,.579,-.872),pt(46.99,.579,-.961)),'steel')
            for t in (-.66,.66):
                a=angle+t*pi/20
                rim_bolts.append(((47.624,sgn*(y+(r+.009)*cos(a)),zc+(r+.009)*sin(a)),(1,0,0),.0061))
                poly([pt(47.556+.012*cos(a*pi/5),r+.040-.0025*cos(a*pi/5),
                         t-.119*sin(a*pi/5)) for a in range(10)],'alloy')
        # Flameholder location and brightness are staging choices for daylight.
        if reheat: _afterburner(b,side,sgn*y,zc)
        glow='hot' if reheat else 'dark'
        belt([circ(x,a) for x,a in ((45.685,.575),(45.685,.514),(45.446,.498),
             (45.342,.373),(45.685,.346),(45.713,.324),(45.625,.305),
             (45.454,.267),(45.190,.248))],
             ('scorch','dark',glow,'scorch','gasket','steel','scorch','dark'))
        poly(circ(45.190,.248),'scorch')
        for j in range(10):
            a=j*tau/10
            poly([(45.721,y+w*cos(a+t),zc+w*sin(a+t)) for w,t in
                  ((.314,-.021),(.527,-.013),(.527,.013),(.314,.021))],'scorch')
    _flush_heads(b,side+'Lip',rim_bolts,'steel')
    ob=b.mesh(side+'OlympusPair',verts,faces,keys[0])
    for key in keys[1:]:
        ob.data.materials.append(b.mat(key))
    ob.data.polygons.foreach_set('material_index',mids)
    ob.data.polygons.foreach_set('use_smooth',smooth)


def _wings(b,reheat,low_speed):
    for sgn,side in ((-1,'Port.'),(1,'Starboard.')):
        _wing_shell(b,sgn,side)
        _wing_pod(b,sgn,side,reheat,low_speed)


# --- 001 undercarriage. Photo-based fittings on the documented wheel geometry. ---
NOSE_X = MAIN_X - WHEELBASE
MAIN_RADIUS, NOSE_RADIUS = .5715, .3937
MAIN_PITCH, MAIN_SPACING, NOSE_SPACING = 1.615, .640, .390
OLEO_TRAVEL = .21  # m of extension from the staged ramp load to wheels free
MAIN_SQUASH, NOSE_SQUASH = .040, .026  # staged radial compression at rest


def _footprint(b, leg, frame, key):
    """Drop axle centres as the oleo loads. Flatten only rubber in truck space.
    The tyre mesh rotates beneath the footprint. No driver, frame handler or
    contact object outside the aircraft. One small node tree per leg.
    """
    nose = key=='N'
    radius = NOSE_RADIUS if nose else MAIN_RADIUS
    half_w = .136525 if nose else .200025
    travel = NOSE_SQUASH if nose else MAIN_SQUASH
    base = -3.82 if nose else -3.35
    carrier=b.empty('Axle.'+key,parent=frame)
    link=carrier.constraints.new('TRANSFORM')
    link.name=b.prefix+'.Deflection'
    link.target=leg
    link.owner_space=link.target_space='LOCAL'
    link.from_min_z,link.from_max_z=base-OLEO_TRAVEL,base
    link.to_min_z,link.to_max_z=0.,-travel

    tree=bpy.data.node_groups.new(b.prefix+'.Footprint.'+key,'GeometryNodeTree')
    tree.is_modifier=True
    for mode in ('INPUT','OUTPUT'):
        tree.interface.new_socket(name='Geometry',in_out=mode,socket_type='NodeSocketGeometry')
    def node(kind,x,y,*values,op=None):
        n=tree.nodes.new(kind)
        n.location=(x*204,y)
        if op: n.operation=op
        for i,v in enumerate(values):
            if isinstance(v,bpy.types.NodeSocket): tree.links.new(v,n.inputs[i])
            elif v is not None: n.inputs[i].default_value=v
        return n
    def vec(op,x,y,*values):
        n=node('ShaderNodeVectorMath',x,y,*values,op=op)
        return n.outputs[1 if op in ('DOT_PRODUCT','DISTANCE') else 0]
    def calc(op,x,y,*values):
        return node('ShaderNodeMath',x,y,*values,op=op).outputs[0]
    def ref(o,y):
        n=node('GeometryNodeObjectInfo',0,y,o)
        n.transform_space='RELATIVE'
        return n.outputs
    center=ref(carrier,500)
    pivot=ref(frame,150)
    up=node('FunctionNodeRotateVector',1,120,(0,0,1),pivot['Rotation']).outputs[0]
    deflection=vec('DISTANCE',1,450,center['Location'],pivot['Location'])
    height=calc('SUBTRACT',2,450,deflection,radius)
    feather=calc('MULTIPLY',3,710,deflection,.28)
    p=node('GeometryNodeInputPosition',0,-240).outputs[0]
    # Project on the free tread radius, retaining the circumferential grooves.
    radial=vec('MULTIPLY',1,-160,p,(1,0,1))
    normal=vec('NORMALIZE',2,-100,radial)
    vertical=vec('DOT_PRODUCT',3,160,normal,up)
    lift=calc('MULTIPLY_ADD',4,300,vertical,-radius,height)
    ease=calc('SMOOTH_MAX',5,300,lift,0.,feather)
    z=vec('DOT_PRODUCT',3,-120,p,up)
    weight=node('ShaderNodeMapRange',4,-120,z,-.55*radius,-.926*radius,0.,1.)
    weight.interpolation_type='SMOOTHSTEP'
    rise=calc('MULTIPLY',6,240,weight.outputs[0],ease)
    # Sidewalls swell out on both sides. Keep the bead and metalwork rigid.
    side=vec('MULTIPLY',1,-500,p,(0,1/half_w,0))
    square=vec('MULTIPLY',2,-500,side,side)
    bulge=vec('MULTIPLY',3,-500,square,side)
    direction=vec('ADD',6,-130,up,vec('SCALE',5,-460,bulge,None,None,.43))
    offset=vec('SCALE',7,100,direction,None,None,rise)
    geo=node('NodeGroupInput',7,380).outputs[0]
    deform=node('GeometryNodeSetPosition',8,320,geo,None,None,offset)
    node('NodeGroupOutput',9,320,deform.outputs[0])
    return carrier,tree


def _tyre_rubber(b):
    """Dull tread dust, mould sheen and shallow grain, all in axle coordinates."""
    if 'tyre' in b.materials: return b.materials['tyre']
    mat=b.materials['tyre']=finish('rubber',b.prefix+'.Tyre')
    tree=mat.node_tree
    bsdf=next(n for n in tree.nodes if n.type=='BSDF_PRINCIPLED')
    grain=next(n for n in tree.nodes if n.type=='TEX_NOISE')
    co=next(n for n in tree.nodes if n.type=='TEX_COORD')
    mottling=tree.nodes.new('ShaderNodeTexNoise')
    mottling.location=(-720,720)
    mottling.inputs['Scale'].default_value=19
    mottling.inputs['Detail'].default_value=5
    tree.links.new(co.outputs['Object'],mottling.inputs['Vector'])
    dust=tree.nodes.new('ShaderNodeValToRGB')
    dust.location=(-450,740)
    for e,t,col in zip(dust.color_ramp.elements,(.27,.74),('#1B1A1D','#423C39')):
        e.position=t
        e.color=_linear(col)
    tree.links.new(mottling.outputs['Fac'],dust.inputs[0])
    tree.links.new(dust.outputs[0],bsdf.inputs['Base Color'])
    bump=tree.nodes.new('ShaderNodeBump')
    bump.location=(-405,-40)
    bump.inputs['Distance'].default_value=.0016
    bump.inputs['Strength'].default_value=.22
    tree.links.new(grain.outputs['Fac'],bump.inputs['Height'])
    tree.links.new(bump.outputs['Normal'],bsdf.inputs['Normal'])
    return mat


def _gear_wheel(b, parent, nose):
    """One mesh per tyre size, axis +Y facing out, all details turn with the tyre."""
    from math import cos, sin, tau
    r = NOSE_RADIUS if nose else MAIN_RADIUS
    w = .136525 if nose else .200025          # half-width
    rim = .1778 if nose else .2667            # bead seat, 14/21 in
    verts, faces, ids, smooth = [], [], [], []
    mats = (_tyre_rubber(b), 'alloy', 'steel', 'dark', 'seam', 'rubber')

    def turn(profile, mid, n=80, x=0, z=0, soft=True):
        # Closed radial section. Follow outer skin in the direction of +Y.
        start = len(verts)
        for y, radius in profile:
            verts.extend((x+radius*cos(tau*j/n), y, z+radius*sin(tau*j/n)) for j in range(n))
        for i in range(len(profile)):
            a, c = start+i*n, start+(i+1)%len(profile)*n
            for j in range(n):
                k = (j+1)%n
                faces.append((a+j,c+j,c+k,a+k))
                ids.append(mid)
                smooth.append(soft)

    shoulder = [(.0, 1.), (.13,.999), (.147,.998), (.151,.980), (.184,.980),
                (.19,.998), (.207,.999), (.37,.997), (.474,.994), (.5,.993),
                (.507,.974), (.548,.974), (.557,.991), (.575,.991), (.653,.987),
                (.75,.974), (.835,.952), (.925,.915), (.973,.876), (.994,.824),
                (1.,.785), (.997,.76), (1.008,.756), (1.008,.752), (.995,.748),
                (.99,.741), (.999,.737), (.999,.731), (.987,.726), (.977,.666),
                (.945,.60), (.927,.577), (.94,.573), (.94,.566), (.917,.561),
                (.9,.536), (.811,.483)]
    tyre = [(-a*w,h*r) for a,h in shoulder[:0:-1]]+[(a*w,h*r) for a,h in shoulder]
    turn(tyre,0,192)
    # Raised nominal inch sizes follow the curved sidewall. No maker lettering.
    def lettering(theta,rad,phi,out,thick=.007):
        length=math.hypot((phi-theta)*.66,out-rad)
        dtheta=-(out-rad)*.5*thick/(length*.66)
        dr=(phi-theta)*.66*.5*thick/length
        start=len(verts)
        for depth in (-.004,.0024):
            for a,h in ((theta-dtheta,rad-dr),(theta+dtheta,rad+dr),
                        (phi+dtheta,out+dr),(phi-dtheta,out-dr)):
                y=.945+(.032/.066)*(h-.60) if h<=.666 else .977+(.01/.06)*(h-.666)
                verts.append((h*r*cos(a),y*w+depth,h*r*sin(a)))
        for face in ((4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            faces.append(tuple(start+i for i in face[::-1]))
            ids.append(5)
            smooth.append(False)
    # Pen paths on a 2 × 3 grid, with the pen lifted at a slash.
    glyph={'0':'0123450','1':'13','2':'012543','3':'01234/52','4':'052/13',
           '5':'105234','7':'014','X':'03/41','-':'52','.':'34'}
    points=((0,1),(1,1),(1,.5),(1,0),(0,0),(0,.5))
    for j,char in enumerate('31X10.75-14' if nose else '45X15.75-21'):
        theta=tau*.25+.078*(j-5.5)
        for path in glyph[char].split('/'):
            def mark(i):
                a,h=points[int(i)]
                return theta+a*(.012 if char=='.' else .048),.623+.062*h
            for i,k in zip(path,path[1:]):
                lettering(*mark(i),*mark(k))
    # Small radial mould ribs and triangular wear locators.
    for theta in (.37,2.62,3.53,5.53):
        for j in range(11):
            a=theta+.015*j
            lettering(a,.60,a+.016,.696,.004)
        lettering(theta+.21,.706,theta+.24,.679)
        lettering(theta+.24,.679,theta+.27,.706)
        lettering(theta+.27,.706,theta+.21,.706)
    # Rolled lips, brake housing and recessed dished wheel centre.
    turn([(a*w,h*rim) for a,h in [(-.89,1.01),(-.89,1.08),(-.87,1.092),
          (-.82,1.092),(-.8,1.065),(-.80,1.0),(.81,1.0),(.81,1.07),(.83,1.09),
          (.875,1.09),(.9,1.066),(.9,1.01),(.87,.995),(.77,.98),(.69,.95),
          (.68,.908),(.65,.89),(.644,.32),(.68,.30),(.67,.075),(-.88,.075)]],1)
    turn([(-1.01*w,.85*rim),(-.88*w,.85*rim),(-.88*w,.2*rim),(-1.01*w,.2*rim)],3)
    turn([(a*w,h*rim) for a,h in ((.575,.35),(.68,.35),(.704,.345),(.721,.317),
          (.721,.30),(.727,.29),(.824,.282),(.866,.264),(.882,.241),(.882,.19),
          (.877,.176),(.85,.172),(.85,.067),(.575,.067))],2,72)
    turn([(.875*w,.245*rim),(.886*w,.243*rim),(.886*w,.217*rim),(.874*w,.213*rim)],1,64)
    turn([(.846*w,.144*rim),(.958*w,.144*rim),(.975*w,.124*rim),(.975*w,.01*rim),
          (.846*w,.01*rim)],1,8,soft=False)
    turn([(.97*w,.078*rim),(.985*w,.078*rim),(.985*w,.004*rim),(.97*w,.004*rim)],3,32)
    # Recesses and fasteners stand just proud of the dished face.
    for j in range(12):
        a=tau*j/12
        def stud(rad, size, lo, hi, mid, n):
            turn([(lo*w,size*rim),(hi*w,size*rim),(hi*w,.002*rim),(lo*w,.002*rim)],
                 mid,n,rad*rim*cos(a),rad*rim*sin(a),False)
        stud(.74,.103,.63,.656,3,16)
        turn([(.640*w,.117*rim),(.659*w,.117*rim),(.67*w,.109*rim),(.67*w,.096*rim),
              (.640*w,.096*rim)],1,16,.74*rim*cos(a),.74*rim*sin(a))
        stud(.47,.071,.64,.669,4,14)
        stud(.47,.051,.665,.721,2,6)
        stud(.47,.026,.721,.735,1,12)
        if j%2==0: stud(.31,.021,.69,.718,1,6)
    # One valve in the recess between two vents breaks the radial repeat.
    turn([(.625*w,.021*rim),(.762*w,.021*rim),(.762*w,.003*rim),(.625*w,.003*rim)],
         3,12,.76*rim*cos(tau/24),.76*rim*sin(tau/24))
    o = b.mesh('Tyre.'+('N' if nose else 'M'),verts,faces,mats[0],parent=parent)
    for m in mats[1:]:
        o.data.materials.append(b.mat(m))
    o.data.polygons.foreach_set('material_index',ids)
    o.data.polygons.foreach_set('use_smooth',smooth)
    return o


def _gear(b, extended):
    """Deployed 001. Gear.N/P/S pivots, Oleo.N/P/S slide Z, Truck.P/S rock Y.
    Wheel.* empty spin is minus forward travel / tyre radius about local Y.
    P/S = port/starboard, F/A = fore/aft, I/O = inboard/outboard.
    """
    from math import pi
    travel = OLEO_TRAVEL if extended else 0.0
    wheels = {}
    contact = {}

    def carrier(oleo,frame,key):
        parent,contact_group=_footprint(b,oleo,frame,key)
        contact[parent]=contact_group
        return parent

    def wheel(parent, name, pos, side, nose=False):
        axle = b.empty('Wheel.'+name, pos, parent=parent)
        axle['rolling_radius_m'] = NOSE_RADIUS if nose else MAIN_RADIUS
        if nose not in wheels:
            obj = wheels[nose] = _gear_wheel(b, axle, nose)
        else:
            src = wheels[nose]
            obj = src.copy()
            obj.parent = axle
            src.users_collection[0].objects.link(obj)
        # Plain rotation about Wheel.* still controls travel. Assemble each
        # valve at a different clock position, including the inner wheels.
        obj.rotation_euler.y = {'N.P':.81,'N.S':-1.1,'P.F.O':2.61,'P.A.O':0.,
             'S.F.O':-1.89,'S.A.O':1.13,'P.F.I':1.54,'P.A.I':-.48,
             'S.F.I':2.29,'S.A.I':-2.81}[name]
        obj.rotation_euler.z = pi if side<0 else 0
        name=b.prefix+'.Footprint'
        deform=obj.modifiers.get(name) or obj.modifiers.new(name,'NODES')
        deform.node_group=contact[parent]

    def strut(parent, name, bands):
        for z, z2, radius, mat in bands:
            b.rod(name,(0,0,z),(0,0,z2),radius,mat,28,parent=parent)

    def hinge(parent, x, y, z, length, radius):
        b.rod('Crosspin',(x,y-length/2,z),(x,y+length/2,z),radius,'steel',20,parent=parent)

    sides = ((-1,'P'),(1,'S'))
    # The nose trunnion lies inside the fuselage. The paired buttresses splay
    # to the flanks. Steering gear below the aft drag stay.
    n = b.empty('Gear.N',(NOSE_X,0,-.9363))
    piston = b.empty('Oleo.N',(0,0,-3.82-travel),parent=n)
    shaft = carrier(piston,piston,'N')
    strut(n,'Nose.post',[(-.28,-2.73,.094,'alloy'),(-.8,-.85,.114,'steel'),
          (-1.52,-1.72,.116,'alloy'),(-1.71,-1.75,.12,'steel'),(-2.24,-2.28,.112,'steel'),
          (-2.49,-2.68,.138,'alloy'),(-2.69,-2.8,.112,'dark'),(-2.75,-2.82,.116,'steel')])
    strut(shaft,'Steerer',[(0,1.39,.079,'chrome'),(.51,.79,.101,'alloy'),
                           (.78,.82,.106,'dark'),(0,.46,.087,'alloy')])
    hinge(shaft,0,0,0,.55,.084)
    hinge(n,0,0,-2.61,.55,.085)
    hinge(n,-.107,0,-1.48,.352,.058)
    for s,key in sides:
        wheel(shaft,'N.'+key,(0,s*NOSE_SPACING/2,0),s,True)
        b.rod('Nose.yoke',(0,s*.076,-1.65),(-.065,s*.409,-.25),.065,'alloy',20,.089,parent=n)
        b.rod('Nose.V',(0,s*.036,-.76),(-.06,s*.377,-.357),.043,'steel',parent=n)
        b.rod('Nose.ram',(-.135,s*.069,-1.48),(-.126,s*.309,-.348),.031,'steel',parent=n)
        b.line('Nose.line',[(.071,s*.052,-.4),(.08,s*.094,-1.51),(.067,s*.099,-1.65),
                            (.085,s*.083,-2.37),(.08,s*.116,-2.6)],.013,'rubber',parent=n)
        b.rod('Steer.boss',(0,s*.208,-2.61),(0,s*.289,-2.61),.058,'alloy',20,parent=n)
        b.rod('Steer.nut',(0,s*.285,-2.61),(0,s*.314,-2.61),.038,'steel',6,parent=n)
        # The front doors are shut around the leg. These are the two short leaves.
        door=b.empty('NoseDoor.'+key,(NOSE_X+.139,s*.517,-1.3))
        door.rotation_euler.x = -s*.22
        b.box('Nose.panel',(0,0,-.331),(.67,.056,.687),'white',.02,parent=door)
        b.box('Nose.liner',(0,-s*.028,-.335),(.57,.023,.589),'alloy',.01,parent=door)
        for u in (-.25,.25):
            b.box('Nose.edge',(u,-s*.045,-.328),(.028,.034,.614),'steel',.007,parent=door)
            b.rod('Panel.link',(u,-s*.04,-.285),(.05,-s*.32,-.086),.012,'alloy',parent=door)
            b.rod('Panel.pivot',(u,-s*.05,-.285),(u,s*.034,-.285),.021,'steel',parent=door)
    b.rod('Drag.stay',(.05,0,-2.51),(.61,0,-1.075),.049,'steel',parent=n)
    b.rod('Drag.sleeve',(.61,0,-1.075),(.883,0,-.318),.072,'alloy',parent=n)
    hinge(n,.61,0,-1.075,.253,.084)
    hinge(shaft,.31,0,.57,.193,.048)
    b.rod('Torque.link',(.055,0,.18),(.31,0,.57),.043,'alloy',parent=shaft)
    b.rod('Torque.link',(.31,0,.57),(.055,0,.785),.043,'alloy',parent=shaft)

    # A straight upper leg, polished piston and rocking four-wheel truck.
    for s,key in sides:
        leg=b.empty('Gear.'+key,(MAIN_X,s*MAIN_TRACK/2,-.94))
        piston=b.empty('Oleo.'+key,(0,0,-3.35-travel),parent=leg)
        pivot=b.empty('Truck.'+key,(0,0,0),parent=piston)
        truck=carrier(piston,pivot,key)
        strut(leg,'Main.barrel',[(.22,-.265,.196,'steel'),(-.247,-1.58,.159,'alloy'),
            (-1.55,-1.748,.186,'alloy'),(-1.73,-1.79,.176,'steel'),
            (-1.75,-2.524,.162,'alloy'),(-2.508,-2.632,.191,'steel'),
            (-2.62,-2.7,.17,'alloy'),(-2.69,-2.753,.175,'dark')])
        for h in (.43,.72,1.11,1.36,2.06,2.36):
            b.rod('Clamp',(0,0,-h),(0,0,-h-.027),.168,'steel',20,parent=leg)
        b.rod('Trunnion',(-.57,0,.037),(.63,0,.037),.132,'steel',24,parent=leg)
        b.rod('Side.stay',(0,-.10*s,-1.59),(0,-1.24*s,-.54),.071,'alloy',20,.091,parent=leg)
        b.rod('Side.joint',(-.118,-1.24*s,-.54),(.118,-1.24*s,-.54),.106,'steel',parent=leg)
        b.rod('Side.stay',(0,-1.24*s,-.54),(0,-1.992*s,.19),.094,'alloy',parent=leg)
        b.rod('Lock.stay',(0,-1.24*s,-.54),(-.08,-.185*s,-.194),.039,'steel',parent=leg)
        b.rod('Main.jack',(.11,-.136*s,-.53),(.405,-1.61*s,-.107),.037,'alloy',parent=leg)
        b.rod('Main.jack',(.246,-.82*s,-.334),(.53,-2.22*s,.07),.063,'steel',parent=leg)
        b.rod('Rear.drag',(.135,0,-2.46),(.827,0,.199),.053,'steel',parent=leg)
        b.rod('Rear.sleeve',(.601,0,-.672),(.827,0,.199),.077,'alloy',parent=leg)
        # Outer fairing follows the leg. Stay clear of the paired inlets.
        b.box('Leg.fairing',(.04,s*.288,-1.15),(1.15,.055,2.76),'white',.023,parent=leg)
        b.box('Fairing.liner',(.04,s*.249,-1.25),(1.04,.029,2.427),'steel',.01,parent=leg)
        for x in (-.39,.46):
            b.box('Fairing.rib',(x,s*.225,-1.25),(.039,.024,2.43),'alloy',.009,parent=leg)
        for h in (.46,2.29):
            b.rod('Fairing.boss',(0,0,-h),(0,.255*s,-h),.064,'alloy',parent=leg)
            b.box('Brake.clamp',(.05,-.171*s,-h),(.166,.094,.05),'alloy',.009,parent=leg)
        b.box('Brake.union',(.077,-.121*s,-3.172),(.173,.094,.098),'steel',.017,parent=leg)
        # Bundled brake hoses have slack where the oleo telescopes.
        for i in (-1,0,1):
            x=.044*i
            b.rod('Line.nut',(x+.088,-.148*s,-3.17),(x+.088,-.148*s,-3.098),.020,'alloy',6,parent=leg)
            b.line('Hydraulic',[(x+.11,-.196*s,.063),(x+.045,-.223*s,-.32),
                   (x+.045,-.179*s,-.49),(x+.045,-.179*s,-1.35),
                   (x+.126,-.193*s,-1.48),(x+.126,-.183*s,-1.79),
                   (x+.044,-.182*s,-1.93),(x+.044,-.182*s,-2.315),
                   (x+.11,-.19*s,-2.56),(x+.183,-.22*s,-2.78),
                   (x+.21,-.19*s,-2.99),(x+.088,-.148*s,-3.098),(x+.088,-.148*s,-3.17)],
                   .015,'rubber' if i else 'steel',parent=leg)
        strut(piston,'Main.piston',[(-.04,.284,.142,'alloy'),(.237,.315,.161,'steel'),
                                   (.31,1.03,.119,'chrome')])
        hinge(piston,0,0,0,.43,.126)
        hinge(piston,-.382,0,.377,.31,.072)
        for u in (-1,1):
            b.rod('Scissor.pin',(-.382,u*.152,.377),(-.382,u*.18,.377),.052,'alloy',6,parent=piston)
            b.rod('Scissor',(-.073,u*.099,.08),(-.382,u*.094,.377),.045,'steel',parent=piston)
            b.rod('Scissor',(-.382,u*.094,.377),(-.103,u*.105,.615),.036,'alloy',parent=piston)
        b.box('Truck.beam',(0,0,-.259),(1.614,.166,.197),'steel',.04,parent=truck)
        for d, end in ((-1,'F'),(1,'A')):
            x=d*MAIN_PITCH/2
            b.rod('Truck.fork',(0,0,0),(x,0,-.2885),.097,'alloy',20,.083,parent=truck)
            hinge(truck,x,0,-.2885,.73,.102)
            for u,side in ((-1,'I'),(1,'O')):
                wheel(truck,key+'.'+end+'.'+side,(x,u*s*MAIN_SPACING/2,-.2885),u*s)
                b.rod('Brake',(x,u*.10,-.2885),(x,u*.237,-.2885),.194,'steel',24,parent=truck)
                b.line('Brake.line',[(0,u*.12,-.024),(.22*d,u*.134,-.128),
                       (.59*d,u*.134,-.173),(x,u*.145,-.202)],.018,'rubber',parent=truck)

    # Hinged prototype shoe. Later airframes carried little wheels here.
    skid=b.empty('TailSkid',(51.55,0,-.09))
    hinge(skid,0,0,0,.282,.102)
    b.rod('Skid.arm',(0,0,0),(1.137,0,-1.265),.138,'alloy',24,.091,parent=skid)
    b.rod('Skid.ram',(.825,0,.161),(1.132,0,-1.253),.059,'steel',parent=skid)
    b.rod('Skid.sleeve',(.825,0,.161),(.998,0,-.630),.077,'alloy',parent=skid)
    hinge(skid,1.122,0,-1.233,.24,.092)
    b.box('Skid.shoe',(1.138,0,-1.313),(.585,.165,.099),'steel',.036,parent=skid)



# Apparent diameters along the aircraft track during the June 1973 chase.


def eclipse(position=(0, 0, 0), rotation=(0, 0, 0), prefix='Eclipse',
            radius=1.0, north=231.0, moon=(-.030, -.041), bead=0.0, intensity=1.0):
    """Return an Empty bearing the total eclipse. Local XY, +Y zenith, +Z toward lens.
    Solar radius in metres. North clockwise in DEGREES. Moon centre (right, up)
    in solar radii. Defaults 11:30 UT. At C3 pass north=112, moon=(-.045,.064).
    To grow first light key the 'Bead' Value output on material prefix+'.contact'
    from 0 to 1 (quadratic core and staggered adjacent valleys). The separate
    corona, Moon and glint are visible to camera and reflections. Light the airframe independently.

    E.g. for unit vector u from camera to Sun, D=100000, camera.clip_end=2*D,
      eclipse(camera.matrix_world.translation + D*u,
              (-u).to_track_quat('Z','Y').to_euler(), radius=D*math.tan(math.radians(SUN_DEG/2)))
    Follow camera translations, independent of pan and roll. Use horizon()
    with camera.clip_end >= 1.1e6 m or put a deep blue world behind it.
    Leave other solar discs and procedural coronas off.
    """
    import bpy, math
    import numpy as np

    def obj(suffix, data=None):
        o = bpy.data.objects.new(prefix + suffix, data)
        bpy.context.collection.objects.link(o)
        return o

    root = obj('.totality')
    root.location, root.rotation_euler = position, rotation
    root.scale = (radius,) * 3
    root.empty_display_size = .1

    def layer(suffix, x, y, rgb, z, opaque=False, contact=False):
        # Annular grid, high dynamic range radiance per point in scene-linear RGB.
        na = x.shape[1]
        ids = np.arange(x.size).reshape(x.shape)
        j = np.roll(ids, -1, axis=1)
        faces = np.stack((ids[:-1], ids[1:], j[1:], j[:-1]), -1).reshape(-1,4)
        verts = np.stack((x, y, x*0), -1).reshape(-1,3)
        colors = rgb.reshape(-1, 3)
        if np.all(x[0] == 0):
            # The solid discs start at a single common centre.
            faces = (faces[na:] - (na-1)).tolist()
            faces.extend((0, i+1, (i+1)%na+1) for i in range(na))
            verts, colors = verts[na-1:], colors[na-1:]
        else:
            faces = faces.tolist()
        mesh = bpy.data.meshes.new(prefix + suffix)
        mesh.from_pydata(verts.tolist(), [], faces)
        attr = mesh.attributes.new(prefix+'.radiance', 'FLOAT_VECTOR', 'POINT')
        attr.data.foreach_set('vector', np.asarray(colors, dtype='f').ravel())
        if contact:
            peaks=mesh.attributes.new(prefix+'.valleys','FLOAT_VECTOR','POINT')
            peaks.data.foreach_set('vector',np.asarray(satellites.reshape(-1,3)[na-1:],dtype='f').ravel())
            attr=mesh.attributes[prefix+'.radiance']
        mesh.update()
        o = obj(suffix, mesh)
        o.parent = root
        o.location.z = z
        o.visible_diffuse = o.visible_volume_scatter = o.visible_shadow = False
        mat = bpy.data.materials.new(prefix + suffix)
        mat.use_nodes = True
        mat.cycles.emission_sampling = 'NONE'
        mesh.materials.append(mat)
        n = mat.node_tree.nodes
        n.clear()
        link = mat.node_tree.links.new
        att = n.new('ShaderNodeAttribute')
        att.attribute_name = attr.name
        em = n.new('ShaderNodeEmission')
        em.location = (240, 0)
        link(att.outputs['Vector'], em.inputs['Color'])
        em.inputs['Strength'].default_value = intensity
        if contact:
            b = n.new('ShaderNodeValue')
            b.name = b.label = 'Bead'
            b.location = (-400, -240)
            b.outputs[0].default_value = bead
            gain = n.new('ShaderNodeMath')
            gain.operation = 'MULTIPLY'
            gain.location = (0, -240)
            gain.inputs[1].default_value = intensity
            taper = n.new('ShaderNodeMath')
            taper.operation = 'MULTIPLY'
            taper.location = (-200, -240)
            link(b.outputs[0], taper.inputs[0])
            link(b.outputs[0], taper.inputs[1])
            link(taper.outputs[0], gain.inputs[0])
            link(gain.outputs[0], em.inputs['Strength'])
            # The three vector channels hold independently exposed valleys.
            # The main spot and its long lens veil remain continuous. Open
            # two neighbouring notches, then leak light along the arc.
            flux=n.new('ShaderNodeAttribute'); flux.attribute_name=peaks.name
            flux.location=(-450,-560)
            gates=n.new('ShaderNodeCombineXYZ'); gates.location=(40,-500)
            for k,(start,end) in enumerate(((.165,.39),(.32,.66),(.58,1.))):
                gate=n.new('ShaderNodeMapRange')
                gate.location=(-175,-510-k*305)
                gate.interpolation_type='SMOOTHERSTEP'
                gate.inputs[1].default_value=start
                gate.inputs[2].default_value=end
                link(b.outputs[0],gate.inputs[0])
                link(gate.outputs[0],gates.inputs[k])
            mix=n.new('ShaderNodeVectorMath'); mix.operation='DOT_PRODUCT'
            mix.location=(255,-530)
            link(flux.outputs['Vector'],mix.inputs[0])
            link(gates.outputs[0],mix.inputs[1])
            white=n.new('ShaderNodeVectorMath'); white.operation='SCALE'
            white.location=(450,-530)
            white.inputs[0].default_value=(1.,.94,.88)
            link(mix.outputs['Value'],white.inputs['Scale'])
            comb=n.new('ShaderNodeVectorMath'); comb.operation='ADD'
            comb.location=(675,-130)
            link(white.outputs[0],comb.inputs[0])
            link(att.outputs['Vector'],comb.inputs[1])
            link(comb.outputs[0],em.inputs['Color'])
            em.location=(905,0)
        sh = em.outputs[0]
        if not opaque:
            tr = n.new('ShaderNodeBsdfTransparent')
            tr.location = (240, -240)
            add = n.new('ShaderNodeAddShader')
            add.location = (450, 0)
            link(sh, add.inputs[0])
            link(tr.outputs[0], add.inputs[1])
            sh = add.outputs[0]
        out = n.new('ShaderNodeOutputMaterial')
        out.location = (650, 0)
        link(sh, out.inputs['Surface'])
        if contact:
            for block in (add,tr,out): block.location.x+=710
        return o

    rng = np.random.default_rng(19730630)
    def angles(count):
        return np.arange(count)[None, :] * (2*np.pi/count)

    def plume(a, n):
        # Smooth periodic one-dimensional turbulence, advected along curved rays.
        samples = rng.normal(size=n)
        t = a * (n/(2*np.pi))
        i = np.floor(t).astype(int)
        f = t - i
        f = f*f*(3-2*f)
        return samples[i%n]*(1-f) + samples[(i+1)%n]*f

    # Approximate the stable white-light morphology, north up, east left.
    # Broad eastern fan. The western helmets focus into separate threads.
    a = angles(1536)
    r = np.r_[.985, .995, np.arange(1.,1.017,.002), .89+np.geomspace(.129,7.11,95)][:,None]
    h = np.maximum(r-1, 0)
    flow = 1.-np.exp(-1.5*h)
    bent = a + .29*np.sin(2*a+.12)*flow + .098*np.sin(5*a-.8)*flow
    bent += .016*plume(a, 24)*flow
    fine = (.126*plume(bent, 171) + .14*plume(bent, 495) + .083*plume(bent, 987))
    mid = .16*plume(bent+.035*flow, 38) + .105*plume(a+.13*flow, 82)
    fine += .081*plume(a-.062*np.log(r), 364)
    # A mix of scales, with the most delicate plumes close to the poles.
    fine *= (.35 + .72*np.exp(-2.4*h)) * (1-.49*np.cos(a)**2)
    fine += .04*plume(a+.34*np.sin(a+.53)*flow, 355)
    rays = np.exp(fine + mid)

    # Small bright loops at the roots of helmet streamers, with cavities inside.
    loops = np.ones_like(bent)
    for base, ht, width in ((26,.48,.20), (-5,.33,.12), (-32,.24,.13), (158,.35,.15),
                            (187,.45,.28), (206,.23,.13), (-49,.44,.18)):
        theta = a - math.radians(base)
        shell = np.hypot(r*np.sin(theta)/width, (r*np.cos(theta)-1.)/ht)
        loops += (.32*np.exp(-((shell-.9)/.085)**2)+.36*np.exp(-((shell-1.1)/.16)**2)
                  - .58*np.exp(-(shell/.75)**4))

    def brush(center, width):
        d = ((np.degrees(a) - center + 180) % 360) - 180
        return np.exp(-.5*(d/width)**2)

    # Narrowing helmets and broad equatorial fan.
    close = 1-np.exp(-1.7*h*h)
    east = (.9*brush(171+2*flow, 24-7*flow) +
            .9*brush(202-12*flow, 10) + .52*brush(147+11*flow, 8) +
            .54*brush(184-12*flow, 11))
    west = (2.12*brush(25+2*flow, 11.5-9*close) + 1.25*brush(-5, 7-4*close) +
            1.72*brush(-35+24*flow, 8-6*close) + 1.1*brush(-50+23*flow, 9-5*close))
    threads = (brush(18+9*flow, .66) + 1.15*brush(-41+30*flow, .58) +
               .66*brush(-6, .77) + .44*brush(-54+26*flow, 1.5) +
               .23*brush(57-8*flow, .62) + .15*brush(-119-19*flow, .81))
    bright = ((11.*r**-23 + 1.8*r**-8.7)*(.14+.86*rays) +
              (east+west)*(.42+.58*rays)*loops*(6.3*r**-5.9) +
              threads*(.46+.60*rays)*3.2*r**-5. + .127*r**-3.7)
    bright *= np.clip((8-r)/2, 0, 1)
    # A narrow interrupted hydrogen rim. The Moon hides it except near contact.
    rose = np.clip((.012+.0029*plume(a,148)+.002*plume(a,681)-h)/.002,0,1)
    cool = [.84,.933,1.] + np.exp(-h[...,None]*4.)*[.16,.026,-.063]
    rgb = bright[...,None]*((1-rose[...,None])*cool + rose[...,None]*[.62,.003,.055])
    streamers = layer('.corona', r*np.cos(a), r*np.sin(a), rgb, 0)
    streamers.rotation_euler.z = -math.radians(north)

    # Relief of order one arcsecond. A faint lens veil just inside the limb.
    a = angles(3072)
    d = .00042*plume(a, 246) + .00036*plume(a, 927) + .00026*plume(a, 1507)
    f = np.array([0., .6, .85, .94, .978, .989, .994, .997, .999, 1.])[:,None]
    r = f*(MOON_RATIO+d)
    dx, dy = moon
    veil = .19 + .21*np.cos(a+math.radians(north))**2
    veil *= np.exp(-9*(dx*np.cos(a)+dy*np.sin(a)))
    m = .0029 + .006*f**7 + veil*f**210
    lunar = layer('.moon', r*np.cos(a), r*np.sin(a),
                  m[...,None]*[.78,.9,1.3], .006, opaque=True)
    lunar.location.x, lunar.location.y = dx, dy

    # Build one swathe of returning photosphere in the direction opposite
    # the lunar offset. Give its point-spread function a long, soft shoulder.
    a = angles(512)
    # Finer spacing close to the limb resolves the broken arc at 830 mm.
    r = np.r_[0,np.geomspace(.001,.024,17),np.arange(.025,.256,.002),
              np.geomspace(.259,3.,45)][:,None]
    x,y = r*np.cos(a),r*np.sin(a)
    core = 560*np.exp(-(x/.0054)**2-(y/.010)**2)
    halo = (.0057/(r+.012)**2.38+.021/(r+.085)**1.72)*np.clip(1-r/3,0,1)**2
    bloom = .088*np.exp(-r/.39)*np.clip(1-r/3,0,1)
    def valley(theta,width,gain):
        # Centres on the curve of the returning photosphere, not a chord.
        u,v=x+1.-math.cos(theta),y-math.sin(theta)
        across=u*math.cos(theta)+v*math.sin(theta)
        along=v*math.cos(theta)-u*math.sin(theta)
        return gain*(156*np.exp(-(across/.004)**2-(along/width)**2)+
                     .0013*np.exp(-np.hypot(u,v)*10)/(u*u+v*v+.000048))
    satellites=np.stack((valley(.098,.008,1.),valley(-.152,.006,.86),
                        valley(.187,.007,.38)+valley(-.061,.015,.77)+
                        valley(.055,.005,.58)),-1)
    rgb = (core[...,None]*[1.,.99,.92] + halo[...,None]*[1.,.95,.94] +
           bloom[...,None]*[1.,.25,.06])
    contact = layer('.contact', x, y, rgb, .012, contact=True)
    angle = math.atan2(-dy,-dx)
    contact.rotation_euler.z = angle
    contact.location.x = math.cos(angle)
    contact.location.y = math.sin(angle)
    return root

# --- Common long-distance atmosphere, for aircraft-sized sets at the origin ---
# Azimuth, elevation, height m, bearing and distance to axis at flight height.
_ENCOUNTERS={'entry': (79.,65.,16300.,270.,138000.),
             'middle': (49.,83.,17000.,22.,82000.),
             'exit': (297.,74.,17600.,150.,130000.)}
HORIZON_HALF=550000.
SHADOW_RANGE=900000.
def _bearing(az,el=0):
    a,e=map(math.radians,(az,el))
    return Vector((math.sin(a)*math.cos(e),math.cos(a)*math.cos(e),math.sin(e)))

class _Graph:
    """Tiny builder for ordinary shader nodes, laid out in columns."""
    def __init__(self,name):
        self.mat=bpy.data.materials.new(name)
        self.mat.use_nodes=True
        self.tree=self.mat.node_tree
        self.tree.nodes.clear()
        self.heights={}
    def node(self,kind,col,label=None):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.location=(col*260,self.heights.get(col,0))
        self.heights[col]=n.location.y-(410 if kind in ('ValToRGB','TexNoise','TexCoord') else 236)
        if label: n.name=n.label=label
        return n
    def bind(self,n,items):
        for idx,x in items:
            if isinstance(x,bpy.types.NodeSocket):
                self.tree.links.new(x,n.inputs[idx])
            else: n.inputs[idx].default_value=x
        return n.outputs[0] if n.outputs else None
    def math(self,op,a,b,col):
        n=self.node('Math',col); n.operation=op
        return self.bind(n,[(0,a),(1,b)])
    def vec(self,op,a,b,col):
        n=self.node('VectorMath',col); n.operation=op
        self.bind(n,[(0,a)]+([] if b is None else [(3 if op=='SCALE' else 1,b)]))
        return n.outputs[1 if op in ('LENGTH','DOT_PRODUCT') else 0]
    def value(self,label,val,col):
        n=self.node('Value',col,label)
        n.outputs[0].default_value=val
        return n.outputs[0]
    def ramp(self,x,points,col,name):
        n=self.node('ValToRGB',col,name)
        a=n.color_ramp
        a.interpolation='LINEAR'
        for j,(t,c) in enumerate(points):
            p=a.elements[j] if j<2 else a.elements.new(t)
            p.position=t
            p.color=(*c,1)
        return self.bind(n,[(0,x)])
    def to_surface(self,s,col):
        self.bind(self.node('OutputMaterial',col),[(0,s)])

def horizon(position=(0,0,0),rotation=(0,0,0),prefix='Air',phase='middle',
            partial=0.,gain=1.,altitude=None):
    """Far atmosphere for E/F/G/H, no disc or lamps. Return the enclosing object.
    Place around the camera near the origin, local +Y true north, +Z vertical.
    Set camera.clip_end >= 1.1e6 m. Camera, glass and glossy paths only; light
    the aircraft with your own blue world fill / reflected landscape. Build
    the nearer ground, clouds and haze separately; this is the distant rim.
    Material prefix+'.rim', Value 'Partial' from 1 to 0 in E and 0 to 1 in H,
    'Gain' controls radiance, 'Drift' in radians very slowly slides distant dust.
    Keep pitch and roll level. Don't rotate the horizon with the aircraft.
    """
    az,el,h,axis,dist=_ENCOUNTERS[phase]
    if altitude is not None: h=altitude
    dip=math.sqrt(1.-(EARTH_RADIUS/(EARTH_RADIUS+h))**2)
    g=_Graph(prefix+'.rim')
    g.mat.cycles.emission_sampling='NONE'
    v=g.vec('NORMALIZE',g.node('TexCoord',0).outputs['Object'],None,1)
    separate=g.node('SeparateXYZ',2)
    g.bind(separate,[(0,v)])
    z=separate.outputs[2]
    height=g.math('ADD',z,dip,3)
    # Dust striations below the brightest rim and broad colour variations.
    wind=g.value('Drift',0.,1)
    xyz=g.bind(g.node('CombineXYZ',2),[(0,wind)])
    dv=g.vec('ADD',v,xyz,3)
    def noise(scale,k,col):
        coord=g.vec('MULTIPLY',dv,(1.,1.,k),col)
        return g.bind(g.node('TexNoise',col+1),[('Vector',coord),('Scale',scale),
                                                 ('Detail',4.),('Roughness',.58)])
    low=noise(3.4,1,4)
    shelf=noise(19.,8.,4)
    fine=noise(87.,5.,4)
    d0=g.math('MULTIPLY',g.math('SUBTRACT',low,.5,6),.009,7)
    y=g.math('ADD',height,d0,8)
    def ramp(inp,points,col,label):
        u=g.math('MULTIPLY_ADD',inp,4.,col)
        u.node.inputs[2].default_value=.2
        return g.ramp(u,[(.2+t*4.,c) for t,c in points],col+1,label)
    # Altitudes relative to sea horizon, sine angle and scene-linear RGB.
    band=ramp(y,[(-.05,(.015,.009,.009)),(-.025,(.022,.014,.016)),
          (-.013,(.055,.026,.014)),(-.004,(.21,.062,.022)),(.003,(.73,.19,.045)),
          (.010,(1.32,.60,.18)),(.016,(2.22,1.95,.84)),(.020,(1.44,2.14,1.46)),
          (.025,(.56,1.65,1.58)),(.034,(.11,.52,1.03)),(.044,(.028,.132,.449)),
          (.059,(.012,.040,.172)),(.076,(.008,.018,.071)),(.112,(.006,.009,.037)),
          (.199,(.004,.006,.024))],9,'Afterglow')
    high=ramp(y,[(-.05,(.18,.135,.12)),(-.01,(.38,.26,.18)),
          (.01,(1.05,.89,.63)),(.033,(.71,.83,.81)),(.06,(.31,.47,.76)),
          (.102,(.10,.20,.53)),(.199,(.028,.070,.25))],9,'Penumbral sky')
    # Along a view toward the axis, the bright country is further away.
    across=g.vec('DOT_PRODUCT',v,tuple(-_bearing(axis)),2)
    edge=g.math('ADD',.76,g.math('MULTIPLY',across,.30,3),4)
    lift=g.math('ADD',.66,g.math('MULTIPLY',across,.34,3),4)
    fade=g.value('Partial',partial,7)
    cover=g.math('MULTIPLY',fade,g.math('POWER',lift,1.5,5),8)
    mix=g.node('MixRGB',11,'Air')
    c=g.bind(mix,[(0,cover),(1,band),(2,high)])
    # Backlit streaks of distant dust occlude the bottom of the band.
    red=g.math('MULTIPLY',shelf,.77,6)
    red=g.math('ADD',red,g.math('MULTIPLY',fine,.23,6),7)
    veil=g.math('ADD',red,g.math('MULTIPLY',y,-14.,9),10)
    veil=g.math('SUBTRACT',veil,.42,11)
    veil=g.math('MULTIPLY',veil,4.3,12); veil.node.use_clamp=True
    haze=g.node('MixRGB',13,'Distant streaks')
    tint=g.node('MixRGB',11,'Dust colour')
    tint=g.bind(tint,[(0,cover),(1,(.017,.012,.013,1)),(2,(.159,.123,.123,1))])
    c=g.bind(haze,[(0,veil),(1,c),(2,tint)])
    energy=g.math('MULTIPLY',g.value('Gain',gain,12),edge,13)
    sh=g.bind(g.node('Emission',14),[(0,c),(1,energy)])
    g.to_surface(sh,15)
    b=_Build(prefix,position,rotation,'Atmosphere')
    o=b.box('Horizon',(0,0,0),(HORIZON_HALF*2,)*3,g.mat)
    o.visible_diffuse=False
    o.visible_volume_scatter=False
    o.visible_shadow=False
    return b.root

def shadow(position=(0,0,0),rotation=(0,0,0),prefix='Umbra',phase='entry'):
    """A graded filter on the direct Sun for E/G/H, invisible to the camera.
    Place root at aircraft altitude (the local origin), +Y north. The filter
    projects the same tilted cone through all decks to the ground. Supply one
    SUN from the phase bearing and a soft sky fill. Use angle=0 on that SUN
    near contact. The ramp already includes the finite solar disc. Animate
    the last specular glints independently. No separate sky.umbra.
    At contact place the root at the nose in E, at the tail in H. If t is
    elapsed seconds relative to contact, offset it by (124*t,0,0) in E, or
    by 145*t*_bearing(150) in H. Use the aircraft centre for the middle phase.
    Exact axis speed and apparent edge speed differ. The constants are local
    framing guides. The function inserts no animation or lighting.
    """
    az,el,h,bearing,dist=_ENCOUNTERS[phase]
    u=_bearing(az,el)
    axis=_bearing(bearing)*dist
    radius=(axis-u*axis.dot(u)).length if phase in ('entry','exit') else 128500.
    g=_Graph(prefix+'.penumbra')
    v=g.node('TexCoord',0).outputs['Object']
    length=g.vec('LENGTH',v,None,1)
    t=g.math('SUBTRACT',length,radius,2)
    t=g.math('DIVIDE',t,SHADOW_RANGE,3)
    data=((0.,0.),(2000.,.00005),(5000.,.00020),(10000.,.00057),
          (50000.,.0063),(100000.,.0171),(200000.,.0444),(350000.,.0932),
          (600000.,.18),(900000.,.29))
    amount=g.ramp(t,[(r/SHADOW_RANGE,(p,p,p)) for r,p in data],4,'Direct fraction')
    # Leave off-axis world fill alone. The cone accepts rays within 0.8 degrees.
    geo=g.node('NewGeometry',1)
    c=g.vec('DOT_PRODUCT',geo.outputs['Incoming'],geo.outputs['Normal'],2)
    mask=g.math('GREATER_THAN',g.math('ABSOLUTE',c,0,3),.9999,4)
    tr=g.bind(g.node('MixRGB',5),[(0,mask),(1,(1,1,1,1)),(2,amount)])
    g.to_surface(g.bind(g.node('BsdfTransparent',6),[(0,tr)]),7)
    b=_Build(prefix,position,rotation,'Axis')
    w=SHADOW_RANGE
    o=b.mesh('Filter',[(-w,-w,0),(w,-w,0),(w,w,0),(-w,w,0)],[(0,1,2,3)],g.mat)
    o.location=axis+u*220000.
    o.rotation_euler=u.to_track_quat('Z','Y').to_euler()
    o.visible_camera=o.visible_diffuse=o.visible_glossy=False
    o.visible_transmission=o.visible_volume_scatter=False
    b.root['radius_m']=radius
    return b.root

# --- Rack UT repeater. The dark cabin can recur inside other scenes. ---
CLOCK_PLATE=(.116,.036,.116)
CLOCK_CUES=((1,10,53,36),(344,11,29,48))
def ut_clock(position=(0,0,0),rotation=(0,0,0),prefix='UT',
             cues=CLOCK_CUES,last_frame=727,brightness=4.8):
    """Six glowing seven-segment digits, driven by stepped native keys.
    The face at local Y=0 looks toward -Y. Z is up. Fit the case into the rack.
    A cue (local frame, hour, minute, second) resets the clock on that frame.
    Default F: hide the jump at f344 in a cut. '11 30 03' at f704 through 727.
    For the return before C3 use cues=((1,12,7,25),), last_frame=72.
    24 fps. Root never moves. No handlers, fonts or custom drivers required.
    """
    b=_Build(prefix,position,rotation,'UT')
    from math import sin,cos,tau
    w,d,h=CLOCK_PLATE
    b.box('Case',(0,d*.5,0),(w-.004,d,h-.004),'steel',.002)
    b.box('Panel',(0,.001,0),(w,.002,h),'ink',.0009)
    b.box('Well',(0,-.0005,.019),(.103,.0018,.022),'dark',.0008)
    # Fine engraved lettering uses only Blender's built-in face.
    def label(text,x,z,height,mat='paper'):
        cv=bpy.data.curves.new(prefix+'.'+text,'FONT')
        cv.body=text; cv.align_x='CENTER'; cv.align_y='CENTER'
        cv.space_character=1.12; cv.size=height
        cv.materials.append(b.mat(mat))
        o=b._add(text,cv,None); o.location=(x,-.00012,z)
        o.rotation_euler.x=math.pi*.5
    for x,txt in zip((-.033,0,.033),('HRS','MIN','SEC')):
        label(txt,x,.036,.0041)
        b.box('Filter',(x,-.00155,.019),(.027,.0007,.019),'glass',.0003)
    label('INTENSITY',0,-.004,.0038)
    label('−',-.017,-.034,.0040); label('+',.017,-.034,.0040)
    for x in (-.051,.051):
        for z in (-.051,.051):
            b.rod('Washer',(x,0,z),(x,-.0006,z),.0044,'gasket',36)
            b.rod('Screw',(x,-.0006,z),(x,-.0018,z),.0036,'alloy',36,.0028)
            k=1.6*x+.5*z
            o=b.box('Slot',(x,-.00182,z),(.0044,.00006,.0008),'dark')
            o.rotation_euler.y=k*11
    for j in range(11):
        a=math.radians(218-25*j)
        b.rod('Graduation',(.0138*cos(a),-.0001,-.023+.0138*sin(a)),
              (.016*cos(a),-.0001,-.023+.016*sin(a)),.00024,'seam',8)
    b.rod('Ring',(0,.0001,-.023),(0,-.002,-.023),.012,'steel',64)
    b.rod('Knob',(0,-.002,-.023),(0,-.015,-.023),.010,'rubber',64,.0094)
    for i in range(40):
        a=i*tau/40
        b.rod('Flute',(.010*cos(a),-.003,-.023+.01*sin(a)),
              (.0094*cos(a),-.014,-.023+.0094*sin(a)),.00041,'rubber',8)
    b.rod('Cap',(0,-.015,-.023),(0,-.0158,-.023),.0084,'dark',56,.0079)
    b.rod('Pointer',(.002,-.0159,-.020),(.0054,-.0159,-.015),.00053,'white',12)
    events=[]
    for k,(start,hh,mm,ss) in enumerate(cues):
        stop=cues[k+1][0] if k+1<len(cues) else last_frame+1
        for j,f in enumerate(range(start,min(stop,last_frame+1),24)):
            t=(3600*hh+60*mm+ss+j)%86400
            events.append((f,f'{t//3600:02d}{(t//60)%60:02d}{t%60:02d}'))
    patterns=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc',
              'abcdefg','abcdfg')
    strokes=((0,1,0),(1,.5,1),(1,-.5,1),(0,-1,0),(-1,-.5,1),(-1,.5,1),(0,0,0))
    # A single material per distinct switching pattern keeps the graph small.
    lamps={}
    for digit in range(6):
        x0=(digit//2-1)*.033+(.00596 if digit%2 else -.00596)
        for j,(x,z,vertical) in enumerate(strokes):
            key=chr(97+j)
            keys=[]
            for f,t in events:
                active=key in patterns[int(t[digit])]
                if not keys or active!=keys[-1][1]: keys.append((f,active))
            cue=tuple(keys)
            if cue not in lamps:
                name=prefix+'.lamp'+str(len(lamps))
                g=_Graph(name); lamps[cue]=g.mat
                g.mat.cycles.emission_sampling='NONE'
                em=g.node('Emission',0,'Amber')
                em.inputs[0].default_value=(1.,.375,.102,1.)
                power=em.inputs[1]
                if len(keys)==1:
                    power.default_value=brightness if keys[0][1] else .013
                elif keys:
                    for f,on in keys:
                        power.default_value=brightness if on else .013
                        power.keyframe_insert(data_path='default_value',frame=f)
                    action=g.tree.animation_data.action
                    action.name=name+'.UT'
                    for curve in action.fcurves:
                        for point in curve.keyframe_points: point.interpolation='CONSTANT'
                else: power.default_value=.013
                g.to_surface(em.outputs[0],1)
            # Mitred ends, warm light just in front of smoked backing.
            l=.00302 if vertical else .00340
            pts=[(-l,0),(-l+.00059,-.00068),(l-.00059,-.00068),
                 (l,0),(l-.00059,.00068),(-l+.00059,.00068)]
            points=[(x0+x*.00362+(-v if vertical else u),-.00208,
                     .019+z*.00652+(u if vertical else v)) for u,v in pts]
            b.mesh('Digit'+str(digit)+'.'+key,points,[tuple(range(6))],lamps[cue])
    return b.root
