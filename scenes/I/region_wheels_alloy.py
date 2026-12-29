"""Surface history of the two close aluminium wheels. Coordinates are in mm.
Wear lives in rotating coordinates, with the holes and bolt circles that caused it.
The image and shaders are stored in the .blend. No files are read by the farm.
"""
import numpy as np
from math import tau, cos, sin
import bpy
import base
import shared
from region_wheels_rubber import upsample, sat, rise, bell, F32

R = base.RIM_R * 1000
WIDTH = 602.
RES = (1536,1280,768)
VENTS = 12
STEP = tau/VENTS
BAR_SCARS = 16
VENT = .74*R
STUD = .47*R
VALVE = .76*R
FUSE_R = 215.
# Clock angles refer to the +X direction on the outward face. Roles are
# servicing nicks in the flange and older hot discharge from individual bores.
NICKS = (((4.57,19.),(1.067,11.)), ((5.69,16.),), ((3.86,15.),(5.35,8.)))
HOT = (((4,1.05),(10,.85)), ((1,.90),(5,.77)), ())
FRESH = ({2,9},{7})
LABEL = 'WHEELS_'

class Dish:
    def __init__(self,index,seed):
        self.index=index
        self.n=n=RES[index]
        self.rng=np.random.default_rng(seed)
        self.x=(np.arange(n,dtype=F32)[None,:]+.5-n/2)*(WIDTH/n)
        self.z=self.x.T
        self.r=np.hypot(self.x,self.z)
        self.a=np.arctan2(self.z,self.x)

    def grain(self,w):
        n=min(self.n,round(WIDTH/w))
        g=self.rng.standard_normal((n,n),dtype=F32)
        if n==self.n: return g
        return upsample(upsample(g,self.n,1),self.n,0)

    def circle(self,u,rad):
        return np.hypot(self.x-cos(u)*rad,self.z-sin(u)*rad)

    def wipe(self):
        """Where factory enamel survives. Exposed alloy on fillets and flange."""
        self.base=self.grain(29.)
        self.flake=self.grain(2.3)
        self.salt=self.grain(.69)
        self.fog=self.grain(7.5)
        r=self.r
        lathe=self.rng.standard_normal(3200,dtype=F32)
        self.mill=lathe[(r*4.35).astype(np.int32)]
        angle=self.a
        # Irregular streaks of old oxide travelling radially. Break them on
        # the high parts of the casting and in the hand-wiped areas.
        def streak(f):
            s=self.rng.standard_normal(f,dtype=F32)
            q=f*(angle/tau+.5+.00007*r)
            i=np.floor(q).astype(np.int32)
            return s[i%f]+(q-i.astype(F32))*(s[(i+1)%f]-s[i%f])
        self.dust=streak(760)*.38+streak(234)*.32+streak(80)*.54+streak(36)*.13
        self.rough=(.361+.017*self.flake+.012*self.salt+.025*self.fog+
                    .042*self.base+.021*self.dust)
        # On the exposed face the film of paint is fairly even. The
        # remaining texture reads strongest through the dull deposit.
        self.height=(.50+.030*self.flake+.025*self.salt+.018*self.fog)
        self.paint=(.741+.031*self.base+.03*self.fog+.024*self.flake+
                    .047*self.salt+.035*self.dust)
        # Machined flange. One narrow grease line in the undercut.
        high=rise(r,260.,267.)
        self.paint+=high*(.092+.046*self.mill)
        self.rough-=high*(.065+.049*self.mill)
        self.height+=.035*high*self.mill
        self.grime(bell(r-247,16.)*(.59+.22*self.dust+.23*self.base))
        self.grime(bell(r-251,2.4)*.64)
        self.grime(bell(r-277.6,.96)*.82)
        self.grime(bell(r-288.8,2.)*.7)
        self.grime(bell(r-99.,28.)*.46)
        self.grime(bell(r-93.,9.)*.59)
        self.grime(bell(r-109.,5.4)*.27)
        self.grime(bell(r-154.,11.)*.14)
        # The cavities retain a belt of brown carbon. Keep a turned land
        # between this and the tie-bolt seats, so the two bands separate
        # after the shutter has mixed two to three successive spokes.
        if self.index!=2:
            ash=bell(r-195.,42.)*(.68 if self.index==0 else .43)
            self.grime(ash*(1.+.33*self.fog+.53*self.dust+.44*self.base))
            self.grime(bell(r-125.,29.)*(.49+.22*self.fog+.28*self.base))
            self.grime(bell(r-223.,5.)*.18)
            self.grime(bell(r-116.,6.)*.21)
            self.grime(bell(r-266.,4.)*(.46+.32*self.dust))
            self.rough+=.032*ash
            # Very narrow arcs of the machined face where a rag can reach.
            self.paint+=.07*bell(r-164.,4.5)+.06*bell(r-264.,2.2)
            self.rough-=.072*bell(r-273.,3.7)
        rubbed=bell(r-160.,24.)+.76*bell(r-235.,21.)
        self.rough-=rubbed*.086
        self.paint+=rubbed*.044

    def grime(self,mask):
        f=sat(mask+.27*mask*self.flake+.12*mask*self.fog)
        self.paint-=.325*f
        self.rough+=.145*f
        self.height+=.042*f

    def openings(self):
        """Fundamental sector repeated exactly, dirt and pitting aren't."""
        k=(self.a+STEP*.5)//STEP
        local=self.a-STEP*k
        q=self.r*np.cos(local)
        h=self.r*np.sin(local)
        d=np.hypot(q-VENT,h)
        # The old web has a pair of hotter sectors and a patch wiped clean
        # when a socket was last put on a tie nut. Keep the sweep legible
        # over about one shutter's travel. Vary the feather at each vent.
        if self.index<2:
            start=2.24 if self.index else 4.53
            cleaned=rise(np.cos(self.a-start+.026*self.base),.56,.985)
            next_pass=rise(np.cos(self.a-start+2.11+.045*self.fog),.84,1.)
            sweep=cleaned+.52*next_pass
            wipe=sat(sweep*bell(self.r-197.,92.)*(.94+.1*self.flake+.28*self.fog))
            self.paint+=wipe*(.184 if self.index else .216)
            self.rough-=wipe*.083
            # At the edge of a cloth are two narrower streaks of polish.
            for radius in (224.,233.):
                rag=bell(self.r-radius+2.1*self.base-.84*self.fog,4.7)*sweep
                self.paint+=.128*rag
                self.rough-=.088*rag
            dirt=.92-.6*sweep+.28*np.sin(2.37*(k%VENTS)+self.index)
            # The trailing sides of the webs catch the heaviest deposits.
            # Let one dirty sector extend over several adjacent vents, so
            # its change of value survives the first turn of the wheel.
            phase=5.92 if self.index==0 else 3.94
            sector=rise(np.cos(self.a-phase+.052*self.base),.23,.98)
            runoff=bell(self.r-194.-4.*self.base,68.)
            stain=sector*runoff*sat(.81+.26*self.dust+.18*self.fog)
            self.grime(stain*(.78 if self.index==0 else .56))
            flank=bell(h-33.+.10*(q-202.)+2.*self.fog,16.)
            feather=rise(q,168.,203.)*rise(q,256.,230.)
            self.grime(flank*feather*dirt*sat(.39+.28*self.dust+.16*self.base))
            # A narrow wipe just outside two adjacent holes, where the
            # rag cleared powder from the rim but missed the recesses.
            swath=rise(np.cos(self.a-phase-.35),.885,.99)
            wipe=swath*bell(self.r-232.+2.5*self.base+.83*self.fog,7.)
            self.paint+=wipe*.244
            self.rough-=wipe*.098
        else:
            dirt=1.
        # Raised ring with a worn leading edge and trapped dark dust at its foot.
        self.grime(bell(d-35.4,8.4)*dirt*(.4+.28*self.dust+.21*self.base))
        self.grime(bell(d-35.2,1.85)*(.31+.16*self.fog))
        self.grime(rise(d,26.,20.)*.70)
        fillet=bell(d-29.,2.5)
        self.paint+=.086*fillet
        self.rough-=.064*fillet
        # Oxide streaks lift outwards off each pair of edges.
        trails=bell(abs(h)-25.,13.)*bell(q-224.,39.)
        self.grime(trails*dirt*(.4+.32*self.dust+.23*self.fog))
        # Two slightly darker, hotter outlets on each face.
        for hole,scale in HOT[self.index]:
            u=hole*STEP
            cross=self.r*np.sin(self.a-u-.025)
            along=self.r*np.cos(self.a-u)
            breadth=40.+.29*(along-195.)
            mask=bell(cross/np.maximum(1.,breadth),1.37)*bell(along-226.,73.)
            self.grime(mask*scale*(1.+.33*self.base+.29*self.dust))
        # Tie bolt seats, streaked outwards. Slightly cleaner around replacements.
        d=np.hypot(q-STUD,h)
        self.grime(bell(d-19.,7.)*(.41+.22*self.base))
        self.grime(bell(d-19.7,2.8)*.55)
        self.grime(bell(d-21.,21.)*(.21+.12*self.dust))
        self.grime(bell(abs(h)-16.,6.)*bell(q-153.,28.)*(.25+.22*self.dust))
        if self.index==2: return
        # Bright little socket marks where the washer has been disturbed.
        replaced=np.zeros_like(k,dtype=bool)
        for j in FRESH[self.index]:
            replaced |= (k==j) | (k==j-VENTS)
        region=replaced*bell(d-21.4,5.7)*sat(.48+.27*self.base+.24*self.fog+.23*self.salt)
        self.paint+=region*.34
        self.rough-=region*.125
        self.height-=region*.12
        # Old valve stain strays towards the next vent.
        a=STEP*.5
        u=self.circle(a,VALVE)
        self.grime(rise(u,38.,14.)*.88)
        # The lead plug opposite the valve darkens round its washer.
        socket=self.circle(a+tau*.5,FUSE_R)
        self.grime(rise(socket,23.,13.)*.73)
        swept=self.r*np.sin(self.a-a)+.123*(self.r-FUSE_R)
        self.grime(bell(swept,10.)*rise(socket,49.,14.)*.47)
        self.grime(bell(u-15.,4.4)*.64)
        dx=self.r*np.sin(self.a-a)+(.28 if not self.index else -.16)*(self.r-VALVE)
        stain=bell(dx,14.)*bell(self.r-231.,44.)*rise(self.r,204.,219.)
        stain*=rise(u,72.,38.)
        self.grime(stain*(1.06+.31*self.dust+.28*self.base))
        for bias,reach,width in ((4.,57.,3.8),(-8.,63.,1.9),(12.,51.,2.6)):
            tail=bell(dx-bias,width)*rise(u,reach,28.)*rise(self.r,201.,222.)
            self.grime(tail*(.41+.3*self.fog))

    def scars(self):
        # A few dull chips exposing the dark primer, some with a brighter
        # centre cut to the bare metal. Surface loss peaks on the rolled rim.
        r=self.r
        irregular=self.flake*.46+self.salt*.35+self.fog*.52
        pock=sat(1.46*(self.flake+.82*self.salt-2.25))
        self.paint-=pock*.33
        self.height-=pock*.18
        if self.index<2:
            # Residue on the rim around the areas disturbed by the tyre bar.
            # Keep a thin interrupted highlight on the rolled edge itself.
            a=(.749,4.993)[self.index]
            grime=rise(np.cos(self.a-a),.24,.97)
            drag=bell(r-275.+self.base*2.7,17.5)
            self.grime(drag*grime*(.68+.26*self.fog+.25*self.dust))
            self.grime(bell(r-268.,5.5)*grime)
            self.paint+=.06*bell(r-284.,2.2)*grime
        for a,span in NICKS[self.index]:
            x=r*np.sin(self.a-a)
            z=r*np.cos(self.a-a)
            d=np.hypot(x/(span*1.17),(z-280.+.18*x)/6.)
            border=rise(d+.26*irregular,1.42,.87)
            cut=rise(d+.27*irregular,1.16,.68)
            self.paint+=-.82*border+.92*cut
            # Exposed primer and tool drag off one end of each gouge.
            drag=rise(x,-span*.42,-span*1.6)*rise(x,-span*2.8,-span*2.)
            for line in (277.,281.2,283.):
                slip=bell(z+.14*x+irregular-line,1.75)*drag
                self.paint-=.53*slip
                self.rough-=.142*slip
                self.height-=.27*slip
            self.rough+=.1*border-.23*cut
            self.height-=.3*border
        # Nicks from tyre bars, in short groups set apart from one another.
        for i in range(BAR_SCARS):
            angle=self.rng.uniform(0.,tau)
            rad=self.rng.uniform(265.,286.)
            sx,sz=cos(angle),sin(angle)
            u,v=rad*sx,rad*sz
            ix,iz=[int(self.n*(k/WIDTH+.5)) for k in (u,v)]
            span=int(self.n*29./WIDTH)
            k=(slice(max(0,iz-span),min(self.n,iz+span+1)),
               slice(max(0,ix-span),min(self.n,ix+span+1)))
            x=self.x[:,k[1]]-u
            z=self.z[k[0]]-v
            a=z*sx-x*sz
            weight=self.rng.uniform(-.9,.9)
            b=self.r[k]-rad+weight*a
            for j in range(self.rng.integers(2,8)):
                l=self.rng.uniform(4.,19.)
                y=b-self.rng.normal(0,2.)
                d=np.hypot((a+self.rng.normal(0,4.))/l,y/self.rng.uniform(.52,1.55))
                q=sat(2.8-2.2*d+.67*irregular[k])
                self.paint[k]-=q*self.rng.uniform(-.16,.4)
                self.rough[k]-=q*.115
                self.height[k]-=q*.23

    def pixels(self):
        self.wipe()
        self.openings()
        if self.index==2:
            # Inboard-facing flange on S.F.O is seen through the brakes.
            self.grime(bell(self.r-271.,11.)*(.61+.28*self.dust))
            self.grime(bell(self.r-287.2,3.4)*.67)
        self.scars()
        if self.index==1:
            self.paint=self.paint*.84+.068
            self.rough+=.041
        rgb=np.empty((self.n,self.n,4),F32)
        rgb[:,:,0]=np.clip(self.paint,.046,1.)
        rgb[:,:,1]=np.clip(self.rough,.209,.82)
        rgb[:,:,2]=self.height
        rgb[:,:,3]=1.
        np.clip(rgb,0.,1.,out=rgb)
        return rgb

def cast_finish(source,idx,im):
    mat=source.copy()
    mat.name=LABEL+'Enamel.Dish.'+str(idx)
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    p.location=(470,350)
    nodes.get('Material Output').location=(790,300)
    def node(name,x,y):
        n=nodes.new('ShaderNode'+name)
        n.location=x,y
        return n
    xyz=node('TexCoord',-1390,460)
    axes=node('SeparateXYZ',-1190,460)
    link(xyz.outputs['Object'],axes.inputs[0])
    v=node('CombineXYZ',-1004,460)
    link(axes.outputs[0],v.inputs[0])
    link(axes.outputs[2],v.inputs[1])
    map_to_dish=node('VectorMath',-830,460)
    map_to_dish.operation='MULTIPLY_ADD'
    map_to_dish.inputs[1].default_value=(1000/WIDTH,1000/WIDTH,0.)
    map_to_dish.inputs[2].default_value=(.5,.5,0.)
    link(v.outputs[0],map_to_dish.inputs[0])
    pic=node('TexImage',-640,460)
    pic.image=im
    link(map_to_dish.outputs[0],pic.inputs[0])
    sep=node('SeparateColor',-330,430)
    link(pic.outputs[0],sep.inputs[0])
    ramp=node('ValToRGB',-80,480)
    ramp.label='Dust, heat and worn enamel'
    r=ramp.color_ramp
    stops=((0.,'362C2A'),(.21,'4b403b'),(.42,'746860'),(.66,'AAA49C'),(.8,'C4C5C4'),(1.,'D4D5D5'))
    for i,(v,col) in enumerate(stops):
        e=r.elements[0] if not i else r.elements[-1] if i==len(stops)-1 else r.elements.new(v)
        e.position=v
        e.color=shared._linear('#'+col)
    link(sep.outputs[0],ramp.inputs[0])
    link(ramp.outputs[0],p.inputs['Base Color'])
    link(sep.outputs[1],p.inputs['Roughness'])
    metal=node('MapRange',-64,170)
    metal.inputs[1].default_value=.25
    metal.inputs[2].default_value=.57
    metal.inputs[3].default_value=.86
    metal.inputs[4].default_value=.19
    link(sep.outputs[1],metal.inputs[0])
    link(metal.outputs[0],p.inputs['Metallic'])
    b=node('Bump',140,-135)
    b.inputs['Distance'].default_value=.0012
    b.inputs['Strength'].default_value=.46
    link(sep.outputs[2],b.inputs['Height'])
    link(b.outputs[0],p.inputs['Normal'])
    return mat

def worked(mat, rub=1., scale=1., fragile=False):
    """Satin wear on small metal parts, patina on valve fittings and ink."""
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    p=nodes.get('Principled BSDF')
    p.location=(220,290)
    nodes.get('Material Output').location=(600,300)
    def node(kind,x,y):
        n=nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def calc(op,a,b,x,y):
        n=node('Math',x,y)
        n.operation=op
        for i,z in enumerate((a,b)):
            if isinstance(z,bpy.types.NodeSocket): link(z,n.inputs[i])
            else: n.inputs[i].default_value=z
        return n.outputs[0]
    co=node('TexCoord',-1580,320)
    grain=node('TexNoise',-1340,300)
    grain.inputs['Scale'].default_value=96.*scale
    grain.inputs['Detail'].default_value=4.5
    grain.inputs['Roughness'].default_value=.74
    link(co.outputs['Object'],grain.inputs[0])
    island=node('NewGeometry',-1320,610)
    fine=node('TexNoise',-1340,-85)
    fine.inputs['Scale'].default_value=510.*scale
    fine.inputs['Detail'].default_value=2.5
    link(co.outputs['Object'],fine.inputs[0])
    f=calc('MULTIPLY',island.outputs['Random Per Island'],.18,-1060,550)
    f=calc('ADD',calc('MULTIPLY',grain.outputs[0],.49,-1060,310),f,-850,440)
    f=calc('ADD',calc('MULTIPLY',fine.outputs[0],.33,-1060,100),f,-654,240)
    ramp=node('ValToRGB',-392,482)
    link(f,ramp.inputs[0])
    p0,p1=ramp.color_ramp.elements
    p0.position=.32
    p1.position=.68
    p0.color=tuple(q*(1.-.72*rub) for q in tuple(mat.diffuse_color)[:3])+(1.,)
    p1.color=tuple(min(.78,q*(1.+.66*rub)) for q in tuple(mat.diffuse_color)[:3])+(1.,)
    color=ramp.outputs[0]
    if fragile:
        # Sparse flecks of old paint lost at each end of a bristle.
        chip=node('ValToRGB',-400,790)
        chip.color_ramp.elements[0].position=.55
        chip.color_ramp.elements[1].position=.713
        link(fine.outputs['Fac'],chip.inputs[0])
        mix=node('MixRGB',-65,690)
        mix.inputs[2].default_value=shared._linear('#3E3533')
        link(chip.outputs[0],mix.inputs[0])
        link(color,mix.inputs[1])
        color=mix.outputs[0]
    link(color,p.inputs['Base Color'])
    q=node('MapRange',-389,180)
    rough=p.inputs['Roughness'].default_value
    q.inputs[1].default_value=.3
    q.inputs[2].default_value=.7
    q.inputs[3].default_value=min(.94,rough+.21*rub)
    q.inputs[4].default_value=max(.198,rough-.115*rub)
    link(f,q.inputs[0])
    link(q.outputs[0],p.inputs['Roughness'])
    bump=node('Bump',-370,-130)
    bump.inputs['Strength'].default_value=.32*rub
    bump.inputs['Distance'].default_value=.00085
    link(fine.outputs[0],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
