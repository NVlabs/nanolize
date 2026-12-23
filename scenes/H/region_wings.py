"""Four rear-projected wing fields in MOCR-2.

One soft, continuous diffuser per aperture. Artwork and film gates are drawn
at build time, in screen coordinates (upper left 0,0 through lower right 1,1).
Time and received figures have separate cadence. Only packed data and keyed
F-curves are needed after the build. No writing to disk or render-time Python.
"""
import math
from functools import lru_cache
import bpy
import numpy as np
import base
import shared

SEED = 40021
TABLES = (0, 1, 4)
PLOT = 3
SUBDIV = 20
LENS_DUST = 26
# Distance from the hard stop to the scattered light at a glass edge.
MASK_SHADOW = {0:(.007,.013),1:(.009,.010),3:(.005,.009),4:(.009,.016)}
MOUNT_CONTACTS = ((.098,.0062,.012),(.284,.0022,.009),
                  (.338,.009,.012),(.35,.0032,.006))
ALIGNMENT = {0:(-.0085,.0115,.0012),1:(.0057,-.0084,-.0014),
             3:(.0041,.0068,.0009),4:(-.0109,.0136,-.0017)}
SIZE = {0:1024, 1:1536, 3:1600, 4:1024}
# Hold the outboard fields below the central chart and the cotton shirts.
# The angled glass carries a different pool of light on each screen.
POWER = {0:.193, 1:.206, 3:1.06, 4:.184}
LAST = 216
# Updates are storage events. The clock is a separate input to each projector.
REFRESH = (1,18,39,66,88,109,130,151,172,193,214)
PHASE = {0:-3,1:0,4:4}
DATA_ROWS = {0:(4,3),1:(3,3),4:(2,2)}  # two receiving strips per format
ROW_STEP = {0:.036,1:.037,4:.042}
# Extra line spacing separates successive banks of figures. On Descent
# the first reading is taller, still on the same decimal stops.
BANK_SPACE = {0:0.,1:.012,4:.019}
DESCENT_TYPE = ((.0199,.159),(.0186,.146),(.0183,.157),
                (.0175,.159),(.0176,.143),(.0172,.153))
# Peculiarities in six fixed rows of the exposed film. The stops and the
# wear stay put between transmissions, even when all the digits change.
IMPRESSION = (1.105,.923,1.036,.996,.891,.987)
REGISTER = ((0.,-.0007),(-.0009,.0014),(.0003,-.0003),
            (-.0012,-.0015),(.0002,.0017),(-.0006,.0004))
STORED_TYPE = {0:(.0181,.165),1:(.0168,.156),4:(.0218,.153)}
HISTORY_ROWS = {
    0:((300,280,260,240,220,200),(180,160,140,120,100,80),(2,)),
    1:((304,286,276,266,256,246,232),(222,202,182,162,142,122,102)),
    4:((310,300,290,280),(270,260,250,240),(230,220,200,180),(160,140,120,100)),
}
LABELS = {
    0:('LM-5   VELOCITY',('V','VH','H DOT','GAMMA'),
       ('FPS','FPS','FPS','DEG'),(.358,.535,.715,.899)),
    1:('LM   POWERED DESCENT   P63',('V','H DOT','LM ALT'),('FPS','FPS','FT'),(.348,.548,.833)),
    4:('LM   RANGE TO GO',('RGO','H','VH'),('NM','KFT','FPS'),(.405,.647,.917)),
}
# LOOK 29 plot edges and lower fixed registration pattern (degrees, kft).
CHARTS = ((.126,.966,.057,.432,8,11),(.076,.965,.525,.94,6,5))
LOWER_CROSSES = ((.025,56),(.039,55.1),(.078,53.4),(.082,55.8),(.086,57.3),
                 (.146,56.2),(.245,57.0),(.402,56.8),(.645,57.7),(.674,57.94))
SCATTER = 9
REFERENCE_CROSSES = 14
SAMPLE_PERIOD = 4.
# Old marks lock to mission time even when the editor cuts ahead. Only the
# newly acquired mark on the active segment gets the larger symbol.
# Reconstructed sample times in seconds since PDI. The cyan exposure
# records fewer points than the continuous pen stroke.
ARCHIVE_TIMES = (2,10,17,21,33,43,57,63,74,87,96,102,108,126,137,148,
                 162,178,190,201,214,222,236,250,264,283,292,304,316)
INTERVAL_SAMPLES = (331.,338.)
FRESH_SAMPLES = (('S1',56),('S2',56))
RETURN_FRAMES = (1,10,22,34,46,56,68,80,92,104,116,128,140,152,164,176,188,200,212)
# Slight differences in alignment of the three data slide carriers.
OFFSET = {0:(.009,-.008),1:(-.011,.004),4:(-.008,.013)}
TINT = {0:(.642,.690,.682),1:(.55,.634,.684),4:(.605,.641,.611)}
THROW = {0:(.615,.318,1.28,1.17), 1:(.46,.46,1.19,1.13),
         3:(.58,.395,.84,.96), 4:(.427,.554,1.133,1.29)}
WEAK = {1:(.97,.04,.31),4:(.08,.92,.37)}
# Six displaced images of registration marks on the film and four pinholes.
GHOSTS = {0:((.278,.077),(.744,.889)),1:((.896,.052),(.905,.324)),4:((.06,.296),(.841,.875))}
PINHOLES = {0:(.336,.184),1:(.913,.437),3:(.024,.823),4:(.615,.917)}

# Original stroke alphabet for the data projectors. A pair gives x on 0..6
# and y on 0..9. Curves use a control point and an end point. The number 0
# has a short diagonal slash so it's still distinct from O after diffusion.
PEN = {
    'A':'093069 1555','E':'60000969 0454', 'F':'090060 0454',
    'H':'0009 6069 0464','I':'1050 3039 1959','J':'1060675849291807',
    'K':'0009 6006 2469','L':'000969','M':'0900346069','N':'09006960',
    'T':'0060 3039','V':'003960','W':'0019345960','X':'0069 6009',
    'Y':'003560 3539','Z':'00600969','1':'123039 1959','4':'5059 500666',
    '7':'006029','-':'1454','+':'0464 3137','/':'0960',',':'2819','=':'0353 0656',
}
LOOP = [(3,0),(6,0,6,3),(6,6),(6,9,3,9),(0,9,0,6),(0,3),(0,0,3,0)]
BOWL = [(0,9),(0,0),(3.5,0),(6,0,6,2.25),(6,4.5,3.5,4.5),(0,4.5)]
C = [(5.9,1.8),(5.6,0,3,0),(0,0,0,3),(0,6),(0,9,3,9),(5.7,9,6,6.9)]
CURVED = {
    'h':[[(1,0),(1,9)],[(1,4.9),(1.6,3,3.5,3),(5.8,3,5.8,5.3),(5.8,9)]],
    'p':[[(1,2.5),(1,11)],[(1,5.8),(1,2.5,3.6,2.5),(6,2.5,6,5.8),
                          (6,9,3.6,9),(1,9,1,5.8)]],
    'δ':[[(5,.8),(3,0,1,0),(4,2.9),(6,4,6,6.2),(6,9,3,9),
          (0,9,0,6.2),(0,3.5,3,3.5),(6,3.5,6,6.2)]],
    'B':[BOWL,[(3.5,4.5),(6,4.5,6,6.7),(6,9,3.6,9),(0,9)]],
    'C':[C],
    'D':[[(0,0),(2.3,0),(6,0,6,3.6),(6,5.4),(6,9,2.3,9),(0,9),(0,0)]],
    'G':[C+[(6,5.1),(3.3,5.1)]],
    'O':[LOOP], 'P':[BOWL], 'Q':[LOOP,[(3.6,6.2),(6.1,9.25)]],
    'R':[BOWL,[(3.1,4.5),(6,9)]],
    'S':[[(6,1.6),(5.6,0,3,0),(0,0,0,2.1),(0,3.8,2.8,4.4),
          (6,5.0,6,6.8),(6,9,3,9),(.5,9,0,7.2)]],
    'U':[[(0,0),(0,6.4),(0,9,3,9),(6,9,6,6.4),(6,0)]],
    '0':[LOOP,[(.2,7.2),(5.8,1.8)]],
    '2':[[(0,2.1),(.4,0,3,0),(6,0,6,2.1),(6,3.5,4.3,4.8),
          (1.35,7),(0,8,0,9),(6,9)]],
    '3':[[(0,0),(5.8,0),(2.55,3.9),(3.3,3.9),(6,3.9,6,6.35),
          (6,9,3,9),(.45,9,0,7.1)]],
    '5':[[(5.8,0),(.55,0),(.18,4.25),(1.36,3.42,3.2,3.42),
          (6,3.42,6,6.26),(6,9,3,9),(.54,9,0,7.37)]],
    '6':[[(5.4,.6),(4.6,0,3.6,0),(0,0,0,5.6),(0,9,3.15,9),
          (6,9,6,6.44),(6,3.9,3.18,3.9),(1.3,3.9,0,5.3)]],
    '8':[[(3,4.25),(.35,4.25,.35,2.12),(.35,0,3,0),(5.65,0,5.65,2.12),
          (5.65,4.25,3,4.25),(0,4.25,0,6.64),(0,9,3,9),(6,9,6,6.64),(6,4.25,3,4.25)]],
    '.':[[(3,8.7),(3,9)]],':':[[(3,2.9),(3,3.1)],[(3,7.8),(3,8)]],
    '(':[[(4.6,-.2),(1.2,4.5,4.6,9.2)]],')':[[(1.4,-.2),(4.8,4.5,1.4,9.2)]],
}
CURVED['9']=[[tuple((6 if j%2==0 else 9)-d for j,d in enumerate(pt)) for pt in CURVED['6'][0]]]

# On the powered-descent carrier the 3 has a round shoulder and a
# narrow waist. Leave the other two readouts on their flat-top matrix.
CURVED['round3'] = [[(.28,1.74),(.74,-.04,3.,-.04),(5.63,-.04,5.63,2.04),
                     (5.63,4.13,3.,4.13),(2.35,4.13),(3.13,4.13),
                     (6.,4.13,6.,6.45),(6.,9.,3.,9.),(.67,9.,.03,6.97)]]

def pen_paths(c):
    if c in PEN:
        for s in PEN[c].split():
            yield [(int(a),int(b)) for a,b in zip(s[::2],s[1::2])]
    else:
        for path in CURVED[c]:
            points=[path[0]]
            for end in path[1:]:
                if len(end)==2:
                    points.append(end)
                    continue
                x,y=points[-1]
                a,b,r,s=end
                for k in range(1,7):
                    t=k/6
                    u=1-t
                    points.append((u*u*x+2*u*t*a+t*t*r,u*u*y+2*u*t*b+t*t*s))
            yield points

@lru_cache(maxsize=512)
def character(n,c,h,pitch,weight):
    glyph=Film(n,(0,0,h*1.7+2/n,h*1.7+2/n))
    radius_scale=1.42 if c in '.:' else 1.
    for path in pen_paths(c):
        stroke=[((.3+a*pitch*.119)*h,(.3+b/9)*h) for a,b in path]
        for a,b in zip(stroke,stroke[1:]):
            glyph.stroke(*a,*b,h*weight*radius_scale)
    return glyph.a

def soften(a, count=1):
    """Short separable optical spreading kernel, no wrap beyond the gate."""
    b=np.empty_like(a)
    out=np.empty_like(a)
    for _ in range(count):
        for src,dest in ((a.T,b.T),(b,out)):
            # Leave the first and last rows pinned to the edge sample.
            dest[1:-1]=src[:-2]*.246 + src[1:-1]*.508 + src[2:]*.246
            dest[0]=src[0]*.246+src[0]*.508+src[1]*.246
            dest[-1]=src[-2]*.246+src[-1]*.508+src[-1]*.246
        a=out
    return a

def flare(mask):
    """Light spread over the frosted surface. Form broad wings around
    overprinted points without spreading the core of the rules themselves.
    """
    for d in (1,2,4,8):
        for axis in (0,1):
            # All the marks are inset from the aperture.
            mask=.5*mask+.25*(np.roll(mask,-d,axis)+np.roll(mask,d,axis))
    return mask

class Film:
    """A scalar coverage field in fractions of the screen. Ink, no font file."""
    def __init__(self, n, box=(0,0,1,1), plate=None):
        self.descent=plate==1
        x,y,x1,y1 = box
        self.n = n
        self.x,self.y = round(x*n),round(y*n)
        self.a = np.zeros((round(y1*n)-self.y,round(x1*n)-self.x),np.float32)

    def stroke(self,x,y,x1,y1,w,v=1):
        x,y = self.n*x-self.x-.5,self.n*y-self.y-.5
        x1,y1 = self.n*x1-self.x-.5,self.n*y1-self.y-.5
        r = w*self.n*.5
        bottom,right = self.a.shape
        l = max(0,int(min(x,x1)-r-1))
        t = max(0,int(min(y,y1)-r-1))
        b = min(bottom,int(max(y,y1)+r+2))
        k = min(right,int(max(x,x1)+r+2))
        if t>=b or l>=k: return
        u = np.arange(l,k,dtype='f')-x
        v0 = np.arange(t,b,dtype='f')[:,None]-y
        dx,dy = x1-x,y1-y
        s = np.clip((u*dx+v0*dy)/max(1.e-10,dx*dx+dy*dy),0,1)
        d = np.sqrt((u-dx*s)**2 + (v0-dy*s)**2)
        block = self.a[t:b,l:k]
        np.maximum(block, v*np.clip(r+.5-d,0.,1.),out=block)

    def text(self,x,y,s,h=.017,v=1,align='L',pitch=.97,weight=.145):
        # y at cap line. Monospaced figures sitting on fixed centres.
        adv = h*pitch
        x -= {'R':1.,'C':.5,'L':0}[align]*adv*len(s)
        for i,c in enumerate(s):
            if c==' ': continue
            # Descent uses a slightly condensed set, with small differences
            # in the alignment of individual slugs in the character matrix.
            compact=self.descent
            pw=pitch*(.932 if compact else 1.)
            shape='round3' if compact and c=='3' else c
            a=character(self.n,shape,h,pw,weight)
            dx,dy=0.,0.
            density=v
            if compact:
                dx=.026*adv + .00035*math.sin(i*9.43+y*233+ord(c))
                dy=.00046*math.sin(i*2.11+x*163+ord(c)*.7)
                # Variation is fixed to the character stop on the carrier.
                # A change of value cannot make the whole row breathe.
                if c.isdigit():
                    density*=1.+.088*math.sin((x+i*adv)*407.+y*167.)
            l=round((x+i*adv-.3*h+dx)*self.n)-self.x
            t=round((y-.3*h+dy)*self.n)-self.y
            b,k=a.shape
            u,r=max(0,t),max(0,l)
            block=self.a[u:t+b,r:l+k] if t+b>0 and l+k>0 else None
            if block is None or not block.size: continue
            bh,bw=block.shape
            np.maximum(block,density*a[u-t:u-t+bh,r-l:r-l+bw],out=block)

    def cross(self,x,y,r,v=1,w=.0033):
        self.stroke(x-r,y,x+r,y,w,v)
        self.stroke(x,y-r*1.25,x,y+r*1.25,w,v)

def packed(label, pixels):
    """Store image numbers untransformed. Array row zero goes to UV v=0."""
    h,w = pixels.shape[:2]
    im=bpy.data.images.new('WINGS_'+label,width=w,height=h,alpha=False,float_buffer=False)
    im.colorspace_settings.name='Non-Color'
    rgba=np.empty((h,w,4),np.float32)
    for j in range(3):
        rgba[:,:,j]=pixels if pixels.ndim==2 else pixels[:,:,j]
    rgba[:,:,3]=1.
    im.pixels.foreach_set(rgba.reshape(-1))
    im.update()
    im.pack()
    return im

class Projector:
    """Each additional gate is a strip of printed patches selected with keys."""
    def __init__(self,i):
        self.i=i
        self.n=SIZE[i]
        self.name=('State','Descent','Centre','Range','Trajectory')[i]
        self.mat=bpy.data.materials.new('WINGS_EMIT_'+self.name)
        self.mat.use_nodes=True
        self.mat.cycles.emission_sampling='NONE'
        self.tree=self.mat.node_tree
        self.node=self.tree.nodes.new
        self.link=self.tree.links.new
        self.tree.nodes.clear()
        self.uv=self.add('TexCoord',-1400,200).outputs['UV']
        self.slots=0

    def add(self,name,x,y):
        node=self.node('ShaderNode'+name)
        node.location=x,y
        return node

    def texture(self,img,uv,x,y):
        n=self.add('TexImage',x,y)
        n.image=img
        n.interpolation='Linear'
        n.extension='EXTEND'
        self.link(uv,n.inputs[0])
        return n.outputs['Color']

    def field(self,array):
        self.color=self.texture(packed(self.name+'_Slide',pinhole(array,self.i)),self.uv,-400,500)

    def strip(self,name,box,frames,draw,ink=True):
        blocks=[]
        for f in frames:
            layer=Film(self.n,box,plate=self.i)
            draw(layer,f)
            if not ink:
                frame=soften(layer.a,2)+.32*flare(layer.a)
            elif self.i==1:
                # RGB transmission field to allow lateral colour on the
                # changing figures, too. The gate below controls its contrast.
                frame=1.-spectral_ink(projected_ink(layer),layer)
            else:
                frame=projected_ink(layer)
            blocks.append(frame)
        n=len(blocks)
        h,w=blocks[0].shape[:2]
        atlas=packed(self.name+'_'+name,np.vstack(blocks))
        y=60-self.slots*410
        shift=self.add('VectorMath',-1170,y)
        shift.operation='SUBTRACT'
        self.link(self.uv,shift.inputs[0])
        shift.inputs[1].default_value=(layer.x/self.n,layer.y/self.n,0.)
        # Clamp to the clear border before moving the receiving gate.
        prev=shift
        for x,op,bounds in [(-984,'MAXIMUM',(0.,0.,0.)),(-800,'MINIMUM',(1.,(h-1)/self.n,0.))]:
            stop=self.add('VectorMath',x,y)
            stop.operation=op
            self.link(prev.outputs[0],stop.inputs[0])
            stop.inputs[1].default_value=bounds
            prev=stop
        gate=self.add('VectorMath',-608,y)
        gate.operation='MULTIPLY_ADD'
        self.link(prev.outputs[0],gate.inputs[0])
        gate.inputs[1].default_value=(self.n/w,self.n/(n*h),0.)
        sock=gate.inputs[2]
        for j,f in enumerate(frames):
            sock.default_value=(0.,j/n,0.)
            sock.keyframe_insert(data_path='default_value',index=1,frame=f-.5)
        action=self.tree.animation_data.action
        action.name='WINGS_'+self.name+'_Gates'
        data=self.texture(atlas,gate.outputs[0],-397,y)
        mix=self.add('MixRGB',-75+self.slots*205,430-self.slots*120)
        mix.blend_type='MULTIPLY' if ink else 'ADD'
        if ink and self.i==1:
            self.link(data,mix.inputs[2])
            density=mix.inputs[0]
            density.default_value=.811
            if name in ('Current','Retained'):
                # Only the new figures print dark for a moment as the
                # receiving bank switches. No flashing rectangle or clock.
                density.keyframe_insert('default_value',frame=.5)
                for f in frames[1:]:
                    for elapsed,drop in ((0,.133),(1,.098),(2,.041),(3,.012),(4,0.)):
                        density.default_value=.811+drop
                        density.keyframe_insert('default_value',frame=f+elapsed-.5)
        elif ink:
            self.link(data,mix.inputs[0])
            mix.inputs[2].default_value=(.18,.19,.195,1.)
        else:
            mix.inputs[0].default_value=1.
            paint=self.add('MixRGB',-301,-288)
            paint.blend_type='MULTIPLY'
            paint.inputs[0].default_value=1.
            self.link(data,paint.inputs[1])
            paint.inputs[2].default_value=(.224,1.12,1.255,1.)
            self.link(paint.outputs[0],mix.inputs[2])
        self.link(self.color,mix.inputs[1])
        self.color=mix.outputs[0]
        self.slots+=1
        # Gates change in the half-frame gap between exposures, including
        # at the 180 degree shutter used for the finished film.
        for curve in action.fcurves:
            for key in curve.keyframe_points: key.interpolation='CONSTANT'

    def finish(self,coll,edge):
        """The screen front is a rough diffuser. Let room light wash it a little."""
        bs=self.add('BsdfPrincipled',832,470)
        glass=shared._rgba(shared.DURAL)
        bs.inputs['Base Color'].default_value=tuple(c*.076 for c in glass[:3])+(1.,)
        # A satin viewing face on the data screen under GMT. Hold only a
        # diffuse return from the room on the other three, as before.
        satin=self.i==1
        bs.inputs['Specular IOR Level'].default_value=.37 if satin else .146
        grain=self.add('TexNoise',351,-163)
        grain.inputs['Scale'].default_value=32.
        grain.inputs['Detail'].default_value=3.
        grain.inputs['Roughness'].default_value=.69
        self.link(self.uv.node.outputs['Object'],grain.inputs['Vector'])
        scatter=self.add('MapRange',595,-150)
        scatter.inputs['To Min'].default_value=.132 if satin else .33
        scatter.inputs['To Max'].default_value=.392 if satin else .81
        self.link(grain.outputs[0],scatter.inputs[0])
        self.link(scatter.outputs[0],bs.inputs['Roughness'])
        # Rear light falls a little off axis, particularly in the oblique
        # clock shot. Leave the emission strength free for the lighting pass.
        view=self.add('NewGeometry',105,-523)
        cosine=self.add('VectorMath',311,-523)
        cosine.operation='DOT_PRODUCT'
        self.link(view.outputs['Normal'],cosine.inputs[0])
        self.link(view.outputs['Incoming'],cosine.inputs[1])
        gain=self.add('Math',516,-523)
        gain.operation='MULTIPLY_ADD'
        self.link(cosine.outputs['Value'],gain.inputs[0])
        gain.inputs[1].default_value=.50
        # A little slow, independent lamp drift behind each screen.
        # Smooth these keys only. All preceding strip positions stay stepped.
        rng=np.random.default_rng(SEED+900+self.i)
        bias=gain.inputs[2]
        tick=-4
        while tick<LAST+12:
            bias.default_value=.50+rng.uniform(-.015,.015)
            bias.keyframe_insert(data_path='default_value',frame=tick)
            tick+=int(rng.integers(6,15))
        light=self.add('VectorMath',599,333)
        light.operation='SCALE'
        self.link(self.color,light.inputs[0])
        self.link(gain.outputs[0],light.inputs['Scale'])
        self.link(light.outputs[0],bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value=POWER[self.i]
        self.link(bs.outputs[0], self.add('OutputMaterial',1150,460).inputs[0])
        mesh=diffuser(self,edge)
        ob=bpy.data.objects.new('WINGS_'+self.name,mesh)
        coll.objects.link(ob)
        u=base.SCREEN_U[self.i]
        ob.location=base.wall(u,(base.SCREEN_Z+base.SCREEN_TOP)*.5)
        ob.rotation_euler.z=base.wall_rot(u)

def surface_edge():
    mat=bpy.data.materials.new('WINGS_GroundEdge')
    mat.use_nodes=True
    bs=mat.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value=shared._rgba(base.LIP)
    bs.inputs['Roughness'].default_value=.45
    return mat

def diffuser(p,edge):
    """3.05 m square, 10 mm deep. The lip is part of the glass only.
    Tension leaves a small bow across the face. UVs retain the different
    projector alignments, lens distortion and a few mm of keystone.
    """
    n=SUBDIV
    w=base.SQUARE
    h=base.SCREEN_TOP-base.SCREEN_Z
    bevel=.00165
    pos,faces,uv=[],[],[]
    angle,skew,bow=ALIGNMENT[p.i]
    for row in range(n+1):
        z=row/n-.5
        for col in range(n+1):
            x=col/n-.5
            sag=bow*(1-4*x*x)*(1-4*z*z)
            pos.append((x*(w-2*bevel),sag,z*(h-2*bevel)))
            k=1.+.026*(x*x+z*z-.22)
            uv.append((.5+x*k-z*angle+x*z*skew,.5-z*k-x*angle))
            if col and row:
                a=len(pos)-1
                faces.append((a-n-2,a-n-1,a,a-1))
    front_count=len(faces)
    # Follow the perimeter around the edge into the frame reveal.
    row_len=n+1
    edge_ids=([i for i in range(n)]+[n+row_len*i for i in range(n)]+
              [row_len**2-1-i for i in range(n)]+[row_len*(n-i) for i in range(n)])
    prev=edge_ids
    for dr,depth in ((.72,.00048),(1.,bevel),(1.,.010)):
        first=len(pos)
        for index in edge_ids:
            x,y,z=pos[index]
            pos.append((x*(1+dr*2*bevel/(w-2*bevel)),depth,z*(1+dr*2*bevel/(h-2*bevel))))
            uv.append(uv[index])
        ring=list(range(first,len(pos)))
        for k in range(len(ring)):
            faces.append((prev[k-1],ring[k-1],ring[k],prev[k]))
        prev=ring
    back=len(pos)
    pos.append((0,.010,0))
    uv.append((.5,.5))
    for k in range(len(ring)):
        faces.append((ring[k],ring[k-1],back))
    mesh=bpy.data.meshes.new('WINGS_Glass_'+p.name)
    mesh.from_pydata(pos,[],faces)
    layer=mesh.uv_layers.new(name='WINGS_Film')
    coords=np.asarray([uv[j] for face in faces for j in face],dtype='f')
    layer.data.foreach_set('uv',coords.ravel())
    mesh.materials.append(p.mat)
    mesh.materials.append(edge)
    for k,face in enumerate(mesh.polygons):
        if k<front_count: face.use_smooth=True
        else: face.material_index=1
    mesh.update()
    return mesh

# Derived readings are reconstructed from the
# shared rates. PDI was about 260 NM out (FACTS). Integrate along-track speed
# only to the sample, never extend the plot into the rest of the descent.
def ground_speed(vel,sink):
    return math.sqrt(max(0,vel*vel-sink*sink))

def get_range(f):
    limit=base.PDI_BACK+base.seconds(f)
    t0,v0,nm=0.,5564.9,260.
    for t,h,s,v in base.HISTORY:
        if t>limit:
            t=limit
            _,s,v=base.telemetry(f)
        vt=ground_speed(v,s)
        nm-=(v0+vt)*.5*(t-t0)/6076.11549
        if t>=limit: break
        t0,v0=t,vt
    return nm

def columns(i,f):
    h,s,v=base.telemetry(f)
    if i==0:
        return ('%5.1f'%v,'%5.1f'%ground_speed(v,s),'%+6.1f'%-s,
                '%+5.2f'%(-math.degrees(math.asin(s/v))))
    if i==1:
        # S1 sees this last column beside the h vs h-dot plot. Give it the
        # very same computed height the tracking cross is reporting, in feet.
        return '%6.1f'%v,'%+6.1f'%-s,'%5.0f'%h
    return '%6.2f'%get_range(f),'%6.2f'%(h*.001),'%6.1f'%ground_speed(v,s)

def grain_field(rng,n,columns,rows):
    """Small variations in the light passing through the screen."""
    v=rng.standard_normal((rows+1,columns+1),dtype='f')
    def smooth_rows(a,count):
        u=(np.arange(n,dtype='f')+.5)*count/n
        j=u.astype(np.int32)
        f=u-j.astype('f')
        t=f*f*(3.-2.*f)
        return a[j]+(a[j+1]-a[j])*t[:,None]
    return smooth_rows(smooth_rows(v.T,columns).T,rows)

def stop_shadows(field,i,x,y):
    """A soft projected aperture inside a narrower physical mask.
    Light scatters in the glass right up to the edge of the hard stop.
    The outermost pencil of light catches the dressed glass edge.
    """
    xstop,ystop=MASK_SHADOW[i]
    side=np.minimum(x-.004,1.-x-xstop-.004*(.5-y)**2)
    top=np.minimum(y-ystop+.002*(x-.5),1.-y-.003)
    def edge(d,penumbra,tail):
        e=np.clip(d/penumbra+.46,0.,1.)
        cut=.304+.696*e**2*(3.-2.*e)
        return cut*(1.-.216*np.exp(-np.maximum(d,0.)/tail))
    # The two shadows overlap at the corner.
    field*=edge(side,.009,.027)*edge(top,.012,.036)
    if i==1:
        ground_glass(field,x,y,top,side)
    return np.minimum(side,top)

def ground_glass(field,x,y,top,side):
    """Light piped along two cut edges under GMT, sharper than the soft
    shadow of the projected mask. Squeeze marks break the glint.
    """
    rng=np.random.default_rng(SEED+35)
    n=SIZE[1]
    # A shallow, imperfect contact print just inside the soft shadow.
    dust=grain_field(rng,n,91,276)
    field*=1.+.065*dust*np.exp(-np.abs(side)*52.)
    field*=1.-.093*np.exp(-((top-.007-.00037*dust)/.00196)**2)
    field*=1.-.106*np.exp(-((side-.003-.00047*dust)/.0025)**2)
    # The last few mm are hidden inside the return. Small chips along the
    # bevel catch the light intermittently in the gate shadow.
    d=1.-x-.0083-.00117*y+.00031*dust
    light=(.037+.411*np.exp(-((y-.251)/.064)**2)
           +.266*np.exp(-((y-.068)/.022)**2)+.326*np.exp(-((y-.531)/.081)**2))
    field+=light*np.exp(-(d/.00121)**2)*np.maximum(.15,1.+.376*dust)
    field+=.131*np.exp(-((y-.0056)/.00147)**2)*np.exp(-((x-.746)/.202)**2)
    for bend,width,depth in MOUNT_CONTACTS:
        field*=1.-.53*np.exp(-((y-bend)/width)**4)*np.exp(-(1.-x)/depth)
    # A dark seam inboard of the cut edge fades out between retainers.
    for u,v,h in ((.988,.138,.0032),(.991,.145,.0017),(.989,.263,.0024)):
        region=(slice(int((v-h*6)*n),int((v+h*6)*n)),slice(int(.97*n),None))
        yy=y[region[0]]-v
        xx=x[:,region[1]]-u
        field[region]+=.153*np.exp(-((xx+.49*yy)/.0014)**2-(yy/h)**2)
    edge=slice(round(.951*n),None)
    u=x[:,edge]
    wobble=grain_field(rng,n,6,18)[:,edge]
    field[:,edge]*=1.-.20*np.exp(-((u-.974+.0016*wobble)/.00185)**2
                                    -((y-.173)/.149)**2)
    # The glass catches a fainter, much wider return from the polished
    # lip. Pressure along the rebate interrupts it, especially beneath the
    # upper clamp. Keep this tied to the edge, clear of the data.
    delta=u-.9841+.0019*wobble
    broken=np.clip(.76+.44*wobble+.38*dust[:,edge],0.,1.3)
    field[:,edge]+=.116*broken*np.exp(-(delta/.0032)**2-((y-.39)/.29)**2)
    field[:,edge]*=1.-.165*np.exp(-((delta+.011)/.0076)**2-((y-.494)/.118)**2)

def gate_wear(field,i):
    """Fixed dust in the slide and a few edge rubs in the emulsion.
    Directional marks belong to the slide carrier. No moving film grain.
    """
    n=SIZE[i]
    rng=np.random.default_rng(SEED+197+i)
    rub=Film(n)
    # Fine line from a burr at the gate, with a gap where the pressure lifts.
    xx,yy={0:(.2,.525),1:(.934,.115),4:(.142,.86),3:(.078,.819)}[i]
    for j in range(2):
        length=rng.uniform(.035,.091)
        offset=xx+j*.0037
        start=yy+j*.035
        rub.stroke(offset,start,offset-.0014,start+length,.00093,rng.uniform(.08,.22))
    # One loose curled fibre caught in the light path.
    hx,hy={0:(.738,.22),1:(.958,.012),3:(.716,.761),4:(.196,.534)}[i]
    sign=1 if i in (0,1) else -1
    prev=(hx,hy)
    for t in np.arange(.1,1.01,.1):
        nxt=(hx+sign*.013*t,hy+.016*t+.004*math.sin(4.1*t))
        rub.stroke(*prev,*nxt,.00108,.176+.22*math.sin(math.pi*t))
        prev=nxt
    # Dust on the aperture glass has a sharper edge than dust on the lens.
    for j in range(10):
        u,v=rng.uniform(.035,.965,2)
        if i==1 and j<7:
            u,v=rng.uniform(.705,.971),rng.uniform(.026,.447)
        if i==1 and v<.078 and .58<u<.87:
            v+=.207
            u+=.096
        r=rng.uniform(.0011,.0039)
        rub.stroke(u,v,u+.39*r,v+.16*r, r, rng.uniform(.16,.4))
    field*=1.-soften(rub.a)
    return field

def transmission(paper,x,y,n):
    """Uneven matt layer and fine horizontal processing streaks, visible
    across the plain margin during the tilt down from the clock.
    """
    rng=np.random.default_rng(SEED+413)
    for yy in (.072,.147,.152,.244,.288,.348,.431):
        u=rng.uniform(.657,.985)
        row=slice(round(n*(yy-.012)),round(n*(yy+.012)))
        offset=y[row]-yy+(x-u)*rng.uniform(-.006,.006)
        paper[row]*=1.-rng.uniform(.037,.079)*np.exp(
            -(offset/rng.uniform(.00053,.00172))**2-((x-u)/rng.uniform(.062,.24))**2)
    # A shallow drag mark at the start of one stroke of the coating blade.
    paper*=1.-.082*np.exp(-((y-.312+.02*(x-.94))/.0046)**2-((x-.957)/.061)**2)
    paper*=1.+.022*grain_field(rng,n,13,6)+.017*grain_field(rng,n,9,72)
    # At the edge of the cone the condenser cuts part of the exit pupil.
    # The limit is curved, decentered and broad. Keep a small undimmed
    # shoulder inside it, across the heads of the live columns.
    edge=slice(round(n*.58),None)
    radius=(x[:,edge]-.434)**2+.62*(y-.371)**2
    fade=np.clip((radius-.145)/.165,0.,1.)
    weight=np.clip((x[:,edge]-.581)/.106,0.,1.)
    paper[:,edge]*=1.+weight*weight*(3.-2.*weight)*(
        -.36*fade*fade*(3.-2.*fade)+.102*np.exp(-((radius-.112)/.062)**2))
    # Unequal field at the three typeset column heads on the form.
    for end in LABELS[1][3]:
        paper*=1.+.094*np.exp(-((y-.114)/.026)**2-((x-end+.076)/.106)**2)
    return paper

def blank(i):
    """Lamp hot spot, soft mask and light losses at the corners.
    Dust in the projector is out of focus. The diffuser has finer texture.
    """
    n=SIZE[i]
    rng=np.random.default_rng(SEED+i)
    a,b,c,d=THROW[i]
    y,x=np.ogrid[:n,:n]
    x=(x.astype('f')+.5)/n
    y=(y.astype('f')+.5)/n
    r2=((x-a)*c)**2+((y-b)*d)**2
    peak={0:.256,1:.215,3:.165,4:.242}[i]
    field=(1.009/(1+.672*r2)**2+peak*np.exp(-r2/.061))
    # One of the two outboard lamps is high in its condenser. The other
    # has a broader horizontal pool where the beam meets the lower gate.
    if i==0:
        field*=1.-.145*np.exp(-((x-.244)**2/.121+(y-.82)**2/.045))
    if i==4:
        field*=1.+.053*np.exp(-((x-.599)**2/.183+(y-.517)**2/.058))
    dist=stop_shadows(field,i,x,y)
    if i in WEAK:
        u,v,loss=WEAK[i]
        field*=1-loss*np.exp(-((x-u)**2+(y-v)**2)/.031)
    # Broad silvering and a fine sandy texture, stronger near the cut edge.
    field*=1.+.032*grain_field(rng,n,6,5)
    field*=1.+(.008+.022*np.exp(-np.abs(dist)*15.))*grain_field(rng,n,29,24)
    field*=1.+.012*grain_field(rng,n,131,131)
    field*=1.+.046*rng.standard_normal((n,n),dtype=np.float32)
    # A few soft flecks fall in the projector's light path, fixed on the wall.
    for _ in range(LENS_DUST):
        u,v=rng.uniform(.015,.99,2)
        r=rng.uniform(.0012,.009)
        ys=slice(max(0,int((v-4*r)*n)),int((v+4*r)*n)+1)
        xs=slice(max(0,int((u-4*r)*n)),int((u+4*r)*n)+1)
        q=((x[:,xs]-u)**2+1.2*(y[ys]-v)**2)/r**2
        field[ys,xs]*=1-rng.uniform(.045,.158)*np.exp(-q)
    if i==1:
        transmission(field,x,y,n)
    return gate_wear(field,i)

def pinhole(rgb,i):
    """One flaw in each emulsion, with very little light reaching the rim."""
    x,y=PINHOLES[i]
    n=SIZE[i]
    w=n*(.00169 if i==1 else .00226)
    u,v=round(x*n),round(y*n)
    k=math.ceil(w*6.)
    a,b=np.ogrid[-k:k+1,-k:k+1]
    q=((a+b*.26)**2+.84*b*b)/(w*w)
    intensity=.245 if i!=PLOT else .077
    if i==1:
        # A nick through the emulsion with a thin trailing fragment.
        q=np.minimum(q,((a-b*.79)**2*5.+(b+2.6)**2*.71)/(w*w)+.93)
        q+=.24*np.sin(a*.61+b*.97)
        intensity=.19
    rgb[v-k:v+k+1,u-k:u+k+1,:]+=(intensity*(np.exp(-q)+.095*np.exp(-q/7.)))[:,:,None]
    return rgb

def light_leak(rgb,i):
    """A very little warm light in the lower density parts of the emulsion.
    This tint variation is printed with the form, underneath the live values.
    """
    n=SIZE[i]
    rng=np.random.default_rng(SEED+i+67)
    x0,y0,a,b=THROW[i]
    x=(np.arange(n,dtype='f')+.5)/n
    radius=((x-x0)*a)**2+((x[:,None]-y0)*b)**2
    amber=.124*(radius-.146)+.014*grain_field(rng,n,4,4)
    if i==1:
        # Peripheral cast of the lamp, changing to the cooler glass in shadow.
        amber+=.148*np.exp(-((x-.836)/.116)**2-((x[:,None]-.053)/.198)**2)
        amber-=.218*np.exp(-(1.-x)/.087)
    rgb[:,:,0]*=1.+amber
    rgb[:,:,2]*=1.-.91*amber
    return rgb

def projected_ink(layer):
    """Edge defocus, light leaking past the type and a weak second image.
    Sample in full plate coordinates even when exposing a small moving strip.
    """
    n=layer.n
    core=soften(layer.a)
    soft=soften(core,4)
    x=(np.arange(core.shape[1],dtype='f')+.5+layer.x)/n
    y=(np.arange(core.shape[0],dtype='f')[:,None]+.5+layer.y)/n
    r2=(x-.44)**2+(y-.52)**2
    blend=np.minimum(.74,r2*(.93 if layer.descent else 1.55))
    if layer.descent:
        # Best focus falls across the first few live rows. The small GET
        # lettering and retained rows each sit farther from that plane.
        focus=np.exp(-((x-.709)/.243)**2-((y-.201)/.128)**2)
        blend*=1.-.8*focus
        core+=.44*focus*(layer.a-core)
    ink=core+blend*(soft-core)
    dx=max(1,round(n*.0037))
    ink[1:,dx:]+=.077*(soft[:-1,:-dx]-ink[1:,dx:])
    if layer.descent:
        # A few worn patches of the otherwise matte film transmit light.
        # They do not move with the figures or cross over from a second row.
        ink*=1.+.044*np.sin(x*141.-y*26.)+.047*np.sin(y*697.+x*36.)
        for u,v in ((.741,.166),(.787,.220),(.772,.304),(.749,.343),(.81,.411)):
            col=round(n*u)-layer.x
            row=round(n*v)-layer.y
            if 8<=row<len(y)-8 and 8<=col<len(x)-8:
                section=(slice(row-8,row+8),slice(col-8,col+8))
                q=(y[section[0]]-v)/.00189
                r=(x[section[1]]-u)/.0027
                ink[section]*=1.-.79*np.exp(-(r*r+q*q))
    # A little more fog on the right-hand side of the upper carrier.
    return ink*(1.048-.155*r2-.107*np.exp(-((x-.83)/.17)**2-((y-.058)/.139)**2))

def spectral_ink(ink,layer):
    """The projector lens shifts the red and blue images by less than
    one texel at the edge. All strips share a single optical centre.
    """
    rgb=np.repeat(ink[:,:,None],3,axis=2)
    bias=(np.arange(ink.shape[1],dtype='f')+.5+layer.x)/layer.n-.49
    diff=(ink[:,2:]-ink[:,:-2])*(.74*bias[1:-1])
    rgb[:,1:-1,0]-=diff
    rgb[:,1:-1,2]+=diff
    return np.clip(rgb,0.,1.,out=rgb)

def light_rule(g,x0,x1,y,strength,fade=.152):
    """The tail of a ruling runs out of contrast at the edge of the slide."""
    g.stroke(x0,y,x1-fade,y,.00206,strength)
    for j in range(20):
        s=x1-fade+(j/20)*fade
        g.stroke(s,y,s+fade/20,y,.00206,strength*(1-.86*(j/20)**2))

def format_strip(art,i):
    """Only the typeset form is permanent. End stops are tab positions."""
    title,names,units,stops=LABELS[i]
    x,y=OFFSET[i]
    size={0:.0221,1:.0188,4:.0205}[i]
    art.text(x+.063,y+.045,title,size,.889,pitch=.893,weight=.16)
    art.text(x+.061,y+.11,'PDI + SEC',.0151,.657,pitch=.88,weight=.165)
    for xx,name,unit in zip(stops,names,units):
        if i==0:
            art.text(x+xx,y+.097,name,.016,.748,'R',weight=.163)
            art.text(x+xx,y+.120,unit,.014,.679,'R',weight=.172)
        elif i==1:
            art.text(x+xx,y+.108,name+' ('+unit+')',.0155,.781,'R',.891,.158)
            length={'V':.096,'H DOT':.153,'LM ALT':.152}[name]
            light_rule(art,x+xx-length,x+xx+.006,y+.137,.478,.044)
        else:
            art.text(x+xx,y+.109,name+'  '+unit,.016,.695,'R',weight=.163)
    light_rule(art,x+.063,x+stops[-1]+.050,y+.083,.615)
    # Two faint duplicate fiducials from the optical path, at different stops.
    for u,v in GHOSTS[i]:
        veil=.72 if i==1 else 1.
        art.stroke(u-.003,v,u+.013,v,.0023,.338*veil)
        art.stroke(u,v-.005,u,v+.008,.00236,.302*veil)
        art.stroke(u+.0034,v+.003,u+.014,v+.003,.00193,.185*veil)
    return x,y,stops

def print_vector(g,i,f,yy,strength,row=None):
    """One received or retained row. Negative h-dot means descending."""
    x=OFFSET[i][0]
    stops=LABELS[i][3]
    tag='%5.1f'%(base.seconds(f)+base.PDI_BACK)
    if i==4: tag='%06.1f'%(base.seconds(f)+base.PDI_BACK)
    h,weight=STORED_TYPE[i]
    if i==1 and row is not None:
        h,weight=DESCENT_TYPE[row]
    elif i==1:
        # Two stored banks, exposed separately. Keep the emulsion losses
        # fixed to the strip rather than varying them as a function of time.
        density=math.sin(243*yy+2.3)
        strength*=1.+.111*density
        weight+=.0053*round(math.cos(140*yy))
        yy+=.00083*math.sin(319*yy)
    # Keep the same advance in the live and stored rows on Descent.
    pitch=1.01*.01835/h if i==1 else 1.01
    dx=0.
    if i==1 and row is not None:
        dx,dy=REGISTER[row]
        yy+=dy
        strength*=IMPRESSION[row]
    g.text(x+.179,yy,tag,h*.92,.57 if i==1 else .59,'R',.955*pitch,.166)
    for k,(xx,val) in enumerate(zip(stops,columns(i,f))):
        # Slight offset in registration of the last column on each data plate.
        delta={0:.0019, 1:-.0013, 4:.0014}[i] if k==len(stops)-1 else 0
        exposure=1.-k*.028
        if i==1:
            # Slight differences in impression sit still when the digits change.
            exposure*=1.+.058*math.sin(yy*57.3+xx*79.4)
        g.text(x+xx+dx,yy+delta,val,h,strength*exposure,'R',pitch,weight)

def receive(p,i,first,count,yy,part):
    """Refresh an entire block at once. Old samples latch to the lower bank."""
    def update(g,f):
        for j in range(count):
            row=first+j
            elapsed=row*(1 if i==0 else (2 if i==1 else 3))
            source=f if f==1 else f-part
            print_vector(g,i,source-base.FPS*elapsed,yy+j*ROW_STEP[i],.861-.043*row,row)
    frames=[1]+[t+PHASE[i]+part for t in REFRESH[1:] if t+PHASE[i]+part<=LAST]
    p.strip(('Current','Retained')[part],(.027,yy-.014,.965,yy+(count-1)*ROW_STEP[i]+.034),
            frames,update)

def velocity_history(g,yy):
    """Two compact lists of readings at 20-second intervals. Below
    the lists is the first sample in the flight log, for comparison.
    """
    x=OFFSET[0][0]
    light_rule(g,x+.065,x+.926,yy-.019,.59)
    # One narrow galley rule separates the two columns of past readings.
    g.stroke(x+.483,yy+.006,x+.485,yy+.263,.0021,.496)
    light_rule(g,x+.057,x+.823,yy+.321,.455,.192)
    for j,group in enumerate(HISTORY_ROWS[0][:2]):
        left=x+.058+.462*j
        stops=(left+.061,left+.221,left+.385)
        for end,label in zip(stops,('SEC','V FPS','GAMMA')):
            g.text(end,yy+.012,label,.0148,.786,'R',.962)
        for k,t in enumerate(group):
            v,_,_,gamma=columns(0,base.at_second(t-base.PDI_BACK))
            y=yy+.054+k*.038
            for end,word,a in zip(stops,(str(t),v,gamma),(.604,.828,.743)):
                g.text(end,y,word,.0162,a,'R',1.,.173)
    t=HISTORY_ROWS[0][-1][0]
    v,_,_,gamma=columns(0,base.at_second(t-base.PDI_BACK))
    g.text(x+.06,yy+.365,'PDI + %d SEC'%t,.015,.686)
    g.text(x+.339,yy+.365,'V  '+v+' FPS',.0155,.752)
    g.text(x+.629,yy+.365,'GAMMA  '+gamma+' DEG',.0155,.752)

def range_history(g,yy):
    """Retained vectors read across from latest to earliest, four per bank.
    The tracker keeps a fixed channel order as the time tags change.
    """
    x=OFFSET[4][0]
    stops=(.378,.556,.732,.91)
    # Transpose the archival data on the range card, setting four
    # labels down the left edge of the plate.
    g.stroke(x+.239,yy-.018,x+.237,yy+.523,.00255,.49)
    for j,group in enumerate(HISTORY_ROWS[4]):
        if not j:
            light_rule(g,x+.053,x+.932,yy-.021,.58)
        else:
            light_rule(g,x+.237,x+.897,yy-.02,.375,.21)
        for k,name in enumerate(('PDI + SEC','RGO   NM','H    KFT','VH   FPS')):
            g.text(x+.068,yy+.029*k,name,.015,.886 if not k else .722,'L',.94,.174)
        for stop,elapsed in zip(stops,group):
            f=base.at_second(elapsed-base.PDI_BACK)
            g.text(x+stop,yy,'%d'%elapsed,.0155,.749,'R',.97,.173)
            for k,value in enumerate(columns(4,f)):
                g.text(x+stop,yy+.029*(k+1),value,.0157,.756-.035*k,'R',.97,.175)
        yy+=(.139,.147,.143,.144)[j]
    assert yy-.144+.104<.98, "Range table exceeds the film gate"

def descent_history(g,yy):
    i=1
    x=OFFSET[i][0]
    for group in HISTORY_ROWS[i]:
        light_rule(g,x+.061,x+LABELS[i][3][-1]+.046,yy-.026,.452)
        for elapsed in group:
            f=base.at_second(elapsed-base.PDI_BACK)
            print_vector(g,i,f,yy,.611)
            yy+=ROW_STEP[i]-.001
        yy+=.028

def sheet(p):
    i=p.i
    art=Film(p.n,plate=i)
    x,y,stops=format_strip(art,i)
    count1,count2=DATA_ROWS[i]
    first=y+{0:.164,1:.162,4:.151}[i]
    nextrow=first+count1*ROW_STEP[i]+BANK_SPACE[i]
    history={0:velocity_history,1:descent_history,4:range_history}
    history[i](art,nextrow+count2*ROW_STEP[i]+{0:.048,1:.027,4:.045}[i])
    paper=blank(i)
    ink=projected_ink(art)
    absorption=spectral_ink(ink,art) if i==1 else ink[:,:,None]
    rgb=paper[:,:,None]*(1.-.82*absorption)*np.array(TINT[i],'f')
    p.field(light_leak(rgb,i))
    def clock(g,f):
        if i==1:
            g.text(stops[-1]+x+.018,y+.047,'GET '+base.clock(f),.0139,.638,'R',.918,.146)
        else:
            g.text(stops[-1]+x,y+.047,'GET  '+base.clock(f),.0152,.713,'R',.918,.164)
    times=[1]+[f for f in range(2,LAST+1) if base.clock(f)!=base.clock(f-1)]
    p.strip('GET',(.585,0,.96,.082+y),times,clock)
    receive(p,i,0,count1,first,0)
    receive(p,i,count1,count2,nextrow,1)

def height_sample(f):
    """Coarse family of the dual grid. Positive range counts down to the right."""
    h=base.telemetry(f)[0]
    x0,x1,y0,y1,nx,ny=CHARTS[0]
    return x1-(x1-x0)*get_range(f)/320,y1-(y1-y0)*(h*.001-10)/55

def scales(g):
    """LP0134 / 0048. Both scales from the descent wall, LOOK 29."""
    def caption(x,y,word,h=.0158,align='C',pitch=.91):
        # Open zero on the plot plates as on LP0317, slash on the data sheets.
        g.text(x,y,word.replace('0','O'),h,.954,align,pitch,.156)
    rng=np.random.default_rng(SEED+20)
    def rule(x0,y0,x1,y1,level):
        # Width and density of a ruled exposure change at different rates.
        weight=rng.uniform(.00183,.00245)
        fade=rng.uniform(.08,.25)
        ramp=rng.uniform(.33,.78)
        prev=x0,y0
        for j in range(1,13):
            t=j/12.
            to=x0+t*(x1-x0),y0+t*(y1-y0)
            g.stroke(*prev,*to,weight*(.92+.13*math.sin(t*5.+ramp*6.)),
                     level*(1.-fade*abs(t-ramp)))
            prev=to
    for panel,(left,right,top,foot,nx,ny) in enumerate(CHARTS):
        for j in range(nx+1):
            x=left+(right-left)*j/nx
            rule(x,top,x,foot,.548 if panel else .581)
            if panel==0:
                label_x=x+.01 if j==0 else x
                caption(label_x,foot+.014,str(21-j*3))
                caption(label_x,foot+.045,str(320-j*40))
            else:
                caption(x,foot+.012,('0','.25','.5','.75','1.0','1.25','1.5')[j])
        for k in range(ny+1):
            y=foot-(foot-top)*k/ny
            rule(left,y,right,y,.581 if panel else .533)
            if panel==0:
                label='0' if k==1 else '%.1f'%((k-1)*1.5)
                caption(.116,y-.008,label,.015,'R',.884)
                if k%2==0 or k==11:
                    caption(.047,y-.008,str(10+5*k),.016,'R')
            else:
                caption(.064,y-.008,str(20+10*k),.016,'R')
    caption(.127,.018,'LP0134',.0145)
    caption(.919,.018,'0048',.0145)
    caption(.479,.446,'R',.016)
    caption(.499,.454,'GO',.011)
    caption(.493,.477,'NM',.0145)
    caption(.028,.244,'h',.015)
    caption(.032,.267,'(KFT)',.0131,pitch=.82)
    caption(.024,.703,'h',.016)
    caption(.039,.712,'p',.011)
    caption(.035,.729,'(KFT)',.0132,pitch=.834)
    caption(.446,.953,'δ(DEG)',.0148,pitch=.875)
    # Registration at the film gate.
    for x,y,s,t in ((.012,.016,1,1),(.987,.015,-1,1),(.011,.979,1,-1)):
        g.stroke(x,y,x+s*.013,y,.0026,.81)
        g.stroke(x,y,x,y+t*.009,.0023,.66)

def stored_samples():
    acquired=tuple(base.seconds(frame,sid)+base.PDI_BACK for sid,frame in FRESH_SAMPLES)
    return tuple(sorted(acquired+INTERVAL_SAMPLES))

def range_trace(end):
    """Round the bends of the stroke between sparse reports (about
    0.3 px in S2). Sample marks and live endpoint stay unfiltered.
    """
    sample_times=(*np.arange(2,end,SAMPLE_PERIOD),end)
    points=np.array([height_sample(base.at_second(t-base.PDI_BACK)) for t in sample_times])
    smoothed=points.copy()
    for k,w in ((1,.20),(2,.13),(3,.06),(4,.03)):
        smoothed[k:-k]+=w*(points[2*k:]+points[:-2*k]-2*points[k:-k])
    return smoothed.tolist()

def plots(cyan,gold,white,red):
    """Upper reference, computed height and its second optical trace.
    The vertical terminal detail in the July 25 photo is still in the future.
    The small lower cluster reproduces the reference marks, not a forecast.
    """
    rng=np.random.default_rng(SEED)
    end=base.PDI_BACK+base.seconds(1)
    tip=height_sample(1)
    # Thin red datum, pale and cyan crosses slightly out of register.
    red.stroke(.184,.099,tip[0],.099-.0116*(tip[0]-.184),.0017,.368)
    red.stroke(.231,.103,tip[0]-.016,.096,.00112,.163)
    for j in range(REFERENCE_CROSSES):
        x=.144+j*.0615+rng.normal()*.0021
        if x>tip[0]: break
        y=.0942-.006*(x-.14)+rng.normal()*.00296
        arm=rng.uniform(.0048,.0072)
        cyan.cross(x,y+.003,arm,rng.uniform(.58,.88),.00226)
        if j>0:
            white.cross(x-.0034,y,arm*.81,.366+.23*math.sin(j*2.58),.00204)
    prev=None
    for pt in range_trace(end):
        if prev:
            gold.stroke(*prev,*pt,.00278,.694)
            white.stroke(*prev,*pt,.00248,.472)
            cyan.stroke(prev[0],prev[1]+.0021,pt[0],pt[1]+.0021,.00164,.264)
        prev=pt
    # Slightly open head, so the most recent return is distinct.
    rng=np.random.default_rng(SEED+8)
    for j,t in enumerate(ARCHIVE_TIMES+stored_samples()):
        if t>=end: break
        x,y=height_sample(base.at_second(t-base.PDI_BACK))
        if j<len(ARCHIVE_TIMES):
            y+=rng.normal()*.00195
            # Early marks follow a second slightly displaced optical path.
            # It approaches the fine line as the two images come into register.
            offset=.0009+.00524*max(0,1.-t/206.)
            radius=rng.uniform(.0038,.0069)
            cyan.cross(x+.0007,y+offset,radius,rng.uniform(.46,.927),.00265)
            if j in (0,4,7,11,16,18,19,23,26):
                white.cross(x,y,radius*.91,.526,.00236)
        else:
            cyan.cross(x,y,.0048,.722,.0023)
    # Lower cluster of pale, yellow and cyan marks, open on the right.
    x0,x1,y0,y1,_,_=CHARTS[1]
    def place(strip,delta,hp,radius=.0056,value=.71):
        x=x0+(x1-x0)*delta/1.5
        y=y1-(y1-y0)*(hp-20)/50
        strip.cross(x,y,radius,value,.00256)
    for delta,hp in LOWER_CROSSES:
        place(cyan,delta,hp,.0059,.843)
    rng=np.random.default_rng(SEED+19)
    for j in range(SCATTER):
        strip=(cyan,gold,gold,white)[j%4]
        place(strip,.012+.072*rng.random()**2.0,57.1+rng.normal()*1.74,
              .0042,rng.uniform(.29,.62))
    for delta,hp in ((.045,59),(.078,58.2),(.212,57.7)):
        place(gold,delta,hp)
    place(white,.214,60.2)
    place(white,.014,52.1,.004)
    place(red,.018,61.4,.006,.61)

def next_return(p):
    """Sub-pixel updates to the tip, then one new stored cross.
    Around S2 frame 56 the live nib passes almost exactly over two rules.
    Expose the cross here without speeding up the data to clear those rules.
    """
    mark=dict(FRESH_SAMPLES).get(base.shot_id(),LAST+1)
    # Age in frames, half span and exposure of the stored mark.
    decay=((0,.0168,1.),(2,.015,.835),(5,.0136,.754),(8,.008,.623))
    def draw(g,f):
        # All gates are stepped. After f56 the stored symbol stays behind
        # even when the nib moves on, as on the larger centre plot.
        sample=max(j for j in RETURN_FRAMES if j<=f)
        pt=height_sample(sample)
        g.stroke(*height_sample(1),*pt,.00356,.585)
        g.stroke(*pt,*pt,.0051,.725)
        if f>=mark:
            _,size,light=next(step for step in reversed(decay) if step[0]<=f-mark)
            g.cross(*height_sample(mark),size,light,.00368)
    frames=sorted(set(RETURN_FRAMES)|{mark+age for age,_,_ in decay if mark+age<=LAST})
    x,y=height_sample(1)
    p.strip('Return',(x-.046,y-.046,x+.052,y+.058),frames,draw,False)

def charts(p):
    grid,cyan,gold,white,red=[Film(p.n) for _ in range(5)]
    scales(grid)
    plots(cyan,gold,white,red)
    color=np.full((*grid.a.shape,3),(.0043,.0026,.011),dtype='f')
    # The projection is a little cooler to the left and loses saturation
    # towards the right. Limit the halo to the brighter overprinted tracks.
    gridlight=(.771*soften(grid.a,2)+.106*flare(grid.a))[:,:,None]
    progression=np.linspace(0.,1.,p.n,dtype='f')[None,:,None]
    color+=gridlight*(np.array((.252,.463,.694),'f')+progression*np.array((.227,.097,-.052),'f'))
    for art,tint in [(red,(.888,.039,.094)),(cyan,(.024,.667,1.)),(gold,(1.,.77,.194)),
                     (white,(.833,.955,.98))]:
        # Only process the exposed rectangle of each coloured transparency.
        # Two softening taps plus the four halo passes need a 17 texel border.
        ys,=np.nonzero(art.a.any(axis=1))
        xs,=np.nonzero(art.a.any(axis=0))
        region=(slice(ys[0]-18,ys[-1]+19),slice(xs[0]-18,xs[-1]+19))
        main=soften(art.a[region],2)
        color[region]+=(.898*main+.164*flare(main))[:,:,None]*np.array(tint,'f')
    p.field(color*blank(PLOT)[:,:,None])
    next_return(p)

def build():
    coll=bpy.data.collections.new('WINGS')
    bpy.context.scene.collection.children.link(coll)
    edge=surface_edge()
    for i in (*TABLES,PLOT):
        slide=Projector(i)
        if i==PLOT:
            charts(slide)
        else:
            sheet(slide)
        slide.finish(coll,edge)
