"""SEATS | 1969 MOCR. Local +Y is the desk. Components are linked meshes.

Keep one unscaled Empty per chair. CREW re-parents it to its stationary rig.
The back pivot is between the two stays. The leg spider turns independently
of the seat. All modelling dimensions are metres above the local finished floor.
The vinyl relief is sampled once at build time and baked into the meshes.
"""
import random
from math import pi, sin, cos, radians, tau, exp

import bpy
import base
import shared
import craft
import assets
import numpy as np
from mathutils.bvhtree import BVHTree

SEED = 19690720
N_CHAIRS = 22
N_CASTERS = 4
VACANT = 'BOOSTER'
FREE_BACK = 3  # fourth pattern, the loose chair
# Each list describes one manufacturing or use difference. One event per role.
FADED = {'BOOSTER','RETRO','SURGEON','CAP_L','EECOM','PROCED','MGR'}
REFIT = {'GUIDO','CAPCOM','CONTROL','FAO','OPS'}
# Degree of recline and a little drop at one slotted mounting point.
TILT = {'FIDO':(-1.9,.9),'CAP_L':(-2.5,1.2),'FLIGHT':(1.,-1.1),'OPS':(-3.4,-1.6)}
GRAZES = {'RETRO':1,'CAP_M':-1,'TELMU':1,'INCO':-1,'PROCED':-1,
          'PAO':1,'OPS':1,'DIR':-1}
BURNISHED = {'BOOSTER','GUIDO','CAP_L','CAPCOM','EECOM','PROCED','FLIGHT','PAO','MGR'}
RIPPLED = {'RETRO','CAP_M','GNC','AFLIGHT','MGR','DIR'}
MISALIGNED = {'BOOSTER':1,'FIDO':2,'CAP_M':2,'CAP_L':3,'TELMU':0,
              'INCO':2,'PROCED':2,'FAO':3,'OPS':2}
PATCH = {'CAP_L':-.086,'NETWORK':.106,'OPS':.112}
SCUFF = {'CAP_M':3,'CAP_L':3,'PROCED':2,'FIDO':2,'FAO':3}
# Only the leg spider turns here. Keep each pan and back locked to the
# individual at the desk. Bearings are limited by the nearer shelf fronts.
SPIDER = {'FIDO':-23.,'CAP_L':19.,'CAP_M':-8.,'PROCED':5.5,'FAO':29.}
SOFT = {'FIDO','SURGEON','CAP_M','GNC','PROCED','FLIGHT','PAO'}
# The desk_c clips have a wide left knee and the forearm to that side.
SHORT_LEFT = {'GUIDO','CAP_M','GNC','INCO','FLIGHT','PAO','MGR','DIR'}
PIVOT = (0., -.222, base.CHAIR_BACK-.182)
ARM_X = base.CHAIR_WIDTH/2 - .021
FOOT_RADIUS = .223
TYRE_R = .0235
TYRE_SIDES = 16
Z = base.SEAT_Z
PREFIX = 'SEATS_'
TOUCH = PREFIX+'Contact'
NAP = PREFIX+'Face'


def roll():
    """Filter the photograph to the size of a crease visible from the gallery.

    Use the larger folds of an embossed hide as relief in the vinyl. One texel
    here is 6.25 mm on the 400 mm sample. Only the resulting coordinates and
    weights on the linked meshes need to travel to the farm.
    """
    image=bpy.data.images.load(assets.path('brown_leather','disp'),check_existing=False)
    image.name=PREFIX+'Source'
    try:
        image.colorspace_settings.name='Non-Color'
        w,h=image.size
        data=np.empty((h,w,4),dtype='f')
        image.pixels.foreach_get(data.ravel())
        d=data[:,:,0].reshape(64,h//64,64,w//64).mean(axis=(1,3))
    finally:
        bpy.data.images.remove(image)
    return np.clip((d-d.mean())/max(float(d.std()),1e-5),-2.6,2.6)


def facing(mesh,kind,uneven,refit,hide):
    """Low relief confined to the rear skin, inside the binding and stays."""
    profile=PROFILE if refit else PLAIN
    first=18*BACK_RING
    last=len(profile)*BACK_RING
    co=np.empty((len(mesh.vertices),3),dtype='f')
    mesh.vertices.foreach_get('co',co.ravel())
    panel=co[first:last]
    x,y,z=panel.T
    # Different cuts off the same roll, including bias pieces.
    a=.46*kind-1.47*uneven+.82*refit
    u=(cos(a)*x-sin(a)*z)*160+29*kind+23*uneven
    v=(sin(a)*x+cos(a)*z)*160-36*kind+9*uneven
    i,j=np.floor(u).astype(int),np.floor(v).astype(int)
    u,v=u-i,v-j
    high=(1-u)*((1-v)*hide[j%64,i%64]+v*hide[(j+1)%64,i%64])
    high+=u*((1-v)*hide[j%64,(i+1)%64]+v*hide[(j+1)%64,(i+1)%64])
    edge=np.maximum(abs(x)/.177,abs(z)/.158)
    weight=np.clip((1.-edge)*7.,0.,1.)
    high*=weight
    y-=high*(.00056 if uneven else .00041)
    # Lower corners go grey where the dished panel flexes over the frame.
    tone=np.ones(len(mesh.vertices),dtype='f')
    rub=np.exp(-((abs(x)-.122)/.042)**2-((z+.081)/.095)**2)
    tone[first:last]+=high*.081+weight*(rub*.29-.15*np.exp(-((z+.045)/.110)**2))
    if uneven and kind==2:
        # Wear inside the lower binding where the vinyl rubs the frame.
        # One side takes the strain. Leave the middle a little darker.
        rub=np.exp(-((z+.111+.124*x)/.025)**2-((x+.057)/.105)**2)
        tone[first:last]+=weight*(.46*rub-.18*np.exp(-((z+.022)/.081)**2))
    if refit:
        # Recovered in two pieces. A heat weld outlines a shallow, padded
        # insert about an inch in from the piping. Leave the stays exposed.
        s=np.repeat(np.array([size for size,d in profile[18:]]),BACK_RING)
        pressed=np.exp(-((s-.805)/.014)**2)
        y+=.0035*pressed-.0044*np.clip((.80-s)*16,0.,1.)
        tone[first:last]*=1.-.45*pressed+.21*np.exp(-((s-.842)/.043)**2)
        # Keep the centre of the dished insert level with its innermost ring.
        co[last+1,1]-=.0044
    mesh.vertices.foreach_set('co',co.ravel())
    mesh.update()
    mesh.attributes.new(NAP,'FLOAT','POINT').data.foreach_set('value',tone)


def patina(mat):
    nt=mat.node_tree
    color=craft.principled(mat).inputs['Base Color']
    attr=nt.nodes.new('ShaderNodeAttribute')
    attr.attribute_name=NAP
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type='MULTIPLY'
    tint.inputs[0].default_value=1
    nt.links.new(color.links[0].from_socket,tint.inputs[1])
    nt.links.new(attr.outputs['Fac'],tint.inputs[2])
    nt.links.new(tint.outputs[0],color)


def polish(mat,rough_drop,colour):
    """Hand wear, strongest at a pull point or under an elbow."""
    nt=mat.node_tree
    shader=craft.principled(mat)
    incoming=shader.inputs['Base Color']
    roughness=shader.inputs['Roughness']
    link=nt.links.new
    mask=nt.nodes.new('ShaderNodeAttribute')
    mask.attribute_name=TOUCH
    tint=nt.nodes.new('ShaderNodeMixRGB')
    tint.blend_type='MULTIPLY'
    tint.inputs[2].default_value=(*colour,1.)
    link(mask.outputs['Fac'],tint.inputs[0])
    link(incoming.links[0].from_socket,tint.inputs[1])
    link(tint.outputs[0],incoming)
    rub=nt.nodes.new('ShaderNodeMath')
    rub.operation='MULTIPLY_ADD'
    rub.inputs[1].default_value=-rough_drop
    link(mask.outputs['Fac'],rub.inputs[0])
    link(roughness.links[0].from_socket,rub.inputs[2])
    link(rub.outputs[0],roughness)


def contact_map(mesh,part,kind):
    """Keep the reach on the upholstery in local space, even after rig binding."""
    def reach(v):
        x,y,z=v.co
        if part=='ArmR':
            return min(1.,max(0.,(z-.564)*150.))*exp(-((y+.02)/.108)**4)
        if part=='Pad':
            return min(1.,max(0.,(z-Z+.04)*32.))*exp(-((x+.014)/.164)**4-((y+.051)/.145)**2)
        # Palms catch the top roll, fingertips hook around the back.
        x0=(.117,-.101,.078,-.065)[kind]
        width=.057+.006*kind
        primary=exp(-((x-x0)/width)**2-((z-.151+.17*(x-x0))/.079)**2)
        secondary=exp(-((x+.89*x0)/.072)**2-((z-.172)/.051)**2)
        return min(1.,1.19*primary+.55*secondary)
    att=mesh.attributes.new(TOUCH,'FLOAT','POINT')
    att.data.foreach_set('value',[reach(v) for v in mesh.vertices])


def materials():
    out = {}
    def finish(name, col, rough, metal=0., variation=.0):
        m = bpy.data.materials.new(PREFIX+name)
        m.diffuse_color = shared._rgba(col)
        m.roughness, m.metallic = rough, metal
        m.use_nodes = True
        s = m.node_tree.nodes.get('Principled BSDF')
        s.inputs['Base Color'].default_value = m.diffuse_color
        s.inputs['Roughness'].default_value = rough
        s.inputs['Metallic'].default_value = metal
        if variation:
            craft.vary(m, hue=.017, value=variation, rough=.14, scale=7., seed=3.1)
        out[name] = m
        return m
    finish('Hide', '4C5250', .39, variation=.25)
    finish('Tired', '786C5C', .455, variation=.24)
    finish('Refit', '323F46', .355, variation=.17)
    finish('Vacant', '67605A', .34, variation=.20)
    finish('Boxing', '686B65', .38, variation=.17)
    finish('RubbedBoxing', 'E5DFD3', .30, variation=.10)
    finish('Cord', '827E75', .385, variation=.23)
    finish('ShinedCord', 'F1E9D8', .225, variation=.14)
    finish('Rebound', '5C686D', .295, variation=.20)
    finish('GreyCord', '626B6B', .34, variation=.21)
    finish('Buff', 'A19074', .444, variation=.25)
    finish('OldCord', 'B39F82', .39, variation=.19)
    # Wear has smoothed the peaks of the embossed edge on the loose chair.
    for name in ('RubbedBoxing','ShinedCord'):
        shader=craft.principled(out[name])
        shader.inputs['Coat Weight'].default_value=.76
        shader.inputs['Coat Roughness'].default_value=.165
        shader.inputs['Sheen Weight'].default_value=.57
        shader.inputs['Sheen Roughness'].default_value=.61
    polish(out['RubbedBoxing'],.115,(.57,.55,.51))
    finish('Apron', '434140', .355, variation=.21)
    finish('Chamfer', 'A2A199', .36, .57, .14)
    # The management row has a different grain to the vinyl. The soft
    # highlight under the strip comes from the tops of the embossed ridges.
    for stock,tone,sheen in (('Hide','626464',.26),('Tired','81725F',.25),
                             ('Refit','36474C',.16)):
        cloth=finish('Satin'+stock,tone,.414 if stock=='Tired' else .372,variation=.20)
        satin=craft.principled(cloth)
        satin.inputs['Sheen Weight'].default_value=sheen
        satin.inputs['Sheen Roughness'].default_value=.79
        satin.inputs['Coat Weight'].default_value=.13 if stock=='Tired' else .21
        satin.inputs['Coat Roughness'].default_value=.38
        polish(cloth,.12,(.37,.36,.33))
        patina(cloth)
    finish('Binding', '433B36', .43)
    finish('Fold', 'B5B1A6', .31, .61, .19)
    finish('Cap', 'BDBAB4', .36, .62, .20)
    finish('Channel', '453D35', .36, .24, .17)
    finish('Ebonite', '363637', .38, variation=.14)
    finish('Polish', '524A43', .285, variation=.17)
    finish('Clamp', 'A5A49B', .42, .55, .13)
    finish('Sleeve', 'C2BFB5', .385, .42, .14)
    finish('EdgeRoll', '6B685F', .39, variation=.24)
    finish('PanLip', '817A6D', .43, .46, .17)
    finish('Steel', '9F9E9A', .342, .68, .15)
    finish('ShoeRub', '6F675C', .53, .47, .32)
    finish('Bare', 'BFBFBD', .31, .66, .19)
    finish('Nickel', shared.DURAL, .245, .87, .10)
    finish('Enamel', '404241', .36, .32, .14)
    finish('Tyre', '31302E', .68)
    finish('Hood', 'ADABA3', .39, .50, .22)
    finish('Shadow', shared.CARBON, .46)
    finish('Braid', 'A7947B', .59, variation=.35)
    finish('Repair', 'A29B87', .415, variation=.21)
    finish('Oilcloth', '473E35', .36, variation=.19)
    for label,tone in (('Worsted','777D82'),('Lap','424952'),('Hem','272930'),
                       ('Press','929698')):
        m=finish(label,tone,.655,variation=.24)
        bs=craft.principled(m)
        bs.inputs['Sheen Weight'].default_value=.73
        bs.inputs['Sheen Roughness'].default_value=.72
    polish(out['Polish'],.126,(.78,.81,.83))
    for name in ('Hide','Tired','Refit','Vacant'):
        polish(out[name],.144,(.36,.34,.33))
        if name!='Vacant':
            patina(out[name])
    for name in ('Boxing','Buff','Rebound','Cord','GreyCord','OldCord'):
        polish(out[name],.115,(.44,.41,.36))
    polish(out['ShinedCord'],.065,(.67,.61,.54))
    return out


class Skin:
    """Join small disconnected solids with individual face finishes in one mesh."""
    def __init__(self):
        self.points, self.faces, self.names, self.slots, self.smooth = [], [], [], [], []

    def face(self, ids, mat, smooth=True):
        if mat not in self.names:
            self.names.append(mat)
        self.faces.append(tuple(ids))
        self.slots.append(self.names.index(mat))
        self.smooth.append(smooth)

    def loft(self, rows, mat, *, caps=True, smooth=True, centres=(None,None), strips=None):
        # Consecutive rings oriented CCW around the direction of travel.
        start, n = len(self.points), len(rows[0])
        for j,row in enumerate(rows):
            assert len(row)==n
            a = len(self.points)
            self.points.extend(row)
            if j:
                name = mat if isinstance(mat,str) else mat[j-1]
                for i in range(n):
                    b, c = a+i, a+(i+1)%n
                    finish=strips.get((name,i),name) if strips else name
                    self.face((b-n,c-n,c,b),finish,smooth)
        if caps:
            for ring,corner,pole in ((start,0,centres[0]),(a,-1,centres[1])):
                label = mat if isinstance(mat,str) else mat[corner]
                order = list(range(ring,ring+n))
                if not corner:
                    order.reverse()
                if pole is None:
                    self.face(order,label,False)
                else:
                    # A bowed surface cannot end in a flat n-gon.
                    end=len(self.points)
                    self.points.append(pole)
                    for j,i in enumerate(order):
                        self.face((order[j-1],i,end),label)

    def spin(self, material, xr, yr, section, sides=12, axis='Z', phase=0.):
        rings = []
        for h,r in section:
            row = []
            for i in range(sides):
                t = i*tau/sides + phase
                u,v = xr+r*cos(t), yr+r*sin(t)
                row.append((u,v,h) if axis=='Z' else ((h,u,v) if axis=='X' else (v,h,u)))
            rings.append(row)
        self.loft(rings,material)

    def mesh(self, name, mats):
        mesh=bpy.data.meshes.new(PREFIX+name)
        mesh.from_pydata(self.points,[],self.faces)
        for label in self.names:
            mesh.materials.append(mats[label])
        mesh.polygons.foreach_set('material_index', self.slots)
        mesh.polygons.foreach_set('use_smooth', self.smooth)
        mesh.update()
        return mesh


def rounded(a,b,r,steps=3,nx=1,ny=1):
    """Half spans, corner radius, steps per quarter circle and per flat."""
    ring=[]
    for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for i in range(steps+1):
            angle = (j+i/steps)*pi/2
            ring.append((sx*(a-r)+r*cos(angle),sy*(b-r)+r*sin(angle)))
        x,y = ring[-1]
        span = nx if j%2==0 else ny
        ring.extend((x*(1-2*i/span) if j%2==0 else x,
                     y*(1-2*i/span) if j%2==1 else y) for i in range(1,span))
    return ring


def slab(g,name,centre,dims,r,edge,steps=2):
    cx,cy,cz=centre
    w,d,h=(k*.5 for k in dims)
    rings=[]
    for z,k in ((-h,edge),(-h+edge,0.),(h-edge,0.),(h,edge)):
        rings.append([(cx+x,cy+y,cz+z) for x,y in rounded(w-k,d-k,max(.0004,r-k),steps)])
    g.loft(rings,name)


def seat(empty=False, soft=False):
    """Pressed dish with rolled skirt. Z is the loaded surface under the hip."""
    g=Skin()
    # The centre clears the deep compression of the sitting clips. The flat
    # rim rises to the welt, so the cushion reads thin seen across the aisle.
    a,b=.224,base.CHAIR_DEPTH*.5-.025
    pan=[]
    for s,z in ((.58,-.135),(.76,-.133),(.912,-.112),(.950,-.102),
                (.957,-.095),(.957,-.086),(.920,-.081),(.82,-.086),
                (.665,-.111),(.5,-.115)):
        pan.append([(x,y-.014,Z+z) for x,y in rounded(a*s,b*s,.044*s,3,6,4)])
    g.loft(pan,['Enamel']*4+['Steel' if empty else 'PanLip','Enamel','Binding','Binding','Binding'])
    def ring(s,z):
        row=[]
        for x,y in rounded(a*s,b*s,.048*s,3,8,6):
            u,v=x/a,y/b
            scoop=(1-u*u)*(1-v*v)
            front=max(v,0.)**3
            # A short raised bolster each side of the compressed centre.
            dz=(.030*scoop if empty else -.011*scoop+.033*u**4)-.004*front
            if not empty:
                # Loaded, the back edge bows between the two rising side rolls.
                rear=max(0.,-v)**5
                dz-=.014*rear*(1.-u*u)
                dz-=.006*rear*exp(-((u-.48)/.19)**2)
                y+=.010*rear*(1.-u*u)
                # A short diagonal tuck runs out from the seat seam into
                # the skirt. The pan beneath it retains its stamped edge.
                p=(u if soft else -u)+.54+(z+.025)*4.3
                tuck=rear*exp(-((z+.036)/.039)**2)
                y+=tuck*(.009*exp(-(p/.095)**2)-.006*exp(-((p-.18)/.17)**2))
                dz-=tuck*.010*exp(-((p-.05)/.24)**2)
            if soft:
                dz-=.014*front*(1-.65*u*u)
            row.append((x,y-.014,Z+z+dz*max(0.,min(1.,1+z*10))))
        return row
    profile=((.57,-.119),(.798,-.096),(.94,-.085),(.984,-.077),(1.,-.062),
             (1.,-.032),(.994,-.024),(1.,-.020),(.999,-.016),(.983,-.014),
             (.968,-.002),(.927,.009),(.84,.011),(.66,.011),(.44,.011),(.19,.011))
    rings=[ring(*r) for r in profile]
    cover=['Hide']*6 if empty else ['Apron']*2+['Hide']*4
    cord='Cord' if empty else 'EdgeRoll'
    g.loft(rings,['Binding','Binding']+['Apron']*4+[cord,cord,'Binding']+cover,
           centres=(None,(0,-.014,Z+(.041 if empty else 0.))))
    return g


def pull(x,z,kind,uneven):
    """Cover tension inside the hem. Let the shallow puckers die at the welt."""
    u=.18-abs(x)
    edge=min(u,.164-abs(z))
    if edge<=0: return 0.
    side=1 if x>0 else -1
    # Alternating fasteners take most of the slack on a skewed wrap.
    loaded=(1,-1,-1)[kind] if uneven else (-1,-1,1)[kind]
    inset=0.
    for top in (1,-1):
        v=.144-z*top
        phase=kind+side*top+(.92 if uneven else 0.)
        slope=.42+.24*sin(phase*2.7+top)
        length=.078+.028*cos(phase+side+3.)
        w=.016+.105*u
        t=(v-slope*u+.009*sin(3.*phase+u*24.))/w
        amp=.0057+.0018*cos(phase+side+1)
        if side*top!=loaded:
            amp*=.14 if top>0 else .41
        if top>0 and kind==1:
            amp*=.60
        inset+=amp*exp(-((u-.032)/length)**2)*(exp(-t*t)-.41*exp(-((t-1.6)/1.1)**2))
    dx=x-(.102,-.114,.055)[kind]
    inset+=.0045*exp(-(dx/.052)**2-((z-.118+dx*.23)/.018)**2)
    f=min(1.,edge/.030)
    return inset*f*f*(3-2*f)


def _panel(shape, uneven, x, z, d):
    """Upholstery laid round a dished shell. Origin at the back swivel."""
    a,b,bow,_,barrel,kind=shape
    u,v=x/a,z/b
    square=1-u*u
    y=d+bow*u*u-.0065*v
    # The cover rolls up into the crown. The gentle outward swell keeps the
    # back from disappearing under the last row's almost overhead strip.
    blend=max(0.,min(1.,(.016-d)/.046))
    y+=barrel*(.8*v*v+.20*v)*blend
    z-=(.006-.0015*sin(bow*110.))*square*v**3
    if kind==FREE_BACK:
        # Top of the unladen back, rounded off where it is pulled out by hand.
        crown=max(v,0.)**4
        z-=.025*crown*square*(1-.32*u)
        # Rounded rear lip under the palm. The high spot takes the strip reflection.
        lip=exp(-((d+.012)/.011)**2)
        z+=.004*crown*lip*(.69-.39*u)
        y+=crown*(.54*d+.003)+.006*u*u*v*v
        z-=.005*crown*exp(-((u+.37)/.19)**2)
        y+=.013*blend*max(v,0.)**3
        y+=.007*exp(-((u+.40)/.34)**2-((v-.716-.123*u)/.104)**2)*blend
        y-=.009*exp(-((u-.50)/.47)**2-((v-.63+.18*u)/.156)**2)*blend
        # The sewn return bends down at the rear.
        z-=crown*.0095*max(0.,min(1.,(-d-.002)/.022))
        return x,y,z

    y+=.013*max(0.,v)**2*blend
    if d<-.022:
        rear=min(1.,(-.022-d)/.008)
        # The rear facing bellies out below the shoulder of the welt.
        # Three different patterns, each with a slack side and a taut side.
        crest=(.40,.62,.48)[kind]+(.23 if uneven else -.14)*u
        if uneven and kind==2:
            crest=.62-.155*u-.16*u*u
        fullness=(.016,.008,.019)[kind]*exp(-((v-crest)/.29)**2)
        y-=(fullness-.003*(1.-v*v))*square*rear
        # Pressure inside the binding squeezes the foam into a softer lip.
        inset=.0037+.0023*sin(4.2*u+kind)
        y+=inset*exp(-((v-.82)/.052)**2)*square*rear
        y-=.007*exp(-((abs(u)-.70)/.143)**2-((v-.065)/.76)**2)*rear
        # The cover gathers where the lower corners are crimped into the stay.
        h=v+.56-.22*u*u+.16*u
        pull_side=(1 if uneven else -1)*(.4 if kind==0 else .62)
        dent=exp(-((u-pull_side)/.48)**2)*rear
        y-=.0097*exp(-(h/.21)**2)*dent
        y+=.004*exp(-((h-.18)/.104)**2)*dent
        # A long draw from a low fixing to the opposite upper corner.
        # It goes slack half way up. On the loose covers another short
        # gathering runs toward the centre, under the shoulder of the pad.
        t=u*(-1 if uneven else 1)
        y+=rear*.0028*exp(-((t+.32)/.37)**2-((v-.35*t+.13-.06*kind)/.092)**2)
        if uneven:
            y+=rear*.0037*exp(-((t-.29)/.45)**2-((v+.27*t-.54)/.081)**2)
            y-=rear*.0025*exp(-((t-.24)/.39)**2-((v+.23*t-.42)/.096)**2)
            if kind==2:
                y+=rear*.006*exp(-((u+.5)/.22)**2-((v-.5+.53*(u+.5))/.122)**2)
        # The bottom welt stands proud across the span between metal stays.
        y-=.018*exp(-((v+.943)/.129)**2)*square*min(1.,(-.022-d)/.015)
        y+=.0035*exp(-((v+.769+.054*u)/.066)**2)*square*rear
        y+=rear*pull(-x if uneven and kind==2 else x,z,kind,uneven)
    if uneven:
        # A cord pulls at both corners and wanders slightly in the groove.
        z+=(.0026*sin(31.*x+v+kind)+.0020*cos(59.*x-v*4))*v**4
        y+=.0034*cos(x*41.+v*2.+kind)*(u**4+v**4)
        if kind==2:
            # The softer covers round over at the shoulders. Keep both
            # rail ends on the same pivots where the stays enter below.
            shoulder=max(0.,(v+.42)/1.42)
            x-=.021*u*shoulder**2*(1.+.16*u)
            z-=.030*u**6*shoulder**2
            y-=.007*shoulder*u**4
            z+=.008*max(0.,-v)**4*u**4
    return x,y,z


# From front pad to backrest. The cord sits in a groove between the
# boxing (edge strip) and a slightly loose rear panel.
PROFILE=((.12,.041),(.4,.040),(.64,.039),(.79,.036),(.914,.032),(.966,.028),
         (.990,.022),(1.,.012),(1.,-.004),(.993,-.015),(.966,-.022),
         (.953,-.024),(.963,-.028),(.966,-.033),(.954,-.037),
         (.934,-.039),(.915,-.035),(.910,-.031),(.899,-.0315),(.842,-.034),
         (.823,-.0343),(.809,-.0346),(.801,-.0347),(.785,-.035),(.766,-.0353),
         (.725,-.0356),(.68,-.036),(.64,-.0363),(.59,-.0368),
         (.55,-.037),(.51,-.0372),(.47,-.0374),(.425,-.0376),(.38,-.0378),
         (.33,-.0379),(.28,-.038),(.23,-.038),(.17,-.038),(.105,-.038),(.048,-.038))
# Skip the extra rings along the heat weld for the original vinyl.
PLAIN=PROFILE[:20]+PROFILE[23:24]+PROFILE[25:]
BACK_STEPS=(4,24,16)
BACK_RING=len(rounded(.215,.182,.030,*BACK_STEPS))


def cut(kind):
    half_width=(.214,.218,.211,.219)[kind]
    rise=base.CHAIR_BACK-PIVOT[2]
    bow=(.042,.046,.038,.052)[kind]
    radius=(.033,.037,.035,.028)[kind]
    barrel=(.022,.020,.023,.003)[kind]
    return half_width,rise,bow,radius,barrel,kind


def backing_strips(g,shape,ripple):
    """Dark, round-ended vertical channels on LOOK 29. The metal strap and
    clamp screw pass over the channel at its lower end."""
    a=shape[0]
    # A single folded channel. Fraction across and depth behind the cover.
    section=((1.,.003),(.8,.007),(-.8,.007),(-1.,.003),(-1.,-.003),
             (-.91,-.0055),(-.66,-.007),(-.46,-.006),(-.40,-.004),
             (.40,-.004),(.46,-.006),(.66,-.007),(.91,-.0055),(1.,-.003))
    for side in (-1,1):
        rings=[]
        for h,width,d in ((-.143,.004,.031),(-.139,.0085,.033),(-.063,.0085,.034),
                          (.024,.0085,.033),(.120,.009,.037),(.134,.009,.038),
                          (.143,.0085,.036),(.148,.006,.034),(.151,.003,.031)):
            rings.append([_panel(shape,ripple,.874*a*side+x*width,h,y-d)
                          for x,y in section])
        # Only the two folded returns catch light along their length.
        folds={('Channel',i):'Fold' for i in (4,5,6,10,11,12)}
        g.loft(rings,['Channel']*6+['Steel','Fold'],strips=folds)
        # The upper end is secured with a shallow, domed trim screw.
        x,y,z=_panel(shape,ripple,.874*a*side,.124,-.043)
        g.spin('Enamel',z,x,[(y-.0015,.011),(y+.007,.011)],12,'Y')
        g.spin('Cap',z,x,[(y-.007,.003),(y-.006,.006),
                          (y-.004,.008),(y,.008)],12,'Y')


def back(kind=0, ripple=False, refit=False):
    """Padded wrap with the long shallow bow and a rolled rear line in LOOK 29."""
    g=Skin()
    shape=cut(kind)
    profile=PROFILE if refit else PLAIN
    a,b,_,radius,_,_=shape
    def ring(scale,d):
        return [_panel(shape,ripple,x,z,d) for x,z in
                rounded(a*scale,b*scale,radius*scale,*BACK_STEPS)]
    finish=(['Hide']*6+['Boxing']*4+['Binding']+['Cord']*5+['Binding']+
            ['Hide']*(len(profile)-18))
    if kind==FREE_BACK:
        # More of the rolled band shows where this top has been polished.
        finish[4:6]=['Boxing','Boxing']
        finish[10]='Boxing'
    trim=None
    if kind==FREE_BACK:
        # The old vinyl at the sides has not been rubbed pale by hands.
        # Keep the bright edge on the turned top, fading at the left corner.
        trim={('Boxing',i):'Hide' for i,(_,z) in
              enumerate(rounded(a,b,radius,*BACK_STEPS)) if z<b-.010}
    g.loft([ring(*p) for p in profile],finish, strips=trim,
           centres=((0,.041,0),_panel(shape,ripple,0,0,-.038)))
    backing_strips(g,shape,ripple)
    return g


# The repair tape bridges the narrow groove in the welt.
# Each section follows the crown contour, with the outward normal turning
# from the top towards the back.
WRAP=((*PROFILE[6],0.),(*PROFILE[7],0.),(*PROFILE[8],.08),(*PROFILE[9],.19),
      (.982,-.025,.31),(.970,-.0325,.46),(.956,-.037,.68),(.934,-.039,.98),
      (.899,-.037,1.),(*PROFILE[19],1.),(.785,-.036,1.),
      (.725,-.036,1.),(.68,-.036,1.))


def repair(kind,ripple,centre,shell):
    """A short replacement strip tucked right over a split in the welt."""
    g=Skin()
    shape=cut(kind)
    b=shape[1]
    # Press down on the real facing so the tail adheres over the insert.
    form=BVHTree.FromPolygons([v.co for v in shell.vertices],
                              [f.vertices[:] for f in shell.polygons])
    slope=.016 if centre<0 else -.016
    half=.023 if centre<0 else (.018 if kind==2 else .020)
    wrap=WRAP[:9]+tuple((size,-.036,1.) for size in
                       (.863,.827,.805,.784,.760,.725,.69,.66,.61,.591))
    rows=[]
    for j,(scale,d,turn) in enumerate(wrap):
        t=j/(len(wrap)-1)
        w=half*(.85 if t in (0.,1.) else 1.)
        theta=turn*pi/2
        row=[]
        for outer,sign in ((False,1),(True,-1)):
            for k in range(-3,4):
                col=sign*k/3.
                x=centre+col*w+t*slope
                z=b*scale+.006*col*t**3+.0011*sin(5*col)*t**10
                lift=.0015+.0005*sin(23.*t+col)*col if outer else -.0007
                pos=_panel(shape,ripple,x,z+lift*cos(theta),d-lift*sin(theta))
                if j>=9:
                    front=form.ray_cast((x,-.125,pos[2]),(0,1,0))[0]
                    if front is not None:
                        # One sheared corner has started to curl.
                        peel=.004*max(col,0.)**2*t**14
                        pos=(x,front.y-lift-peel,pos[2])
                row.append(pos)
        rows.append(row)
    g.loft(rows,'Repair')
    return g


def worn_corner(kind,ripple,side):
    """A rubbed patch and a nick in the scrim on an upper outside corner."""
    g=Skin()
    shape=cut(kind)
    a,b,_,r,_,_=shape
    for i,(mid,width) in enumerate(((1.05,.54),(.52,.134))):
        rows=[]
        path=WRAP[3:8] if i else WRAP[1:10]
        for j,(scale,d,turn) in enumerate(path):
            w=width*(.36+.64*sin(pi*j/(len(path)-1))**.6)
            ang=mid+(.042 if i else .083)*sin(j*1.6)
            row=[]
            for end,ext in ((-1,-.0007),(0,-.0007),(1,-.0007),
                            (1,.0011),(0,.0013),(-1,.0011)):
                az=ang-side*w*end
                theta=turn*pi/2
                dr=scale*r+ext*cos(theta)
                x=side*((a-r)*scale+dr*cos(az))
                z=(b-r)*scale+dr*sin(az)
                row.append(_panel(shape,ripple,x,z,d-ext*sin(theta)))
            rows.append(row)
        g.loft(rows,'Braid' if not i else 'Shadow')
    return g


def stays():
    g=Skin()
    for side in (-1,1):
        x=side*.190
        # Flat steel straps turn up under the pan and enter the side binding.
        rows=[]
        for y,z,angle in ((-.068,Z-.097,0),(-.174,Z-.098,0),(-.216,Z-.111,26),
                          (-.232,Z-.098,54),(-.239,Z-.079,84),(-.24,Z-.061,91),
                          (-.225,.548,94),(-.224,.638,90)):
            t=radians(angle)
            rows.append([(x+u,y+v*sin(t),z+v*cos(t)) for u,v in rounded(.010,.006,.0025,1)])
        # Small polished flats on the bends of the pressed steel strap.
        g.loft(rows,'Steel',strips={('Steel',i):'Chamfer' for i in (3,4,6,7)})
        # A flared ferrule over the bend carries a small adjustment bolt.
        collar=[]
        for z,y,w,d in ((.582,-.223,.010,.006),(.589,-.224,.013,.008),
                        (.595,-.226,.014,.010),(.615,-.226,.014,.010),
                        (.619,-.225,.013,.009),(.624,-.224,.010,.006)):
            collar.append([(x+u,y+v,z) for u,v in rounded(w,d,.004,2)])
        g.loft(collar,['Enamel','Steel','Steel','Nickel','Chamfer'])
        g.spin('Enamel',.605,x,[(-.240,.012),(-.198,.012)],10,'Y')
        g.spin('Clamp',.605,x,[(-.245,.004),(-.243,.0075),(-.239,.0075)],8,'Y')
        g.spin('Shadow',.605,x,[(-.246,.0026),(-.244,.0026)],6,'Y')
    return g


def arm(side,short=False):
    """Double bent straps and a moulded Ebonite pad, eased for the elbow."""
    g=Skin()
    y0,y1=-.175,(-.057 if short else .113)
    h=.574
    x=ARM_X*side
    for offset in (-.014,.014):
        y=-.119+offset
        rows=[]
        for a,z,ang in ((.146,Z-.126,0),(.216,Z-.117,0),(.238,Z-.112,31),
                        (.248,Z-.099,59),(ARM_X,Z-.086,90),(ARM_X,h-.022,90)):
            t=radians(ang)
            rows.append([(side*(a-v*sin(t)),y+side*u,z+v*cos(t))
                         for u,v in rounded(.010,.007,.003,1)])
        g.loft(rows,'Steel')
    length=y1-y0
    mid=(y0+y1)/2
    slab(g,'Enamel',(x,mid,h-.024),(.030,length-.016,.015),.008,.002)
    # A shallow saddle floats above the turn-under. Narrow satin lower edge.
    rings=[]
    for d,u in ((-.021,.004),(-.019,.001),(-.017,.001),(-.016,.0001),
                (-.007,0.),(-.003,.001),(.001,.005),(.0016,.009)):
        row=[]
        for dx,dy in rounded(.021-u,length*.5-u,.013-u,2,1,5):
            v=dy*2/length
            row.append((x+dx,mid+dy,h+d+.003*v*v))
        rings.append(row)
    g.loft(rings,['Shadow','Steel','Ebonite','Ebonite','Ebonite','Ebonite','Ebonite'],
           centres=(None,(x,mid,h+.0016)))
    return g


def pedestal():
    g=Skin()
    # Polished adjustment sleeve above the dark painted spider. The return
    # under the pan gets little light. Let the shoulder catch a trace of it.
    # Spun dust shield flares around the joint. A narrow rebate separates
    # it from the sliding tube where the lubricant collects.
    g.spin(['Enamel','Enamel','Hood','Sleeve','Steel','Nickel','Channel',
            'Bare','Sleeve','Sleeve','Bare'],0,0,
           [(.064,.033),(.070,.043),(.110,.043),(.116,.048),
            (.140,.047),(.150,.041),(.153,.038),(.156,.035),
            (.160,.035),(.182,.035),(.201,.033),(.207,.031)],20)
    g.spin('Steel',0,0,[(.196,.024),(.256,.024)],12)
    g.spin('Nickel',0,0,[(.204,.034),(.209,.034),(.211,.025)],16)
    g.spin('Shadow',0,0,[(.24,.034),(.249,.043),(.255,.043)],12)
    slab(g,'Enamel',(0,-.017,.251),(.185,.202,.044),.024,.006)
    # Reach under the right side to set the clamp.
    g.spin('Steel',.052,.252,[(.066,.006),(.184,.006)],8,'X')
    g.spin('Ebonite',.052,.252,[(.177,.009),(.194,.012),(.242,.014),(.247,.01)],10,'X')
    return g


def foot(worn=False):
    """One of four tapering cast toes with a slim pressed metal cap."""
    g=Skin()
    a=FOOT_RADIUS
    rows=[]
    for x,w,z,h in ((.028,.023,.113,.024),(.071,.022,.111,.023),
                    (a-.022,.016,.090,.014),(a+.009,.016,.090,.014),
                    (a+.014,.013,.090,.011)):
        rows.append([(x,y,z+v) for y,v in rounded(w,h,.004,1)])
    # Edges of the black stove enamel are first to be chipped by shoe heels.
    g.loft(rows,['Enamel','Enamel','Steel','Bare'],
           strips={('Enamel',1):'ShoeRub',('Steel',2):'Bare',
                   ('Steel',3):'Bare',('Bare',5):'ShoeRub'} if worn else None)
    # The second and third bands have been dulled by resting a heel there.
    rows=[]
    for x,w,z in ((.039,.014,.136),(.071,.017,.134),(.154,.014,.118),
                  (a-.021,.010,.104),(a+.006,.009,.104),(a+.009,.007,.102)):
        row=[]
        for y,v in rounded(w,.002,.001,1):
            u=x
            if worn:
                if .15<x<.21:
                    u+=.46*y
                    v-=.105*y + .00036*(1.+sin(450*y))
                elif x>a:
                    v-=(.0016 if y<0 else .0005)
            row.append((u,y,z+v))
        rows.append(row)
    g.loft(rows,['Nickel','Steel','ShoeRub','Bare','Steel'] if worn else 'Fold')
    g.spin('Steel',a,0,[(.063,.012),(.066,.014),(.071,.017),(.081,.017)],10)
    g.spin('Nickel',a,0,[(.066,.014),(.069,.016),(.072,.016)],10)
    return g


def caster():
    """Two rubber wheels sharing an axle offset behind the pivot."""
    g=Skin()
    # Put a facet of tread flat on the carpet. The pair trail 13 mm.
    y=-.013
    phase=pi/TYRE_SIDES
    h=TYRE_R*cos(phase)
    g.spin('Steel',0,0,[(.042,.009),(.063,.009),(.064,.012),(.067,.012)],10)
    g.spin('Enamel',y,h,[(-.0094,.017),(.0094,.017)],10,'X')
    slab(g,'Hood',(0,y/2,.039),(.016,.033,.029),.006,.002)
    g.spin('Steel',y,h,[(-.0246,.005),(.0246,.005)],8,'X')
    for s in (-1,1):
        section=[(s*x,r) for x,r in ((.009,.019),(.011,TYRE_R),(.02,TYRE_R),(.023,.019))]
        g.spin('Tyre',y,h,sorted(section),TYRE_SIDES,'X',phase)
        section=[(s*x,r) for x,r in ((.022,.016),(.024,.0155),(.026,.011),(.027,.004))]
        g.spin(['Bare','Hood','Nickel'] if s>0 else ['Nickel','Hood','Bare'],
               y,h,sorted(section),12,'X')
    return g


def folded_coat():
    """Folded lengthwise and left over the high corner. The layer next to the
    chair bears on the crown. A turned-back lapel lifts the outer fold."""
    g=Skin()
    # Cross sections follow the tucked end up, over the crown and down the back.
    path=[]
    for k in range(15,0,-1):
        path.append((.066,-.03-.215*k/15,-pi/2,-k/15))
    for k in range(10):
        a=pi*.5*(k/9-1.)
        path.append((.036-.030*sin(a),.03*(cos(a)-1.),a,0.))
    for k in range(1,8):
        path.append((.036-.009*k,0,0,0.))
    for k in range(10):
        a=pi*.5*k/9
        path.append((-.036-.030*sin(a),.030*(cos(a)-1.),a,0.))
    for k in range(1,34):
        path.append((-.066,-.03-.470*k/33,pi/2,k/33))
    rows=[]
    n=30
    for dy,dz,a,hang in path:
        row=[]
        h=abs(hang)
        for outer,cols in ((False,range(n+1)),(True,range(n,-1,-1))):
            for k in cols:
                t=k/n
                # Bias cut. The thicker folded shoulder catches on the
                # outer point, leaving the narrow return draped diagonally.
                x=.262-.181*t+.003*hang-.009*sin(4*hang+t)*h
                x-=.044*t*t*sin(12*dy-2.2*hang)
                x-=.056*t*t*exp(-((hang-.36)/.19)**2)
                x-=.008*sin(14*dy+.36)+.003*cos(30*dy)
                u=min(1.,abs(x)/.212)
                sag=.036*max(0.,(abs(x)-.204)/.060)**1.4
                top=.150+.032*u**2.20-sag
                # The dropped front and the free hem have different bias.
                z=top+dz+.0032+h**2*(.025*cos(3*t+hang)-.024*hang*t)
                y=.008+.047*u*u+dy-.029*hang+.006*h*sin(7*h+4*t)
                # Creases from the collar end run out under gravity.
                p=t+.054*sin(12*dy+.43)+.064*sin(4.7*hang)
                fold=.008*cos(15*p+hang)+.006*cos(26*p-.54)
                rise=.038*exp(-((p-.32)/.18)**2)
                rise+=.027*exp(-((p-.76-.18*hang)/.120)**2)
                lift=.0015*sin(7*t+12*dy)+h*fold
                if outer:
                    thick=.023+.65*fold+rise-.007*h
                    thick-=.012*exp(-((t-.66)/.045)**2)
                    thick+=.012*exp(-((t-.60)/.049)**2)
                    lift+=max(.006,thick)*(.52+.48*min(1.,min(t,1-t)/.087))
                row.append((x,y-lift*sin(a),z+lift*cos(a)))
        rows.append(row)
    sel={('Worsted',i):'Lap' for i in range(n+1,n+10)}
    sel['Worsted',n+12]='Press'
    for i in (n,n+10,2*n+1):
        sel['Worsted',i]='Hem'
    g.loft(rows,'Worsted',strips=sel)
    g.faces=[tuple(reversed(f)) for f in g.faces]
    return g


def build():
    collection=bpy.data.collections.new('SEATS')
    bpy.context.scene.collection.children.link(collection)
    mats=materials()
    hide=roll()
    meshes={}

    def place(root,label,key,make,*args,pos=(0,0,0),rot=(0,0,0),swap=None):
        if key not in meshes:
            meshes[key]=make(*args).mesh(key,mats)
            if label=='Back':
                facing(meshes[key],*args,hide)
            if label=='Pad':
                me=meshes[key]
                tone=np.ones(len(me.vertices),dtype='f')
                me.attributes.new(NAP,'FLOAT','POINT').data.foreach_set('value',tone)
            if label in ('Back','ArmR','Pad'):
                contact_map(meshes[key],label,args[0])
        ob=bpy.data.objects.new(PREFIX+label+'_'+role,meshes[key])
        collection.objects.link(ob)
        ob.parent=root
        ob.location=pos
        ob.rotation_euler=rot
        for a,b in (swap or {}).items():
            index=ob.data.materials.find(mats[a].name)
            if index>=0:
                slot=ob.material_slots[index]
                slot.link='OBJECT'
                slot.material=mats[b]
        return ob

    for i,role in enumerate(base.STATIONS):
        rng=random.Random(SEED+137*i)
        root=bpy.data.objects.new(PREFIX+'Root_'+role,None)
        root.empty_display_size=.055
        collection.objects.link(root)
        root.location=base.chair(role)
        root.rotation_euler.z=base.heading(role)
        empty=role==VACANT
        cover='Refit' if role in REFIT else 'Hide'
        swap={'Hide':'Vacant' if empty else cover}
        place(root,'Pad','Seat_'+('Free' if empty else 'Soft' if role in SOFT else 'Loaded'),
              seat,empty,role in SOFT,swap=swap)
        swap={'Hide':'Tired' if role in FADED else cover,
              'Cord':'ShinedCord' if empty else 'Cord',
              'Boxing':'RubbedBoxing' if empty else 'Boxing'}
        if role in REFIT:
            swap.update(Boxing='Rebound',Cord='GreyCord')
        elif role in FADED and not empty:
            swap.update(Boxing='Buff',Cord='OldCord')
        if base.STATIONS[role].row==3:
            swap['Hide']='Satin'+swap['Hide']
        tilt=tuple(map(radians,TILT.get(role,(0.,0.))))+(0.,)
        kind=rng.randrange(3)
        if empty:
            kind=FREE_BACK
        # Used chairs have individual height settings on the slotted stays.
        offset_z=0. if empty else -.005-random.Random(SEED+29*i).uniform(0.,.039)
        # The rear manager has a broad reach toward his left shoulder.
        anchor=(PIVOT[0],PIVOT[1]-(.008 if role=='MGR' else 0),PIVOT[2]+offset_z)
        crown='Crown_%d_%d'%(kind,role in RIPPLED)+('_Remade' if role in REFIT else '')
        panel=place(root,'Back',crown,back,kind,role in RIPPLED,role in REFIT,
                    pos=anchor,rot=tilt,swap=swap)
        if empty:
            place(root,'Drape','Coat',folded_coat,pos=anchor)
        if role in PATCH:
            place(root,'Patch','Repair_'+role,repair,kind,role in RIPPLED,PATCH[role],panel.data,
                  pos=anchor,rot=tilt,swap={'Repair':'Oilcloth'} if role=='CAP_L' else None)
        if role in GRAZES:
            sign=GRAZES[role]
            place(root,'Graze','Worn_%d_%d_%d'%(kind,role in RIPPLED,sign),
                  worn_corner,kind,role in RIPPLED,sign,pos=anchor,rot=tilt)
        place(root,'Stays','Stays',stays)
        for side,tag in ((-1,'L'),(1,'R')):
            short=side<0 and role in SHORT_LEFT
            polish=side>0 and role in BURNISHED
            place(root,'Arm'+tag,'Arm'+tag+('_short' if short else ''),arm,side,short,
                  swap={'Ebonite':'Polish'} if polish else None)
        place(root,'Column','Column',pedestal)
        yaw=base.heading(role)
        # Legs and chair are on different bearings. Keep the front wheel pair
        # behind the edge of the writing shelf even at the closest settings.
        clearance=base.STATIONS[role].y+base.DESK_FRONT-root.location.y
        offset=radians(rng.uniform(-1.,1.)*(3 if clearance<.226 else 13))
        if role in SPIDER:
            offset=radians(SPIDER[role])
        trailing=radians(rng.uniform(-50.,50.))
        for k in range(N_CASTERS):
            angle=pi/4+offset+k*tau/N_CASTERS-yaw
            worn=SCUFF.get(role)==k
            place(root,'Spoke%d'%k,'Scuff' if worn else 'Spoke',foot,worn,
                  rot=(0,0,angle))
            caster_yaw=trailing+radians(rng.uniform(-7,7))
            if MISALIGNED.get(role)==k:
                caster_yaw+=radians(rng.uniform(66,130))
            place(root,'Caster%d'%k,'Caster',caster,
                  pos=(FOOT_RADIUS*cos(angle),FOOT_RADIUS*sin(angle),0),
                  rot=(0,0,caster_yaw-yaw))
    print('SEATS',len(base.STATIONS),'of',N_CHAIRS,'stations,',len(meshes),'mesh blocks,',
          sum(len(me.polygons) for me in meshes.values()),'unique polygons')
