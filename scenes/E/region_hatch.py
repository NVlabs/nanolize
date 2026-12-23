"""Columbia, E. Fixed pressure door outside the shared glazing insert.

Metres in window coordinates, +Y away from observer. No lights. The free end of one cloth keeper flexes.
Retain the HATCH_Port objects and attachment datums from columbia_window().
"""
from math import pi, sin, cos, tau, sqrt, atan2, exp
import random
import bpy
import base, shared

SECTOR = 74
PRESS_STEPS = 74
SEAL_STEPS = 302
WELD_STEPS = 166
PAD_STEPS = 54
SEED = 719630
SIDES = (-1, 1)
BOLTS = base.RIB_BOLTS
PANEL_CUT = .166
PANEL_BACK = -.01715
CLEARANCE = .00055
BURRS = {(-1, 2):1, (1, 2):3, (1, 3):2, (1, 4):4}
# Rechecked fixing under the checklist. Flat counted round the hex.
WITNESS = {(-1, 2):2, (1, 4):4, (1, 2):1}
DIE_MARKS = [(-1, -.117), (1, -.061), (1, .084)]
THIN_PAINT = [(1, -.033, .046), (1, -.073, .077), (-1, .084, .036)]
# Centres, half lengths and additional width (mm) where the spreader turned.
SQUEEZE = {1: ((-19.,5.6,.58),(-49.,3.1,.31),(-56.,8.2,.46),(-109.,7.,.28)),
          -1: ((-96.,8.5,.45),(.2,4.,.22),(109.,7.1,.32))}
P = 'HATCH_Port.'
LAND = [(-1,0,0,0),(1.,0,.70,0),(6.76,0,.52,0),
        (7.22,.010,.34,0),(7.45,.040,.24,.1),(7.65,.087,.4,.65),
        (7.93,.11,.48,.82),(8.32,.06,.24,1),(8.89,.010,.15,.48),
        (9.25,0,0,.19),(9.68,0,0,.03),(9.95,0,0,0)]
# Angle, radial offset, length, width and radial drift (radians, mm).
TRACES = [
    (-.155,8.94,7.8,.205,.28),(-.14,9.18,2.95,.114,.10),
    (-.18,9.28,5.3,.130,.26),(-.225,9.34,2.18,.147,.49),
    (-.399,8.56,6.17,.211,-.25),(-.41,8.19,2.86,.109,-.03),
    (.384,8.62,5.39,.172,-.04),(.398,8.91,2.31,.139,-.19),
    (2.693,9.68,3.92,.186,-.06)]


def palette(k):
    mats=dict(
        panel=k.mat('Grey green enamel','687470',.12,.50),
        press=k.mat('Pressed hat','454E4D',.15,.53),
        cap=k.mat('Cover enamel','626E69',.16,.46),
        cold=k.mat('Service enamel','768689',.14,.44),
        rubber=k.mat('Carbon loaded shim',shared.CARBON,.01,.66,noise=480,bump=.000053),
        bead=k.mat('Bedding compound','93998E',.045,.288,noise=784,bump=.000016),
        casting=k.mat('Aluminium die casting','878D87',.58,.43,noise=730,bump=.000037),
        boss=k.mat('Vulcanised boss','292C2E',.025,.62,noise=520,bump=.000039),
        bright=k.mat('Turned flats',shared.DURAL,.9,.27,noise=687,bump=.000012),
        steel=k.mat('Plated steel','9DA39F',.82,.35,noise=840,bump=.000016),
        crown=k.mat('Faced-off end',shared.DURAL,.72,.34),
        washer=k.mat('Satin load face','C2C3BD',.62,.392,noise=990,bump=.000019),
        lacquer=k.mat('Locking lacquer','D2C7A4',.06,.40,noise=1260,bump=.000024),
        check=k.mat('Ochre inspection dab','AA936F',.07,.54,noise=670,bump=.000039),
        dull=k.mat('Passivated head','858470',.68,.56,noise=435,bump=.000022),
        satin=k.mat('Dull nickel','838785',.75,.438,noise=582,bump=.000018),
        fillet=k.mat('Trapped mastic','504B3D',.04,.485,noise=631,bump=.000034),
        socket=k.mat('Hardened socket','292D2F',.60,.48,noise=1370,bump=.000014),
        primer=k.mat('Primer under enamel','939786',.27,.42,noise=1470,bump=.00001),
        scuff=k.mat('Tool edge','AFB0A1',.58,.38,noise=1570,bump=.000009),
        seat=k.mat('Parkerised seat','464749',.65,.42,noise=710,bump=.000015),
    )
    # Avoid sampling subpixel octaves of the coating on minor hardware.
    for mat in mats.values():
        for node in mat.node_tree.nodes:
            if node.type=='TEX_NOISE': node.inputs['Detail'].default_value=2.
    return mats


def cast(k, ob, verts, faces, mat):
    old = ob.data
    ob.data = k._geo(ob.name.split(".",1)[-1], verts, faces, mat, False)
    if old is not None and not old.users: bpy.data.meshes.remove(old)
    return ob


class Finish:
    """Small helpers for the coating and minute rub marks. Vectors in metres."""
    def __init__(self, mat):
        self.tree = mat.node_tree
        self.pb = self.tree.nodes['Principled BSDF']
        self.xyz = self.node('TexCoord').outputs['Object']

    def node(self, kind, label=''):
        n=self.tree.nodes.new('ShaderNode'+kind)
        n.label=label
        return n

    def put(self, val, dest):
        if isinstance(val,bpy.types.NodeSocket):
            self.tree.links.new(val,dest)
        else:
            dest.default_value=val

    def vec(self, op, a, b, label=''):
        n=self.node('VectorMath',label)
        n.operation=op
        self.put(a,n.inputs[0])
        self.put(b,n.inputs[3 if op=='SCALE' else 1])
        return n.outputs[1 if op in ('DISTANCE','DOT_PRODUCT') else 0]

    def op(self, opcode, a, b=0, c=0, *, clamp=False, label=''):
        n=self.node('Math',label)
        n.operation=opcode
        n.use_clamp=clamp
        for sock,v in zip(n.inputs,(a,b,c)):
            self.put(v,sock)
        return n.outputs[0]

    def attr(self, name):
        n=self.node('Attribute',name)
        n.attribute_name='HATCH_'+name
        return n.outputs['Fac']

    def noise(self, label, scale, detail=2.0, xyz=None):
        n=self.node('TexNoise',label)
        self.put(self.xyz if xyz is None else xyz,n.inputs[0])
        n.inputs['Scale'].default_value=scale
        n.inputs['Detail'].default_value=detail
        return n.outputs[0]

    def remap(self,x,lo,hi,a=0,b=1,label=''):
        return self.op('MULTIPLY_ADD',x,(b-a)/(hi-lo),a-lo*(b-a)/(hi-lo),
                       clamp=True,label=label)

    def mix(self, fac, a, b, label=''):
        n=self.node('MixRGB',label)
        for sock,v in zip(n.inputs,(fac,a,b)):
            self.put(shared._rgba(v) if isinstance(v,str) else v,sock)
        return n.outputs[0]

    def bump(self, height, depth, amt=.7, normal=None, label=''):
        n=self.node('Bump',label)
        self.put(depth,n.inputs['Distance'])
        self.put(height,n.inputs['Height'])
        self.put(amt,n.inputs['Strength'])
        if normal is not None: self.put(normal,n.inputs['Normal'])
        return n.outputs[0]

    def finish(self, color, rough, normal, metal=None):
        for sock,val in (('Base Color',color),('Roughness',rough),('Normal',normal),('Metallic',metal)):
            if val is not None: self.put(val,self.pb.inputs[sock])
        # Put upstream nodes at the left and keep the groups traceable.
        ranks={}
        def place(n,r):
            if r<=ranks.get(n,-1): return
            ranks[n]=r
            for sock in n.inputs:
                if sock.is_linked: place(sock.links[0].from_node,r+1)
        place(self.pb,0)
        y={}
        for n,r in ranks.items():
            n.location=(-275*r,y.get(r,0))
            y[r]=n.location.y-(560 if n.type in ('TEX_NOISE','TEX_IMAGE') else 300)
        self.tree.nodes['Material Output'].location=(330,0)


def surface_data(g, source, name, label):
    """Read non-colour data from the supplied surface library."""
    import assets
    n=g.node('TexImage',label)
    path=assets.path(source,'color')
    n.image=bpy.data.images.load(path,check_existing=False)
    n.image.name='HATCH_'+name
    n.image.colorspace_settings.name='Non-Color'
    return n


def handling(g, side):
    n=surface_data(g,'acg_surfaceimperfections003','Cloth residue','Cloth and polishing residue')
    # Rotate the data as a single patch, about 70 microns per sample.
    mapping=g.node('Mapping','Raked wipe')
    p=mapping.inputs
    g.put(g.xyz,p['Vector'])
    p['Scale'].default_value=(1/side,1/side,1/side)
    p['Rotation'].default_value=(-pi/2,0,-.315)
    p['Location'].default_value=(.355,.112,0)
    g.put(mapping.outputs[0],n.inputs[0])
    return n.outputs[0]


def thumb_contact(g, lay):
    """Just the end of one smeared print in the path of the wipe.
    The sample covers 116 mm per tile, about .5 mm between ridges."""
    n=surface_data(g,'acg_fingerprints009','Thumb residue','Broken ridge detail')
    n.extension='CLIP'
    anchor=(base.TURN_POS[0]+.0246,base.DOOR_Y,base.TURN_POS[2]+.0340)
    delta=g.vec('SUBTRACT',g.xyz,anchor)
    uv=g.node('CombineXYZ','Angled across the wipe')
    for i,axis,centre in ((0,(.93,0,.368),.470),(1,(-.368,0,.93),.57)):
        u=g.vec('DOT_PRODUCT',delta,axis)
        g.put(g.op('MULTIPLY_ADD',u,1/.116,centre),uv.inputs[i])
    g.put(uv.outputs[0],n.inputs[0])
    d=g.vec('DISTANCE',delta,(0,0,0))
    fade=g.remap(g.op('MULTIPLY_ADD',lay,.002,d),.0105,.0055)
    press=g.op('MULTIPLY',fade,g.remap(lay,.24,.57,.28,1))
    return g.op('MULTIPLY',n.outputs[0],press,label='Partial contact')


def pressure_map():
    """Bake the history of *contact* once. Red for abrasion, green for
    transferred dark material, blue for rubbing. Physical coordinates in mm.
    No projected colour or light. Fine grain breaks these masks in the shader.
    """
    import numpy as np
    rng=random.Random(SEED+16)
    ran=rng.uniform
    # Nothing outside this area is handled in the shot.
    res=5
    ox,oz=-250,-215
    w,h=640*res,384*res
    fields=np.zeros((h,w,4),dtype='f')
    fields[:,:,3]=1
    def rect(x,z,u,v,channel):
        x0=max(0,int((x-u-ox)*res)-1)
        x1=min(w,int((x+u-ox)*res)+2)
        z0=max(0,int((z-v-oz)*res)-1)
        z1=min(h,int((z+v-oz)*res)+2)
        a=(np.arange(x0,x1,dtype='f')+.5)/res+ox-x
        b=(np.arange(z0,z1,dtype='f')+.5)/res+oz-z
        return a[None,:],b[:,None],fields[z0:z1,x0:x1,channel]

    def deposit(dst,v):
        np.maximum(dst,np.minimum(1.,v),out=dst)

    def slip(ch,x,z,span,half,angle,amount,bow=0.,broken=.14):
        # Trailing lips taper and skip as the surface turns under the tool.
        s,c=sin(angle),cos(angle)
        u,v,d=rect(x,z,abs(span*c)*.51+half*1.5+abs(bow)+.4,
                         abs(span*s)*.51+half*1.5+abs(bow)+.4,ch)
        t=(u*c+v*s)*2/span
        f=ran(-pi,pi)
        y=(v*c-u*s)-bow*t*t-half*broken*(np.sin(t*6+f)+.29*np.sin(t*16))
        weight=(.98+broken*(np.sin(t*9-f)+.73*np.cos(t*20+f)+.42*np.sin(t*39)))
        val=np.maximum(0.,1.-(y/(half+.04))**2-t*t)
        deposit(d,amount*np.sqrt(val)*weight)
    def ring(ch,x,z,r,sw,amount,phase):
        # Offset runs in the chafe line. The compound follows the seat,
        # then is squeezed away where local pressure is greater.
        u,v,d=rect(x,z,r+sw*2,r+sw*2,ch)
        t=np.arctan2(v,u)
        weight=.74+.22*np.sin(3*t+phase)+.14*np.cos(8*t-phase)+.06*np.sin(24*t)
        gap=np.sqrt(u*u+v*v)-r+.20*np.sin(4*t+phase)+.13*np.sin(13*t)
        deposit(d,amount*weight*np.maximum(0.,1.-(gap/sw)**2))
    # At the lower pivot. Offset seat, hand heel, then the side of the
    # thumb brushing the other way as the operator takes the handle.
    ring(1,150.,-135.,31.8,3.88,.93,3.6)
    ring(0,150.,-135.,33.37,.45,.36,5.1)
    slip(2,181,-97,49,10,-.67,.71,-3.7)
    slip(1,181,-98,31,4.3,-.71,.43,-2.6)
    for n in range(8):
        slip(1 if n%3 else 0,174+ran(-3,8),-94+ran(-5,5),ran(6,24),
             ran(.16,.57),ran(-.89,-.63),ran(.12,.35),ran(-1.2,-.3),.31)
    # A short drag with a change of direction beside the runout.
    for x,z,l,b,p in ((166.8,-91.6,10.8,.53,.69),(167.4,-90.9,8.9,.18,.58),
                      (171.4,-85.6,3.7,.28,.42),(170.1,-86.6,1.1,.42,.88)):
        slip(0,x,z,l,b,1.02,p,.18,.33)
    slip(1,167.1,-92,11,.63,1.04,.48,.19)
    # Desk-side fretting from repeated insertion of the board.
    slip(2,-182,-112,62,14,-.20,.83,2.6)
    for i in range(7):
        slip(i%2,ran(-203,-176),ran(-125,-104),ran(10,29),ran(.18,.7),
             -.26+ran(-.3,.1),ran(.14,.46),-.63,.3)
    # A hand braced beside the high stiffener. Two overlapping runs,
    # broader and less worked than the marks at the keeper.
    slip(2,291,32,86,25,1.11,.93,-4.6,.079)
    for i in range(5):
        slip(1,283+i*3.7,34-i*1.8,ran(22,52),ran(1.4,3.7),
             1.21-.047*i,ran(.11,.32),-1.52,.14)
    # A shallow sweep low on the flank. Keep the panel mostly clear.
    for ch,x,z,l,b,a,p,curv in [
        (2,294,-104,89,11,.40,.61,-4),(1,296,-102,54,1.03,.47,.25,-2.5),
        (0,294,-103,41,.48,.46,.28,-2),(0,291,-105,36,.23,.48,.33,-1.8),
        (1,280,85,44,1.21,1.23,.23,1.5),(0,279,87,34,.47,1.22,.27,1.2),
        (1,318,12,41,1.9,-.12,.26,1.6),(0,320,12,28,.48,-.1,.36,.81),
        (1,279,-36,44,.78,-.59,.27,1.7),(0,286,-41,26,.28,-.55,.24,1.)]:
        slip(ch,x,z,l,b,a,p,curv,.22)
    # Rib crown. A tool was braced either side of the washer to undo it.
    for j in (2,3,4):
        z=BOLTS[j]*1000
        ring(1,234,z,10.42,1.86,.84,j*3.22)
        ring(0,234.29,z-.3,11.51,.58,.61,j*1.7)
        for i in range(4):
            a=ran(1.03,2.03)+(pi if i%2 else 0)
            r=ran(11.1,15.8)
            # Where two wrench strokes meet on the top cap only one
            # cuts through the enamel. The other leaves a fine dark rub.
            dark=(i%2 or (j==4 and i==2))
            slip(int(dark),234+cos(a)*r,z+sin(a)*r,ran(2.9,9.9),ran(.31,.80),
                 a+ran(1.15,1.88),ran(.28,.64)*(.75 if j==4 else 1.),-.5,.32)
    for x,z,a in ((225,-59,1.6),(223,82,1.73),(244,24,1.4),(245,-132,1.8)):
        for i in range(4):
            slip(0,x+ran(-1.3,1.3),z+ran(-6,6),ran(2.3,9.8),ran(.29,1.2),
                 a+ran(-.37,.32),ran(.60,1.),.24,.26)
    slip(2,226,-52,74,7,1.56,.85,-2.2)
    slip(1,241,-53,44,2.2,1.43,.36,-1.31)
    # Packed generated data stays with the shot for render-only loading.
    im=bpy.data.images.new('HATCH_Contact masks',width=w,height=h,alpha=False)
    im.colorspace_settings.name='Non-Color'
    im.pixels.foreach_set(fields.ravel())
    im.update()
    im.pack()
    return im


def contacts(g,im):
    # The rail and door have different origins but share a physical datum.
    p=g.node('NewGeometry').outputs['Position']
    uv=g.node('CombineXYZ')
    for i,(axis,offset) in enumerate((((1/.64,0,0),.25/.64),((0,0,1/.384),.215/.384))):
        g.put(g.op('ADD',g.vec('DOT_PRODUCT',p,axis),offset),uv.inputs[i])
    data=g.node('TexImage','Pressure, transfer, polish')
    data.image=im
    data.extension='CLIP'
    g.put(uv.outputs[0],data.inputs[0])
    sep=g.node('SeparateXYZ')
    g.put(data.outputs[0],sep.inputs[0])
    return tuple(sep.outputs)

def panel_finish(mat,im):
    g=Finish(mat)
    op=g.op
    residue=handling(g,.154)
    grain=g.noise('Fine stipple of the topcoat',2450,1.)
    lay=g.noise('Enamel flow',322,2.)
    mottle=g.noise('Thickness of primer',39,3.)
    rough=op('MULTIPLY_ADD',mottle,.27,.295)
    rough=op('MULTIPLY_ADD',residue,.30,rough)
    rough=op('MULTIPLY_ADD',lay,.12,rough)
    dye=op('MULTIPLY_ADD',lay,.29,op('MULTIPLY_ADD',mottle,.69,-.153))
    dye=op('MULTIPLY_ADD',residue,1.48,dye)
    enamel=g.mix(dye,'4C5857','7A8F85','Two coats')
    # The turning hand leaves a broad wipe above the finer sweep on the pivot.
    # Its ends feather away before the rib. The pivot's tracks belong to TURN.
    pivot=(base.TURN_POS[0],base.DOOR_Y,base.TURN_POS[2])
    radius=g.vec('DISTANCE',g.xyz,pivot)
    local=g.vec('SUBTRACT',g.xyz,pivot)
    reach=g.vec('DOT_PRODUCT',local,(.615,0,.789))
    across=g.vec('DOT_PRODUCT',local,(.789,0,-.615))
    # The wrist rolls as it lifts away. Pressure falls off more quickly
    # on the leading edge and the finer trajectories end at different places.
    band=op('MULTIPLY_ADD',mottle,.0027,op('MULTIPLY_ADD',across,.128,radius))
    width=op('ABSOLUTE',op('SUBTRACT',band,.049))
    feather=op('MULTIPLY_ADD',lay,.0024,width)
    palm=op('MULTIPLY',g.remap(reach,.029,.043),g.remap(feather,.010,.0023),
            label='Hand crescent')
    streaks=g.node('CombineXYZ','Wipe follows the back of the hand')
    g.put(band,streaks.inputs[0])
    g.put(op('MULTIPLY',across,.13),streaks.inputs[1])
    streak=g.noise('Soft tracks along the wipe',830,1.4,streaks.outputs[0])
    film=op('MULTIPLY_ADD',residue,2.5,op('MULTIPLY_ADD',streak,1.87,-.59))
    trace=op('MULTIPLY',palm,film,clamp=True)
    print_mask=thumb_contact(g,lay)
    # The edge of the pivot compresses the paint, leaving a darker seat
    # with a small broken line of abraded primer at the outside.
    edge=op('MULTIPLY_ADD',lay,.00036,radius)
    pressed=g.remap(edge,.0331,.0309)
    lip=g.remap(op('ABSOLUTE',op('SUBTRACT',edge,.03229)),.00054,.00007)
    lip=op('MULTIPLY',lip,g.remap(mottle,.39,.62))
    # Fainter smears just outside the two clamp footprints.
    abspos=g.vec('ABSOLUTE',g.xyz,(0,0,0))
    stretch=(.67,1.,1.)
    corner=(base.CLAMP_X,-base.DOOR_Y,base.CLAMP_Z)
    dp=g.vec('DISTANCE',g.vec('MULTIPLY',g.vec('SUBTRACT',abspos,corner),stretch),(0,0,0))
    toe=op('MULTIPLY',g.remap(dp,.023,.0155),op('MULTIPLY_ADD',residue,1.4,.17))
    wipe=op('ADD',trace,toe,clamp=True)
    # The tool clipped only the high spots on the margin.
    wear=op('MULTIPLY_ADD',grain,.51,lay)
    lapped=op('MULTIPLY',g.attr('Thin coat'),g.remap(wear,.585,.895))
    bearing=op('MULTIPLY',g.attr('Impression'),op('MULTIPLY_ADD',mottle,.45,.56))
    # Where the insert meets the skin a soft wedge of old transfer and
    # compressed coating sits under the edge. No dirt in the opening.
    radial=g.vec('DISTANCE',g.xyz,(0,base.DOOR_Y,0))
    edge_pad=g.remap(op('MULTIPLY_ADD',lay,.0012,radial),.1868,.1815)
    close=g.remap(op('MULTIPLY_ADD',lay,.0007,radial),.1832,.1807)
    pressed=op('MAXIMUM',pressed,op('MULTIPLY_ADD',edge_pad,.54,close,clamp=True))
    losses,transfer,polish=contacts(g,im)
    worn=op('MULTIPLY',losses,g.remap(wear,.44,.94,.16,1.))
    lapped=op('MAXIMUM',lapped,worn)
    wipe=op('MULTIPLY_ADD',polish,.23,wipe,clamp=True)
    rough=op('MULTIPLY_ADD',polish,-.105,rough)
    enamel=g.mix(transfer,enamel,'242C2C','Residue under tool and hand')
    color=g.mix(op('MULTIPLY',wipe,.57),enamel,'A1A18F','Rubbed edge of wipe')
    color=g.mix(op('MULTIPLY',pressed,.72),color,'272D2D','Pivot seating')
    color=g.mix(op('MULTIPLY',lip,.39),color,'9C9D8A','Witness edge')
    color=g.mix(op('MULTIPLY',print_mask,1.74),color,'424A45','Traces of handling')
    color=g.mix(op('MULTIPLY',bearing,.49),color,'363D3B','Former gasket compression')
    color=g.mix(lapped,color,'B6B9A7','Exposed undercoat')
    rough=op('MULTIPLY_ADD',wipe,-.143,rough)
    rough=op('MULTIPLY_ADD',print_mask,-.54,rough)
    rough=op('MAXIMUM',.21,op('MULTIPLY_ADD',lapped,-.115,rough,clamp=True))
    height=op('MULTIPLY_ADD',lay,1.18,grain)
    height=op('MULTIPLY_ADD',lapped,-1.34,height,label='Local losses in the topcoat')
    flat=op('MULTIPLY_ADD',wipe,-.34,.71)
    normal=g.bump(height,.000022,flat,label='Paint film')
    metal=op('MULTIPLY_ADD',lapped,.46,.115)
    g.finish(color,rough,normal,metal)


def attribute(me, name, values):
    a=me.attributes.new(name='HATCH_'+name,type='FLOAT',domain='POINT')
    a.data.foreach_set('value',values)


def land_factor(r,t):
    # Ease the runout down to the common seating plane before it reaches
    # the turn bearing or the clamp pads. Also use this for the burnishes.
    x,z=r*cos(t),r*sin(t)
    dt=sqrt((x-base.TURN_POS[0])**2+(z-base.TURN_POS[2])**2)
    dc=sqrt((abs(x)-base.CLAMP_X)**2+(z-base.CLAMP_Z)**2)
    free=max(0.,min((dt-.032)/.014,(dc-.028)/.009,1.))
    return free,free*(1+.056*sin(22*t)+.08*sin(46*t+1.21))


def land_depth(dr,t):
    """Depth into the door at a distance in mm outside the flange."""
    for (a,y,_,_),(b,z,_,_) in zip(LAND,LAND[1:]):
        if a<=dr<=b:
            _,f=land_factor(base.FLANGE_R+.001*dr,t)
            return .001*f*(y+(z-y)*(dr-a)/(b-a))
    return 0.


def burnishes(k,root,m):
    """Broken tangential tool marks at the very edge of the bedding.
    An embedded fold catches a line no more than 27 microns above the paint.
    The stock is still sealed. Keep away from TURN's separate contact track."""
    rng=random.Random(SEED+233)
    for ix,(theta,dx,mm,width,drift) in enumerate(TRACES):
        loops=[]
        n=max(9,int(mm*5))
        phase=tau*rng.random()
        for j in range(n+1):
            u=j/n
            t=theta+(u-.5)*mm/(base.FLANGE_R*1000+dx)
            dr=dx+drift*(u-.5)+.033*sin(5.*u+phase)+.009*sin(31*u)
            w=width*.5*(.04+.96*sin(pi*u)**.56)*rng.uniform(.61,1.19)
            rise=.021*(.71+.22*sin(11*u+phase)+.34*cos(21*u)+rng.uniform(-.13,.2))
            rise*=min(1,u*6,(1-u)*5)
            section=[]
            for x,d in ((.99,.046),(-1,.046),(-1,.006),(-.57,-rise),
                        (.23,-.51*rise),(.94,.007)):
                rr=dr+w*x
                r=base.FLANGE_R+.001*rr
                y=base.DOOR_Y+land_depth(rr,t)+d*.001
                section.append((r*cos(t),y,r*sin(t)))
            loops.append(section)
        loft(k,'Tool pickup %02d'%ix,m['scuff' if ix in (1,5,7) else 'primer'],loops,root)


def door(k, ob, m, im):
    """Closed panel with a radiused cut, a shallow pressed bed and one tool runout."""
    # The four corners occur exactly, not chords across the door's corners.
    w,h=(.5*d for d in base.DOOR_WH)
    first=atan2(h,w)
    cuts=(0,first,pi/2,pi-first,pi,pi+first,1.5*pi,tau-first,tau)
    angles=[a+(b-a)*i/SECTOR for a,b in zip(cuts,cuts[1:]) for i in range(SECTOR)]
    n=len(angles)
    verts=[]; faces=[]; seat=[]; paint=[]
    y0=base.DOOR_Y
    back=PANEL_BACK-y0
    # (radius, depth into skin, compression, lost topcoat) in mm beyond the flange.
    # All the shallow detail is recessed. Leave the mating plane intact.
    start=(PANEL_CUT-base.FLANGE_R)*1000.
    steps=[(start,back*1e3,0,0),(start,.72,0,0),(start+.08,.39,0,0),
           (start+.29,.125,0,0),(start+.72,0,0,0),*LAND]
    smooth_rows={1,2,3}.union(range(6,len(steps)-1))
    # Bound the long strips of the skin for ray traversal. The outside corners
    # would otherwise be half-metre slivers pointing back into the window.
    strips=(26,55,98,159,226)
    steps.extend((dr,0,0,0) for dr in strips)
    steps.extend(((None,0,0,0),(None,back*1e3,0,0)))
    steps.extend((dr,back*1e3,0,0) for dr in reversed(strips))
    for dr,d,comp,thin in steps:
        for t in angles:
            c,s=cos(t),sin(t)
            if dr is None:
                r=min(w/max(abs(c),1e-6),h/max(abs(s),1e-6))
            else:
                r=base.FLANGE_R+dr*.001
            free,groove=land_factor(r,t)
            if dr is None or not 0 < dr <= LAND[-1][0]: groove=1
            verts.append((r*c,y0+.001*d*groove,r*s))
            coat=max(max(0,1-((s-z/base.FLANGE_R)/wz)**2)**2 if c*side>0 else 0
                     for side,z,wz in THIN_PAINT)
            paint.append(thin*coat*free)
            seat.append(comp*free)
    for j in range(len(steps)):
        row=j*n
        nxt=(j+1)%len(steps)*n
        faces.extend((row+i,nxt+i,nxt+(i+1)%n,row+(i+1)%n) for i in range(n))
    cast(k,ob,verts,faces,m['panel'])
    smooth=[j in smooth_rows for j in range(len(steps)) for i in range(n)]
    ob.data.polygons.foreach_set('use_smooth',smooth)
    attribute(ob.data,'Thin coat',paint)
    attribute(ob.data,'Impression',seat)
    panel_finish(m['panel'],im)


def clamp_shape(s, grow, relief, radius, depth):
    """One XZ constant offset section, all parameters in mm.
    Blend each toe tangentially into a circular tool cut concentric with
    the window flange. Only the high end steps out over the flange."""
    r=base.FLANGE_R+CLEARANCE+.001*relief
    f=.001*radius
    x0=base.CLAMP_X-.022-.001*grow
    x1=base.CLAMP_X+.022+.001*grow
    z0=base.CLAMP_Z-.014-.001*grow
    z1=base.CLAMP_Z+.014+.001*grow
    outline=[]
    def arc(x,z,rad,a,b,n=7,skip=0):
        for i in range(skip,n+1):
            t=a+(b-a)*i/n
            outline.append((s*(x+rad*cos(t)),-depth*.001,z+rad*sin(t)))
    arc(x1-f,z0+f,f,-pi/2,0)
    arc(x1-f,z1-f,f,0,pi/2)
    arc(x0+f,z1-f,f,pi/2,pi)
    p=x0+f
    q=sqrt((r+f)**2-p*p)
    v=z0+f
    u=sqrt((r+f)**2-v*v)
    a,b=atan2(q,p),atan2(v,u)
    arc(p,q,f,pi,pi+a)
    arc(0,0,r,a,b,17,1)
    arc(u,v,f,pi+b,1.5*pi,7,1)
    if s<0: outline.reverse()
    return outline


def clamp(k,root,m,s,parts):
    """Small die casting with draft, a parting line, relieved toe and
    compressed bushing. Share both bushes and hex caps. Keep LINE_PIN flat."""
    ob=parts['Clamp']
    ob.location=(0,0,0)
    def body(which,mat,sections):
        return loft(k,which,mat,[clamp_shape(s,*spec) for spec in sections],root)
    body('Clamp bedding',m['rubber'],[
        (.68,.43,3.98,25.87),(.93,.18,4.24,26.03),(1.05,.055,4.31,26.39),
        (1.10,.02,4.42,26.76),(.97,.13,4.24,27.24),
        (.78,.30,4.03,27.46),(.49,.61,3.82,27.58)])
    body(ob,m['casting'],[
        (-1.32,1.46,2.21,27.4),(-.73,.89,2.79,27.51),(-.27,.43,3.26,27.83),
        (-.045,.19,3.46,28.17),(0,.15,3.51,28.52),(0,.15,3.53,29.45),
        (-.1,.24,3.48,29.64),(-.35,.49,3.23,30.02),(-.41,.57,3.18,30.3),
        (-.44,.60,3.24,39.84),(-.34,.53,3.29,40.08),(-.32,.52,3.32,40.2),
        (-.44,.61,3.20,40.35),(-.51,.68,3.12,50.82),
        (-.51,.65,3.12,51.37),(-.52,.27,3.11,52.03),(-.54,-2.31,3.1,53.03),
        (-.55,-2.72,3.08,53.44),(-.56,-2.9,3.07,53.92),(-.66,-2.9,3.0,66),
        (-.72,-2.84,2.92,66.51),(-.93,-2.62,2.71,67.1),
        (-1.32,-2.24,2.35,67.69),(-1.91,-1.65,1.73,68.16),
        (-2.57,-1.,1.06,68.44),(-3.06,-.51,.57,68.5)])

    boss=parts['Clamp boss']
    boss.location=(s*base.CLAMP_X,-.0684,base.CLAMP_Z)
    old=boss.data
    boss.modifiers.clear()
    boss.data=spin(k,'Clamp bush',[
        (11.27,-.42,0,'seat'),(11.79,.09,0,'seat'),(11.86,.23,0,'steel'),
        (11.86,.49,0,'steel'),(11.75,.61,0,'seat'),(10.47,.61,0,'boss'),
        (10.97,.88,0,'boss'),(11.24,1.31,0,'boss'),(11.29,1.75,0,'boss'),
        (11.09,2.52,0,'boss'),(10.92,3.48,0,'boss'),(10.88,7.08,0,'boss'),
        (10.96,7.82,0,'boss'),(11.04,8.47,0,'boss'),(10.98,9.13,0,'boss'),
        (10.70,9.74,0,'boss'),(10.26,10.09,0,'boss'),(9.77,10.34,0,'boss'),
        (9.21,10.47,0,'boss'),(8.13,10.54,0,'boss'),(4.33,10.54,0,'boss'),
        (4.33,-.42,0,'boss')],m,n=96,through=True)
    if not old.users: bpy.data.meshes.remove(old)
    head=parts['Head']
    head.location=(s*base.CLAMP_X,base.CLAMP_TIP_Y,base.CLAMP_Z)
    bolt_head(k,m,head,.21*s+.14,attachment=True,clamp=True)
    data=spin(k,'Ferrule',[(8.77,0,0,'seat'),(9.12,.17,0,'seat'),
        (9.15,.4,0,'seat'),(9.1,.73,0,'bright'),(8.94,.88,0,'seat'),
        (4.27,.88,0,'seat'),(4.27,0,0,'seat')],m,n=72,through=True)
    k._obj('Ferrule',data,(s*base.CLAMP_X,-.07868,base.CLAMP_Z),(pi/2,0,0),root)


def loft(k, ob, mat, loops, parent=None):
    """Close a stack of CCW sections, from the back to the visible face."""
    n=len(loops[0])
    pts=[v for row in loops for v in row]
    faces=[tuple(reversed(range(n)))]
    for j in range(len(loops)-1):
        row=j*n
        faces.extend((row+i,row+(i+1)%n,row+(i+1)%n+n,row+i+n) for i in range(n))
    faces.append(tuple(range(len(pts)-n,len(pts))))
    if isinstance(ob,str): ob=k.mesh(ob,pts,faces,mat,parent)
    else: cast(k,ob,pts,faces,mat)
    ob.modifiers.clear()
    ob.data.polygons.foreach_set('use_smooth',[False]+[True]*(len(faces)-2)+[False])
    return ob


def corners(w,h,r,n=7,side_steps=1):
    for q,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(n+1):
            theta=.5*pi*(q+i/n)
            yield sx*(w-r)+r*cos(theta),sy*(h-r)+r*sin(theta)
        if q in (1,3):
            for i in range(1,side_steps):
                yield sx*w,sy*(h-r)*(1-2*i/side_steps)


def press_finish(mat, im, clip=False, welded=False):
    g=Finish(mat)
    # The tool pressure and the amount of enamel left are related, not uniform.
    flow=g.noise('Enamel flow',213,2.)
    spray=g.noise('Primer',1680,1.)
    lap=g.op('MULTIPLY',g.attr('Rub'),g.remap(flow,.27,.63))
    polish=g.op('MULTIPLY_ADD',g.attr('Bruise'),.8,lap,clamp=True)
    if clip:
        # Former outline of a spring clip, partly covered by the bolt now.
        centre=(base.PAGE_PIN[0]+base.RIB_X,0,base.PAGE_PIN[2]+.012-.0019)
        d=g.vec('ABSOLUTE',g.vec('SUBTRACT',g.xyz,centre),(0,0,0))
        q=g.vec('MULTIPLY',d,(103,0,72))
        split=g.node('SeparateXYZ')
        g.put(q,split.inputs[0])
        box=g.op('MAXIMUM',split.outputs[0],split.outputs[2])
        rand=g.op('MULTIPLY_ADD',flow,.098,box)
        scar=g.remap(rand,1.1,.93)
        scuff=g.op('MULTIPLY_ADD',spray,.45,flow)
        polish=g.op('MULTIPLY_ADD',scar,scuff,polish,clamp=True,label='Previous clip seat')
    color=g.vec('SCALE',tuple(mat.diffuse_color[:3]),g.op('MULTIPLY_ADD',flow,.41,.795))
    # High spots on the two faces of the tool rail.
    if not clip:
        losses,transfer,heel=contacts(g,im)
        ragged=g.remap(g.op('MULTIPLY_ADD',spray,.48,flow),.48,.89,.19,1.)
        cut=g.op('MULTIPLY',losses,ragged)
        color=g.mix(transfer,color,'242A27','Compressed paint')
        color=g.mix(cut,color,'B2B6A8','Primer at edge')
        polish=g.op('MULTIPLY_ADD',heel,.55,polish,clamp=True)
        polish=g.op('MAXIMUM',cut,polish)
    color=g.mix(g.op('MULTIPLY',polish,.55),color,'9BA096','Topcoat rubbed thin')
    rr=g.op('MULTIPLY_ADD',flow,.31,.35)
    rough=g.op('MULTIPLY_ADD',polish,-.168,rr,clamp=True)
    h=g.op('MULTIPLY_ADD',flow,1.48,spray)
    if not clip: h=g.op('MULTIPLY_ADD',cut,-1.85,h)
    norm=g.bump(h,.000033,.75)
    metal=g.op('MULTIPLY_ADD',polish,.48,.115)
    if welded:
        # Where the bead was dressed almost flush with the web, a narrow
        # shoulder of the alloy underneath breaks through the edge primer.
        dressed=g.op('MULTIPLY',g.attr('Ground edge'),g.remap(flow,.19,.57))
        color=g.mix(dressed,color,shared.DURAL,'Dressed shoulder')
        rough=g.op('MAXIMUM',.214,g.op('MULTIPLY_ADD',dressed,-.276,rough))
        metal=g.op('MULTIPLY_ADD',dressed,.76,metal,clamp=True)
    g.finish(color,rough,norm,metal)


def draw_pressing(k,ob,mat,s,cap=False):
    """Dress the actual shared sections. Let the die leave two flats on the
    right post and one on the inboard radius below the paper."""
    w,h,length=(max(abs(v.co[i]) for v in ob.data.vertices) for i in range(3))
    r=.004 if cap else .007
    marks=[z-ob.location.z for sign,z in DIE_MARKS if sign==s and cap==(sign<0)]
    reach=length-r
    stations=[(-reach-r*cos(i*pi/12),r*(1-sin(i*pi/12))) for i in range(6)]
    zset={reach*(2*i/PRESS_STEPS-1) for i in range(PRESS_STEPS+1)}
    seats=[centre-ob.location.z for centre in BOLTS] if cap else []
    for z in seats:
        zset={v for v in zset if abs(v-z)>.021}
        zset.update(z+.001*t for t in (-19,-14,-9,0,9,14,19))
    for z in marks:
        for off in (-4.5,-3,-2.1,-1.3,-.65,0,.6,1,1.6,2.2,3.3,4.8):
            t=z+.001*off
            zset={v for v in zset if abs(v-t)>.00025}
            zset.add(t)
    stations=stations+[(z,0) for z in sorted(zset)]+[(-z,v) for z,v in reversed(stations)]
    loops=[]; rub=[]; bruise=[]
    for z,off in stations:
        loop=[]
        # The press leaves a little more flat where a washer bears.
        dz=min((abs(z-t) for t in seats),default=1.)
        seat=max(0.,min(1.,(.019-dz)/.010))
        roll=r-.0026*seat
        for x,y in corners(w-off,h-off,max(.00006,roll-off),9):
            neck=max(0,1-abs(x+s*(w-.0007))/.0034)*max(0,1-abs(y+h-r*.54)/r)
            valley=0
            for at in marks:
                dz=z-at+.29*(y+h-r*.54)
                valley+=neck*max(0,1-(dz/.0033)**2)**2
            streak=max(0,1-abs(x+s*(w-roll*.39))/.0036)*max(0,1-abs(y+h)/roll)
            # The free edge of the checklist frets the cold cap below the clip.
            use=0.
            if cap and s<0:
                use=.32*max(0,1-((z+ob.location.z+.089)/.028)**2)**2
            rub.append(streak*(.27+use+.17*sin(31*z+.41*s)+.08*sin(47*z)))
            bruise.append(min(1,valley*1.6))
            loop.append((x+s*.00034*valley,y+.00012*valley,z))
        loops.append(loop)
    loft(k,ob,mat,loops)
    attribute(ob.data,'Rub',rub)
    attribute(ob.data,'Bruise',bruise)


def feed(v):
    """Remap -1..1 along the two returns, fine near the hand."""
    return .29*v+.71*v**3


def foot(k,root,m,x,z,s):
    """Roll a narrow return right round each stiffener, over a black shim.
    Section dimensions in mm. The former compression line on each margin is
    indented an eighth of a millimetre."""
    def run(name, material, profile, count, dense=False):
        loops=[]
        for grow,dz,depth in profile:
            section=[]
            half=.3605+(dz-grow)*.001
            for u,v in corners(.018+grow*.001,.3675+dz*.001,.007+grow*.001,10,count):
                if dense and abs(v)<half-1e-6:
                    v=half*feed(v/half)
                section.append((x+u,base.DOOR_Y-depth*.001,z+v))
            loops.append(section)
        return loft(k,name,material,loops,root)

    pad=run('Long bedding',m['rubber'],[
        (3.74,3.56,-.13),(4.15,4.09,.04),(4.28,4.23,.40),(4.21,4.22,.78),
        (4.02,4.01,1.06),(3.84,3.81,1.18),(3.55,3.58,1.2),
        (3.31,3.45,1.08),(3.11,3.29,1.07),(2.97,3.12,1.21),(2.25,2.21,1.25)],PAD_STEPS)
    for v in pad.data.vertices:
        u=abs(v.co.x-x)
        # Previously clamped marginally farther inboard on one side.
        if .02101<u<.02139:
            v.co.y+=.000068*sin(34*v.co.z+s*2.2)
            v.co.x+=.000061*s*cos(19*v.co.z+1.6*s)
    flange=run('Welded return',m['press'],[
        (2.14,2.11,1.09),(2.56,2.46,1.27),(2.71,2.61,1.59),
        (2.71,2.61,2.53),(2.56,2.47,2.88),(2.12,2.07,3.04),
        (1.81,1.89,3.08),(1.4,1.53,3.12),(.96,1.15,3.33),
        (.67,.74,3.51),(.43,.46,3.75),(.24,.26,4.16),(.15,.17,4.50),
        (-.1,-.1,5.11),(-.32,-.3,5.22)],WELD_STEPS,dense=True)
    # A few tenths of a millimetre of weld bead remain after dressing.
    rub=[]; bruise=[]; dressed=[]
    for v in flange.data.vertices:
        dx,dz=v.co.x-x,v.co.z-z
        r=abs(dx)
        t=dz*122+s*2.1
        blend=max(0.,min(1.,(.36-abs(dz))/.019))
        bead=max(0.,1-abs(r-.01872)/.00113)*blend
        crest=max(0.,1-abs(r-.02024)/.00079)*blend
        # Short sections of the ridge were ground back by different amounts.
        u=v.co.z*1000+(0 if s>0 else 11.5)
        land=exp(-((u+15)/12)**2)+.79*exp(-((u+61)/7)**2)+.52*exp(-((u+98)/16)**2)
        wash=sin(t*4.6)+.52*cos(t*8.1+s)+.46*sin(t*13.6)
        v.co.y-=bead*.00023*(1+.51*sin(t)+.34*cos(1.49*t)+.27*wash)
        v.co.x+=s*bead*.000045*sin(.75*t+s)
        v.co.y+=crest*.00009*(wash+.6*sin(t*.83))
        v.co.x+=crest*.000054*(wash+cos(t*2.4+s))
        dressed.append(min(1.,crest*1.57*max(0.,land+.12*wash)) if dx*s<0 else 0.)
        rub.append(crest*(.42+.2*cos(.32*t)+.18*sin(t*1.8)) if dx*s<0 else 0)
        bruise.append(bead*max(0.,.19-.14*sin(t*1.13)+.13*cos(.46*t)))
    attribute(flange.data,'Rub',rub)
    attribute(flange.data,'Bruise',bruise)
    attribute(flange.data,'Ground edge',dressed)


def sealant(k,root,m,s):
    """Soft squeezed meniscus with unequal feathered runouts on the inner
    edges of the long backing pads. Fused to both the shims and the door."""
    xa=base.RIB_X+.002-.02218
    loops=[]
    phase=4.13*s
    a,b=(-.383,.335) if s>0 else (-.356,.329)
    # Feather to the door, then roll over into a short flat against the shim.
    # One side is held by the pad. Only the free side can creep outwards.
    profile=((.55,-.21),(-1.27,-.18),(-1.30,.01),(-1.14,.045),
             (-1.02,.12),(-.87,.34),(-.81,.65),(-.69,.85),(-.51,.97),
             (-.24,1.),(-.08,.96),(.12,.886),(.37,.87),(.52,.74))
    for i in range(SEAL_STEPS+1):
        u=i/SEAL_STEPS
        z=(a+b)/2+(b-a)*.5*feed(2*u-1)
        t=phase+103.*z
        extra=.001*sum(w*exp(-((1000*z-c)/length)**2) for c,length,w in SQUEEZE[s])
        width=.00127+.00012*s+.00027*sin(t)+.00011*sin(t*3.41)+.0001*cos(t*8.14)+extra
        h=.00128+.000064*s+.00008*cos(1.24*t)+.00009*cos(t*2.11)+.44*extra
        h+=.000096*sin(7.*t+.7*s)+.000066*sin(13.4*t)
        f=.04+.96*sqrt(min(1,u*42,(1-u)*27))
        x=xa+.0001*sin(t*1.7)+.00007*cos(t*9.25)
        # A little compound is dragged beyond the roll in patches.
        spread=.00018*sin(4.73*t+s)+.00009*cos(11.3*t)+.000067*sin(19.7*t)
        section=[]
        for dx,dy in profile:
            lip=max(0.,-dx-.82)
            off=dx*(width if dx<0 else .001)+spread*lip*1.6
            section.append((s*(x+off*f),base.DOOR_Y-f*dy*h,z))
        if s<0: section.reverse()
        loops.append(section)
    loft(k,'Squeezed seal',m['bead'],loops,root)


def stiffener(k,root,m,s,parts):
    post=parts['Stiffener']
    cap=parts['Rib']
    cap.location.x=s*base.RIB_X
    cap.location.y=base.RIB_Y+.005
    draw_pressing(k,post,m['press'],s)
    draw_pressing(k,cap,m['cold' if s<0 else 'cap'],s,True)
    foot(k,root,m,post.location.x,post.location.z,s)
    sealant(k,root,m,s)


def turning(mat):
    """Fine concentric tool feed, broken by little crossing scuffs."""
    g=Finish(mat)
    s=g.vec('MULTIPLY',g.xyz,(1,1,0))
    radius=g.vec('DISTANCE',s,(0,0,0))
    noise=g.noise('Oxide',525,2)
    feed=g.op('MULTIPLY_ADD',radius,34500.,noise)
    scallop=g.op('SINE',feed)
    fine=g.noise('Polish',1750,1.5)
    rough=g.op('MULTIPLY_ADD',noise,.139,.254)
    rough=g.op('MULTIPLY_ADD',scallop,.031,rough)
    bright=g.mix(noise,'A8ACA8',shared.DURAL)
    shape=g.op('MULTIPLY_ADD',scallop,.115,fine)
    g.finish(bright,rough,g.bump(shape,.000008,.62))


def nut_radius(r,angle):
    """Hex bar stock with small radii at the intersections of the flats."""
    u=abs((angle+pi/6)%(pi/3)-pi/6)
    fl=.866025404
    fillet=.045*r
    c=r-fillet/fl
    if u<atan2(.5*fillet,c+fl*fillet):
        return c*cos(u)+sqrt(max(0,fillet**2-(c*sin(u))**2))
    return r*fl/cos(pi/6-u)


def spin(k, key, spec, m, *, n=60, through=False, burr=0, torqued=False):
    """Turn back to front, +Z out of the door. The section is in local mm.
    Each row gives radius, height, how much of the flats and the finish *to*
    the next station. The same dies make all the sockets.
    """
    if key in k.cache: return k.cache[key]
    vv=[]; ff=[]; finishes=[]; smooth=[]
    if torqued:
        angles=[pi/3*q+a for q in range(6) for a in
                (0,.024,.066,.193,.354,pi/6,pi/3-.354,pi/3-.193,pi/3-.066,pi/3-.024)]
        n=len(angles)
    else:
        angles=[tau*i/n for i in range(n)]
    for j,(r,z,f,coat) in enumerate(spec):
        for a in angles:
            ra=r+f*(nut_radius(r,a)-r) if f else r
            h=z
            # Metal upset and rolled over by a socket wrench at one corner.
            if burr and r>=6.89 and f>.2 and -2.84<z<-.25:
                phi=(a-(burr%6)*pi/3+pi)%tau-pi
                bruise=max(0,1-abs((phi-.025)/.172))**2
                lip=max(0,1-abs((phi+.042)/.116))**2
                ra+=f*(-.36*bruise+.16*lip)*(.93+.19*sin(8*z+burr))
                h+=.105*lip+.045*bruise
            # One flat of the driver dragged across the mouth as it came out.
            if burr and 3.1<r<4 and z>-.45:
                a0=burr*pi/3+.053
                pull=max(0.,1-abs((a-a0)/.31))**1.35
                ra+=pull*(.48 if z>-.06 else .25)
                h-=pull*.055
            vv.append((ra*cos(a)*.001,ra*sin(a)*.001,h*.001))
        if through or j<len(spec)-1:
            row=j*n
            nxt=((j+1)%len(spec))*n
            ff.extend((row+i,row+(i+1)%n,nxt+(i+1)%n,nxt+i) for i in range(n))
            finishes.extend([coat]*n)
            smooth.extend([z!=spec[nxt//n][1]]*n)
    if not through:
        ff.append(tuple(reversed(range(n))))
        ff.append(tuple(range(len(vv)-n,len(vv))))
        smooth.extend((False,False))
        finishes.extend((spec[0][3],spec[-1][3]))
    me=k._geo(key,vv,ff,None,False)
    slots=list(dict.fromkeys(finishes))
    for mat in slots: me.materials.append(m[mat])
    me.polygons.foreach_set('material_index',[slots.index(q) for q in finishes])
    me.polygons.foreach_set('use_smooth',smooth)
    k.cache[key]=me
    return me


def bolt_head(k, m, ob, angle, *, burr=0, attachment=False, clamp=False):
    # Broad tool flats below the lathe-cut top chamfer. Heads carrying
    # the clip or tether have an uninterrupted contact face at z=0.
    steel='bright' if clamp else 'steel'
    face={4:'dull',3:'satin'}.get(burr,'crown')
    spacer=1.7 if clamp else 0.
    prof=[
        (4.38,-6.9-spacer,0,'seat'), (4.38,-3.37-spacer,0,'seat'),
        (6.17,-3.37-spacer,0,steel), (6.36,-3.30-spacer,0,'seat'),
        (6.43,-3.17-spacer,0,steel), (7.47,-3.17-spacer,1,steel),
        (7.82,-3.08-spacer,1,steel), (7.98,-2.92-spacer,1,steel),
        (8.00,-2.76-spacer,1,steel), (8.00,-1.13,1,steel),
        (7.97,-.89,1,'bright'), (7.83,-.72,1,'bright'),
        (7.31,-.455,.59,'bright'), (6.7,-.19,0,steel),
        (6.49,-.075,0,steel), (6.12,0,0,face)]
    if not attachment:
        if burr in (4,2):
            # Two deliveries of fasteners. A lead-in on one, a narrow
            # broached relief on the other. Leave full land for the dab.
            if burr==4:
                prof.extend([(4.86,0,0,face),(4.52,-.13,0,'seat'),
                             (4.22,-.13,0,'steel')])
            else:
                prof.extend([(5.5,0,0,'steel'),(5.36,-.07,0,'seat'),
                             (5.04,-.12,0,face),(4.78,-.12,0,face)])
        prof.extend([
            (3.89,0,0,face), (3.73,-.039,0,'bright'), (3.48,-.17,.55,'steel'),
            (3.24,-.34,1,'steel'), (3.18,-.445,1,'socket'),
            (3.18,-2.03,1,'socket'), (3.07,-2.14,1,'socket'),
            (2.74,-2.18,0,'seat'), (2.52,-2.20,0,'socket')])
    key='Hex clamp' if clamp else 'Hex clip' if attachment else 'Socket head %02d'%burr
    old=ob.data
    ob.data=spin(k,key,prof,m,burr=burr,torqued=True)
    ob.modifiers.clear()
    ob.rotation_euler=(pi/2,angle,0.)
    if old is not None and not old.users: bpy.data.meshes.remove(old)


def bearing(k, root, m, x, y, z):
    # Local Z above rib crown. Two full annuli, no discs drawn over the shank.
    bedding=[
        (9.97,-.46,0,'seat'),(10.2,.03,0,'seat'),(10.2,.29,0,'seat'),
        (10.09,.46,0,'seat'),(9.93,.53,0,'seat'),(4.41,.53,0,'seat'),
        (4.41,-.46,0,'seat')]
    washer=[
        (9.46,.43,0,'steel'),(9.66,.55,0,'steel'),(9.7,.71,0,'bright'),
        (9.56,.88,0,'bright'),(9.16,1.08,0,'steel'),(8.79,1.17,0,'washer'),
        (4.47,1.17,0,'seat'),(4.47,.43,0,'seat')]
    for name,prof in [('Back ring',bedding),('Load washer',washer)]:
        muted=x>0 and abs(z-.09)<1e-5 and name=='Load washer'
        if muted:
            prof=[(r,d,f,'satin' if mat=='washer' else mat) for r,d,f,mat in prof]
        data=spin(k,name+(' dull' if muted else ''),prof,m,through=True,n=48)
        k._obj(name,data,(x,y,z),(pi/2,0,0),root)


def trapped(k,root,m,x,z,j):
    """Squeeze round a back ring. Mastic stays under the pressed shoulder,
    breaks the bearing line where the washer was tightened against it."""
    loops=[]
    for i in range(61):
        a=i*tau/60
        w=(.65+.18*sin(3*a+j)+.23*sin(9*a-j)+.12*cos(16*a+j))
        # Don't spill over the flatted edge of the pressing.
        w*=.09+.91*sin(a)**2
        if j==2: w*=.42+.39*sin(2*a+1.2)
        h=.47*(.91+.15*sin(7*a+j))
        loop=[]
        for dr,b in ((-.36,-.24),(1.,-.18),(.96,.06),(.54,.45),
                      (.24,.78),(-.04,1.),(-.34,.9)):
            r=.001*(10.16+dr*(w if dr>0 else 1))
            loop.append((x+cos(a)*r,base.RIB_Y-.001*b*h,z+sin(a)*r))
        loops.append(loop)
    # Close the profile around the fastener with a single shared seam.
    n=len(loops[0])
    v=[p for row in loops[:-1] for p in row]
    faces=[]
    for i in range(60):
        for l in range(n):
            a=i*n+l
            b=i*n+(l+1)%n
            faces.append((a,(a+n)%len(v),(b+n)%len(v),b))
    o=k.mesh('Washer mastic',v,faces,m['fillet'],root)
    o.data.polygons.foreach_set('use_smooth',[True]*len(faces))


def witness(k, root, mat, x, z, angle, scale=1):
    """A small brush dab across one torqued head, washer and cap.
    Follow a flat. Dimensions of the stroke in mm from the crown plane of
    the pressed cap. The ends disappear into the two painted surfaces."""
    path=[ # radius, height, half width, brush drift, build
        (5.22,4.46,.19,-.27,.017),(5.44,4.5,.42,-.23,.079),
        (5.95,4.5,.53,-.19,.120),(6.19,4.5,.61,-.18,.129),
        (6.45,4.42,.62,-.15,.148),(6.67,4.31,.61,-.14,.130),
        (6.83,4.12,.64,-.13,.157),(6.91,3.82,.67,-.11,.135),
        (6.93,3.36,.71,-.08,.116),(6.925,2.38,.68,.02,.129),
        (6.91,1.63,.66,.06,.128),(6.98,1.32,.69,.08,.169),
        (7.21,1.19,.66,.11,.185),(7.77,1.17,.62,.15,.123),
        (8.58,1.17,.57,.18,.100),(8.92,1.15,.61,.20,.122),
        (9.29,1.02,.62,.19,.125),(9.54,.88,.56,.19,.117),
        (9.72,.59,.56,.22,.136),(10.0,.52,.57,.25,.112),
        (10.19,.29,.54,.26,.107),(10.26,.09,.55,.27,.142),
        (10.62,.00,.57,.31,.121),(11.17,0,.52,.36,.106),
        (11.87,0,.41,.35,.083),(12.28,0,.21,.29,.040),(12.44,-.035,.09,.22,.019)]
    loops=[]
    c,s=cos(angle),sin(angle)
    for i,(r,h,width,drift,lift) in enumerate(path):
        r0,h0=path[max(0,i-1)][:2]
        r1,h1=path[min(len(path)-1,i+1)][:2]
        slope=atan2(h1-h0,r1-r0)
        section=[]
        for u,v in ((-.93,-1.25),(.92,-1.25),(1.,.14),(.84,.74),
                    (.49,1.),(.02,.87),(-.60,.94),(-.91,.66),(-1.,.21)):
            d=drift+u*width*scale
            radius=r-sin(slope)*v*lift
            y=base.RIB_Y-.001*(h+cos(slope)*v*lift)
            section.append((x+.001*(radius*c-d*s),y,z+.001*(radius*s+d*c)))
        loops.append(section)
    loft(k,'Torque check',mat,loops,root)


def fastener(k, root, m, s, j, ob, rng):
    point=(s*abs(base.PAGE_PIN[0]),base.PAGE_PIN[1],BOLTS[j])
    clip=s<0 and abs(point[2]-base.PAGE_PIN[2])<1e-5
    angle=rng.uniform(-pi/6,pi/6)
    if (s,j)==(1,4): angle=-.052
    burr=BURRS.get((s,j),0)
    ob.location=point
    bolt_head(k,m,ob,angle,burr=burr,attachment=clip)
    bearing(k,root,m,point[0],base.RIB_Y,point[2])
    if (s,j) in WITNESS:
        flat=(WITNESS[s,j]+.5)*pi/3-angle
        if s>0: trapped(k,root,m,point[0],point[2],j)
        witness(k,root,m['check' if s>0 and j==2 else 'lacquer'],
                point[0],point[2],flat,1.63 if j==4 else 1.16)


def cap_joint(k,root,m):
    """The second squeeze line is under the removable cap. The extrusion
    sits between the curved web and the inside heel of the inset section.
    Where the lip was wiped flush only a little of the compound shows."""
    rows=[]
    for j in range(238):
        z=-228.+j*1.96
        w=.61+.15*cos(.11*z)+.083*sin(.387*z+.74)+.042*sin(1.396*z)
        w+=.39*exp(-((z-30.)/8.)**2)+.28*exp(-((z+83.)/19.)**2)
        w*=1.-.61*exp(-((z+36.)/26.)**4)
        w*=min(1.,.13+.15*j,.14+.13*(237-j))
        d=.086*cos(z*.36)+.038*sin(z*1.45)+.067*cos(z*.16)
        section=[]
        # Counter-clockwise from the strip captive in the cap.
        for x,y in ((.57,62.4),(.61,59.2),(-.68,59.06),(-1.41,59.35),
                    (-1.36,59.94),(-1.20,60.36),(-.87,60.67),(-.49,60.98),
                    (-.25,61.26),(-.19,61.68),(.05,62.26),(.36,62.42)):
            section.append(((223.+x*(w if x<0 else 1))*.001,-(y+d)*.001,z*.001))
        rows.append(section)
    loft(k,'Cap bedding',m['bead'],rows,root)


def thread_ends(k,root,cloth):
    """A few snags in the woven edge, joined in one mesh. Interpolate
    the same anchor points in both poses of the parent webbing."""
    ends=[(14,16,.38,-.16),(18,19,.49,.06),(19,21,.84,-.31),(23,26,.43,.25),
          (29,33,.61,-.09),(34,38,.31,.16),(48,50,.5,.13)]
    def bundle(key):
        vv=[];ff=[]
        for ix,(start,end,h,shift) in enumerate(ends):
            n=5
            o=len(vv)
            for i in range(10):
                u=i/9.
                t=start+(end-start)*u
                a=int(t)
                def at(c):
                    return key.data[24*a+c].co.lerp(key.data[24*(a+1)+c].co,t-a)
                up=(at(11)-at(23)).normalized()
                side=(at(13)-at(9)).normalized()
                tip=sin(pi*u)
                loc=at(11)+up*(.001*(h*tip-.078))+side*(.001*shift*tip*cos(5*u+ix))
                for j in range(n):
                    q=tau*j/n
                    vv.append(loc+.000063*(up*cos(q)+side*sin(q)))
            # along x width gives the fabric normal. The section runs
            # from the width direction to the normal around this tangent.
            ff.append(tuple(reversed(range(o,o+n))))
            for i in range(9):
                for j in range(n):
                    a=o+i*n+j; b=o+i*n+(j+1)%n
                    ff.append((a,b,b+n,a+n))
            ff.append(tuple(range(o+n*9,o+n*10)))
        return vv,ff
    data=cloth.data.shape_keys
    v,f=bundle(data.key_blocks[0])
    yarn=k.mat('Selvedge yarn','998F7A',.01,.81)
    ob=k.mesh('Snagged picks',v,f,yarn,root,smooth=True)
    ob.shape_key_add(name='HATCH_Rest')
    ob.data.shape_keys.name='HATCH_Threads'
    for k1 in list(data.key_blocks)[1:]:
        pose=ob.shape_key_add(name=k1.name)
        points,_=bundle(k1)
        for p,q in zip(pose.data,points):
            p.co=q
    action=data.animation_data.action
    ad=ob.data.shape_keys.animation_data_create()
    ad.action=action
    ad.action_slot=action.slots[0]


def cloth_finish(k):
    """Dull tape, woven borders, warm grey warp showing through on the fold."""
    mat=k.mat('Keeper web','7C796C',.012,.73)
    g=Finish(mat)
    u=g.attr('Along')
    v=g.attr('Across')
    # Use material coordinates so the weave stays attached as the loop bends.
    coords=g.node('CombineXYZ')
    g.put(u,coords.inputs[0])
    g.put(v,coords.inputs[1])
    p=coords.outputs[0]
    coarse=g.noise('Worn patch',.17,2,p)
    nap=g.noise('Nap',4.7,1.4,p)
    pick=g.op('SINE',g.op('MULTIPLY_ADD',u,15.2,nap))
    warp=g.op('SINE',g.op('MULTIPLY_ADD',v,19.5,coarse))
    basket=g.op('MULTIPLY',pick,warp)
    rib=g.op('MULTIPLY_ADD',basket,.33,g.op('MULTIPLY_ADD',pick,.22,nap))
    cloth=g.mix(coarse,'414943','676B67','Dressed cotton')
    guard=g.op('ABSOLUTE',g.op('SUBTRACT',g.op('ABSOLUTE',v),4.27))
    border=g.remap(guard,.53,.29)
    cloth=g.mix(border,cloth,'292C29','Woven selvedge')
    # Narrow binder thread, broken at the raised weft.
    seam=g.op('ABSOLUTE',g.op('SUBTRACT',v,3.72))
    tie=g.op('SINE',g.op('MULTIPLY_ADD',u,3.2,coarse))
    stitch=g.op('MULTIPLY',g.remap(seam,.21,.086),g.remap(tie,-.26,.4))
    cloth=g.mix(stitch,cloth,'8A867B','Warp binder')
    rib=g.op('MULTIPLY_ADD',stitch,.82,rib)
    color=g.vec('SCALE',cloth,g.op('MULTIPLY_ADD',rib,.38,.74))
    g.put(.09,g.pb.inputs['Sheen Weight'])
    g.finish(color,g.op('MULTIPLY_ADD',nap,.32,.54),g.bump(rib,.000089,.61))
    return mat


def keeper(k,root,m):
    """Spare keeper captured against the inboard face of the right post.
    Two plies under a pressed strap bridge. Only the unsupported fold flexes.
    All lengths in mm in the local rail section.
    """
    from mathutils import Vector, Matrix
    z0=-36.
    # Dogleg to pinch two plies, backed by the enamel. Round both free
    # edges. Bridge is on the 219 mm side flat between the two rolled edges.
    rim=[]
    dog=[(-12.,.0),(-6.93,.0),(-6.61,.09),(-5.69,1.29),(-5.33,1.42),
         (5.33,1.42),(5.69,1.29),(6.61,.09),(6.93,.0),(12.,.0)]
    for z,t in dog:
        row=[]
        for x,d in ((.11,36.6),(.11,43.4),(-.02,43.74),(-.34,43.87),
                    (-.89,43.87),(-1.24,43.66),(-1.33,43.28),(-1.33,36.8),
                    (-1.23,36.4),(-.87,36.17),(-.29,36.17),(-.06,36.29)):
            row.append(((219+x-t)*.001,-.001*d,(z0+z)*.001))
        rim.append(row[::-1])
    loft(k,'Keeper bridge',m['washer'],rim,root)
    dolly=spin(k,'Keeper rivet',[(1.73,-.9,0,'seat'),(2.26,-.09,0,'seat'),
               (2.29,.16,0,'steel'),(2.16,.4,0,'bright'),(1.82,.65,0,'washer'),
               (1.24,.79,0,'steel'),(.57,.81,0,'seat'),(.45,.70,0,'seat')],m,n=28)
    for z in (-9.35,9.21):
        k._obj('Keeper rivet',dolly,(.21771,-.040,(z+z0)*.001),(0,-pi/2,0),root)
    pieces=[
        (5,((218.71,35.4),(218.71,38.9),(218.71,43.3),(218.71,46.3))),
        (16,((218.71,46.3),(218.71,55.7),(200.1,55.6),(193.,60.55))),
        (22,((193.,60.55),(183.,67.52),(182.,56.95),(191.,53.92))),
        (17,((191.,53.92),(202.,50.21),(218.04,52.2),(218.04,46.3))),
        (5,((218.04,46.3),(218.04,43.1),(218.04,39.75),(218.04,35.9)))]
    path=[]
    for i,(steps,points) in enumerate(pieces):
        a,b,c,d=[Vector((x,-y,z0)) for x,y in points]
        for j in range(1 if i else 0,steps+1):
            t=j/steps
            f=1-t
            p=a*f**3+3*f*f*t*b+3*f*t*t*c+d*t**3
            p.x+=.185*max(0.,218.-p.x)
            path.append(p)
    # Cross section, width and thickness with two raised reinforced borders.
    contour=[(-5.14,-.20),(-4.87,-.34),(-4.24,-.39),(-3.64,-.32),
             (-2.6,-.32),(0,-.32),(2.6,-.32),(3.64,-.32),(4.24,-.39),
             (4.87,-.34),(5.14,-.20),(5.19,.01),(5.08,.22),(4.80,.34),
             (4.24,.39),(3.64,.32),(2.6,.32),(0,.32),(-2.6,.32),
             (-3.64,.32),(-4.24,.39),(-4.80,.34),(-5.08,.22),(-5.19,.01)]
    along=[]; across=[]; weights=[]; loops=[]
    length=0.
    for j,p in enumerate(path):
        if j: length+=(p-path[j-1]).length
        tangent=(path[min(len(path)-1,j+1)]-path[max(0,j-1)]).normalized()
        normal=tangent.cross(Vector((0,0,1))).normalized()
        rate=max(0,min(1,(218.01-p.x)/25.7))
        tip=rate*rate*(3.-2.*rate)
        width=normal.cross(tangent)
        row=[]
        for g,h in contour:
            wave=.36*cos(.8*g+.22*length)+.18*sin(.51*g-.14*length)+.08*sin(length*1.6+g)
            off=g*(1.+.018*tip*sin(length*.33))
            # Compression under the bridge, full loft in the unsupported fold.
            thick=h*(.78+.22*min(1.,max(0.,(-p.y-47.)*.24)))
            q=p+width*off+normal*(thick+tip*wave)
            # Twist all the sections in one continuous field so that the
            # two lips of the fabric turn together at the tip.
            bend=max(0,min(1,(217.7-q.x)/25.9))
            tilt=1.11*sin(1.42*bend)**1.45
            cent=-50.-8.6*bend
            y=q.y-cent
            q.y=cent+y*cos(tilt)-off*sin(tilt)
            q.z=z0-6.25*bend+1.52*sin(bend*6.2)+y*sin(tilt)+off*cos(tilt)
            row.append(q*.001)
            weights.append((bend,bend*bend*(3.-2.*bend)))
            along.append(length)
            across.append(g)
        loops.append(row)
    ob=loft(k,'Keeper fold',cloth_finish(k),loops,root)
    attribute(ob.data,'Along',along)
    attribute(ob.data,'Across',across)
    fixed=ob.shape_key_add(name='HATCH_Rest')
    keys=ob.data.shape_keys
    keys.name='HATCH_Air at the rail'
    for n,sign in enumerate((1,-1)):
        pose=ob.shape_key_add(name='HATCH_Fold %d'%n)
        pivot=Vector((.218,-.046,z0*.001))
        for a,b,(rate,tip) in zip(fixed.data,pose.data,weights):
            # Bend at the exit from the bridge, carry the outer fold with it.
            lean=sign*(.145 if n==0 else .121)*min(1.,rate*5)
            twist=(.068 if n==0 else -.044)*tip
            q=Matrix.Rotation(lean,3,'Y')@(a.co-pivot)
            b.co=pivot+Matrix.Rotation(twist,3,'Z')@q
        wind=[(-39,-.6),(-4,.38),(17,.95),(41,-.39),(55,-.82),(76,.31),
              (91,.54),(110,-.77),(132,-.21),(151,.73),(178,-.60),
              (195,-.32),(214,.72),(245,-.53)]
        for fr,t in wind:
            pose.value=max(0,t*sign)
            pose.keyframe_insert(data_path='value',frame=fr)
    keys.animation_data.action.name='HATCH_Ventilation at the keeper'
    thread_ends(k,root,ob)


def build():
    col=base.group('HATCH')
    root=base.insert('HATCH',col)
    k=shared._Kit('HATCH_Detail')
    k.collection=col
    rng=random.Random(SEED)
    m=palette(k)
    im=pressure_map()
    turning(m['crown'])
    for kind in ('cold','cap','press'):
        press_finish(m[kind],im,kind=='cold',kind=='press')
    port=list(root.children_recursive)
    original={mat for o in port for mat in o.data.materials}
    door(k,next(o for o in port if o.name==P+'Door'),m,im)
    burnishes(k,root,m)
    for s in SIDES:
        branch=[o for o in port if o.location.x*s>0]
        parts={o.name[len(P):].split('.')[0]:o for o in branch}
        clamp(k,root,m,s,parts)
        stiffener(k,root,m,s,parts)
        bolts=sorted((o for o in branch if o.name.startswith(P+'Fastener')),key=lambda o:o.location.z)
        for j,ob in enumerate(bolts):
            fastener(k,root,m,s,j,ob,rng)
    cap_joint(k,root,m)
    keeper(k,root,m)
    # Release only the replaced materials from this copy of the shared insert.
    for mat in original:
        if not mat.users: bpy.data.materials.remove(mat)
