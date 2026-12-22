"""One more portion, S3. Build via scenes/lb_b/build.py --only FOLDS.
Geometry uses metres. Local sculpt, powder, and board pattern use mm.
Use ADJUST_MM for position and heading, GESTURES and PETALS for each sheet.
The two draughts drive LIFTS. Nothing depends on Python during playback.
The board atlas is generated, packed and read in non-colour space.
"""
import math
import random
from math import sin, cos, pi, tau
import numpy as np
import bpy
from mathutils import Vector
import base
import shared as s

PRE='FOLDS_'
BOARD_SEED, DUST_SEED, SKIN_SEED = 304, 3962, 179
FOLD_SEEDS=base.FOLD_SEEDS
TOP=base.BOARD_TOP
W,H,D=base.BOARD_SIZE
STRANDS=[7,5,5,4,4,6]
FLECKS=[5,4,4,3,3,4]
# Coordinates below are mm on the board, origin at the south-west corner.
MAP_SCALE=8
FINE_CUTS, DEEP_CUTS=183,24
OIL_STAINS, NICKS, END_CHECKS=12,31,15
DRAG_COUNT, RIDGE_COUNT=66,24
PADS=[(49,34,37,31,.35),(105,31,40,20,.60),(77,83,39,43,.50),
      (166,61,43,37,.46),(220,65,47,35,.46),(279,124,51,27,.34),
      (211,170,32,35,.29),(143,108,43,33,.51),(192,108,38,22,.36),
      (126,51,52,36,.21),(313,214,52,53,.37),(379,153,44,56,.43),
      (61,154,45,38,.24),(361,75,61,26,.42)]
# Long edge of a scraper cutting through the starch
BLADE=(72.,60.,-1.48)
# Local sculpt in mm from shared radial sheet. Positive X runs from stuffing to knot.
# splay, roll, rise (radians), sideways pinch, drape, flattening
GESTURES=[
    [0.843, 0.246, 0.353, -1.648, -5.938, 0.97],
    [1.008, -0.042, 0.196, 3.009, -2.583, 0.94],
    [1.138, 0.127, 0.368, -1.562, -5.4, 0.98],
    [1.013, 0.299, 0.118, -0.871, -2.724, 0.94],
    [1.052, -0.37, 0.485, -2.6, -2.6, 0.93],
    [0.838, 0.211, 0.697, -2.006, -1.715, 0.96]]

# Camera-tested offsets (dx and dy in mm, change in heading in radians).
ADJUST_MM=[
    [-1, -6, 0.13],
    [10, 1, 0.97],
    [-10, 4, -0.64],
    [12, 13, 0.69],
    [-3, -5, -0.54],
    [10, 6, 0.31]]
# Round 2: no two the same size (hand-portioned filling).
SIZES=[1.0,.88,1.09,.93,1.12,.86]
CREASE_COUNTS=[11,6,7,6,5,6]
NOTCH_RAY={0:46,2:23,5:12}
# The shared shell contracts a lot of area at its knot. Unroll part of the
# four corners back into softer leaves, retaining the original throat.
# Index of first point of the square, count of broad pleats, bias, handedness,
# amount of unfurling, looseness in Y and Z, how much the wrist lifted.
PETALS=[
    [12, 6, 0.11, -1, 0.86, 1.39, 1.07, 0.65],
    [12, 6, 0.1, -1, 0.72, 0.94, 0.87, 0.1],
    [22, 7, 2.79, -1, 0.67, 1.26, 1.12, 1.21],
    [12, 5, 0.8, -1, 0.66, 1.36, 1.16, 2.7],
    [-2, 7, 4.57, -1, 0.72, 1.16, 1.02, 2.51],
    [13, 5, 4.46, -1, 0.58, 1.37, 1.2, 3.38]]
# Branching pleats from the gathered neck, tapered across the mass.
# (azimuth, lateral sweep, shoulder height, length, half width)
RIDGES=[
    ((.41,.18,.75,7.1,1.27),(1.24,-.72,.92,6.7,.97)),
    ((.08,-.13,.98,8.6,1.06),(.49,.37,1.3,9.2,1.35),(1.21,.4,.64,7.2,.8)),
    ((-.13,-.21,1.2,7.7,.83),(.24,-.52,1.7,8.9,1.25),(.61,.22,1.27,8.8,1.3),(.94,.24,.8,5.5,.93)),
    ((.07,.14,.87,7.8,.86),(.25,.7,1.36,8.6,1.11),(1.26,-.61,.95,7.8,1.23)),
    ((1.21,-.33,1.21,9.1,1.02),(1.63,.35,1.55,8.3,1.61),(2.34,.21,1.1,7.8,1.53)),
    ((.04,-.6,.76,7.7,1.02),(.53,-.12,1.19,8.,1.05),(.91,.4,1.07,6.8,1.14))]
# Measured in frames. Draft opens, checks briefly, peaks, settles.
LIFTS={
 0: [(1,.04),(9,.14),(14,.08),(22,.69),(25,.52),(32,1),(36,.88),(44,.33),(48,.44),(61,.04),(69,.17),(82,0),(97,.21),(108,.06),(120,.13)],
 2: [(1,.02),(26,0),(34,.09),(41,.36),(48,.24),(54,1),(59,.59),(63,.76),(70,.17),(76,.05),(86,.32),(98,.05),(120,.03)],
 4: [(1,.01),(24,.11),(34,.03),(42,.26),(54,0),(78,.04),(86,.35),(89,.19),(96,1),(100,.52),(104,.77),(113,.14),(118,.22),(120,.17)],
 5: [(1,.05),(27,.01),(45,.24),(54,.07),(82,.04),(94,.43),(101,1),(107,.7),(115,.21),(120,.08)]
}
# Compact polygon batches in millimetres, no particles at render time.
SKIN_CLUMPS=(61,22,43,24,20,22)
SKIN_SPECKS=(750,340,516,305,295,300)
BOARD_CRUMBS=432
BOARD_SPECKS=5480
STICKIES=8
# Short, broken ridges pushed up by a metal edge. The crest is steeper
# toward the swept area and falls away into smaller collapsed islands.
RIDGE_SEED=130891
PUSHED_CRUMBS=138
STRAIN_LINES=31


# Arithmetic shorthand for the two macro materials


class Surface:
    def __init__(self,m):
        self.m=m
        m.use_nodes=True
        self.tree=m.node_tree
        self.p=self.tree.nodes.get('Principled BSDF')
        self.link=self.tree.links.new
        self.coord=self.node('TexCoord').outputs['Object']
    def node(self,kind,**kwargs):
        n=self.tree.nodes.new('ShaderNode'+kind)
        for k,v in kwargs.items():
            setattr(n,k,v)
        return n
    def assign(self,dest,val):
        if isinstance(val,str):
            val=(*s.linear(val),1.)
        if isinstance(val,(tuple,list,int,float)):
            dest.default_value=val
        else:
            self.link(val,dest)
    def put(self,name,val):
        self.assign(self.p.inputs[name],val)
    def noise(self,freq,detail=2.,at=None,rough=.6,dist=0):
        n=self.node('TexNoise')
        self.link(at if at is not None else self.coord,n.inputs[0])
        for k,v in [('Scale',freq),('Detail',detail),('Roughness',rough),('Distortion',dist)]:
            n.inputs[k].default_value=v
        return n.outputs[0]
    def math(self,op,a,b,clamp=False):
        n=self.node('Math',operation=op,use_clamp=clamp)
        self.assign(n.inputs[0],a)
        self.assign(n.inputs[1],b)
        return n.outputs[0]
    def add(self,a,b):return self.math('ADD',a,b)
    def mul(self,a,b):return self.math('MULTIPLY',a,b)
    def vec(self,op,a,b):
        n=self.node('VectorMath',operation=op)
        self.assign(n.inputs[0],a)
        self.assign(n.inputs[1],b)
        return n.outputs[0]
    def scale(self,v,xyz):return self.vec('MULTIPLY',v,xyz)
    def ramp(self,x,a,b,lo=0.,hi=1.):
        n=self.node('MapRange')
        for i,v in enumerate([x,a,b,lo,hi]):
            self.assign(n.inputs[i],v)
        return n.outputs[0]
    def mix(self,x,a,b,mode='MIX'):
        n=self.node('MixRGB',blend_type=mode)
        for i,v in enumerate([x,a,b]):
            self.assign(n.inputs[i],v)
        return n.outputs[0]
    def bump(self,h,d,st=1.,nrm=None):
        n=self.node('Bump')
        self.link(h,n.inputs['Height'])
        n.inputs['Distance'].default_value=d
        n.inputs['Strength'].default_value=st
        if nrm is not None:self.link(nrm,n.inputs['Normal'])
        return n.outputs[0]
    def attr(self,name):
        return self.node('Attribute',attribute_name=PRE+name).outputs['Fac']
    def organise(self):
        # Place connected nodes right to left so the next pass can follow each chain.
        out=self.tree.nodes.get('Material Output')
        ranks={}
        def visit(n,d):
            if ranks.get(n,-1)>=d:return
            ranks[n]=d
            for sock in n.inputs:
                for l in sock.links:visit(l.from_node,d+1)
        visit(out,0)
        levels={}
        for n,d in ranks.items():
            k=levels.get(d,0)
            n.location=(650-d*220,-k*340)
            levels[d]=k+1
            if n.type=='MATH':n.hide=True


def attribute(ob,name,a):
    at=ob.data.attributes.new(PRE+name,'FLOAT','POINT')
    at.data.foreach_set('value',np.ascontiguousarray(a,dtype=np.float32))


def stuffing(ob,j):
    # Soft coloured impressions in the outer skin from pressed, elongated
    # bits of mince below. Centre patches on the hemisphere we can see.
    v=xyz(ob)
    rand=random.Random(SKIN_SEED*15+j)
    cam=ob.rotation_euler.to_matrix().transposed() @ Vector((-.83,-.34,.56))
    direct=np.array(cam)
    under=np.zeros(len(v),np.float32)
    ob.data.attributes['under'].data.foreach_get('value',under)
    inds=np.where((v@direct>4)&(under>.70))[0].tolist()
    vein=np.zeros(len(v))
    fat=np.zeros(len(v))
    for i in range(STRANDS[j]+FLECKS[j]):
        pos=v[rand.choice(inds)]
        t=np.cross(pos,[rand.uniform(-1,1) for k in range(3)])
        t=t/np.linalg.norm(t)
        u=v-pos
        x=u@t
        y2=(u*u).sum(axis=1)-x*x
        if i<STRANDS[j]:
            vein+=np.exp(-y2/rand.uniform(.38,1.6)-(x/rand.uniform(1.6,4.0))**2)
        else:
            fat+=np.exp(-y2/rand.uniform(.85,3.0)-(x/rand.uniform(.7,2.1))**2)
    attribute(ob,'rose',np.minimum(.76,vein)*(.31 if j==1 else .93))
    attribute(ob,'ivory',fat)
    attribute(ob,'body',smooth((12.5-v[:,0])/4))
    attribute(ob,'dust',smooth((v[:,2]+6)/16)*.74+.54*np.exp(-((v[:,0]-12)/4)**2))
    attribute(ob,'thin',np.exp(-((v[:,0]+2.1)/6)**2-((v[:,1]-6)/7)**2-((v[:,2]-6)/6)**2) if j==0 else np.zeros(len(v)))
    at=ob.data.attributes.new(PRE+'rest','FLOAT_VECTOR','POINT')
    at.data.foreach_set('vector',np.ascontiguousarray((v+np.array([70*j,5*j,173*j]))*.001,dtype=np.float32).ravel())


def raw_flour(m):
    # Retain the common thin-shell shadow response and SSS tint. Raw and
    # powdered patches break up that response and roughen the reflections.
    a=Surface(m)
    a.coord=a.node('Attribute',attribute_name=PRE+'rest').outputs['Vector']
    mix,mul,add,ramp=a.mix,a.mul,a.add,a.ramp
    under=a.node('Attribute',attribute_name='under').outputs['Fac']
    thin=a.attr('thin')
    meal=a.noise(125,3.5,dist=.31)
    pore=a.noise(720,2.3)
    fine=a.noise(4100,2)
    wrinkle=a.noise(285,3,a.scale(a.coord,(.40,1.4,1.15)),dist=.27)
    seed=a.noise(272,2,dist=.45)
    # Traces of fat and mince below the stretched, darker sheet.
    muscle=mix(ramp(add(seed,mul(pore,.38)),.56,.81),'#9C3642','#F5BEAE')
    muscle=mix(a.attr('rose'),muscle,'#A33E39')
    muscle=mix(a.attr('ivory'),muscle,'#F8DDB3')
    pull=mul(mul(under,a.attr('body')),ramp(add(mul(meal,1.1),mul(wrinkle,.65)),.66,1.09,.20,.74))
    base=mix(ramp(wrinkle,.28,.69),'#D3B07E','#F1DCB6')
    skin=mix(add(pull,mul(.4,thin)),base,muscle)
    skin=mix(a.mul(a.attr('tension'),.8),skin,'#F8EACF')
    # Fine stippling on a much coarser deposit, biased to the top and pinch.
    patch=add(add(mul(.72,meal),mul(.68,pore)),add(mul(.65,fine),mul(.33,a.attr('dust'))))
    chalk=ramp(patch,1.34,1.56,0,.98)
    flecks=ramp(fine,.62,.736,0,.94)
    chalk=a.math('MAXIMUM',chalk,flecks)
    a.put('Base Color',mix(chalk,skin,'#FAF4E8'))
    a.put('Roughness',add(ramp(pore,.20,.77,.25,.50),mul(.29,chalk)))
    a.put('Subsurface Weight',mul(ramp(chalk,0,1,.81,.09),ramp(a.attr('body'),0,1,.42,1.)))
    a.put('Subsurface Scale',.00124)
    a.put('Subsurface Radius',(1.,.80,.58))
    a.put('Specular IOR Level',ramp(chalk,0,1,.46,.16))
    a.put('Transmission Weight',mul(ramp(chalk,0,1,1.,.01),add(ramp(under,0,1,.07,.11),mul(.23,thin))))
    a.put('Coat Weight',.009)
    traction=a.noise(620,2.,a.scale(a.coord,(.31,2.1,1.9)),dist=.42)
    n=a.bump(ramp(traction,.36,.48),.000086,.49)
    n=a.bump(add(mul(.53,wrinkle),mul(.47,pore)),.00072,.79,n)
    n=a.bump(add(mul(.45,chalk),mul(.55,fine)),.000108,.87,n)
    a.put('Normal',n)
    a.put('Coat Normal',n)
    # Discard disconnected branches of the wet dough material.
    for _ in range(20):
        for node in list(a.tree.nodes):
            if node.type!='OUTPUT_MATERIAL' and not any(o.is_linked for o in node.outputs):
                a.tree.nodes.remove(node)
    a.organise()


def blade(u,v):
    x,y,a=BLADE
    return x+cos(a)*u-sin(a)*v,y+sin(a)*u+cos(a)*v


def pigment():
    """Generated contact/wear atlas. R starch, G knife depth, B oil. Packed as
    non-colour data to keep imperceptible relief out of the geometry budget."""
    rand=random.Random(BOARD_SEED)
    un=rand.uniform
    sc=MAP_SCALE
    w,h=round(W*1000*sc),round(H*1000*sc)
    canvas=np.zeros((h,w,4),np.float32)
    def area(channel,x,y,width,height,angle=0):
        c=cos(angle)
        si=sin(angle)
        r=abs(c)*width+abs(si)*height
        t=abs(si)*width+abs(c)*height
        x0,x1=max(0,int((x-r)*sc)),min(w,int((x+r)*sc)+1)
        y0,y1=max(0,int((y-t)*sc)),min(h,int((y+t)*sc)+1)
        x1,y1=max(x0,x1),max(y0,y1)
        u=(np.arange(x0,x1,dtype=np.float32)+.5)/sc-x
        v=(np.arange(y0,y1,dtype=np.float32)[:,None]+.5)/sc-y
        return canvas[y0:y1,x0:x1,channel],u*c+v*si,v*c-u*si
    def swipe(channel,x,y,l,r,a,amount,bend=0,fade=1):
        d,u,v=area(channel,x,y,l,r+abs(bend)+.3,a)
        f=(u/l)**2
        val=np.maximum(0,1-f-((v-bend*f)/r)**2)
        if amount>0:
            np.maximum(d,val**fade*amount,out=d)
        else:
            d*=1+amount*val**fade
    # Fat absorbed into the wood and the ghost of a jar heel.
    for i in range(OIL_STAINS):
        x,y=([34,9],[144,17],[212,143],[68,115])[i] if i<4 else (un(54,439),un(30,320))
        size=un(8,34)
        swipe(2,x,y,size,size*un(.37,.89),un(-.7,.7),un(.5,.91),fade=.39)
        for k in range(5):
            lng=un(.4,5)
            swipe(2,x+rand.gauss(0,size*.67),y+rand.gauss(0,size*.51),lng,lng*.85,0,un(.4,1))
    for cx,cy,r in [(194,116,30.1),(390,41,35.8)]:
        d,u,v=area(2,cx,cy,r+5,r+5)
        rr=np.hypot(u,v)
        np.maximum(d,np.exp(-((rr-r)/1.3)**2)*smooth((v+u+18)/31)*.83,out=d)
    # Knife chatter across the same worked strips, and outliers.
    for i in range(FINE_CUTS+DEEP_CUTS):
        deep=i<DEEP_CUTS
        x=un(15,240) if i%3 else un(58,425)
        y=un(14,136) if i%3 else un(45,290)
        a=rand.gauss(1.31,.21) if i%4 else un(-1.5,1.5)
        length=un(11,60) if deep else un(3,43)
        if i<2:
            x,y,a,length=[(72,41,1.25,43),(63,49,1.44,35)][i]
        width=un(.28,.61) if deep else un(.095,.24)
        swipe(1,x,y,length,width,a,un(.7,1) if deep else un(.37,.74),un(-.43,.43),1.3)
        if i%3==1:
            swipe(1,x+un(1,5),y+un(-4,4),length*.75,width*.61,a+.035,un(.33,.7))
    # End checks with darkening between the fibres.
    for x,y,l,r,angle in splits():
        for i in range(3):
            swipe(1,x+i*3,y,l,r*(1-.25*i),angle+i*.021,1,.24,1)
            swipe(2,x,y,l,r*4,angle,.81,-.25,1)
    # Clusters of sifted starch. Much less bright than the compacted ridges.
    for x,y,rx,ry,level in PADS:
        swipe(0,x,y,rx,ry,un(-.68,.68),level,fade=.7)
        for n in range(21):
            r=un(1.5,12)
            swipe(0,rand.gauss(x,rx*.54),rand.gauss(y,ry*.6),r,r*un(.34,.87),un(-1,1),level*un(.67,1.42),fade=.52)
    # Two swipes, one broad and fresh, with a slightly yawed blade.
    x,y=blade(0,-31)
    d,u,v=area(0,x,y,49,32,BLADE[2])
    # Leave a broken veil in the gaps and a feathered end to the wipe.
    d*=1-.89*smooth((46-np.abs(u))/3)*smooth((31-v)/1.3)*smooth((v+31)/31)
    d+=.139*smooth((47-np.abs(u))/4)*smooth((31-abs(v))/16)
    for k in range(DRAG_COUNT):
        u=rand.gauss([-39,-18,6,16,34][k%5],4.9)
        length=un(6,32)
        offset=un(-12,9)
        x,y=blade(u,-length+offset)
        amount=un(.133,.431)
        r=un(.15,1.26)
        if k%4==0:
            r*=2.6
            amount*=.72
        a=BLADE[2]+pi/2+un(-.079,.043)+u*.0008
        swipe(0,x,y,length,r,a,amount,un(-.53,.38),.87)
        for _ in range(3):
            swipe(0,x+un(-5,6),y+un(-r*1.8,r*1.8),length*.76,un(.09,.31),a,amount*1.4,un(-.28,.32),.73)
    x,y=blade(0,.7)
    swipe(0,x,y,45,1.97,BLADE[2],.55,-.84,.61)
    for k in range(RIDGE_COUNT):
        x,y=blade(un(-44,44),un(-.3,1.98))
        swipe(0,x,y,un(2.1,11),un(.27,1.72),BLADE[2]+un(-.22,.17),un(.49,.95),un(-.46,.31))
    # Old broad arcs of fingertip and heel, scored with finer streaks.
    for x,y,l,r,a in [(164,55,47,6,1.15),(176,56,49,3,1.21),(108,111,62,8,-.4),(138,111,47,4,-.39),(227,37,48,5,.78),(360,138,57,10,.2)]:
        swipe(0,x,y,l,r,a,-.82,-5)
        for k in range(16):
            t=un(-r*1.25,r*1.25)
            swipe(0,x-sin(a)*t,y+cos(a)*t,l*un(.6,1.02),un(.1,.42),a,un(.21,.54),-5,.61)
    # Shadows in the starch left by six pressed bases.
    for i,(x,y,a) in enumerate(base.FOLDS):
        dx,dy,_=ADJUST_MM[i]
        x=(x-base.BOARD_X[0])*1000+dx
        y=(y-base.BOARD_Y[0])*1000+dy
        d,u,v=area(0,x,y,15,16,a)
        r=np.hypot(u,v*.92)
        d*=1-.92*smooth((11-r)/3)
        d+=np.exp(-((r-11.9)/1.31)**2)*.26*smooth((v+10)/15)
    # Broken prints, with unequal rib spacing, around the index finger whorl.
    for x,y,a in [(81,27,.31),(157,86,-.5)]:
        d,u,v=area(0,x,y,9,11,a)
        mask=smooth(1.5-(u/6)**2-(v/8)**2)*smooth((u+6)/3)
        loops=np.hypot(u+.008*v*v,v*.72+1.6)
        ridge=smooth(.52+np.sin(loops*13.65+.07*v*v+.38*np.sin(u*1.4+v*.67)))
        d*=1-.55*mask
        d+=mask*ridge*.42
    np.clip(canvas,0,1,out=canvas)
    canvas[:,:,3]=1
    tex=bpy.data.images.new(PRE+'Cutting and flour',width=w,height=h,alpha=False)
    tex.colorspace_settings.name='Non-Color'
    tex.pixels.foreach_set(canvas.ravel())
    tex.update()
    tex.pack()
    return tex


def splits():
    rand=random.Random(BOARD_SEED+78)
    out=[(5,18,23,1.1,.038),(3,67,21,.68,-.083),(4,123,35,.9,.031)]
    for i in range(END_CHECKS-3):
        out.append((rand.choice((3,457)),rand.uniform(20,325),rand.uniform(9,36),rand.uniform(.16,.43),rand.uniform(-.058,.058)))
    return out


def seasoned(tex):
    a=Surface(bpy.data.materials.new(PRE+'chopping elm'))
    mix,mul,add,ramp=a.mix,a.mul,a.add,a.ramp
    # Cupped growth rings with streaks, darker torn winter grain and pores.
    uv=a.vec('ADD',a.scale(a.coord,(1/W,1/H,1/D)),(.5,.5,.5))
    sep=a.node('SeparateXYZ')
    a.link(uv,sep.inputs[0])
    z=sep.outputs[2]
    top=ramp(z,.935,.999)
    v=a.scale(a.coord,(.17,1.,1.))
    swirl=a.noise(14,3,v,dist=.33)
    v=a.vec('ADD',v,a.scale(swirl,(.001,.016,.013)))
    fibre=a.scale(v,(.58,1.,1.))
    rays=a.noise(260,3.,fibre,.57)
    grain=a.noise(49,3.7,v,.54)
    pore=a.noise(1170,2.4,fibre)
    long=a.noise(85,2.,a.scale(v,(.33,1.,1.)))
    patch=a.noise(16,4)
    pock=a.noise(560,3)
    dust=a.noise(3570,2)
    stripes=a.node('TexWave',wave_type='RINGS',rings_direction='X')
    a.link(a.vec('ADD',v,(.2,.061,.107)),stripes.inputs[0])
    for k,val in [('Scale',49.),('Distortion',1.42),('Detail Scale',5.),('Detail',4.)]:
        stripes.inputs[k].default_value=val
    grain=add(mul(.57,grain),mul(.43,long))
    stripe=mul(ramp(stripes.outputs[0],.73,.99),ramp(grain,.2,.61,.67,.16))
    ore=add(add(mul(.48,rays),mul(.52,grain)),mul(-.21,stripe))
    wood=mix(ramp(ore,.33,.62),'#331E17','#926040')
    wood=mix(ramp(swirl,.1,.8,.03,.34),wood,'#886442')
    wood=mix(mul(ramp(pore,.52,.74),.53),wood,'#331912')
    wood=mix(mul(.51,ramp(patch,.42,.64)),wood,'#311E1A')
    # Keep the incisions straight while letting the powder break up over the grain.
    mask=a.node('TexImage',image=tex,extension='EXTEND',interpolation='Linear')
    a.link(uv,mask.inputs[0])
    rgb=a.node('SeparateColor')
    a.link(mask.outputs[0],rgb.inputs[0])
    flour,cut,oil=rgb.outputs[:3]
    oil=mul(top,mul(oil,ramp(patch,.19,.7,.32,1.)))
    cut=mul(ramp(z,.85,.99),mul(cut,ramp(rays,.23,.74,.29,1.16)))
    wood=mix(mul(.64,oil),wood,'#321E15')
    wood=mix(mul(cut,.98),wood,'#1D100B')
    wood=mix(mul(ramp(cut,.01,.12),ramp(cut,.12,.31,.27,0)),wood,'#CD985A')
    wood=mix(mul(.31,ramp(ore,.53,.67)),wood,'#B1865D')
    wood=mix(mul(.34,ramp(stripe,.18,.33)),wood,'#240F08')
    wood=mix(mul(.37,ramp(rays,.4,.69)),wood,'#341A13')
    # Open pores in the scraped fibers and pale lifted splinters.
    poreline=a.noise(1850,1.5,a.scale(fibre,(.61,1,1)))
    trench=mul(ramp(poreline,.59,.72),ramp(pore,.32,.69))
    wood=mix(mul(.78,trench),wood,'#251710')
    wood=mix(mul(.21,ramp(poreline,.29,.17)),wood,'#DBAA84')
    wood=mix(ramp(patch,.24,.79,.04,.21),wood,'#35271C')
    # Powder scatters at three scales, including islands too small to model.
    powdertex=a.node('TexImage',image=tex,extension='EXTEND',interpolation='Linear')
    grainpos=a.node('TexNoise')
    a.link(a.coord,grainpos.inputs[0])
    grainpos.inputs['Scale'].default_value=274.
    grainpos.inputs['Detail'].default_value=4.
    grainpos.inputs['Roughness'].default_value=.72
    scatter=a.vec('SUBTRACT',grainpos.outputs[1],(.5,.5,.5))
    a.link(a.vec('ADD',uv,a.scale(scatter,(.005,.008,.005))),powdertex.inputs[0])
    sep2=a.node('SeparateColor')
    a.link(powdertex.outputs[0],sep2.inputs[0])
    flour=mul(top,add(mul(.84,sep2.outputs[0]),mul(.16,flour)))
    flour=mul(flour,ramp(a.noise(89,3),.32,.68,.23,1.21))
    island=add(mul(.36,a.noise(177,3)),add(mul(.38,pock),mul(.72,dust)))
    f=add(mul(flour,.73),island)
    coverage=mul(ramp(flour,.0,.24),ramp(f,.91,1.31,0,.97))
    starch=mix(ramp(pock,.27,.7),'#CFAE86','#F8F1DE')
    wood=mix(mul(a.attr('checking'),.83),wood,'#28170E')
    rubbed=a.mul(a.attr('grip'),ramp(island,.69,1.04,0,.89))
    coverage=a.math('MAXIMUM',coverage,rubbed)
    a.put('Base Color',mix(coverage,wood,starch))
    a.put('Roughness',add(add(ramp(rays,.26,.72,.34,.77),mul(oil,-.21)),mul(.34,coverage)))
    a.put('Specular IOR Level',.29)
    n=a.bump(add(mul(.45,rays),mul(.55,pore)),.00043,.71)
    n=a.bump(add(mul(-1.,cut),mul(.42,coverage)),.00049,.8,n)
    n=a.bump(add(dust,mul(-1.65,trench)),.000106,.87,n)
    a.put('Normal',n)
    a.organise()
    return a.m


def outline():
    """Clockwise wear is greatest where it gets picked up at the aisle end."""
    w,h=W*1000,H*1000
    # Lay out four soft corners in counterclockwise order, then their straight runs
    # (arc centre, start angle, radius and samples on following run)
    arcs=[(w-9,9,-pi/2,9,80),(w-11,h-11,0,11,105),
          (8,h-8,pi/2,8,324),(12,12,pi,12,385)]
    points=[]
    for k,(x,y,a,r,n) in enumerate(arcs):
        for i in range(13):
            b=a+pi*i/26
            points.append((x+cos(b)*r,y+sin(b)*r,cos(b),sin(b)))
        b=a+pi/2
        x1,y1,a1,r1,_=arcs[(k+1)%4]
        x0,y0=x+cos(b)*r,y+sin(b)*r
        x1,y1=x1+cos(b)*r1,y1+sin(b)*r1
        for i in range(n):
            t=i/n
            # Denser samples in S3
            if k==2:t=t*(1.46-.46*t)
            if k==3:t=t*(.63+.37*t)
            points.append((x0+t*(x1-x0),y0+t*(y1-y0),cos(b),sin(b)))
    return np.array(points).T


def board(col):
    mat=seasoned(pigment())
    x,y,nx,ny=outline()
    rand=random.Random(BOARD_SEED+130)
    un=rand.uniform
    n=len(x)
    p=np.arange(n)*tau/n
    # Radius worn unevenly around the rim. A sliver torn away on the near edge.
    nick=np.zeros(n)
    for j in range(NICKS):
        center=un(0,n)
        nick+=np.exp(-((np.arange(n)-center)/un(.52,3.7))**2)*un(.24,2.41)
    sliver=smooth(1-np.abs(x-103)/17)*smooth(1-y/3)
    wear=np.maximum(0,(1.16+.62*np.sin(p*9)+.35*np.cos(p*31)))
    scar=.19+.065*np.cos(p*72)+.077*np.sin(p*187)+.06*np.cos(p*8)
    radius=2.23+wear+.5*nick
    cracks=splits()
    # z measured down from the work surface
    layers=[(8.8,36.),(3,36.),(1.54,35.64),(.65,34.75),(.09,33.57),
            (0,30.),(0,23.),(0,15.),(0,8.),(0,5.)]+[(None,i) for i in range(6)]
    vs=[]
    fs=[]
    dark=[]
    grip=[]
    for k,(r,d) in enumerate(layers):
        if r is None:
            a=d*pi/10
            dep=radius*(1-sin(a))
            inset=radius*(1-cos(a))
        else:
            dep=np.zeros(n)+d
            inset=np.zeros(n)+r
        if k==0:dep=np.zeros(n)+D*1000
        # split opens to the end wall and tapers off part way down
        split=np.zeros(n)
        for cx,cy,_,width,_ in cracks:
            dist=np.abs(y-cy+.28*np.sin(.54*dep+cy)+.053*dep)
            split+=np.maximum(0,1-dist/(width+.26))**2*(np.abs(x-cx)<7)*smooth(1-dep/32)
        dent=nick*smooth(1-dep/9)
        wedge=sliver*smooth(1-dep/12)*(2.3+.66*np.sin(1.5*x))
        inset+=scar+dent+wedge+split*2.57
        inset+=.042*(1+np.sin(x*.5+y*.2+dep))
        xx=x-W*500-nx*inset
        yy=y-H*500-ny*inset
        zz=D*500-dep
        dark.extend(np.clip(split*2+.28*dent+.21*wedge+smooth((dep-31)/5)*.59,0,1))
        # Pale traces across the rounded arris where a floury hand moved the slab.
        transfer=np.zeros(n)
        for cx,cz,rad,bend in [(68,7.6,6.1,-.31),(84,9.5,7.4,-.18),(101,8.1,5.9,-.23),(119,3.1,4.2,.16)]:
            transfer+=np.exp(-((x-cx+dep*bend)/rad)**2-((dep-cz)/8.4)**2)
        grip.extend(transfer*(y<1)*smooth(dep/2.7))
        vs.extend(zip(xx*.001,yy*.001,zz*.001))
        if k:
            i=n*k
            fs.extend((i+j-n,i+(j+1)%n-n,i+(j+1)%n,i+j) for j in range(n))
    fs.append(tuple(reversed(range(n))))
    fs.append(tuple(range(len(vs)-n,len(vs))))
    ob=s._mesh(PRE+'elm',vs,fs,mat,base.BOARD_POS,col=col,smooth=True)
    ob.data.polygons[-1].use_smooth=False
    ob.data.polygons[-2].use_smooth=False
    attribute(ob,'checking',np.array(dark))
    attribute(ob,'grip',np.array(grip))
    return ob


def offcuts(col,mat):
    # A tapering ribbon curls down and doubles back to meet the shorter remnant.
    for i,(x,y,a,length,width) in enumerate([(312,223,-.27,67,28),(318,218,-.49,81,18)]):
        verts,faces=[],[]
        steps,n=78,16
        for j in range(steps+1):
            t=j/steps
            d=length*t
            xx=d
            u=0
            zz=.297 if i==0 else 1.08
            if i:
                if d<12:
                    xx=12-d
                    zz=.924
                elif d<17:
                    u=(d-12)/5*pi
                    xx=-1.57*sin(u)
                    zz=.924+1.57*(1-cos(u))
                else:
                    xx=d-17
                    zz=1.07+3.00*math.exp(-((d-17)/14)**2)
            for k in range(n+1):
                h=k/n
                X=xx-24+(h-.5)*(6-11*t)+.18*sin(11*h+t*5)
                Y=(h-.5)*width*(.67+.26*sin(2*t+i)+.17*cos(t*5+h))+.82*sin(4*t)+.12*sin(41*t)
                if i==0:
                    Z=zz+(.55+.45*sin(t*12+h*4))*(h*2-1)**4*.22*t**2+.095*t**5
                else:
                    Z=zz+(.76+.32*sin(t*12+h*4))*(h*2-1)**4*1.6*t+.47*t**5
                verts.append(((x+X*cos(a)-Y*sin(a))*.001,(y+X*sin(a)+Y*cos(a))*.001,Z*.001))
                if j and k:
                    f=len(verts)-1
                    faces.append((f-n-2,f-1,f,f-n-1))
        ob=s._mesh(PRE+'trimmings'+str(i),verts,faces,mat,(base.BOARD_X[0],base.BOARD_Y[0],TOP),col=col,smooth=True)
        solid=ob.modifiers.new(PRE+'cut edge','SOLIDIFY')
        solid.thickness=s.THICKNESS
        solid.offset=0


def smooth(t):
    v=np.clip(t,0,1)
    return v*v*(3-2*v)


def xyz(ob):
    a=np.empty(len(ob.data.vertices)*3,np.float32)
    ob.data.vertices.foreach_get('co',a)
    return a.reshape(-1,3).astype(float)*1000


def unroll(j,q,row,X,Y,Z):
    ray,n,p,spin,amount,sy,sz,loft=PETALS[j]
    th=q*tau/128
    phi=(q-ray)*tau/128+pi/4
    # Arc length in the original flat square. One corner sticks in the pinch.
    rho=40/np.maximum(np.abs(np.sin(phi)),np.abs(np.cos(phi)))
    rho*=1-.06*(1+np.cos(th*2+p))*np.sin(phi*2)**2
    reach=rho*(row+1)/46
    d=np.maximum(reach-33.,0.)
    w=smooth((reach-30.4)/11.)*amount
    t=th+.14*np.sin(3*th+p)+spin*(.33-.47*smooth(d/18))
    pleat=n*t+p
    pleat+=.55*np.sin(3*t+p-d*.092)
    h=.76*np.cos(pleat)+.34*np.sin((n-2)*t-p)+.24*np.sin((n+4)*t+d*.1)
    angle=t+spin*.15*np.sin(pleat)+.16*np.cos(2*t-p)
    rad=5.1+d*.68+(2.67+d*.20)*h
    # Swept, folded back edge. Upper wing catches air and lower drops under it.
    xr=12.1+d*.70+1.92*np.sin(3*t-p)+np.sin(pleat+1.06)*(1+d*.105)
    yr=sy*rad*np.cos(angle)+spin*(.26*d+1.4)*np.sin(2*th+.51*p)
    zr=sz*rad*np.sin(angle)+loft+1.76*np.sin(4*t+p)+.40*np.sin(3*t+.36*d)
    zr-=smooth((d-4)/17)*3.25
    xr+=1.6*np.cos(th*2+2*p)*smooth(d/15)
    xr+=.95*np.sin(4.2*th+p+.22*d)+.42*np.cos(8*th+.45*d)
    yr+=.62*np.cos(3*th+.35*d+p)
    zr+=.71*np.sin(.53*d+p-5*th)
    X,Y,Z=X+(xr-X)*w,Y+(yr-Y)*w,Z+(zr-Z)*w
    # A pinch isn't round. The thumb closes the tunnel, two leaves
    # folding over each other into a wide loose fan at an odd angle.
    squash,amt,hang=[(.3,.64,-1),(-.51,.65,1),(.92,.46,-1),
                     (.63,.55,-1),(.24,.57,1),(.74,.65,1)][j]
    cross=Z*cos(squash)+Y*sin(squash)
    parallel=Y*cos(squash)-Z*sin(squash)
    closure=smooth((reach-31.3)/7.4)
    spread=smooth((reach-33)/16)
    cross=cross*(1-closure*amt*(1-.63*spread))
    cross+=closure*(1.42*np.sin(.33*parallel-.16*X+p)+hang*(.45+1.5*np.sin(3*th-p))*spread)
    Z=cross*cos(squash)-parallel*sin(squash)
    Y=cross*sin(squash)+parallel*cos(squash)
    X+=.42*closure*np.sin(2*th+p)
    Z+=hang*(2.4*np.sin(2*th+p)-2.12)*spread
    return X,Y,Z


def traction(j,x,y,z):
    th=np.arctan2(z,y)
    radius=np.hypot(y,z)
    pull=0.
    white=0.
    for k,(angle,sweep,h,length,width) in enumerate(RIDGES[j]):
        t=(8.-x)/length
        a=th-angle-sweep*(t*.58+t*t*.47)-.05*np.sin(.45*x+k+j)
        d=np.sin(a)*radius
        taper=smooth((1.54-abs(t-.13))/1.4)*smooth((12.1-x)/4.45)*smooth((np.cos(a)-.62)/.26)
        pleat=h*taper*np.exp(-((d+.14*t)/(width*(1.+.22*np.sin(.72*x+j))))**2)
        white+=pleat*.86
        pull+=pleat-.22*taper*np.exp(-((d-width*1.52)/.66)**2)
    return pull,white


def press(ob,j,is_skin):
    v=xyz(ob)
    x,y,z=v.T.copy()
    sw,roll,a,bias,droop,height=GESTURES[j]
    mask=smooth((x-3)/15)
    swing=smooth((x-6)/23)
    low=1-smooth((z+10)/7)
    # Bulges at the loose end, compression from the thumb and uneven mince.
    p=j*3.91
    knot=np.exp(-((x-12)/4.7)**2)
    u=x*.36+y*.62+z*.21+p
    t=x*.53-y*.17-z*.49-p*.43
    lump=(np.sin(t)*np.sin(u)*.034+.013*np.cos(u*2.17-t)+.006*np.sin(t*3+u*1.4))*(1-mask)
    X=x*(1+lump*.7)+.07*z*np.sin(p+.7)+.38*np.sin(3+p+y*.44+z*.46)
    Y=y*(1+lump+.14*low-.14*knot)+.58*np.sin(x*.25+z*.32+p)
    Z=z*(height+lump*.75)-.52+.38*np.cos(t-.34)*(1-mask)
    if is_skin:
        # Traction lines converging on the neck.
        radius=np.hypot(y,z)
        th=np.arctan2(z,y)
        crease=0
        rand=random.Random(SKIN_SEED+j)
        for k in range(CREASE_COUNTS[j]):
            angle=rand.uniform(-1,3.5)
            ridge=(th-angle+np.sin(.24*x+p+k)*.13+rand.uniform(-.08,.08)*x)*radius
            crease+=rand.uniform(.29,.69)*np.exp(-((x-rand.uniform(-4,6))/rand.uniform(2,7))**2)*np.exp(-(ridge/rand.uniform(.6,1.25))**2)
        tension,white=traction(j,x,y,z)
        if j==1:
            # A little dough dragged from under the floured thumb.
            tension+=np.exp(-((X+2)/4.1)**2-((Y-12)/4.6)**2-((Z-.34*X-.8)/1.67)**2)
            white=tension
        attribute(ob,'tension',np.clip(white,0,1))
        X+=x*.069*tension
        Y+=y*.093*tension
        Z+=z*.122*tension
        Y+=y*.086*crease
        Z+=z*.1*crease
        # Give the upper and lower leaves different slack. Relax the overstretched
        # flutes at the cut edge, curling the off-axis corner back into the fan.
        q=(np.arange(len(v))-1)%128
        edge=(np.arange(len(v))-1)//128
        A=tau*q/128
        lip=smooth((edge-35)/10)
        free=smooth((x-10)/18)
        for vals,amt in [(Y,.58),(Z,.24),(X,.24)]:
            m=vals[1:].reshape(46,128)
            avg=sum(np.roll(m,k,axis=1) for k in range(-3,4))/7
            vals[1:]+=((avg-m).ravel())*amt*lip[1:]
        Y*=1+(sw-1)*mask
        Y+=lip*(1.8*np.cos(A)+1.26*np.sin(4*A+p))
        Z+=lip*2.7*np.sin(A)+free*(2*np.sin(A*5+p)+1.3*np.sin(.4*y+p))
        X-=lip*(1.2*np.sin(A*3+p)+.12*np.sin(q*2.2)+.08*np.cos(q*1.7))
        X,Y,Z=unroll(j,q,edge,X,Y,Z)
        if j==3:
            X-=2.1*lip*np.exp(-((q-108)/10)**2)
            Z+=1.85*lip*np.exp(-((q-108)/10)**2)
        if j in NOTCH_RAY:
            X-=1.67*smooth((edge-42)/3)*np.exp(-((q-NOTCH_RAY[j])/.78)**2)
        # Squeeze the last few mm of the open neck shut. The residual
        # furrows remain raised on the shoulder but meet across the axis.
        throat=np.exp(-((X-13.0)/2.15)**2)
        rolloff=smooth((edge-19)/9)
        tuck=throat*rolloff
        axis=(.37,-.53,.87,.61,.38,.77)[j]
        c,si=cos(axis),sin(axis)
        u,v=Y*c-Z*si,Y*si+Z*c
        v=v*(1-.924*tuck)+tuck*(.28*np.sin(u*.88+p)+.7)
        Y,Z=u*c+v*si,-u*si+v*c
        # Camber breaks up the broad planes of the free corners.
        Z+=lip*(.32*np.sin(.67*X+.53*Y+p)+.18*np.sin(1.26*Y+.56*X))
        Y+=lip*.15*np.sin(Z*1.35+X*.28+p)
    # twist from the hand; lower leaves sag and roll, upper leaves arch
    # Relax one side of the bundle a little further under its own weight.
    Y=Y*(1+.086*smooth((4-X)/14)*smooth((9-Z)/12))
    x=X
    mask=smooth((x-3)/15)
    swing=smooth((x-6)/23)
    r=roll*mask
    U=Y*np.cos(r)-Z*np.sin(r)
    V=Y*np.sin(r)+Z*np.cos(r)
    Y=U+bias*smooth((x-1)/16)+swing*1.26*np.sin(z*.45+p)
    r=a*smooth((x+3)/21)
    X,Z=(X-5)*np.cos(r)-V*np.sin(r)+5,V*np.cos(r)+(X-5)*np.sin(r)
    Z+=droop*swing-1.9*smooth((np.abs(U)-6)/12)*mask+1.38*mask*np.cos(.31*x+.13*y+p)
    if j==2:
        Z-=smooth((X-18)/11)*smooth((4-Z)/9)*1.37
    if j==4:
        Y=np.where(Y<-11,-11-10.5*np.tanh((-11-Y)/10.5),Y)
    if is_skin:
        if j==1:
            # Roll the turned-down leaf back before it meets the wood.
            leaf=smooth((edge-37)/8)*np.exp(-((q-111)/7)**2)
            Z+=2.45*leaf
            Y+=1.08*leaf
        low_tip=smooth((X-13)/4)
        Z+=low_tip*.81*np.log1p(np.exp((-9.45-Z)/.81))
    # Kneaded mass spreads at the foot. Solidify adds 0.60 mm outside.
    Z=np.maximum(-9.46 if is_skin else -9.03, Z)
    ob.data.vertices.foreach_set('co',np.ascontiguousarray(np.stack([X,Y,Z],1)*.001,dtype=np.float32).ravel())
    ob.data.update()


def draft_field(ob,j):
    if j not in LIFTS:return
    v=xyz(ob)
    x,y,z=v.T
    q=(np.arange(len(v))-1)%128
    edge=(np.arange(len(v))-1)//128
    # Angular falloff keeps the opposite leaf and the pinched part still.
    if j==2:
        # Delayed response of the low corner in the first draught.
        w=smooth((edge-22)/23)*np.exp(-((q-116)/9.)**2)
        return [np.stack(d,1) for d in ((1.36*w,-1.38*w,2.74*w),(-.47*w,-.39*w,.53*w*np.sin(.28*(q-116))))]
    ray,ampl={0:(43,6.2),4:(60,5.2),5:(43,3.7)}[j]
    w=smooth((edge-24)/21)*np.exp(-((q-ray)/16.)**2)
    w*=smooth((x+z-9)/21)
    return [ampl*np.stack(d,1) for d in ((-.43*w,.05*w,w),(-.21*w,w*.46,w*.26*np.sin((q-ray)*.12)))]


def animate(ob,j,fields):
    ob.shape_key_add(name=PRE+'held')
    ob.data.shape_keys.name=ob.name+'_breath'
    v=xyz(ob)
    for lag,dxyz in zip((0,3),fields):
        key=ob.shape_key_add(name=PRE+('roll' if lag else 'lift'))
        key.data.foreach_set('co',np.ascontiguousarray((v+dxyz)*.001,dtype=np.float32).ravel())
        for f,b in LIFTS[j]:
            key.value=b
            key.keyframe_insert(data_path='value',frame=f+lag)
    ob.data.shape_keys.animation_data.action.name=ob.name+'_in_the_draught'


def trimmed_edge(ob,rim):
    # Two narrow bevels on the fresh cut only. The sheet's pigment map
    # doubles back at this edge so the rim has a separate ground texture.
    ob.data.materials.append(rim)
    solid=next(m for m in ob.modifiers if m.type=='SOLIDIFY')
    solid.material_offset_rim=1
    layer=ob.data.attributes.new('bevel_weight_edge','FLOAT','EDGE')
    first=len(ob.data.vertices)-128
    weights=np.array([float(min(e.vertices[:])>=first) for e in ob.data.edges],np.float32)
    layer.data.foreach_set('value',weights)
    b=ob.modifiers.new(PRE+'tender edge','BEVEL')
    b.limit_method='WEIGHT'
    b.width=.000101
    b.segments=2
    b.use_clamp_overlap=False
    b.material=1


def folds(col):
    rim=s._mat(PRE+'sheared dough','#E3C697',.58,grain=1621,depth=.000057,var=.18)
    bs=rim.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Subsurface Weight'].default_value=.62
    bs.inputs['Subsurface Scale'].default_value=.00072
    skins=[]
    for j,(x,y,a) in enumerate(base.FOLDS):
        dx,dy,da=ADJUST_MM[j]
        x,y,a=x+dx*.001,y+dy*.001,a+da
        ob=s.wonton((x,y,base.FOLD_Z),(0,0,a),PRE+str(j+1)+'_',raw=True,seed=FOLD_SEEDS[j],collection=col)
        press(ob,j,True)
        press(ob.children[0],j,False)
        stuffing(ob,j)
        raw_flour(ob.active_material)
        trimmed_edge(ob,rim)
        sc=SIZES[j]
        low=min(v.co.z for v in ob.data.vertices)
        ob.scale=(sc,sc*(1.03 if j%2 else .97),sc)
        ob.location.z-=(sc-1)*low
        skins.append(ob)
    return skins


def starched():
    a=Surface(bpy.data.materials.new(PRE+'milled wheat'))
    r=a.node('NewGeometry').outputs['Random Per Island']
    g=a.noise(5100,2)
    col=a.mix(a.ramp(a.add(r,a.mul(g,.4)),.15,1.21),'#D7BC94','#FFFAE9')
    a.put('Base Color',col)
    a.put('Roughness',a.ramp(g,.2,.8,.67,.9))
    a.put('Normal',a.bump(g,.000048))
    a.put('Specular IOR Level',.25)
    a.organise()
    return a.m


def grain_points(rand,p,r,k,stretch):
    # irregular, squat fragments rather than spherical drops
    x,y,z=p
    a=rand.uniform(0,tau)
    c=cos(a)
    s=sin(a)
    h=r*rand.uniform(.45,.95)
    yield (x,y,z-h*.8)
    for i in range(k):
        b=tau*i/k
        X=r*cos(b)*stretch*rand.uniform(.62,1.37)
        Y=r*sin(b)*rand.uniform(.58,1.35)
        yield (x+X*c-Y*s,y+X*s+Y*c,z+h*rand.uniform(-.35,.44))
    yield (x+r*.23*c,y+r*.17*s,z+h)


class Dust:
    def __init__(self,rand):
        self.rand=rand
        self.vertices=[]
        self.faces=[]
        self.parents=[]
    def particle(self,p,r,index=0,stretch=1.):
        k=4 if r<.14 else 6
        off=len(self.vertices)
        self.vertices.extend(grain_points(self.rand,p,r,k,stretch))
        self.parents.extend([index]*(k+2))
        for i in range(k):
            a,b=off+1+i,off+1+(i+1)%k
            self.faces.extend(((off,b,a),(off+k+1,a,b)))
    def lump(self,p,r,index=0,n=3):
        x,y,z=p
        self.particle(p,r,index,self.rand.uniform(1.,1.7))
        for i in range(n):
            a=self.rand.random()*tau
            d=self.rand.uniform(.46,1.06)*r
            self.particle((x+cos(a)*d,y+sin(a)*d,z+self.rand.uniform(-.14,.28)*r),r*self.rand.uniform(.32,.72),index)
    def bake(self,col,mat,name,skin=None):
        pos=s.ZERO if skin is not None else (base.BOARD_X[0],base.BOARD_Y[0],TOP)
        ob=s._mesh(PRE+name,np.asarray(self.vertices)*.001,self.faces,mat,pos,parent=skin,col=col,smooth=True)
        return ob


def blade_piles(col,mat):
    r=random.Random(RIDGE_SEED)
    un=r.uniform
    v,faces=[],[]
    dust=Dust(r)
    for i in range(RIDGE_COUNT):
        origin=un(-42,41)
        offset=un(-.29,1.14)
        length=un(1.3,5.4)
        width=un(.33,1.26)
        peak=un(.16,.64)
        n,steps=6,24
        angle=un(-.13,.15)
        for j in range(steps+1):
            t=j/steps
            sway=offset+.14*sin(3*i+t*8)+angle*length*(t-.5)
            body=sin(pi*t)**.44
            mass=body*(1+.27*sin(13*t+i*7)+un(-.31,.34))
            for h in range(n+1):
                f=(h/n-.35)*2
                x,y=blade(origin+(t-.5)*length+un(-.076,.076),sway+f*width*(mass+.15)+un(-.076,.076))
                z=-.064+peak*mass*max(.0,1-abs(f/1.3 if f>0 else f/.7))**.68*un(.53,1.37)
                v.append((x*.001,y*.001,z*.001))
                if j and h:
                    idx=len(v)-1
                    faces.append((idx-n-2,idx-1,idx,idx-n-1))
            if t>.07 and t<.94 and r.random()<.46:
                x,y=blade(origin+(t-.5)*length,sway+width*mass*un(-.76,1.58))
                dust.lump((x,y,.049),un(.11,.27),n=2)
    for i in range(PUSHED_CRUMBS):
        x,y=blade(un(-42,41),r.gauss(.81,1.72))
        dust.particle((x,y,.03),un(.08,.22),stretch=un(1.03,2.31))
    # Sharp and soft remnants of starch in the wake of the scraper
    for i in range(STRAIN_LINES):
        u=r.choice((-37,-30,-21,-1,11,21,31,38))+un(-3,3)
        u0=un(-.083,.073)
        w=un(.071,.52)
        length=un(12,52)
        shift=un(0,11)
        for k in range(r.randint(20,53)):
            t=r.random()*length+shift
            x,y=blade(u+u0*t+r.gauss(0,w),-t)
            if min(x,y)<6:continue
            rad=un(.041,.151)
            dust.particle((x,y,.26*rad),rad,stretch=un(.79,1.48))
    pos=(base.BOARD_X[0],base.BOARD_Y[0],TOP)
    caked=s._mat(PRE+'compressed grain','#CFB89A',.77,grain=2532,depth=.000136,var=.58)
    s._mesh(PRE+'pushed ridges',v,faces,caked,pos,col=col,smooth=True)
    dust.bake(col,mat,'scattered along the scrape')


def board_dust(col,mat):
    r=random.Random(DUST_SEED)
    un=r.uniform
    dust=Dust(r)
    sticky=Dust(r)
    # Sticky crumbs shoved into the two fresh gouges
    for j in range(STICKIES):
        x,y,a=(72,41,1.25) if j%2 else (63,49,1.44)
        t=un(-25,27)
        sticky.lump((x+t*cos(a),y+t*sin(a),.056),un(.22,.56),n=5)
    sticky.bake(col,s._mat(PRE+'starchy paste','#C7A47B',.37,grain=1071,depth=.000096),'pasted incisions')
    # Correlated tumble of the fines around broken clumps.
    anchors=[]
    def pick():
        for _ in range(40):
            choice=r.random()
            if choice<.22:
                u=un(-45,44)
                x,y=blade(u,r.gauss(.86,1.41))
            elif choice<.41:
                idx=r.randrange(6)
                x,y,a=base.FOLDS[idx]
                x=(x-base.BOARD_X[0])*1000+ADJUST_MM[idx][0]
                y=(y-base.BOARD_Y[0])*1000+ADJUST_MM[idx][1]
                ang=un(0,tau)
                dist=r.gauss(13.4,2.54)
                x+=cos(ang)*dist
                y+=sin(ang)*dist
            elif choice<.90:
                x,y,rx,ry,strength=r.choice(PADS[:9] if r.random()<.81 else PADS)
                x,y=r.gauss(x,rx*.54),r.gauss(y,ry*.61)
            else:
                x,y=un(9,243),un(9,160)
            if 8<x<W*1000-9 and 8<y<H*1000-9:return x,y
        return 145,65
    for j in range(BOARD_CRUMBS):
        x,y=pick()
        anchors.append((x,y))
        sz=.14+.49*r.random()**2.7
        if j%7==0:sz*=1.52
        dust.lump((x,y,sz*.19),sz,n=r.randint(1,4))
    for j in range(BOARD_SPECKS):
        if j%5<3:
            x0,y0=r.choice(anchors)
            sigma=un(.48,3.6)
            x,y=r.gauss(x0,sigma),r.gauss(y0,sigma)
            if min(x,y)<7:x,y=x0,y0
        else:
            x,y=pick()
        size=.034+.102*r.random()**1.8
        dust.particle((x,y,size*.22),size,stretch=un(.85,1.68))
    dust.bake(col,mat,'siftings')


def pack_filling(shell,skin):
    """The flattened bottom and finger pressure push mince away from the seam.
    Keep the core immediately inside the shell even in the tight directions."""
    from mathutils.bvhtree import BVHTree
    core=next(ch for ch in skin.children if 'filling' in ch.name)
    tree=BVHTree.FromPolygons([v.co for v in shell.vertices],[f.vertices[:] for f in shell.polygons])
    for v in core.data.vertices:
        ray=v.co.normalized()
        hit,_,_,length=tree.ray_cast((0,0,0),ray)
        if length is not None and length<v.co.length+.00034:
            v.co=ray*(length-.00034)
    # An edge of the low-poly stuffing can still cut across a concavity.
    faces=[p.vertices[:] for p in core.data.polygons]
    for _ in range(6):
        bulk=BVHTree.FromPolygons([v.co for v in core.data.vertices],faces)
        touched={k for _,f in tree.overlap(bulk) for k in faces[f]}
        if not touched:break
        for k in touched:
            v=core.data.vertices[k]
            v.co-=v.co.normalized()*.00023
    core.data.update()
    return tree


def skin_dust(col,mat,skins):
    # Pick on the finished shell, including inside the pleats. Store two
    # displacement vectors per surface point through Subsurf and Solidify;
    # baked shape keys on the grain batches then follow the ear as it lifts.
    for j,skin in enumerate(skins):
        if j not in LIFTS:continue
        for k,motion in enumerate(draft_field(skin,j)):
            at=skin.data.attributes.new(PRE+'d'+str(k),'FLOAT_VECTOR','POINT')
            at.data.foreach_set('vector',np.ascontiguousarray(motion,dtype=np.float32).ravel())
        skin.data.update()
    graph=bpy.context.evaluated_depsgraph_get()
    for j,skin in enumerate(skins):
        ev=skin.evaluated_get(graph)
        tree=pack_filling(ev.data,skin)
        points=xyz(ev)
        normals=np.empty((len(points),3),np.float32)
        ev.data.vertices.foreach_get('normal',normals.ravel())
        x,y,z=points.T
        r=random.Random(SKIN_SEED*12+j)
        un=r.uniform
        toward=np.asarray(skin.rotation_euler.to_matrix().transposed()@Vector((-.84,-.37,.50)))
        # Bias to the pinch and the lightly dusted shoulders.
        target=(normals@toward>.01)|(normals[:,2]>.54)
        head=np.where(target&(z>1)&(x<9))[0].tolist()
        pinch=np.where(target&(z>-3)&(x>7)&(x<16))[0].tolist()
        ears=np.where(target&(x>13))[0].tolist()
        dust=Dust(r)
        anchors=[]
        for i in range(SKIN_CLUMPS[j]+SKIN_SPECKS[j]):
            pool=r.choice((pinch,pinch,pinch,head,head,ears))
            idx=r.choice(pool)
            if i<SKIN_CLUMPS[j]:
                radius=un(.148,.47)
                anchors.append(idx)
                dust.lump(points[idx]+normals[idx]*radius*.18,radius,idx,n=5)
            else:
                if r.random()<.38:idx=r.choice(anchors)
                rad=un(.044,.126)
                tangent=np.cross(normals[idx],[un(-1,1),un(-1,1),un(-1,1)])
                dust.particle(points[idx]+normals[idx]*rad*.23+tangent*un(.025,.39),rad,idx,un(.85,1.65))
        # Concentrate tiny, broken cakes where a floured finger has
        # sealed the visible seam. Reject back faces and hidden surfaces.
        close=np.where((normals@toward>.19)&(x>7)&(x<18)&(z>-2)&(z<12))[0].tolist()
        r.shuffle(close)
        want=31 if j==0 else 14
        view=Vector(toward).normalized()
        for idx in close:
            hit=tree.ray_cast(Vector(points[idx]*.001)+view*.000025,view)
            if hit[0] is not None:continue
            radius=un(.15,.32) if want%3==1 else un(.066,.18)
            dust.lump(points[idx]+normals[idx]*radius*.38,radius,idx,n=4)
            for _ in range(4):
                tangent=np.cross(normals[idx],[un(-1,1),un(-1,1),un(-1,1)])
                dust.particle(points[idx]+tangent*un(.08,.37),un(.05,.13),idx,un(.98,1.8))
            want-=1
            if not want:break
        grains=dust.bake(col,mat,'trapped flour '+str(j+1),skin)
        if j in LIFTS:
            fields=[]
            for k in range(2):
                field=np.empty((len(points),3),np.float32)
                ev.data.attributes[PRE+'d'+str(k)].data.foreach_get('vector',field.ravel())
                fields.append(field[dust.parents])
            animate(grains,j,fields)
    for j,skin in enumerate(skins):
        if j in LIFTS:
            for k in range(2):
                at=skin.data.attributes[PRE+'d'+str(k)]
                skin.data.attributes.remove(at)
            animate(skin,j,draft_field(skin,j))


def build():
    col=bpy.data.collections.new('FOLDS')
    bpy.context.scene.collection.children.link(col)
    board(col)
    skins=folds(col)
    flour=starched()
    board_dust(col,flour)
    blade_piles(col,flour)
    skin_dust(col,flour,skins)
    offcuts(col,s._mat(PRE+'edge of sheet','#EACF9C',.67,grain=159,depth=.00021))
