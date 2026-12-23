"""Restrained working page. Local coordinates in mm, +x inboard, +z up.
The whole assembly uses the lead's page frame. Contact at PAGE_PIN is in
hatch coordinates. Air is a bend of the sheet, including its printing.

Set the page response with AIR and tangent_rows(). The last few mm
carry a permanent dog-ear. level() owns the spaces between adjacent sheets.
To change the cues, see print_form() and the small alphabet in GLYPHS.
The working material uses a packed RGB mask (type, graphite, edge rub).
"""
from math import pi, sin, cos, sqrt, radians
import numpy as np
import bpy
from mathutils import Euler, Vector
import base
import shared

SEED = 1136
MM = .001
W, DEPTH, H = (d/MM for d in base.PAGE_SIZE)
X, Z = W*.5, H*.5
FRONT, REAR = -DEPTH*.5, DEPTH*.5
PITCH, THICK = .204, .192
TRANSLUCENCY = .078
# Five loose sheets. The centre under the strap is kept flat.
PAPERS = (('Ivory', 'D6D1BE'), ('Bone', 'B6AB90'),
          ('Pearl', 'B9B8AF'), ('Buff', 'B09E6D'))
LEAVES = 1 + len(PAPERS)
CARD = FRONT + LEAVES*PITCH
# x, z shift at the head, yaw in degrees, half-width trim, half-height trim
REGISTER = ((-1.03, .7, .14, .45, 1.02), (-.17, -.45, -.24, .71, 1.25),
            (.91, .51, -.65, .44, 1.17), (.96, -.41, .01, .68, .18))
# z, length along page, projection past sheet, radius, stock
TABS = ((21.7,21.,8.3,2.1,'Brick'),(-3.8,15.1,5.8,1.65,'Linen'))
# (coordinate of next station in mm, spans up to it). Spend the
# silhouette samples near the handled edge. Rear faces follow the same bed.
TOP_RES = (((-65,4),(-36,8),(-7,20),(27,10),(48,19),(61,22),(68,22)),
           ((-88,12),(-77,20),(-53,24),(6,53),(36,20),(59,13),(75,19),(88,7),(91.5,6)))
TURNED_RES = (((-63,4),(0,11),(45,8),(57,9),(65,10),(68,7)),
              ((-86,8),(-74,13),(-56,9),(-27,8),(17,14),(38,9),(54,6),(86,6),(91.5,5)))
SHEET_RES = (((-63,4),(0,11),(45,8),(57,6),(65,6),(68,5)),
             ((-87,5),(-62,7),(-27,8),(17,14),(38,9),(54,6),(86,6),(91.5,5)))
CARD_RES = (29,42)
BAND_RES = (132,20,24,13)
LAP = (42.3, 54.4)
LAP_STITCHES = (6, 5)
RIB_COUNT = 4
ROLLER_SEGMENTS = 36
SNAGS = ((54.3,3.7,.62),(56.2,2.4,.52),(63.7,3.1,.42))
TAB_RES = (27,43)
PRINT_RES = 12  # samples per mm on the working face
# frame, lift, follow-through. Travel continues outside the cut.
AIR = ((-12,.27,.15),(1,.16,.24),(11,.055,.08),(20,.28,.10),
       (30,.83,.55),(36,1.,.90),(40,.96,1.),(48,.52,.78),
       (57,.09,.24),(62,.0,.035),(72,.17,.12),(81,.12,.17),
       (92,.23,.13),(103,.55,.47),(108,.52,.61),(121,.075,.17),
       (128,.10,.07),(139,.23,.21),(151,.17,.25),(166,.26,.17),
       (186,.51,.49),(205,.09,.15),(221,.25,.23))


def m(p):
    return tuple(d*MM for d in p)


class Book(shared._Kit):
    def __init__(self):
        super().__init__('LEAF')
        self.collection = base.group('LEAF')
        self.frame = self.empty('Cradle',base.PAGE_CENTER,base.PAGE_ROT)
        self.frame.empty_display_size = .01
        self.pin = (Euler(base.PAGE_ROT).to_matrix().transposed() @
                    (Vector(base.PAGE_PIN)-Vector(base.PAGE_CENTER)))/MM
        self.rng = np.random.default_rng(SEED)
        self.stock = {}

    def _name(self,name):
        return self.prefix+'_'+name

    def block(self,name,loc,size,stock,r=.12,rot=(0,0,0)):
        return self.box(name,m(loc),m(size),self.stock[stock],self.frame,rot,r*MM)

    def roll(self,name,loc,r,h,stock,rot=(pi/2,0,0),bevel=.09,n=32):
        return self.cyl(name,m(loc),r*MM,h*MM,self.stock[stock],self.frame,
                        rot,n=n,bevel=bevel*MM)

    def draw(self,name,coords,faces,stock,smooth=True,r=0.):
        return self.mesh(name,np.asarray(coords)*MM,faces,self.stock[stock],
                         self.frame,smooth,r*MM)


def stocks(k):
    for name,tint in PAPERS:
        k.stock[name]=k.mat(name,tint,rough=.79,noise=1040,bump=.000016)
    for name,tint,metal,rough,freq,bump in (
        ('Working','A8A28E',0,.79,0,0), ('Edge','CBC3AE',0,.74,800,20),
        ('Reverse','C8C1AC',0,.82,0,0), ('Board','67604E',0,.72,565,29), ('Board edge','827761',0,.76,820,21),
        ('Brick','91533E',0,.56,610,14), ('Linen','BFB398',0,.69,810,16),
        ('Elastic','4D4D45',0,.69,1120,41), ('Grip','272526',0,.71,530,16),
        ('Steel','858882',.8,.36,430,16),('Clip','77817D',.49,.45,890,12),
        ('Binding','858170',0,.67,1880,23),('Thread','B4A688',0,.71,2210,14),
        ('Splice','595846',0,.67,1300,34),('Cut end','302E26',0,.78,612,29)):
        k.stock[name]=k.mat(name,tint,metal,rough,noise=freq,bump=bump*1e-6)
    for name in ('Working','Ivory','Bone','Pearl','Buff','Edge','Linen','Board'):
        p=k.stock[name].node_tree.nodes.get('Principled BSDF')
        p.inputs['Specular IOR Level'].default_value=.23


def rub_off(ob,weight,exposed):
    """Localized wear mask in the undeformed surface."""
    field=ob.data.attributes.new('LEAF_Handled','FLOAT','POINT')
    field.data.foreach_set('value',np.clip(weight,0.,1.).astype('f').ravel())
    mat=ob.data.materials[0]
    tree=mat.node_tree
    lk=tree.links.new
    attr=tree.nodes.new('ShaderNodeAttribute')
    attr.location=(-723,600)
    attr.attribute_name=field.name
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.location=(-276,545)
    mix.inputs[1].default_value=mat.diffuse_color
    mix.inputs[2].default_value=shared._rgba(exposed)
    lk(attr.outputs['Fac'],mix.inputs[0])
    lk(mix.outputs[0],tree.nodes.get('Principled BSDF').inputs['Base Color'])


def ramp(t):
    u=np.clip(t,0.,1.)
    return u*u*(3-2*u)


def gauss(x):
    return np.exp(-x*x)


def band_z(x):
    return 54.1 - .038*x - .45*np.sin(.039*x+.38) - .57*gauss((x-44.)/13)


def bed(x,z):
    """A little set in the board, flattening completely under the clamp."""
    free = ramp((band_z(x)-6-z)/56)
    # A shallow permanent return to the heel of the board.
    return free*(-1.14*np.sin((x+72)*.027)+.39*np.sin(z*.042+x*.023)
                 +1.14*ramp((x-56)/14)*ramp((10-z)/77))


def ridge(x,z):
    # Short compression creases coming out from under the spring foot
    u=x+23.6
    return .29*gauss((z-69.-.32*(u-14))/1.12)*gauss((u-15.)/7.) + \
           .20*gauss((z-68.+.48*(u+14))/.87)*gauss((u+13.)/5.7)


def hand(x,z):
    # Two thumb creases. A narrow peak where the pinch began, then two
    # shallower paths where the stock started to give either side of it.
    t=x-49.
    a=z+8.1-.54*t-.009*t*t+.59*np.sin(.31*t)
    b=z+34.+.88*t-.009*t*t-.61*np.sin(.38*t)
    pinch=.395*gauss(a/1.02)*gauss((t-5.)/13.)+.19*gauss((a-1.8)/4.6)*gauss(t/20.)
    pinch+=.14*gauss((a+1.91+.12*t)/.98)*gauss((t-1.)/6.9)
    pinch+=.26*gauss((a+1.03+.34*t)/1.54)*gauss((t-11.)/7.)
    heel=.46*gauss(b/1.04)*gauss((t-6.)/14.)*(1.-.47*gauss((t-9)/2.8))
    heel+=.44*gauss((b+1.3)/6.8)*gauss((t-8.)/19.)
    heel+=.29*gauss((b-2.96-.29*t)/1.94)*gauss((t-14.)/7.3)
    heel+=.24*gauss((b-4.+.21*t)/1.14)*gauss((t+.1)/5.8)
    return pinch+heel


def turn_set(x,z):
    # A page we keep turning back to. Hollow beside the tab, small buckles
    # towards the free corner. No displacement underneath the elastic.
    grip=ramp((x-50)/18)*ramp((39-z)/14)
    near=gauss((z-12)/16)*(.51+.19*np.cos(z*.55+.45*x))
    near+=.53*gauss((z-24.3-.69*(x-66))/1.8)
    near+=.59*gauss((z+14.+.52*(x-62))/7.8)
    near+=.25*gauss((z+34+.35*(x-68))/2.75)
    flex=.37*gauss((x-57.+.17*z)/3.)*gauss((z-17)/14.)
    flex+=.56*gauss((x-38.+.66*z)/14)*gauss((z-13)/25.)
    return near*grip+flex


def grid(nx,nz,hx,hz,r,seed):
    """Bottom-left first. Ease samples in toward the small corner radii."""
    def samples(n):
        if isinstance(n,int):
            t=np.linspace(-1,1,n+1)
            return .23*t+.77*np.sin(t*pi/2)
        extent=n[-1][0]
        pts=[-extent]
        for at,steps in n:
            pts.extend(np.linspace(pts[-1],at,steps+1)[1:])
        return np.array(pts)/extent
    u,v=np.meshgrid(samples(nx),samples(nz))
    x,z=u*hx,v*hz
    # Map the four outer squares onto quarters of a disk.
    a,b=np.maximum(0.,np.abs(x)-hx+r),np.maximum(0.,np.abs(z)-hz+r)
    x=x+np.sign(x)*a*(np.sqrt(1.-.5*(b/r)**2)-1.)
    z=z+np.sign(z)*b*(np.sqrt(1.-.5*(a/r)**2)-1.)
    x+=u**12*(.055*np.sin(z*.34+seed)+.033*np.sin(z*1.02+seed*4))
    z+=v**12*(.062*np.sin(x*.24+seed)+.027*np.cos(x*.93+seed*3))
    return x,z,u,v


def surface(k,name,xyz,stock,thick,edge=None,uv=None,opening=None,closed=False):
    """Keep the front surface exact. Solidify inward after key deformation."""
    h,w=xyz.shape[:2]
    ids=np.arange(h*w,dtype=np.int32).reshape(h,w)
    if closed:
        ids=np.concatenate([ids,ids[:,:1]],axis=1)
    face=ids[:-1,:-1].ravel()
    nxt=ids[:-1,1:].ravel()
    faces=np.stack([face,nxt,nxt+w,face+w],axis=1)
    if opening is not None:
        aperture=opening.ravel()[faces].all(axis=1)
        faces=faces[~aperture]
        used,ix=np.unique(faces.ravel(),return_inverse=True)
        xyz=xyz.reshape(-1,3)[used]
        faces=ix.reshape(-1,4)
    ob=k.draw(name,xyz.reshape(-1,3),faces,stock)
    mesh=ob.data
    if uv is not None:
        loop_uv=mesh.uv_layers.new(name='LEAF_Press')
        tex=uv.reshape(-1,2)[faces.ravel()].astype('f')
        loop_uv.data.foreach_set('uv',tex.ravel())
    sol=ob.modifiers.new('LEAF_Caliper','SOLIDIFY')
    sol.thickness=thick*MM
    sol.offset=-1
    sol.use_quality_normals=True
    if edge:
        mesh.materials.append(k.stock[edge])
        sol.material_offset_rim=1
        if uv is not None and stock=='Working':
            mesh.materials.append(k.stock['Reverse'])
            sol.material_offset=2
    return ob


def card(k):
    x,z,*_=grid(*CARD_RES,X-.5,Z-.75,3.1,2)
    return surface(k,'Fibre board',np.stack([x,CARD+bed(x,z),z],-1),
                   'Board',REAR-CARD,'Board edge')


def level(x,z,number):
    """Air between leaves. Local extra separation at glued index flags.
    numbering from 0 = working face to 5 = face of stiff backing."""
    free=ramp((band_z(x)-7-z)/103.)
    y=FRONT+PITCH*number+bed(x,z)
    for i in range(number,LEAVES):
        edge=ramp((x-42)/27)
        pocket=(.26+.115*np.sin(x*.071+z*.035+i*1.48)+
                (.11+.48*edge)*(.81+.38*np.sin(i*2.6+z*.068)))
        y-=free*pocket
        if i in (1,3):
            z0,length,*_=TABS[(i-1)//2]
            y-=.245*ramp((x-X+18)/8)*ramp((length*.5+8.-abs(z-z0))/7)
    return y


def lower_rules(ob,x,z):
    """Only a sliver of the ruled margin on the following leaf is revealed."""
    mesh=ob.data
    # Distance to the right/bottom margin and the last blank entries.
    cols=mesh.attributes.new('LEAF_Margin','FLOAT_VECTOR','POINT')
    coords=np.stack([x-63.7,z+82.9,z+75.1],axis=-1)
    cols.data.foreach_set('vector',coords.astype('f').ravel())
    mat=mesh.materials[0]
    tree=mat.node_tree
    lk=tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    src=node('Attribute',-1520,590)
    src.attribute_name=cols.name
    xyz=node('SeparateXYZ',-1290,590)
    lk(src.outputs['Vector'],xyz.inputs[0])
    def math(op,x,y,v,w=0.):
        n=node('Math',x,y)
        n.operation=op
        lk(v,n.inputs[0])
        if isinstance(w,bpy.types.NodeSocket):
            lk(w,n.inputs[1])
        else:
            n.inputs[1].default_value=w
        return n.outputs[0]
    h,r,t=xyz.outputs[:3]
    right=math('ABSOLUTE',-1100,755,h)
    bottom=math('ABSOLUTE',-1100,563,r)
    line=math('ABSOLUTE',-1100,356,t)
    line=math('MULTIPLY',-945,356,line,1.28)
    distance=math('MINIMUM',-935,691,right,bottom)
    distance=math('MINIMUM',-770,673,distance,line)
    distance=math('MAXIMUM',-605,673,distance,h)
    gap=math('MULTIPLY',-786,420,r,-1)
    distance=math('MAXIMUM',-440,673,distance,gap)
    mask=math('LESS_THAN',-260,673,distance,.19)
    mix=node('MixRGB',-92,670)
    mix.inputs[1].default_value=mat.diffuse_color
    mix.inputs[2].default_value=shared._rgba('46473F')
    lk(mask,mix.inputs[0])
    # Rub at the edge of the ruled stock.
    edge=mesh.attributes.new('LEAF_Dusted','FLOAT','POINT')
    m=ramp((x-62.)/5.5)*(.43+.18*np.sin(z*.196+.21*x))+.17*ramp((-86.-z)/4.)
    edge.data.foreach_set('value',m.astype('f').ravel())
    dull=node('Attribute',-508,995)
    dull.attribute_name=edge.name
    tinted=node('MixRGB',127,812)
    lk(dull.outputs['Fac'],tinted.inputs[0])
    lk(mix.outputs[0],tinted.inputs[1])
    tinted.inputs[2].default_value=shared._rgba('736349')
    lk(tinted.outputs[0],tree.nodes.get('Principled BSDF').inputs['Base Color'])


def leaf(k,number,stock):
    dx,dz,yaw,tw,th=REGISTER[number-1]
    x,z,u,v=grid(*(TURNED_RES if number==1 else SHEET_RES),X-tw,Z-th,1.76,number+2)
    before=x,z
    x,z=x+dx+(z-35)*radians(yaw),z+dz-x*radians(yaw)
    y=level(x,z,number)
    if number==1:
        # The next corner still has a slight crook from being paged.
        margin=x-.21*(z+65)
        y-=2.44*ramp((margin-47)/13)*ramp((-z-25)/41)*(1-ramp((margin-60)/12))
        y-=.94*ramp((x-60)/7)*gauss((z+78)/16.)
        y-=.41*gauss((x-64.3+.27*(z+80))/2.2)*gauss((z+80)/9)
        # One older shallow fold, with the short grain across the corner.
        # The leaf beneath is exposed at the foot even at rest.
        z+=ramp((x-58)/8)*ramp((-z-83)/7)*.81
        d=.72*(x-62.3)-.694*(z+85.2)
        y-=.37*gauss((d+.9)/.87)*gauss((x-62.)/5.)
        roll=np.maximum(0.,d+.5)
        theta=.87*ramp(roll/6.4)
        y-=roll*.43*np.sin(theta)
        pull=roll*.38*(1.-np.cos(theta))
        x-=pull*.72
        z+=pull*.694
    elif number==2:
        y-=.48*ramp((x-58.)/9.)*gauss((z+81.)/15.)
        y-=.55*gauss((x-64.-.5*(z+86.))/2.8)*gauss((z+85.)/6.5)
        z+=.48*ramp((-z-85.)/5.)*gauss((x-56.)/10.5)
        x-=ramp((x-63.)/4.)*(.26*gauss((z+65)/6)+.67*ramp((-z-84.)/6.))
    elif number==3:
        y-=.41*gauss((x-63.5)/2.1)*ramp((-z-52)/24)
        x-=ramp((x-64.)/4.)*(.42*gauss((z+59)/11)+2.3*ramp((-z-80.)/9.))
    ob=surface(k,'Leaf %d'%number,np.stack([x,y,z],-1),stock,THICK,'Edge')
    if number==1:
        lower_rules(ob,*before)
        # Drag on the sheet below is delayed and very much weaker than
        # the lift of the top leaf. Load is felt first where a corner is free.
        rest=np.stack((x,y,z),axis=-1)
        wake=ramp((x-28.)/37.)*ramp((-z-27.)/59.)
        twist=gauss((d-2.4)/5.)*wake
        shift=np.stack((-.39*wake-.47*twist,-1.33*wake-.36*twist,
                         .23*wake+.27*twist),axis=-1)
        ob.shape_key_add(name='LEAF_Underleaf at rest')
        ob.data.shape_keys.name='LEAF_Underleaf lift'
        catch=ob.shape_key_add(name='LEAF_Slipstream',from_mix=False)
        catch.data.foreach_set('co',((rest+shift)*MM).astype('f').ravel())
        for f,a,b in AIR:
            catch.value=.3*a+.7*b
            catch.keyframe_insert('value',frame=f+5)
        ob.data.shape_keys.animation_data.action.name='LEAF_Air between leaves'
    elif number==2:
        rub_off(ob,.31*ramp((x-62.)/5.5)*(.7+.26*np.cos(z*.48)),'786953')
    return ob


def stock_face(x,z):
    marks=hand(x,z)+turn_set(x,z)
    # Drag from the lower edge of the webbing. Creases stop at the band.
    side=x-53.
    lower=band_z(x)-z-5.55
    above=z-band_z(x)-5.5
    crown=.44*gauss((side+2.2-.44*lower)/2.1)*gauss((lower-3.8)/6.)
    crown+=.31*gauss((side-6.1+.29*lower)/1.86)*gauss((lower-5.8)/4.7)
    crimp=crown*ramp(lower/3.8)
    # At the foot of the restraint the thin top sheet bridges the step
    # over the glued tab. Leave clearance for the coarser leaf beneath.
    shoulder=TABS[0][0]+TABS[0][1]*.5+6.
    crimp+=.122*gauss((z-shoulder)/3.6)*ramp((x-50.)/11.)*ramp(lower/3.)
    crimp+=.32*gauss((side-1.1-.32*above)/1.9)*gauss((above-7.)/6.)*ramp(above/3.)
    # The top of the sheet has started to free itself at the right corner.
    crimp+=ramp((z-64.)/26.)*(.29+.52*gauss((x-56.)/9.4))*ramp((x-32.)/21.)
    # The exposed head has a slight set from sliding under the band.
    crimp+=.48*gauss((z-85.+.71*(x-63.))/1.92)*ramp((x-49.)/17.)
    crimp+=.36*ramp((z-78.)/13.)*ramp((x-53.)/14.)
    return level(x,z,0)-ridge(x,z)-marks*ramp((band_z(x)-6-z)/8)-crimp


def tangent_rows(x,z):
    """Trace the free paper along its bend direction in half-mm steps.
    Each row starts flat on the stack. Include old handling marks *before*
    computing tangent changes, so that they turn with the sheet."""
    nz=.43
    nx=sqrt(1-nz*nz)
    d=nx*(x-X)+nz*(43.-z)
    cut=d>0
    # Form the rest, lift and trailing angle fields once. The six keyed
    # samples then only need to integrate the tangent of each bent strip.
    d=d[cut,None].astype('f')
    u,v=x[cut,None].astype('f'),z[cut,None].astype('f')
    s=d*np.linspace(0,1,126,dtype='f')
    before=d-s
    y=stock_face(u-nx*before,v+nz*before)
    t=(s[:,1:]+s[:,:-1])*.5
    bow=(1-np.exp(-t/15))**1.85
    tip=ramp((t-18)/30)
    along=nz*(u-X)+nx*(v+Z)
    # A permanent ridge opens a little when the leaf rises.
    hollow=gauss((t-41.2+.028*along)/2.34)
    crease=t+.038*along-.13*np.sin(along*.33)-.34*gauss((along-14.)/3.1)
    turn=ramp((crease-46.1)/3.45)
    cuff=ramp((crease-47.55)/6.2)
    # Traces of broken fibres followed by a flatter triangular return.
    rest=.16*bow+.042*tip-.27*hollow
    rest+=.16*gauss((crease-43.86)/1.06)*gauss((along-9.)/11.)
    rest+=2.13*turn+(.73+.125*np.sin(.24*along))*cuff
    rest+=.14*ramp((crease-51.)/4.4)*np.sin(.71*along+.2*t)
    rest+=.19*gauss((crease-53.85)/.91)*gauss((along-5.)/5.3)
    leading=.414*bow+.07*hollow
    trailing=.155*tip+.13*turn+.076*cuff
    return (nx,nz,cut,np.diff(s),np.diff(y),y[:,0].copy(),stock_face(x,z),
            rest,leading,trailing)


def bend(x,z,lift,follow,rows):
    """Integrate rotated tangent vectors. Last few mm stay turned back."""
    nx,nz,cut,ds,dy,start,flat,rest,leading,trailing=rows
    angle=rest+lift*leading+follow*trailing
    ca,sa=np.cos(angle),np.sin(angle)
    change=np.sum(ds*(ca-1.)+dy*sa,axis=1)
    face=flat.copy()
    face[cut]=start+np.sum(dy*ca-ds*sa,axis=1)
    x,z=x.copy(),z.copy()
    x[cut]+=nx*change
    z[cut]-=nz*change
    return np.stack([x,face,z],axis=-1)


def page(k):
    x,z,u,v=grid(*TOP_RES,X,Z,1.85,9.)
    x-=ramp((x-56)/12)*(.32*gauss((z-12)/5.1)+.47*gauss((z-23.)/1.53))
    x-=ramp((x-59)/9)*(.46*gauss((z-33)/8)+.45*gauss((z+29.)/6.2))
    x-=u**14*(.63*gauss((z+16.)/3.1)+.35*gauss((z+41.6)/2.7)+.41*gauss((z+50.)/2.2))
    x-=u**14*(.69*gauss((z+81)/3.4)+.27*gauss((z+71.)/1.7)+.79*gauss((z+87.9)/1.4))
    z+=v**14*(.56*gauss((x-60)/3)-.21*gauss((x-46)/6)+.24*gauss((x-64.8)/1.3))
    # Worn bottom edge. A few bent fibres and the shallow, curved set
    # between where the page was pinched and where it bears on the pile.
    z+=ramp((-z-81)/10)*(.37*gauss((x-32.)/9.)-.48*gauss((x-53.)/7.))
    z+=ramp((-z-86)/5)*(.41*gauss((x-63.)/1.1)+.35*gauss((x-49.5)/1.27))
    x-=ramp((x-63.)/5.)*(.67*gauss((z+86.2)/.68)+.48*gauss((z+88.6)/.54))
    z-=ramp((z-84.)/7.)*(.68*gauss((x-65.)/2.8)+.34*gauss((x-59.)/1.38))
    uv=np.stack([.5+x/W,.5+z/H],-1)
    rows=tangent_rows(x,z)
    rest=bend(x,z,0.,0.,rows)
    ob=surface(k,'Page',rest,'Working',THICK,'Edge',uv)
    # The rear of the fold is unprinted, with warm buffing on the
    # torn cut and one finger rub near the tip. No world-space mapping.
    reverse=ob.data.materials[2]
    worn=ob.data.attributes.new('LEAF_Reverse rub','FLOAT','POINT')
    wear=.29*gauss((x-67.7)/1.1)+.44*gauss((z+Z)/1.17)
    wear+=.36*gauss((z+86.-1.3*(x-64.))/1.6)*gauss((x-65.)/4.5)
    wear+=.12*gauss((z+89.)/2.3)*gauss((x-63.)/5.)
    wear*=np.random.default_rng(SEED+8).uniform(.62,1.37,x.shape)
    worn.data.foreach_set('value',np.clip(wear,0,1).astype('f').ravel())
    g=reverse.node_tree
    src=g.nodes.new('ShaderNodeAttribute')
    src.location=(-525,194)
    src.attribute_name=worn.name
    mix=g.nodes.new('ShaderNodeMixRGB')
    mix.location=(-278,158)
    mix.inputs[1].default_value=reverse.diffuse_color
    mix.inputs[2].default_value=shared._rgba('7D7055')
    g.links.new(src.outputs['Fac'],mix.inputs[0])
    g.links.new(mix.outputs[0],g.nodes.get('Principled BSDF').inputs['Base Color'])
    ob.shape_key_add(name='LEAF_Rest')
    keys=ob.data.shape_keys
    keys.name='LEAF_Paper bend'
    # Bivariate approximation with geometric corrections to keep arc length.
    first=bend(x,z,1.,0.,rows)-rest
    last=bend(x,z,0.,1.,rows)-rest
    shapes=(first,last,bend(x,z,1.,1.,rows)-rest-first-last,
            4*(bend(x,z,.5,0.,rows)-rest-.5*first),
            4*(bend(x,z,0.,.5,rows)-rest-.5*last))
    for i,(name,delta) in enumerate(zip(('Lift','Curl','Overlap','Bow','Return'),shapes)):
        key=ob.shape_key_add(name='LEAF_'+name,from_mix=False)
        key.data.foreach_set('co',((rest+delta)*MM).astype('f').ravel())
        for frame,a,b in AIR:
            key.value=(a,b,a*b,a*(1-a),b*(1-b))[i]
            key.keyframe_insert('value',frame=frame)
    keys.animation_data.action.name='LEAF_Air through cabin'
    return ob


def strap(k):
    # Outer surface of a stretched loop, including the side and rear returns.
    rx,lx=68.1,-68.5
    r=3.06
    front,right,back,left=BAND_RES
    path=[]
    for t in np.linspace(0,1,front,endpoint=False):
        path.append((lx+t*(rx-lx),-r,-pi/2))
    for a in np.linspace(-pi/2,pi/2,right,endpoint=False):
        path.append((rx+r*cos(a),r*sin(a),a))
    for t in np.linspace(0,1,back,endpoint=False):
        path.append((rx-t*(rx-lx),r,pi/2))
    for a in np.linspace(pi/2,1.5*pi,left,endpoint=False):
        path.append((lx+r*cos(a),r*sin(a),a))
    x,y,a=np.array(path).T[:,None,:]
    v=np.linspace(-1,1,23)[:,None]
    # The cloth narrows under tension, then puckers at its two stitch rows.
    z=band_z(x)+v*(5.31+.13*np.sin(.216*x+v)+.19*np.sin(.09*x+2*v))
    z+=.68*gauss((x-57)/8)*ramp((v+.38)/1.4)
    z-=.51*v*gauss((x-51 +1.34*v)/2.4)+.35*v*gauss((x-44.+.61*v)/1.81)
    z+=.26*v*gauss((x-47.)/3.)
    z-=.37*v*ramp((x-65.)/4.)
    z-=.49*gauss((x-54.-v)/4.4)*ramp((.21-v)/1.2)
    z+=.35*gauss((x-33.+2*v)/8.3)*v
    h=.049*np.sin(13*v+.019*x+.28*np.sin(x*.152))+.18*gauss((np.abs(v)-.84)/.109)
    h+=.094*gauss((x-52.)/17)*np.sin(.71*x+2.22*v)
    h+=.09*gauss((x-9.)/20.)*np.cos(.48*x-2.81*v)
    h+=.24*gauss((x-40.+v)/1.48)+.31*gauss((x-56.-1.1*v)/1.48)
    h+=.19*gauss((x-64.)/2.1)*ramp((.24-v)/.75)
    xyz=np.stack([x+h*np.cos(a),y+h*np.sin(a),z],axis=-1)
    ob=surface(k,'Band',xyz,'Elastic',1.11,closed=True)
    edge=gauss((abs(v)-.85)/.112)
    rub=gauss((x-59-v*2)/9)*(.17+.59*gauss((v-.42)/.4)+.26*edge)
    bleed=.23*edge+.046*np.sin(v*14+.11*np.cos(x*.16))+.07
    # Slight variations in the width of the ribbing under tension.
    bleed+=.094*np.sin(2.64*x+1.53*v+.86*np.cos(.64*x))*gauss(v/.83)
    bleed+=.13*gauss((x-7+3*v)/11)
    rs=k.rng.uniform(.55,1.15,xyz.shape[:2])
    rub_off(ob,(rub+bleed)*rs,'99937F')
    p=k.stock['Elastic'].node_tree.nodes.get('Principled BSDF')
    p.inputs['Sheen Weight'].default_value=.16
    p.inputs['Sheen Tint'].default_value=shared._rgba('8A8479')
    p.inputs['Sheen Roughness'].default_value=.46
    weave(ob,xyz)
    binding(k,xyz,a)
    splice(k,xyz[:,:front])
    return ob


def splice(k,band):
    """The compressed overlap of the band, pierced in two rows."""
    a,b=LAP
    v=np.linspace(-1.,1.,len(band))[:,None]
    t=np.linspace(0.,1.,29)[None,:]
    x=a+(b-a)*t-v*(.62+.69*t)+.11*np.sin(v*10+1.4*t)
    def along(i):
        return np.array([np.interp(u,strip[:,0],strip[:,i])
                         for u,strip in zip(x,band)])
    z=along(2)+.12*v*np.cos(4.*t)+.085*np.sin(12*t-v)
    z-=.32*gauss((t-.54)/.23)*ramp((.4-v)/1.4)
    z+=.51*gauss((t-.34)/.32)*ramp((v+.04)/1.04)
    pierced=gauss((t-.15)/.085)+gauss((t-.85)/.08)
    y=along(1)-.83+.27*pierced+.085*np.sin(4.7*t+5.2*v)
    y-=.62*gauss((t-.99)/.1)*ramp((v+.36)/1.31)
    y-=.39*gauss((t-.41+.19*v)/.24)*(.8+.2*np.sin(v*4))
    xyz=np.stack([x,y,z],axis=-1)
    ob=surface(k,'Band splice',xyz,'Splice',.95,'Cut end')
    edge=gauss((abs(v)-.85)/.14)+.7*gauss((t-.99)/.1)
    rub_off(ob,(.28*edge+.24*gauss((v-.41+.34*t)/.45))*
            k.rng.uniform(.22,1.7,x.shape),'998F72')
    weave(ob,xyz)
    darn(k,xyz)
    for j,count in enumerate(LAP_STITCHES):
        # Short slanted passes. Both ends go into the webbing.
        strip=xyz[:,4 if not j else -5]
        for i in range(count):
            q=np.linspace(0,1,7)
            u=.08+.84*(i+q)/count
            u=u if not j else 1.-u
            pts=np.array([np.interp(u,(v[:,0]+1)*.5,c) for c in strip.T]).T
            pts[:,0]+=(q-.5)*(.47+.21*sin(2*i+j))
            pts[:,1]+=.24-.48*np.sin(q*pi)
            thread=k.tube('Lock stitch',pts*MM,.21*MM,k.stock['Thread'],k.frame)
            thread.data.use_fill_caps=False  # both ends buried


def darn(k,xyz):
    """Pull two slanted runs through the splice and lift a few broken ends
    where the thumb brushed the cut end. All threads begin in the cloth."""
    rng=np.random.default_rng(SEED+19)
    def sample(u,v):
        row=np.clip(v,0.,1.)*(xyz.shape[0]-1)
        col=np.clip(u,0.,1.)*(xyz.shape[1]-1)
        i=np.minimum(row.astype(int),xyz.shape[0]-2)
        j=np.minimum(col.astype(int),xyz.shape[1]-2)
        a,b=(col-j)[:,None],(row-i)[:,None]
        return (xyz[i,j]*(1-a)+xyz[i,j+1]*a)*(1-b)+(xyz[i+1,j]*(1-a)+xyz[i+1,j+1]*a)*b

    for j in (0,1):
        for i in range(5):
            q=np.linspace(0.,1.,7)
            t=(i+q)/5.
            u=.16+.69*t
            v=.14+.72*t+.027*np.sin(t*6.)
            pts=sample(u,1.-v if j else v)
            pts[:,1]+=.18-.41*np.sin(q*pi)
            pts[:,2]+=.078*np.sin(q*pi)*(-1)**i
            k.tube('Slant stitch',pts*MM,rng.uniform(.137,.17)*MM,
                   k.stock['Thread'],k.frame).data.use_fill_caps=False

    # Short loops and single ends, clustered where the fabric is abraded.
    for j,v in enumerate((.02,.07,.087,.23,.315,.78,.81,.87,.97)):
        u=rng.uniform(.88,.99)
        p=sample(np.array([u]),np.array([v]))[0]
        t=np.linspace(0.,1.,14)
        loop=np.sin(pi*t)
        free=j in (0,1,5,7,8)
        side=1. if v>.5 else -1.
        rise=rng.uniform(.75,2.34)
        length=rng.uniform(1.8,4.5)
        dx=length*t + .27*np.sin(pi*3*t)
        dy=.25-loop*rng.uniform(.72,1.5)
        dz=loop*side*rise+.33*np.sin(pi*3*t)
        if free:
            dy-=t*.83
            dz+=t*t*side*rise
        else:
            dx=dx*.32+1.02*loop
            dz+=.52*t
        strand=np.stack((dx,dy,dz),axis=-1)+p
        thread=k.tube('Caught end',strand*MM,rng.uniform(.069,.127)*MM,
                      k.stock['Binding' if j%3 else 'Thread'],k.frame)
        if free:
            for i,pt in enumerate(thread.data.splines[0].points):
                pt.radius=1.-.75*t[i]**2


def weave(ob,xyz):
    # The warp and weft follow the loop and the pull on its right edge.
    mat=ob.data.materials[0]
    tree=mat.node_tree
    lk=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    ds=np.linalg.norm(np.diff(xyz,axis=1,prepend=xyz[:,:1]),axis=2)
    cross=np.cumsum(ds,axis=1)
    along=xyz[:,:,2]-xyz[:1,:,2]
    def thread(field,val,x,y):
        att=ob.data.attributes.new('LEAF_'+field,'FLOAT','POINT')
        att.data.foreach_set('value',val.astype('f').ravel())
        node=tree.nodes.new('ShaderNodeAttribute')
        node.location=(x,y)
        node.attribute_name=att.name
        n=tree.nodes.new('ShaderNodeMath')
        n.operation='SINE'
        n.location=(x+235,y)
        lk(node.outputs['Fac'],n.inputs[0])
        return n.outputs[0]
    warp=thread('Warp',along*12.6+.24*np.sin(cross*.6),-1230,-500)
    weft=thread('Weft',cross*7.4+along*1.8,-1230,-765)
    n=tree.nodes.new('ShaderNodeMath')
    n.operation='MULTIPLY_ADD'
    n.location=(-770,-605)
    lk(warp,n.inputs[0])
    lk(weft,n.inputs[1])
    n.inputs[2].default_value=1
    b=tree.nodes.new('ShaderNodeBump')
    b.location=(-280,-512)
    b.inputs['Strength'].default_value=.46
    b.inputs['Distance'].default_value=.000057
    lk(n.outputs[0],b.inputs['Height'])
    lk(p.inputs['Normal'].links[0].from_socket,b.inputs['Normal'])
    lk(b.outputs[0],p.inputs['Normal'])
    mix=tree.nodes.new('ShaderNodeMixRGB')
    mix.location=(-63,554)
    mix.blend_type='MULTIPLY'
    mix.inputs[0].default_value=.32
    lk(p.inputs['Base Color'].links[0].from_socket,mix.inputs[1])
    lk(n.outputs[0],mix.inputs[2])
    lk(mix.outputs[0],p.inputs['Base Color'])


def binding(k,xyz,a):
    # Continuous round locking yarn with a small snag high on the return.
    outward=np.stack((np.cos(a[0]),np.sin(a[0]),np.zeros_like(a[0])),-1)
    for row in (2,-3):
        pts=xyz[row]+outward*.073
        pts[:,2]+=k.rng.normal(0,.059,len(pts))
        k.tube('Selvedge',pts*MM,.179*MM,k.stock['Binding'],k.frame,cyclic=True)
    side=xyz[-3,:BAND_RES[0]]
    for j,(x0,w,depth) in enumerate(SNAGS):
        x=np.linspace(x0,x0+w,10)
        arc=np.sin(np.linspace(0,pi,10))
        y=np.interp(x,side[:,0],side[:,1])+.18-(depth+.15)*arc
        z=np.interp(x,side[:,0],side[:,2])+arc*(.97 if j==1 else -.86)
        thread=k.tube('Scuff thread',np.stack((x,y,z),-1)*MM,
                      (.097 if j else .131)*MM,k.stock['Thread'],k.frame)
        thread.data.use_fill_caps=False


def tab(k,index):
    z0,height,width,r,stock=TABS[index]
    x,z,u,_=grid(*TAB_RES,(width+9)*.5,height*.5,r,22+index)
    # Use the cut outline for bending, including the corner tangent.
    v=z/(height*.5)
    x+=X+(width-9)*.5
    # Cut at slightly different angles. The red index has been bent under
    # and worn through at the corner that the crew would thumb first.
    end=ramp((x-X-width*.12)/(width*.91))
    if not index:
        x-=end*(1.57*ramp((-v-.53)/.46)+.38*gauss((v-.42)/.26))
        x-=end*.22*gauss((v+.15)/.078)
        z-=.76*end*ramp((v-.54)/.46)
    else:
        z-=.83*end*ramp((v+.08)/.94)
        x-=.31*end*ramp((-v-.47)/.48)
    # Coordinates for the keyed index before it was bent. The ink faces
    # up the page and is registered to the edge of the applied label.
    center=X+width*(.565 if index else .51)
    uv=np.stack((.5+z/24.,.5-(x-center)/22.),-1)
    z+=z0+(x-X)*(.057 if not index else -.092)
    y=level(x,z,1+2*index)+THICK-.053
    out=ramp((x-X-.65)/(width-.5))
    y+=out*(.59+.59*np.sin(v*2.71+index*2.9))
    y+=end*(.71*gauss((v-.65)/.51)-.38*gauss((v+.55)/.34))
    if not index:
        y+=end*(.42*gauss((v-.52*u-.21)/.21)-.47*gauss((v+.54*u-.36)/.22))
        y+=.62*ramp((u-.67)/.34)*gauss((v+.28)/.31)
    else:
        # Lower index bends forward at one end, turning the cut lip
        # into the light. The embedded adhesive tongue remains flat.
        y-=end*(.53+.96*gauss((v-.58)/.36))+.34*out*gauss((v-.64*u+.11)/.21)
        x-=.23*end*gauss((v-.29)/.11)+.38*end*ramp((v-.59)/.4)
        z+=.46*end*gauss((v+.96)/.24)
    ob=surface(k,'Tab '+stock,np.stack([x,y,z],-1),stock,.172,'Edge',uv)
    if not index:
        edge=gauss((u-1.)/.111)*(.5+.36*np.sin(v*5))
        edge+=.61*gauss((abs(v)-1.)/.086)*ramp((u+.34)/.8)
        wear=.79*gauss((u-.79)/.25)*gauss((v-.72-u*.085)/.17)
        wear+=.5*gauss((u-.94)/.2)*gauss((v+.12)/.11)
        wear+=.31*gauss((u-.73)/.21)*gauss((v+.44-u*.28)/.042)
        streak=.29*gauss((v+.84-.43*u)/.04)*gauss((u-.67)/.17)
        rub_off(ob,(wear+edge+streak)*k.rng.uniform(.06,1.38,u.shape),'CAB797')
    else:
        nick=.53*gauss((v+.31-.39*u)/.115)*gauss((u-.66)/.36)
        nick+=.54*gauss((u-1.)/.125)*gauss((v+.54)/.32)
        nick+=.21*end*ramp((v-.65)/.31)
        rub_off(ob,nick*k.rng.uniform(.41,1.27,u.shape),'564633')
    # Small index strikes, partially worn away.
    index_ink(ob,index)
    return ob


def index_ink(ob,index):
    p=Press(np.random.default_rng(SEED+index),24,22)
    word='NAV' if index else 'CABIN'
    h=2.75 if index else 2.91
    p.type(word,-.5*h*(len(word)*1.01-.31),-.5*h,h,1.02 if index else .87)
    rows,cols=p.ink.shape
    x=np.linspace(-12.,12.,cols)[None,:]
    z=np.linspace(-11.,11.,rows)[:,None]
    scuff=1.-.47*gauss((z-.6+.21*x)/.17)*gauss((x-2.)/2.8)-.32*gauss((x-3.)/1.5)
    alpha=p.ink*scuff*p.rng.uniform(.7,1.14,p.ink.shape)
    layer=np.ones((rows,cols,4),'f')
    layer[:,:,:3]=alpha[:,:,None]
    img=bpy.data.images.new('LEAF_Index '+word,cols,rows,alpha=False)
    img.colorspace_settings.name='Non-Color'
    img.pixels.foreach_set(layer.ravel())
    img.pack()
    nt=ob.data.materials[0].node_tree
    tx=nt.nodes.new('ShaderNodeTexImage')
    tx.location=(-690,-325)
    tx.extension='CLIP'
    tx.image=img
    uv=nt.nodes.new('ShaderNodeTexCoord')
    uv.location=(-978,-337)
    nt.links.new(uv.outputs['UV'],tx.inputs[0])
    ink=nt.nodes.new('ShaderNodeMixRGB')
    ink.location=(-32,496)
    c=nt.nodes.get('Principled BSDF').inputs['Base Color']
    nt.links.new(tx.outputs['Color'],ink.inputs[0])
    nt.links.new(c.links[0].from_socket,ink.inputs[1])
    ink.inputs[2].default_value=shared._rgba('2F2B27' if index else 'C3B89F')
    nt.links.new(ink.outputs[0],c)


def folded_strip(k,c):
    # Stamped spring steel, hemmed back around a narrow check rod.
    yz=[(2.91,63.9),(2.91,68.),(2.91,82.),(2.91,90.)]
    for a in np.linspace(0,pi,23)[1:]:
        yz.append((-3.12+6.03*cos(a),90.+6.03*sin(a)))
    neck=len(yz)
    zs=[87,85,83.4,82.3,81.7,81.4,81.1,80.7,80,79.23,78.5,77.90,77,
        76.45,76.05,75.9,75.58,75.25,74.7,74.1,73.4,72,71,69.]
    # The profile closes against the shoe. Keep the front and rear jaws apart.
    ys=np.interp(zs,[69.,71.,73.,78.,81.,84.,87.],
                    [-3.55,-3.78,-4.4,-6.9,-8.1,-8.8,-9.1])
    yz.extend(zip(ys,zs))
    yz.extend([(-3.90,67.9),(-5.1,67.15),(-6.,67.1),(-6.8,67.55),(-7.27,68.35)])
    half=np.array([1.,2.,3.,4.2,5.,5.45,5.8,6.1,6.36,6.7,7.2,7.9,8.43,8.88,9.3,9.83,10.53,11.34,12.9])
    x=np.r_[-half[::-1],0.,half][None,:]
    y,z=np.array(yz).T[:,:,None]
    front=np.arange(len(y))[:,None]>=neck
    # Ease a rectangular hole to rounded ends. The indented flange and
    # two raised beads give the thin pressing stiffness across the opening.
    a,b=np.abs(x)/6.1,abs(z-78.5)/2.6
    metric=np.maximum(a,b)
    hole=(metric<=1.00001)&front
    q=1.-metric/np.maximum(1.e-4,(a**3.2+b**3.2)**(1/3.2))
    q=q*front*gauss((metric-1.)/.35)
    lip=.123*gauss((metric-1.)/.34)
    rib=.91*gauss((abs(x)-9.27)/1.12)*ramp((z-70.)/4.6)*ramp((86.-z)/3.9)
    spread=2.62*ramp((86-z)/17)*ramp((abs(x)-10.5)/2.4)
    strip=np.stack([c+x*(1-q)+np.sign(x)*spread,
                    y+front*(lip-rib+.48*(z-78.5)*q),
                    z-(z-78.5)*q],axis=-1)
    ob=surface(k,'Folded spring',strip,'Clip',.76,'Steel',opening=hole)
    k._bevel(ob,.000046)
    ob.modifiers[-1].angle_limit=.9


def jaw_roll(k,c):
    # Satin pin rolled into the hem. Turned feet, a dull patch where
    # a thumb pushes and a short polished run just off the middle.
    shoulders=[(11.42,1.32),(11.57,1.29),(11.64,1.16),(11.72,1.12),
               (12.22,1.12),(12.28,1.16),(12.36,1.27),(12.45,1.30),
               (14.81,1.30),(14.92,1.28),(15.04,1.20),(15.10,1.08)]
    section=[(-x,r) for x,r in reversed(shoulders)]
    for x in np.linspace(-11.,11.,41):
        section.append((x,1.32-.021*gauss((x-4.)/3.2)))
    section+=shoulders
    n=ROLLER_SEGMENTS
    x,r=np.array(section).T[:,:,None]
    a=(2*pi/n)*np.arange(n)[None,:]
    xyz=np.stack(np.broadcast_arrays(c+x,-5.45+r*np.cos(a),68.68+r*np.sin(a)),axis=-1)
    i=np.arange(n*(len(section)-1))
    j=i-i%n+(i+1)%n
    faces=np.stack([i,j,j+n,i+n],-1).tolist()
    faces.extend([list(reversed(range(n))),list(range(len(i),len(i)+n))])
    mat=k.mat('Rolled steel','979D9B',.84,.365,noise=990,bump=.000011)
    k.stock['Rolled steel']=mat
    roller=k.draw('Jaw return',xyz.reshape(-1,3),faces,'Rolled steel')
    for poly in roller.data.polygons[-2:]:
        poly.use_smooth=False
    # The bright line across this pin is only a few pixels tall in S2.
    wear=(.72*gauss((x-5.3)/3.6)+.35*gauss((x+7.1)/2.3)+
          .49*gauss((abs(x)-11.96)/.64))*(.93+.07*np.sin(x*5.+a*2))
    rub_off(roller,wear,'606865')


def clip(k):
    p=k.pin
    c=p.x+2.75
    # Full contact to the existing hex head. Sheet and head aren't parallel.
    mid=(Vector(base.PAGE_PIN)+Vector((0,-.0006,0)))
    k.cyl('Seat',mid,.0058,.00122,k.stock['Grip'],None,(pi/2,0,0),n=40,bevel=.00017)
    k.rod('Shoulder',p*MM,(c*MM,.004,.070),.00485,k.stock['Clip'],k.frame,n=40)
    k.roll('Stop',(c,5.,70.),6.6,2.75,'Steel',bevel=.28)
    k.block('Rear jaw pad',(c,2.475,76.3),(32.,1.0,25.5),'Grip',.43)
    folded_strip(k,c)
    k.block('Pressure shoe',(c,-2.87,69.65),(30.,1.84,4.64),'Grip',.54)
    jaw_roll(k,c)
    for s in (-1,1):
        k.roll('Rolled end',(c+15.09*s,-5.45,68.68),.84,.16,'Grip',(0,pi/2,0),.05)
    k.block('Finger grip',(c,-9.45,87.3),(23.,1.3,6.15),'Grip',.56,(.093,0,0))
    for i in range(RIB_COUNT):
        k.roll('Grip rib',(c,-10.02-(i-1.5)*.095,85.7+i*1.07),
               .285,21.6,'Elastic',(0,pi/2,0),.07,n=16)


# Small typewriter strikes in a 7 x 10 cap box, baseline at zero.
# Short serifs, broken corners, round terminals, fixed pitch.
GLYPHS={
 'Y':'0,10 3.5,5 7,10|3.5,5 3.5,0|0,10 1.4,10|5.6,10 7,10|2,0 5,0',
 'F':'0,0 3,0|1,0 1,10|0,10 6.9,10 6.9,7.65|1,5.2 5,5.2|5,4 5,6.3',
 'V':'0,10 3,0 4,0 7,10|0,10 1.6,10|5.4,10 7,10',
 'A':'0,0 3,10 4,10 7,0|1.2,3.5 5.8,3.5|0,0 1,0|6,0 7,0',
 'C':'6.9,7.5 6.3,9 4.9,10 2.4,10 .8,8.75 0,6.5 0,3.3 .8,1.2 2.4,0 4.9,0 6.4,1.2 7,2.7|6.85,10 6.85,7',
 'D':'0,0 4,0 6,1.4 6.8,3.9 6.8,6.3 6,8.7 4,10 0,10|1,0 1,10',
 'E':'6.8,2.35 6.8,0 0,0|1,0 1,10|0,10 6.8,10 6.8,7.65|1,5.2 5,5.2|5,4 5,6.3',
 'G':'6.75,7.8 6.15,9.05 4.9,10 2.4,10 .8,8.7 0,6.5 0,3.25 .8,1.2 2.4,0 4.9,0 6.5,1.2 6.5,4.3 4,4.3|6.7,10 6.7,7.4|6.5,4.3 7,4.3',
 'H':'1,0 1,10|6.1,0 6.1,10|1,5 6.1,5|0,0 2,0|5,0 7,0|0,10 2,10|5,10 7,10',
 'I':'1,10 6,10|3.5,0 3.5,10|1,0 6,0',
 'K':'0,0 2.4,0|0,10 2.4,10|1,0 1,10|1,4.5 6.7,10|4.85,10 7,10|3.2,6.45 6.75,0|5.6,0 7,0',
 'L':'0,10 3.2,10|1.3,10 1.3,0|0,0 6.9,0 6.9,2.8',
 'M':'-.2,0 .4,10 3.5,3.4 6.6,10 7.2,0|0,0 1,0|6,0 7,0',
 'N':'0,0 2,0|1,0 1,10 6.1,0 6.1,10|0,10 1,10|5,10 7,10',
 'O':'3.5,0 2,0.3 .6,1.85 0,4 0,6 .6,8.15 2,9.7 3.5,10 5,9.7 6.4,8.15 7,6 7,4 6.4,1.85 5,0.3 3.5,0',
 'P':'1,0 1,10|0,10 4.5,10 6,9.4 6.7,8.15 6.7,6.8 5.85,5.65 4.5,5 1,5|0,0 2.8,0',
 'B':'1,0 1,10|0,10 4.5,10 5.9,9.4 6.4,8.1 6.4,7 5.8,5.7 4.3,5.2 1,5.2|0,0 4.5,0 5.9,.55 6.8,1.8 6.8,3.5 5.8,4.75 4.3,5.2',
 'R':'1,0 1,10|0,10 4.5,10 6,9.4 6.7,8.15 6.7,6.8 5.85,5.65 4.5,5 1,5|3.55,5 6.5,0 7.1,0|0,0 2.3,0',
 'S':'6.45,7.85 5.7,9.28 4.3,10 2.1,9.91 .6,8.87 .35,7.16 1.2,6 3,5.3 5.4,4.6 6.6,3.45 6.65,1.85 5.6,.54 4,0 2,.15 .4,1.24 .3,2.65|.3,0 .3,2.4|6.45,7.5 6.45,10',
 'T':'0,7.45 0,10 7,10 7,7.45|3.5,10 3.5,0|1.5,0 5.5,0',
 'U':'0,10 2.1,10|5,10 7,10|.8,10 .8,2.9 1.5,1 2.8,0 4.1,0 5.7,1 6.25,2.9 6.25,10',
 'W':'-.5,10 1,0 3.5,6.55 6.1,0 7.5,10|-.5,10 .6,10|6.5,10 7.4,10',
}


class Press:
    """Draw in the same coordinates as the sheet, then bind to its material."""
    def __init__(self,rng,w=W,h=H):
        self.rng=rng
        self.offset=[w/2,h/2]
        self.ink=np.zeros((int(h*PRINT_RES),int(w*PRINT_RES)),dtype='f')
        self.lead=np.zeros_like(self.ink)

    def line(self,points,width=.3,depth=.8,graphite=False):
        r=width*.5*PRINT_RES
        pts=(np.array(points)+self.offset)*PRINT_RES-.5
        h,w=self.ink.shape
        for (x,y),(xx,yy) in zip(pts,pts[1:]):
            x0,x1=max(0,int(min(x,xx)-r-1)),min(w,int(max(x,xx)+r+2))
            y0,y1=max(0,int(min(y,yy)-r-1)),min(h,int(max(y,yy)+r+2))
            if x0>=x1 or y0>=y1: continue
            a,b=xx-x,yy-y
            u,v=np.arange(x0,x1)[None,:]-x,np.arange(y0,y1)[:,None]-y
            t=np.clip((u*a+v*b)/(a*a+b*b+1e-9),0.,1.)
            ink=np.clip(.5+r-np.hypot(u-a*t,v-b*t),0,1)*depth
            area=(self.lead if graphite else self.ink)[y0:y1,x0:x1]
            np.maximum(area,ink,out=area)

    def type(self,word,x,z,height=2.65,density=1.):
        for char in word:
            if char==' ':
                x+=height*1.01
                continue
            pressure=density*self.rng.uniform(.74,.98)
            weight=height*self.rng.uniform(.121,.153)
            p=np.array([x,z])+self.rng.normal(0,.05,2)
            for path in GLYPHS[char].split('|'):
                pts=np.array([list(map(float,pt.split(','))) for pt in path.split()])
                self.line(pts*height*.1+p,weight,pressure)
            x+=height*1.01

    def stroke(self,pts,weight):
        # Piecewise pressure (x,z,width,opacity), short dry skips at the tail.
        for p,q in zip(pts,pts[1:]):
            n=max(2,int(np.linalg.norm(np.subtract(q[:2],p[:2]))*4))
            samples=np.linspace(p,q,n)
            for start,end in zip(samples,samples[1:]):
                w=weight*start[2]*self.rng.uniform(.9,1.15)
                self.line([start[:2],end[:2]],w,start[3]*self.rng.uniform(.9,1.08),True)

    def rub(self):
        # Graphite picked up from the previous leaf and dragged with a thumb.
        h,w=self.ink.shape
        z=np.linspace(-Z,Z,h,dtype='f')[:,None]
        x=np.linspace(-X,X,w,dtype='f')[None,:]
        # Work in a small rectangle for the graphite, keeping memory low.
        row,col=slice(h//5,h//2+100),slice(3*w//4,w)
        t=z[row]
        u=x[:,col]-64-.33*(t+22)+.007*(t+22)**2
        pressure=gauss((t+22)/7.)*(.39*gauss(u/2.25)+.17*gauss((u+4)/5.))
        grain=.8+.15*np.sin(1.3*u+.38*np.sin(2*u+t*.23))+.08*np.cos(4*u)
        self.lead[row,col]+=pressure*grain
        for d in (-1.4,.16,.5):
            self.lead[row,col]+=.082*gauss((u-d)/.24)*gauss((t+21.+2*d)/5.4)
        self.lead+=.13*gauss(((z-18.22)-.076*x)/1.11)*gauss((x+5.)/12.)
        # A short soft print at the actual pressure pad, edge rub on two folds.
        edge=gauss((x-65.)/4.7)*(.19*gauss((z+12)/17)+.14*gauss((z+78)/13))
        edge+=.22*gauss((z-67.)/1.45)*gauss((x+23.)/14.)
        edge+=.12*gauss((z-band_z(x)+5.33)/.91)*(.85+.15*np.cos(x*.25))
        edge+=.065*hand(x,z)+.24*gauss((x-X)/2.6)
        # A few days' handling. Pressure leaves a warm occluded swath where
        # the thumb would peel the corner, and dark streaks on its leading edge.
        # Break this up at the fibre and fingerprint scales before packing.
        row,col=slice(0,int(h*.47)),slice(w*2//3,w)
        t=z[row]+61.
        u=x[:,col]-57.-.40*t
        thumb=gauss(u/10.8)*gauss(t/16.7)
        rubbed=.20*thumb+.19*gauss((u-3.2)/6.)*gauss((t-3.)/9.)
        rubbed+=.14*gauss((t+6.-.34*u)/3.6)*gauss((u+.7)/11.)
        scuffs=.07*np.sin(u*1.45+.37*np.sin(.61*t)+.21*t)+.04*np.cos(4.2*u-.5*t)
        # Non-periodic variation in the dry swipe.
        def fibres(scale):
            hh,ww=rubbed.shape
            az,ax=(int(n/(scale*PRINT_RES))+1 for n in (hh,ww))
            b=self.rng.standard_normal((az,ax))
            vals=np.array([np.interp(np.linspace(0,ax-1,ww),np.arange(ax),v) for v in b])
            q=np.linspace(0,az-1,hh,endpoint=False)
            i=q.astype(int)
            return vals[i]*(1.-(q-i)[:,None])+vals[i+1]*(q-i)[:,None]
        patch=np.clip(1.+scuffs+.21*fibres(2.4)+.15*fibres(.63),.33,1.78)
        edge[row,col]+=rubbed*patch
        self.lead[row,col]+=(.114*gauss((u-5.-.026*t*t)/1.28)*gauss((t-2)/9.7)
                             +.088*gauss((u-2.)/4)*gauss((t-2.)/5))*patch
        # A bruise along the top of the turned-back corner.
        edge+=.22*gauss((z+78.-1.85*(x-62.))/2.1)*gauss((x-64.)/9.)
        edge+=.17*gauss((z+Z)/1.75)*ramp((x-2)/43)
        edge+=.08*gauss((z-Z)/2.1)*ramp((x-16)/32)
        return np.clip(edge,0.,1.)

    def apply(self,mat):
        h,w=self.ink.shape
        img=bpy.data.images.new('LEAF_Impression',w,h,alpha=False)
        img.colorspace_settings.name='Non-Color'
        rgb=np.ones((h,w,4),'f')
        rgb[:,:,2]=self.rub()
        noise=self.rng.standard_normal((h,w),dtype='f')
        rgb[:,:,0]=self.ink*(.98+.067*noise)
        rgb[:,:,1]=self.lead*(.96+.11*noise)
        np.clip(rgb,0.,1.,out=rgb)
        img.pixels.foreach_set(rgb.ravel())
        img.pack()
        paper_shader(mat,img)


def paper_shader(mat,img):
    """Bind pulp, handling marks and type strikes to the deforming face."""
    import assets
    tree=mat.node_tree
    lk=tree.links.new
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def mix(x,y,fac,a,b,method='MIX'):
        n=node('MixRGB',x,y)
        n.blend_type=method
        for i,v in enumerate((fac,a,b)):
            if isinstance(v,bpy.types.NodeSocket):
                lk(v,n.inputs[i])
            else:
                n.inputs[i].default_value=v
        return n.outputs[0]
    p=tree.nodes.get('Principled BSDF')
    p.location=(125,370)
    tree.nodes.get('Material Output').location=(435,370)
    uv=node('TexCoord',-1630,10).outputs['UV']
    tex=node('TexImage',-1390,480)
    tex.image=img
    lk(uv,tex.inputs[0])
    split=node('SeparateColor',-1050,437)
    lk(tex.outputs[0],split.inputs[0])
    ink,lead,rub=split.outputs[:3]
    base_tone=mix(-816,460,rub,mat.diffuse_color,shared._rgba('624D35'))
    typed=mix(-614,428,ink,base_tone,shared._rgba('343735'))
    written=mix(-412,396,lead,typed,shared._rgba('3A3734'))
    # Use only this photograph's height. No repeat, no projection onto the cabin.
    tx=node('Mapping',-1390,-76)
    tx.inputs['Location'].default_value=(.755,.285,0)
    tx.inputs['Rotation'].default_value=(0.,0.,pi/2)
    tx.inputs['Scale'].default_value=(.618,.459,1.)
    lk(uv,tx.inputs['Vector'])
    grain=node('TexImage',-1130,-99)
    grain.image=bpy.data.images.load(assets.path('acg_paper001','disp'),check_existing=False)
    grain.image.name='LEAF_Fibre'
    grain.image.colorspace_settings.name='Non-Color'
    lk(tx.outputs['Vector'],grain.inputs[0])
    value=grain.outputs[0]
    mod=node('Math',-755,-66)
    mod.operation='MULTIPLY'
    mod.inputs[1].default_value=2.
    lk(value,mod.inputs[0])
    lk(mix(-144,376,.196,written,mod.outputs[0],'MULTIPLY'),p.inputs['Base Color'])
    rough=node('MapRange',-548,-121)
    rough.inputs['To Min'].default_value=.59
    rough.inputs['To Max'].default_value=.91
    lk(value,rough.inputs[0])
    # Thumb polish and pencil strokes compress the surface fibres.
    burnished=mix(-321,66,lead,rough.outputs[0],(.33,.33,.33,1.))
    lk(mix(-119,95,rub,burnished,(.39,.39,.39,1.)),p.inputs['Roughness'])
    bump=node('Bump',-198,-168)
    bump.inputs['Distance'].default_value=.000033
    bump.inputs['Strength'].default_value=.54
    lk(value,bump.inputs['Height'])
    lk(bump.outputs[0],p.inputs['Normal'])


def paper_light(mat):
    """One thin diffuse sheet. Scatter on the outside of each face and
    pass the inside surface so absorption is counted once at the fold."""
    tree=mat.node_tree
    lk=tree.links.new
    p=tree.nodes.get('Principled BSDF')
    base_color=p.inputs['Base Color']
    def node(kind,x,y):
        n=tree.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    paper=node('BsdfTranslucent',430,-150)
    if base_color.links:
        lk(base_color.links[0].from_socket,paper.inputs['Color'])
    else:
        paper.inputs['Color'].default_value=mat.diffuse_color
    blend=node('MixShader',660,130)
    blend.inputs[0].default_value=TRANSLUCENCY
    lk(p.outputs[0],blend.inputs[1])
    lk(paper.outputs[0],blend.inputs[2])
    inner=node('MixShader',931,200)
    lk(node('NewGeometry',649,531).outputs['Backfacing'],inner.inputs[0])
    lk(blend.outputs[0],inner.inputs[1])
    lk(node('BsdfTransparent',669,-132).outputs[0],inner.inputs[2])
    out=tree.nodes.get('Material Output')
    out.location=(1181,200)
    lk(inner.outputs[0],out.inputs[0])


def print_form(k):
    p=Press(k.rng)
    # Condensed working groups and white space for a pencil. These are
    # procedure cues only. No invented measurements, elapsed times or calls.
    p.type('COAST',25.,71.,3.65)
    p.line([(19.5,68.5),(48.5,68.5)],.32,.68)
    p.line([(-56,62.),(57,62.)],.24,.65)
    p.line([(-56,42),(57,42),(57,-59),(-56,-59),(-56,42)],.31,.72)
    p.line([(-13,42),(-13,-44)],.25,.69)
    p.line([(46.5,42),(46.5,-44)],.25,.62)
    for y in (11.5,-14.5,-44.):
        p.line([(-56,y),(57,y)],.34,.72)
    for y in (22.,-5.5,-34.5):
        p.line([(-13,y),(46.5,y)],.21,.49)
    for y in (31.,1.,-23.5,-34.5):
        p.line([(-56,y),(-13,y)],.23,.52)
    for label,z in (('ATTITUDE',33.),('CABIN',5.),('LIGHTS',-22.5)):
        p.type(label,-50,z,2.7)
    p.type('CHECK ATTITUDE',3.,33.2,2.77)
    p.type('ROLL RATE',16.,25.,2.6)
    p.type('PITCH',14.5,15.5,2.38,.87)
    p.type('YAW',33.,15.5,2.38,.87)
    p.line([(29.1,22.),(29.1,11.5)],.23,.56)
    p.type('SIDE HATCH',-8.,4.,2.56)
    p.type('CHECK',27.,4.,2.56)
    p.line([(19.,5.4),(23.2,5.4)],.31,.79)
    p.type('WINDOW',19.,-2.9,2.52)
    p.type('LOOSE GEAR',-8.,-11.25,2.48)
    p.type('STOW',27.,-11.25,2.48)
    p.line([(18.,-10.),(23.,-10.)],.31,.76)
    p.type('CABIN LIGHTS',7.,-22.,2.64)
    p.type('PANEL',1.,-30.2,2.55)
    p.type('DIM',27.,-30.2,2.55)
    p.line([(17.,-29.),(23.,-29.)],.27,.68)
    p.type('FLOOD',1.,-40.4,2.5,.93)
    p.type('AS NEEDED',19.,-40.4,2.5,.93)
    # Spare line at the foot with a write-in space.
    p.type('STOWAGE',-50,-53.,2.44,.9)
    p.line([(-13,-44),(-13,-59)],.27,.55)
    p.line([(-7.,-54.7),(51.,-54.7)],.21,.46)
    # A large firm check and a smaller, much more oblique one.
    p.stroke(((48.2,33.2,.24,.37),(49.7,32.7,.75,.68),(51.,30.8,1.,.89),
              (51.4,30.,.93,.84),(52.1,32.1,.65,.82),(53.6,34.5,.7,.75),
              (56.4,37.5,.43,.71),(59.,39.2,.12,.25)),.96)
    p.stroke(((47.6,1.82,.22,.3),(49.3,1.4,.74,.63),(50.63,-.04,1.,.79),
              (50.17,.12,.58,.53),(50.61,-.1,.84,.64),(51.9,1.73,.91,.82),
              (54.4,3.6,.81,.68),(56.1,4.45,.59,.63),(57.05,4.91,.08,.25)),.73)
    # The underlining stops, then doubles back faintly.
    p.stroke(((14.1,22.8,.10,.28),(16.2,22.91,.55,.55),(19.3,23.18,1.,.74),
              (24.2,23.31,.9,.71),(29.1,23.52,.62,.61),(32.7,23.64,.97,.74),
              (36.6,24.05,.68,.65),(42.7,24.34,.55,.58),(41.,24.05,.41,.55),
              (37.,23.77,.14,.35)),.85)
    # Oval around DIM. An uneven overlap is left at the top.
    p.stroke(((29.,-25.25,.12,.26),(26.8,-25.8,.52,.58),(24.8,-26.9,.77,.65),
              (23.7,-28.5,.85,.69),(23.9,-30.2,.92,.74),(25.4,-31.6,.77,.68),
              (28.9,-32.1,1.,.78),(33.3,-31.68,.91,.76),(36.2,-30.91,.78,.79),
              (37.86,-29.3,.81,.71),(38.08,-27.89,.72,.68),(37.,-26.34,.58,.64),
              (34.27,-25.6,.76,.68),(31.,-25.46,.88,.62),(27.08,-26.04,.49,.48),
              (25.9,-26.51,.06,.22)),.60)
    p.apply(k.stock['Working'])
    if TRANSLUCENCY:
        paper_light(k.stock['Working'])
        paper_light(k.stock['Reverse'])


def build():
    k=Book()
    stocks(k)
    card(k)
    for i,(name,tint) in enumerate(PAPERS):
        leaf(k,i+1,name)
    for i in range(len(TABS)):
        tab(k,i)
    page(k)
    strap(k)
    clip(k)
    print_form(k)
