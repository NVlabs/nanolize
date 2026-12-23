"""LM-5, 20 July. Primary, yoke, folding tripod, foot and access ladder.

Author in the four shared gear frames (+Y inboard), primary frames (+Z up
the strut) or pad frames. The shared hinges carry all the gross motion.
FOOT owns the right ankle through 650 mm. The six underside rings of each
dish stay in their common coordinates. Keep the probe hinges in place.

Edit TAKEUP for bearing travel, stocking() and boot() for insulation,
fitted_cover() for the in-place truss blankets, dish_surface() for the
turned upper edges, skid_rub() and dusty_boom() for retained dust.
"""
from math import sin, cos, pi, tau, exp, atan2
import random
import bpy
from mathutils import Vector as V, Matrix, Euler
import shared
import base as B

SEED = 69720
N_RUNGS = 9
RUNG_PITCH, RAIL_CENTRES = .229, .508
N_CLAMPS = 3
HAND = (-1, 1)
SIDES = B.LEGS
X, Y, Z = V((1,0,0)), V((0,1,0)), V((0,0,1))
ZERO = V((0,0,0))
HEAD, BALL = V(B.LM_HINGE), V(B.JOINT)
LENGTH = (HEAD-BALL).length
YOKE_Z = -.69*LENGTH
PIN_X = .155
PAD_CONTACT = {'Front':B.FRONT,'Left':329,'Aft':328,'Right':B.PADS}
# Millimetres of take-up on the yoke guide, relative to sole contact.
# Small permanent set with less and less return from the aft bearing.
TAKEUP = {'Front':((0,0),(3,6),(7,8),(12,6.6),(18,6.6)),
          'Left': ((0,0),(3,4),(7,3.5),(12,3.5)),
          'Aft':  ((0,0),(3,10),(6,5.1),(10,6.4),(14,5.9),(19,5.9)),
          'Right':((0,0),(3,8.8),(7,10.3),(11,8.0),(17,8.2),(21,8.2))}


# Reading dimensions in the unrotated leg and its attached hardware.
N_SOCKET_BOLTS = 8
N_PORCH_RIBS = 35
N_FLUTES = 22
N_PINCHES = 24
N_TUCKS = 13
FOOT_LIMIT = .650
UPPER_FACETS, LOWER_FACETS = 64, 72
BINDINGS = ((-1.855,.025),(-1.664,.037),(-1.466,.114),(-1.278,.030),
            (-1.080,.027),(-.885,.036),(-.698,.025),(-.515,.036),(-.328,.028))
LOWER_TIES = ((-LENGTH+.283,.019),(-LENGTH+.586,.014))
DISH_STEPS, HEM_SECTORS = 216, 6
# Rings 0 through 5 are the shared sole and the measured underside.
LIP_PROFILE = ((.436,-.028),(.454,-.005),(.462,.015),(.464,.037),
               (.463,.049),(.460,.065),(.452,.076),(.438,.078),
               (.423,.072),(.412,.061),(.389,.053),(.355,.047),
               (.307,.031),(.252,.016),(.216,.013),(.164,.008),
               (.122,-.001),(.109,-.007))
PROBE_TIES=(.23,.408,.698,.986,1.158,1.512)
SENSOR_TOUCH={'Left':255,'Aft':253}
# Advance of contact along the 32 mm tubes as the rammed ends roll down.
# Distance from the toe in tube lengths, including a short fade past the bush.
BURIAL={'Aft':((309,-.02),(315,.052),(324,.17),(327,.26),(328,.79),(331,1.14)),
        'Left':((314,-.02),(319,.08),(325,.16),(328,.34),(329,.58),(332,1.14))}


def parts(p, *names):
    return [o for o in p.children if o.type=='MESH' and
            o.name.startswith('LM_Core.') and o.name.split('.')[1] in names]


def finish_keys(*objects):
    for obj in objects:
        ac=obj.animation_data.action
        ac.name=obj.name+'.Travel'
        for fc in ac.fcurves:
            for pt in fc.keyframe_points:
                pt.handle_left_type=pt.handle_right_type='AUTO_CLAMPED'
    B.on_J(*objects)


def blanket(grade, crinkle=.35, roughen=.055, metal=None, variant=''):
    """Retain the film's colour and photograph. Smooth stretched portions."""
    m=bpy.data.materials['LM_Core.'+shared.LM_FILMS[grade][0]].copy()
    m.name='GEAR_'+grade+variant
    for n in m.node_tree.nodes:
        if n.type=='BUMP':
            n.inputs['Distance'].default_value*=crinkle
        if n.type=='MAP_RANGE':
            for i in (3,4):n.inputs[i].default_value+=roughen
        if n.type=='BSDF_PRINCIPLED' and metal is not None:
            n.inputs['Metallic'].default_value=metal
    return m


def shade(m,colour):
    """Slight shifts in reflected colour where several layers overlap."""
    p=m.node_tree.nodes["Principled BSDF"]
    m.diffuse_color=shared._rgba(colour)
    p.inputs['Base Color'].default_value=m.diffuse_color
    return m


def stretch(m,z):
    """Creases on this section run with the long axis of the cylinder.
    Apply the same tension to the image and to the relief underneath."""
    nt=m.node_tree
    o=next(n for n in nt.nodes if n.type=='TEX_COORD').outputs['Object']
    inputs=[link.to_socket for link in o.links]
    s=nt.nodes.new('ShaderNodeVectorMath')
    s.operation='MULTIPLY'; s.inputs[1].default_value=(1.,1.,z)
    s.location=(-1140,-323)
    nt.links.new(o,s.inputs[0])
    for socket in inputs:
        nt.links.new(s.outputs[0],socket)
    return m


def machining(m,span,strength):
    """Box-projected lathe lines vary the width of the alloy's highlight."""
    nt=m.node_tree
    nd=nt.nodes; wire=nt.links.new
    coords=next(n for n in nd if n.type=='TEX_COORD')
    shader=next(n for n in nd if n.type=='BSDF_PRINCIPLED')
    noise=next(n for n in nd if n.type=='MAP_RANGE')
    bump=next(n for n in nd if n.type=='BUMP')
    # Same photographed roughness strip across fittings. Cylinder axes
    # are vertical in the local coordinates of the principal machine parts.
    sample=shared._detail_map(m,'GEAR_Turning','acg_metal009','rough.jpg',
                              coords.outputs['Object'],span,(-739,-575),True)
    shift=nd.new('ShaderNodeMath'); shift.operation='SUBTRACT'
    shift.inputs[1].default_value=.475
    shift.location=(-493,-561)
    wire(sample,shift.inputs[0])
    mix=nd.new('ShaderNodeMath'); mix.operation='MULTIPLY_ADD'
    mix.location=(-206,-342)
    mix.inputs[1].default_value=strength; mix.use_clamp=True
    wire(shift.outputs[0],mix.inputs[0]); wire(noise.outputs[0],mix.inputs[2])
    wire(mix.outputs[0],shader.inputs['Roughness'])
    turn=nd.new('ShaderNodeBump')
    turn.location=(-368,-746)
    turn.inputs['Distance'].default_value=.000018
    turn.inputs['Strength'].default_value=.60
    wire(sample,turn.inputs['Height'])
    wire(turn.outputs[0],bump.inputs['Normal'])


class Finish:
    def __init__(self,k):
        self.dural=k.mat('Satin alloy',shared.DURAL,.72,.33,noise=107,bump=.000054)
        self.rim=k.mat('Turned edge','D6D8D4',.88,.22,noise=325,bump=.000015)
        machining(self.dural,.342,.49)
        machining(self.rim,.226,.33)
        self.oxide=k.mat('Anodised','716C66',.78,.37,noise=86,bump=.000048)
        self.shoe=k.mat('Pin steel','52504D',.84,.29,noise=165,bump=.000024)
        self.black=k.mat('Joint gasket',shared.CARBON,.17,.51,noise=187,bump=.00005)
        self.wire=k.mat('Harness jacket','706863',.22,.48,noise=95,bump=.0001)
        self.tape=k.mat('Lapped amber','BC8849',.862,.271,noise=79,bump=.00034)
        self.finger=blanket('2mil',.126,.17,.724,'.Lapped')
        self.tab=k.mat('Patch adhesive','B4793B',.67,.38,noise=92,bump=.00059)
        self.brass=k.mat('Passivate','C19D6D',.82,.27,noise=120,bump=.000041)
        self.gold=blanket('thin',.32,.036,.962)
        # The stretched cover and doubled, crumpled edge are the same
        # polymer. Let the layer over the rim go nearly black between folds.
        self.turnback=blanket('thin',.295,.011,.978,'.Gather')
        self.seal=blanket('nickel',.195,.065,.81,'.Inner crimp')
        self.edge=blanket('thin',.38,.072,.938,'.Returned')
        self.film=shade(blanket('2mil',.32,.048,.965),'CC955B')
        self.amber=shade(blanket('5mil',.12,.009,.96),'AB6A50')
        self.underlay=blanket('nickel',.177,.065,.841,'.Inner')
        # Under yellowed clear adhesive the same silver has a straw cast.
        shade(self.underlay,'BAAC94')
        self.liner=blanket('nickel',.23,.038,.922,'.Folded')
        self.braid=k.mat('Lock wire','B1AA97',.91,.306,noise=207,bump=.000021)
        self.keeper=k.mat('Clamping lands','938F84',.82,.385,noise=127,bump=.00006)
        self.bead=k.mat('Bright drawn alloy','D7D4C9',.855,.24,noise=193,bump=.000039)
        self.elbow=shade(blanket('black',.513,.032,.22,'.Elbow'),'252325')
        self.elbow.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.207
        self.hem=k.mat('Taped selvedge','92663A',.87,.287,noise=110,bump=.00017)
        machining(self.keeper,.254,.48)
        self.taut=stretch(shade(blanket('thin',.422,.016,.978,'.Stretched'),'EFBF71'),.46)
        self.back=stretch(shade(blanket('5mil',.148,.013,.95,'.Stretched'),'B47152'),.34)
        self.ni=shade(blanket('nickel',.29,.006,.966),'D5D1C9')
        # Aft, more of the taut nickel shows black sky. Preserve the
        # neutral, warmer scattered return on the sunlit port side.
        self.polished=shade(blanket('nickel',.374,-.093,.992,'.Burnished'),'AAAEB1')
        self.gather=stretch(shade(blanket('thin',.62,.014,.985,'.Gathered neck'),'E6AF5F'),.62)
        self.straw=shade(blanket('thin',.341,.002,.96,'.Crimp'),'EDC78C')
        self.double=shade(blanket('2mil',.172,.042,.938,'.Lap'),'A47147')
        self.copper=shade(blanket('5mil',.245,-.042,.986,'.Truss'),'985344')
        self.carbon=blanket('black',.45,.013)
        self.cloth=shade(blanket('black',.468,.108,.052,'.Woven'),'242427')
        cloth_shader=self.cloth.node_tree.nodes['Principled BSDF']
        cloth_shader.inputs['Specular IOR Level'].default_value=.104
        self.binding=shade(blanket('black',.241,.082,.19,'.Edge'),'1B1B20')
        self.binding.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.145
        self.skin=shade(blanket('black',.163,.118,.04,'.Absorber'),'232226')
        self.skin.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.157
        self.heat=shade(blanket('5mil',.213,-.014,.975,'.Heat facing'),'874A3F')
        self.cover=k.mat('Refractory facing','4B4744',.57,.47,noise=67,bump=.00085)
        self.facing=blanket('5mil',.36,.127,.765,'.Facing')
        face=self.facing.node_tree.nodes['Principled BSDF']
        face.inputs['Base Color'].default_value=shared._rgba('5E4D41')
        self.scuff=k.mat('Heat dulled','553328',.52,.52,noise=66,bump=.00065)


class Batch:
    """One small assembly in one space, including its machining."""
    def __init__(self):
        self.v=[]; self.f=[]; self.mats=[]; self.indices=[]; self.smooth=[]

    def face(self,verts,m,smooth=False):
        if m not in self.mats:self.mats.append(m)
        self.f.append(tuple(verts))
        self.indices.append(self.mats.index(m))
        self.smooth.append(smooth)

    def skin(self,rows,m,loop=True,caps=False,smooth=True):
        n=len(rows[0])
        ids=[]
        for j,row in enumerate(rows):
            a=len(self.v)
            self.v.extend(row)
            ids.append(a)
            if j:
                for i in range(n if loop else n-1):
                    b=a+i; c=a+(i+1)%n
                    self.face((b-n,c-n,c,b),m if not callable(m) else m(i,j-1),smooth)
        if caps:
            self.face(reversed(range(ids[0],ids[0]+n)),m)
            self.face(range(ids[-1],ids[-1]+n),m)

    def turn(self,c,axis,rz,m,n=20,caps=True,smooth=True):
        c=V(c); u=V(axis).normalized()
        x=u.orthogonal().normalized(); y=u.cross(x)
        spokes=[x*cos(tau*i/n)+y*sin(tau*i/n) for i in range(n)]
        self.skin([[c+u*z+v*r for v in spokes] for r,z in rz],m,True,caps,smooth)

    def rod(self,a,b,r,m,n=14,edge=0):
        a=V(a); b=V(b); h=(b-a).length
        e=min(edge,.25*h,.45*r)
        rz=[(r-e,0),(r,e),(r,h-e),(r-e,h)] if e else [(r,0),(r,h)]
        self.turn(a,b-a,rz,m,n,smooth=n>8)

    def line(self,points,r,m,n=7):
        pts=list(map(V,points)); rows=[]
        for i,p in enumerate(pts):
            u=(pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]).normalized()
            x=(x-u*x.dot(u)).normalized() if i else u.orthogonal().normalized()
            y=u.cross(x)
            rows.append([p+r*(x*cos(tau*j/n)+y*sin(tau*j/n)) for j in range(n)])
        self.skin(rows,m,caps=True)

    def box(self,c,a,b,d,m):
        """Centre and directed half-extents."""
        c,a,b,d=map(V,(c,a,b,d))
        if a.cross(b).dot(d)<0:d=-d
        self.skin([[c+s*d+i*a+j*b for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))] for s in HAND],m,True,True,False)

    def emit(self,k,name,parent):
        o=k.mesh(name,self.v,self.f,None,parent)
        me=o.data
        for m in self.mats:me.materials.append(m)
        me.polygons.foreach_set('material_index',self.indices)
        me.polygons.foreach_set('use_smooth',self.smooth)
        me.update()
        return o


class Leg:
    def __init__(self,side,kit,mat):
        self.name=side
        self.index=SIDES.index(side)
        self.high=side=='Right'
        self.fore=side=='Front'
        self.k=kit; self.m=mat
        self.p=B.ob('LM_Core.'+side+' gear')
        self.l=B.ob('LM_Core.'+side+' primary')
        self.pad=B.ob('LM_Core.'+side+' pad joint')
        self.rng=random.Random(SEED+301*self.index)
        self.retire=[]
        self.keys=[(PAD_CONTACT[side]+dt,-.001*mm) for dt,mm in TAKEUP[side]]

    def replace(self,p,*names):
        self.retire.extend(parts(p,*names))

    def emit(self,batch,name,p):
        return batch.emit(self.k,self.name+'.'+name,p)


def knee(s):
    return V((s*B.KNEE[0],*B.KNEE[1:]))


def plate(b,centre,x,y,outline,thick,m,edge=.0014):
    """A stamped plate. The outline runs counterclockwise."""
    axis=x.cross(y).normalized()
    iris=[x*a+y*c for a,c in outline]
    mid=sum(iris,ZERO.copy())/len(iris)
    d=.5*thick
    rows=[]
    for z,e in ((-d,edge),(-d+edge,0),(d-edge,0),(d,edge)):
        rows.append([centre+p+(mid-p).normalized()*e+axis*z for p in iris])
    b.skin(rows,m,caps=True,smooth=False)


def clevis(g,b,s):
    m=g.m
    p=s*X*PIN_X
    n=14 if g.high else 8
    outline=[(-.083,-.058),(-.026,-.044)]
    outline.extend((.043*sin(pi*j/n),-.043*cos(pi*j/n)) for j in range(n+1))
    outline.extend([(-.026,.044),(-.080,.052)])
    # An open fork with a spherical eye and two concentric washer lands.
    for side in HAND:
        a=Y*side
        plate(b,p+a*.037,s*X,Z,outline,.022,m.dural,.0021)
        b.rod(p+a*.048,p+a*.052,.034,m.oxide,24,.001)
        b.rod(p+a*.052,p+a*.056,.029,m.rim,24,.0009)
        b.rod(p+a*.056,p+a*.061,.024,m.shoe,22,.0011)
        if g.high:
            # Small crescent of bare stock beside each thrust washer.
            start=.54+s*.74+side*.32
            b.skin([[p+a*.0482+(Z*cos(t*.086+start)+X*sin(t*.086+start))*
                     (.0344+f*.00215*sin(t*pi/24)) for t in range(25)] for f in (0,1)],
                   m.keeper,False)
        b.rod(p+a*.061,p+a*.073,.020,m.brass,6,.002)
        b.rod(p+a*.072,p+a*.080,.0091,m.rim,14,.0008)
        # Tilt the split cotter along the head. The outer two bend back
        # hard against the nut, on opposite diagonals.
        if g.high or side==-1:
            d=(Z*(s*side*.53+.175*(g.index-1)+.09*s)+X).normalized()
            nrm=d.cross(a)
            q=p+a*.076
            b.line([q+d*.026-a*.005,q+d*.011,q-d*.011,q-d*.016+nrm*.002,
                    q-d*.019,q-d*.018-nrm*.003,q-d*.012-nrm*.002,
                    q+d*.009-nrm*.002,q+d*.015+a*.005-nrm*.002,
                    q-d*.0002+a*.006-nrm*.002],.00115,m.rim,6)
    b.rod(p-Y*.026,p+Y*.026,.03,m.rim,14)
    b.rod(p-Y*.024,p+Y*.024,.041,m.shoe,24,.003)


def guide(g,b):
    m=g.m
    # Split clamp, relieved around the ends of the keeper. The small
    # plate at one edge puts the parting line into shadow.
    angle=(-1.32,-1.19,-1.52,-1.445)[g.index]
    u=radial(angle); v=Z.cross(u)
    for s in HAND:
        c=u*.111+v*s*.009-Z*.005
        outline=[(-.011,-.046),(.004,-.044),(.015,-.030),(.015,.029),(.006,.039),(-.011,.041)]
        plate(b,c,u,Z,outline,.012,m.keeper,.0016)
    for h in (-.026,.014):
        c=.117*u+Z*h
        b.rod(c-v*.024,c+v*.024,.005,m.oxide,12)
        for sign in HAND:
            d=v*sign
            b.rod(c+d*.014,c+d*.017,.009,m.shoe,14,.0006)
            b.rod(c+d*.0165,c+d*.022,.0077,m.oxide if sign<0 else m.brass,6,.0008)
            if g.high:
                b.rod(c+d*.023,c+d*.0244,.0036,m.shoe,12,.00035)
                b.rod(c+d*.024,c+d*.0246,.0024,m.black,6)
    if g.high:
        # Wire the opposed castellations together, two strands of lock
        # wire fed back between the flats. Both ends are captive.
        for hand in HAND:
            turns=[]
            for j in range(26):
                f=j/25
                turns.append(u*(.117+.009*sin(pi*f)+hand*.00082*cos(f*tau*4))+
                             v*(-.0205-.003*sin(pi*f)+hand*.00082*sin(f*tau*4))+
                             Z*(-.026+.040*f))
            b.line(turns,.00078,m.braid,7)
        # The split down the cylinder is visible in the jaw.
        b.box(u*.109-Z*.006,u*.00062,v*.0023,Z*.049,m.shoe)
    # Short rub where the lower keeper polished one shoulder.
    b.line([radial(-2.7+i*.055)*.106-Z*.091 for i in range(15)],.0013,m.rim,5)
    # Exposed segment of a retaining ring with two tool holes at the
    # relieved end. It travels with the sleeve, leaving the piston visible.
    if g.high:
        offset=-2.13
        rows=[]
        for h,r in ((-.083,.1005),(-.0815,.106),(-.0785,.106),(-.0778,.101)):
            rows.append([radial(offset+.118+6.047*i/76)*r+Z*h for i in range(77)])
        b.skin(rows,m.keeper,False)
        for sign in HAND:
            a=offset+sign*.153
            normal=radial(a)
            p=normal*.104-Z*.080
            b.rod(p,p+normal*.003,.0055,m.keeper,16,.00062)
            b.rod(p+normal*.003,p+normal*.00318,.0022,m.black,12)
        # A polished arc under the shoulder of the bearing, interrupted
        # where it goes under the clevis. Thin marks, no general weathering.
        for start,span,h in ((-2.62,1.04,.042),(-2.28,.53,.039),(-1.45,.88,-.056)):
            b.skin([[radial(start+span*i/17)*.10938+
                 Z*(h+t*(.0004+.00075*sin(pi*i/17))) for i in range(18)]
                   for t in HAND],m.rim,False)


def cradle(g,b,h):
    """Folded lugs on the inboard side of the boom legs (AS11-40-5920)."""
    m=g.m
    c=Y*.108+Z*(h+.037)
    b.box(c,.043*X,Y*.019,Z*.024,m.oxide)
    for s in HAND:
        p=c+s*.030*X
        b.rod(p-Y*.011,p+Y*.048,.013,m.brass,10)
        b.rod(p+Y*.042-s*X*.012,p+Y*.042+s*X*.016,.009,m.rim,10)
        # Splayed outwards, open.
        q=p+.055*Y
        b.box(q,.015*X,Y*.014,Z*.005,m.brass)
        b.box(q+s*.012*X+Y*.019+Z*.009,
              (.019*X*s+.015*Z),Y*.015,(.002*Z-.0016*X*s),m.dural)
    b.rod(c+Y*.037-X*.054,c+Y*.037+X*.054,.006,m.shoe,12)


def cuff_return(g,b,h):
    # Pull the last row of the shared right boot over the shoulder.
    # The lower part can be cut and refitted by FOOT without affecting
    # the roll here. Use its actual ragged edge, not a circular overlap.
    o=B.ob('LM_Core.Thermal sleeve.012')
    ring=[v.co.copy() for v in o.data.vertices if abs(v.co.z-h)<.00016]
    if len(ring)<16:return
    ring.sort(key=lambda p:atan2(p.y,p.x))
    rows=[]
    for j in range(6):
        row=[]
        for p in ring:
            r=V((p.x,p.y,0)).normalized()
            a=atan2(r.y,r.x)
            w=.0013*sin(9*a)+.0008*sin(17*a-1.3)
            x,y=((-.0011,-.005),(.0007,-.0008),(.0005,.0023),
                 (.0003,.0055),(.0,.007),(-.002,.007))[j]
            scale=(0.,0.,0.,.37,.85,1.)[j]
            radius=(1-scale)*p.xy.length+scale*.106+x+w*scale*.47
            row.append(r*radius+Z*(h+y+w*(1-.13*j)))
        rows.append(row)
    b.skin(rows,lambda i,j: g.m.turnback if j<3 else g.m.film)


def yoke(g):
    m=g.m; b=Batch()
    g.replace(g.l,'Yoke','Compression collar')
    # Smooth cylinder retained through both sides of the split bearing.
    h=-.75*LENGTH
    if g.high:
        # Sleeve .012 normally extends 104 mm past FOOT's boundary. The
        # spigot stays continuous even with a shorter replacement cover.
        z=FOOT_LIMIT-LENGTH
        b.turn(Z*z,Z,[(.075,0.),(.078,.004),(.078,.089),(.091,.097),(.091,.107)],m.dural,32)
        b.rod(Z*(z+.035),Z*(z+.048),.080,m.shoe,28)
        cuff_return(g,b,h)
    b.turn(Z*h,Z,[(.091,-.006),(.103,0),(.105,.009),(.104,.017),(.089,.024),(.089,.270),(.105,.274),(.105,.29)],m.dural,40)
    b.rod(Z*(h+.021),Z*(h+.029),.094,m.shoe,32)
    b.rod(Z*(h+.036),Z*(h+.043),.091,m.rim,32)
    b.turn(Z*(-.663*LENGTH),Z,[(.107,-.014),(.116,-.011),(.116,-.004),(.113,.001),(.113,.012),(.108,.016)],m.rim,40)
    b.rod(Z*(h+.05),Z*(h+.067),.090,m.shoe,36)
    if not g.fore:cradle(g,b,h)
    # The short engine-side return meets the ankle cuff.
    rows=[]
    for i,z in enumerate((.0,.005,.013,.031,.066,.071)):
        row=[]
        for j in range(19):
            phi=.044+3.05*j/18
            radius=(.106 if i<3 else .099)+.0025*sin(8*phi-i*.13)
            row.append(radius*radial(phi)+Z*(h+z+.001*sin(j)))
        rows.append(row)
    b.skin(rows,m.amber,False)
    g.emit(b,'Cylinder and gland',g.l)
    carriage=g.k.empty(g.name+'.Guided yoke',parent=g.l)
    for j,dz in g.keys:
        carriage.location.z=YOKE_Z+dz
        carriage.keyframe_insert('location',index=2,frame=j)
    finish_keys(carriage)
    b=Batch()
    # Undercut the sliding band and give the two machined lands a
    # small chamfer. Deliberately two different widths at the shoulders.
    profile=[(.094,-.100),(.105,-.097),(.106,-.095),(.106,-.086),(.100,-.082),
             (.1,-.065),(.109,-.057),(.109,-.054),(.1077,-.052),(.1077,-.0495),
             (.109,-.048),(.109,.036),(.108,.0375),(.108,.0395),(.109,.041),
             (.109,.043),(.105,.049),(.105,.059),(.102,.063)]
    b.turn(ZERO,Z,profile,m.dural,72 if g.high else 36)
    b.rod(-Z*.082,-Z*.075,.102,m.black,36)
    b.rod(-Z*.066,-Z*.058,.107,m.rim,48,.0012)
    b.rod(Z*.063,Z*.07,.097,m.shoe,36)
    for s in HAND:clevis(g,b,s)
    guide(g,b)
    g.emit(b,'Cheeks and gudgeons',carriage)
    if not (g.high or g.fore):
        guard(g,carriage)


def guard(g,carriage):
    # A short folded heat guard on the engine side of the two exposed
    # yokes. Its outer corners turn back towards the compression ring,
    # clear of the pin faces. The sleeve takes it along as the gear loads.
    m=g.m; b=Batch()
    rng=random.Random(1802+g.index)
    edge=.12 if g.name=='Aft' else .32
    rows=[]
    for j,(height,R) in enumerate(((-.072,.106),(-.066,.113),(-.049,.120),
                                  (-.016,.128),(.015,.121),(.048,.112),(.054,.105))):
        row=[]
        for i in range(31):
            t=i/30
            a=edge+(pi-2*edge)*t
            a+=.045*sin(a*2+g.index)+rng.uniform(-.016,.016)
            r=R+.004*sin(8*a+.5*j)+rng.uniform(-.003,.003)
            # Belt wrapping over the corners of the inboard clevis.
            shoulder=abs(cos(a))**6
            p=radial(a)*r
            p.x*=1.+.40*shoulder
            p.y+=.052*shoulder
            p.z=height+.004*sin(4*a+g.index)+rng.uniform(-.0024,.0024)
            row.append(p)
        rows.append(row)
    b.skin(rows,m.elbow,False,False,False)
    fasten(b,rows[0:2],range(31),.0017,m.double)
    fasten(b,rows[-2:],range(31),.0014,m.binding)
    for i in (1,26):
        fasten(b,rows[1:4],range(i,i+3),.0016,m.film)
    g.emit(b,'Inboard fold',carriage)


def tab(g,b,rows,cols,j,k,s,m):
    """Cut the short amber bridges on the bias. They follow the pleat
    within tenths of a millimetre. At one end a small corner folds back."""
    rng=random.Random(SEED*17+g.index*128+s*7+k)
    slope=rng.uniform(-.045,.066)
    gap=.00088 if k in (1,3) else .00111
    a=min(j+.215,len(rows)-3.45)
    width=(1.76 if k==0 else rng.uniform(.94,1.46))
    # Use the same crease position as the underlying cover.
    def contact(t,i,offset):
        t=max(.03,min(len(rows)-1.001,t))
        e=int(t)
        d=t-e
        p=rows[e][i].lerp(rows[e+1][i],d)
        return p+offset*V((p.x,p.y,0)).normalized()
    low=[]; high=[]
    for idx in cols:
        i=idx%len(rows[0])
        lo=a+idx*slope+rng.uniform(-.033,.03)
        hi=lo+width+rng.uniform(-.028,.033)
        if idx==cols[0] and k in (1,3):lo+=.106
        if idx==cols[-1] and k==0:hi-=.27
        low.append(lo)
        high.append(hi)
    cover=[]
    for f in (0.,.18,.37,.54,.63,.82,1.):
        line=[]
        for l,h,i in zip(low,high,cols):
            offset=gap+.00018*sin(2.4*i+g.index+f*.59)
            if i==0:offset+=.00035
            if f==1. and i==cols[0] and k==2:offset+=.00225
            if k==0 and f==.63 and i==1:offset+=.00175
            line.append(contact(l+(h-l)*f,i%len(rows[0]),offset))
        cover.append(line)
    # The adhesive is darker in the doubled part below the lap.
    b.skin(cover,lambda i,t: g.m.hem if i==0 or t==0 and k==2 else m,False)
    if g.high:
        for row in (cover[0],cover[-1]):
            b.skin([row,[p-V((p.x,p.y,0)).normalized()*.00039 for p in row]],g.m.hem,False)
    # Show just the doubled portion where the next piece catches a cut end.
    if k==0 or k==2:
        seam=[]
        for t in (.0,.21):
            seam.append([contact(h-t*(h-l),i%len(rows[0]),gap+.00078)
                         for l,h,i in zip(low[1:],high[1:],cols[1:])])
        b.skin(seam,g.m.tape,False)
    return (a,a+width)


def overlap(g,b,rows):
    # A lapped edge on the outboard black cover, cut short of the
    # polished throat. The lip is rolled under without a hanging edge.
    m=g.m
    path=[]
    for j,row in enumerate(rows[1:-1]):
        p=row[0]; q=row[1]
        r=V((p.x,p.y,0)).normalized()
        loose=.0024+.0015*sin(j*.81+g.index)+.0005*cos(3.21*j)
        path.append([p.lerp(q,.8)+r*.00081,p.lerp(q,.27)+r*loose,
                     p+r*(.0018+loose),p+r*.0003])
    b.skin(path,m.cloth,False)
    # One exposed selvedge peeking through the folded end.
    sec=[]
    for row in path[0:5]:
        p=row[-2]
        r=V((p.x,p.y,0)).normalized()
        sec.append([p+r*.00027,p.lerp(row[-1],.44)+r*.00027])
    b.skin(sec,m.oxide,False)


def boot(g,b,s,z0,z1,R,outer):
    """Long blanket over one half of a secondary. Gather at the ferrule.
    A raised, stitched lap runs under the little amber securing tabs.
    +Z along the tube, +Y up, the visible side of each pair opposite.
    """
    m=g.m; rng=g.rng; u=rng.uniform
    n=36 if g.high else 24
    count=(21 if g.high else 16) if not outer else (24 if g.high else 15)
    angle=(pi if s>0 else 0.)+s*(.41 if outer else .26)+u(-.052,.08)
    phase=u(0,tau)
    # A few pressure folds drawn towards the tape. Most of the sheet
    # between them is unstressed. The front shoulder does not match the back.
    runs=((.061,.26,1.51,.0042),(.29,.19,-1.42,.0039),
          (.42,.12,.97,.0028),(.59,.17,-1.13,.0046),(.885,.17,1.37,.0041))
    rows=[]
    for j in range(count+1):
        row=[]
        for i in range(n):
            t=(j+(0. if j in (0,count) else u(-.135,.135)))/count
            h=z0+(z1-z0)*t
            a=angle+tau*(i+(0 if i<=1 or i==n-1 else u(-.21,.21)))/n
            a+=sin(t*6+phase)*.039+.083*t
            ripple=abs(sin(a*4+t*1.63+sin(7*a-4*t)*.47+phase))-.628
            pinch=exp(-min(t,1-t)*15)
            p=.0021*ripple+.0011*sin(a*3+t*7-phase)+u(-.00084,.00078)
            p+=(.0016*abs(sin(a*13+t*3+phase))-.0034)*pinch
            da=(a-angle+pi)%tau-pi
            if not outer:
                for center,extent,dirn,height in runs:
                    at=(t-center)/extent
                    if abs(at)>1.:continue
                    d=(da+at*dirn+.15*sin(3*t+phase))/.237
                    p+=height*(1-at*at)*(max(0.,1-abs(d))-.60*exp(-abs(d+.88)))
                p+=.0017*sin(t*17+a*7+phase)*exp(-abs(da)*1.6)
                # One side of the lapped sheet stands just proud between
                # the tabs. On the shadow side the doubled thickness shows.
                if i==0:p+=.00125+.0021*abs(sin(11.6*t+.23*phase))
            else:
                # The outer cover takes the flatter faces of the absorber.
                # A little clearance under the four broad panels. Pinch
                # back on to the round ferrules at either end (LOOK 20).
                square=(abs(cos(da))**5+abs(sin(da))**5)**(-.2)
                w=min(1.,min(t,1.-t)*8.)
                edge_load=exp(-((min(t,1.-t)-.085)/.113)**2)
                p=p*.65+w*(R*(square-1.)+.0019*sin(3*a+phase+.4*t))
                p+=.0028*edge_load*sin(28*t+6*a+phase)*cos(5*a+phase)
                if i==0:p+=.0021
            if i==n-1:
                p-=.00054
                a+=tau*.72/n
            h+=.0014*sin(a*2+phase)+.0012*sin(a*5-3*t)
            row.append(radial(a)*(R+p)+Z*h)
        rows.append(row)
    finish=m.skin if outer else m.underlay
    def panel(i,j):
        if i==n-1:return m.black if outer else m.oxide
        if not outer:
            # The photograph of the north foot shows a satin panel at
            # the seam and a dark, crinkled return on the upper side.
            h=(i+.5)*tau/n
            if s>0:h=tau-h
            if .99<h<2.42:return m.liner
            if 3.75<h<=5.22:return m.seal
        return finish
    b.skin(rows,panel)
    if not outer:
        # Rolled edge of the overlap. Catch a glimpse of the inside at
        # one lifted corner just under the tight securing tab (5920).
        tabs=[]
        # Inner amber line caught under the panel, halted short of both ferrules.
        cut=round(n*(.96/tau))*(-s)
        fasten(b,rows[1:-1],range(cut,cut+2),.00087,m.hem)
        # The glint on this angled fold stops just short of the bridge.
        k=3 if g.high and s==-1 else count-6
        fasten(b,rows[k:k+2],range(-2,1),.00044,m.liner)
    for j in (0,-1):
        lip=[V((.92*p.x,.92*p.y,p.z+(.002 if j==0 else -.002))) for p in rows[j]]
        if j==0:b.skin([lip,rows[0]],finish)
        else:b.skin([rows[-1],lip],finish)
    # Shorter pieces double back at the cut edges of the cover.
    if not outer:
        phases=[.031,.275,.479,.865] if s<0 else [.06,.251,.588,.752]
        for k,f in enumerate(phases):
            j=int(round(f*count+u(-.48,.48)))
            a=-2 if (k+g.index)%2 else -3
            # The foil overlaps in the opposite direction on the other leg.
            cols=range(a,a+((8,6,7,6)[k] if n==36 else 5))
            tabs.append(tab(g,b,rows,cols,min(j,count-2),k,s,m.tab if k%2 else m.finger))
        # Keep the seam captive behind each bridge. It rises between
        # pieces of adhesive, with the largest lift at the cut edge.
        edge=[]
        for j,row in enumerate(rows):
            p=row[0]; q=row[1]; r=V((p.x,p.y,0)).normalized()
            t=j/count
            free=min(max(lo-j,j-hi,0.) for lo,hi in tabs)
            up=min(1.,max(0.,free-1.))
            lift=.00029+up*(.0014*abs(sin(10.44*t+phase))+.0037*exp(-((t-.193)/.056)**2))
            edge.append([p.lerp(q,.34)+r*.00021,p.lerp(q,.062)+r*lift,p+r*.00034])
        b.skin(edge,m.liner,False,False,False)
        fasten(b,rows[:2],range(n+1),.00112,m.film)
        # The silver backing sits beneath the adhesive bridge. Leave just
        # the turned corner visible clear of the cut end.
        fasten(b,rows[1:3],range(2,6),.00031,m.ni)
        if g.high:
            # Form the cuff back around the edge. A sliver of adhesive
            # shows under the collar where the seam starts to open.
            fasten(b,rows[-2:],range(-4,3),.00048,m.finger)
            i0=4 if s==-1 else -6
            fasten(b,rows[3:5],range(i0,i0+3),.00073,m.seal)
    else:
        overlap(g,b,rows)
        fasten(b,rows[-2:],range(n+1),.00075,m.binding)
        fasten(b,rows[:3],range(-3,3),.00068,m.binding)
        # The lower edge is rolled twice. The seam dives under its ties.
        idx=round(n*.14)*s
        flap=[]
        for j,row in enumerate(rows):
            p=row[idx%n]
            d=V((p.x,p.y,0)).normalized()
            t=Z.cross(d)
            loose=.0021+.0014*sin(.53*j+phase)
            flap.append([p+t*.003,p+d*loose+t*.001,p+d*(.002+loose)-t*.002,
                         p-t*.004+d*.001,p-t*.005-d*.0007])
        b.skin(flap,m.binding,False,False,False)
        for j in (1,count-2):
            fasten(b,rows[j:j+2],range(idx-1,idx+2),.0013,m.oxide)
        # Narrow traces of nickel peeking out at the two dissimilar
        # ends of the runner. Keep the centre free of patches.
        for start,stop in ((1,3),(count-5,count-2)):
            b.skin([[p[2],p[2].lerp(p[3],.39)-Z*.0003,p[3]]
                    for p in flap[start:stop]],m.keeper,False,False,False)


def brace(g,s):
    """Rigid inner and outer bodies with separate anchors. Axial travel
    takes place inside the dark sleeve. The pins hold at both ends."""
    m=g.m; high=g.high
    n=36 if high else 20
    near=g.k.empty(g.name+'.Piston',parent=g.p)
    outer=g.k.empty(g.name+'.Cylinder',parent=g.p)
    K=knee(s)
    for j,dz in g.keys:
        P=g.l.matrix_local@V((s*PIN_X,0,YOKE_Z+dz))
        q=(K-P).to_track_quat('Z','Y')
        for o,pos in ((near,P),(outer,K)):
            o.rotation_mode='QUATERNION'
            o.location=pos
            o.rotation_quaternion=q
            o.keyframe_insert('location',frame=j)
            o.keyframe_insert('rotation_quaternion',frame=j)
    finish_keys(near,outer)
    length=(K-P).length
    b=Batch()
    b.turn(ZERO,Z,[(.028,.010),(.024,.046),(.030,.053),(.044,.059),(.044,.095)],m.shoe,n)
    b.rod(Z*.049,Z*.062,.034,m.brass,6,.001)
    b.turn(ZERO,Z,[(.042,.061),(.054,.067),(.056,.073),(.056,.090),(.051,.094),(.051,.54)],m.dural,n)
    b.rod(.074*Z,.082*Z,.057,m.brass,n,.0012)
    boot(g,b,s,.081,.523,.060,False)
    b.turn(ZERO,Z,[(.052,.507),(.061,.519),(.061,.525),(.057,.527),(.057,.533),(.049,.534)],m.oxide,n)
    b.rod(.531*Z,.64*Z,.049,m.rim,n)
    b.rod(.535*Z,.538*Z,.0498,m.shoe,n,.0006)
    # A dry wiper under the sliding end. Only a narrow strip of bright
    # stock is visible between collars, even at peak extension.
    b.rod(.527*Z,.531*Z,.0577,m.keeper,n,.00065)
    b.rod(.517*Z,.521*Z,.062,m.rim,n,.001)
    g.emit(b,'Telescoping rod',near)
    b=Batch(); edge=.554-length
    b.rod(Z*edge,.006*Z,.063,m.shoe,n)
    b.turn(Z*edge,Z,[(.061,0.),(.07,.002),(.071,.009),(.069,.012),(.069,.026)],m.dural,n)
    b.rod(Z*(edge+.012),Z*(edge+.020),.071,m.black,n,.0011)
    b.rod(Z*(edge-.002),Z*(edge+.001),.059,m.shoe,n,.0005)
    boot(g,b,s,edge+.017,-.100,.075,True)
    b.rod(Z*(-.113),Z*(-.092),.072,m.oxide,n,.002)
    b.rod(Z*(-.094),Z*(-.071),.074,m.ni,n,.003)
    b.rod(Z*(-.077),Z*(-.056),.067,m.brass,n)
    g.emit(b,'Absorber',outer)


def toggle(g,s):
    """Lower truss latch locked over centre. The crosspiece and strut
    link stay on their shared pins. Only the secondary slides at load."""
    b=Batch(); m=g.m
    p=knee(s)
    a=X*s
    hinge=V((s*.817,-2.1,1.49))
    link=hinge-p
    u=link.normalized()
    w=a.cross(u).normalized()
    v=w.cross(a)
    # Outboard cheek of the retaining fork and inboard stop.
    shape=[(-.073,-.017),(-.044,-.072),(.012,-.079),(.071,-.055),
           (.189,-.018),(.197,.018),(.147,.046),(.027,.086),(-.042,.062)]
    plate(b,p+a*.066,v,w,shape,.026,m.oxide,.003)
    plate(b,p-a*.057,v,w,[(-.061,-.033),(.081,-.028),(.127,.014),
                          (.065,.042),(-.036,.038)],.014,m.dural)
    # X-axis hinge, peened end and split retainer.
    b.turn(p,a,[(.053,.071),(.056,.08),(.056,.094),(.051,.098),(.04,.1),(.04,.106)],m.dural,20)
    b.rod(p+a*.105,p+a*.110,.038,m.oxide,16)
    b.rod(p+a*.110,p+a*.127,.031,m.shoe,6,.003)
    b.rod(p+a*.125,p+a*.134,.016,m.rim,14,.001)
    b.rod(p+a*.131-.031*v,p+a*.131+.021*v,.0028,m.rim,7)
    b.rod(p+a*.13-.03*v,p+a*.122-.038*v-.013*w,.0025,m.rim,7)
    # Cam link disappears behind the plate before re-emerging at the pin.
    c=p+u*.162
    b.rod(c-.050*a,c+.145*a,.023,m.rim,16)
    b.rod(c+a*.122,c+a*.143,.032,m.oxide,12)
    b.rod(c+a*.143,c+a*.155,.016,m.brass,6)
    b.rod(c+a*.116,c+a*.126,.036,m.dural,18)
    b.rod(p+u*.150+a*.097,p+u*.355+a*.038,.017,m.shoe,10)
    b.rod(p+u*.307,p+u*.349,.044,m.rim,14)
    # Small dogleg on the exposed jaw catches just a sliver of light.
    q=p-.023*Y-.074*Z
    plate(b,q,a,Z,[(-.049,-.015),(.062,-.014),(.073,.025),(.048,.043),(-.035,.028)],.022,m.dural)
    b.rod(q-.036*Y,q-.011*Y,.011,m.shoe,6)
    b.rod(q-.040*Y,q-.034*Y,.009,m.brass,8)
    # Witness on the inboard end of the gold blanket.
    t=V((s*.83,-2.054,1.61))-p
    b.rod(p+t*.108,p+t*.13,.072,m.film,16)
    b.rod(p+t*.128,p+t*.134,.073,m.brass,16)
    g.emit(b,'Knee toggle',g.p)


def harness(g):
    """Three P-clips support each loom. Keep the slack between the clips."""
    b=Batch(); m=g.m; rnd=g.rng
    angle=(-2.93,-1.0,1.99,-2.05)[g.index]
    r=radial(angle); t=Z.cross(r)
    stations=[-.141,-.34,-1.08,-1.85,-1.957]
    pts=[]
    for i,z in enumerate(stations[:-1]):
        h=stations[i+1]-z
        bow=rnd.uniform(.01,.026) if i in (1,2) else .006
        for j in range(10):
            w=j/10.
            pts.append(r*(.131+sin(pi*w)*bow)+Z*(z+h*w)+t*.009*sin(pi*w))
    pts.append(.131*r+Z*stations[-1])
    b.line(pts,.0053,m.wire,9)
    for z in stations[1:1+N_CLAMPS]:
        b.box(.112*r+Z*z,.013*r,.019*t,.010*Z,m.oxide)
        c=Z*z+.131*r
        points=[c-.012*r-.019*t,c-.003*r-.013*t]
        for j in range(8):
            phi=pi*j/7
            points.append(c+.009*r*sin(phi)-.009*t*cos(phi))
        points.extend([c-.003*r+.013*t,c-.013*r+.027*t])
        b.skin([[p+Z*s*.008 for p in points] for s in HAND],m.rim,False)
        b.rod(c+Z*.011,c-Z*.011,.007,m.black,10)
        b.rod(c-r*.014+t*.017,c-r*.003+t*.017,.005,m.dural,7)
    # Sleeved sockets meet the cable tangentially. On sensor legs
    # the lower signal pair runs inside the thermal boot.
    for sign,z in ((1,stations[0]),(-1,stations[-1])):
        p=Z*z+r*.131
        b.box(p+sign*Z*.025-r*.018,Z*.014,r*.022,t*.014,m.oxide)
        b.rod(p-sign*.008*Z,p+sign*.024*Z,.009,m.black,14,.001)
        b.rod(p+sign*.004*Z,p+sign*.019*Z,.012,m.dural,12,.001)
        b.rod(p+sign*.012*Z,p+sign*.024*Z,.0128,m.brass,6)
        b.rod(p+sign*.021*Z,p+sign*.034*Z,.010,m.rim,14,.001)
    loom=g.emit(b,'Switch loom',g.l)
    # A little take-up of the cable slack on the same impulse as the
    # sliding bearing. Move the unsupported spans only. Both terminals
    # and all the P clips are part of the static basis, even at peak load.
    loom.shape_key_add(name='GEAR_Deployed',from_mix=False)
    flex=loom.shape_key_add(name='GEAR_Deceleration',from_mix=False)
    mesh=loom.data
    keys=mesh.shape_keys
    keys.name='GEAR_'+g.name+'.Cable response'
    # Only the first 41 x 9 points are cable. The two middle loops bow
    # differently because the lead crosses to the other side of the clamp.
    peak=(.0025,.0069,.0081,.0019)
    for j in range(len(pts)-1):
        span,step=divmod(j,10)
        f=step/10.
        gain=peak[span]*sin(pi*f)**1.65
        tangent=t*(.78 if (span+g.index)%2 else -.73)
        travel=(tangent+r*.48-Z*.26)*gain
        for index in range(j*9,(j+1)*9):
            flex.data[index].co+=travel
    flex.slider_min=-.5
    scale=(.68,.53,.87,1.)[g.index]
    decay=((0,0.),(2,1.),(5,-.341),(8,.147),(12,-.051),(16,0.))
    for df,factor in decay:
        flex.value=factor*scale
        flex.keyframe_insert('value',frame=PAD_CONTACT[g.name]+df)
    finish_keys(keys)


def radial(phi):
    return X*cos(phi)+Y*sin(phi)


def fasten(b,rows,ids,delta,m):
    """Very thin adhesive overlap following selected film vertices."""
    patch=[]
    cols=len(rows[0])
    for row in rows:
        lap=[]
        for i in ids:
            p=row[i%cols]
            lap.append(p+V((p.x,p.y,0)).normalized()*delta)
        patch.append(lap)
    b.skin(patch,m,loop=False,smooth=True)


def tucks(g):
    # A hand gathered the ends before the band was put on. Each long
    # pleat makes one trough beside a low ridge. Several die out halfway.
    r=random.Random(SEED*13+g.index)
    return [(tau*(i+r.uniform(-.48,.48))/N_TUCKS,r.uniform(.062,.185),
             r.uniform(-.31,.26),r.uniform(.004,.013),r.uniform(-.88,.88))
            for i in range(N_TUCKS)]


def pleat_depth(anchors,phi,t):
    d=0.
    for a,w,lean,h,bias in anchors:
        k=(phi-a-lean*t+pi)%tau-pi
        if abs(k)>4*w:continue
        b=k/(w*(.75+t*.45))
        d+=h*(1.-t*bias)*(.43*exp(-((b-1.3)**2)*.84)-exp(-abs(b)*1.78))
    return d


def stocking(g,upper):
    """Build one lattice, so binding tape pulls in the film without
    intersecting the high points of its folds."""
    m=g.m; b=Batch(); rng=g.rng; u=rng.uniform
    shell=(m.polished if g.name=='Aft' else m.ni) if upper else (
        m.gather if g.name=='Aft' else m.taut)
    anchors=None if upper else tucks(g)
    steps=UPPER_FACETS if upper else LOWER_FACETS
    z0,z1=(-.66*LENGTH,-.085*LENGTH) if upper else (-LENGTH+.121,-.75*LENGTH)
    ties=BINDINGS if upper else LOWER_TIES
    # Pairs of stations holding a strip, then free bays of foil between.
    pins=[(z0,0.,0.,0.)]
    grades=[]
    for j,(z,w) in enumerate(ties):
        # Nine turns above the yoke. The two black bands differ in width.
        # Three cable clips share their stations with tape. Looser tolerances
        # between those clips let the film sit differently on each strut.
        tol=.010 if upper and j in (0,4,8) else .034
        c=z+u(-tol,tol)
        width=w*u(.74,1.22)
        a=u(-pi,pi)
        skew=u(.007,.017)
        pins.append((c,width*.5,skew*cos(a),skew*sin(a)))
        grades.append(m.carbon if upper and j in (2,7) else
                      (m.double if (j+g.index)%4==0 else
                       (m.film if not upper or j in (0,5) else m.tape)))
    pins.append((z1,0.,0.,0.))
    rows=[]; materials=[]; laps=[]
    phase=u(0,tau); drift=u(-.11,.115)
    for i in range(len(pins)-1):
        start,end=pins[i:i+2]
        spacing=end[0]-start[0]-start[1]-end[1]
        count=max(4,round(spacing*(40 if not upper else 28)))
        pinch=u(-2.8,-.28)
        skew=u(-.89,.91)
        # A couple of longer tension creases fan out from the pulled edge.
        anchor=u(0,tau); gain=u(.7,1.22); fold=u(-1.2,1.5)
        def row(f,band=0):
            line=[]
            for j in range(steps):
                edge=(j%(steps//2)==0)
                s=f if band or f in (0,1) else f+u(-.29,.29)/count
                t=tau*(j+(0 if edge else u(-.23,.23)))/steps
                def bound(p):
                    a=p[2]*cos(t)+p[3]*sin(t)+.0009*sin(5*t+phase)
                    return p[0]+a if p[1] else p[0]
                if band:
                    h=bound(end)+end[1]*(2*f-1)
                else:
                    h=(bound(start)+start[1])*(1-s)+(bound(end)-end[1])*s
                phi=t+drift*(h-z0)+.012*sin(14*h+t+phase)
                # The copper facing is nearly flat, the outboard side has
                # long valleys across several bays and shorter sharp folds.
                loose=0 if band else sin(pi*s)**.65
                bend=.51*sin(3*t-4.4*h+phase)+.20*sin(11*h+6*t)
                flat=.49 if j<=steps//2 else 1.
                flute=abs(sin(5*t+phase+1.82*h+bend))-.61
                ripple=abs(sin(9*t-3.7*h+.4*sin(6*t+h)+phase))-.62
                ridge=.58-abs(sin(12*t+1.14*h+2.7*sin(2.3*t+phase)+.8*sin(4*h)))
                free=.61-abs(sin(4*t+4.3*s*fold+anchor+.74*sin(8*t-1.3*s+phase)))
                fold_d=1.-cos(phi-pinch-skew*s)
                local=exp(-fold_d*138)-.43*exp(-fold_d*21)
                # Hand pressure at each seam and an occasional wrinkle along it.
                delta=.008*flute+.006*ripple+.0029*ridge+.0023*bend
                delta+=(.0057*free+.0068*local+u(-.0016,.0016))*loose
                dr=delta*gain*(.29+loose*.92)*flat
                # A few longer, sharper creases cross the broad faces.
                # Weaken them where the tape has trapped the layer.
                if not band:
                    tension=max(0.,1.-abs((phi-pinch-fold*(s-.32)*.47+pi)%tau-pi)/.195)
                    dr+=.0069*loose*tension
                if anchors and not band:
                    travel=(h-z0)/(z1-z0)
                    gathered=pleat_depth(anchors,phi,travel)
                    dr=dr*.74+gathered*(.26+.93*loose)
                    # Near the end tape the boot is cinched down. Long
                    # creases branch as they leave the tape (LOOK 18).
                    if g.name=='Aft':
                        az=(phi+2.48+.31*sin(4.8*travel)+pi)%tau-pi
                        dr+=.009*loose*cos(az*17+.96*travel)*exp(-az*az*4.4)
                        dr-=.006*loose*max(0.,1-abs(az+.29)/.125)
                    if g.fore:dr-=.004*(1.-travel)**4
                    if g.name in ('Left','Aft'):
                        # Small convergent pulls on the lower two bands.
                        # Keep the deep valley of each fold beside its lip.
                        offset=1.64 if g.name=='Left' else 2.15
                        y=(phi+offset+pi)%tau-pi
                        for onset,angle,depth in ((.17,1.55,.009),(-.26,-.90,.006)):
                            x=(y-onset-angle*(s-.5))/.102
                            if abs(x)<3.8:
                                dr+=loose*depth*(max(0.,1.-abs(x))-.7*exp(-abs(x+.96)))
                r=(.110 if upper else .111)+dr+(.0032 if upper else .0019)*loose
                if j==0 or j==steps//2:r+=.0027 if not band else .0007
                if band:r+=.0016+u(-.0008,.0006)
                if h==z0 or h==z1:r-=.004
                line.append(radial(phi)*r+Z*h)
            return line
        for j in range(0 if not i else 1,count+1):
            if rows:materials.append(None)
            rows.append(row(j/count))
        if i==len(pins)-2:break
        # Lift just clear of the cover at the overlap. Avoid coincident faces.
        rows.append(row(.045,1)); materials.append(grades[i])
        if end[1]>.03:
            rows.append(row(.50,1)); materials.append(grades[i])
        rows.append(row(.952,1)); materials.append(grades[i])
        if i in (0,1,4,6):
            a=(-1.59,-2.49,-.65,-2.35)[(0,1,4,6).index(i)]+u(-.29,.25)
            laps.append((len(rows)-2,round(steps*a/tau)))
        materials.append(grades[i])
        rows.append(row(1.,1))
    # Make an actual turned-back end to the cover, against the piston.
    for v in (0,-1):
        rr=[V((p.x*.69,p.y*.69,p.z+(.003 if not v else -.003))) for p in rows[v]]
        if v: b.skin([rows[v],rr],shell)
        else:b.skin([rr,rows[v]],shell)
    def grade(i,j):
        facing=m.amber if upper else m.back
        if g.name=='Aft' and i>steps*.29 and i<steps*.49:facing=m.heat
        if i<steps//2:return materials[j] or facing
        if upper and g.name=='Left' and j<12:return materials[j] or m.liner
        if not upper and g.name=='Left' and i>steps*.68:return materials[j] or m.straw
        return materials[j] or shell
    b.skin(rows,grade)
    for j,k in laps:
        fasten(b,rows[j:j+2],range(k,k+6),.00135,m.tab if not upper else m.film)
    # Narrow longitudinal returns, caught to the sleeve underneath each lap.
    for i in (0,steps//2):
        fasten(b,rows,[i-1,i],.00078,m.film if not i else m.amber)
    # Relief in the vertical crease dies away against the first binding.
    # A narrow welt on the heavier face holds the edge. The copper flashes
    # on the two sides of it are interrupted at the transverse tape.
    if not upper:
        i=steps//2 if g.name in ('Aft','Front') else 0
        for j in range(len(rows)-1):
            if materials[j]:continue
            strip=[]
            for k in (j,j+1):
                p=rows[k][i]
                r=V((p.x,p.y,0)).normalized(); t=Z.cross(r)
                pull=.0038+.0024*cos(.54*k+g.index)
                strip.append([p-.0048*t-r*.0006,p-.0031*t+r*pull,
                              p+.0006*t+r*pull,p+.0078*t-r*.0003])
            b.skin(strip,m.double,False,False,False)
    o=g.emit(b,'Upper flight blanket' if upper else 'Ankle blanket',g.l)
    # A smooth cylinder averages opposite sides of a tight fold. Bias the
    # normals toward each broad face, leaving the adhesive more continuous.
    me=o.data
    normals=[]
    for f in me.polygons:
        mat=me.materials[f.material_index]
        a=.51 if mat in (m.ni,m.polished,m.taut,m.straw) else .17
        if mat==m.gather:a=.63
        normals.extend(me.vertices[i].normal.lerp(f.normal,a).normalized() for i in f.vertices)
    me.normals_split_custom_set(normals)


def sleeve(g):
    m=g.m; b=Batch()
    g.replace(g.l,'Amber sleeve','Leg tape')
    for o in parts(g.l,'Thermal sleeve'):
        # FOOT may already have assigned a private grade to the original
        # lower gold sleeve. Use the boundary in strut metres, not paint.
        if g.high and (o.name=='LM_Core.Thermal sleeve.012' or
                       min((o.matrix_local@v.co).z for v in o.data.vertices)<FOOT_LIMIT-LENGTH):
            continue
        if o not in g.retire:g.retire.append(o)
    b.turn(ZERO,Z,[(.099,-.269),(.100,-.235),(.095,-.223),(.095,-.041),(.088,-.036),(.088,-.01)],m.dural,20)
    b.rod(Z*(-.158),Z*(-.129),.099,m.tape,24)
    b.rod(Z*(-.21),Z*(-.196),.099,m.shoe,22)
    if not g.high:
        g.replace(g.l,'Strut gold line')
        b.rod(-Z*(LENGTH-.097),-Z*(LENGTH-.145),.077,m.rim,26,.002)
        stocking(g,False)
    stocking(g,True)
    g.emit(b,'Hinge cuffs',g.l)


def eyelets(g,lo,hi):
    return (lo+4,hi-5) if g.fore else (lo+5,lo+24,hi-6)


def flutes(g,me,rows,lo,hi):
    """Pinch the slack at the bead. Long fan folds between the tighter
    gathers give the inboard and outboard panels different reflections.
    Keep all six rows of the original underside in place."""
    n=DISH_STEPS
    rng=random.Random(SEED+46*g.index)
    # Leave some comparatively quiet spans between clusters of pinches.
    gathers=[(rng.randrange(n),rng.uniform(-.7,.6),rng.uniform(.8,2.6),
            rng.uniform(.007,.022),rng.choice((7,9,11,12))) for _ in range(N_FLUTES)]
    # In the hollow the foil fans out from the bright clamping ring. A
    # ridge has a long face to one side and a steep drop on the other.
    # Alternate broad runs of taut metal and crumpled pockets (LOOK 18).
    spokes=[(n*(k+rng.uniform(-.4,.4))/17, rng.uniform(-.83,1.3),
             rng.uniform(1.1,3.7),rng.uniform(.009,.024)) for k in range(17)]
    for j in range(6,23):
        for i,p in enumerate(rows[j]):
            a=V((p.x,p.y,0)).normalized()
            r=0.; h=0.
            for u,drift,width,depth,root in gathers:
                d=(i-u+drift*(j-root)+n*.5)%n-n*.5
                w=width*(1+.057*abs(j-root))
                if abs(d)>w*4:continue
                wgt=exp(-abs(j-root)*.29)*depth
                r+=wgt*(-exp(-abs(d/w)*1.8)+.46*exp(-((d/w-1.3)**2)*.62))
                h-=.42*wgt*exp(-abs(d/w)*1.36)
            if lo<=i<=hi and j<=13:
                # Draw the loose wall back at the rosettes. The new
                # layer at the lower edge wrinkles between the fasteners.
                for k in eyelets(g,lo,hi):
                    x=(i-k)*.0133
                    y=LIP_PROFILE[j-6][1]-.015
                    r-=.016*exp(-((x/.024)**2+(y/.037)**2))
                    r+=.006*sin(132*x-92*y)*exp(-(abs(x)*20+abs(y)*17))
                    h+=.0059*cos(56*x+y*61)*exp(-(abs(x)*16+abs(y)*11))
            if j>=10:
                for u,lean,width,depth in spokes:
                    bend=lean*(j-14) + .53*sin(j*.71+.46*u)
                    q=((i-u+bend+n*.5)%n-n*.5)/width
                    if abs(q)>4:continue
                    v=depth*min(1.,(j-9)*.117)
                    h+=v*(max(0.,1-abs(q))-.65*exp(-abs(q+.97)*1.47))
                    r+=.35*v*exp(-abs(q)*1.76)
            scale=min(1.,(j-5)*.4,(23-j)*.35)
            p+=scale*(r*a+h*Z)
            me.vertices[j*n+i].co=p
    me.update()
    # Keep break lines on the outer wall. Mix back toward the shared
    # smooth normals on the interior and underside.
    normals=[]
    for face in me.polygons:
        j=face.index//n
        amount=(.58 if j<11 else .65) if 6<=j<22 else .15 if 3<=j<6 else 0.
        normals.extend(me.vertices[i].normal.lerp(face.normal,amount).normalized()
                       for i in face.vertices)
    me.normals_split_custom_set(normals)


def lunar_powder(nt,node,amount):
    # Dry, matte fines stick directly to the thermal film.
    wire=nt.links.new
    p=nt.nodes['Principled BSDF']
    powder=node('BsdfDiffuse',124,721)
    powder.inputs['Color'].default_value=shared._rgba(shared.MARE)
    powder.inputs['Roughness'].default_value=.83
    mix=node('MixShader',500,496)
    wire(amount,mix.inputs[0]); wire(p.outputs[0],mix.inputs[1])
    wire(powder.outputs[0],mix.inputs[2])
    out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    out.location=(815,410)
    wire(mix.outputs[0],out.inputs['Surface'])


def skid_rub(g,me,rr):
    """Dust caught on the lowest pleats, strongest on the leading side.
    Use the actual bed at rest. Store a field on the existing covering,
    letting the dry rub advance only as that particular dish takes load.
    """
    n=DISH_STEPS
    rest=Euler(B.REST_ROT).to_matrix()@Matrix.Rotation(g.index*pi/2,3,'Z')
    attr=me.attributes.new(name='GEAR_LowerEdge',type='FLOAT',domain='POINT')
    # The pad can gather grains above the static bed as it passes through
    # a low moving lip. Measure travel in the local direction of each skid.
    landing=PAD_CONTACT[g.name]
    p0,r0=B.pose(landing)
    first=V(p0)+Euler(r0).to_matrix()@Matrix.Rotation(g.index*pi/2,3,'Z')@V((0,-B.LM_PAD_R,0))
    travel=(V(B.PAD_CENTRES[g.name])-first).xy.normalized()
    for i,p in enumerate(rr[6]):
        d=rest@p
        toward=max(0.,travel.dot(d.xy.normalized()))
        phi=tau*i/n
        # Narrow clots catch in the leading folds. Only a fine broken
        # trace further up the foil, away from the contact patch.
        ridge=.014+.028*toward+.011*sin(7*phi+g.index)+.008*sin(23*phi)
        streak=max(0.,.76*sin(11*phi+g.index)+.38*sin(37*phi+.2)+.21*cos(5*phi))
        ridge+=streak*(.009+.029*toward)
        world=V(B.PAD_CENTRES[g.name])+d+rest@Z*B.JOINT[2]
        bed=B.height(world.x,world.y)
        for j in range(2,12):
            q=rest@rr[j][i]
            height=world.z-d.z+q.z
            v=(bed+ridge+.026-height)*30
            plume=.33*streak*toward*max(0.,1.-abs(j-7)*.2)
            # Film over the pressure ridge retains a skim of grains.
            # Keep a broken tide mark against the bed. Only a few tongues
            # reach the vertical edge, never the dish or the roll on top.
            run=.56+.22*sin(6*phi+.7*g.index)+.17*sin(14*phi-g.index)+.19*cos(27*phi)
            skim=max(0.,min(1.,(.085+.035*toward+.017*streak+bed-height)*18))
            rub=skim*run*(.83+.48*toward)
            attr.data[j*n+i].value=min(1.,max(0.,v)+plume+max(0.,rub))
    # Preserve the reflection model of the surrounding cover. Only the
    # contact strip uses this node tree, with no alpha or displaced surface.
    mat=(g.m.edge if g.fore else g.m.gold).copy()
    mat.name='GEAR_'+g.name+'.Skid rub'
    nt=mat.node_tree; wire=nt.links.new
    coords=next(t for t in nt.nodes if t.type=='TEX_COORD')
    def node(kind,x,y):
        item=nt.nodes.new('ShaderNode'+kind); item.location=(x,y)
        return item
    v=node('Attribute',-1260,830); v.attribute_name=attr.name
    grain=node('TexNoise',-1300,560)
    wire(coords.outputs['Object'],grain.inputs['Vector'])
    grain.inputs['Scale'].default_value=245; grain.inputs['Detail'].default_value=3.
    patch=node('Math',-1000,760); patch.operation='MULTIPLY_ADD'
    patch.inputs[1].default_value=4.13; patch.inputs[2].default_value=-1.155
    patch.use_clamp=True; wire(grain.outputs['Fac'],patch.inputs[0])
    mask=node('Math',-790,840); mask.operation='MULTIPLY'
    wire(patch.outputs[0],mask.inputs[0]); wire(v.outputs['Fac'],mask.inputs[1])
    amount=node('Math',-586,770); amount.operation='MULTIPLY'
    wire(mask.outputs[0],amount.inputs[0])
    for j,value in ((landing,0.),(landing+4,.21),(landing+10,.82),(landing+16,.987)):
        amount.inputs[1].default_value=value
        amount.inputs[1].keyframe_insert('default_value',frame=j)
    finish_keys(nt)
    nt.animation_data.action.name=mat.name+'.Settle'
    lunar_powder(nt,node,amount.outputs[0])
    index=len(me.materials); me.materials.append(mat)
    for face in me.polygons:
        if 3<=face.index//n<=10 and face.material_index in (0,3):face.material_index=index


def settle_outer_fold(g,o,lo,hi):
    """Wrinkle the soft lower wall at load, above the measured sole.
    Leave the fastened shield, ties and the folded hem in their own seats.
    A handful of crinkles stand at the leading edge, a little less on aft.
    """
    n=DISH_STEPS
    rest=Euler(B.REST_ROT).to_matrix()@Matrix.Rotation(g.index*pi/2,3,'Z')
    # Express south / leading in each foot frame. The rigid pad stays put.
    axis=rest.transposed()@V((.42,-.91,0))
    az=atan2(axis.y,axis.x)
    o.shape_key_add(name='GEAR_Unloaded',from_mix=False)
    loaded=o.shape_key_add(name='GEAR_Set in lower return',from_mix=False)
    shape=o.data.shape_keys
    shape.name='GEAR_'+g.name+'.Flange'
    for i in range(n):
        if lo-2<=i<=hi+2:continue
        a=tau*i/n
        d=(a-az+pi)%tau-pi
        inward=0.
        for offset,w,depth in ((-1.33,.19,.004),(-.83,.10,.006),
                                (-.61,.087,.009),(-.083,.23,.005),(.61,.18,.007)):
            u=(d-offset)/w
            inward+=max(0.,1.-abs(u))**1.55*depth
        if not inward:continue
        for j,fac in ((6,1.),(7,.56),(8,.21)):
            vert=loaded.data[n*j+i]
            vert.co+=(-radial(a)+Z*(.66+.21*sin(47*a)))*(fac*inward)
    for dt,v in ((0,0.),(3,.15),(7,.81),(11,1.),(16,.955)):
        loaded.value=v
        loaded.keyframe_insert('value',frame=PAD_CONTACT[g.name]+dt)
    finish_keys(shape)


def dish_surface(g):
    m=g.m; rng=g.rng; u=rng.uniform
    o=parts(g.pad,'Pad blanket')[0]
    me=o.data.copy(); me.name='GEAR_'+g.name+'.Fluted basin'
    me.materials[0]=m.gold
    me.materials.append(m.facing)
    me.materials.append(m.amber)
    me.materials.append(m.edge)
    me.materials.append(m.turnback)
    n=DISH_STEPS
    assert len(me.vertices)==(6+len(LIP_PROFILE))*n
    # A few pinches, not a lathe rib per station. Each draws down a
    # different distance, especially on the tucked side below the hem.
    creases=[(tau*(j+u(-.38,.39))/N_PINCHES,u(-.014,.009),u(.031,.096),
              u(-.013,.012),u(-.011,.004),rng.choice([7,10,12,14])) for j in range(N_PINCHES)]
    phase=u(0,tau)
    rows=[[me.vertices[n*j+i].co.copy() for i in range(n)] for j in range(6)]
    for j,(radius,height) in enumerate(LIP_PROFILE,6):
        row=[]
        for i in range(n):
            t=tau*i/n
            phi=t+u(-.005,.006)+.008*sin(7*t+.43*j+phase)
            d=0.; h=0.
            for a,da,w,slope,dh,k in creases:
                x=t-a-slope*(j-k)
                if x>pi:x-=tau
                if x<-pi:x+=tau
                if abs(x)>w*2.6:continue
                v=x/w
                fall=exp(-abs(v)*1.63-(j-k)**2*.017)
                d+=da*fall*(1.-v*.63)
                h+=dh*fall
            edge=min(1.,(j-5)*.4,(24-j)*.25)
            ripple=.0032*sin(t*4+phase-.3*j)+.0016*sin(8*t+.2*j+phase)
            ripple+=.002*sin(t*23+sin(.64*j+7*t))+.0013*sin(t*36-.18*j)
            z=height+edge*(h+.0025*sin(6*t+.27*j+phase)+.002*sin(19*t-.41*j)+u(-.0027,.0027))
            r=radius+edge*(d+ripple+u(-.0025,.0028))
            if j==6:
                r0=rows[5][i].xy.length
                r=.5*r+.5*(radius+.47*(r0-.417))
            p=radial(phi)*r+Z*z
            me.vertices[j*n+i].co=p
            row.append(p)
        rows.append(row)
    # Inboard shield. Narrow exposed seam under a turned grey facing,
    # well clear of the foil at the measured bottom of the dish.
    lo,hi=(17,61) if g.fore else (23+g.index,85-g.index)
    flutes(g,me,rows,lo,hi)
    for p in me.polygons:
        ring,i=divmod(p.index,n)
        if lo<=i<hi and 6<=ring<13:
            p.material_index=1 if ring<12 else 2
        elif g.fore and 4<=ring<=10:p.material_index=3
        elif 11<=ring<19:p.material_index=4
    skid_rub(g,me,rows)
    me.update()
    o.data=me
    settle_outer_fold(g,o,lo,hi)
    g.replace(g.pad,'Folded hem','Splice')
    return rows,lo,hi


def return_fold(g,b,rr,lo,hi):
    # A double turn at the bottom of the inboard shield. Use the same
    # vertices as the basin, varying only the hem depth and thickness.
    rows=[]
    for fold,lift in ((-.22,.0003),(-.23,.0022),(-.05,.0028),(.08,.0020),(.35,.0008)):
        row=[]
        for i in range(lo,hi+1):
            p=rr[6][i]
            d=rr[5 if fold<0 else 7][i]-p
            a=V((p.x,p.y,0)).normalized()
            w=1+.32*sin(i*.34+g.index)+.24*cos(i*1.27)
            r=lift*(.93+.18*sin(2.87*i))
            row.append(p+d*abs(fold)*w+r*(a*.86-Z*.60))
        rows.append(row)
    def grade(i,j):
        if j==1:return g.m.copper
        if j==2:return g.m.scuff
        return g.m.facing
    b.skin(rows,grade,False)


def hems(g,rr,lo,hi):
    m=g.m; b=Batch(); u=g.rng.uniform
    # Roll the lip in six lengths, overrun each cut a finger width.
    n=DISH_STEPS; w=n//HEM_SECTORS
    indices=[lo,(lo+hi)//2+5,hi,lo+3*w-12,lo+4*w+3,lo+5*w-5,lo+n]
    for j,(s,e) in enumerate(zip(indices,indices[1:])):
        rows=[]
        for inset,lift in ((-.001,-.0065),(.004,-.0045),(.0048,.002),(.0025,.004),(-.0015,.006)):
            row=[]
            for i in range(s,e+2):
                p=rr[10][i%n]
                r=V((p.x,p.y,0)).normalized()
                t=(.0007 if j%2 else -.00055)
                row.append(p+r*(inset+t+u(-.00037,.00033))+Z*(lift+.0013*sin(.241*i+j)))
            rows.append(row)
        b.skin(rows,(m.cover if j<=1 else (m.film if j in (2,4) else m.gold)),False)
        # Seaming tape runs over the top. Doubled, uneven ends.
        k=e if j!=5 else lo
        width=g.rng.choice([2,3,4])
        rows=[]
        for t in range(7,16):
            row=[]
            for i in range(k-1,k+width):
                p=rr[t][i%n]
                a=V((p.x,p.y,0)).normalized()
                lift=.0062 if t==10 else .0021
                row.append(p+lift*(a*cos(max(0,t-10)*.47)+Z*sin(max(0,t-10)*.47)))
            rows.append(row)
        b.skin(rows,m.ni if j in (0,1) and not g.fore else m.tape,False)
    # Recessed ties at the ends of the engine-side guard. No marks on the sole.
    return_fold(g,b,rr,lo,hi)
    # A compressed foil gutter runs just below the curl of the shield.
    # Its upper and lower halves return opposite reflections.
    rim=[]
    for height,lift in ((.24,.0006),(.37,.0031),(.59,.0036),(.64,.0011)):
        line=[]
        for i in range(lo,hi+1):
            t=height+.073*sin(.35*i)+.036*sin(1.51*i+g.index)
            p=rr[8][i].lerp(rr[9][i],t)
            line.append(p+V((p.x,p.y,0)).normalized()*lift)
        rim.append(line)
    b.skin(rim,lambda i,j: m.tab if j==1 else m.seal,False,False,False)
    # Finger-wide doubled returns against three gathered pleats. Offset
    # the cuts to avoid a set of radial lines at equal azimuths.
    for first,span,length in ((hi+7,3,5),(hi+28+g.index*7,2,6),(lo-46,4,4)):
        flap=[]
        for j in range(11,12+length):
            strip=[]
            for i in range(span+1):
                p=rr[j][(first+i)%n]
                r=V((p.x,p.y,0)).normalized()
                lift=.0017+(.006 if i==1 else 0.)*sin(pi*(j-11)/(length+1))
                strip.append(p+(r*cos((j-10)*.39)+Z*sin((j-10)*.39))*lift)
            flap.append(strip)
        b.skin(flap,m.turnback if length!=6 else m.film,False,False,False)
    for i in eyelets(g,lo,hi):
        p=rr[8][i]; a=V((p.x,p.y,0)).normalized()
        b.rod(p-a*.005,p+a*.0039,.015,m.oxide,16,.0015)
        b.rod(p+a*.003,p+a*.0061,.0108,m.dural,14,.0011)
        b.rod(p+a*.005,p+a*.008,.005,m.rim,6)
    g.emit(b,'Hem rolls and splices',g.pad)


def socket(g):
    m=g.m; b=Batch()
    b.turn(Z*.052,Z,[(.092,-.004),(.10,.001),(.10,.008),(.095,.013)],m.rim,32)
    for j in range(N_SOCKET_BOLTS):
        t=j*tau/N_SOCKET_BOLTS; r=radial(t)
        b.rod(r*.127+Z*.02,r*.127+Z*.024,.015,m.shoe,12)
        if j%2:
            tangent=Z.cross(r)
            b.box(r*.103+Z*.052,.014*r,.009*tangent,.011*Z,m.dural)
    # Bright crescent on the keeper. Most of it stays under the gaiter.
    pts=[.098*radial(t*.10+g.index*.7)+.063*Z for t in range(12,26)]
    b.line(pts,.0019,m.dural)
    # Flat facets on the castellated ring, countersunk at the keepers.
    # Catch the lower edge above the plunging boot in ground return.
    for j in range(N_SOCKET_BOLTS):
        t=(j+.5)*tau/N_SOCKET_BOLTS
        u=radial(t); v=Z.cross(u)
        c=u*.109+Z*.038
        plate(b,c,v,Z,[(-.026,-.017),(.024,-.017),(.015,.011),
                       (.008,.022),(-.009,.022),(-.014,.013)],.012,m.dural,.001)
        b.rod(c+u*.006,c+u*.013,.008,m.oxide,10,.001)
        b.rod(c+u*.012,c+u*.016,.005,m.rim,6)
    c=Z*.059
    b.turn(c,Z,[(.089,.005),(.096,.005),(.098,.008),(.096,.012),
                (.091,.014),(.086,.012)],m.dural,24,False,False)
    # The pad shaft leans out of the socket. The tape is pulled tight
    # beneath the loose boot, leaving a little of the ball clear.
    g.emit(b,'Socket retainers',g.pad)
    b=Batch()
    cuff=[]
    if g.fore:
        # A little more of the machined neck is exposed above the ball on
        # the ladder side. Its lower bevel catches a strip of ground light.
        b.turn(Z*(-LENGTH),Z,[(.076,.085),(.080,.098),(.091,.103),(.096,.11),
              (.096,.115),(.095,.119),(.087,.121)],m.bead,32,False,False)
        b.rod(Z*(.104-LENGTH),Z*(.108-LENGTH),.096,m.keeper,32,.0009)
    for row,(z,r) in enumerate(((.101,.079),(.107,.092),(.113,.094),(.126,.101),
                               (.143,.105),(.158,.099))):
        ring=[]
        for i in range(52):
            phi=tau*i/52
            radius=r+.0023*sin(7*phi+g.index+.37*row)+.0018*sin(21*phi+row*.16)
            ring.append(radial(phi)*radius+Z*(z-LENGTH+.0015*cos(phi*6+.73*row)))
        cuff.append(ring)
    b.skin(cuff,lambda i,j: m.seal if j<2 else (m.film if j==2 else m.turnback),
           True,False,False)
    if g.fore:
        # Turn back the last centimetre of the thin blanket onto the
        # doubled film. Keep it underneath the heavier inboard section.
        rows=[]
        for z,r in ((.118,.094),(.120,.108),(.126,.111),(.132,.108)):
            row=[]
            for i in range(40):
                a=i*tau/40
                row.append(radial(a)*(r+.0016*sin(a*7))+
                           Z*(z-LENGTH+.0026*sin(a*3-.17)+.0006*sin(a*13)))
            rows.append(row)
        b.skin(rows,m.seal,True,False,False)
    g.emit(b,'Boot binding',g.l)


def dish(g):
    rows,lo,hi=dish_surface(g)
    hems(g,rows,lo,hi)
    socket(g)


def drag_finish(g):
    """First a flash where the foil rubs through, then dull in the cut."""
    m=g.k.mat(g.name+' tip','B7894B',.76,.32)
    p=m.node_tree.nodes.get('Principled BSDF')
    for df,col,metal,rough in ((0,'B7894B',.76,.32),(4,'BDB7A9',.83,.30),
                                (16,'78726B',.50,.50),(55,'57524C',.33,.62)):
        for key,v in (('Base Color',shared._rgba(col)),('Metallic',metal),('Roughness',rough)):
            a=p.inputs[key]
            a.default_value=v
            a.keyframe_insert('default_value',frame=SENSOR_TOUCH[g.name]+df)
    finish_keys(m.node_tree)
    m.node_tree.animation_data.action.name='GEAR_'+g.name+'.End rub'
    return m


def sensor_hinge(g):
    m=g.m; b=Batch()
    p=V(B.PROBE_HINGE)
    # A pair of bosses under the edge, with cable fastened on the
    # right spindle. The original contact hinge is just below centre.
    for side in HAND:
        x=side*X
        plate(b,p+x*.042,Y,Z,[(-.032,.004),(-.018,-.011),(.024,-.009),
                               (.053,.028),(.031,.048),(-.024,.026)],.012,m.dural)
        b.rod(p+x*.044,p+x*.056,.024,m.oxide,16,.002)
        b.rod(p+x*.056,p+x*.063,.014,m.brass,6)
        b.rod(p+x*.061,p+x*.067,.007,m.rim,10)
    b.line([p+.057*X,p+.075*X+Z*.011,p+.076*X+Z*.022,
            p+.069*X+Z*.023-Y*.025,p+.064*X+Z*.017-Y*.044,
            p+.063*X-Y*.07],.0031,m.wire)
    g.emit(b,'Boom spindle',g.pad)


def dusty_boom(g):
    # Last few millimetres of metal exposed between the smaller hummocks.
    # The patch stays put with the folding tube, even if the base shifts.
    mat=blanket('5mil',.25,.109,.78,'.'+g.name+' boom')
    nt=mat.node_tree; wire=nt.links.new
    coords=next(t for t in nt.nodes if t.type=='TEX_COORD')
    def node(kind,x,y):
        item=nt.nodes.new('ShaderNode'+kind); item.location=(x,y)
        return item
    z=node('SeparateXYZ',-1350,805)
    wire(coords.outputs['Generated'],z.inputs[0])
    cover=node('Math',-1120,831); cover.operation='SUBTRACT'
    wire(z.outputs[2],cover.inputs[1])
    for j,value in BURIAL[g.name]:
        cover.inputs[0].default_value=value
        cover.inputs[0].keyframe_insert('default_value',frame=j)
    finish_keys(nt)
    nt.animation_data.action.name=mat.name+'.Burial'
    feather=node('Math',-900,831); feather.operation='MULTIPLY'
    wire(cover.outputs[0],feather.inputs[0])
    feather.inputs[1].default_value=8.
    feather.use_clamp=True
    grain=node('TexNoise',-1350,583)
    grain.inputs['Scale'].default_value=70.; grain.inputs['Detail'].default_value=3.6
    wire(coords.outputs['Object'],grain.inputs[0])
    patch=node('Math',-800,588); patch.operation='MULTIPLY_ADD'
    wire(grain.outputs[0],patch.inputs[0])
    patch.inputs[1].default_value=2.1; patch.inputs[2].default_value=-.34
    patch.use_clamp=True
    amount=node('Math',-560,773); amount.operation='MULTIPLY'
    wire(patch.outputs[0],amount.inputs[0]); wire(feather.outputs[0],amount.inputs[1])
    lunar_powder(nt,node,amount.outputs[0])
    return mat


def sensor(g):
    m=g.m; b=Batch(); rng=g.rng
    pivot=B.ob('LM_Core.'+g.name+' Probe pivot')
    sensor_hinge(g)
    # The shared 32 mm tube, lock indicator and three ferrules remain.
    stem=parts(pivot,'Probe stem')[0]
    me=stem.data.copy(); me.name='GEAR_'+g.name+'.Drawn tube'
    me.materials[0]=dusty_boom(g)
    stem.data=me
    for side in HAND:
        a=side*X
        b.box(.019*a-.057*Z,.003*a,.014*Y,.039*Z,m.dural)
        b.rod(.020*a-.043*Z,.026*a-.043*Z,.007,m.oxide,6)
    # Conductors relax a few mm between their retaining strips. Route
    # through the hinge axis so the wires cannot separate when folding.
    pts=[.054*X,.031*X-.009*Z,.023*X-.024*Z]
    knots=[.025]+[t+rng.uniform(-.01,.01) for t in PROBE_TIES]+[1.635]
    for i,h in enumerate(knots[:-1]):
        end=knots[i+1]
        for j in range(5):
            f=j/5.
            x=(.019 if i else .022)+sin(f*pi)*.0031
            pts.append(X*x+Y*.0031*sin(f*pi+i*.73)-Z*(h*(1-f)+end*f))
    pts.append(-1.63*Z+X*.019)
    b.line(pts,.0023,m.wire)
    for i,h in enumerate(knots[1:-1]):
        l=rng.uniform(.007,.013)
        b.rod(-h*Z+X*.002,(l-h)*Z+X*.002,.0205,m.tape if i in (0,3,4) else m.oxide,14)
    # Thin head guard with two sensing channels and a scraped metal toe.
    foot=B.PROBE_LENGTH
    q=-Y if g.name=='Left' else Y
    rub=drag_finish(g)
    g.replace(pivot,'Reed switches')
    b.rod(-1.696*Z,-1.587*Z,.022,m.gold,16)
    b.rod(-1.60*Z,-1.586*Z,.025,m.tape,18,.0018)
    rows=[]
    for j in range(9):
        z=-foot+.002+.0135*j
        row=[]
        for i in range(22):
            p=radial(i*tau/22)
            row.append(Z*(z+rng.uniform(-.001,.001))+p*(.024+rng.uniform(-.001,.002)))
        rows.append(row)
    b.skin(rows,m.film)
    for s in HAND:
        a=X*s*.012
        b.box(-1.647*Z+a+q*.019,.008*X,.006*q,.051*Z,m.dural)
        b.box(-1.666*Z+a+q*.025,.006*X,.0014*q,.031*Z,rub)
        b.rod(-1.621*Z+a+.024*q,-1.621*Z+a+.028*q,.0034,m.shoe,8)
        b.line([Z*(-1.655-.006*i)+a+q*.0263 for i in range(7)],.00085,m.rim,5)
    b.rod(-(foot-.011)*Z,-foot*Z,.0238,rub,20,.0014)
    g.emit(b,'Travelling reed shoes',pivot)


def ladder(g):
    """Leave the shared rails, standoffs and nine rungs on their primary.
    Reproduce the channels and the swaged end of each hollow tread."""
    b=Batch(); m=g.m
    for s in HAND:
        a=s*.5*RAIL_CENTRES*X-Y*.201
        centre=a-Z*1.256
        # A shallow rolled channel, with little returns at the corners.
        b.box(centre+s*.0142*X,.00046*X,.019*Y,.959*Z,m.oxide)
        # Span the lower end with a rolled cap. Clean metal, with a line
        # of handling polish down the exposed corner, before the first EVA.
        cap=a-Z*2.216
        plate(b,cap,X,Y,[(-.015,-.017),(-.011,-.023),(.011,-.023),
                         (.015,-.017),(.015,.017),(.011,.023),
                         (-.011,.023),(-.015,.017)],.008,m.keeper,.0012)
        for r in HAND:
            b.box(centre+s*.015*X+r*Y*.019,.003*X,.0029*Y,.957*Z,m.dural)
            b.rod(centre+s*.017*X+r*Y*.020-Z*.955,centre+s*.017*X+r*Y*.020+Z*.955,.0028,m.bead,10)
            p=cap+s*.017*X+r*Y*.019
            b.rod(p+Z*.004,p+Z*.025,.0039,m.oxide,10,.00075)
        for j in range(N_RUNGS):
            p=a-Z*(.34+RUNG_PITCH*j)+Y*.001
            b.turn(p,s*X,[(.015,.012),(.018,.016),(.018,.018),(.016,.020),(.012,.021)],m.dural,16)
            b.rod(p+s*X*.0205,p+s*X*.022,.0098,m.shoe,14)
            b.rod(p+s*X*.022,p+s*X*.0235,.006,m.rim,10,.0003)
            b.rod(p-s*X*.017,p-s*X*.028,.0178,m.dural,14,.0012)
        # Keeper, backing plate and little bolt at each standoff.
        for z in (-.335,-1.976):
            p=a+Z*z
            bracket=[(-.024,-.032),(.028,-.032),(.056,-.010),(.056,.016),(.018,.032),(-.024,.032)]
            plate(b,p-s*X*.016,Y,Z,bracket,.006,m.oxide,.001)
            for offset in (-.023,.023):
                b.rod(p+s*X*.014+Z*offset,p+s*X*.023+Z*offset,.005,m.brass,6)
            q=(p+Y*.201-X*(s*.254))*.57+p*.43
            b.rod(q,p,.018,m.dural,12)
            b.rod(q,q.lerp(p,.115),.021,m.shoe,12)
    g.emit(b,'Ladder channels and rung ends',g.l)


def case(g):
    b=Batch(); m=g.m
    # The 1.20 metre case is stowed behind the left rail, in two saddles.
    c=V((-.235,-.124,-1.245))
    b.box(c-.040*X,X*.0011,Y*.027,Z*.579,m.oxide)
    b.box(c-.041*X-.024*Y,X*.0013,Y*.0021,Z*.579,m.rim)
    for s in HAND:
        a=c+Z*.58*s
        b.box(a,X*.041,Y*.042,.0075*Z,m.dural)
        z=-1.726 if s==-1 else -.752
        a=V((c.x,c.y,z))
        b.box(a-Y*.047-X*.013,.020*X,.018*Y,.014*Z,m.oxide)
        b.box(a-X*.044,.003*X,Y*.016,Z*.013,m.dural)
        b.rod(a-X*.045,a-X*.051,.008,m.brass,6)
        b.rod(a-X*.031+Y*.041,a+X*.036+Y*.041,.005,m.shoe,10)
    # Snub the cover and secure both edges. No lettering visible.
    c=V((0,-.117,-1.31))
    for s in HAND:
        p=c+s*X*.111
        b.rod(p-Z*.087-Y*.023,p+Z*.087-Y*.023,.005,m.dural,10)
        b.box(c+s*Z*.102-Y*.024,X*.109,Y*.003,Z*.008,m.shoe)
        b.rod(c+s*Z*.102-Y*.024,c+s*Z*.102-Y*.032,.006,m.rim,6)
    b.line([c+Z*.102-Y*.028,c+.082*Z-Y*.048,c+X*.015+.060*Z-Y*.046,
            c+X*.028+.080*Z-Y*.034,c+X*.026+.102*Z-Y*.027],.002,m.wire)
    g.emit(b,'Closed case and plaque hardware',g.l)


def porch(g):
    b=Batch(); m=g.m
    root=B.ob(B.DESCENT)
    # Form the thin top sheet with a shallow rib and rolled upper edge.
    # Leave the structural deck, bracing and bent handles in place.
    g.replace(root,'Corrugation')
    for j in range(N_PORCH_RIBS):
        p=V((0,-1.951-.031*j,3.4454))
        profile=[(-.011,-.002),(.011,-.002),(.010,.004),(.006,.0115),
                 (.004,.0125),(-.004,.0125),(-.006,.0115),(-.01,.004)]
        plate(b,p,Y,Z,profile,.805,m.tape,.0006)
    for s in HAND:
        a=V(B.PORCH)+s*X*.405
        b.box(a,X*.006,Y*.57,Z*.032,m.oxide)
        b.box(a+Z*.03,X*.01,Y*.57,Z*.003,m.rim)
        for j in range(7):
            c=a+Y*(.515-.172*j)
            b.rod(c+s*X*.006,c+s*X*.012,.008,m.dural,6)
        p=V((s*.35,-3.01,3.39))
        b.box(p-.016*Z,.032*X,.033*Y,.017*Z,m.oxide)
        b.rod(p-Y*.046-.013*Z,p+Y*.032-.013*Z,.016,m.rim,12)
    g.emit(b,'Porch ridges and stringers',root)


def fitted_cover(g,b,o,first,last,kind,rng):
    """Pull the common 26 x 23 wrap onto wide flats. Keep its endpoints,
    wall fitting and folded pin. The upper flight cover has a looser hem."""
    m=g.m
    me=o.data.copy()
    me.name='GEAR_'+g.name+'.'+kind+' facing'
    u=(last-first).normalized()
    r=Z.cross(u).normalized()
    z=u.cross(r)
    ph=rng.random()*tau
    sleeve=kind=='Upper outrigger'
    low=kind=='Lower folding truss'
    grade=m.cloth if sleeve else (m.film if low else m.copper)
    radius=.116 if sleeve else (.067 if low else .082)
    me.materials[0]=grade
    n=26; count=22
    assert len(me.vertices)==n*(1+count)
    rows=[]
    for j in range(count+1):
        row=[]
        for i in range(n):
            f=(j+(rng.uniform(-.23,.23) if 0<j<count else 0))/count
            t=tau*(i+rng.uniform(-.16,.16))/n
            if not sleeve and j in (2,3,4,16,17,19,20):
                # Hold the edge of the binding almost straight. The slack
                # between these bands takes the shrinkage of the film.
                f=j/count+.0024*sin(t+ph)+.0007*sin(4*t+ph)+.08*(f-j/count)
            A=.5*sin(2*t+ph+4*f)+.54*sin(5*t-3*f+ph)
            ridge=.5-abs(sin(5*t+ph+3*f+A))
            wave=sin(8*t-2*f+ph)*.4+sin(12*f+6*t+ph)*.43
            pr=1+(ridge*.087+.042*wave+rng.uniform(-.023,.020))
            direction=r*cos(t)+z*sin(t)
            if sleeve:
                pr+=.112*sin(pi*f)-.186*f+.057*sin(13*f+ph)
                pr-=.075*exp(-.9*(j-8)**2)+.066*exp(-1.3*(j-16)**2)
                # Looser lower lap of the black blanket, tacked between hinges.
                pr+=.074*sin(10*f-5*t+ph)+.116*A+rng.uniform(-.053,.072)
                pr+=.116*(.6-abs(sin(3*t+2.8*f+ph+.54*sin(11*f))))
                if i==20:pr+=.137
                direction-=.21*z*sin(pi*f)
                direction+=.13*z*sin(t)*sin(pi*f)
            else:
                pr+=.045*sin(22*f+ph)*(1-f)
                pr+=.045*sin(3*t+ph+sin(7*f))+.031*sin(8*t-5*f+ph)
                if i==4:pr+=.04
                if low and j<3:pr+=.076
            p=first.lerp(last,f)+radius*pr*direction
            row.append(p)
            me.vertices[j*n+i].co=p
        rows.append(row)
    me.update()
    if sleeve:
        # Distinct angular panel folds with a little continuity across the
        # larger turns. Avoid the smooth, inflated look of a tube.
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)==4],
                              quad_method='BEAUTY')
        bm.to_mesh(me); bm.free(); me.update()
        normals=[me.vertices[i].normal.lerp(f.normal,.616).normalized()
                 for f in me.polygons for i in f.vertices]
        me.normals_split_custom_set(normals)
    else:
        # The longitudinal overlap doubles the 5 mil on the stove side.
        # Leave the opposite face of the diagonal clean, with two bound ends.
        me.materials.append(m.heat if not low else m.double)
        for face in me.polygons:
            j,i=divmod(face.index,n)
            if i in (8,9,10,11,12,13,14) and j<count:face.material_index=1
        # Distributed changes of reflection on the dark amber diagonals.
        normals=[me.vertices[i].normal.lerp(f.normal,.57 if low else .69).normalized()
                 for f in me.polygons for i in f.vertices]
        me.normals_split_custom_set(normals)
    o.data=me
    # Closely fitted lashing taken from the actual edge of the cover.
    def edge(j):
        c=first.lerp(last,j/count)
        row=[]
        for p in rows[j]:
            d=p-c
            row.append(p+(d-u*d.dot(u)).normalized()*(.00185 if sleeve else .00078))
        return row
    if sleeve:
        # Replace the cylindrical heat strip and the short anchor ring
        # with a return made from the fitted faces themselves.
        b.skin([edge(i) for i in range(4)],m.copper)
        end=edge(3)
        rim=[p.lerp(q,.33) for p,q in zip(end,edge(4))]
        b.skin([end,rim],m.tab)
        b.skin([rim,[p.lerp(q,.04) for p,q in zip(rim,rows[4])]],m.brass)
        for j in (8,16):
            width=rng.uniform(.18,.43)
            inner=edge(j-1); mid=edge(j); outer=edge(j+1)
            b.skin([[p.lerp(q,width) for p,q in zip(mid,inner)],mid,
                    [p.lerp(q,width) for p,q in zip(mid,outer)]],m.black)
        # A turned under-flap. The two cuts do not quite line up. Tension
        # pulls the heavier refractory film into angular pockets between pins.
        lip=[]
        for j in range(3,22):
            row=edge(j)
            line=[]
            for i,height in ((16,.001),(17,.009),(19,.019),(20,.02),(20,.002)):
                p=row[i]
                drop=height*(.83+.35*sin(j*.8+ph)+.43*sin(j*1.62+ph))
                line.append(p-z*drop-r*height*.55)
            lip.append(line)
        b.skin(lip,m.cloth,False,False,False)
        # The stitched underside opens enough to show a narrow metal
        # return at the root. A loose lip at one side, tighter opposite.
        for start,stop in ((4,8),(11,18)):
            curl=[]
            for j in range(start,stop):
                v=lip[j-3][-2]
                curl.append([v,v-z*.003+r*.002,v-z*.0045+r*.006])
            b.skin(curl,m.oxide if start==4 else m.binding,False)
        # A few adhesive tabs under the lower seam.
        for j in (4,12,18):
            k=19 if j!=4 else 18
            b.skin([edge(j)[k:k+4],edge(j+1)[k:k+4]],m.oxide if j!=4 else m.tape,False)
    else:
        for j in ((3,16) if low else (2,19)):
            base=edge(j)
            b.skin([base,[p.lerp(q,.34) for p,q in zip(base,edge(j+1))]],m.tape)
        b.skin([edge(j)[3:5] for j in range(1,22)],m.double if low else m.amber,False)
        # Narrow pick-ups on the two edges. No second sleeve or shadow
        # across the hollow truss. Leave the larger panels uninterrupted.
        for i in (11,24):
            seam=[]
            for j in range(3,20):
                row=edge(j)
                v=(row[i]-first.lerp(last,j/count)).normalized()
                a=row[i]; c=row[i+1]
                seam.append([a,a.lerp(c,.24)+v*(.0024+.0012*cos(.85*j+ph)),a.lerp(c,.49)])
            b.skin(seam,m.double if i==11 else m.copper,False,False,False)


def outriggers(g):
    b=Batch(); m=g.m
    g.replace(g.p,'Heat strip','Anchor')
    rng=random.Random(SEED+936+g.index)
    for o in parts(g.p,'Upper outrigger','Diagonal','Lower folding truss'):
        kind=o.name.split('.')[1]
        s=1 if o.data.vertices[0].co.x>0 else -1
        start=V((s*.83,-2.053,3.035)) if kind=='Upper outrigger' else V((s*.83,-2.054,1.61))
        end=knee(s) if kind=='Lower folding truss' else HEAD
        fitted_cover(g,b,o,start,end,kind,rng)
    for s in HAND:
        # Lower folding attachment and the hinge joining the diagonal.
        pivot=V((s*.839,-2.089,1.56))
        u=X*s
        b.turn(pivot,u,[(.054,.046),(.059,.055),(.059,.078),(.051,.086),(.039,.09)],m.oxide,16)
        b.rod(pivot+u*.084,pivot+u*.098,.042,m.rim,18,.001)
        b.rod(pivot+u*.098,pivot+u*.123,.023,m.shoe,6,.003)
        b.rod(pivot+u*.117,pivot+u*.13,.012,m.brass,10)
        for side in HAND:
            p=pivot+X*.052*side
            plate(b,p,Y,Z,[(-.138,.01),(-.133,-.054),(.009,-.066),
                              (.058,-.017),(.051,.099),(-.045,.09)],.014,m.copper,.002)
        # The free tail of the latch spring seats under the truss shoe.
        d=(knee(s)-pivot).normalized()
        b.rod(pivot+d*.12,pivot+d*.17,.074,m.oxide,16)
        b.rod(pivot+d*.124,pivot+d*.132,.077,m.brass,16)
        spring=[pivot+d*.16+Z*(-.049),pivot-.09*Y-.06*Z+u*.06]
        spring.extend(pivot+.081*u+.065*(Y*cos(t*.44)+Z*sin(t*.44)) for t in range(7,24))
        spring.append(pivot+u*.048-.06*Y+.038*Z)
        b.line(spring,.0034,m.shoe,6)
        # Small folded saddle on the outriggers at the upper trunnion.
        p=HEAD+s*X*.089
        b.turn(p,u,[(.079,.002),(.083,.009),(.082,.031),(.073,.036),(.073,.041)],m.copper,18)
        b.rod(p+u*.040,p+u*.046,.056,m.oxide,14)
        b.rod(p+u*.056,p+u*.07,.029,m.dural,6,.002)
        # Raised cheek between the pin and the pale upper hinge. The
        # diagonal load path disappears behind the outer flange (LOOK 17).
        plate(b,p+u*.027,Y,Z,[(-.078,-.079),(.020,-.119),(.101,-.064),
                               (.086,.017),(.026,.071),(-.053,.056)],.014,m.keeper,.003)
        a=p+u*.041+Y*.038-Z*.073
        b.rod(a-u*.015,a+u*.003,.017,m.shoe,12,.0013)
        b.rod(a+u*.002,a+u*.010,.012,m.brass,6,.001)
        # Tuck a short, doubled tongue of Kapton behind the open jaw.
        # End it on the yoke so it cannot cross the triangle of daylight.
        flap=[]
        for j in range(7):
            f=j/6
            c=p+u*(.024-.022*f)-Z*(.046+.079*f)
            flap.append([c+Y*dy+u*(.009*sin(i*3.6+f)+.006*cos(1.8*j))
                         for i,dy in enumerate((-.041,-.024,-.004,.018,.047))])
        b.skin(flap,m.film,False,False,False)

    g.emit(b,'Outrigger hems and folding pins',g.p)


def crosspiece(g):
    """Folded transverse tube. Only the two longitudinal legs have a
    darkened, locally lifting inboard return (reported in inspection)."""
    m=g.m; b=Batch()
    rng=random.Random(SEED+433+g.index)
    g.replace(g.p,'Cross tube')
    half=B.KNEE[0]; c=V((0,*B.KNEE[1:]))
    rows=[]; n=26; count=48
    phase=rng.uniform(0,tau)
    hot=g.name in ('Front','Aft')
    for j in range(count+1):
        row=[]
        for i in range(n):
            a=(i+rng.uniform(-.11,.11))*tau/n
            x=half*(-1+2*(j+(0 if j in (0,count) else rng.uniform(-.29,.29)))/count)
            rr=.049+.0018*sin(5*a+x*6+phase)+.0015*cos(14*x+2*a)
            rr+=rng.uniform(-.0021,.0024)
            if i==24:rr+=.003
            row.append(c+X*x+(Y*cos(a)+Z*sin(a))*rr)
        rows.append(row)
    def surface(i,j):
        if hot:
            a=(i+.5)*tau/n
            x=rows[j][i].x
            heat=(.5+.5*cos(a+.56))**.45
            heat-=(abs(x+(.135 if g.fore else -.087))/(.88 if g.fore else .67))**1.26
            heat+=.07*sin(a*2+15*x)+.07*sin(a*8+5*x+phase)
            if heat>.62:return m.carbon
            if heat>.24:return m.scuff
            if heat>.11:return m.copper
        return m.film
    b.skin(rows,surface)
    if hot:
        j0=10 if g.fore else 22
        length=18 if g.fore else 10
        patch=[]
        for j in range(length+1):
            v=sin(j*pi/length)
            edge=[]
            for i in range(19,25):
                p=rows[j0+j][i]
                pull=(24-i)*v
                edge.append(p-Z*(.001+.006*pull*(.97+.49*sin(j*2.7)))
                            +Y*(.001+.002*pull))
            patch.append(edge)
        b.skin(patch,m.scuff if g.fore else m.binding,False)
        b.skin([[p[0],p[0]+Y*.002-Z*.002,p[0]+Y*.005] for p in patch],m.film,False)
    for s in HAND:
        for x,h,metal in ((1.006,.034,m.tape),(.904,.013,m.brass)):
            b.rod(c+s*x*X,c+s*(x+h)*X,.054,metal,18)
    g.emit(b,'Folding crosspiece',g.p)


def truss(g):
    g.replace(g.p,'Secondary brace','Brace insulation','Knee lug')
    for s in HAND:
        brace(g,s)
        toggle(g,s)
    outriggers(g)
    crosspiece(g)


def build():
    c=bpy.data.collections.new('GEAR')
    bpy.context.scene.collection.children.link(c)
    k=shared._Kit('GEAR_LM'); k.collection=c
    m=Finish(k)
    old=[]
    for name in SIDES:
        g=Leg(name,k,m)
        yoke(g)
        truss(g)
        harness(g)
        sleeve(g)
        if not g.high:
            dish(g)
            if g.fore:
                ladder(g)
                case(g)
                porch(g)
            else:sensor(g)
        old.extend(g.retire)
    for o in old:
        o.hide_render=True
        o.hide_set(True)
