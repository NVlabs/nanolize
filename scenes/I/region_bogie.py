"""F-WTSS / I.  Main gear below the gland. All measurements in metres.

Separate the axle, piston, leg and both rotating halves of the torque link.
Their axes coincide with the permanent carriers in shared._gear.  Only the
link angles, local grease, clips and short leads are animated here.
The pins run along local Y. Negative Y is the camera side of S.

The early drawing supplies the open scissor outline, exposed pin ends,
forked beam and forward cylinder. Reliefs, keepers, terminals and patina
are staged at those dimensions. Every swept profile is in part space.
Edit FINISH for material values, knee() for the solver, cheek() for the
relief, pivot() for the main lock assembly and feed() for the fixed pipes.
"""
import math
from math import atan2, cos, sin, pi, tau, sqrt
from random import Random
import bpy
from mathutils import Vector as V
import base
import shared

SEED = 376091
SIDES = ('S','P')
HANDS = (-1,1)
ENDS = ((-1,'F'),(1,'A'))
LOCKS_PER_END = 3
KEEPER_PHASE = .36
STUD_PCD = .184
BRAKE_BOLTS = 10
LINK_SUBSTEPS = 8
# Extra samples cover even the last small recoil of the leg.
LINK_END = base.NOSE_TOUCH - 1
LUG_STEPS = 25
CAST_STAMP_HEIGHT = .010
ARM_LIGHT_GRAINS = 39
ARM_EDGE_FLAKES = 21
POLISH_STREAKS = 7
WIRE_TURNS = 14
WIRE_RADIUS = .00094
GUARD_TURNS = 12
GUARD_PITCH = .0069
HOSE_R = .0108
HOSE_DIP = .0081
AX = base.PITCH/2
Z = -base.AXLE_DROP
L = base.LINK_LENGTH
U, D = V(base.UPPER_LUG), V(base.LOWER_LUG)
Y = (0,1,0)
PREFIX = 'BOGIE_'
M = {}
COL = None

# sRGB, polished fraction, mean roughness, relief in micrometres.
FINISH = {
    'cheek': ('9FA4A4', .54,.398,109),
    'lower': ('828487', .53,.417,121),
    'forge': ('A5A9A9', .51,.421,158),
    'web':   ('878888', .39,.52,275),
    'body':  ('81848A', .52,.411,109),
    'cut':   ('B5B5AF', .85,.31,26),
    'nut':   ('A1A3A0', .73,.339,68),
    'steel': ('757880', .79,.346,70),
    'seat':  ('58575A', .68,.39,63),
    'bronze':('947857', .77,.39,40),
    'heat':  ('584940', .65,.51,75),
    'turned':('A6A8A7', .84,.302,47),
    'ring':  ('78797B', .81,.355,45),
    'race':  ('858582', .78,.32,54),
    'keeper':('AAACA8', .70,.33,61),
    'rub':   ('C4BCAC', .74,.29,68),
    'wash':  ('644830', .39,.37,119),
    'ash':   ('35343A', .42,.57,100),
    'blue':  ('363943', .52,.53,110),
    'hose':  ('29292D', .02,.56,78),
    'lay':   ('998766', .04,.59,92),
    'oil':   ('38291D', .14,.20,47),
    'dust':  ('736152', .08,.79,250),
    'old':   ('B97F42', .09,.53,76),
    'wire':  ('DFE1DA', .76,.238,21),
    'lockwire': ('C8BFAF', .55,.328,30),
    'zinc':  ('BBBDBA', .59,.326,42),
    'slot':  ('201F22', .27,.49,26),
}

def materials():
    """Scales refer to real part coordinates. Grey, stippled forgings against
    hotter, machined faces. The castings take residue inside the pocket returns.
    The turning marks use the pin's own axis, so they survive the folding move."""
    M.clear()
    for key,(color,metal,rough,grain) in FINISH.items():
        m=M[key]=bpy.data.materials.new(PREFIX+key)
        m.diffuse_color=shared._linear('#'+color)
        m.use_nodes=True
        nt=m.node_tree
        p=nt.nodes.get('Principled BSDF')
        p.location=(380,180)
        nt.nodes.get('Material Output').location=(720,180)
        p.inputs['Metallic'].default_value=metal
        def setin(sock,val):
            if isinstance(val,bpy.types.NodeSocket): nt.links.new(val,sock)
            else: sock.default_value=val
        def node(kind,x,y):
            n=nt.nodes.new('ShaderNode'+kind)
            n.location=(x,y)
            return n
        def op(kind,x,y,*values,clip=False):
            n=node('Math',x,y)
            n.operation=kind
            n.use_clamp=clip
            for i,val in enumerate(values): setin(n.inputs[i],val)
            return n.outputs[0]
        def mix(x,y,fac,a,b):
            q=node('MixRGB',x,y)
            for i,val in enumerate((fac,a,b)): setin(q.inputs[i],val)
            return q.outputs[0]
        def ramp(x,y,fac,steps):
            q=node('ValToRGB',x,y)
            ramp=q.color_ramp
            for i,(pos,c) in enumerate(steps):
                e=ramp.elements[i] if i<2 else ramp.elements.new(pos)
                e.position=pos
                e.color=c if not isinstance(c,str) else shared._linear('#'+c)
            setin(q.inputs[0],fac)
            return q.outputs[0]
        def remap(fac,x,y,lo,hi,a,b):
            q=node('MapRange',x,y)
            for i,v in enumerate((fac,lo,hi,a,b)): setin(q.inputs[i],v)
            return q.outputs[0]
        def noise(sz,detail,y,co=None):
            tex=node('TexNoise',-1690,y)
            setin(tex.inputs['Vector'],patcoords if co is None else co)
            tex.inputs['Scale'].default_value=sz
            tex.inputs['Detail'].default_value=detail
            tex.inputs['Roughness'].default_value=.64
            return tex.outputs[0]
        xyz=node('TexCoord',-1980,190).outputs['Object']
        shift=node('VectorMath',-1890,935)
        shift.operation='ADD'
        setin(shift.inputs[0],xyz)
        setin(shift.inputs[1],node('ObjectInfo',-2090,910).outputs['Random'])
        patcoords=shift.outputs[0]
        link=key in ('cheek','lower')
        cast=link or key in ('forge','web','body')
        cut=key in ('turned','ring','race')
        patina=noise(17. if link else 21.5 if cast else 39.,5,780)
        mottle=noise(142,3,430)
        grainmap=noise(460 if cast else 660,2,80)
        # Coarse oxidation in local pockets broken into smaller individual flecks.
        base_factor=op('MULTIPLY',-1410,730,patina,.40 if link else .64)
        f=op('MULTIPLY_ADD',-1210,730,mottle,.60 if link else .36,base_factor)
        if link:
            f=op('MULTIPLY_ADD',-1180,1040,f,.46,.27)
        elif cast:
            f=op('MULTIPLY_ADD',-1180,1040,f,.70,.15)
        tint=tuple(m.diffuse_color[:3])
        dark=tuple(v*k for v,k in zip(tint,(.55,.49,.431) if cast else (.75,.71,.67)))+(1.,)
        light=tuple(k*v for k,v in zip((1.32,1.33,1.35) if cast else (1.21,1.23,1.25),tint))+(1.,)
        albedo=ramp(-1000,830,f,[(.33,dark),(.68,light),(.48,m.diffuse_color)])
        gloss=remap(f,-1000,495,.32,.67,rough+.176,rough-.138)
        height=grainmap
        if cast:
            soil=node('Attribute',-1430,-325)
            soil.attribute_name=PREFIX+'soil'
            s=op('MULTIPLY_ADD',-1220,-320,mottle,2.15,-.29)
            shadow=op('MULTIPLY',-1000,-310,s,soil.outputs['Fac'],clip=True)
            dust=ramp(-720,60,patina,[(.35,'392E28'),(.69,'8A7661')])
            albedo=mix(-408,790,shadow,albedo,dust)
            gloss=op('MULTIPLY_ADD',-408,445,shadow,.135,gloss)
            pits=remap(grainmap,-975,78,.342,.427,-.61,.0)
            height=op('ADD',-385,-146,grainmap,pits)
            if key in ('web','body','forge'):
                soot=node('Attribute',-1550,-2540)
                soot.attribute_name=PREFIX+'soot'
                soot=op('MULTIPLY',-1070,-2530,soot.outputs['Fac'],
                        remap(f,-1340,-2820,.32,.63,1.39,.25),clip=True)
                cold=ramp(-828,-2750,patina,[(.31,'272629'),(.71,'504641')])
                albedo=mix(-612,-2570,soot,albedo,cold)
                gloss=op('MULTIPLY_ADD',-428,-2520,soot,.175,gloss)
            # A trace of binder on the cast finish.
            p.inputs['Coat Weight'].default_value=.078
            p.inputs['Coat Roughness'].default_value=.31
            if link or key in ('body','forge'):
                # Forging compound remains in the recessed channel. The flats
                # either side have been wiped many more times than its floor.
                pocket=node('Attribute',-1660,-1875)
                pocket.attribute_name=PREFIX+'hollow'
                scale=op('MULTIPLY_ADD',-1370,-1850,patina,-.72,1.25)
                dirt=op('MULTIPLY',-1070,-1850,pocket.outputs['Fac'],scale,clip=True)
                ground=ramp(-840,-1870,mottle,[(.27,'393839'),(.71,'777874'),(.46,'545251')])
                albedo=mix(-651,-1850,dirt,albedo,ground)
                gloss=op('MULTIPLY_ADD',-427,-1920,dirt,.184,gloss)
                # The proud shoulders take the wiping cloth. Harder contact at
                # the two rolled edges, interspersed with small bare patches.
                wear=node('Attribute',-1650,-1500)
                wear.attribute_name=PREFIX+'burnish'
                grainspots=op('MULTIPLY_ADD',-1410,-1485,grainmap,.34,mottle)
                bare=remap(grainspots,-1220,-1490,.45,.81,.04,1.)
                polish=op('MULTIPLY',-990,-1460,wear.outputs['Fac'],bare,clip=True)
                albedo=mix(-710,1115,polish,albedo,shared._linear('#CCCBC5'))
                gloss=mix(-700,1480,polish,gloss,(.191,.191,.191,1))
                alloy=op('MULTIPLY_ADD',-688,-1379,polish,.43,metal)
                setin(p.inputs['Metallic'],alloy)
                height=op('MULTIPLY_ADD',-422,-1439,polish,-1.45,height)
            if key=='cheek':
                # Thin film squeezed under the grease fittings and wiped
                # down into the corners of the relief. A local mask gives
                # the larger clumps a cause and retains bare areas between.
                stains=[]
                for j,(point,radius) in enumerate((
                       ((.045,-.164,.006),.023),((L-.050,-.118,.008),.019),
                       ((.106,-.161,.017),.021),((.399,-.117,.014),.017))):
                    delta=node('VectorMath',-1720,-640-226*j)
                    delta.operation='DISTANCE'
                    setin(delta.inputs[0],xyz)
                    setin(delta.inputs[1],point)
                    stains.append(remap(delta.outputs['Value'],-1510,-640-237*j,
                                        .002,radius,1.,0.))
                # At both thrust washers, old seepage extends past the wet
                # meniscus. Thin enough to read the casting underneath.
                for i,(centre,land) in enumerate((((.002,-.165,.0024),.031),
                                                   ((L,-.121,.002),.0415))):
                    delta=node('VectorMath',-1790,-2270-262*i)
                    delta.operation='DISTANCE'
                    setin(delta.inputs[0],xyz)
                    setin(delta.inputs[1],centre)
                    stains.append(remap(delta.outputs['Value'],-1490,-2270-262*i,
                                        land-.001,land+.011,1.,0.))
                smear=stains[0]
                for j,t in enumerate(stains[1:]):
                    smear=op('MAXIMUM',-1290+j*187,-702-j*150,smear,t)
                particles=remap(mottle,-1075,-1420,.32,.61,.32,1.34)
                rag=remap(patina,-1075,-1600,.37,.59,1.34,.56)
                rag=op('MULTIPLY',-823,-1525,rag,particles)
                damp=op('MULTIPLY',-600,-850,smear,rag,clip=True)
                albedo=mix(-145,751,damp,albedo,shared._linear('#382A1D'))
                gloss=op('MULTIPLY_ADD',-145,451,damp,-.185,gloss)
                setin(p.inputs['Coat Weight'],op('MULTIPLY_ADD',-389,-660,
                                                  damp,.50,.078))
                alloy=op('MULTIPLY_ADD',-167,-963,damp,-.35,alloy)
            if link:
                # Grit sticks to a thin, elongated trace of oil against the
                # downhill return of the slot. Its dry fringe loses the
                # reflection of the steel. Keep the rest of the floor clean.
                high=key=='cheek'
                taper=node('VectorMath',-1810,-3380)
                taper.operation='MULTIPLY'
                setin(taper.inputs[0],xyz)
                scale=V((.48 if high else .35,.68,1.))
                setin(taper.inputs[1],scale)
                ends=None
                for j,(x,z,radius) in enumerate(((.104,.018,.012),(.399,.014,.014)) if high
                                         else ((.108,-.017,.014),(.384,-.015,.009))):
                    y,w=shoulder(x,high)
                    at=V((x,-y-w+.005,z))
                    dist=node('VectorMath',-1570,-3330-j*218)
                    dist.operation='DISTANCE'
                    setin(dist.inputs[0],taper.outputs[0])
                    setin(dist.inputs[1],tuple(k*v for k,v in zip(scale,at)))
                    f0=remap(dist.outputs['Value'],-1350,-3320-j*228,.001,radius,1.,0.)
                    ends=f0 if j==0 else op('MAXIMUM',-1110,-3350,f0,ends)
                # Fine particles collect in islands inside the older stain.
                crust=op('MULTIPLY_ADD',-1410,-3920,grainmap,.82,mottle)
                mask=remap(crust,-1130,-3830,.68,1.12,.08,1.28)
                field=op('MULTIPLY',-910,-3460,ends,mask)
                deposit=remap(field,-700,-3450,.105,.645,0.,.84 if high else .53)
                clay=ramp(-668,-3720,crust,[(.55,'271E1A'),(1.,'79624B'),(.87,'433528')])
                albedo=mix(96,869,deposit,albedo,clay)
                gloss=mix(96,589,deposit,gloss,(.555,.555,.555,1.))
                height=op('MULTIPLY_ADD',-296,-3460,deposit,2.24,height)
                cover=op('MULTIPLY_ADD',-395,-3730,deposit,-.94,1.)
                setin(p.inputs['Metallic'],op('MULTIPLY',50,-1032,cover,alloy,clip=True))
        elif cut:
            axis=node('VectorMath',-1440,-230)
            axis.operation='MULTIPLY'
            setin(axis.inputs[0],xyz)
            setin(axis.inputs[1],(1.,0.,1.))
            dist=node('VectorMath',-1220,-230)
            dist.operation='LENGTH'
            setin(dist.inputs[0],axis.outputs[0])
            phase=op('MULTIPLY_ADD',-1000,-228,dist.outputs['Value'],6120.,grainmap)
            groove=op('SINE',-810,-230,phase)
            height=op('MULTIPLY_ADD',-392,-50,groove,.15,grainmap)
            gloss=op('MULTIPLY_ADD',-392,255,groove,.052,gloss)
        elif key in ('blue','heat'):
            # Local X runs aft. Each pair shares a centre after folding X.
            # Heat from the torque tube leaves oil-brown rings with narrow,
            # cooler blue edges. The halo breaks where the old surface flaked.
            radial=node('VectorMath',-1440,-305)
            radial.operation='ABSOLUTE'
            setin(radial.inputs[0],xyz)
            across=node('VectorMath',-1230,-305)
            across.operation='MULTIPLY'
            setin(across.inputs[0],radial.outputs[0])
            setin(across.inputs[1],(1.,0.,1.))
            dist=node('VectorMath',-1020,-300)
            dist.operation='DISTANCE'
            setin(dist.inputs[0],across.outputs[0])
            setin(dist.inputs[1],(AX,0.,-Z))
            radial_heat=op('MULTIPLY_ADD',-794,-280,f,.020,dist.outputs['Value'])
            if key=='heat':
                stains=ramp(-553,-92,radial_heat,[
                    (.120,'363235'),(.251,'73624D'),(.156,'615045'),
                    (.181,'38323D'),(.192,'393E52'),(.214,'75533F'),
                    (.223,'816043'),(.237,'4D4653'),(.242,'434E65')])
                albedo=mix(-253,740,.87,albedo,stains)
                gloss=op('MULTIPLY_ADD',-291,430,mottle,.19,
                         op('SUBTRACT',-508,434,gloss,.173))
            else:
                ash=ramp(-553,-92,f,[(.34,'1D2028'),(.67,'645E58'),(.55,'404352')])
                albedo=mix(-253,740,.66,albedo,ash)
        elif key=='oil':
            p.inputs['Coat Weight'].default_value=.47
            p.inputs['Coat Roughness'].default_value=.17
        if key in ('race','keeper'):
            # A wiped arc on the flange, and a line of trapped residue
            # beneath each washer. Both materials use the crosspin axis.
            if key=='keeper':
                mask=None
                for j in range(LOCKS_PER_END):
                    a=KEEPER_PHASE+tau*j/LOCKS_PER_END
                    v=node('VectorMath',-1360,-485-215*j)
                    v.operation='DISTANCE'
                    setin(v.inputs[0],xyz)
                    setin(v.inputs[1],(.5*STUD_PCD*cos(a),-.224,.5*STUD_PCD*sin(a)))
                    mask=(v.outputs['Value'] if mask is None else
                          op('MINIMUM',-1110,-340-212*j,mask,v.outputs['Value']))
                # Only the dark deposition at the washer is continuous.
                # Wrench polish breaks the wider old shadow into short arcs.
                stain=remap(mask,-875,-810,.0175,.033,.99,.0)
                grime=op('MULTIPLY_ADD',-820,-1040,mottle,3.9,-1.08)
                grime=op('MAXIMUM',-658,-1120,grime,.20)
                resid=op('MULTIPLY',-596,-901,grime,stain,clip=True)
                albedo=mix(-448,843,resid,albedo,shared._linear('#503F30'))
                gloss=op('MULTIPLY_ADD',-440,517,resid,.17,gloss)
                collar=node('VectorMath',-1329,-1304)
                collar.operation='DISTANCE'
                setin(collar.inputs[0],xyz)
                setin(collar.inputs[1],(-.0005,-.224,-.0027))
                stamp=remap(collar.outputs['Value'],-1067,-1303,.057,.070,.84,.0)
                ox=op('MULTIPLY',-625,-1303,stamp,
                      remap(patina,-874,-1504,.31,.67,1.05,.02))
                albedo=mix(-242,837,ox,albedo,shared._linear('#3A3029'))
                gloss=op('MULTIPLY_ADD',-252,539,ox,-.079,gloss)
            else:
                radial=dist.outputs['Value']
                # Broken oil film. Only the raised shoulder stays bright.
                dirt=ramp(-674,-650,radial,[(.065,(.91,)*4),(.14,(.11,)*4),
                        (.087,(.22,)*4),(.104,(.88,)*4),(.107,(.12,)*4),
                        (.114,(.96,)*4),(.124,(.81,)*4),(.126,(.23,)*4),
                        (.131,(.88,)*4),(.136,(.89,)*4)])
                fleck=noise(11.,4,-690)
                broad=op('MULTIPLY_ADD',-1305,-710,fleck,3.85,-1.83)
                s=op('MULTIPLY_ADD',-1075,-701,f,.92,broad)
                film=op('MULTIPLY',-451,-711,dirt,s,clip=True)
                film=op('MULTIPLY',-306,-891,film,.81)
                albedo=mix(-358,793,film,albedo,shared._linear('#392B23'))
                gloss=op('MULTIPLY_ADD',-197,400,film,-.086,gloss)
                setin(p.inputs['Coat Weight'],op('MULTIPLY',-441,-986,film,.38))
                p.inputs['Coat Roughness'].default_value=.19
        setin(p.inputs['Base Color'],albedo)
        sheen=op('MULTIPLY_ADD',-345,-401,grainmap,.23,-.115)
        setin(p.inputs['Roughness'],op('ADD',-75,145,gloss,sheen,clip=True))
        bump=node('Bump',-65,-96)
        bump.inputs['Strength'].default_value=.54
        bump.inputs['Distance'].default_value=grain*1.e-6
        setin(bump.inputs['Height'],height)
        setin(p.inputs['Normal'],bump.outputs[0])

def make(name,parent,mesh=None,loc=(0,0,0)):
    o=bpy.data.objects.new(PREFIX+name,mesh)
    COL.objects.link(o)
    o.parent=parent
    o.location=loc
    if not mesh: o.empty_display_size=.042
    return o

class Batch:
    """A family of stationary pieces on one carrier. Flat caps, soft rolled edges."""
    def __init__(self,name,parent):
        self.name,self.parent=name,parent
        self.dirt,self.burnish,self.hollow,self.soot={},{},{},{}
        self.v,self.f,self.idx,self.shade,self.mats=[],[],[],[],[]
    def face(self,verts,mat,soft=True):
        if mat not in self.mats: self.mats.append(mat)
        self.f.append(tuple(verts))
        self.idx.append(self.mats.index(mat))
        self.shade.append(soft)
    def seal(self,start,n,mat,end=False):
        seq=range(start,start+n)
        self.face(reversed(seq) if end else seq,mat,False)
    def span(self,a,b,n,mat,soft=True):
        for j in range(n):
            k=(j+1)%n
            self.face((a+j,b+j,b+k,a+k),mat,soft)
    def finish(self):
        me=bpy.data.meshes.new(PREFIX+self.name)
        me.from_pydata(self.v,[],self.f)
        for m in self.mats: me.materials.append(M[m])
        me.polygons.foreach_set('material_index',self.idx)
        me.polygons.foreach_set('use_smooth',self.shade)
        for attr,values in (('soil',self.dirt),('burnish',self.burnish),('hollow',self.hollow),('soot',self.soot)):
            if values:
                r=me.attributes.new(PREFIX+attr,'FLOAT','POINT')
                r.data.foreach_set('value',[values.get(i,0.) for i in range(len(self.v))])
        me.update()
        me.set_sharp_from_angle(angle=math.radians(43.))
        return make(self.name,self.parent,me)
    def turn(self,c,profile,mat,n=36,axis=Y,phase=0.,closed=False,soft=True):
        """Lathe. Follow outside to increasing station, optionally return inside.
        A 3rd value on a station changes the finish of the following span."""
        a=V(axis).normalized()
        x=a.cross(V((0,0,1) if abs(a.z)<.9 else (0,1,0))).normalized()
        z=x.cross(a)
        us=[x*cos(phase+tau*j/n)+z*sin(phase+tau*j/n) for j in range(n)]
        b=len(self.v)
        for s,r,*_ in profile:
            o=V(c)+s*a
            self.v.extend(tuple(o+r*u) for u in us)
        k=len(profile)
        for i in range(k if closed else k-1):
            self.span(b+i*n,b+((i+1)%k)*n,n,profile[i][2] if len(profile[i])==3 else mat,soft)
        if not closed:
            self.seal(b,n,mat)
            self.seal(b+(k-1)*n,n,mat,True)
    def rod(self,a,b,r,mat,n=24,bevel=0.,phase=0.):
        d=V(b)-V(a)
        h=d.length
        f=min(h*.42,bevel)
        path=[(0,r-f),(f,r),(h-f,r),(h,r-f)] if f else [(0,r),(h,r)]
        self.turn(a,path,mat,n,d,phase,soft=n>8)
    def pad(self,pts,y1,y2,mat,b=.002,rounding=.006,well=None):
        """XZ contour extruded in Y with rolled edges and rounded corners."""
        outline=rounded(pts,rounding)
        h=min(b,.44*(y2-y1))
        rings=[(y1,h),(y1+.293*h,.293*h),(y1+h,0.),
               (y2-h,0.),(y2-.293*h,.293*h),(y2,h)]
        start=len(self.v)
        n=len(outline)
        for i,(y,off) in enumerate(rings):
            self.v.extend((x,y,z) for x,z in inset(outline,off))
            if i: self.span(start+(i-1)*n,start+i*n,n,mat)
        self.seal(start+(len(rings)-1)*n,n,mat,True)
        if well is None:
            self.seal(start,n,mat)
        else:
            well(self,start,n,y1)
    def pipe(self,pts,r,mat,n=10,samples=3):
        """Sweep with no twisting at inflection points. Centred cubic tangents."""
        curve=spline(pts,samples)
        start=len(self.v)
        up=V((0,1,0))
        for i,c in enumerate(curve):
            a=(curve[min(i+1,len(curve)-1)]-curve[max(i-1,0)]).normalized()
            if abs(a.dot(up))>.98: up=V((1,0,0)) if abs(a.x)<.9 else V((0,0,1))
            x=a.cross(up).normalized()
            up=x.cross(a)
            self.v.extend(tuple(c+r*(x*cos(tau*j/n)+up*sin(tau*j/n))) for j in range(n))
            if i: self.span(start+(i-1)*n,start+i*n,n,mat)
        self.seal(start,n,mat)
        self.seal(len(self.v)-n,n,mat,True)

def spline(pts,steps):
    vs=list(map(V,pts))
    out=[]
    for i,(a,b) in enumerate(zip(vs,vs[1:])):
        p=(b-vs[max(i-1,0)])*.5
        q=(vs[min(i+2,len(vs)-1)]-a)*.5
        for j in range(steps):
            t=j/steps
            out.append(a.lerp(b,t*t*(3-2*t))+t*(1-t)*((1-t)*p-t*q))
    return out+[vs[-1]]

def rounded(points,w):
    vs=list(map(V,points))
    if sum(p.x*q.y-p.y*q.x for p,q in zip(vs,vs[1:]+vs[:1]))<0: vs.reverse()
    out=[]
    for j,p in enumerate(vs):
        u,v=vs[j-1]-p,vs[(j+1)%len(vs)]-p
        a=u.normalized()*min(w,.4*u.length)
        b=v.normalized()*min(w,.4*v.length)
        for t in (0.,.25,.5,.75,1.):
            out.append(p+a*(1-t)**2+b*t*t)
    return out

def inset(vs,d):
    for j,p in enumerate(vs):
        a=(p-vs[j-1]).normalized()
        b=(vs[(j+1)%len(vs)]-p).normalized()
        v=(a+b)*d/(1.+a.dot(b))
        yield p.x-v.y,p.y+v.x

def knee(extension):
    """Intersection of the equal link circles on the forward (-X) branch."""
    u=V((U.x,U.z-base.LOAD+extension))
    d=V((D.x,D.z))
    a=u-d
    mid=(u+d)*.5
    p=mid+V((-a.y,a.x))*sqrt((L/a.length)**2-.25)
    return p,atan2(u.y-p.y,p.x-u.x),atan2(d.y-p.y,p.x-d.x)

def articulate(name,parent,lug,index):
    axis=make(name,parent,loc=(lug.x,0.,lug.z))
    # The piston uses *linear* interpolation between integer F values.
    # Evaluate the non-linear linkage at the corresponding in-between
    # positions as well, keeping the common pin seated through the shutter.
    keys=[]
    for f in range(base.FRONT-1,LINK_END+1):
        e0,e1=base.extension(f),base.extension(f+1)
        n=LINK_SUBSTEPS if abs(e1-e0)>.0005 else 1
        for j in range(n):
            t=j/n
            keys.append((f+t,knee(e0+(e1-e0)*t)[index]))
    # The base helper uses the same landing clock and registers base.sync.
    base._keys(axis,'rotation_euler',1,keys)
    return axis

def hide_stubs():
    # Match renderer, parent AND station. Crosspin is also used on the nose,
    # the drag stay, the main pivot (which stays in place) and the tail shoe.
    for key in SIDES:
        for ob in base.part('Oleo.'+key).children:
            stem=ob.name.removeprefix(base.PREFIX+'.')
            if stem.startswith('Scissor') or (stem.startswith('Crosspin') and
                    abs(ob.location.x-base.SCISSOR_KNEE[0])<.001):
                ob.hide_render=True
        for ob in base.part('Axle.'+key).children:
            stem=ob.name.removeprefix(base.PREFIX+'.')
            if stem.startswith(('Truck.beam','Truck.fork','Brake','Crosspin')):
                ob.hide_render=True

def shoulder(s,upper):
    """Centre and half breadth in Y. The upper bearing ears are centred at
    ±UPPER_LUG.y. The cheeks work on their outboard faces to clear the
    larger barrel immediately above. Leave a full 20 mm for the keeper."""
    if upper:
        y=U.y+.0565-.0615*base.smooth((s-.040)/(L-.082))
        w=.0075+.010*base.smooth((s-.010)/.115)+.0055*base.smooth((s-.363)/.108)
    else:
        y=D.y-.063*base.smooth((s-.04)/(L-.085))
        w=.022-.005*base.smooth((s-.032)/.104)+.006*base.smooth((s-.353)/.107)
    return y,w

def outline(upper,channel,delta,across,around):
    """Round terminal pads flow into a long tapered channel without square ends.
    The nested contours have matching stations, including around both toes."""
    if channel:
        left,right=.102,L-.102
        r0,r1=.021,.018
        waist=.0162
    else:
        left,right=0,L
        r0,r1=.044 if upper else .055,.054
        waist=.0345 if upper else .036
    def height(s):
        return waist+(r0-waist)*(1-base.smooth(s/.41))+(r1-waist)*base.smooth((s-.67)/.33)
    bottom=[]
    # Use a cosine distribution to resolve the roll off the shoulders.
    for j in range(across+1):
        t=.5-.5*cos(pi*j/across)
        bottom.append((left+(right-left)*t,-height(t)-delta))
    def end(x,r,a):
        return [(x+(r+delta)*cos(a+pi*j/around),(r+delta)*sin(a+pi*j/around))
                for j in range(1,around)]
    return (bottom+end(right,r1,-pi/2)+[(x,-z) for x,z in reversed(bottom)]
            +end(left,r0,pi/2))

def cheek(b,hand,upper,hero):
    # The varying darkening is interpolated on the sweep, so the dirt pools
    # inside the rolled lip of the recess without a change of material.
    m=('cheek' if upper else 'lower') if hero else ('forge' if upper else 'body')
    nx,na=(40,26) if hero else (14,12)
    n=2*(nx+na)
    half=[ # contour type, contour offset, face setback, trapped soil, polish
        (True,-.006,.0075,.15,0.),(True,-.003,.00738,.31,0.),
        (True,-.0004,.00635,.69,0.),(True,.0014,.00485,.58,0.),
        (True,.0042,.00149,.11,.08),(True,.0058,.00048,.01,.36),
        (True,.0074,.00016,.0,.14),(False,-.005,0.,0.,.30),
        (False,-.00235,.0007,0.,1.),(False,-.00065,.00215,.0,.84),
        (False,0.,.00455,.07,.08)]
    station=len(b.v)
    for side in (-1,1):
        for channel,offs,recess,dust,burnish in (half if side<0 else reversed(half)):
            here=len(b.v)
            for x,z in outline(upper,channel,offs,nx,na):
                y,w=shoulder(x,upper)
                b.v.append((x,hand*y+side*(w-recess),z))
                # The lower lip retains the old wash. The open, upper slope
                # is wiped clean, especially on the span between journals.
                low=base.smooth(.5+z*(36 if upper else -36))
                blot=.52+.18*sin(68*x+81*z)+.15*sin(x*173-121*z)+.15*cos(91*x)
                if dust: b.dirt[len(b.v)-1]=dust*(.14+.67*low+1.06*blot**2)
                if channel:
                    # Heavier at the lower edge of each pocket, and beneath
                    # the pin where the web widens. No dirt across the ribs.
                    amount=.405 if upper else .292
                    factor=base.smooth((recess-.0013)/.0058)
                    b.hollow[len(b.v)-1]=factor*amount*(.87+.25*low+.33*blot)
                if hero and side==hand and burnish:
                    b.burnish[len(b.v)-1]=burnish*(.25+1.49*blot-.18*low)
            if hero and side==1 and offs==0. and not channel:
                # Quiet die witness on the outer sides. It rises less than
                # 1 mm and dwindles away at the machined journal pads.
                for d,rise in ((-.0015,0.),(-.00062,.00046),
                               (.00006,.00069),(.00086,.00034),(.00145,0.)):
                    j=len(b.v)
                    for x,z in outline(upper,False,0.,nx,na):
                        y,w=shoulder(x,upper)
                        f=base.smooth((x-.037)/.05)*base.smooth((L-x-.042)/.06)
                        z+=math.copysign(f*rise*(1.+.165*sin(156*x)+.061*sin(417*x)),z)
                        b.v.append((x,hand*y+d+.00025*sin(x*124),z))
                        b.burnish[len(b.v)-1]=f*rise*760.*(.72+.26*sin(x*62))
                        b.dirt[len(b.v)-1]=.24*f*(d<-.0008)
                    # These rings are constructed after the far rim. Connect
                    # to the outer side of the near rim, crossing in order.
                    b.span(here-n if j==here+n else j-n,j,n,m)
                b.span(j,here,n,m)
                # Subsequent contours use a contiguous previous ring.
                prev=here
            elif here!=station:
                b.span(prev,here,n,m)
                prev=here
            else: prev=here
    # Nonplanar floor strips follow the sweep of the hinge.
    for start,reverse in ((station,False),(here,True)):
        def add(indices):
            b.face([start+(i%n) for i in (reversed(indices) if reverse else indices)],m)
        for i in range(nx):
            j=2*nx+na-i
            add([i,i+1,j-1,j])
        for i in (nx,2*nx+na):
            for j in range(1,na):
                add([i,i+j,i+j+1])
    # Turned, rising lands on each boss.
    for x,r in ((0,.038 if upper else .049),(L,.048)):
        y,w=shoulder(x,upper)
        w+=.0011 if upper and x==0 else .0028
        b.turn((x,hand*y,0),[(-w,r-.003),(-w+.00035,r-.0011),
              (-w+.001,r-.0003),(-w+.002,r),(w-.002,r),
              (w-.001,r-.0003),(w-.0004,r-.0011),(w,r-.003)],m,64 if hero else 32)

class Surface:
    """Seat small, irregular scars on the actual relief, in rigid part space."""
    def __init__(self,b,hand):
        from mathutils.bvhtree import BVHTree
        self.mesh=BVHTree.FromPolygons(b.v,b.f)
        self.hand=hand
        self.b=b
    def point(self,x,z,raise_by):
        p,normal,idx,d=self.mesh.ray_cast(V((x,self.hand*.27,z)),V((0,-self.hand,0)),.265)
        if p is not None:
            p.y+=raise_by*self.hand
            return tuple(p)
    def stroke(self,x0,z0,x1,z1,w,rng,mat='rub',n=12):
        """The ends of each scuff break into smaller uneven nicks."""
        u=V((z1-z0,x0-x1)).normalized()
        prev=None
        for j in range(n+1):
            t=j/n
            a=x0+(x1-x0)*t
            b=z0+(z1-z0)*t
            width=(.04+.7*sin(pi*t)**.4)*w
            pts=[]
            for k in (-1.,0.,1.):
                v=k*width*rng.uniform(.17,.68)
                co=self.point(a+v*u.x,b+v*u.y,.000095 if k==0 else .000035)
                if co is not None: pts.append(co)
            if len(pts)!=3:
                prev=None
                continue
            i=len(self.b.v)
            self.b.v.extend(pts)
            if prev is not None:
                for k in (0,1):
                    seq=(prev+k,i+k,i+k+1,prev+k+1)
                    self.b.face(seq if self.hand>0 else seq[::-1],mat,True)
            prev=i
    def spall(self,x,z,rng,count,spread,radius,types):
        for _ in range(count):
            u,v=x+rng.gauss(0,spread),z+rng.gauss(0,spread*.69)
            r=rng.uniform(.17,1.19)*radius
            vs=[]
            m=rng.choice(types)
            for j in range(6):
                q=tau*j/6+rng.uniform(-.26,.26)
                p=r*rng.uniform(.56,1.2)
                co=self.point(u+p*cos(q),v+p*.69*sin(q),.000027)
                if co is not None: vs.append(co)
            c=self.point(u,v,.000075+r*.19)
            if c and len(vs)==6:
                i=len(self.b.v)
                self.b.v.extend(vs+[c])
                for j in range(6):
                    seq=(i+j,i+(j+1)%6,i+6)
                    self.b.face(seq if self.hand<0 else seq[::-1],m)

def cheek_wear(b,key,upper):
    near=-1 if key=='S' else 1
    hero=key=='S'
    rng=Random(SEED+37*int(hero)+int(upper))
    s=Surface(b,near)
    # Each strike has a dark oxide margin, a worked bright edge and a handful
    # of chips immediately downwind. Keep the long untouched spans quiet.
    x,z,dx,dz=(.054,-.037,.030,.001) if upper else (.404,.033,.024,.005)
    if not hero: x,z,dx,dz=(.309,-.031,.028,-.003) if upper else (.085,.044,.019,-.003)
    s.stroke(x,z,x+dx,z+dz,.0031,rng,'seat',19)
    s.stroke(x+.003,z+.00078,x+dx*.71,z+dz+.00047,.00185,rng,'rub',16)
    s.spall(x+.006,z,rng,ARM_EDGE_FLAKES if hero else 6,.005,.00155,('rub','cut','wash','seat'))
    if hero and upper:
        for _ in range(7):
            x=rng.uniform(.332,.368)
            z=rng.gauss(.030,.0015)
            s.stroke(x,z,x+rng.uniform(.003,.037),z+rng.uniform(0,.002),
                     rng.uniform(.0005,.0016),rng,rng.choice(('steel','cut','rub')))
        # Short spanner slips alongside the lubricator, a darker shadow on
        # its low side, and a couple of little dried flakes of residue.
        for x,z in ((.042,.003),(L-.052,.005)):
            s.spall(x+.005,z+.006,rng,36,.0054,.00136,('oil','wash','web','dust'))
            for _ in range(4):
                u=x+rng.uniform(.005,.016)
                v=z+rng.uniform(.000,.007)
                s.stroke(u,v,u+rng.uniform(.002,.011),v-rng.uniform(.004,.011),
                         rng.uniform(.00021,.00095),rng,rng.choice(('steel','cut','rub')))
        # A grease gun has been wiped off across the short flat, missing
        # the area in the lee of the fitting and a little of the rim.
        for x,z,dx,dz in ((.040,.008,.010,.003),(.051,.009,.006,.002),
                          (.046,.011,.006,.001),(.447,.012,-.007,.001)):
            s.stroke(x,z,x+.76*dx,z+dz,.0015,rng,'dust' if x==.046 else 'wash',11)
        s.spall(.051,.009,rng,22,.004,.00127,('oil','wash','dust','ash'))
        foundry_number(s)
        tool_marks(s)
    # Oxide trapped against one of the slopes cut in each web.
    x,z=(.107,.017) if upper else (.390,-.014)
    s.spall(x,z,rng,ARM_LIGHT_GRAINS if hero else 9,.0057,.00112,('dust','wash','body','web'))
    for i in range(4):
        a=x+rng.uniform(-.014,.02)
        h=z+rng.uniform(-.002,.002)
        s.stroke(a,h,a+rng.uniform(.003,.012),h+.0008,.0019,rng,
                 rng.choice(('dust','web')),7)
    if hero:
        # Two clumps at the blind end of the milled slot. Keep individual
        # grains short enough that they cannot read as a fracture in the web.
        x,z=(.399,.0116) if upper else (.109,-.017)
        s.spall(x-.007,z,rng,17,.0063,.00165,('dust','dust','wash','web','ash'))
        s.spall(x+.005,z+.002,rng,11,.0029,.00119,('wash','dust','body','web'))
        if upper:
            # Little bright facets in the darker pressed residue. Different
            # proportions of dirt and filings at the two ends of the web.
            s.spall(.105,.018,rng,17,.0053,.00094,('dust','wash','oil','bronze','cut'))
            s.spall(.401,.015,rng,13,.0037,.00088,('dust','dust','ash','rub'))

def tool_marks(s):
    """Intermittent scoring on the proud ribs beside the foundry recess.
    In part space positive Z is the low edge of the upper forging."""
    rng=Random(SEED+711)
    for x,z,dx,dz in ((.126,-.0301,.031,.00098),
                      (.174,.0293,.0165,.00021),
                      (.293,.0304,-.043,-.00039)):
        for j in range(POLISH_STREAKS):
            u=rng.uniform(.06,.76)
            v=u+rng.uniform(.12,.68)
            h=z+rng.gauss(0.,.00097)
            k=rng.uniform(-.00057,.00057)
            s.stroke(x+u*dx,h+u*dz,x+v*dx,h+v*dz+k,rng.uniform(.00027,.00103),
                     rng,rng.choice(('cut','rub','steel','body','seat')),n=9)
    # One old strike with a fresh nick at its edge. Follow the slope across
    # the lip, keeping the rough floor and most of the face untouched.
    for x,z,dx,dz in ((.089,.027,-.022,.006),(.092,.028,-.008,.0022),
                      (.089,.0288,-.014,.0034),(.216,-.024,.007,-.006)):
        s.stroke(x,z,x+dx,z+dz,.00094,rng,'seat',n=13)
        s.stroke(x,z+.00037,x+dx*.68,z+dz*.68+.00042,.00079,rng,'rub',n=11)
    s.spall(.073,.032,rng,13,.0027,.00083,('cut','ring','rub','seat'))

def foundry_number(s):
    """A local heat number, raised just enough for wear on the highest edges."""
    # Numerals follow the axis of the sweep. Read towards the sleeve.
    height=CAST_STAMP_HEIGHT
    digits=(((.07,.73),(.33,.91),(.48,.989),(.48,.01)),
            ((0,.99),(.97,.99),(.93,.9),(.64,.66),(.36,.30),(.21,.01)),
            ((.0,.84),(.12,.96),(.37,1.),(.66,.98),(.87,.91),(.96,.78),
             (.87,.65),(.66,.57),(.37,.53),(.69,.5),(.94,.41),(1.,.27),
             (.93,.14),(.78,.065),(.52,.0),(.21,.025),(.02,.091)))
    for u,path in enumerate(digits):
        for line in ([path,[(.06,.01),(.93,.01)]] if u==0 else [path]):
            # Continuous flat-topped relief with rounded shoulders. Sample
            # the actual pocket, including the base radius, at each edge.
            line=[V((.167-.0087*u-.0052*i,height*(.475-j)+.00015*u)) for i,j in line]
            section=((-1.,-.26),(-1.,.03),(-.76,.37),(-.54,.48),
                     (.52,.48),(.74,.39),(1.,.03),(1.,-.26))
            n=len(section)
            for j,p in enumerate(line):
                a=(p-line[max(0,j-1)]).normalized()
                d=(line[min(j+1,len(line)-1)]-p).normalized()
                t=(a+d).normalized()
                cross=V((-t.y,t.x))*.00091/max(.62,t.dot(d if d.length else a))
                h=len(s.b.v)
                for w,rise in section:
                    q=p+cross*w
                    s.b.v.append(s.point(q.x,q.y,rise*.001))
                if j:
                    for k in range(n):
                        q=(k+1)%n
                        s.b.face((h-n+k,h+k,h+q,h-n+q),
                                 'forge' if k in (2,3,4) else 'body')
                else: s.b.seal(h,n,'body')
            s.b.seal(h,n,'body',True)
    for x,z in ((.137,.00),(.174,.001)):
        p=s.point(x,z,-.00015)
        if p: s.b.turn(p,[(0,.0016),(.0007,.00135),(.00075,.00095),
                         (.00032,.00069)],'body',14,(0,s.hand,0))

def grease_bead(b,c,y,r,a0,a1,width,hand,rng,n=44):
    """Pressed-out grease on a machined face. The darkest edge is at the
    bearing land. Height falls to zero at the outer edge and along the arc."""
    x,_,z=c
    strata=(0.,.17,.44,.76,1.)
    shape=(.05,1.,.73,.36,.035)
    wave=rng.uniform(0,tau)
    for i in range(n+1):
        t=i/n
        a=a0+(a1-a0)*t
        w=width*(.03+.88*sin(pi*t)**.42)*rng.uniform(.81,1.12)
        w*=1+.20*sin(7*a+wave)+.11*sin(15*a)
        start=len(b.v)
        for j,k in enumerate(strata):
            rr=r+k*w
            h=.000035+shape[j]*w*.273
            b.v.append((x+rr*cos(a),hand*(y+h),z+rr*sin(a)))
        if i:
            for j in range(4):
                p=start+j
                seq=(p-5,p,p+1,p-4)
                b.face(seq if hand>0 else seq[::-1],
                       'oil' if j<3 else 'wash',True)

def link_bridge(b,upper):
    """Box the pair at the root with a shallow crown and filleted returns.
    Blend into the *inside* surfaces of the cheeks, following their sweep."""
    m='forge' if upper else 'body'
    # In the front view the negative Z end of the section catches the sky.
    section=[(-.018,-.012),(-.017,-.016),(-.014,-.018),(-.009,-.018),
             (-.007,-.016),(.006,-.016),(.008,-.017),(.013,-.0175),
             (.017,-.016),(.018,-.014),(.018,.013),(.016,.016),
             (.012,.018),(-.013,.019),(-.016,.018),(-.018,.014)]
    start=len(b.v)
    n=len(section)
    rings=[(.00,.0),(.38,.02),(.70,.04),(.78,.076),(.85,.15),
           (.90,.29),(.94,.49),(.97,.77),(1.,1.)]
    across=[(-t,w) for t,w in reversed(rings[1:])]+rings
    for t,s in across:
        here=len(b.v)
        for i,(x,z) in enumerate(section):
            x=.128+x*(1+1.3*s)
            z=z*(1.+.56*s)+(1.-abs(t))**2*.0018
            y,w=shoulder(x,upper)
            b.v.append((x,t*(y-.003),z))
            b.dirt[len(b.v)-1]=s*.61+.29*(i in (4,5))
        if here>start: b.span(here-n,here,n,m)
    b.seal(start,n,m)
    b.seal(here,n,m,True)

def journals(b,hand,top):
    """The edges of two spacer sleeves emerge in the opening view."""
    d=(0,hand,0)
    if top:
        b.turn((0,0,0),[(.038,.026),(.039,.030),(.042,.032),(.046,.032,'nut'),
                (.0465,.031),(.048,.031,'seat'),(.049,.033),(.057,.034)],
               'ring',32,d)
        b.turn((0,0,0),[(.049,.0355),(.050,.040),(.054,.040),(.055,.036)],
               'steel',32,d)
    else:
        b.turn((0,0,0),[(.0041,.033),(.005,.036),(.006,.036,'nut'),
                (.008,.0375),(.009,.043,'seat'),(.0115,.044),(.013,.043)],
               'steel',32,d)

def torque_link(key,parent,lug,upper):
    name=('Upper' if upper else 'Lower')+'.'+key
    a=articulate(name,parent,lug,1 if upper else 2)
    b=Batch('Link.'+name,a)
    for s in HANDS: cheek(b,s,upper,key=='S' and s==-1)
    cheek_wear(b,key,upper)
    near=-1 if key=='S' else 1
    if upper:
        for x,z in ((.042,.003),(L-.052,.005)):
            y,w=shoulder(x,True)
            if key=='S':
                service_fitting(b,(x,near*(y+w-.0013),z),near)
            else:
                grease_nipple(b,(x,near*(y+w-.0013),z),(.19,near,-.05))
    link_bridge(b,upper)
    b.finish()
    return a

def lower_saddle(b):
    """The specified lower axis is almost tangent to the large common pin.
    Machine the projecting shoulders as a single socket, forked to admit
    the two cheeks. The buried parts of the shafts stay under the casting."""
    # Lateral daylight .073 to .127 per cheek. No change to the pivot point.
    b.turn((0,0,0),[(-.073,.057),(-.071,.060),(-.067,.063),
                    (.067,.063),(.071,.060),(.073,.057)],'body',52)
    b.pad([(-.044,-.040),(-.019,.065),(.043,.128),(.103,.143),
           (.11,-.064),(.0,-.075)],-.071,.071,'body',.009,.026)
    for hand in HANDS:
        d=(0,hand,0)
        b.turn((0,0,0),[(.127,.060),(.130,.065),(.135,.067),
                       (.156,.067),(.161,.065),(.164,.060),
                       (.164,.046,'ring'),(.165,.042)],'body',60,d)
        a,c=sorted((.129*hand,.157*hand))
        b.pad([(-.062,.018),(-.016,.077),(.035,.123),(.077,.144),
               (.155,-.061),(.009,-.115),(-.058,-.030)],
              a,c,'body',.008,.035)
        # Narrow seal on each face of the slot. Dark line catches at the root.
        b.turn((0,0,0),[(.073,.053),(.074,.055),(.0751,.054),
                   (.0751,.038),(.073,.037)],'seat',40,d,closed=True)
        b.turn((0,0,0),[(.1248,.043),(.125,.052),(.127,.054),
                   (.129,.054),(.129,.039)],'steel',40,d,closed=True)

def lower_keeper(b,hand,rng,key):
    # Shallow end cover with a recessed lock, entirely inside the rolling
    # envelope of the collar. The lower pin is captive in the two ears.
    d=(0,hand,0)
    b.turn((0,0,0),[(.164,.041),(.166,.042),(.169,.042),(.170,.041),
                (.170,.034,'turned'),(.169,.033)],'ring',48,d)
    hexagon(b,(0,0,0),hand,.1695,.180,.0278,.63,'nut')
    b.turn((0,0,0),[(.179,.0167),(.181,.0167),(.182,.0155),
              (.182,.005,'seat'),(.1815,.004)],'steel',36,d)
    if hand==(-1 if key=='S' else 1):
        grease_bead(b,(0,0,0),.164,.041,1.44,3.30,.005,hand,rng)
        grease_nipple(b,(-.049,.162*hand,.012),(-.67,hand,.25))
    if key=='P' and hand==1:
        arc(b,(0,0,0),.037,hand*.17018,2.14,2.32,.006,'old',rng,13)

def upper_ear(b,hand,steps):
    """Sweep the clevis directly into the sleeve. A raised rib over the
    journal spreads the load, with a shallower return on the wiper side."""
    def bezier(p,q,r,s,t):
        return p*(1-t)**3+3*t*(1-t)**2*q+3*t*t*(1-t)*r+s*t**3

    def contour(crest,roll):
        a0=math.radians(108+42*crest)
        a1=math.radians(291)
        radius=.052-roll
        def radial(a): return V((cos(a),sin(a)))
        p=radius*radial(a0)
        crown=V((.063,.062+.032*crest-roll))
        q=V((.002-.013*crest,crown.y))
        r=p+(.026+.011*crest)*radial(a0-pi/2)
        pts=[bezier(crown,q,r,p,i/9) for i in range(9)]
        pts.extend(radius*radial(a0+(a1-a0)*i/steps) for i in range(steps))
        p=radius*radial(a1)
        pts.extend(bezier(p,p+.022*radial(a1+pi/2),V((.063,-.029+roll)),
                          V((.097,-.022+roll)),i/6) for i in range(7))
        return pts+[V((.097,.049-roll))]

    # The lip blends into the shaft at either end. Keep 5 mm for the
    # bronze thrust washer between the stationary ear and moving cheek.
    half=((0.,1.,0.),(.007,.96,0.),(.011,.88,0.),(.014,.71,0.),
          (.017,.38,0.),(.020,.15,0.),(.025,.025,0.),(.031,.0,0.),
          (.034,0.,.0004),(.037,0.,.0019),
          (.0386,0.,.0039),(.039,0.,.006))
    rings=[(-y,h,r) for y,h,r in reversed(half[1:])]+list(half)
    start=len(b.v)
    for dy,h,roll in rings:
        i=len(b.v)
        pts=contour(h*(1-.23*hand*dy/.017),roll)
        n=len(pts)
        for x,z in pts:
            b.v.append((x,hand*U.y+dy,z))
            if z>.035:
                b.dirt[len(b.v)-1]=.21*(1-h)+.54*base.smooth((x+.022)/.033)
            if roll or (h>.64 and z>.035):
                b.burnish[len(b.v)-1]=.35*h+84*roll
        if i>start: b.span(i-n,i,n,'body')
    b.seal(start,n,'body')
    b.seal(i,n,'body',True)
    d=(0,hand,0)
    b.turn((0,0,0),[(.052,.045),(.054,.048),(.057,.048,'steel'),
            (.058,.047),(.059,.048),(.064,.048)],'body',40,d)
    b.turn((0,0,0),[(.136,.046),(.139,.047),(.141,.046,'ring'),
                    (.143,.043)],'body',48,d)

def lug_ears(key,parent,lug,upper):
    name=('Upper' if upper else 'Lower')+'.'+key
    a=make('Lug.'+name,parent,loc=(lug.x,0,lug.z))
    b=Batch('Clevis.'+name,a)
    if not upper:
        lower_saddle(b)
        b.finish()
        return a
    for hand in HANDS: upper_ear(b,hand,LUG_STEPS if key=='S' else 18)
    b.finish()
    return a

def arc(b,c,r,y,a1,a2,wide,mat,rng,n=24):
    """Tapered brush of lubricant, dust, rub or old lacquer in the XZ plane."""
    x,_,z=c
    for i in range(n+1):
        t=i/n
        a=a1+(a2-a1)*t
        w=wide*(.08+sin(pi*t)**.5)*rng.uniform(.55,1.27)
        j=len(b.v)
        for rr in (r-w*.4,r+w*.6):
            b.v.append((x+rr*cos(a),y,z+rr*sin(a)))
        if i: b.face((j-2,j-1,j+1,j) if y<0 else (j,j+1,j-1,j-2),mat,False)

def grease_nipple(b,c,axis):
    a=V(axis).normalized()
    b.rod(c,V(c)+a*.0055,.0071,'bronze',6,.0007,.16)
    b.turn(c,[(.005,.0048),(.008,.0035),(.010,.0036),(.012,.0049),
              (.014,.0047),(.016,.0035),(.0163,.002)],'cut',16,axis)
    b.rod(V(c)+a*.016,V(c)+a*.0165,.0014,'oil',10)

def service_fitting(b,c,hand):
    """Oblique grease head on the visible cheek. The angled neck lets
    the gun clear the edge of the nut. A small ball sits just below the lip."""
    d=V((0,hand,0))
    b.turn(c,[(0,.0086),(.002,.0086,'bronze'),(.0025,.0076)],'seat',22,d)
    b.rod(V(c)+d*.002,V(c)+d*.008,.0073,'bronze',6,.0009,.26)
    a=V((.80 if c[0]<L*.5 else -.81,hand,.19)).normalized()
    b.turn(V(c)+d*.005,[(0,.0053),(.003,.0049),(.0048,.0034,'steel'),
        (.006,.0030),(.008,.0031,'cut'),(.0095,.0048),(.0101,.0051),
        (.0113,.005),(.013,.0037,'cut'),(.0133,.0024,'seat'),
        (.0129,.002,'oil'),(.0124,.0015,'nut'),(.01275,.0011),
        (.0129,.0006)],'nut',22,a)

def hexagon(b,c,hand,y0,y1,r,angle,mat,rub=False,bore=None):
    """Rolled corners between flats. Three heads have been off repeatedly."""
    trunc=.245 if rub else .068
    shape=[]
    for j in range(6):
        a=angle+tau*j/6
        p=V((cos(a),sin(a)))
        u=V((cos(a-pi/3),sin(a-pi/3)))-p
        v=V((cos(a+pi/3),sin(a+pi/3)))-p
        shape.extend(p+trunc*(u*(1-t)**2+v*t*t) for t in (0.,.33,.67,1.))
    if hand<0: shape.reverse()
    h=min(r*.115,.20*(y1-y0))
    n=len(shape)
    start=len(b.v)
    for i,(y,f) in enumerate(((y0,.87),(y0+h,.995),(y1-h,1.),(y1,.866))):
        for x,z in shape:
            b.v.append((c[0]+x*r*f,hand*y,c[2]+z*r*f))
        if i: b.span(start+(i-1)*n,start+i*n,n,'cut' if i==3 and rub else mat)
    if bore is None:
        b.seal(start,n,mat)
        b.seal(start+3*n,n,mat,True)
    else:
        for y in (y1,y0):
            for p in shape:
                x,z=p.normalized()*bore
                b.v.append((c[0]+x,hand*y,c[2]+z))
            b.span(len(b.v)-2*n,len(b.v)-n,n,mat)
        b.span(len(b.v)-n,start,n,mat)

def castellation(b,hand,angle,r,y0,y1,mat,rub,hero):
    """Turn a bevel on the hex stock before sawing six parallel-sided slots.
    Their width follows the cotter, including at the threaded inner wall."""
    n=12 if hero else 6
    d=.047*r
    for i in range(6):
        a=angle+i*pi/3
        start=len(b.v)
        # Outside first, from the base to the cone, then down the bore.
        # Negative radii select the milled flat, with worn spanner corners.
        shape=[(-1,y0,mat),(-1,y1-d,mat),(-1,y1-.67*d,'turned'),
               (.818,y1-.13*d,'cut'),(.794,y1,mat),(.596,y1,'steel'),
               (.569,y1-.52*d,'seat'),(.569,y0,'seat')]
        m=len(shape)
        for k,(rr,y,finish) in enumerate(shape):
            for j in range(n+1):
                t=j/n
                if rr<0.:
                    b0=math.atan2(.109,.86)
                    alpha=b0+t*(pi/3-2*b0)
                    radius=min(.93 if rub else .973,.86/cos(min(alpha,pi/3-alpha)))
                else:
                    b0=math.asin(.109/rr)
                    alpha=b0+t*(pi/3-2*b0)
                    radius=rr
                q=a+hand*alpha
                # The cone runs a little further down on the six corners.
                dip=max(0.,radius-.86)*r*.65 if k in (1,2) else 0.
                b.v.append((r*radius*cos(q),hand*(y-dip),r*radius*sin(q)))
            u=start+k*(n+1)
            v=start+((k+1)%m)*(n+1)
            for j in range(n):
                b.face((u+j,v+j,v+j+1,u+j+1),finish)
        end=[start+k*(n+1) for k in range(m)]
        b.face(reversed(end),'steel',False)
        b.face([i+n for i in end],'steel',False)

def cotter(b,hand,a,top,bright,close):
    """Cotter goes through the transverse drilling. Flattened tails folded
    independently over the castellations. Full-size ring eye on the new one."""
    h=.1785 if top else .1475
    scale=.762 if top else 1.
    def point(u,v,y):
        return (scale*(u*cos(a)-v*sin(a)),hand*(h+scale*y),scale*(u*sin(a)+v*cos(a)))
    path=[(-.033,-.011,-.012),(-.034,-.004,-.006),(-.030,-.0014,-.001),
          (-.026,-.00128,0),(.027,-.00128,0),(.032,-.0016,.0003),
          (.038,-.0057,.0005),(.041,-.0051,.0002),(.043,0,0),
          (.042,.0038,-.0006),(.038,.0056,-.001),(.032,.002,-.0003),
          (.027,.00128,0),(-.026,.00128,0),(-.03,.00128,.0003),
          (-.032,.00156,.003),(-.030,.0016,.0055),(-.024,.002,.0065),
          (-.008,.004,.0068)]
    if close and top:
        # The old crown pin has been dressed down with pliers. One leg
        # bears on the end of the spindle, the other follows a wrench flat.
        path[:3]=[(-.030,-.0135,-.0116),(-.0331,-.0055,-.007),
                  (-.030,-.0018,-.0016)]
        path[5:12]=[(.031,-.0020,0),(.038,-.0068,.0006),
                     (.0425,-.0062,.0008),(.0452,-.0017,.0003),
                     (.0443,.0037,-.0004),(.0396,.0067,-.0013),
                     (.032,.0024,-.0006)]
        path[-4:]=[(-.0314,.0016,.0031),(-.029,.002,.0057),
                   (-.022,.0041,.0068),(-.009,.0046,.0059)]
    if bright:
        # Slightly longer new pin, a more open eye and one incompletely
        # folded leg. Catch the edge at the break in its bend.
        path[5:12]=[(u+.0071*sin(i*pi/6),v*1.27,y+.0013*sin(i*pi/6))
                    for i,(u,v,y) in enumerate(path[5:12])]
        path[-1]=(-.004,.007,.00612)
        path[0]=(-.035,-.014,-.012)
    if not close:
        b.pipe([point(*p) for p in path],.00128*scale,'zinc',7,2)
        return
    # Each leg is made of half-round stock. Preserve its mating flat as
    # the wire doubles back, leaving a dark split between the two halves.
    loops=spline([point(*p) for p in path],4)
    section=((1.04,.48),(1.,.70),(.84,.79),(-.84,.79),(-1.,.70),
             (-1.04,.48),(-.98,-.15),(-.71,-.54),(-.36,-.74),
             (.05,-.80),(.41,-.72),(.75,-.52),(.98,-.15))
    n=len(section)
    mat='wire' if bright else 'zinc'
    # The straight portion sets the cross-section at the drilling. Propagate
    # the local axes backwards through the outer bend as well as forwards.
    tangent=[(loops[min(i+1,len(loops)-1)]-loops[max(i-1,0)]).normalized()
             for i in range(len(loops))]
    start=len(b.v)
    b.v.extend([None]*(n*len(loops)))
    for steps in (range(13,len(loops)),range(12,-1,-1)):
        flat=V((-sin(a),0,cos(a)))
        for j in steps:
            axis=tangent[j]
            across=axis.cross(flat).normalized()
            flat=across.cross(axis)
            f=scale*(.00162 if bright else .00151)
            if j in (0,len(loops)-1): f*=.74
            for k,(x,y) in enumerate(section):
                b.v[start+j*n+k]=tuple(loops[j]+f*(x*across+y*flat))
    for j in range(1,len(loops)):
        q=start+j*n
        b.span(q-n,q,n,mat)
    b.seal(start,n,'cut')
    b.seal(q,n,'cut',True)

def witness(b,hand,phase,rad,top,rng):
    """Chipped brush mark across the washer and a flat. A dark separation
    between the two islands follows the lip of the actual nut."""
    s=Surface(b,hand)
    a=phase+(2.38 if top else 2.536)
    def daub(low,high,width,da):
        d=V((cos(a+da),sin(a+da)))
        u,v=low*d,high*d
        s.stroke(*u,*v,width,rng,'old',18)
        p=.55*u+.45*v
        s.spall(p.x,p.y,rng,6,.0016,.00083,('old','old','wash'))
    daub(rad*(.958 if top else .976),rad*(1.368 if top else 1.254),.0049,.0)
    daub(rad*.648,rad*.852,.0041,.018 if top else .014)
    # The side is foreshortened from inboard. Extend the trace down
    # the wrench flat so the two ends line up around the folded edge.
    axis=V((cos(a),0,sin(a)))
    across=V((-sin(a),0,cos(a)))
    y0,y1=(.168,.181) if top else (.1273,.151)
    brush=Random(SEED+(316 if top else 419))
    prev=None
    for j in range(24):
        t=(j+.24)/24.6
        y=hand*(y0+t*(y1-y0))
        centre=V((.0,y,.0))+axis*rad*1.08
        w=brush.uniform(.00087,.00189)
        drift=.00035*sin(8*t)-.00043*t
        row=[]
        for k in (-1,0,1):
            p=s.mesh.ray_cast(centre+across*(w*k+drift),-axis,.012)[0]
            if p: row.append(p+axis*(.000110 if k==0 else .000069))
        if len(row)!=3 or j==3 or (not top and j in (9,10)):
            prev=None
            continue
        start=len(b.v)
        b.v.extend(map(tuple,row))
        if prev is not None:
            for k in (0,1):
                row=(prev+k,start+k,start+k+1,prev+k+1)
                b.face(row[::-1] if hand<0 else row,'old')
        prev=start

def thread(b,y,r,hand):
    """Short turn of exposed threading between the castellations."""
    n=56
    pitch=.0018
    path=[(-.00065,-.00027),(-.00028,.00042),(.00003,.00055),
          (.00048,-.00027)]
    start=len(b.v)
    for j in range(n*3+1):
        a=tau*j/n*hand
        for h,w in path:
            radius=r+w
            b.v.append((radius*cos(a),hand*(y+h+pitch*j/n),radius*sin(a)))
        if j:
            i=start+(j-1)*len(path)
            for k in range(3):
                v=i+k
                b.face((v,v+1,v+5,v+4),'ring' if k!=1 else 'nut')

def wiper_scar(b,hand,r,face,rng,top):
    """Broken circles left by a socket and by reassembly on a dusty ramp."""
    for j in range(11):
        a=rng.random()*tau
        radius=r-rng.uniform(.0018,.0058 if top else .0087)
        arc(b,(0,0,0),radius,hand*(face+.000035+.000013*j),a,a+rng.uniform(.10,.65),
            rng.uniform(.00018,.00054),rng.choice(('nut','cut','steel','wash')),rng,20)

def retainer(b,hand,kind,key,rng):
    d=(0,hand,0)
    if kind=='Root':
        lower_keeper(b,hand,rng,key)
        return
    top=kind=='Crown'
    elbow=kind=='Elbow'
    end=.1651 if top else .1208
    # Washers, thrust faces, a slight dark lip before the turned spotface.
    land=.031 if top else .0415
    h=.1680 if top else end+.0065
    b.turn((0,0,0),[(end-.0003,land-.0015),(end+.0004,land),
            (h-.0017,land,'cut'),(h-.0012,land-.0005,'ring'),
            (h-.0004,land-.0005,'cut'),(h,land-.001,'turned'),
            (h,land-.00164,'seat'),(h-.00019,land-.00193,'ring'),
            (h,land-.00212,'ring'),(h,land*.75,'seat'),
            (h-.00031,land*.70)],'seat',64 if key=='S' and hand==-1 else 32,d)
    phase=.14+rng.uniform(-.055,.055)
    if key=='S' and hand==-1:
        # Clock the cross drilling down and away from the grease head.
        phase=-.36 if top else (2.235 if elbow else .32)
    r=.022 if top else .0305
    y=.1752 if top else .1436
    rub=(key,kind,hand) in (('S','Elbow',-1),('P','Elbow',1),('S','Crown',1))
    hexagon(b,(0,0,0),hand,h-.0001,y,r,phase+pi/6,'nut',rub)
    castellation(b,hand,phase,r,y-.0015,.181 if top else .151,'nut',rub,
                 key=='S' and hand==-1)
    cotter(b,hand,phase,top,key=='S' and hand==-1 and elbow,key=='S' and hand==-1)
    p=.18175 if top else .152
    b.turn((0,0,0),[(y-.001,r*.548),(p-.00125,r*.548,'turned'),
                  (p-.00035,r*.51,'cut'),(p,.485*r,'zinc'),
                  (p,.433*r,'ring'),(p-.00033,.392*r,'steel'),
                  (p-.00033,r*.156,'turned'),(p-.00025,r*.131,'seat'),
                  (p-.00164,.064*r,'slot'),(p-.00168,.039*r)],
           'steel',48,d)
    if key=='S' and hand==-1:
        thread(b,y,r*.548,hand)
        wiper_scar(b,hand,land,h,rng,top)
        # Partial arcs where a socket polished the top of the castle.
        wear=Random(SEED+(1 if top else 7))
        for j in (0,1,4):
            a=phase+j*pi/3+.23
            for _ in range(3):
                t=a+wear.uniform(.0,.23)
                arc(b,(0,0,0),r*wear.uniform(.651,.762),
                    -(.181072 if top else .151072),t,t+wear.uniform(.16,.35),
                    wear.uniform(.00028,.00093),wear.choice(('turned','zinc','seat')),wear,9)
    near=hand==(-1 if key=='S' else 1)
    if near:
        # A mostly dry crescent at the bottom of the load face.
        bead=Batch('Grease.'+kind+'.S',b.parent) if key=='S' else b
        if top:
            grease_bead(bead,(0,0,0),end,land-.00025,2.47,6.19,.00565,hand,rng)
        else:
            grease_bead(bead,(0,0,0),end,land-.00045,.55,4.12,.00575,hand,rng)
        if key=='S':
            displace_grease(bead.finish(),top,end,land)
    if (key,kind,hand) in (('S','Crown',-1),('S','Elbow',-1)):
        witness(b,hand,phase,r,top,rng)

def displace_grease(ob,top,end,land):
    """The bead starts thicker and narrower. A little works out from the
    loaded quadrant, then stays where it was squeezed. Fixed inner edge."""
    ob.shape_key_add(name=PREFIX+'Seated')
    k=ob.shape_key_add(name=PREFIX+'Held_in')
    ks=ob.data.shape_keys
    ks.name=ob.name+'.Film'
    for i,point in enumerate(k.data):
        if i%5==0: continue
        p=point.co
        a=atan2(p.z,p.x)
        lobe=(.5+.5*cos(a-(4.91 if top else 2.52)))**5
        r=math.hypot(p.x,p.z)
        reduction=max(0.,r-land)*(.11+.40*lobe)
        p.x-=cos(a)*reduction
        p.z-=sin(a)*reduction
        p.y-=(abs(p.y)-end)*lobe*.34
    # Drive from successive sampled extensions, keeping the swept film on
    # the faces through the rebound. The lower lip follows half a frame later.
    start=base.FRONT-1
    last=base.LOADED+10
    keys=[]
    value=1.
    for step in range(4*(last-start)+1):
        f=start+step*.25
        t=f-(.25 if top else .75)
        a=math.floor(t)
        e=base.extension(a)*(a+1-t)+base.extension(a+1)*(t-a)
        value=min(value,max(0.,e/base.TRAVEL))
        keys.append((f,value))
    base._keys(ks,k.path_from_id('value'),0,keys)

def pin(key,parent,kind,rng):
    knee_pin=kind=='Elbow'
    top=kind=='Crown'
    a=make('Knee.'+key,parent,loc=(L,0,0)) if knee_pin else parent
    b=Batch('Pin.'+kind+'.'+key,a)
    r=.026 if top else .033
    h=.166 if top else .126 if knee_pin else .169
    b.rod((0,-h,0),(0,h,0),r,'steel',52,.0015)
    # Fitted bronze thrust washers, radial grease port.
    for hand in HANDS:
        d=(0,hand,0)
        if top or knee_pin: journals(b,hand,top)
        s=.143 if top else .0626 if knee_pin else .071
        w=.005 if top else .006
        r2=.037 if top else .0465
        b.turn((0,0,0),[(s-.0003,r2-.002),(s+.0006,r2),(s+w-.0008,r2),
                (s+w,r2-.0008)],'bronze',40,d)
        retainer(b,hand,kind,key,rng)
    b.finish()

def scissors(key,piston,gear,rng):
    top=lug_ears(key,gear,U,True)
    bot=lug_ears(key,piston,D,False)
    torque_link(key,gear,U,True)
    lower=torque_link(key,piston,D,False)
    pin(key,top,'Crown',rng)
    pin(key,bot,'Root',rng)
    pin(key,lower,'Elbow',rng)

def cheek_support(b,hand):
    """Raking cheek transitions from the rotating pin to the piston socket.
    The tops die into the r=.142 barrel just below the stop ring at .237."""
    # The lower scissor casting carries the forward edge of the saddle.
    profile=[(-.122,.049),(-.092,.123),(-.063,.187),(-.033,.205),
             (.045,.229),(.079,.18),(.114,.092),(.115,.047)]
    def rise(pts,y0,y1):
        start=len(b.v)
        lo,hi=sorted((y0*hand,y1*hand))
        b.pad(pts,lo,hi,'body',.007,.021)
        for i in range(start,len(b.v)):
            x,y,z=b.v[i]
            t=base.smooth((z-.062)/.18)
            b.v[i]=(x,y-hand*t*.061,z)
    rise(profile,.102,.180)
    rise([(.034,.065),(.031,.235),(.064,.234),(.111,.072)],.142,.199)

def lock_plate(b,hand,phase,n,hero):
    # Rolled tri-lobed 6 mm keeper. Close fit around the pivot head.
    start=len(b.v)
    for y,offset,inside,finish in (
        (.21725,-.001,False,'body'),(.219,0,False,'body'),
        (.223,0,False,'nut'),(.224,-.001,False,'cut'),
        (.224,-.003,False,'nut'),(.224,.002,True,'keeper' if hero else 'nut'),
        (.223,.001,True,'steel'),(.21725,.001,True,'seat')):
        i=len(b.v)
        for j in range(n):
            a=phase+hand*tau*j/n
            r=.057 if inside else .071+.044*(.5+.5*cos((a-phase)*LOCKS_PER_END))**3.3
            r+=offset
            b.v.append((r*cos(a),hand*y,r*sin(a)))
        if i>start: b.span(i-n,i,n,finish)
    b.span(len(b.v)-n,start,n,'seat')

def lock_tabs(b,hand,a):
    """Two fingers peened up over opposing flats of the large pin nut."""
    for j in (0,2):
        phi=a+pi/6+j*pi/3
        # Profile in the local plane of the fold. The plate has a turned-up
        # heel, with its inner lip touching the hexagon at the chamfer.
        profile=[(.0408,.240),(.0408,.228),(.042,.2246),(.045,.2236),
                 (.066,.2236),(.066,.2254),(.046,.2254),(.0431,.227),
                 (.0431,.238),(.042,.240)]
        start=len(b.v)
        for dz in (-.010,.010):
            for r,y in profile:
                b.v.append((r*cos(phi)-dz*sin(phi),hand*y,r*sin(phi)+dz*cos(phi)))
        n=len(profile)
        idx=list(range(start,start+n))
        if hand<0: idx.reverse()
        b.face(reversed(idx),'steel',False)
        b.face([i+n for i in idx],'steel',False)
        for i,a0 in enumerate(idx):
            a1=idx[(i+1)%n]
            b.face((a0,a1,a1+n,a0+n),'nut')

def pin_head(b,hand,rng,hero):
    # Collar, torque nut and a hollow, relieved counterbore. Keep the web
    # of the original .126 pin under this stack. Bores are actual returns.
    d=(0,hand,0)
    a=-.19
    n=72 if hero else 40
    b.turn((0,0,0),[(.217,.062),(.219,.060,'ring'),(.224,.0576),
           (.225,.056),(.225,.051,'turned'),(.226,.05),(.226,.035),
           (.220,.035)],'steel',n,d,closed=True)
    hexagon(b,(0,0,0),hand,.2253,.239,.048,a,'ring',rub=hero,bore=.0297)
    bore=[(.222,.033),(.238,.033),(.2396,.032,'turned'),
        (.240,.031),(.240,.0287),(.2394,.0281,'ring'),(.2394,.0272,'turned'),
        (.240,.0267,'cut'),(.240,.0239,'seat'),(.2379,.0216),(.228,.0216,'slot')]
    if hero:
        # Deep broached socket with a narrow interrupted catch in the bore.
        b.turn((0,0,0),bore+[(.221,.0216),(.221,.020,'turned'),(.222,.0195),
               (.225,.0195,'cut'),(.226,.0185),(.226,.014),(.225,.0127,'seat'),
               (.217,.0127),(.217,.030)],'steel',n,d,closed=True)
        b.turn((0,0,0),[(.217,.0155),(.225,.0155),(.225,.0116,'turned'),
               (.224,.0106,'seat'),(.218,.0106,'slot'),(.218,.006)],
               'slot',6,d,.24,soft=False)
    else:
        b.turn((0,0,0),bore+[(.227,.020),(.227,.010)],'steel',n,d)
        b.turn((0,0,0),[(.218,.0195),(.228,.0195,'cut'),(.229,.0189),
              (.229,.0165,'seat'),(.228,.015),(.228,.008)],'ring',36,d)
    lock_tabs(b,hand,a)
    for j in (-1,1):
        x,z=j*.037*cos(a),j*.037*sin(a)
        b.turn((x,0,z),[(.238,.0033),(.2394,.0035,'slot'),(.2396,.0029),
                     (.2391,.0027)],'steel',18,d)
    if hero:
        for j in range(9):
            t=rng.uniform(.3,5.)
            arc(b,(0,0,0),rng.uniform(.024,.0264),hand*.24009,t,t+.62,
                rng.uniform(.00024,.00065),'ring',rng,19)

def safety_wire(b,studs,hand):
    """Bind adjacent nuts in the tightening direction. The two strands
    exchange sides above the large torque nut, clear of its raised tabs."""
    c0,c1=map(V,studs[:2])
    v=(c1-c0).normalized()
    perp=V((v.y,-v.x))
    def wrap(c,sign,side):
        # One strand through a corner drilling, one around the outside.
        if side==1:
            path=[(-.0095,.008),(-.0095,-.011),(-.0069,-.0135),
                  (.001,-.0153),(.0062,-.0154)]
        else:
            path=[(-.0095,.008),(-.0148,.004),(-.0153,-.003),
                  (-.0139,-.008),(-.0093,-.0125),(-.003,-.0149),
                  (.0038,-.0151),(.0062,-.0148)]
        return [c+sign*(x*v+z*perp) for x,z in path]
    def xyz(p,h):
        return (p.x,hand*h,p.y)
    q0=c0+.0105*v-.0148*perp
    q1=c1-.0105*v+.0148*perp
    n=WIRE_TURNS*10
    for side in (-1,1):
        path=[xyz(p,.243+side*.00088) for p in wrap(c0,1,side)]
        for i in range(n+1):
            t=i/n
            # One length of annealed wire, doubled back on itself.
            # Small variations of pitch where the pliers were reset.
            h=.243+.00069*sin(pi*t)
            twist=side*WIRE_RADIUS
            a=tau*WIRE_TURNS*t+.93*sin(tau*t)-.51*sin(3*tau*t)
            p=q0.lerp(q1,t)+perp*(twist*sin(a))
            path.append(xyz(p,h+twist*cos(a)))
        path.extend(xyz(p,.243+side*.00088) for p in reversed(wrap(c1,-1,side)))
        # Tucked pigtail on the second nut.
        for i in range(25):
            t=i/24
            p=c1+(.0095+.014*t-.003*t*t)*v+(-.008+.006*t*t)*perp
            path.append(xyz(p+perp*(side*WIRE_RADIUS*sin(6*pi*t)),
                          .243-.006*t*t+side*WIRE_RADIUS*cos(6*pi*t)))
        b.pipe(path,WIRE_RADIUS,'lockwire',8,1)

def locking_washer(b,c,hand,angle):
    """Turn one ear up a flat of the third nut and the other down over
    the edge of the lobe. The other two nuts are wired to each other."""
    phi=angle+pi/6
    profile=[(.0127,.241),(.0127,.229),(.0135,.2273),(.017,.2273),
             (.0226,.2258),(.0233,.2245),(.0233,.219),(.025,.219),
             (.025,.2254),(.0234,.2274),(.017,.229),(.0141,.229),
             (.0141,.240),(.0136,.241)]
    first=len(b.v)
    n=len(profile)
    for t in (-1.,1.):
        for r,y in profile:
            w=t*(.00325 if y>.239 else .0046)
            b.v.append((c[0]+r*cos(phi)-w*sin(phi),hand*y,c[2]+r*sin(phi)+w*cos(phi)))
    b.seal(first,n,'steel',hand>0)
    b.seal(first+n,n,'steel',hand<0)
    if hand<0: b.span(first,first+n,n,'zinc')
    else: b.span(first+n,first,n,'zinc')
    # A faded torque check, also visible past the folded lip on the plate.
    rng=Random(SEED+914)
    s=Surface(b,hand)
    u=V((cos(phi+1.998),sin(phi+1.998)))
    o=V((c[0],c[2]))
    for a,d in ((.0088,.0127),(.0148,.0176),(.0188,.025)):
        s.stroke(*(o+u*a),*(o+u*d),.0067,rng,'old',11)
    p=o+u*.021
    s.spall(p.x,p.y,rng,12,.0024,.00108,('old','old','rub','wash'))

def lock_studs(b,hand,phase,rng,hero):
    d=(0,hand,0)
    studs=[]
    for j in range(LOCKS_PER_END):
        a=phase+tau*j/LOCKS_PER_END
        x,z=.5*STUD_PCD*cos(a),.5*STUD_PCD*sin(a)
        c=(x,0,z)
        studs.append((x,z))
        b.turn(c,[(.223,.0175),(.225,.018),(.227,.018),(.228,.016)],
               'steel',28,d)
        # Seats carry a narrow spanner-polished edge.
        b.turn(c,[(.226,.0169),(.2275,.0169),(.2284,.0158),
                  (.2284,.0132),(.226,.0131)],'turned',24,d,closed=True)
        h=.247 if hero else .240
        angle=rng.random()
        tab=hero and j==2
        if tab:
            angle=a-pi/6
            h=.244
        hexagon(b,c,hand,.2281,h,.0147,angle,'zinc' if hero and not tab else 'nut')
        b.turn(c,[(h-.0005,.0087),(h+.001,.0087,'steel'),(h+.00165,.0082),
                   (h+.002,.0089,'ring'),(h+.0027,.0088,'cut'),
                   (h+.00385,.0075,'nut'),(h+.00385,.0068,'steel'),
                   (h+.0037,.0027,'seat'),(h+.0027,.0015,'slot'),
                   (h+.0026,.001)],'ring',24,d)
        if tab: locking_washer(b,c,hand,angle)
    if hero:
        safety_wire(b,studs,hand)


def tool_slots(b,first,n):
    """Two opposing spanner slots cut back into the raised retaining rim.
    This inboard ring was turned along -Y. Its first point is on -X."""
    rng=Random(SEED+246)
    for j in (5,n//2+5):
        a=pi-tau*j/n
        for k in range(8,14):
            for delta,q in enumerate((.081,.064,0.,-.064,-.081),-2):
                i=first+n*k+j+delta
                x,y,z=b.v[i]
                r=math.hypot(x,z)
                depth=(0,.0031,.0042,.0042,.0029,0)[k-8] if abs(delta)<2 else 0.
                b.v[i]=(r*cos(a+q),y+depth,r*sin(a+q))
        # Raised burr by the leading tool edge.
        for _ in range(4):
            t=a+rng.uniform(.083,.11)
            arc(b,(0,0,0),rng.uniform(.126,.128),-.21913,t,
                t+rng.uniform(.03,.14),rng.uniform(.00055,.0013),
                rng.choice(('cut','rub','wash')),rng,8)

def plate_wear(b):
    """Sector where a socket overlapped the anti-rotation plate. Avoid
    the safety wire. Second, softer arc by the nut with the tab washer."""
    rng=Random(SEED+122)
    for index,span in ((1,1.34),(2,.88)):
        t=KEEPER_PHASE+index*tau/3
        c=(.092*cos(t),0,.092*sin(t))
        for j in range(6):
            a=t+pi+rng.uniform(-1.,.32)
            arc(b,c,rng.uniform(.0188,.0237),-.224043-j*.000012,
                a,a+span*rng.uniform(.37,1.),
                rng.uniform(.00046,.00178),
                ('seat','turned','wash','cut','rub','steel')[j],rng,n=14)
    # Blackened deposit extends down from the pressure port. This region is
    # under the adjacent flange, so leave a narrow patch of polished return.
    s=Surface(b,-1)
    s.spall(-.103,-.063,rng,16,.0042,.00159,('oil','ash','dust','wash'))
    for x,z,dx,dz in ((-.101,-.056,.006,-.009),(-.099,-.064,.004,-.005)):
        s.stroke(x,z,x+dx,z+dz,.0033,rng,'oil',12)

def pivot(key,piston,rng):
    """Dress, but keep, the shared load pin of radius .126 on the piston."""
    b=Batch('Bearing.'+key,piston)
    # The thin inboard bearing seam shows in raking light during the
    # push-in. Turn it into the journal, keeping its original OD.
    seam=[(-.142,.145,'ring'),(-.139,.144,'seat'),(-.137,.141,'slot'),
          (-.133,.141,'bronze'),(-.131,.143,'turned'),(-.129,.144),(-.127,.145)]
    profile=[(-.204,.132),(-.197,.140),(-.18,.145)]
    if key=='S': profile.extend(seam)
    profile.extend([(-.074,.145),(-.026,.151),(.026,.151),(.074,.145),
                    (.18,.145),(.197,.140),(.204,.132)])
    b.turn((0,0,0),profile,'body',72 if key=='S' else 48)
    for hand in HANDS:
        near=hand==(-1 if key=='S' else 1)
        hero=key=='S' and near
        n=96 if hero else (40 if key=='S' else 32)
        d=(0,hand,0)
        cheek_support(b,hand)
        race='race' if hero else 'ring'
        # The large outside flange rolls under to a dark joint, giving a
        # readable parting line even in the wide contact view.
        first=len(b.v)
        b.turn((0,0,0),[(.182,.144),(.195,.147),(.202,.147),(.208,.145),
              (.212,.142,race),(.213,.139,race),(.213,.136,'seat'),
              (.211,.1355,race),(.211,.131),(.217,.131,'nut'),
              (.219,.129,race),(.219,.125,'seat'),(.217,.122),(.216,.118)],
              'body',n,d)
        if hero: tool_slots(b,first,n)
        b.turn((0,0,0),[(.214,.122),(.216,.122),(.2181,.12),
               (.2181,.117,race),(.2176,.115,'seat'),(.2176,.1115,'slot'),
               (.2163,.1100,'turned'),(.2176,.1085,race),
               (.2176,.106,race),(.2165,.1044,'seat'),
               (.2176,.1025,race),(.2176,.054)],race,n,d)
        phase=KEEPER_PHASE if near else .493
        lock_plate(b,hand,phase,n,hero)
        pin_head(b,hand,rng,hero)
        lock_studs(b,hand,phase,rng,hero)
        # Pressure port in the otherwise sheltered patch between two feet.
        if near:
            grease_bead(b,(0,0,0),.2181,.117,3.4,5.7,.006,hand,rng)
            grease_nipple(b,(-.101,hand*.216,-.052),(0,hand,0))
            for i in range(7):
                a=rng.uniform(1.,4.9)
                radius=rng.uniform(.1255,.128)
                end=a+rng.uniform(.21,.6)
                if hero and a<2.91 and end>2.72:
                    end=min(end,2.72) if a<2.72 else end+.36
                    if a>=2.72: a+=.36
                arc(b,(0,0,0),radius,hand*.21914,a,end,.0011,'ring',rng,18)
        if hero: plate_wear(b)
    b.finish()

def saddle_relief(b,first,n,face_y):
    """A shallow radiused recess between the spreading ribs. Stitch the
    rolled mouth into the actual face so the bevel can pick up ground light."""
    from mathutils.geometry import tessellate_polygon
    lip=rounded([(-.063,-.245),(-.038,-.335),(.035,-.335),(.058,-.260),
                 (.014,-.258),(-.008,-.237)],.024)
    start=len(b.v)
    m=len(lip)
    for inset_by,depth,dirt,polish in (
            (0.,0.,0.,.1),(.002,.00035,.04,.68),(.004,.0015,.05,.37),
            (.0057,.004,.12,.0),(.0075,.010,.18,.0),(.009,.014,.38,.0),
            (.011,.016,.65,.0),(.013,.017,.8,.0),(.015,.0174,.22,.0)):
        i=len(b.v)
        for x,z in inset(lip,inset_by):
            w=.54+.26*cos(x*111+z*19)+.17*sin(z*78-x*47)
            b.dirt[len(b.v)]=dirt*(w+.61*base.smooth((-z-.27)/.05))
            b.burnish[len(b.v)]=polish*(.48+w)
            b.v.append((x,face_y+depth,z))
        if i>start: b.span(i,i-m,m,'body')
    b.seal(i,m,'body')
    order=[list(range(first,first+n)),list(reversed(range(start,start+m)))]
    contours=[[V((b.v[k][0],b.v[k][2],0)) for k in row] for row in order]
    indices=order[0]+order[1]
    for t in tessellate_polygon(contours):
        b.face([indices[k] for k in t],'body',False)

def inspection(b,d,hand,rng,hero):
    x,z=d*.223,-.253
    dr=(0,hand,0)
    b.turn((x,0,z),[(.050,.033),(.079,.033),(.084,.032),(.088,.027),
           (.089,.025,'seat'),(.089,.018)],'forge',32,dr)
    a=rng.uniform(-.36,.6)
    hexagon(b,(x,0,z),hand,.088,.097,.0205,a,'zinc' if hero else 'steel')
    if hero:
        b.turn((x,0,z),[(.085,.029),(.0874,.029),(.0897,.027,'cut'),
                   (.090,.026),(.090,.024,'seat'),(.0895,.022),
                   (.0895,.0165),(.085,.0165)],'nut',32,dr,closed=True)
    b.turn((x,0,z),[(.096,.014),(.098,.013),(.098,.010,'seat'),
                 (.0972,.008)],'turned',24,dr)
    lo,hi=sorted((hand*.097,hand*.0984))
    b.pad([(x+w*cos(a)-t*sin(a),z+w*sin(a)+t*cos(a))
           for w,t in ((-.011,-.0016),(.011,-.0016),(.011,.0016),(-.011,.0016))],
           lo,hi,'slot',.0002,.001)
    arc(b,(x,0,z),.011,hand*.09812,.27,2.25,.0016,'rub',rng,18)

def pressure_plug(b,hand):
    """Shouldered plug over the crossing of the two drillings."""
    c=(0,0,-.194)
    d=(0,hand,0)
    b.turn(c,[(.136,.018),(.140,.018),(.143,.016,'cut'),
           (.144,.0155),(.144,.014,'bronze'),(.1453,.014),(.146,.013)],
           'body',32,d)
    hexagon(b,c,hand,.1455,.154,.0127,.32,'nut')
    b.turn(c,[(.153,.0085),(.1545,.0086,'cut'),(.155,.0081,'ring'),
             (.155,.0067,'seat'),(.1546,.0059),(.1544,.0036,'slot'),
             (.1541,.0027)],'steel',28,d)

def hydraulics_block(b,hand,rng,hero):
    # A recessed Y-shaped oilway down the rocking saddle. Its high end is
    # under the bearing lip throughout the 40 mm axle offset. The opposite
    # banjos feed the two ends of the truck at slightly different heights.
    lo,hi=sorted((.094*hand,.139*hand))
    casting=[(-.103,-.228),(-.089,-.171),(-.035,-.145),(-.031,-.083),
          (.034,-.083),(.036,-.154),(.093,-.194),(.086,-.252),(.014,-.247),
          (-.009,-.223)]
    if hero:
        # The bronze shims and fastening faces are protected from blast.
        b.pad(casting,-.115,-.106,'seat',.0015,.016)
        b.pad(list(inset(list(map(V,reversed(casting))),.0018)),-.139,-.115,
              'forge',.005,.016)
        pressure_plug(b,hand)
    else:
        b.pad(casting,lo,hi,'web',.005,.016)
        b.rod((0,hand*.137,-.194),(0,hand*.147,-.194),.014,'body',24,.002)
        b.rod((0,hand*.145,-.194),(0,hand*.152,-.194),.011,'nut',6,.001,.16)
    for d in HANDS:
        z=-.210-.010*d
        x=d*.060
        direction=(0,hand,0)
        n=36 if hero else 20
        b.turn((x,0,z),[(.115,.031),(.136,.031),(.140,.028,'ring'),
               (.142,.026),(.144,.026,'bronze'),(.144,.025),(.146,.023)],
               'body',n,direction)
        b.turn((x,0,z),[(.144,.021),(.146,.023),(.149,.024),
               (.168,.024),(.171,.022),(.172,.018,'bronze'),(.174,.017)],
               'zinc' if hero and d<0 else 'nut',n,direction)
        hexagon(b,(x,0,z),hand,.173,.184,.017,rng.uniform(0,1),'zinc' if hero else 'nut')
        if hero:
            # Face the head after drilling. Leave the axial closure dark.
            b.turn((x,0,z),[(.1833,.0105),(.184,.0106,'cut'),
                   (.185,.0097,'zinc'),(.185,.0073,'steel'),
                   (.1846,.0065),(.1846,.0039,'seat'),(.1842,.0031)],
                   'steel',24,direction)
            b.turn((x,0,z),[(.169,.0209),(.1714,.0209,'bronze'),
                   (.172,.0203),(.172,.018,'cut'),(.173,.0168),
                   (.173,.0153,'seat'),(.171,.0153)],'bronze',n,direction,closed=True)
        else:
            b.rod((x,.183*hand,z),(x,.1844*hand,z),.007,'ring',20,.0003)
        # Splayed forged ribs run into the lower flange.
        a,c=sorted((hand*.079,hand*.127))
        start=len(b.v)
        b.pad([(d*u,v) for u,v in [(.146,-.14),(.164,-.162),(.077,-.340),
               (.042,-.350),(.045,-.327)]],a,c,'body',.006,.017)
        if hero:
            for i in range(start,len(b.v)):
                x,y,z=b.v[i]
                w=.54+.27*sin(149*z)+.22*sin(223*x)
                b.burnish[i]=w*base.smooth((-y-.12)/.006)
                b.dirt[i]=w*(.14+.59*base.smooth((-z-.303)/.039))
    if hero:
        # Small half-wiped spots of grime where the banjo head bears.
        for x,z in ((-.060,-.2),(.060,-.22)):
            arc(b,(x,0,z),.019,.1721*hand,3.7,5.4,.0026,'oil',rng,20)

def stabilizer(b):
    """The short forward restraint cylinder visible over the front axle
    in the early gear drawing. Both lugs are on the axle side of the pivot."""
    p=V((-.151,0,-.058))
    axis=V((-1,0,-.143)).normalized()
    def at(t): return p+t*axis
    b.turn(p,[(.008,.041),(.035,.053),(.063,.053),(.069,.048),
            (.349,.048),(.359,.052),(.376,.052),(.387,.045),
            (.398,.044),(.402,.039,'seat'),(.408,.036)],'forge',36,axis)
    b.rod(at(.405),at(.809),.030,'steel',32,.002)
    b.turn(p,[(.416,.034),(.446,.034),(.450,.032),
            (.594,.032),(.599,.030)],'turned',32,axis)
    for t in (.06,.34,.614):
        b.rod(at(t),at(t+.015),.054 if t<.5 else .047,'body',32,.002)
    for h in HANDS:
        lo,hi=sorted((h*.036,h*.061))
        b.pad([(-.843,-.288),(-.842,-.120),(-.760,-.100),
              (-.758,-.278)],lo,hi,'forge',.003,.023)
    b.turn(p,[(.606,.037),(.61,.044),(.650,.045),(.655,.042),
            (.743,.042),(.761,.044),(.783,.044),(.79,.040),
            (.793,.034,'seat'),(.793,.031)],'body',36,axis)
    b.rod(at(.789),at(.803),.035,'nut',24,.001)
    b.rod(at(.801),at(.819),.022,'ring',6,.002,.4)
    b.rod(at(.817),at(.820),.013,'seat',18,.001)

def transit_wear(b):
    """Brake dust comes in from both axles, mud sticks behind the flanges.
    Preserve the highlights on the top edges of the spreading feet."""
    for i,(x,y,z) in enumerate(b.v):
        if y>.006: continue
        travel=base.smooth((abs(x)-.044)/.45)
        low=base.smooth((-z-.080)/.27)
        patch=.72+.16*sin(x*68-z*25)+.12*sin(x*24+57*z)
        b.soot[i]=(.096+.43*travel+.21*low)*patch
        if -.392<z<-.312 and -.089<y<-.075:
            b.dirt[i]=.11+.36*low*patch
            if z<-.350:
                b.burnish[i]=.46*patch
    # Short paired cuts along exposed beads. Sample the surface of the
    # turned-up rim, keeping the narrow bright lips below the oxide.
    s=Surface(b,-1)
    rng=Random(SEED+753)
    for x,z,dx,dz in ((-.146,-.173,.024,-.043),(.118,-.236,-.017,-.034),
                      (-.067,-.313,-.011,.023),(.126,-.368,.039,.0023),
                      (-.235,-.360,.047,-.004),(.045,-.379,.026,.0018)):
        s.stroke(x,z,x+dx,z+dz,.0043,rng,'seat',10)
        s.stroke(x+.001,z+.00095,x+dx*.73,z+dz*.73+.0011,.0028,rng,'cut',8)
        s.spall(x+.54*dx,z+.54*dz,rng,5,.005,.0024,('rub','dust','steel'))
    # The line fitter's marks and residue below the forward banjo.
    for x,z in ((-.077,-.217),(.049,-.241),(-.051,-.228)):
        s.spall(x,z,rng,9,.005,.0023,('oil','wash','dust','web'))

def heel_pads(b):
    """Two relieved jack shoes seated across the low flange. The exposed
    corners take the spanner. One shoe has newer cadmium-plated hardware."""
    rng=Random(SEED+840)
    for d in HANDS:
        x=d*.194
        corners=[(x+u,z) for u,z in ((-.053,-.353),(-.040,-.389),
                  (.035,-.389),(.053,-.354),(.046,-.344),(-.046,-.344))]
        b.pad(corners,-.094,.094,'seat',.0031,.008)
        b.pad([(x-.042,-.381),(x-.037,-.395),(x+.035,-.395),(x+.041,-.381)],
              -.083,.083,'steel',.0022,.005)
        for u in (-.027,.027):
            z=-.363
            b.rod((x+u,-.092,z),(x+u,-.097,z),.010,'ring',12,.0012)
            b.rod((x+u,-.096,z),(x+u,-.103,z),.0084,'nut' if d>0 else 'zinc',
                  6,.0013,rng.uniform(.15,1.13))
            b.turn((x+u,0,z),[(.1027,.0045),(.1036,.0041,'nut'),
                              (.104,.0038),(.104,.0023,'seat'),(.1033,.0021)],
                   'ring',12,(0,-1,0))
        for i in range(3):
            a=x+rng.uniform(-.032,.010)
            z=-.389+rng.uniform(.001,.005)
            b.rod((a,-.083,z),(a+rng.uniform(.004,.024),-.083,z+.0011),
                  .00069,'rub' if i==1 else 'nut',5)

def test_point(b):
    """Local pressure pickup on the forward web. A metal-sheathed
    terminal, two sprung clips and a flexible 6 mm lead to a grommet.
    Offsets stay with the fixed axle and clear the inspection plug."""
    x,z=-.141,-.233
    d=(0,-1,0)
    b.turn((x,0,z),[(.102,.014),(.111,.016),(.115,.015,'ring'),
           (.116,.012),(.118,.012)],'body',18,d)
    b.rod((x,-.116,z),(x,-.127,z),.012,'nut',6,.0014,.71)
    b.turn((x,0,z),[(.125,.0085),(.128,.0094,'bronze'),(.130,.0094,'seat'),
                    (.131,.0086),(.14,.0081,'steel'),(.142,.0065)],
           'steel',16,d)
    b.rod((x,-.135,z),(x,-.135,z-.016),.0066,'ring',12,.0008)
    b.rod((x,-.135,z-.015),(x,-.135,z-.022),.006,'zinc',12,.00065)
    b.rod((x,-.135,z-.021),(x,-.135,z-.027),.0045,'hose',10)
    # A swaged bright cap and dull inner seal on the pressure switch.
    b.turn((x,0,z),[(.141,.0073),(.142,.0074,'zinc'),(.1431,.0064),
          (.1431,.0049,'seat'),(.1426,.0041)],'nut',16,d)
    # Pressed saddle clips bolted to bosses on the gusset and the web.
    def clip(x,y,z,rise,length):
        y0=y+.002
        b.pad([(x-.007,z-.019),(x+.007,z-.019),(x+.007,z+.004),
               (x-.007,z+.004)],y0,y+length,'body',.0011,.0024)
        v=V((.0054,.0,rise))
        c=V((x,y,z))
        b.rod(c-v,c+v,.00525,'zinc',12,.0008)
        b.rod((x,y+.003,z-.011),(x,y-.002,z-.011),.0046,'nut',6,.0007,.38)
    clip(-.170,-.117,-.288,.0029,.041)
    clip(-.269,-.080,-.294,-.0016,.029)
    b.rod((-.307,-.055,-.261),(-.307,-.068,-.261),.0097,'ring',16,.0013)
    b.rod((-.307,-.066,-.261),(-.307,-.071,-.261),.0075,'hose',12,.00095)
    first=len(b.v)
    b.pipe([(x,-.135,z-.024),(-.146,-.134,-.269),(-.156,-.127,-.280),
            (-.170,-.117,-.288),(-.193,-.111,-.299),(-.219,-.110,-.305),
            (-.245,-.099,-.303),(-.269,-.080,-.294),(-.296,-.078,-.285),
            (-.306,-.082,-.270),(-.307,-.080,-.262),(-.307,-.066,-.261)],
           .00315,'zinc',9,4)
    # Part of the sheath lost its dark outer jacket alongside the clamp.
    # Most of the span shows the grey armour, both ends retain the rubber.
    offset=len(b.idx)-44*9-2
    for j in range(44):
        if j<9 or j>31:
            for k in range(9): b.idx[offset+9*j+k]=b.mats.index('hose')
    return first

def ringdown(t,freq,decay):
    if t<=0.: return 0.
    return sin(freq*t)*math.exp(-decay*t)*(1.-base.smooth((t-13.)/8.))

def lead_swing(ob,first):
    """The curved span can turn about its two clips without stretching.
    Rotate the centreline, leaving the grommet and both clips seated."""
    from mathutils import Matrix
    ob.shape_key_add(name=PREFIX+'Hung')
    a=V((-.170,-.117,-.288))
    d=(V((-.269,-.080,-.294))-a).normalized()
    for sign,name in ((-1,'Inward'),(1,'Outward')):
        k=ob.shape_key_add(name=PREFIX+name)
        ks=ob.data.shape_keys
        ks.name=ob.name+'.Swing'
        for j in range(13,28):
            t=(j-12)/16.
            r=Matrix.Rotation(sign*.315*base.smooth(min(t,1.-t)*5.),3,d)
            for i in range(first+j*9,first+(j+1)*9):
                p=k.data[i].co
                p[:]=a+r@(p-a)
        keys=[]
        for tick in range(4*(base.REAR-1),4*(base.LOADED+24)):
            f=tick*.25
            v=(.63*ringdown(f-base.REAR,1.15,.258)
               +1.2*ringdown(f-base.FRONT-.35,1.24,.217)
               -.31*ringdown(f-base.LOADED,1.11,.235))
            keys.append((f,max(0.,min(1.,sign*v))))
        base._keys(ks,k.path_from_id('value'),0,keys)

def beam(key,axle,rng):
    b=Batch('Beam.'+key,axle)
    # Deep one-piece web and flanged feet.
    b.pad([(-AX,-.365),(-.43,-.341),(-.22,-.355),(0,-.366),
           (.22,-.355),(.43,-.341),(AX,-.365),(AX,-.202),
           (.48,-.192),(.292,-.17),(.16,-.098),(0,-.068),(-.16,-.098),
           (-.292,-.17),(-.48,-.192),(-AX,-.202)],-.057,.057,'web',.013,.048)
    b.pad([(-AX,-.376),(-.44,-.357),(0,-.385),(.44,-.357),(AX,-.376),
           (AX,-.337),(.45,-.317),(0,-.341),(-.45,-.317),(-AX,-.337)],
           -.083,.083,'body',.007,.024)
    b.pad([(-.16,-.303),(-.10,-.355),(.10,-.355),(.16,-.303),(.19,-.115),
           (.117,.041),(.061,.079),(-.064,.079),(-.117,.041),(-.19,-.115)],
           -.109,.109,'body',.012,.044,well=saddle_relief if key=='S' else None)
    for d,end in ENDS:
        # Two sloping shoulders merge into each transverse housing.
        for hand in HANDS:
            y=hand*.064
            b.pad([(d*x,z) for x,z in [(.032,-.137),(.238,-.186),(.60,-.222),
                (.791,-.244),(.79,-.176),(.535,-.14),(.297,-.101),(.203,-.066),
                (.104,.022),(.042,.021)]],y-.028,y+.028,'forge',.008,.026)
            b.pad([(d*x,z) for x,z in [(.159,-.135),(.306,-.190),(.193,-.333),
                      (.14,-.33)]],y-.019,y+.019,'body',.006,.019)
            # Inspection plugs on the inboard half.
            if hand==(-1 if key=='S' else 1):
                inspection(b,d,hand,rng,key=='S')
        x=d*AX
        b.turn((x,0,Z),[(-.109,.090),(-.084,.090),(-.078,.117),(-.064,.125),
                 (.064,.125),(.078,.117),(.084,.09),(.109,.09)],'body',40)
        b.rod((x,-.231,Z),(x,.231,Z),.054,'steel',32,.003)
    for hand in HANDS:
        hydraulics_block(b,hand,rng,key=='S' and hand==-1)
    stabilizer(b)
    if key=='S':
        transit_wear(b)
        heel_pads(b)
        lead=Batch('Pickup.S',axle)
        first=test_point(lead)
        lead_swing(lead.finish(),first)
    b.finish()

def stator_lips(b,c):
    """Stepped stationary edges behind the pressure pistons. The repeated
    edge lands are the narrow exposed part of the stack. Cut the sector
    for the upper pipe union right back through the cover flange."""
    profile=[
        (.066,.204,'ash'),(.066,.210,'heat'),(.067,.212,'turned'),
        (.069,.213,'blue'),(.072,.213,'ash'),(.073,.210,'slot'),
        (.075,.210,'heat'),(.075,.216,'ring'),(.0765,.219,'cut'),
        (.078,.220,'heat'),(.081,.220,'ash'),(.082,.217,'slot'),
        (.084,.217,'blue'),(.084,.224,'nut'),(.0855,.226,'rub'),
        (.087,.227,'heat'),(.09,.227,'seat'),(.091,.224,'slot'),
        (.093,.224,'heat'),(.093,.231,'turned'),(.094,.233,'nut'),
        (.096,.235,'heat'),(.099,.235,'seat'),(.100,.233,'ash'),
        (.103,.233,'ash'),(.103,.199,'ash'),(.089,.198,'ash'),
        (.088,.204,'ash')]
    # The service pipe is at ~45 degrees in the front axle's XZ plane.
    # Each of the two ends has a milled, dark face.
    n=56
    first=len(b.v)
    for i in range(n+1):
        a=1.04+(tau-.504)*i/n
        for y,r,m in profile:
            b.v.append((c[0]+r*cos(a),y,c[2]+r*sin(a)))
    count=len(profile)
    for j,(_,_,m) in enumerate(profile):
        k=(j+1)%count
        for i in range(n):
            u=first+i*count
            finish=m
            if j in (2,8,14,20):
                if (j==2 and 5<i<16) or (j==14 and 18<i<26):
                    finish='heat'
                elif j==8 and (17<i<25 or 8<i<14):
                    finish='steel'
                elif j==20 and 11<i<19:
                    finish='blue'
            b.face((u+j,u+k,u+k+count,u+j+count),finish)
    b.seal(first,count,'ash',True)
    b.seal(first+count*n,count,'ash')
    # Two short shouldered studs on the exposed face secure the backplate.
    for a in (2.876,3.49):
        x,z=c[0]+.188*cos(a),c[2]+.188*sin(a)
        b.turn((x,0,z),[(.050,.007),(.052,.009),(.057,.009,'turned'),
               (.058,.012),(.062,.013,'heat'),(.084,.015),
               (.09,.016)],'steel',16)
        b.rod((x,.044,z),(x,.053,z),.0083,'nut',6,.00084,a)

def brake_pack(key,axle,d,end,hand,rng):
    """Non-rotating side of the pack. The shared spinning dust cover begins
    118 mm off centre. Our outer shield returns just outside its radius."""
    io='I' if hand==(-1 if key=='S' else 1) else 'O'
    b=Batch('Brake.'+key+'.'+end+'.'+io,axle)
    x=d*AX
    dr=(0,hand,0)
    c=(x,0,Z)
    hero=key=='S' and end=='F'
    blue=end=='F' and io=='I'
    gap=hero and io=='O'
    if gap: stator_lips(b,c)
    m='blue' if blue else 'heat'
    n=64 if hero else 40 if key=='S' else 24
    # Stationary pressure casting, recessed torque tube, thin steel shield
    # and overlapping lips, with the wear face sheltered under the folded rim.
    b.turn(c,[(.058,.089),(.067,.124),(.076,.131,'ring'),(.076,.142),
              (.078,.145,m),(.085,.162),(.087,.188),(.090,.195),
              (.090,.204,'ash'),(.096,.211),(.096,.218),(.100,.221),
              (.103,.220,'slot'),(.104,.211),(.108,.211,'steel'),(.109,.219),
              (.111,.221),(.114,.221,'ash'),(.116,.217),(.116,.072),(.058,.072)],
              'ash',n,dr,closed=True)
    b.turn(c,[(.095,.205),(.089,.212),(.09,.216),(.098,.227),
              (.104,.237),(.107,.240,'ring'),(.109,.24,'ash'),
              (.111,.239),(.116,.239,m),(.118,.241),(.124,.241,'steel'),
              (.128,.240),(.128,.235),(.109,.233,'ash'),(.103,.218)],
              m,n,dr,closed=True)
    b.turn(c,[(.067,.145),(.070,.151),(.077,.151),(.082,.146),
              (.081,.139),(.070,.139)],'steel',n,dr,closed=True)
    # Pressure cylinders around the torque plate. Cast bosses and varying
    # wrench angles keep specular accents from making a continuous white ring.
    for i in range(BRAKE_BOLTS):
        a=tau*i/BRAKE_BOLTS+.05
        ux,z=x+.172*cos(a),Z+.172*sin(a)
        p=(ux,0,z)
        if gap:
            # A turned step below each pressure head catches the paving.
            b.turn(p,[(.056,.019,'nut'),(.058,.023,'ring'),(.061,.023,'turned'),
                      (.062,.022,'ash'),(.064,.0219,'seat'),(.067,.022,'steel'),
                      (.069,.0235,'heat' if i%3==2 else 'nut'),
                      (.076,.025),(.081,.029),(.093,.029)],'seat',16,dr)
        else:
            b.turn(p,[(.056,.019),(.058,.023),(.076,.025),(.081,.029),
                     (.093,.029)],'seat',18 if hero else (12 if key=='S' else 10),dr)
        b.rod((ux,.054*hand,z),(ux,.060*hand,z),.016,'turned' if gap else 'ring',14,.001)
        b.rod((ux,.047*hand,z),(ux,.055*hand,z),.012,'nut' if i%3==1 else 'steel',6,.0016,rng.random())
        if hero:
            b.rod((ux,.046*hand,z),(ux,.048*hand,z),.006,'seat',12,.0006)
            # Cast rib between adjacent cylinders.
            q=a+pi/BRAKE_BOLTS
            v=V((cos(q),sin(q)))
            e=V((-v.y,v.x))
            lo,hi=sorted((.071*hand,.096*hand))
            b.pad([(x+v.x*t+e.x*u,Z+v.y*t+e.y*u) for t,u in
                   ((.134,-.011),(.202,-.006),(.202,.006),(.134,.011))],
                  lo,hi,'ash',.0018,.004)
    if io=='I' and end=='A':
        for _ in range(3):
            t=rng.uniform(.92,1.75)
            arc(b,c,rng.uniform(.236,.239),hand*.1281,t,t+rng.uniform(.78,1.44),
                rng.uniform(.00035,.0017),'rub',rng,38)
    b.finish()

def bend_guard(b,pts):
    """A short, open anti-kink spring over the inboard hose. Tighter first
    turns against the swage. The spring shares the flex of the rubber."""
    line=spline(pts[:8],10)
    pos=0.
    j=0
    path=[]
    for i in range(GUARD_TURNS*16+1):
        t=i/16
        station=.0105+GUARD_PITCH*(t-.57*min(t,2))
        a=tau*t
        while pos+(line[j+1]-line[j]).length<station:
            pos+=(line[j+1]-line[j]).length
            j+=1
        v=line[j+1]-line[j]
        p=line[j]+v.normalized()*(station-pos)
        across=v.cross(V((0,0,1))).normalized()
        up=across.cross(v).normalized()
        path.append(p+(across*cos(a)+up*sin(a))*(HOSE_R+.00072))
    b.pipe(path,.00127,'zinc',7,1)

def layline(b,first,n):
    """Faded hose index stripe under the spring. Interpolate on the jacket
    itself so the stripe stays on a single flat through the small rebound."""
    rng=Random(SEED+18)
    for j in range(1,31):
        i=first+j*n+8
        p,q=V(b.v[i]),V(b.v[i+1])
        normal=(q-p).cross(V(b.v[i+n])-p).normalized()
        shift=.52+.24*sin(.135*j)
        w=rng.uniform(.13,.24)
        a=len(b.v)
        for t in (shift-w,shift+w):
            b.v.append(tuple(p.lerp(q,t)-normal*.000075))
        if j>1 and j not in (15,16,22):
            b.face((a-2,a,a+1,a-1),'lay')

def feed(key,axle,d,end,hand,rng):
    io='I' if hand==(-1 if key=='S' else 1) else 'O'
    b=Batch('Feed.'+key+'.'+end+'.'+io,axle)
    # The metal tail stops before the moving shoulder and a rubber length
    # sweeps inwards. The last union seats on the fixed annular pressure pack.
    zo=-.210-.010*d
    hero=key=='S' and io=='I'
    n=28 if hero else 16
    # Clock the unions up off the inspection plugs. Leave room for the
    # flare to end before the shoulder of the tyre sweeps past.
    c=V((d*.060,hand*.158,zo))
    dr=V((d,-.15*hand,.287 if d<0 else .234)).normalized()
    def along(s): return c+dr*s
    b.turn(c,[(.009,.013),(.019,.015),(.034,.015),(.040,.013)],
           'nut',n,dr)
    b.rod(along(.023),along(.037),.0178,'nut',6,.0013,rng.random())
    b.rod(along(.036),along(.043),.0138,'bronze',n,.0007)
    b.rod(along(.042),along(.060),.0198,'zinc',6,.002,rng.random())
    b.turn(c,[(.059,.013),(.064,.013,'cut'),(.066,.015),(.069,.015,'seat'),
             (.070,.013),(.073,.013,'nut'),(.074,.014),(.082,.014,'seat'),
             (.083,.0128),(.085,.0128,'cut'),(.086,.0145),(.090,.0145,'cut'),
             (.091,.0134)],'nut',n,dr)
    if hero:
        b.turn(c,[(.074,.0137),(.0745,.0143),(.0755,.0145,'zinc'),
                  (.077,.0145,'ring'),(.0773,.0141),(.0781,.0141,'zinc'),
                  (.0784,.0145),(.0808,.0145,'cut'),(.0818,.014),
                  (.082,.0137)],'cut',n,dr)
    jitter=rng.uniform(-.007,.007)
    pts=[along(.083),along(.099)]+[(d*x,hand*y,z) for x,y,z in
         ((.180,.140,zo+.031),(.211,.131,zo+.033),
          (.248,.117,zo+.029),(.280,.110,zo+.019),
          (.318,.104,-.202),(.363,.090,-.226+jitter),(.435,.085,-.241+jitter),
          (.495,.099,-.248),(.537,.105,-.226),(.556,.106,-.192),
          (.570,.104,-.156),(.593,.091,-.129),(.635,.057,-.115),
          (.654,.055,-.115),(.683,.055,-.115))]
    num=12 if n>16 else 9
    first=len(b.v)
    b.pipe(pts,HOSE_R,'hose',num,4 if key=='S' else 2)
    if hero and d<0: layline(b,first,num)
    if hero: bend_guard(b,pts)
    last=len(b.v)
    # Clamp on the fixed web, low enough to clear the tread when it spreads.
    x,z=.435*d,-.241+jitter
    b.rod((x-.010,.085*hand,z),(x+.010,.085*hand,z),.013,'steel',16,.001)
    lo,hi=sorted((hand*.056,hand*.09))
    b.pad([(x-.009,z-.025),(x+.009,z-.025),(x+.009,z+.003),
           (x-.009,z+.003)],lo,hi,'web',.002,.004)
    b.rod((x,.086*hand,z-.019),(x,.096*hand,z-.019),.006,'cut',6,.0008,.17)
    x,z=.683*d,-.115
    b.rod((x-.026*d,.055*hand,z),(x,.055*hand,z),.014,'steel',6,.001,.43)
    b.rod((x,.047*hand,z),(x,.107*hand,z),.017,'steel',18,.003)
    b.rod((x,.046*hand,z),(x,.060*hand,z),.022,'nut',6,.001,.29)
    o=b.finish()
    if hero:
        spring(o,first,last,d,hand)

def spring(o,start,stop,d,hand):
    """A few millimetres of flex between hard points during the double hit.
    The frame of each transient comes from the corresponding axle contact."""
    o.shape_key_add(name=PREFIX+'Rest')
    k=o.shape_key_add(name=PREFIX+'Relax')
    ks=o.data.shape_keys
    ks.name=o.name+'.Flexure'
    for i in range(start,stop):
        p=k.data[i].co
        u=(d*p.x-.155)/.263
        if 0.<u<1.:
            weight=sin(pi*(u+.15*sin(pi*u)))**2
            p.z-=HOSE_DIP*weight
            p.y-=hand*.0016*weight
    k.slider_min=-1.
    # Each clipped length feels a smaller impulse from the opposite axle,
    # and a last one as the compression stops. Slightly different frequencies
    # for the two swages. Quarter frames give a continuous path at the shutter.
    def displacement(f):
        if d>0:
            v=(1.24*ringdown(f-base.REAR,1.09,.244)
               +.43*ringdown(f-base.FRONT-.21,1.09,.252))
        else:
            v=(.40*ringdown(f-base.REAR-.31,.98,.249)
               +1.31*ringdown(f-base.FRONT,.98,.218))
        v-=.24*ringdown(f-base.LOADED-.18,.89,.205)
        return max(-1.,min(1.,v))
    base._keys(ks,k.path_from_id('value'),0,
               [(i*.25,displacement(i*.25))
                for i in range(4*(base.REAR-1),4*(base.LOADED+24))])


def build():
    global COL
    COL=bpy.data.collections.new('BOGIE')
    bpy.context.scene.collection.children.link(COL)
    materials()
    for i,key in enumerate(SIDES):
        rng=Random(SEED+1009*i)
        piston=base.part('Oleo.'+key)
        gear=base.part('Gear.'+key)
        axle=base.part('Axle.'+key)
        beam(key,axle,rng)
        for d,end in ENDS:
            for hand in HANDS:
                brake_pack(key,axle,d,end,hand,rng)
                feed(key,axle,d,end,hand,rng)
        pivot(key,piston,rng)
        scissors(key,piston,gear,rng)
    hide_stubs()
