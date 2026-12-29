"""Flight 376, H. Port glazing in the moving aircraft frame (metres).

The hot point belongs to H01.SlidingLight.rim. Its path is base.FLECK_PATH.
SPARK controls the intensity in both the polished bead and its return.
TURN controls the moving sky in the dark glass. All motion uses base.hkey.
Packed masks come from tool paths in laminate_map() and banks in shelf_map().
Only port parts of the existing jet are dressed. No lights or camera edits.
"""
import math
from math import cos, sin, pi, tau, sqrt, exp
import random

import bpy
import numpy as np
from mathutils import Vector as V
import base
import shared

ID = 'GLASS'
PREFIX = ID + '_'
SEED = 376073
PANES = ('SlidingLight', 'AftLight', 'HighLight')
SLIDE, AFT, HIGH = PANES
# Same loft coordinates as the shared glazing, front/top first, clockwise.
STATIONS = {
    SLIDE: ((6.542,.731),(7.132,.748),(7.05,1.126),(6.294,1.141)),
    AFT: ((7.274,.754),(7.54,.776),(7.93,1.095),(7.184,1.124)),
    HIGH: ((5.134,.118),(6.141,.139),(6.276,.616),(5.175,.674)),
}
N_CORNERS = 18
N_RAIL = 76
HERO_HEADS = {SLIDE: (3,4,5,6,7,8,9,10), AFT: (10,11,12,13)}
CLOCKED = {(SLIDE,4):.48, (SLIDE,6):-.135, (SLIDE,9):2.58, (AFT,12):.32}
# Offsets of the holes in the refitted pressure strip. Distances in mm
# measured in the station plane, before projecting onto the paint.
FITTED = {SLIDE:{3:(.4,-.6),4:(-3.5,-1.),5:(2.7,.57),6:(1.5,-.85),
                7:(-2.1,-.73),8:(1.4,.76),9:(-3.8,-.4),10:(2.9,.15),
                11:(2.4,.5),12:(-.53,.1)},
          AFT:{10:(2.8,.57),11:(-1.4,-.74),12:(1.3,-1.2),13:(.27,.59)}}
N_TAPS = 2
N_BEARING = 68
N_GUIDE = 5
# Radiance multiplier for the glint. The last keys carry it past the cut.
SPARK = ((1,0),(514,0),(523,11),(533,66),(546,49),(553,54),
         (561,82),(571,51),(577,49),(586,55),(592,48),(601,58),
         (607,73),(611,68),(615,94),(622,103),(639,31),(657,0),(840,0))
# Position of the dark return in the laminated glass and the small change
# of inclination across the moving lens. One field, broken by the central post.
TURN = ((1,.109,.13,.23),(224,.130,.13,.34),(466,.137,.13,.24),(511,.20,.155,.31),
        (533,.282,.137,.66),(561,.357,.085,.87),(592,.442,.022,1.),
        (615,.494,-.027,1.04),(671,.625,-.11,.71),(840,.703,-.18,.13))

# Physical polishing marks. Each wipe is located by centre in local X and
# surface distance below the upper edge, direction, length and cloth radius.
WIPE_PATHS={
    SLIDE: ((6.671,.206,-.46,.464,.059,.62), (6.848,.314,.23,.306,.037,-.82)),
    HIGH:  ((5.84,.292,.26,.657,.078,.79),), AFT: (),
}
CRESCENTS=((6.509,.225,.36,.119,.097),(6.504,.235,.41,.087,.079))
MAP_DIMENSIONS={SLIDE:(992,832),AFT:(832,832),HIGH:(1104,752)}
SHELF_SIZE=(1856,336)
N_SCARS={SLIDE:22, AFT:11, HIGH:13}
N_MOTES={SLIDE:12, AFT:5, HIGH:6}

# Clamp bearing height and small local wear marks. All dimensions are in metres except the nicks.
CLAMP_D=.000045
DULL=(SLIDE,8)
TRACES=((SLIDE,10,.069,.0015),(SLIDE,5,.054,-.0026),(AFT,11,.081,.0012))
# Station of small marks in the turned lower trim, width, cut depth in mm.
DINGS=((6.509,6.2,.86),(6.916,4.35,.66))
SPLICES=((SLIDE,6.446,.0027),(AFT,7.55,-.0018))

# Radius and sampling of the existing cheek's rolled edge.
EDGE_RADIUS=.00315
N_SECTION=12
N_SPAN=38
ROOT_HEADS=(6.173,6.462,6.753,7.031,7.307,7.562,7.828)
# Reconstructed handling warning. Two faint runs of red in look_nose_strake.
CAUTION='NE PAS MARCHER - DO NOT WALK'
STENCIL_X, STENCIL_PITCH, STENCIL_HEIGHT=6.564,.0312,.0315
STENCIL_SIZE=(2304,160)


# Geometry helpers in the aircraft frame

def port(tag):
    """Resolve the port side geometrically, independent of name suffixes."""
    prefix=base.JET+'.'+tag
    result=[]
    for o in base.jet().children:
        if o.name!=prefix and not (o.name.startswith(prefix+'.') and o.name[len(prefix)+1:].isdigit()):
            continue
        if o.type=='CURVE':
            y=sum(p.co.y for p in o.data.splines[0].points)
        elif o.location.y:
            y=o.location.y
        else:
            y=sum(p.co.y for p in o.data.vertices)
        if y<0: result.append(o)
    return sorted(result,key=lambda ob:ob.name)

def polar(x,t,d=0.):
    w,b,c=shared._hermite(shared._BODY,x)
    return V((x,-(w+d)*sin(t),.5*(b+c)+(.5*(c-b)+d)*cos(t)))

def at(tag,u,v,d=0.):
    a,b,c,e=STATIONS[tag]
    x,t=[(1-v)*((1-u)*a[i]+u*b[i])+v*((1-u)*e[i]+u*c[i]) for i in range(2)]
    if tag==HIGH: return polar(x,t,d)
    z=.196+.020*(x-6.294)
    top=.545+.072*(x-6.294)
    return base.side(x,z+(top-z)*(1-v),-1,d)

def normal_at(x,z):
    dx=base.side(x+.0005,z)-base.side(x-.0005,z)
    dz=base.side(x,z+.0005)-base.side(x,z-.0005)
    return dx.cross(dz).normalized()

def surround(du,dv,r,relieve=False):
    """Same 4 corner tangencies as shared._perimeter. Sample the curved skin
    along each long run too, including the lower run at v=1.047."""
    corners=shared._perimeter(.5,.5,1+2*du,1+2*dv,r,N_CORNERS)
    if relieve:
        # More room on the narrow, highly swept top of the fixed pane.
        w=N_CORNERS+1
        cut=shared._perimeter(.5,.5,1+2*du,1+2*dv,r+.043,N_CORNERS)
        corners[2*w:3*w]=cut[2*w:3*w]
    for i,p in enumerate(corners):
        yield p
        if (i+1)%(N_CORNERS+1)==0:
            q=corners[(i+1)%len(corners)]
            for j in range(1,N_RAIL):
                t=j/N_RAIL
                yield (p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t)

def replace_line(ob,pts,radius,res=2):
    sp=ob.data.splines[0]
    if len(sp.points)>len(pts):
        ob.data.splines.remove(sp)
        sp=ob.data.splines.new('POLY')
    if len(sp.points)<len(pts): sp.points.add(len(pts)-len(sp.points))
    sp.points.foreach_set('co',np.array([(*p,1.) for p in pts],dtype='f').ravel())
    sp.use_cyclic_u=True
    ob.data.bevel_depth=radius
    ob.data.bevel_resolution=res
    ob.data.update_tag()

def piece(col,label,verts,faces,mats,indices=None,smooth=True):
    m=bpy.data.meshes.new(PREFIX+label)
    m.from_pydata(verts,[],faces)
    m.update()
    for mat in mats: m.materials.append(mat)
    if indices is not None: m.polygons.foreach_set('material_index',np.array(indices,dtype='i'))
    if smooth: m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),dtype=bool))
    o=bpy.data.objects.new(m.name,m)
    col.objects.link(o)
    o.parent=base.jet()
    return o

def simple(key,name,color=None,rough=None,metal=None):
    mat=shared.finish(key,PREFIX+name)
    p=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    if color:
        mat.diffuse_color=shared._linear(color)
        p.inputs['Base Color'].default_value=mat.diffuse_color
    if rough is not None:
        for k in list(p.inputs['Roughness'].links):
            mat.node_tree.links.remove(k)
        p.inputs['Roughness'].default_value=rough
    if metal is not None: p.inputs['Metallic'].default_value=metal
    return mat


# Directional reflection and laminated glass

class Optic(shared._Graph):
    """Small helpers for standard Cycles shaders and keyable parameters."""
    def __init__(self,label):
        super().__init__(PREFIX+'EMIT_'+label)
        self.mat.cycles.emission_sampling='NONE'
        self.co=self.node('TexCoord',0).outputs['Object']
        self.x,self.y,self.z=self.bind(self.node('SeparateXYZ',1),[(0,self.co)]).node.outputs
    def key(self,name,keys,col=1,style='BEZIER'):
        socket=self.value(name,keys[0][1],col)
        action=base.hkey(socket,'default_value',keys,style)
        action.name=self.mat.name+'_H'
        return socket
    def noise(self,p,k,col,detail=3.):
        return self.bind(self.node('TexNoise',col),[('Vector',p),('Scale',k),
                           ('Detail',detail),('Roughness',.57)])
    def add(self,a,b,col): return self.math('ADD',a,b,col)
    def sub(self,a,b,col): return self.math('SUBTRACT',a,b,col)
    def mul(self,a,b,col): return self.math('MULTIPLY',a,b,col)
    def mad(self,a,b,c,col):
        n=self.node('Math',col)
        n.operation='MULTIPLY_ADD'
        return self.bind(n,[(0,a),(1,b),(2,c)])
    def spot(self,p,sizes,col):
        q=self.vec('MULTIPLY',p,tuple(1./s for s in sizes),col)
        r=self.vec('DOT_PRODUCT',q,q,col+1)
        return self.math('POWER',.36787944117,r,col+2)
    def surface(self,colour,rough,metal,coat,col,emission=None,energy=None):
        c=shared._linear(colour)
        self.mat.diffuse_color=c
        vals=[('Base Color',c),('Metallic',metal),('Roughness',rough),
              ('Coat Weight',coat),('Coat Roughness',.085)]
        if emission is not None:
            cam=self.node('LightPath',col-2).outputs['Is Camera Ray']
            vals+=[('Emission Color',emission),('Emission Strength',self.mul(cam,energy,col-1))]
        self.to_surface(self.bind(self.node('BsdfPrincipled',col),vals),col+1)
        return self.mat

def reflection_coordinates(g):
    x=g.key('Station',base.FLECK_PATH)
    strength=g.key('White return',SPARK,8)
    # Include the tangent correction so the long tail rides the rim.
    slope=(base.sill(7.).z-base.sill(6.5).z)/.5
    dz=g.sub(g.z,g.mad(g.x,slope,base.FLECK.z-slope*base.FLECK.x,2),3)
    dx=g.sub(g.x,x,2)
    return g.bind(g.node('CombineXYZ',4),[(0,dx),(2,dz)]),strength

def rebate_finish():
    # Low wing of the same reflection on the return of the channel.
    # This is just the 3 mm aluminium land next to the polished extrusion.
    g=Optic('Rebate')
    p,strength=reflection_coordinates(g)
    grain=g.noise(g.vec('MULTIPLY',g.co,(.46,.8,2.6),2),191.,3)
    area=g.spot(p,(.029,1.,.008),5)
    graze=g.spot(p,(.073,1.,.012),5)
    bounce=g.mad(area,.017,g.mul(graze,.00154,8),9)
    level=g.mul(g.mul(bounce,g.mad(grain,1.58,.18,5),10),strength,11)
    gloss=g.mad(grain,.21,.154,4)
    return g.surface('#6E706F',gloss,.61,.06,13,(1.,.653,.389,1.),level)

def sill_bearing(col):
    """The narrow enamelled land just below the round bead picks up a little
    of its light. Follow the skin, falling to zero before the counterbores.
    Leave the underlying paint and its light linking intact."""
    g=Optic('Bearing')
    p,strength=reflection_coordinates(g)
    # The reflection on the paint is aft of the highlight on the alloy.
    # The two surfaces are separated by 12 mm at a grazing incidence.
    offset=g.vec('SUBTRACT',p,(.018,0.,-.0049),5)
    near=g.spot(offset,(.018,1.,.0048),6)
    far=g.spot(offset,(.055,1.,.0064),6)
    level=g.mad(near,.014,g.mul(far,.0013,9),10)
    dz=g.bind(g.node('SeparateXYZ',5),[(0,p)]).node.outputs[2]
    fall=g.ramp(g.mad(dz,38.,.5,5),[(0.,(0.,)*3),(.074,(0.,)*3),
                      (.218,(1.,)*3),(.57,(1.,)*3),(.8,(0.,)*3)],6,'Land')
    factor=g.mul(g.mul(level,fall,11),strength,12)
    light=g.bind(g.node('Emission',13),[(0,(1.,.716,.469,1.)),(1,factor)])
    clear=g.node('BsdfTransparent',13).outputs[0]
    g.to_surface(g.bind(g.node('AddShader',14),[(0,clear),(1,light)]),15)
    v=[]; f=[]
    for j in range(N_BEARING+1):
        x=6.5+j*.68/N_BEARING
        for i in range(5):
            v.append(base.side(x,base.sill(x).z-.012+.0053*i,d=.00013))
            if i and j:
                k=5*j+i
                f.append((k-6,k-1,k,k-5))
    o=piece(col,'SillBearing',v,f,[g.mat])
    base._camera_only(o)

def sill_finish():
    """Constrain both the needle and the long, low wing to the 8 mm metal.
    Coordinates belong to the existing POLY path, local to the aircraft."""
    g=Optic('Sill')
    p,strength=reflection_coordinates(g)
    centre=g.spot(p,(.00383,1,.00127),5)
    # A smaller, hot kernel supplies enough headroom for the lens response.
    centre=g.mad(g.spot(p,(.00216,1,.00097),5),5.48,centre,8)
    feather=g.spot(p,(.0116,1,.00253),5)
    # The tool ran aft along this extrusion. Light on the less polished
    # flank lags the peak and breaks up in the wheel marks and the two cuts.
    smear=g.vec('SUBTRACT',p,(.022,0.,-.0008),5)
    tail=g.spot(smear,(.062,1,.00095),6)
    shoulder=g.spot(p,(.042,1,.00355),5)
    grain=g.noise(g.vec('MULTIPLY',g.co,(.29,.8,2.65),2),234.,3)
    cut=g.noise(g.co,29.,2,2.6)
    burnish=g.math('POWER',g.mad(grain,2.07,-.019,4),3.1,5)
    burnish=g.mul(burnish,g.mad(cut,1.73,.145,3),6)
    gloss=g.mad(grain,.265,.067,4)
    skirts=g.mad(feather,.076,g.mad(shoulder,.0068,g.mul(tail,.0163,8),9),10)
    lobe=g.mad(skirts,burnish,centre,11)
    power=g.mul(lobe,strength,12)
    # Opposite the warm flash a thin, colder roll of reflected sky moves
    # across the upper flank of the bead. It drops away on the radiused ends.
    roll=g.key('Cold flank',((1,.002),(510,.0029),(533,.00251),(561,.00228),
                (592,.00176),(615,.00133),(659,.00127),(840,.0012)),3)
    sky=g.key('Ice on metal',((1,.001),(281,.001),(507,.011),(533,.025),
               (561,.040),(591,.030),(615,.048),(664,.033),(840,.011)),4)
    dz=g.bind(g.node('SeparateXYZ',5),[(0,p)]).node.outputs[2]
    groove=g.mad(cut,.00116,g.sub(roll,.00058,4),5)
    d=g.mul(g.sub(dz,groove,6),1090.,7)
    edge=g.math('POWER',.36787944117,g.mul(d,d,8),9)
    line=g.mul(sky,g.mul(edge,burnish,10),11)
    glint=g.vec('SCALE',(1.,.873,.739),power,13)
    cold=g.vec('SCALE',(.43,.718,1.),line,13)
    return g.surface('#C9C5BD',gloss,.88,.12,16,g.vec('ADD',glint,cold,14),1.)

def aft_finish():
    """A dim reflection follows the end of the glazing horizon over the
    swept alloy edge. Its cool sky side is broader than its copper foot."""
    g=Optic('AftReturn')
    center=g.key('Sight elevation',[(k,z) for k,z,_,_ in TURN],1)
    slope=g.key('Rake',[(k,m) for k,_,m,_ in TURN],1)
    gain=g.key('Bank',[(k,w) for k,_,_,w in TURN],4)
    a=g.sub(g.x,7.5,2)
    h=g.mad(a,g.add(slope,.091,2),center,3)
    h=g.mad(g.mul(a,a,3),.21,h,4)
    z=g.add(g.sub(g.z,h,5),.0711,6)
    grain=g.noise(g.co,67.,2,2.7)
    weight=g.ramp(a,[(.035,(0.,)*3),(.17,(1.,)*3)],4,'Swept edge')
    sheen=g.mul(weight,g.mad(grain,1.77,.11,3),5)
    band=g.ramp(g.mad(z,6.,.5,7),[(0.,(0.,0.,0.)),(.39,(.022,.011,.006)),
                (.483,(.146,.095,.050)),(.503,(.126,.119,.085)),
                (.57,(.019,.039,.055)),(.82,(.004,.01,.018)),(1.,(0.,0.,0.))],8,'Along the horizon')
    return g.surface('#A0B2C2',g.mad(grain,.202,.189,4),.84,.04,10,band,g.mul(gain,sheen,6))

def square_field(rng,u,v,nx,ny):
    """Small varying field for the size of an actual contact or deposit."""
    x=u*nx; y=v*ny
    i=x.astype('i');j=y.astype('i')
    a=x-i;b=y-j
    a=a*a*(3.-2.*a);b=b*b*(3.-2.*b)
    p=rng.uniform(-1.,1.,(ny+2,nx+2)).astype('f')
    return (1-b)*((1-a)*p[j,i]+a*p[j,i+1])+b*((1-a)*p[j+1,i]+a*p[j+1,i+1])

def abrasion(x,y,cx,cy,angle,length,radius):
    """Return distance along/across a polishing stroke curving on the sheet."""
    dx=x-cx; dy=y-cy
    a=dx*cos(angle)+dy*sin(angle)
    b=dy*cos(angle)-dx*sin(angle)
    return np.exp(-(np.abs(a)*2./length)**6), b-a*a/(2.*radius)

def interlayer_map(tag,u,v,r,span,deep,broad,mid,fine):
    """Looking through the rolled border of a thick laminated sheet.
    Pack the heat-film contacts, edge scatter in the cement, and vignetting
    by the inner frame. Keep it on the existing opaque triplex surface."""
    aft=tag==AFT
    clip=lambda z:np.clip(z,0.,1.)
    a=r+u*(1.-2*r)
    side=span*(.81 if aft else .94)
    # The edges referred to here are those of the rear ply. Project their
    # different apparent widths at the grazing angle seen from the nose.
    x=np.minimum(a,1.-a)*side
    y=np.minimum(v,1.-v)*deep
    rx=.060*side
    ry=.098*deep
    dx=clip(1.-x/rx)
    dy=clip(1.-y/ry)
    curved=1.-np.sqrt(dx*dx+dy*dy)
    d=np.where((x<rx)&(y<ry),curved*(rx+.42*(ry-rx)),np.minimum(x,y))
    corner=clip((.085-x)*15.)*clip((.079-y)*21.)
    # Contact foil between the glass plies. One edge turns round the
    # corner, the other terminates short of the jamb. The foil is silvered
    # at the crimp. Only a little light reaches its oxidised under-surface.
    lo=clip((v-.65)*9.)*clip((a-.095)*32.)*clip((.94-a)*55.)
    hi=clip((.35-v)*9.)*clip((a-.151)*47.)*clip((.97-a)*51.)
    if aft:
        lo*=.65
        hi*=.81
    film=d+.00069*broad+.00024*mid+.00012*fine
    contact=.0196 if aft else .0208
    foil=clip((film-.0119)*1100.)*clip((contact-film)*1200.)
    rolled=np.exp(-((film-contact)/.00084)**2)
    clips=sum(clip((x0+.014-np.abs(a-z))*240.) for x0,z in ((.003,.181),(.002,.882)))
    terminals=clips*clip((.025-film)*890.)*clip((film-.014)*920.)
    tab=(lo+.47*hi)*(.42*foil+.46*rolled+.34*terminals)
    copper=tab*(.88+.16*broad+.12*mid+.10*fine)
    # A small thickness of blue-green glass is visible beyond the dark
    # print. Telegraph the chamfer where the two reflected skies split.
    pad=.0234+.0056*a+.0039*v+.003*corner
    if aft: pad+=.0041*(1-a)
    rim=film-pad
    bead=np.exp(-((rim+.0012)/.00104)**2)
    bevel=np.exp(-((rim+.0042)/.0046)**2)
    bloom=np.exp(-((rim-.0013)/.0088)**2)*clip(.37+.46*broad+.19*mid+.21*fine)
    tint=(bead*.48+bevel*.38+bloom*.23)*clip(.62+.49*broad+.15*mid+.18*fine)
    tint+=.44*terminals*(lo+hi)
    # Behind the glass, local occlusion is widest at the rear jamb and
    # under the upper edge. No gap or transmission through the airframe.
    reveal=clip((.060-(1.-a)*side+.009*v)*28.)
    seat=clip((.053-v*deep-.015*a)*30.)
    shade=1.-.43*reveal-.25*seat-.32*bevel-.32*tab
    # At this angle the rear edge is seen through the thickness of the
    # triplex. A refracted image of the back of the retaining strip is
    # visible a little way in, especially in the more steeply raked panel.
    post=(1.-a)*side-.0421-.0091*v+.00081*broad
    ends=clip(v*16.-.55)*clip((1.-v)*8.-.25)
    rolled=np.exp(-((post+.0016)/.0021)**2)*(.53+.21*mid)
    jamb=clip((post+.018)*225.)*clip((.0008-post)*327.)
    half=clip((v-.06)*4.2)*clip((.80-v)*2.3)
    if aft:
        tint+=ends*(.32*jamb+.77*rolled)*(.84+.17*broad)
        copper+=ends*(.175*jamb+.27*rolled)*half
        shade*=1.-.45*ends*clip((.008-post)*196.)
    else:
        tint+=ends*(.13*jamb+.4*rolled)*(.89-.43*half)
        shade*=1.-.21*ends*clip((.005-post)*208.)
    return pack_fields(tag+'_Interlayer',copper,tint,shade)

def laminate_map(tag):
    """Three scalar masks, baked here from tool paths, never external pixels.
    R is local roughness, G abraded scatter, B the shadow at the bonded edge.
    Their coordinates on the shared 18 x 24 triplex follow the original loft."""
    seed=SEED+PANES.index(tag)
    w,h=MAP_DIMENSIONS[tag]
    rng=np.random.default_rng(seed)
    u=(np.arange(w,dtype='f')[None,:]+.5)/w
    v=(np.arange(h,dtype='f')[:,None]+.5)/h
    front,back,tail,nose=STATIONS[tag]
    span=(back[0]-front[0])*(1.-v)+(tail[0]-nose[0])*v
    r=.06*(1-np.sqrt(1-np.clip((np.abs(v-.5)-.4)*10.,0.,1.)**2))
    x=front[0]*(1.-v)+nose[0]*v+(r+u*(1.-2*r))*span
    deep=.55 if tag==HIGH else (.349+.052*(x-6.294))*1.194
    y=deep*v
    # On a slope the physical distance across the gasket is smaller.
    d=np.minimum(np.minimum(u,1.-u)*span*(.81 if tag==AFT else .94),
                 np.minimum(v,1.-v)*deep)
    broad=square_field(rng,u,v,8,6)
    mid=square_field(rng,u,v,31,24)
    fine=square_field(rng,u,v,142,116)
    flecks=rng.standard_normal((h,w),dtype='f')
    # Dirt kept out of the slipstream at the lip, thin bands left by cleaning.
    edge=np.exp(-np.maximum(0,d-.008)*79.)
    micro=.48+.052*broad+.034*mid+.023*fine+.025*flecks+.25*edge
    scatter=.033+.016*broad+.027*fine+.016*mid+.013*flecks
    scatter+=edge*(.24+.16*broad+.12*fine+.097*flecks)
    for cx,cy,angle,length,width,radius in WIPE_PATHS[tag]:
        along,k=abrasion(x,y,cx,cy,angle,length,radius)
        k=k+.0011*mid+.0004*fine
        fade=along*np.exp(-(k/width)**4)
        # Narrow, correlated striations from a single pass of cloth.
        fibres=np.interp(k,np.linspace(-width,width,92),rng.uniform(-1,1,92))
        dark=fade*(.166+.047*mid+.04*flecks-.086*fibres)
        micro-=dark
        scatter+=fade*(.061+.112*fibres+.043*mid)
        ridge=along*np.exp(-((k-width*.91)/.0031)**2)*(.4+.34*mid+.23*broad)
        micro+=ridge*.19
        scatter+=ridge*.32
        # A wider cloudy drag where a folded cloth changed direction.
        patch=np.exp(-((k+.91*width)/.012)**2)*along
        scatter+=patch*(.057+.046*fine+.062*mid+.06*fibres)
        micro+=patch*.092
    if tag==SLIDE:
        for crescent in CRESCENTS:
            along,k=abrasion(x,y,*crescent)
            k=k+.00061*mid+.00032*fine
            cres=along*np.exp(-(k/.00136)**2)
            cres*=np.clip(.72+.48*mid+.55*fine,0.,1.)
            halo=along*np.exp(-((k-.0036)/.0046)**2)
            micro-=.22*cres
            scatter+=.209*cres+(.060+.023*mid+.043*fine)*halo
    # A small number of hairlines, broken near the ends.
    for _ in range(N_SCARS[tag]):
        cx=rng.uniform(front[0],back[0])
        cy=rng.uniform(.027,.41)
        i=int((cx-front[0])*w/(back[0]-front[0]))
        j=int(cy/(.55 if tag==HIGH else .45)*h)
        i,j=max(0,min(w-1,i)),max(0,min(h-1,j))
        area=np.s_[max(j-94,0):j+95,max(i-134,0):i+135]
        ax=x[j,i]; ay=y[j,i] if y.shape[1]>1 else y[j,0]
        yy=y[area] if y.shape[1]>1 else y[area[0],:]
        direction=rng.uniform(-.28,.16) if rng.random()<.73 else rng.uniform(-.83,.84)
        along,k=abrasion(x[area],yy,ax,ay,direction,rng.uniform(.021,.128),rng.uniform(.21,.78))
        line=np.exp(-(k/rng.uniform(.00028,.00067))**2)*along
        scatter[area]+=line*rng.uniform(.17,.71)*np.clip(.72+.37*mid[area]+.41*fine[area],0.,1.)
    # A few larger particles trapped in the residue. Give the broadest
    # ones a short drag tail in the direction of flow, not a field of dots.
    for i in range(N_MOTES[tag]):
        col=rng.uniform(.061,.938)
        row=rng.uniform(.092,.933)
        if i%3==1: row=rng.uniform(.763,.941)
        if i%4==2: col=rng.uniform(.078,.273)
        s,t=int(w*col),int(h*row)
        a=np.s_[t-14:t+14,s-22:s+39]
        xx=x[a]-x[t,s]
        yy=(y[a] if y.shape[1]>1 else y[a[0],:])-y[t,min(y.shape[1]-1,s)]
        yy=yy+xx*rng.uniform(-.32,.28)
        size=rng.uniform(.00087,.00205)
        spot=np.exp(-((xx/1.39)**2+yy*yy)/(size*size))
        tail=np.exp(-((xx-.004)/.0056)**2-(yy/(1.4*size))**2)
        scatter[a]+=spot*rng.uniform(.36,.84)+tail*(.078+.089*mid[a])
        micro[a]+=spot*.36+tail*.086
    # Sparse dust glitters only as the distant rim crosses it.
    speck=np.clip((flecks-2.99)*1.71,0.,1.)*(.32+.51*edge)
    scatter+=speck+.37*np.roll(speck,1,axis=1)
    depth=.24+.75*(1.-np.exp(-np.maximum(0,d-.008)*54.))
    depth*=1.+.035*broad+.012*mid+.009*fine
    # The laminated edge returns a subdued hairline inside the bond.
    trace=np.exp(-((d-.0178+.00045*broad)/.00108)**2)
    scatter+=trace*(.49+.15*broad+.08*mid)
    layers=None if tag==HIGH else interlayer_map(tag,u,v,r,span,deep,broad,mid,fine)
    return pack_fields(tag+'_Polish',micro,scatter,depth),layers

def pack_fields(label,red,green,blue):
    h,w=red.shape
    rgb=np.empty((h,w,4),dtype='f')
    for i,field in enumerate((red,green,blue,1.)):
        rgb[:,:,i]=np.clip(field,0.,1.)
    im=bpy.data.images.new(PREFIX+label,width=w,height=h,alpha=False,float_buffer=False,is_data=True)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(rgb.ravel())
    im.update()
    im.pack()
    return im

def roughness(g,tag,center):
    tex=g.node('TexImage',1,'Cloth, scuffs and bond')
    attr=g.node('Attribute',0,'Sheet coordinates')
    attr.attribute_name=PREFIX+'sheet'
    tex.image,film=laminate_map(tag)
    tex.interpolation='Linear'
    tex.extension='EXTEND'
    texcol=g.bind(tex,[('Vector',attr.outputs['Vector'])])
    split=g.node('SeparateColor',2,'Surface masks')
    g.bind(split,[(0,texcol)])
    smears,pits,shadow=split.outputs[:3]
    rough=g.mad(smears,.206,.022,3)
    if film:
        inner=g.node('TexImage',4,'Behind the outer sheet')
        inner.image=film
        inner.extension='EXTEND'
        # Very slight parallax of the inner ply behind the fixed wipes.
        parallax=g.vec('SCALE',(-.023 if tag==AFT else -.017,.010,0.),
                         g.sub(center,.39,1),2)
        uv=g.vec('ADD',attr.outputs['Vector'],parallax,3)
        sample=g.bind(inner,[('Vector',uv)])
        film=g.bind(g.node('SeparateColor',5),[(0,sample)]).node.outputs[:3]
    return rough,smears,pits,shadow,film

def shelf_map():
    """Optical depth of two banks seen in the side lights. Compute a single
    continuous angular field so each window reflects a different sector.
    R is visibility, G the lit tops, B a nearer drift of blue-grey ice."""
    rng=np.random.default_rng(SEED+109)
    w,h=SHELF_SIZE
    x=(np.arange(w,dtype='f')[None,:]+.5)/w
    z=(np.arange(h,dtype='f')[:,None]+.5)/h
    clip=lambda a:np.clip(a,0.,1.)
    def field(nx,ny,u=x,v=z):
        return square_field(rng,u,v,nx,ny)
    def soften(a,sharp=False):
        # Blur the distant edges by about two pixels in the sharpest pane.
        kernel=((-1,8),(0,16),(1,8)) if sharp else (
            (-3,1),(-2,3),(-1,7),(0,10),(1,7),(2,3),(3,1))
        for axis in (0,1):
            a=sum(np.roll(a,i,axis)*wgt for i,wgt in kernel)/32.
        return a
    roll=field(9,4)
    fold=field(31,13)
    v=clip(z+.032*roll+.011*fold)
    bank=(.51*field(14,9,x,v)+.31*field(26,17,x,v)+.19*field(73,42,x,v)
          +.115*field(144,92,x,v)+.065*field(416,169,x,v))
    # Looking across a few isolated crests in a longer flat bank. Occlusion
    # is strongest at their feet. A little copper catches the upper curls.
    def dome(c,r):
        return np.sqrt(clip(1.-((x-c)/r)**2))
    crests=np.maximum.reduce([dome(c,r)*t for c,r,t in (
        (.178,.022,.054),(.206,.017,.028),(.279,.041,.026),
        (.336,.041,.084),(.355,.019,.111),(.369,.017,.132),(.379,.008,.109),
        (.404,.025,.036),(.51,.049,.091),(.648,.022,.076),
        (.716,.034,.069),(.821,.016,.064),(.844,.031,.096))])
    fray=.54*field(109,47,x,v)+.31*field(218,78,x,v)+.18*field(487,183,x,v)
    e=z-.416-.065*roll-.095*bank-.033*fold-crests-(.019+.39*crests)*fray
    clouds=clip(.5-39.*e)*clip((z-.065)*5.)
    shadow=1.-clouds*(.72+.11*bank)
    lip=np.exp(-((e+.014)/.014)**2)*clip(.34+.84*bank+.26*fold+.19*roll+.46*fray)
    lip+=.29*clip(.59+.58*fold+bank+fray)*np.exp(-((e+.05+.023*fold)/.036)**2)
    # A thinner sheet seen at a different range. The texture is sampled
    # a second time with a slightly faster angular displacement.
    curl=clip(z+.041*roll+.012*fold+.018*bank)
    trails=.37*field(18,12,x,curl)+.33*field(42,35,x,curl)+.22*field(79,68,x,curl)
    trails+=.18*field(116,116,x,curl)+.102*field(271,198,x,curl)
    ice=clip((trails-.034)*2.12)*clip((.48-z)*5.)*clip(z*8.)
    return pack_fields('ReflectedCloud',soften(shadow,True),soften(lip,True),soften(ice))

def cloud_return(g,rgb,angle,wx,center,shelf):
    """Let the near haze slide a little across the more distant bank."""
    def sample(x,h,name):
        vec=g.bind(g.node('CombineXYZ',10),[(0,x),(1,h)])
        tex=g.node('TexImage',11,name)
        tex.image=shelf
        tex.extension='EXTEND'
        return g.bind(g.node('SeparateColor',12),[(0,g.bind(tex,[(0,vec)]))]).node.outputs
    x=g.mad(wx,.49,.439,6)
    visible,top,_=sample(x,g.mad(angle,2.5,-.75,9),'Far shelf')
    # Perspective spreads the nearer broken sheet over more of the pane.
    _,_,ice=sample(g.mad(center,-.261,x,7),g.mad(angle,1.17,-.108,9),'Sheared veil')
    shaded=g.vec('SCALE',rgb,visible,13)
    copper=g.vec('SCALE',(.082,.045,.026),top,13)
    grey=g.vec('SCALE',(.023,.024,.029),ice,13)
    return g.vec('ADD',shaded,g.vec('ADD',copper,grey,14),15),visible

def curved_glass(tag,shelf):
    """Dark backed triplex with two weak copies of the sky in the laminate.
    Actual glossy reflection sits over the keyed internal image. Rake and
    focus separate across the centre post, then ease as the lens travels."""
    g=Optic(tag)
    high=tag==HIGH
    aft=tag==AFT
    center=g.key('Sight elevation',[(k,z) for k,z,_,_ in TURN],1)
    slope=g.key('Rake',[(k,m) for k,_,m,_ in TURN],1)
    gain=g.key('Return',[(k,w if k>466 or not high else .164)
                         for k,_,_,w in TURN],6)
    rough,smears,pits,edge,film=roughness(g,tag,center)
    ripple=g.noise(g.co,5.6,2)
    figure=g.noise(g.co,17.8,2,4.)
    if high:
        # Steeper rake and a warmer interlayer in the shield. The bronze
        # reflected band turns across the cold lower half of the pane.
        a=g.sub(g.x,5.92,3)
        u=g.mad(g.y,1.54,1.024,3)
        u=g.mad(a,-.4,u,4)
        u=g.mad(g.mul(a,a,4),.46,u,5)
        u=g.mad(center,.42,u,6)
        u=g.mad(ripple,.049,u,7)
        u=g.mad(g.sub(1.,edge,6),.074,u,8)
        rgb=g.ramp(u,[(0.,(.004,.005,.012)),(.23,(.006,.010,.022)),
           (.413,(.011,.025,.043)),(.57,(.028,.049,.065)),
           (.644,(.046,.064,.071)),(.664,(.066,.073,.064)),(.678,(.089,.079,.056)),
           (.695,(.077,.064,.044)),(.741,(.048,.046,.043)),(.79,(.039,.042,.049)),
           (.871,(.044,.046,.06)),(1.,(.019,.022,.042))],9,'Heated layer')
        # The shield sees a much more oblique, softer sliver of cloud
        # than the two side lights. Keep it in the amber part of the pane.
        sky=g.mad(u,-2.52,2.219,9)
        sweep=g.mad(g.z,.58,g.mul(center,-.24,5),6)
        vec=g.bind(g.node('CombineXYZ',10),[(0,sweep),(1,sky)])
        bank=g.node('TexImage',11,'Shield reflection')
        bank.image=shelf
        bank.extension='EXTEND'
        visible,lit,ice=g.bind(g.node('SeparateColor',12),[(0,g.bind(bank,[(0,vec)]))]).node.outputs
        rgb=g.vec('SCALE',rgb,g.mad(visible,.32,.68,13),14)
        rgb=g.vec('ADD',rgb,g.vec('SCALE',(.028,.019,.011),lit,13),15)
        rgb=g.vec('ADD',rgb,g.vec('SCALE',(.015,.015,.018),ice,13),16)
    else:
        a=g.sub(g.x,7.5 if aft else 6.8,2)
        rake=g.add(slope,.091 if aft else .007,2)
        h=g.mad(a,rake,center,3)
        h=g.mad(g.mul(a,a,3),.21 if aft else .095,h,4)
        h=g.mad(ripple,.0061,h,5)
        h=g.mad(figure,.0023,h,6)
        h=g.mad(edge,.021,h,6)
        v=g.sub(g.z,h,7)
        u=g.mad(v,3.79 if aft else 4.16,.861 if aft else .538,8)
        rgb=g.ramp(u,[(0.,(.006,.009,.012)),(.17,(.008,.011,.016)),
          (.33,(.012,.015,.019)),(.408,(.021,.019,.021)),(.444,(.033,.020,.015)),
          (.474,(.084,.042,.017)),(.49,(.146,.10,.054)),(.498,(.226,.227,.161)),
          (.504,(.153,.194,.175)),(.52,(.049,.113,.125)),(.535,(.027,.079,.12)),
          (.573,(.016,.042,.096)),(.63,(.011,.024,.066)),(.82,(.006,.015,.041)),
          (1.,(.004,.009,.03))],9,'Windward sky')
        wx=g.mad(center,-.57,a,4)
        if aft: wx=g.mad(wx,1.21,.682,5)
        rgb,visible=cloud_return(g,rgb,u,wx,center,shelf)
        # Dim, displaced reflected slit. Vary the slope a little, like a
        # wedged laminate. The reflection fades near the foot of the post.
        sep=g.mad(a,.042,.454 if aft else .445,6)
        sep=g.mad(slope,-.090,sep,7)
        s=g.mul(g.sub(u,sep,9),61.,10)
        ghost=g.math('POWER',.3678794,g.mul(s,s,11),12)
        ghost=g.mul(ghost,g.mad(visible,.58,.42,13),14)
        rgb=g.vec('ADD',rgb,g.vec('SCALE',(.022,.023,.019),ghost,15),16)
        sample=g.bind(g.node('CombineXYZ',9),[(0,g.mul(wx,4.9,6)),(1,g.mul(u,2.16,9)),(2,center)])
        cover=g.noise(sample,1.39,10,3.7)
        scatter=g.ramp(cover,[(.17,(.38,.40,.41)),(.39,(.72,.69,.662)),
                     (.515,(1.05,1.0,.947)),(.622,(1.14,1.18,1.213)),(.85,(1.31,1.38,1.42))],11,
                     'Breaks in the high veil')
        rgb=g.vec('MULTIPLY',rgb,scatter,17)
    weight=g.mad(figure,.43,.79,4)
    weight=g.mul(weight,edge,5)
    weight=g.mul(weight,g.mad(smears,-.56,1.27,4),6)
    light=g.mul(weight,gain,7)
    if aft: light=g.mul(light,.382,8)
    if not high and not aft: light=g.mul(light,.79,8)
    # Small scattering component from the rim in the polish. Highest in
    # the grazing return, almost invisible on the dark lower glass.
    warm=(.071,.056,.034) if high else (.095,.102,.103) if aft else (.051,.061,.066)
    diffuse=g.vec('SCALE',warm,pits,8)
    # Grazing scatter follows the bright band. Hide the faint cloth
    # tracks where there is no incident light to give them contrast.
    diffuse=g.vec('MULTIPLY',diffuse,g.vec('ADD',(.726,.726,.726),g.vec('SCALE',rgb,13.,16),17),18)
    rgb=g.vec('ADD',rgb,diffuse,19)
    if film:
        conductor,scatter,shade=film
        solder=g.vec('SCALE',(.126,.082,.043) if aft else (.095,.060,.036),conductor,6)
        bevel=g.vec('SCALE',(.062,.107,.132) if aft else (.036,.076,.081),scatter,6)
        glint=g.vec('ADD',solder,bevel,6)
        tint=g.vec('MULTIPLY',glint,g.vec('ADD',(.79,.79,.79),g.vec('SCALE',rgb,9.,20),21),22)
        rgb=g.vec('ADD',g.vec('SCALE',rgb,shade,20),tint,23)
    if tag==SLIDE:
        # Only scattered light makes it back through the lower glass edge.
        # A warm spot grazes the recessed contact and the fixed wiping haze
        # as the white point passes two centimetres below the gasket.
        p,energy=reflection_coordinates(g)
        q=g.vec('SUBTRACT',p,(.014,0.,.020),5)
        halo=g.spot(q,(.052,1.,.032),6)
        edge_light=g.mad(conductor,.00133,g.mad(pits,.00102,.00032,8),9)
        pickup=g.mul(energy,g.mul(halo,edge_light,10),11)
        rgb=g.vec('ADD',rgb,g.vec('SCALE',(1.,.676,.408),pickup,12),24)
    return g.surface('#15202A' if not high else '#2B2723',rough,.34,.53,27,rgb,light)

def reveal(pane):
    m=pane.data
    uv=np.array([(i%19/18,i//19/24,0) for i in range(len(m.vertices))],dtype='f')
    attr=m.attributes.new(PREFIX+'sheet','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',uv.ravel())


# Retainers, weather strips and alloy

def seat(tag):
    """Resample port hardware on the existing curved loft. Reduce the
    gasket projection, leaving the original rounded aperture and alloy."""
    rim=[at(tag,u,v,.0084) for u,v in surround(.035,.047,.115)]
    seal=[at(tag,u,v,.0038) for u,v in surround(0.,0.,.078)]
    return rim,seal

def weather_strip(label,inner=False):
    """Dressed rubber darkens when compressed. A few exposed patches
    chalked in the sun and took polish from the sliding light."""
    g=shared._Graph(PREFIX+label)
    co=g.node('TexCoord',0).outputs['Object']
    grain=g.bind(g.node('TexNoise',1),[(0,co),('Scale',149.),('Detail',3.5)])
    if inner:
        pressure=g.bind(g.node('TexNoise',1),[(0,co),('Scale',22.),('Detail',2.)])
        lo,hi='#231F1C','#585348'
    else:
        patch=g.node('Attribute',1,'Compressed strip')
        patch.attribute_name=PREFIX+'contact'
        pressure=patch.outputs['Fac']
        lo,hi='#34332F','#7D796D'
    tint=g.math('ADD',g.math('MULTIPLY',grain,.45,2),g.math('MULTIPLY',pressure,.55,2),3)
    mask=g.ramp(tint,[(.345,(0.,)*3),(.70,(1.,)*3)],4,'Dry edge')
    g.mat.diffuse_color=shared._linear(lo)
    colour=g.bind(g.node('MixRGB',5),[(0,mask),(1,shared._linear(lo)),(2,shared._linear(hi))])
    gloss=g.math('ADD',.39,g.math('MULTIPLY',mask,.32,5),6)
    g.to_surface(g.bind(g.node('BsdfPrincipled',7),[('Base Color',colour),('Roughness',gloss),
                 ('Coat Weight',.064),('Coat Roughness',.27)]),8)
    return g.mat

def channel(col,tag,finish):
    # Weather seal base with a small lip turned up against the glass.
    # Entries are expansion in shared u,v, corner radius, height and finish.
    profile=[(.043,.059,.125,.0001,0),(.04,.055,.121,.0049,0),
             (.037,.051,.119,.0069,1),(.031,.042,.110,.0069,1),
             (.026,.035,.104,.0082,3 if tag==SLIDE else 2),(.021,.028,.098,.0083,3 if tag==SLIDE else 2),
             (.019,.025,.097,.0072,1),(.014,.018,.091,.0071,1),
             (.009,.012,.086,.0094,1),(-.006,-.009,.071,.0094,1),
             (-.011,-.016,.066,.00965,1),(-.012,-.018,.065,.0101,2),
             (-.014,-.021,.064,.0096,2),(-.015,-.023,.063,.0091,0),
             (-.016,-.024,.062,.0064,1)]
    return strip(col,tag,"_channel",finish,profile)

def strip(col,tag,suffix,finish,profile):
    verts=[]; faces=[]; idx=[]
    # Tool pressure varies along each long run. Keep the machined outside
    # datum and the centre of the round bead independent of the putty line.
    count=4*(N_RAIL+N_CORNERS)
    rng=np.random.default_rng(SEED+191*PANES.index(tag))
    steps=np.arange(count)
    def relief(n):
        return np.interp(steps,np.linspace(0,count,n,endpoint=False),
                         rng.uniform(-1,1,n),period=count)
    press=.76*relief(43)+.35*relief(112)+.23*relief(262)
    rub=relief(29)+.32*relief(81)
    clamp=suffix=='_clamp'
    relieve=tag==AFT and clamp
    for i,(du,dv,r,h,ix,*_) in enumerate(profile):
        if clamp:
            lift=.00009*press
            drift=.00027*press+.00042*rub
        else:
            amount=max(0.,min(1.,(i-6.)/5.))
            lift=(.00039*press+.00029*rub)*amount
            drift=(.0016*press+.0011*rub)*amount
        ring=[]
        for j,(u,v) in enumerate(surround(du,dv,r,relieve)):
            t=drift[j]
            ring.append(at(tag,u+(u-.5)*t,v+(v-.5)*t*1.45,h+lift[j]))
        n=len(ring)
        verts.extend(ring)
        if i==0: continue
        for j in range(n):
            a=n*(i-1)+j
            b=n*(i-1)+(j+1)%n
            faces.append((a,a+n,b+n,b))
            idx.append(ix)
    obj=piece(col,tag+suffix,verts,faces,finish,idx)
    if clamp:
        data=np.array([line[-1]*(1.+.11*rub+.18*press) for line in profile],dtype='f')
        obj.data.attributes.new(PREFIX+'bed','FLOAT','POINT').data.foreach_set('value',data.ravel())
    else:
        contact=(.20,.29,.42,.41,.31,.24,.33,.44,.63,.57,.48,.33,.19,.16,.23)
        data=np.array([s+.18*rub+.19*press for s in contact],dtype='f')
        obj.data.attributes.new(PREFIX+'contact','FLOAT','POINT').data.foreach_set('value',data.ravel())
    return obj

def undercoat():
    """A feather of old bedding compound at the pressure strip. Let the
    linked horizon on the enamel show through, even on the lower flange."""
    g=shared._Graph(PREFIX+'Bedding')
    dose=g.node('Attribute',0,'Clamp pressure')
    dose.attribute_name=PREFIX+'bed'
    co=g.node('TexCoord',0).outputs['Object']
    grain=g.bind(g.node('TexNoise',1),[(0,co),('Scale',98.),('Detail',3.3)])
    level=g.math('MULTIPLY',dose.outputs['Fac'],g.math('ADD',.37,grain,2),3)
    tint=g.bind(g.node('MixRGB',4),[(0,level),(1,(1.,)*4),(2,(.34,.279,.211,1.))])
    g.to_surface(g.bind(g.node('BsdfTransparent',5),[(0,tint)]),6)
    return g.mat

def thin_paint(m,transmit):
    """Limit the contrast of a flush painted lip against its linked skin."""
    tree=m.node_tree
    out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL')
    original=out.inputs['Surface'].links[0].from_socket
    mix=tree.nodes.new('ShaderNodeMixShader')
    mix.location=(370,250)
    veil=tree.nodes.new('ShaderNodeBsdfTransparent')
    veil.location=(90,470)
    out.location=(630,250)
    mix.inputs[0].default_value=transmit
    tree.links.new(original,mix.inputs[1])
    tree.links.new(veil.outputs[0],mix.inputs[2])
    tree.links.new(mix.outputs[0],out.inputs['Surface'])
    return m

def pressed_metal(col,tag,paints):
    """A very shallow turned-down edge, soft gap, and enamel pressure strip.
    Follow the changing breadth of the shared screw run near the narrow post."""
    wide=.093 if tag==AFT else .075 if tag==SLIDE else .064

    # Across the folded edge, under the heads, then into the gasket.
    # Last column gives the local density of the remaining compound.
    profile=[(wide+.006,.142,.175,.00004,2,0.),
             (wide+.001,.135,.168,.000125,2,.24),
             (wide-.00003,.1331,.167,.00022,0,.32),
             (wide-.00089,.1313,.165,.00042,0,.27),
             (wide-.00164,.13005,.164,.00067,1,.16),
             (wide-.0027,.1282,.163,.00039,1,.10),
             (wide-.005,.123,.160,.00010,2,.026),
             (wide*.86,.101,.151,.00006,2,.047),
             (.045+.18*(wide-.045),.078,.133,.000105,2,.13),
             (.045,.067,.129,.00016,2,.34),
             (.042,.055,.123,.00010,2,.55)]
    obj=strip(col,tag,'_clamp',paints,profile)
    base._camera_only(obj)

def bedding_fillet(col,tag,mats):
    """The grey compound tooled into the foot of the lip. A tiny bit more
    stayed in the corners and where the tool stopped. Use the same station
    samples as the rolled metal so the inner edge remains seated."""
    rng=random.Random(SEED+317+PANES.index(tag))
    # Indices progress forward along the lower edge, up, back and down.
    laps={SLIDE:((20.1,1.6),(78.5,1.9),(102.,2.6)),
          AFT:((86.4,1.9),(254.8,2.3)),HIGH:((18.,1.6),)}[tag]
    a=list(surround(.035,.047,.115))
    b=list(surround(.041 if tag==HIGH else .042,.062,.125))
    n=len(a)
    v=[]; f=[]; idx=[]
    section=((1.53,.00004,0),(1.435,.00051,0),(1.31,.00132,1),
             (1.14,.00209,1),(.94,.00278,1),(.72,.00385,2),(.58,.00422,2))
    for j,((u,w),(uu,ww)) in enumerate(zip(a,b)):
        lap=sum(exp(-((j-c)/size)**2) for c,size in laps)
        ripple=.048*cos(.69*j+.14)+.036*cos(.157*j)+rng.uniform(-.041,.041)
        amount=ripple+.35*lap
        pinch=1.-.19*max(0.,min(1.,(j-132)/18.,(322-j)/20.)) if tag==AFT else 1.
        for i,(t,h,k) in enumerate(section):
            t=(t+amount*(1-i/6))*pinch
            d=h*(1.+.45*lap+1.6*ripple)
            v.append(at(tag,u+t*(uu-u),w+t*(ww-w),d))
            if i:
                l=len(section)
                x=j*l+i
                y=(x+l)%(n*l)
                f.append((x-1,x,y,y-1))
                idx.append(k)
    piece(col,tag+'_Fillet',v,f,mats,idx)

def splice_trim(col):
    """Eleven centimetres of newer, cooler stock up to the scarf joint.
    Fold the long edges in and ease off the polished end cuts."""
    v=[]; f=[]; ids=[]
    profile=((.019,.0075),(.021,.0088),(.022,.0093),(.026,.0093),
             (.027,.0091),(.03,.0085),(.033,.0074))
    a,b=6.343,6.4454
    stations=[a,a+.00056,a+.0015]+[a+.004+i*.004 for i in range(24)]+[b-.0015,b-.00063,b]
    for j,x in enumerate(stations):
        relief=max(0.,1.-min(x-a,b-x)/.00135)
        for i,(dv,h) in enumerate(profile):
            s=x-.0011*i/6
            z=.196+.020*(s-6.294)-dv*(.349+.052*(s-6.294))
            v.append(base.side(s,z,d=h-.00148*relief+.00008*sin(136.*s)))
            if j and i:
                k=len(v)-1
                l=len(profile)
                f.append((k-l-1,k-1,k,k-l))
                ids.append(2 if j in (1,len(stations)-1) else (1 if i in (2,5) else 0))
    piece(col,'SplicedFlange',v,f,[simple('alloy','Anodised','#8299A3',.329,.55),
                  simple('chrome','AnodisedTurn','#C9D3D5',.225,.57),
                  simple('gasket','Kerf','#443D37')],ids)

def turned(v,f,ix,origin,normal,rings,steps=32):
    """Axial lathe for small fittings. Profile runs from outside to centre."""
    x=normal.orthogonal().normalized()
    y=normal.cross(x)
    for i,(r,h,k) in enumerate(rings):
        start=len(v)
        v.extend(origin+r*cos(tau*j/steps)*x+r*sin(tau*j/steps)*y+h*normal for j in range(steps))
        if i:
            for j in range(steps):
                a=start+j
                b=start+(j+1)%steps
                f.append((a-steps,b-steps,b,a))
                ix.append(k)
    if r<.0005:
        f.append(tuple(range(start,start+steps)))
        ix.append(k)

def taps(col):
    """The two existing tapered pressure ports have a black centre hole
    and a fine bevel on the cap. Preserve them and the shared footprint."""
    originals=port('PressureTap')
    assert len(originals)==N_TAPS
    v=[];f=[];ix=[]
    for o in originals:
        axis=o.rotation_euler.to_matrix() @ V((0,0,1))
        tip=o.location+axis*max(x.co.z for x in o.data.vertices)
        turned(v,f,ix,tip,axis,[(.0115,-.0012,0),(.011,.00005,0),
             (.0104,.00055,0),(.006,.00055,0),(.0053,.00028,1),(.0048,.00009,1),(.0003,.00008,1)])
    collar=simple('steel','Sleeve','#5C5D5E')
    piece(col,'PressurePorts',v,f,[collar,simple('dark','Bore','#101111',.62,.02)],ix)
    return [(o,collar) for o in originals]

def anchor(tag,p):
    """Return the foot of a head and the normal of its curved bearing face."""
    if tag==HIGH:
        w,b,t=shared._hermite(shared._BODY,p.x)
        angle=math.atan2(-p.y/w,(p.z-(b+t)*.5)/((t-b)*.5))
        dx=polar(p.x+.001,angle)-polar(p.x-.001,angle)
        dt=polar(p.x,angle+.001)-polar(p.x,angle-.001)
        return polar(p.x,angle,CLAMP_D),dt.cross(dx).normalized()
    return base.side(p.x,p.z,d=CLAMP_D),normal_at(p.x,p.z)

def turned_face():
    """Sky caught on the flats, one edge at a time as the hot bead passes.
    Keep the slot unlit. Even the polished shoulders stay well below white."""
    g=Optic('Facets')
    p,strength=reflection_coordinates(g)
    attr=g.node('Attribute',0,'Head coordinates')
    attr.attribute_name=PREFIX+'face'
    u,v,w=g.bind(g.node('SeparateXYZ',1),[(0,attr.outputs['Vector'])]).node.outputs
    offset=g.vec('SUBTRACT',p,(.010,0.,-.017),5)
    near=g.spot(offset,(.034,.5,.008),6)
    wide=g.spot(offset,(.070,.5,.014),6)
    skew=g.mad(u,.36,v,2)
    shift=g.key('Shoulder',((1,-.6),(500,-.4),(533,-.33),(566,.009),
                         (615,.45),(695,.58),(840,.59)),1)
    across=g.mul(g.sub(skew,shift,3),3.9,4)
    bright=g.math('POWER',.36787944,g.mul(across,across,5),6)
    shine=g.mad(bright,.0047,g.mul(wide,.00043,9),10)
    passby=g.mul(g.mul(near,strength,10),shine,11)
    sky=g.key('Northern shelf',((1,0.),(280,.001),(468,.014),(533,.054),
              (585,.089),(615,.095),(715,.087),(840,.073)),4)
    band=g.mul(g.mad(v,.41,1.04,2),sky,5)
    tint=g.vec('SCALE',(.85,.917,1.),band,6)
    glint=g.vec('SCALE',(1.,.716,.377),passby,12)
    return g.surface('#DDD8CF',.235,.61,.15,15,g.vec('ADD',tint,glint,13),w)

def fit_heads(col,tag,parts,mats,washers,rng):
    """Register the shared counterbores to the normal of the paint. These
    small parts previously all pointed along aircraft Y, even near the crown.
    Fourth ring on each head is its face. The last four slot points are a cut."""
    heads,slots=parts[-2:]
    nh=len(heads.data.vertices)//80
    assert nh*80==len(heads.data.vertices) and nh*84==len(slots.data.vertices)
    vv=[[],[]]
    ii=[[],[]]
    frames={}
    v=[];f=[];ix=[]
    for k in range(nh):
        group=(tag,k)
        worn=k in HERO_HEADS.get(tag,())
        start=80*k
        hp=[a.co.copy() for a in heads.data.vertices[start:start+80]]
        sp=[a.co.copy() for a in slots.data.vertices[84*k:84*k+84]]
        # Existing p() model coordinates from shared._flush_heads.
        old=(hp[0]+hp[10])*.5
        axis=((hp[60]+hp[70])*.5-old).normalized()
        old-=axis*(.018*.00465)
        foot=old-axis*.00052
        # Widen the clearances along the leading jambs. The opposite row
        # is properly hidden by the raised rim at grazing angles.
        if tag==AFT:
            if 16<=k<=21: foot.x-=(.0058,.0076,.0073,.0061,.0048,.0029)[k-16]
            if 29<=k<=36: foot.x+=.0024
            if 31<=k<=37 or k==0:
                foot.x+=.0046
                foot.z+=.0019
            if 22<=k<=28:
                foot.x+=(.0004,.0038,.0102,.021,.003,-.012,-.003)[k-22]
                foot.z-=(.003,.003,.001,.0003,.001,.001,.002)[k-22]
        if tag==SLIDE and 16<=k<=23:
            foot.x-=(.003,.0051,.0054,.005,.0048,.0044,.004,.0023)[k-16]
        if tag==SLIDE and (k==0 or 36<=k<=40): foot.x+=.0039
        if tag==SLIDE and k in (1,2,3):
            foot.z-={1:.0018,2:.0030,3:.00165}[k]
        if k in FITTED.get(tag,{}):
            dx,dz=FITTED[tag][k]
            foot.x+=.001*dx
            foot.z+=.001*dz
        p,n=anchor(tag,foot)
        frames[group]=(p,n)
        shift=axis.rotation_difference(n)
        rad=rng.uniform(.948,1.049)
        if group in CLOCKED: rad*=1.137 if group==(SLIDE,6) else 1.073
        if not worn: rad*=.893
        if tag==AFT and k in (20,21,22,30,31,32,33,34): rad*=.86
        height=rng.uniform(.72,.92)
        if worn:
            # Slightly exposed edges of 12 recently disturbed flush heads.
            # Tight rolled edge where the zinc primer has been cut back.
            bright=1 if group!=DULL else 0
            if group in ((SLIDE,7),(SLIDE,10),(AFT,13)): bright=3
            turned(v,f,ix,p,n,[(.00615*rad,-.00025,0),(.00593*rad,.00003,0),
                (.0057*rad,.00019,bright),(.0053*rad,.00031,bright),
                (.00492*rad,.00024,bright),(.00468*rad,.00008,2),
                (.00429*rad,.00002,2)],24)
        for t,points in enumerate((hp,sp)):
            # The machining height is unchanged over every face to avoid
            # coincident slot and head surfaces.
            for loc in points:
                d=shift@(loc-old)
                vv[t].append(p+rad*d+n*(.000112+(height-rad)*d.dot(n)))
        if group in CLOCKED:
            ctr=sum(vv[1][-4:],V())*.25
            a=CLOCKED[group]
            x=V((1.,0.,0.))
            x=(x-n*x.dot(n)).normalized()
            y=n.cross(x)
            along=x*cos(a)+y*sin(a)
            side=-x*sin(a)+y*cos(a)
            vv[1][-4:]=[ctr+long*.00323*rad*along+across*.00084*rad*side for long,across in
                        ((-1,-1),(1,-1),(1,1),(-1,1))]
        variant=(rng.choice([1,1,2,3]) if worn else rng.choice([0,0,0,4]))
        if group==DULL: variant=2
        if group in ((SLIDE,7),(AFT,13)): variant=4
        if group in ((AFT,7),(SLIDE,12)): variant=2
        if group in CLOCKED or group==(SLIDE,5): variant=5
        ii[0].extend([variant]*61)
        ii[1].extend([1 if worn else 0]*61+[2 if worn else 1])
    if v: piece(col,tag+'_Countersinks',v,f,washers,ix)
    result=[]
    for i,o in enumerate((heads,slots)):
        assert len(o.data.polygons)==len(ii[i])
        result.append((o,np.array(vv[i],dtype='f').ravel(),np.array(ii[i],dtype='i'),mats[i]))
    return result,frames

def fasteners(col,parts):
    mats=[[simple('white','Satin','#EFEDE5',.263,.015),
           simple('alloy','Sharp','#DDD8CF',.152,.54),
           simple('alloy','Dulled','#AAA59C',.413,.31),
           simple('alloy','Changed','#B4C3CB',.264,.56),
           simple('steel','Old','#D4D3CE',.336,.11),turned_face()],
          [simple('seam','Bushing','#A09D96',.36,.07),simple('dark','Slot','#655E55',.46,.16),
           simple('dark','Key','#221D18',.69,.02)]]
    washers=[simple('gasket','Lock','#8B8985'),simple('chrome','Turned','#D4CDC2',.182,.74),
             mats[1][1],simple('white','Retouched','#DEDCD5',.313,.078)]
    rng=random.Random(SEED)
    changes=[]
    frames={}
    for tag,group in parts.items():
        edit,cen=fit_heads(col,tag,group,mats,washers,rng)
        changes.extend(edit)
        frames.update(cen)
    return changes,frames

def set_heads(changes):
    for o,verts,idx,mats in changes:
        o.data.vertices.foreach_set('co',verts)
        o.data.materials.clear()
        for m in mats: o.data.materials.append(m)
        o.data.polygons.foreach_set('material_index',idx)
        o.data.update()

def crown_heads(parts):
    """Give the machined centre of each chosen screw a shallow convex polish.
    The face stays flush and its existing slot remains in register."""
    for tag in PANES:
        heads=HERO_HEADS.get(tag,())
        m=parts[tag][3].data
        ns=[V((0,0,0)) for _ in m.loops]
        facecoords=[]
        for k in range(len(m.vertices)//80):
            q=m.polygons[61*k+60]
            ctr=q.center
            # Coordinates in the plane of the head, in head radii. Vary
            # the width of the sky return on each refaced screw.
            x=V((1.,0.,0.))
            x=(x-q.normal*x.dot(q.normal)).normalized()
            y=q.normal.cross(x)
            warm=1.26 if (tag,k)==(SLIDE,6) else .82+.18*sin(k*5.211)
            for vert in m.vertices[k*80:k*80+80]:
                d=vert.co-ctr
                facecoords.append((d.dot(x)/.004,d.dot(y)/.004,warm))
            amount=.361+.113*sin(12.617*k+cos(k*3.64))
            if (tag,k)==DULL: amount*=.4
            if k not in heads: amount*=.55
            q.use_smooth=True
            for i in q.loop_indices:
                side=(m.vertices[m.loops[i].vertex_index].co-ctr).normalized()
                ns[i]=(q.normal+amount*side).normalized()
            # Blend into the curved rim but keep a hard break at the
            # cylinder wall. The horizon grazes these small shoulders.
            for face in m.polygons[61*k+20:61*k+60]:
                face.use_smooth=True
                for i in face.loop_indices:
                    v=m.loops[i].vertex_index
                    d=m.vertices[v].co-ctr
                    side=(d-q.normal*q.normal.dot(d)).normalized()
                    bend=(1.7,.63,amount)[(v%80)//20-1]
                    ns[i]=(q.normal+bend*side).normalized()
        m.normals_split_custom_set(ns)
        m.attributes.new(PREFIX+'face','FLOAT_VECTOR','POINT').data.foreach_set(
            'vector',np.array(facecoords,dtype='f').ravel())

def fit_nicks(rim):
    """Light blows of a tool have left two nicks in the round extruded rim."""
    # A wheel mark can straddle a rail sample. Replace any points inside
    # its footprint and insert each shoulder on its own segment, in order.
    cuts=[]
    for x,width,depth in DINGS:
        shape=((.5,0),(.28,.26),(.11,1.),(-.18,.76),(-.51,0))
        cuts.extend((x+.001*width*t,1.-r*depth/4.) for t,r in shape)
    pts=[];radii=[]
    for a,b in zip(rim,rim[1:]+rim[:1]):
        lower=b.x<a.x and a.z<.194
        if not lower or all(abs(a.x-x)>.00051*w+.00028 for x,w,_ in DINGS):
            pts.append(a)
            radii.append(1.)
        if lower:
            for x,r in sorted(cuts,reverse=True):
                if a.x>=x>b.x:
                    pts.append(a.lerp(b,(a.x-x)/(a.x-b.x)))
                    radii.append(r)
    return pts,radii

def splice(col,tag,x,tilt,mats):
    """Shallow, slightly crooked scarf where the extruded gasket ends meet."""
    v=[]; f=[]; ix=[]
    for j in range(5):
        for k in range(15):
            zoff=(k-7)*.00153
            t=k/14
            offset=tilt*t+.00027*sin(t*11+.7)+.00021*cos(t*20.)
            w=1.16 if tag==AFT else 1.
            u=x+offset+w*(-.0028,-.00169,-.0011,.00105,.0021)[j]
            low=.196+.020*(u-6.294)
            d=max(.00969,.0038+sqrt(max(0.,.0064**2-zoff**2)))+.00029
            d+=.00045*exp(-((zoff-.007)**2)/.000007)+(.00078 if j==2 else 0.)
            v.append(base.side(u,low+zoff,d=d))
            if j and k:
                a=15*j+k
                f.append((a-16,a-1,a,a-15))
                ix.append((0,2,1,2,0)[j])
    return piece(col,tag+'_Splice',v,f,mats,ix)

def breakout(col,centres):
    """Irregular arcs of exposed primer where the driver cut the finish.
    Each break starts at the seat and tapers into the surrounding paint."""
    v=[]; f=[]; ix=[]
    rng=random.Random(SEED+367)
    scars=((SLIDE,5,-.24,1.89,.00283),(SLIDE,5,3.61,1.11,.00152),
           (SLIDE,9,2.63,2.46,.00369),(SLIDE,9,1.16,.56,.00168))
    for tag,k,start,arc,width in scars:
        p,n=centres[tag,k]
        x=V((1.,0.,0.))
        x=(x-n*x.dot(n)).normalized()
        y=n.cross(x)
        for i in range(21):
            s=i/20
            t=start+arc*(s-.5)
            reach=width*(.95+.18*cos(17*s)+rng.uniform(-.23,.23))*sin(pi*s)**.46
            for j,(u,h,mat) in enumerate(((0.,.00012,0),(.44,.00029,1),
                    (.89,.00032,2),(1.,.00058,3),(1.19,.00003,3))):
                point=p+(.0054+reach*u)*(x*cos(t)+y*sin(t))
                v.append(base.side(point.x,point.z,d=h))
                if i and j:
                    a=len(v)-1
                    f.append((a-6,a-5,a,a-1))
                    ix.append(mat)
    piece(col,'DriverScars',v,f,[simple('seam','ScrapeGround','#766D63'),
               simple('steel','ScrapeFoil','#C5BDB0',.218,.66),
               simple('seam','Primer','#AFA385',.39,.16),
               simple('white','ChipEdge','#D4D0C7',.27,.09)],ix)

def airflow(col,m):
    """Dry, local smudges worked aft from the clamp and shield. Stay on
    the enamel and let its moving reflection show through every mark."""
    v=[];f=[];dust=[]
    rng=random.Random(SEED+146)
    # x, body angle or height, length, change of angle or height, width,
    # density. The two by the shield follow the curved polar loft.
    wakes=((polar,6.034,1.055,.076,.0027,.0043,.23),
           (polar,6.288,.653,.105,.0041,.0031,.21),
           (polar,5.717,.718,.213,-.0094,.0062,.13),
           (base.side,6.317,.151,.145,-.0031,.0054,.17),
           (base.side,7.029,.158,.106,-.0023,.0042,.24),
           (base.side,7.204,.164,.119,.002,.0036,.17))
    for index,(surface,x,z,length,lean,width,dose) in enumerate(wakes):
        fringe=[rng.uniform(.52,1.21) for _ in range(11)]
        for j in range(47):
            s=j/46
            k=(s-.11)*length
            w=width*(1.+.56*s+.17*cos(12*s+index))
            lift=z+lean*s+.00062*sin(4.8*s+index)+rng.uniform(-.00022,.00022)
            fade=min(1.,7*s)*(1.-s)**1.1
            for i in range(11):
                t=(i-5)/5
                v.append(surface(x+k,lift+w*t*1.78,d=.00026))
                value=exp(-3.6*t*t)+.49*exp(-48.*(t+.49)**2)
                dust.append(dose*fade*value*fringe[i]*rng.uniform(.52,1.31))
                if i and j:
                    a=len(v)-1
                    f.append((a-12,a-1,a,a-11))
    o=piece(col,'DustWakes',v,f,[m])
    base._camera_only(o)
    o.data.attributes.new(PREFIX+'trace','FLOAT','POINT').data.foreach_set('value',np.array(dust,dtype='f'))

def deposits(col,centres):
    """Tinier than paint damage. Three dry trails in the wakes of the heads
    and the uneven halo where the finish was dulled by a slipping key."""
    seed=random.Random(SEED+17)
    v=[];f=[];field=[]
    for tag,k,length,slope in TRACES:
        p,n=centres[tag,k]
        h=seed.uniform(.00271,.00384)
        offset=seed.uniform(-.0014,.0023)
        start=len(v)
        for j in range(45):
            t=j/44
            axis=offset+slope*t+sin(t*6.47)*.00015
            width=h*(1+.47*t+.21*sin(12*t))
            for i in range(13):
                a=(i-6)/6
                z=p.z+axis+1.5*width*a
                v.append(base.side(p.x+.004+length*t,z,d=.000103))
                field.append(.72*exp(-a*a*3.3)*(1.-t)**1.22*seed.uniform(.52,1.14))
                if i and j:
                    a=start+j*13+i
                    f.append((a-14,a-13,a,a-1))
    p,n=centres[DULL]
    start=len(v)
    for j in range(8):
        s=j/7
        for i in range(48):
            t=tau*i/48
            r=.0046+s*(.0112+.0031*cos(2*t-.26)+.00119*sin(6*t))
            v.append(base.side(p.x+r*cos(t)+s*.0047,p.z+.74*r*sin(t)-.00455*s,d=.000182))
            field.append(.68*(1.-s)**1.19*(.73+.31*cos(3*t))*seed.uniform(.46,1.36))
            if j:
                a=start+48*j+i
                b=start+48*j+(i+1)%48
                f.append((a-48,a,b,b-48))
    # Use absorption only, so that changes in the underlying lacquer and
    # the light from the moving horizon remain continuous through each mark.
    m=bpy.data.materials.new(PREFIX+'Oxide')
    m.use_nodes=True
    t=m.node_tree
    t.nodes.clear()
    a=t.nodes.new('ShaderNodeAttribute')
    a.attribute_name=PREFIX+'trace'
    a.location=(-600,50)
    mix=t.nodes.new('ShaderNodeMixRGB')
    mix.location=(-400,50)
    mix.inputs[1].default_value=(1.,1.,1.,1.)
    mix.inputs[2].default_value=(.19,.104,.061,1.)
    t.links.new(a.outputs['Fac'],mix.inputs[0])
    bs=t.nodes.new('ShaderNodeBsdfTransparent')
    bs.location=(-150,50)
    t.links.new(mix.outputs[0],bs.inputs[0])
    out=t.nodes.new('ShaderNodeOutputMaterial')
    out.location=(80,50)
    t.links.new(bs.outputs[0],out.inputs[0])
    o=piece(col,'FastenerWear',v,f,[m])
    base._camera_only(o)
    o.data.attributes.new(PREFIX+'trace','FLOAT','POINT').data.foreach_set('value',np.array(field,dtype='f'))
    airflow(col,m)
    breakout(col,centres)

def polished_lip(col):
    """Narrow exposed alloy inside the weather seal near the forward stop."""
    v=[];f=[]
    for j in range(85):
        t=j/84
        # Follows the curved, lower forward quarter of the rounded aperture.
        if t<.34:
            u=0.
            w=.806+.116*t/.34
        elif t<.6:
            a=(t-.34)/.26*pi*.5
            u=.078*(1.-cos(a))
            w=.922+.078*sin(a)
        else:
            u=.078+(t-.6)*.61
            w=1.
        p=at(SLIDE,u,w,.01006)
        # One rolled edge emerges from the rubber then disappears again.
        amount=(.68+.15*sin(26*t)+.17*cos(9*t)+.067*sin(167*t))*sin(pi*t)**.45
        vec=V((-.00012,0.,.00158))
        if t<.34: vec=V((.00245,0.,0.))
        elif t<.60: vec=V((.00245*cos(a),0.,.00158*sin(a)))
        for i,d in enumerate((0.,.00049,.00082,.00062,0.)):
            vertex=p+vec*((i/2-1)*amount)
            v.append(base.side(vertex.x,vertex.z,d=.00998+d*amount*1.84))
            if j and i:
                k=5*j+i
                f.append((k-6,k-1,k,k-5))
    g=Optic('Stop')
    rub=g.noise(g.co,128.,1)
    high=g.key('Lip',[(h,z) for h,z in ((1,.002),(281,.005),(531,.038),
                 (562,.093),(584,.049),(615,.067),(648,.091),(840,.062))],1)
    wear=g.math('POWER',g.mad(rub,1.86,.035,2),2.4,3)
    mat=g.surface('#BEB5A8',g.mad(rub,.19,.105,2),.76,.0,6,
                  (.79,.885,1.,1.),g.mul(high,wear,4))
    piece(col,'BurnishedStop',v,f,[mat])


# Closed visor and aerodynamic strake

def access(col,paints):
    """The small round service cover at the foot of the closed shield.
    Paint inside is continuous, only the lip and three pins are proud."""
    p,t=6.008,1.021
    v=[]; f=[]; ix=[]; bed=[]
    for j,(r,h,k,stain) in enumerate(((.055,.00008,2,0.),(.048,.00011,2,.18),
                (.0469,.00024,0,.21),(.0451,.00047,0,.22),
                (.04425,.00084,1,.16),(.04356,.00072,1,.19),(.041,.00029,2,.17),
                (.038,.00022,2,.11),(.021,.00018,2,.073),(.009,.00017,2,.091))):
        for i in range(80):
            a=tau*i/80.
            # A scuffed edge where the cover was pried out of its seat.
            chip=exp(-((a-2.788)/.182)**2)
            bed.append(stain*(1.+.13*sin(7.*a)+.56*exp(-((a-1.8)/.68)**2)+.72*chip))
            cut=r-(.0025*chip+.00023*cos(8*a))*(.5 if j<4 else 1.)
            v.append(polar(p+cut*cos(a),t+.942*cut*sin(a),h))
            if j:
                u=j*80+i; w=j*80+(i+1)%80
                f.append((u-80,u,w,w-80))
                ix.append(4 if (chip>.36 and j in (3,4)) else k)
    f.append(tuple(range(len(v)-80,len(v))))
    ix.append(2)
    for i,a in enumerate((.31,2.41,4.47)):
        x,b=p+.034*cos(a),t+.032*sin(a)
        point,n=anchor(HIGH,polar(x,b))
        turned(v,f,ix,point,n,[(.00481,.00007,0),(.00458,.00029,5),(.00383,.00059,5),
                              (.0034,.00078,4 if i==1 else 3),(.0003,.00083,3)],22)
        tangent=(polar(x+.002,b)-polar(x-.002,b)).normalized()
        ang=(1.12,-.27,.045)[i]
        u=tangent*cos(ang)+n.cross(tangent)*sin(ang)
        w=n.cross(u)
        start=len(v)
        v.extend(point+n*.000866+u*.003*dx+w*.00068*dy
                 for dx,dy in ((-1,-1),(1,-1),(1,1),(-1,1)))
        f.append(tuple(range(start,start+4))); ix.append(5)
    obj=piece(col,'VisorCap',v,f,paints+[simple('alloy','Pin','#D9D5CB',.32,.27),
              simple('steel','CapTurn','#ADAA9E',.23,.73),simple('seam','Socket','#746E67',.44,.08)],ix)
    base._camera_only(obj)
    bed.extend([0.]*(len(v)-len(bed)))
    obj.data.attributes.new(PREFIX+'bed','FLOAT','POINT').data.foreach_set('value',np.array(bed,dtype='f'))


def guide(col,coords):
    """Rolled bearing surface of the sliding shield. The seal hides its
    inboard edge. Only short polished runs show at the changes of angle."""
    v=[]; f=[]; ix=[]
    path=[a.lerp(b,i/N_GUIDE) for a,b in zip(coords[51:-1],coords[52:])
          for i in range(N_GUIDE)]
    rng=random.Random(SEED+211)
    for j,p in enumerate(path):
        t=51+j/N_GUIDE
        a=path[min(len(path)-1,j+1)]-path[max(0,j-1)]
        inward=V((-a.y,a.x)).normalized()
        wear=sum(exp(-((t-b)/r)**2) for b,r in ((73,4.4),(88.8,1.62),
                 (92.5,1.48),(98.4,3.22),(106.1,1.8),(119.3,1.4),(131.6,2.5)))
        fade=max(0.,min(1.,(t-51.)/7.,(145.-t)/6.))
        breadth=max(.15,fade)*(1.+.217*wear+.024*cos(t*2.51)+rng.uniform(-.026,.026))
        # Exposed edge at the end of the shield guide. Shear polishes
        # narrow runs of the nose-side lip where the track turns.
        profile=((.0008,.00104,0),(.0023,.00288,0),(.0032,.00238,1),
                 (.0043,.00195,1),(.0053,.00109,2),(.0063,.00042,2),(.0077,-.0004,2))
        for i,(offset,d,k) in enumerate(profile):
            x,b=p-inward*(offset*breadth)
            hi=d+.00067*wear*max(0.,1.-abs(i-2)*.34)
            v.append(polar(x,b,(hi+.00036)*fade-.00036))
            if i and j:
                h=len(v)-1
                f.append((h-8,h-7,h,h-1))
                ix.append(3 if k==1 and wear+rng.uniform(-.12,.12)>.55 else k)
    return piece(col,'VisorRail',v,f,[simple('gasket','Guide','#665E58'),
                 simple('steel','GuideEdge','#B7B4AE',.39,.31),
                 simple('white','TurnDown'),simple('alloy','GuideWear','#E1DBCF',.195,.69)],ix)

def visor(col):
    """Follow the shield's original U track. Round over the hard changes in
    direction at its two trailing corners without moving its locking points."""
    track=port('Visor.track')[0]
    xyz=[pt.co.xyz for pt in track.data.splines[0].points]
    coords=[]
    for p in xyz:
        w,b,t=shared._hermite(shared._BODY,p.x)
        coords.append(V((p.x,math.atan2(-p.y/(w+.004),(p.z-.5*(b+t))/(.5*(t-b)+.004)))))
    for i in (72,92,112,132):
        k=4 if i!=132 else 3
        a,p,b=coords[i-k],coords[i],coords[i+k]
        for j in range(1,2*k):
            t=j/(2*k)
            coords[i-k+j]=a*(1-t)**2+2*t*(1-t)*p+b*t*t
    # Match the untouched starboard rail where both meet at the crown.
    weights=[max(0.,1.-min(i,len(coords)-1-i)/10.) for i in range(len(coords))]
    ramp=[w*w*(3.-2.*w) for w in weights]
    guide(col,coords)
    points=[polar(q.x,q.y,.00095+.00305*w) for q,w in zip(coords,ramp)]
    radii=np.array([.71+.025*cos(i*.41)+w*(.006/.0039-.71-.025*cos(i*.41))
                    for i,w in enumerate(ramp)],dtype='f')
    # At the very top the raking lens can see the opposite track against
    # the sky. Blend back to the stock steel at the crown butt joint.
    material=simple('steel','Track','#858684',.318,.41)
    t=material.node_tree
    p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    co=t.nodes.new('ShaderNodeTexCoord'); co.location=(-1300,-200)
    split=t.nodes.new('ShaderNodeSeparateXYZ'); split.location=(-1110,-200)
    t.links.new(co.outputs['Object'],split.inputs[0])
    transition=t.nodes.new('ShaderNodeMapRange'); transition.location=(-900,-200)
    transition.interpolation_type='SMOOTHSTEP'
    transition.inputs[1].default_value=-.12
    transition.inputs[2].default_value=-.004
    t.links.new(split.outputs['Y'],transition.inputs[0])
    for i,(input_name,target) in enumerate((('Base Color',shared._linear('#616370')),
                                            ('Metallic',(.84,.84,.84,1.)))):
        mix=t.nodes.new('ShaderNodeMixRGB')
        mix.location=(-525,-130-255*i)
        original=p.inputs[input_name].default_value
        mix.inputs[1].default_value=original if i==0 else (original,)*3+(1.,)
        mix.inputs[2].default_value=target
        t.links.new(transition.outputs[0],mix.inputs[0])
        t.links.new(mix.outputs[0],p.inputs[input_name])
    return track,points,radii,material

def stencil():
    """One sprayed safety mark. Stroke paths are in tenths of cap height.
    Narrow bridges hold the counters on the metal mask. Bake slight paint
    loss in the strokes so it stays registered on the moving shot."""
    glyphs={
        'N':'0,0 0,10 6,0 6,10',
        'E':'6,10 0,10 0,0 6,0/0,5 5,5',
        'P':'0,0 0,10 2,10/4,10 5.6,9.4 6,8.4 6,6.6 5.5,5.6 4.3,5 0,5',
        'A':'0,0 3,10 6,0/1.3,3.6 2.1,3.6/3.9,3.6 4.8,3.6',
        'S':'6,8 5.5,9.3 4.5,10 1.5,10 .4,9.3 0,8 0,7 .6,6 5.4,4 6,3 6,1.8 5.4,.6 4.4,0 1.5,0 .4,.7 0,2',
        'M':'0,0 0,10 3,3.1 6,10 6,0',
        'R':'0,0 0,10 2,10/4,10 5.6,9.4 6,8.4 6,6.6 5.5,5.6 4.3,5 0,5/3,5 6,0',
        'C':'6,8 5.5,9.3 4.4,10 1.6,10 .5,9.3 0,8 0,2 .5,.7 1.6,0 4.4,0 5.5,.7 6,2',
        'H':'0,0 0,10/6,0 6,10/0,5 6,5',
        '-':'1,5 5,5',
        'D':'0,0 0,10 2,10/4,10 5.4,9.2 6,7.6 6,2.4 5.4,.8 4,0 0,0',
        'O':'2,10 .6,9.3 0,8 0,2 .6,.7 2,0/4,10 5.4,9.3 6,8 6,2 5.4,.7 4,0',
        'T':'0,10 6,10/3,10 3,0',
        'W':'-.5,10 .9,0 3,7.1 5.1,0 6.5,10',
        'L':'0,10 0,0 6,0',
        'K':'0,0 0,10/0,3.6 6,10/2.5,6 6,0'}
    w,h=STENCIL_SIZE
    rng=np.random.default_rng(SEED+352)
    u=(np.arange(w,dtype='f')[None,:]+.5)/w
    v=(np.arange(h,dtype='f')[:,None]+.5)/h
    drift=square_field(rng,u,v,123,10)
    grain=rng.normal(size=(h,w)).astype('f')
    d=np.zeros((h,w),dtype='f')
    for i,letter in enumerate(CAUTION):
        if letter==' ': continue
        cell=w/len(CAUTION)
        sl=np.s_[:,int(i*cell):int((i+1)*cell)]
        x=(u[sl]*len(CAUTION)-.5-i)*9.6+3.
        y=(v-.5)*16.+5.+.08*cos(1.4*i)+.07*drift[sl]
        for line in glyphs[letter].split('/'):
            pts=[tuple(map(float,p.split(','))) for p in line.split()]
            for (a,b),(c,e) in zip(pts,pts[1:]):
                dx,dy=c-a,e-b
                t=np.clip(((x-a)*dx+(y-b)*dy)/(dx*dx+dy*dy),0.,1.)
                r=np.sqrt((x-a-t*dx)**2+(y-b-t*dy)**2)
                d[sl]=np.maximum(d[sl],np.clip((.766-r)*5.,0.,1.))
    stain=square_field(rng,u,v,376,39)
    rub=square_field(rng,u,v,21,4)
    ink=d*np.clip(.51+.16*drift+.105*stain+.071*grain+.16*rub,0.,.79)
    ink[stain+.43*grain>1.26]*=.18
    return pack_fields('CheekWarning',ink,0.,0.)

def cheek_enamel():
    """Semi-gloss white. The white return rolls off into a more polished
    leading edge. The warning lies under the same reflection as the enamel."""
    g=shared._Graph(PREFIX+'Cheek')
    param=g.node('Attribute',0,'Across the rolled lip')
    param.attribute_name=PREFIX+'fairing'
    xyz=param.outputs['Vector']
    coord=g.node('TexCoord',0).outputs['Object']
    grain=g.vec('MULTIPLY',coord,(.38,1.,1.),1)
    ridges=g.bind(g.node('TexNoise',2),[(0,grain),('Scale',109.),('Detail',3.5)])
    parts=g.bind(g.node('SeparateXYZ',1),[(0,xyz)]).node.outputs
    edge=g.ramp(parts[2],[(0.,(.79,)*3),(.0015,(.39,)*3),(.004,(.17,)*3),(.009,(0.,)*3)],2,'Handled lip')
    mask=g.node('TexImage',1,'Warning')
    mask.extension='CLIP'
    mask.image=stencil()
    ink=g.bind(g.node('SeparateColor',2),[(0,g.bind(mask,[('Vector',xyz)]))])
    basecol=shared._linear(shared.ENAMEL)
    g.mat.diffuse_color=basecol
    paint=g.bind(g.node('MixRGB',3),[(0,ink),(1,basecol),(2,shared._linear(shared.TEST_RED))])
    polished=g.ramp(ridges,[(.27,(.12,)*3),(.64,(.93,)*3)],3,'Polished patches')
    roll=g.math('MULTIPLY',edge,polished,3)
    colour=g.bind(g.node('MixRGB',4),[(0,roll),(1,paint),(2,shared._linear('#AAA59C'))])
    gloss=g.math('SUBTRACT',g.math('ADD',.156,g.math('MULTIPLY',ridges,.115,3),4),
                 g.math('MULTIPLY',roll,.172,4),5)
    g.to_surface(g.bind(g.node('BsdfPrincipled',6),[('Base Color',colour),('Coat Weight',.49),
               ('Coat Roughness',gloss),('Metallic',roll),('Roughness',.326)]),7)
    return g.mat

def strake_section(x,z,width):
    """Round the outboard fold of the original triangular strake and fair
    the two face roots into the enamel. Work in the plane of a station."""
    tip=base.side(x,z,d=width)
    upper=base.side(x,z+.047,d=-.025)
    lower=base.side(x,z-.057,d=-.025)
    r=min(EDGE_RADIUS,.055*width)
    centre=tip+V((0.,r,0.))
    def tangent(p,top):
        v=p-centre
        a=math.atan2(v.z,v.y)
        b=math.acos(r/v.length)
        return a+b if top else a-b+tau
    a=tangent(upper,True)
    b=tangent(lower,False)
    edge=[centre+r*V((0.,cos(a+(b-a)*i/N_SECTION),sin(a+(b-a)*i/N_SECTION)))
          for i in range(N_SECTION+1)]
    def blend(end,lip,sign):
        lo,hi=0.,1.
        for i in range(14):
            t=(lo+hi)/2
            p=end.lerp(lip,t)
            if base.side(x,p.z).y<p.y: lo=t
            else: hi=t
        h=min(.011,width*.25)
        wall=base.side(x,p.z+sign*h,d=-.00035)
        shoulder=p.lerp(lip,min(.51,1.25*h/(lip-p).length))
        pts=[wall.lerp(p,i/6).lerp(p.lerp(shoulder,i/6),i/6) for i in range(7)]
        for t in (.067,.14,.32,.57,.82,.96):
            q=shoulder.lerp(lip,t)
            if sign>0:
                q.z+=min(.0038,width*.018)*sin(pi*t)**1.6
            pts.append(q)
        return pts
    return blend(upper,edge[0],1)+edge+blend(lower,edge[-1],-1)[::-1]

def strake(col):
    """All four stations of the shared port strake fix the silhouette.
    Interpolate its changing breadth, then model the soft mounting fillet."""
    blade=port('Strake')[0]
    stations=[]
    for v in list(blade.data.vertices)[1::3]:
        x,y,z=v.co
        d=base.side(x,z).y-y
        stations.append((x,z,d,0.))
    assert len(stations)==4 and min(p[2] for p in stations)>.002
    def at_x(x):
        z,w,_=shared._hermite(stations,x)
        return strake_section(x,z,w)
    v=[]; f=[]; pin=[]; pinfaces=[]; ix=[]; uv=[]
    for i in range(3*N_SPAN+1):
        j=min(i//N_SPAN,2)
        x=stations[j][0]+(stations[j+1][0]-stations[j][0])*(i/N_SPAN-j)
        row=at_x(x)
        n=len(row)
        v.extend(row)
        # Letter tops towards the fuselage. Keep the baseline straight
        # relative to the long edge and run it out before the end radius.
        for k,q in enumerate(row):
            d=row[0].y-q.y
            off=.079+.044*(x-STENCIL_X)-d
            uv.append(((x-STENCIL_X)/(STENCIL_PITCH*len(CAUTION)),
                       .5+off/(STENCIL_HEIGHT*1.6) if k<=13 else -1.,
                       q.y-row[13+N_SECTION//2].y))
        if i:
            for k in range(n):
                a=i*n+k; b=i*n+(k+1)%n
                f.append((a-n,b-n,b,a))
    f.extend((tuple(reversed(range(n))),tuple(range(len(v)-n,len(v)))))
    for i,x in enumerate(ROOT_HEADS):
        row=at_x(x)
        p=row[7].lerp(row[8],.35+.085*sin(8.64*i))
        n=(row[8]-row[7]).cross(at_x(x+.001)[7]-at_x(x-.001)[7]).normalized()
        c=2 if i==4 else 3 if i in (1,5) else 1
        turned(pin,pinfaces,ix,p,n,[(.0053,-.00022,0),(.0049,.00012,0),(.0041,.00019,0),
                        (.0037,.0003,c),(.00036,.00034,c)],20)
    piece(col,'CheekFixings',pin,pinfaces,[simple('seam','FairingGap','#898782'),
             simple('white','Flush','#D0CDC8'),simple('steel','Replaced','#B3B5BC',.26,.48),
             simple('white','Overpaint','#EEECE1',.38,.05)],ix)
    return blade,cheek_enamel(),(v,f,uv)

def finish_strake(o,geometry):
    """Keep the existing object, mesh ID and edge modifier."""
    mesh=o.data
    mesh.clear_geometry()
    mesh.from_pydata(geometry[0],[],geometry[1])
    mesh.update()
    attr=mesh.attributes.new(PREFIX+'fairing','FLOAT_VECTOR','POINT')
    attr.data.foreach_set('vector',np.array(geometry[2],dtype='f').ravel())
    mesh.polygons.foreach_set('use_smooth',[True]*(len(mesh.polygons)-2)+[False,False])
    for mod in o.modifiers:
        if mod.type=='BEVEL':
            mod.width=.0013
            mod.angle_limit=.94
    mesh.update()


def build():
    """Dress base.build_base() before the shot clock shifts the actions."""
    col=bpy.data.collections.new(ID)
    bpy.context.scene.collection.children.link(col)
    mats=[simple('steel','Web','#98918A',.31,.44),
          weather_strip('Weatherseal'),
          simple('steel','Lip','#868787',.24,.46)]
    gasket=weather_strip('Joint',True)
    rings={SLIDE:sill_finish(),AFT:aft_finish(),
           HIGH:simple('alloy','Shield','#BAB4A7')}
    shelf=shelf_map()
    panes={tag:curved_glass(tag,shelf) for tag in PANES}
    shared_parts={tag:[port(tag+suffix)[0] for suffix in
                  ('','.rim','.seal','.Trim.Heads','.Trim.Slots')] for tag in PANES}
    paints=[thin_paint(simple('seam','Break','#A7A197',.395,.062),.32),
            thin_paint(simple('white','Retainer','#E6E3DD'),.68),undercoat()]
    putty=[simple('rubber','BeddingEdge','#7B7067',.59,.02),
           simple('rubber','Compound','#ADA89B',.44,.035),
           simple('rubber','Compression','#675F55',.49,.053)]
    rails={}
    for tag in PANES:
        rails[tag]=seat(tag)
        channel(col,tag,mats+[rebate_finish()] if tag==SLIDE else mats)
        pressed_metal(col,tag,paints)
        bedding_fillet(col,tag,putty)
    edits,centres=fasteners(col,shared_parts)
    for tag,x,tilt in SPLICES: splice(col,tag,x,tilt,mats)
    splice_trim(col)
    deposits(col,centres)
    polished_lip(col)
    sill_bearing(col)
    access(col,paints)
    ports=taps(col)
    track,points,end_radii,track_mat=visor(col)
    blade,blade_mat,blade_geo=strake(col)
    # Apply local finishes only after all new geometry is complete.
    for tag,(pane,rim,seal,_,_) in shared_parts.items():
        reveal(pane)
        pts=rails[tag][0]
        if tag==SLIDE:
            pts,radii=fit_nicks(pts)
        replace_line(rim,pts,.004,4)
        if tag==SLIDE:
            rim.data.splines[0].points.foreach_set('radius',np.array(radii,dtype='f'))
        replace_line(seal,rails[tag][1],.0064)
        pane.data.materials[0]=panes[tag]
        rim.data.materials[0]=rings[tag]
        seal.data.materials[0]=gasket

    set_heads(edits)
    crown_heads(shared_parts)
    for ob,finish in ports+[(track,track_mat),(blade,blade_mat)]:
        ob.data.materials[0]=finish
    track.data.splines[0].points.foreach_set('co',np.array([(*p,1.) for p in points],dtype='f').ravel())
    track.data.splines[0].points.foreach_set('radius',end_radii)
    track.data.bevel_depth=.0039
    track.data.update_tag()
    finish_strake(blade,blade_geo)
