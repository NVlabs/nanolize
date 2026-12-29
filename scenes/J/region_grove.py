"""Fort-Lamy, 17:16. Low thorn country across the end of the pan.

The composition of the stands is in apron space. 'p' is projected u on the
aircraft plane. The outer stands wrap round either side of the 28 mm view.
Local tree meshes contain all of the foliage and wood including the tips.
Geometry Nodes bend this geometry, using scene seconds in either shot.

Edit MIDDLE and BEHIND for the long lens. Edit WINGS for the low camera.
TURN, SPREAD, RETAIN and SHELTER use the number at the end of the
tree name. Shelter meshes take their names and placement from that tree.
YOUNG and BACK_CHOICE use indices in BEHIND alone.
Each MIDDLE item is (projected u, actual v, FORMS index, height). WINGS
uses actual (u, v), followed by the two counts. The three ZONES are
(projected u, half width) pairs for the hotter patches. LAST_SHOOTS limits
the costly fine details to the exposed edges of the long lens trees.
"""
from math import sin, cos, sqrt, pi, tau
from random import Random
from collections import namedtuple
import numpy as np
from mathutils import Vector
import bpy
import base
import shared

SEED = 19730630
LAYOUT_SEED = 51716
N_MAIN, N_BACK, N_STOOL = 94, 38, 14
SMALL_FORMS = 14
BACK_FORMS = (7, 6, 3, 5, 9, 2, 13, 8)
STOOL_FORMS = (3, 7, 2, 13, 9, 4)
# Detail levels 0 (telephoto), 1 (set back), 2 (28 mm only), 3 (coppice).
SPRAY_COUNT = (25, 17, 8)
SPRAY_RADIUS = (.488, .60, .87)
LAST_SHOOTS = (36, 8)
FINE_SEED, TIPS_SEED, ROOT_SEED, SUCKER_SEED = 417, 311, 787, 1245
# Number of small patches of regrowth under each of the mature profiles.
SUCKERS = (1,7,4,0,2,5,6,0,3,4,5,1,0,1,2)
TURN_SEED = LAYOUT_SEED + 10
ROOT_BURY = .053
# Allow room for the heat and wind above the tallest shoots.
STATIC_TOP = min(8.87, base.TREE_H[1])
SIGHT = tuple((a+b)*.5 for a,b in zip(base.LOC2,base.END2))
PREFIX = 'GROVE_'

# Spread to big forks, broad crown slope, height of lowest fork,
# heaviest side, scaffold count, interstices, damage.
Form = namedtuple('Form','name span slope fork bias arms air damage')
FORMS = (
    Form('Fan',      4.5,.18,2.7, .48,7,.11,''),
    Form('Lopped',   3.6,.60,2.3,-1.06,6,.20,'snag'),
    Form('Sisters',  4.3,.54,1.8,-.37,7,.08,'double'),
    Form('Mop',      3.2,.97,1.4, .25,7,.04,''),
    Form('Crook',    3.7,.43,2.1,1.24,6,.16,'pale'),
    Form('Bare',     3.8,.32,2.8,-.91,7,.22,'dry'),
    Form('Table',    5.0,.10,2.8,-.31,7,.14,''),
    Form('Old',      4.1,.75,1.5, .52,8,.06,'double'),
    Form('Torn',     3.0,.85,2.4, .71,6,.13,'snag'),
    Form('Knee',     3.6,.42,1.8,-1.38,6,.06,''),
    Form('Plume',    2.8,.89,2.8,-.44,6,.18,'pale'),
    Form('Broad',    4.7,.31,2.0, .71,8,.05,''),
    Form('Brush',    4.2,.36,2.7,1.22,6,.18,'dry'),
    Form('Apron',    3.5,.92,1.3,-.22,8,.02,''),
    Form('Leeward',  4.6,.31,2.3,-1.41,7,.17,'snag'),
)
# p, depth, form, height. Neighbours sometimes share the same patch of soil.
# Leave a window towards 293 degrees, a notch above the ports, sky at the fin.
MIDDLE = (
    (-14.3,718,11,7.1), (-12.44,707,3,8.41), (-11.32,668,6,6.54),
    (-10.32,733,1,6.06), (-7.93,718,4,6.54),
    (5.76,755,10,6.1), (8.13,729,7,8.4), (9.22,741,0,7.2),
    (12.41,769,5,6.04), (13.13,794,3,6.5),
    (17.27,693,12,6.69),
    (20.46,694,8,6.06), (22.13,698,13,7.8), (23.37,644,4,8.61),
    (24.71,649,2,8.45), (25.42,679,11,6.71), (27.84,694,6,6.13),
    (29.45,743,12,7.15), (30.57,716,1,6.02),
    (40.56,756,14,6.02), (42.06,720,9,7.54), (42.19,752,3,6.2), (43.04,819,13,6.08),
    (59.79,777,10,6.11), (61.43,770,0,7.63), (62.22,676,7,8.72),
    (63.03,683,1,7.87), (64.84,693,2,8.25),
)
BEHIND = (-13.91,-11.24,-9.33,-6.34, 5.53,7.22,10.21,11.58,14.76,
          19.58,22.68,24.72,26.61,30.25, 39.19,43.22, 58.61,63.7)
# Lower groups distantly visible in the notches between the tall trees.
YOUNG = {1:3.69,2:3.96,3:2.51,4:3.17,6:4.35,7:3.72,8:3.49,
         9:4.21,11:3.68,12:3.07,13:3.91,14:3.39,15:2.8,16:3.11}
BACK_CHOICE = {9:2,10:1}
# Out in the wider 28 mm cone: u at centre, v, number, number set back
WINGS = ((-207,877,4,0),(-157,682,1,0),(-132,715,4,2),(-91,755,3,1),
         (264,740,5,2),(272,638,1,0),(360,765,7,3),(398,751,3,0),
         (445,776,1,0),(474,720,6,3),(570,761,4,1),(537,646,4,2),
         (681,793,1,0),(710,731,6,3),(803,741,2,0),(766,671,2,0),
         (899,747,5,2),(980,759,5,1),(1042,789,2,0))
STOOLS = ((-11.19,696),(-7.08,706),(5.06,803),(8.81,710),(14.92,812),
          (21.68,685),(27.03,642),(31.16,826),(39.68,801),(41.52,712),
          (58.47,802),(61.09,691),(99.,776),(151.,808))
ZONES = ((-10.5,4.8),(9.6,5.3),(27.9,5.5))
# Keep the bare fork of the isolated tree against sky and separate the
# neighbouring boles at the right of the central stand. Angles in radians.
TURN = {1:.165, 2:2.27, 3:-2.12, 4:1.46, 10:3.42, 13:-.67, 15:-.08,
        16:2.54, 17:1.15, 19:1.12, 20:-2.81, 21:-.12, 22:1.35, 23:-2.13,
        24:1.96, 25:-1.87, 30:3.1, 31:2.42, 37:2.70, 132:-.67, 133:2.6,
        135:.15, 140:-2.41, 141:.19, 142:-1.24, 143:2.82}
SPREAD = {1:1.09, 2:1.09, 3:.93, 4:1.15, 5:.88, 9:.88, 10:.84, 14:1.14,
          15:1.11, 16:1.18, 19:.81, 20:.94, 21:1.06, 22:.94, 24:.96, 25:1.15,
          29:1.18, 30:1.66, 31:1.30, 32:1.19, 36:1.34, 37:1.13, 40:1.57,
          41:1.22, 42:1.17, 44:1.31, 133:1.21, 135:1.08, 136:1.46,
          138:1.56, 140:1.40, 141:1.5, 142:1.43, 143:1.64}
# The bole and the underside of a thorn read quite differently through
# the dust. Colour here is the *family* of the whole crown, in linear RGB.
# Within that family, patches on different limbs are independently in leaf,
# in new growth and in dry-down. Linked mesh copies retain their own tint.
CROWN_TINT = (
    (.83,1.01,1.15), (1.22,1.04,.74), (.71,.82,.91), (1.36,1.19,.88),
    (1.36,1.05,.69), (1.49,1.13,.67), (.68,.87,.90), (1.26,1.03,.66),
    (.96,.77,.62), (.74,.98,1.16), (1.37,.97,.57),
    (.87,.91,1.07), (.64,.88,.92), (1.72,1.29,.54), (.66,.97,1.16),
    (1.24,1.17,.92), (.71,.83,.67), (1.27,1.12,.86), (.94,1.03,1.23),
    (1.24,1.06,.66), (.87,1.18,1.27), (1.38,1.17,.71), (1.01,1.12,1.19),
    (1.37,1.21,.87), (.98,1.07,1.23), (1.27,1.35,1.19), (1.22,1.05,.73),
    (1.07,1.13,1.21))
# Direction of dry quarter, compactness of live growth, drop at skirt
# and dip across the crown. Order follows FORMS.
HABIT = (
    ( 1.4, .68, .14,-.32), ( 2.6, .41, .46, .71), (-.66,.81, .87,-.53),
    (-2.6, .94,1.51, .21), ( .62, .64, .35, .75), ( 1.7,.47, .23,-.34),
    ( 2.5, .80, .07,-.14), (-.93, .82,1.18, .59), ( 2.1,.37, .69,-.79),
    ( 1.1, .71, .63, .86), (-1.1, .74,1.17,-.45), ( 3.1,.91, .84, .26),
    ( .35, .30, .32, .26), (-2.1, .94,1.37,-.75), ( 2.8,.53, .51, .84))
# Fraction of surviving leaflets. The same mesh can look quite sparse
# at an exposed edge and much darker in the shelter of the inner stand.
RETAIN = {1:.73, 2:.75, 4:.76, 5:.87, 6:.78, 7:.79, 9:.94, 11:.85, 12:.803,
          13:.67, 14:.91, 15:.68, 16:.889, 17:.87, 19:.83, 20:.71, 21:.65, 22:.72,
          23:.62, 24:.40, 25:.343, 26:.44, 27:.61, 135:.792, 137:.826, 141:.832,
          142:.77, 143:.72}
# Flatten two stools at the edges of openings, retaining the original spread.
BROWSED_HEIGHT = {133:1.42, 143:1.83}

# Dry stalks between roots, clumped at different depths in the stand.
# Anchored to a particular tree, in metres along the apron from the foot.
# Values give the two ends, peak height and number of tussocks.
COVER_SEED = 79012
SHELTER = {
    1:(-3.1, 5.3,.51,39), 3:(-3.7, .42,.37,17), 4:(-1.96,1.1,.43,10),
    5:(-.81, 5.7,.48,22), 6:(-5.7, 8.7,.85,55), 9:(-3.6,.1,.36,14),
    10:(-.65,3.42,.26,8), 11:(-3.,.52,.26,11), 12:(-2.9,4.7,.76,38),
    13:(-2.86,1.45,.36,18), 14:(-1.85,10.7,.79,53), 16:(-4.7,.51,.59,34),
    17:(-.41,3.98,.38,11), 19:(-5.8,1.5,.38,23),
    21:(-9.2,2.6,.79,46), 23:(-2.6,2.9,.39,17), 25:(-.21,5.9,.78,21),
    32:(-1.1,5.5,.57,21), 36:(-6.2,2.7,.49,35), 37:(-5.3,.1,.64,23),
    41:(-.4,4.5,.31,17), 138:(-6.7,1.5,.42,21)
}
UP = Vector((0.,0.,1.))


def materials():
    """Dull bark and sprays of compound leaves. The spaces between
    individual leaflets come to less than one pixel at 1 km.
    """
    def make(label,code,rough,gaps=0.):
        mat=bpy.data.materials.new(PREFIX+label)
        mat.use_nodes=True
        mat.diffuse_color=shared._linear('#'+code)
        tree=mat.node_tree
        link=tree.links.new
        bs=tree.nodes.get('Principled BSDF')
        bs.inputs['Roughness'].default_value=rough
        bs.inputs['Base Color'].default_value=mat.diffuse_color
        bs.inputs['Specular IOR Level'].default_value=.38 if gaps else .27
        bs.inputs['Sheen Weight'].default_value=.106 if gaps else .33
        bs.inputs['Sheen Roughness'].default_value=.81
        info=tree.nodes.new('ShaderNodeObjectInfo')
        info.location=(-800,120)
        tint=tree.nodes.new('ShaderNodeMixRGB')
        tint.location=(-530,160)
        link(info.outputs['Random'],tint.inputs[0])
        tint.inputs[1].default_value=tuple(c*.92 for c in mat.diffuse_color[:3])+(1.,)
        tint.inputs[2].default_value=tuple(c*1.31 for c in mat.diffuse_color[:3])+(1.,)
        # A little more exposed wood on the outer, dustier stands.
        paint=tree.nodes.new('ShaderNodeMixRGB')
        paint.location=(-310,170)
        paint.blend_type='MULTIPLY'
        paint.inputs[0].default_value=1.
        link(tint.outputs[0],paint.inputs[1])
        if gaps:
            link(info.outputs['Color'],paint.inputs[2])
        else:
            # Dry-season dieback also exposes pale wood.
            bark=tree.nodes.new('ShaderNodeMath')
            bark.location=(-550,-55)
            bark.operation='MULTIPLY_ADD'
            link(info.outputs['Alpha'],bark.inputs[0])
            bark.inputs[1].default_value=-.86
            bark.inputs[2].default_value=1.62
            link(bark.outputs[0],paint.inputs[2])
        albedo=tree.nodes.new('ShaderNodeVectorMath')
        albedo.location=(-125,260)
        albedo.operation='MINIMUM'
        albedo.inputs[1].default_value=(.83,)*3
        link(paint.outputs[0],albedo.inputs[0])
        link(albedo.outputs[0],bs.inputs['Base Color'])
        if gaps:
            trans=tree.nodes.new('ShaderNodeBsdfTranslucent')
            trans.location=(-35,-390)
            link(albedo.outputs[0],trans.inputs[0])
            mix=tree.nodes.new('ShaderNodeMixShader')
            mix.location=(300,270)
            mix.inputs[0].default_value=.39
            link(bs.outputs[0],mix.inputs[1])
            link(trans.outputs[0],mix.inputs[2])
            # Even the thickest spray lets a fraction of the sky through.
            # Thinner fern-like new tips have the most open area.
            holes=tree.nodes.new('ShaderNodeBsdfTransparent')
            holes.location=(310,40)
            filt=tree.nodes.new('ShaderNodeMixShader')
            filt.location=(530,270)
            open_area=tree.nodes.new('ShaderNodeMath')
            open_area.operation='MULTIPLY_ADD'
            open_area.location=(70,520)
            open_area.inputs[0].default_value=gaps-1.
            open_area.inputs[2].default_value=1.
            link(info.outputs['Alpha'],open_area.inputs[1])
            link(open_area.outputs[0],filt.inputs[0])
            link(mix.outputs[0],filt.inputs[1])
            link(holes.outputs[0],filt.inputs[2])
            out=tree.nodes.get('Material Output')
            out.location=(760,270)
            link(filt.outputs[0],out.inputs[0])
        return mat
    return (make('Bark','AF9B84',.87), make('OldWood','DAC19A',.89),
            make('Shade','3F6448',.87,.066),make('Olive','7D9D51',.8,.164),
            make('SunLeaves','CCD793',.72,.294),make('DryTips','DCAA68',.88,.344))


class Plant:
    def __init__(self):
        self.v=[]
        self.detail=True
        self.far=False
        self.f=[]
        self.mat=[]
        self.flex=[]
        self.twiglets=[]
        self.support=set()
        self.habit=None

    def limb(self,pts,rs,color=0,n=5,bend=None):
        """Kinked taper with continuous rings and a short stop at a broken tip."""
        # Crooked wood. Add one bend where even the small fork is
        # several pixels across. A low limb rarely runs true to its crotch.
        if self.detail and rs[0]>.029 and bend is None:
            pp,rr=[pts[0]],[rs[0]]
            for a,b,r,t in zip(pts,pts[1:],rs,rs[1:]):
                size=(b-a).length
                if size>.59:
                    p=a.lerp(b,.47)
                    m=.094*min(1.,size)
                    if self.habit and .06<r<.19:
                        m*=1.28+.56*sin(8*p.x+4*p.y)
                    mid=p+Vector((sin(13*p.z+7*p.y),cos(9*p.x-6*p.z),sin(21*p.x)))*m
                    pp.append(mid)
                    rr.append((r+t)*.52)
                pp.append(b)
                rr.append(t)
            pts,rs=pp,rr
        if self.detail and (self.habit or self.far) and rs[0]<=.026:
            # At 13 pixels/m, even the base of a new twig is under
            # one pixel wide. Keep the taper and its bend weights.
            axis=(pts[-1]-pts[0]).normalized()
            side=axis.orthogonal().normalized()
            for vector in (side,axis.cross(side)):
                i=len(self.v)
                weight=bend if bend else (0.,)*len(pts)
                self.v.extend(tuple(p+vector*r) for p,r in zip(pts,rs))
                self.v.extend(tuple(p-vector*r) for p,r in zip(pts[::-1],rs[::-1]))
                self.flex.extend(weight)
                self.flex.extend(weight[::-1])
                self.f.append(tuple(range(i,i+2*len(pts))))
                self.mat.append(color)
            return
        if not self.detail and rs[0]<=.053:
            # In the 28 mm margins these twigs are a fraction of a pixel.
            # Two crossing tapers hold their silhouette at any bearing.
            axis=(pts[-1]-pts[0]).normalized()
            side=axis.orthogonal().normalized()
            for vector in (side,axis.cross(side)):
                n=len(self.v)
                strip=[p+vector*r*.87 for p,r in zip(pts[:-1],rs)]
                strip.append(pts[-1])
                strip.extend(p-vector*r*.87 for p,r in zip(pts[-2::-1],rs[-2::-1]))
                self.v.extend(map(tuple,strip))
                self.flex.extend([0.]*len(strip))
                self.f.append(tuple(range(n,n+len(strip))))
                self.mat.append(color)
            return
        if (self.far and rs[0]<.095) or (self.habit and rs[0]<=.054):
            n=3
        elif not self.detail:
            n=min(4,n)
        old=None
        for i,(p,r) in enumerate(zip(pts,rs)):
            axis=(pts[min(len(pts)-1,i+1)]-pts[max(0,i-1)]).normalized()
            x=axis.orthogonal().normalized() if old is None else (x-axis*x.dot(axis)).normalized()
            y=axis.cross(x)
            start=len(self.v)
            for k in range(n):
                a=tau*k/n
                rw=r*(1.+.113*sin(2.*a+i*1.73))
                self.v.append(tuple(p+(x*cos(a)+y*sin(a))*rw))
                self.flex.append(bend[i] if bend else 0.)
            if old is not None:
                for j in range(n):
                    k=(j+1)%n
                    self.f.append((old+j,old+k,start+k,start+j))
                    self.mat.append(color)
            old=start
        if rs[-1]>.027:
            self.f.append(tuple(range(old,old+n)))
            self.mat.append(color)
        return pts

    def skirt(self,form):
        """Some thorn crowns have heavy skirts reaching the lower forks.
        Others carry their foliage in a shallow, wind-clipped layer. Deform
        leaf, wood and tips together without shifting the planted height."""
        az,_,drop,tilt=self.habit
        p=np.array(self.v)
        x,y,z=p.T
        above=np.clip((z-1.32)/3.47,0,1)
        above*=above*(3.-2.*above)
        side=(x-form.bias)*cos(az)+y*sin(az)
        radius=np.sqrt((x-form.bias)**2+y*y)
        edge=np.clip((radius-.57)/form.span,0,1.17)
        z+=above*(tilt*side/form.span-drop*edge**1.6+
                  .22*np.sin(1.65*x+az)*np.cos(y*1.42-z*.53))
        if not self.far:
            # The lee bough of the twin leader bends under its own
            # weight, while the exposed fork of the neighbour reaches
            # out through a dry, clipped skirt. Keep the original tops.
            high=np.clip((z-3.5)/2.55,0,1)
            high*=high*(3.-2.*high)
            if form.name=='Sisters':
                z-=high*(.83*np.exp(-.72*(x-.57)**2)
                         +.53*np.clip(.5+x*.37,0,1))
                x+=high*.26*np.sin(y*1.55+.3)
            elif form.name=='Crook':
                z-=high*(.85*np.clip((x-1.4)*.53,0,1)
                         +.37*np.sin(1.6*y+.45*x))
            elif form.name=='Brush':
                # One-sided survivor. Two distinct sprays, the lower
                # one partly pulled down, split by a weathered spur.
                z+=high*(.36*np.tanh(-x-1.38)-.55*np.tanh(y*1.34))
                x+=high*(.34*np.tanh(x+.54)+.19*np.cos(1.8*y))
        self.v=p.tolist()

    def mesh(self,label,mats):
        me=bpy.data.meshes.new(PREFIX+label)
        self.v=[(x,y,max(-.123,z)) for x,y,z in self.v]
        me.from_pydata(self.v,[],self.f)
        for mat in mats:
            me.materials.append(mat)
        me.polygons.foreach_set('material_index',self.mat)
        weights=me.attributes.new(PREFIX+'tender','FLOAT','POINT')
        # A few long outer shoots drape down to the soil. Hold their
        # contact still and let the breeze take up gradually above it.
        for i,(x,y,z) in enumerate(self.v):
            if z<.65:
                self.flex[i]*=max(0.,(z-.23)/.42)
        weights.data.foreach_set('value',self.flex)
        me.update()
        return me,max(z for x,y,z in self.v)


def sprays(plant,R,p,radius,depth,count,leaf,pale,spring,base_flex=0.,scorch=0.):
    """A three-dimensional tuft. Leaflets fan out and sag from one twig."""
    U=R.uniform
    for j in range(count):
        a=U(0,tau)
        t=R.random()**.55
        c,s=cos(a),sin(a)
        length=radius*U(.62,1.32)*(1.-t*.2)
        # Narrower, more opaque midribs. Preserve open area in the
        # silhouette between groups of leaves in place of uniform gauze.
        width=length*U(.154,.323)
        pitch=U(-1,1.43)-.47*t
        roll=U(-1.4,1.4)
        x=p.x+c*t*radius*.67
        y=p.y+s*t*radius*.67
        z=p.z+depth*(U(-.48,.67)-.27*t*t)
        dx,dy,dz=cos(pitch)*c*length,cos(pitch)*s*length,sin(pitch)*length
        wx,wy,wz=-s*width*cos(roll),c*width*cos(roll),width*sin(roll)
        start=len(plant.v)
        # Forked end of a compound spray and a little ragged notch
        # towards its inner fork. Larger lobes divide in two at the tip.
        profile=((0.,0.),(.3,.73),(.88,1.),(.61,.14),(1.,-.37),(.43,-.91))
        if t<.42:
            profile=((0.,0.),(.4,.85),(.78,.59),(1.,.08),(.63,-.94),(.29,-.52))
        for f,b in profile:
            w=b*U(.72,1.18)
            plant.v.append((x+f*dx+w*wx,y+f*dy+w*wy,z+f*dz+w*wz-.16*length*f*f))
            plant.flex.append(spring*(base_flex+(1.-base_flex)*(.82*t+.36*f)))
        plant.f.append((start,start+1,start+2,start+3,start+4,start+5))
        tone=5 if R.random()<pale else min(4,max(2,leaf+R.choice((-1,0,0,0,1))))
        plant.mat.append(5 if scorch and plant.age.random()<scorch else tone)


def root_collar(plant,seed,quality):
    """Chopped stumps, runners and a little straw where the roots protect it."""
    R=Random(seed)
    U=R.uniform
    for j in range(R.randint(3,6)):
        a=U(0,tau)
        start=Vector((0.,0.,U(.14,.47)))
        end=Vector((cos(a),sin(a),0.))*U(.29,.87)
        plant.limb((start,end*.45+UP*.1,end-UP*.08),(.108,.081,.025),n=4)
    back=quality==2
    heading=U(-pi,pi)
    spread=U(.32,1.96)
    if R.random()<.36:
        # A dry limb touching the ground in two places, visible through a gap.
        start=Vector((U(-.6,.7),U(-.33,.36),.0))
        v=Vector((cos(heading),sin(heading),0.))
        fork=start+v*U(.4,1.03)+UP*U(.05,.26)
        end=fork+v*U(.69,1.9)
        end.z=-.02
        plant.limb((start,fork,end),(.083,.051,.027),1,4)
        plant.limb((fork,end+Vector((.19,-.54,.34))),(.03,.007),1,3)
    if R.random()<.19: return
    for i in range(R.randint(1,3 if back else 8)):
        a=heading+U(-1.18,1.18)
        d=spread*(R.random()**1.9+.12)
        anchor=Vector((cos(a)*d,sin(a)*d,-.106))
        h=U(.2,.66)*sqrt(spread)
        for j in range(R.randint(10,23)):
            theta=U(0,tau)
            aim=Vector((cos(theta),sin(theta),0.))
            wd=Vector((-aim.y,aim.x,0.))*U(.018,.066)
            t=U(.0,.84)
            stalk=anchor+aim*t*.19
            bent=stalk+aim*t*.14+UP*h*.56
            tip=bent+aim*t*.48+UP*h*U(.01,.83)
            n=len(plant.v)
            plant.v.extend([tuple(q) for q in (stalk-wd,stalk+wd,bent+wd*.79,tip,bent-wd*.55)])
            plant.flex.extend((0.,)*5)
            plant.f.append((n,n+1,n+2,n+3,n+4))
            plant.mat.append(R.choice((2,3,4,5,5)))
        if not back and R.random()<.4 and h>.34:
            top=anchor+Vector((U(-.46,.37),U(-.25,.26),h*1.14))
            plant.limb((anchor,top),(.025,.01),0,3)
            sprays(plant,R,top,.33,.32,22,R.choice((2,3,4)),.12,0.)


def suckers(plant,seed,count,stool=False):
    """A few lateral roots sending up shoots in the shelter of a thorn.
    Most growth is tucked against the tree with stragglers further out.
    """
    R=Random(seed+SUCKER_SEED)
    U=R.uniform
    bearing=U(-pi,pi)
    reach=U(1.42,2.18) if stool else U(1.6,3.8)
    for j in range(count):
        a=bearing+U(-1.2,1.2)+(pi if j%4==1 else 0.)
        radius=reach*(.07+.95*R.random()**1.6)
        foot=Vector((radius*cos(a),radius*sin(a),-.105))
        h=(U(.32,.79) if stool else U(.35,1.68))*(1.17-.38*radius/reach)
        drift=Vector((cos(a)*h*.32,sin(a)*h*.32,0.))
        for k in range(R.randint(3,7)):
            theta=U(0,tau)
            side=Vector((cos(theta),sin(theta),0.))
            arm=side*U(.21,.79)
            tip=foot+drift+arm+UP*(h*U(.44,1.21)+.12)
            knee=foot.lerp(tip,.51)+UP*U(-.14,.12)+side*U(.03,.29)
            plant.limb((foot,knee,tip),(.035,.023,.008),1,3)
            if R.random()<.14:
                plant.limb((knee,tip+Vector((U(-.25,.26),U(-.32,.25),U(.09,.31)))),(.016,.005),1,3)
                continue
            r=U(.27,.57)*min(1.,h+.32)
            sprays(plant,R,tip,r,r*.92,R.randint(8,18),R.choice((2,3,3,4)),.16,0.)


def last_flush(plant,seed,quality):
    """The last year's growth, confined to the sides with open sky.

    Find the shoots visible to the top or a side of the crown. Use a
    finer scale there, splitting up the few broader terminal fans.
    """
    R=Random(seed)
    U=R.uniform
    buds={}
    for origin,p,flex,dry in plant.twiglets:
        for field in ((0,1,2),(0,2,1),(1,2,0)):
            i,j,k=field
            cell=(int(p[i]*.87),int(p[j]*.87),k)
            value=p.z if k==2 else abs(p[k])
            if cell not in buds or value>buds[cell][0]:
                buds[cell]=(value,(origin,p,flex,dry))
    shoots=list({tuple(b[1][1]): b[1] for b in buds.values()}.values())
    R.shuffle(shoots)
    limit=LAST_SHOOTS[quality]
    for start,p,flex,dry in shoots[:limit]:
        a=(p-start).normalized()
        a.z+=U(.19,1.15) if p.z>5.1 else U(-.73,.32)
        a.normalize()
        across=Vector((a.y,-a.x,U(-.4,.43))).normalized()
        strength=flex if flex else (U(.39,.8) if R.random()<.42 else 0.)
        q=p+a*U(.32,.54)
        r=q+a*U(.15,.39)+across*U(-.16,.17)
        if tuple(p) not in plant.support:
            plant.limb((start,p),(.024,.014),int(dry),3)
            plant.support.add(tuple(p))
        plant.limb((p,q,r),(.024,.017,.010),int(dry),3,(0.,.28*strength,.60*strength))
        if dry and R.random()<.42: continue
        for side in (-1,1):
            tip=r+across*side*U(.11,.31)+Vector((0.,0.,U(-.095,.14)))
            plant.limb((r,tip),(.015,.008),int(dry),3,(.60*strength,.84*strength))
            for centre,weight in ((r,.60),(tip,.84)):
                sprays(plant,R,centre,U(.13,.194),U(.09,.21),R.randint(3,6),4 if dry or strength else 3,
                       .27 if dry else .09,strength,weight)


def loose_tips(plant,seed,form):
    """Loose terminal sprays on one or two of the open limbs.
    Find the outer supports on the existing crown, including one on
    the high side. Keep the heavier wood stationary under the breeze.
    """
    R=Random(seed+351)
    U=R.uniform
    if form in (1,3,11,14): return
    shoots=[item for item in plant.twiglets if item[1].z>4.2]
    phase=U(-pi,pi)
    for j in range(2 if form in (2,4,6,7,12) else 1):
        az=phase+j*2.73
        d=Vector((cos(az),sin(az),0.))
        slope=U(.87,1.65) if not j else U(.19,.72)
        if not shoots: break
        start,p,_,dry=max(shoots,key=lambda sample:sample[1].dot(d)+slope*sample[1].z)
        shoots=[s for s in shoots if (s[1]-p).length>1.3]
        if tuple(p) not in plant.support:
            plant.limb((start,p),(.024,.014),int(dry),3)
            plant.support.add(tuple(p))
        cross=Vector((-d.y,d.x,0.))
        q=p+d*U(.38,.71)+UP*U(-.13,.46)
        r=q+d*U(.26,.54)+cross*U(-.24,.22)+UP*U(-.54,.32)
        plant.limb((p,q,r),(.025,.017,.009),int(dry),3,(0.,.38,.79))
        # Sparse paired fans and a denser, pendant tuft.
        for direction in (-1.,1.):
            t=r+cross*(direction*U(.16,.39))+UP*U(-.39,.18)
            plant.limb((r,t),(.013,.006),int(dry),3,(.79,.96))
            sprays(plant,R,t,.23,.27,9,4,.29,.99,.92)
        sprays(plant,R,r,.36,.33,14,3,.11,.98,.77)


def tips(plant,seed,quality):
    """Fine outermost branchlets with a few small, backlit pairs of leaflets."""
    R=Random(seed)
    U=R.uniform
    for root,p,flex,dry in plant.twiglets:
        aim=(p-root).normalized()
        if R.random()<(.68 if quality else .37): continue
        plant.limb((root,p),(.025,.012),int(dry),3)
        plant.support.add(tuple(p))
        if R.random()<(.82 if quality else .71): continue
        # Farther leaves tend to hang a little lower. Some high shoots are
        # entirely bare, especially after dieback near an old break.
        origin=p+aim*.15
        axis=Vector((aim.x,aim.y,U(-.74,1.13))).normalized()
        stem=origin+axis*U(.21,.55)
        end=stem+Vector((axis.x*.18,axis.y*.21,U(-.25,.19)))
        plant.limb((p,stem,end),(.017,.009,.002),int(dry),3)
        if dry or R.random()<.12: continue
        tangent=Vector((-axis.y,axis.x,0)).normalized()
        for j in range(R.randint(2,5)):
            branch=stem.lerp(end,U(.06,1.04))
            for side in (-1.,1.):
                centre=branch+tangent*side*U(.025,.12)+axis*U(.015,.12)
                sprays(plant,R,centre,.122,.065,1,4 if flex else 3,.15,flex)


def fans(plant,R,centre,form,quality,loss=0.):
    U=R.uniform
    scale=U(.82,1.22)
    n=R.randint(8,12) if quality==0 else R.randint(5,8) if quality==1 else R.randint(4,6)
    count=SPRAY_COUNT[quality]
    radius=SPRAY_RADIUS[quality]*scale
    wash=form.damage in ('dry','pale')
    # Keep independent streams for structure and foliage so shedding
    # leaves on one limb never moves the next limb.
    if plant.habit:
        az,full,_,_=plant.habit
        age=plant.age
        side=((centre.x-form.bias)*cos(az)+centre.y*sin(az))/form.span
        dry=side+age.uniform(-.64,.57)>(.53 if wash else .96)
        bare=age.random()>(.86 if wash else .97)
        flush=age.random()<full-.21*dry
        heavy=age.uniform(.95,1.24) if flush else age.uniform(.42,.79)
        offset=age.uniform(-.51,.39)
        # Each bough has two or three distinct leaf clusters. Leave
        # daylight between them and hold together at the ends of twigs.
        joints=[Vector((age.uniform(-.69,.69),age.uniform(-.69,.69),age.uniform(-.48,.43)+offset))
                for _ in range(age.choice((2,2,3,4)))]
    for j in range(n):
        a=U(0,tau)
        rr=U(.16,1.1)*scale
        b=centre+Vector((rr*cos(a),rr*sin(a), U(-.4,.55)*scale-.31*rr*form.slope))
        exposed=b.z>5.9 and R.random()<.38
        r=U(.64,1.23)*radius
        leaf=4 if wash or (exposed and R.random()<.46) else R.choice((2,3,3,3))
        pale=.34 if wash and exposed else (.13 if wash else .018)
        depth=r*U(.75,1.42)
        strength=U(.55,1.) if exposed else 0.
        scorch=0.
        if plant.habit:
            b=centre+(b-centre)*.66+age.choice(joints)*.65
            size=heavy*age.uniform(.72,1.23)
            if loss:
                # Bleached shoots on just part of an overloaded bough.
                # Leave the wood in place and the fine new tips intact.
                size*=1.-loss*(.57+.43*sin(b.x*2.9+b.y+1.41*b.z))
            if bare: size*=.38
            r*=size
            depth*=size
            if dry:
                leaf=4
                scorch=.61 if wash else .43
            elif flush:
                leaf=2 if age.random()<.68 else 3
                if exposed and age.random()<.47: leaf=4
            elif not wash:
                leaf=age.choice((2,3,4,4))
        spring=strength
        if plant.habit and not spring and b.z>4.19 and (leaf==4 or scorch):
            if plant.wind.random()<.46:
                spring=plant.wind.uniform(.64,1.)
        sprays(plant,R,b,r,depth,count,leaf,pale,spring,scorch=scorch)
        if rr>.63 and plant.detail:
            plant.twiglets.append((centre,b,strength,form.damage=='dry'))


def fingers(plant,R,a,b,dry=False):
    """Dead exposed twigs at the end of a failed shoot."""
    U=R.uniform
    swing=(b-a)
    for k in range(R.randint(2,5)):
        p=a.lerp(b,U(.31,.88))
        q=p+swing*U(.33,.84)+Vector((U(-.37,.37),U(-.36,.36),U(.07,.54)))
        tip=q+Vector((U(-.25,.28),U(-.33,.23),U(.1,.51)))
        if plant.habit:
            q+=Vector((plant.wood.uniform(-.21,.23),plant.wood.uniform(-.19,.26),0.))
            tip+=Vector((plant.wood.uniform(-.22,.29),0.,plant.wood.uniform(-.19,.34)))
        plant.limb((p,q,tip),(.037,.023,.006),int(dry),3)
        plant.limb((q,q+Vector((U(-.36,.39),U(-.2,.2),U(.08,.48)))),(.018,.004),int(dry),3)


def along(stem,t):
    """Attachments follow the actual kinks between the two knots."""
    f=t*(len(stem)-1)
    k=min(int(f),len(stem)-2)
    return stem[k].lerp(stem[k+1],f-k)


def dieback(plant,p,a,size):
    """The last fork of a damaged limb. A pale splinter and one side
    left hanging just below the break, away from its neighbours."""
    W=plant.wood.uniform
    d=Vector((cos(a),sin(a),0.))*size
    cross=Vector((-d.y,d.x,0.))
    h=UP*size
    q=p+d*W(.16,.53)+h*W(-.11,.58)
    r=q+d*W(.23,.86)+h*W(-.56,.12)+cross*W(-.32,.39)
    plant.limb((p,q,r),(.066,.044,.025),1,4)
    if W(0,1)>.39:
        end=r+d*W(.17,.6)-h*W(.05,.44)
        plant.limb((r,end),(.028,.007),1,3)
        plant.limb((q,q+cross*W(.13,.38)+h*W(.14,.51)),(.039,.012),1,3)


def bole(plant,R,F):
    """Main leader, secondary trunk of a coppiced tree, failed low limbs."""
    U=R.uniform
    h=F.fork*U(.84,1.2)
    knee=Vector((.36*F.bias+U(-.28,.3),U(-.30,.31),h*.43))
    fork=Vector((.77*F.bias,U(-.48,.48),h))
    shoulder=fork+Vector((U(-.57,.57),U(-.38,.38),U(.48,1.52)))
    foot=Vector((0.,0.,-.122))
    r=U(.123,.233)
    if plant.habit:
        W=plant.wood.uniform
        # Flared base, accumulated crook and weathered compression wood.
        # The older, wider crowns have a thicker stem on the loaded side.
        if F.name=='Old': r*=.98
        elif F.name in ('Brush','Table','Crook','Broad'): r*=1.31
        else: r*=W(.94,1.19)
        # Multiple leaders share the load. Keep a slimmer bole between
        # the flared root and the first fork in these large silhouettes.
        if F.name in ('Lopped','Sisters'): r*=.81
        knee+=Vector((W(-.22,.23),W(-.24,.32),W(-.1,.13)))
        if F.name in ('Brush','Table','Fan','Lopped','Mop'):
            fork+=Vector((W(-.41,.41),W(-.49,.53),-.26))
    basept=foot+Vector((knee.x*.27,knee.y*.27,.46))
    rib=knee.lerp(fork,.56)+Vector((U(-.18,.2),U(-.14,.14),U(-.1,.14)))
    lip=fork.lerp(shoulder,.49)+Vector((U(-.21,.16),U(-.15,.14),0))
    stem=plant.limb((foot,basept,knee,rib,fork,lip,shoulder),
                    (1.67*r,1.1*r,r,.84*r,1.04*r,.72*r,.49*r),n=7)
    if plant.habit:
        plant.leader=stem[stem.index(fork):]
        if F.name in ('Brush','Table','Bare','Lopped','Old','Leeward','Knee'):
            dieback(plant,rib,plant.habit[0],W(.62,1.35))
        if F.name in ('Old','Sisters','Broad','Mop','Brush','Crook'):
            # Split low or old coppice stem broken away after the next fork.
            d=Vector((cos(plant.habit[0]),sin(plant.habit[0]),0.))
            basept=foot+d*W(.23,.46)
            a=basept+d*W(.38,.74)+UP*W(.57,1.14)
            b=a+d*W(.12,.57)+UP*W(.68,1.29)
            c=b+Vector((W(-.37,.43),W(-.22,.35),W(.11,.59)))
            plant.limb((basept,a,b,c),(.17,.12,.07,.052),0,5)
            dieback(plant,b,plant.habit[0]+.81,W(.54,.96))
    if plant.detail:
        # A fork dying back lower down, with the scar where a branch broke.
        for i in range(R.randint(0,3)):
            p=R.choice((rib,lip,knee,fork))
            a=U(0,tau)
            q=p+Vector((cos(a),sin(a),U(.4,1.73)))*U(.19,.84)
            plant.limb((p,p.lerp(q,.48)+Vector((.03,-.05,.12)),q),(.091,.057,.029),1,4)
            if i==1: fingers(plant,R,p,q,True)
    if F.damage=='double':
        knee2=knee+Vector((U(.6,1.31),-.21,.15))
        elbow=knee2+Vector((.52,U(.16,.51),1.14))
        radii=(.174,.117,.084) if plant.habit else (.213,.143,.098)
        plant.limb((foot+Vector((.31,0,0)),knee2,elbow),radii,n=6)
        return fork,shoulder,elbow
    return fork,shoulder,None


def lateral(plant,R,start,a,length,F,quality):
    """Old, low spread that has grown away from the leader."""
    U=R.uniform
    d=Vector((cos(a),sin(a),0.))
    across=Vector((-sin(a),cos(a),0.))
    limb=start+d*(length*.46)+across*U(-.33,.33)+UP*U(-.17,.6)
    root=limb+d*(length*.39)+across*U(-.41,.45)+UP*U(-.46,1.15)
    root.z=max(root.z,1.25)
    pick=root+d*(length*.19)+UP*U(.26,.95)
    plant.limb((start,limb,root,pick),(.071,.047,.03,.012),n=4)
    for i in range(R.randint(1,3)):
        q=root+across*U(-.86,.74)+d*U(-.19,.63)+UP*U(-.45,.86)
        plant.limb((limb,q),(.033,.009),n=3)
        if quality<2 and R.random()<.29:
            fingers(plant,R,limb,q,True)
        else:
            fans(plant,R,q,F,2 if quality else 1)


def coppice(index,mats):
    """Cut back or browsed. Several stools in an uneven skirting thicket."""
    plant=Plant()
    R=Random(SEED+1013*index)
    U=R.uniform
    blunt=R.choice((.74,1.,1.32))
    weathered=R.choice((1,3,4,6,8,13)) in (1,4,8)
    for j in range(R.randint(3,7)):
        centre=Vector((0.,0.,-.079)) if j==0 else Vector((U(-2.1,2.1),U(-1.2,1.2),-.093))
        scale=1. if j==0 else U(.33,.93)
        if index in (4,13) and j:
            # Thorn stools below the densest leaves have dead quarters.
            # A few compact green thickets interrupt the pale grass.
            scale*=.88+.32*sin(4.2*j+index)
        for k in range(R.randint(3,6)):
            a=U(0,tau)
            p=centre+Vector((U(-.14,.14),U(-.14,.14),0.))
            length=U(.29,1.66)*scale
            tip=p+Vector((cos(a)*length,sin(a)*length,U(.59,1.91)*scale*blunt))
            knee=p.lerp(tip,.51)+Vector((U(-.21,.21),U(-.25,.25),U(-.07,.12)))
            browsed=index in (4,13) and sin(3.59*j+1.5*k+index)>.23
            if browsed:
                tip.z*=.54
                knee.z*=.73
            plant.limb((p,knee,tip),(.051*scale,.035*scale,.01),n=3)
            if R.random()<.15:
                fingers(plant,R,knee,tip,True)
                continue
            for l in range(R.randint(3,6)):
                tuft=tip+Vector((U(-.35,.35),U(-.4,.4),U(-.2,.16)))*scale
                r=U(.26,.55)*sqrt(scale)
                count=R.randint(12,24)
                tint=R.choice((2,3,3,4,4) if weathered else (2,3,3,3,4))
                # Drought takes whole shoots, leaving small dark hearts.
                healthy=sin(k*17.+j*2.17+index*.41)>.29
                if healthy:tint=2
                else:r*=.79
                if browsed:
                    r*=.63
                    tint=5
                elif index in (4,13):
                    r*=.85
                    tint=2
                sprays(plant,R,tuft,r,.3*scale,count,tint,.07,0)
    suckers(plant,SEED+1013*index,4,True)
    return plant.mesh('Regrowth_%02d'%index,mats)


# Local drought damage by crown profile and scaffold.
SHED = {(2,1):.86,(2,5):.57,(4,0):.61,(4,5):.44,(7,4):.46,
        (11,3):.48,(12,5):.59,(13,0):.42}
# A few scars have taken the weight off a bough. Others have to
# carry the last foliage low, between the larger forks. All dimensions
# in metres in local tree axes. Keys are (profile, branch).
KNOTS = {(4,1):(-.23,.04,-.16), (4,2):(-.54,-.28,.39),
         (4,4):(.16,-.12,.43), (4,5):(-.22,-.33,.19),
         (6,6):(.62,.17,.77), (2,5):(.36,.31,.22),
         (7,2):(.44,.56,1.33), (7,3):(-.46,-.63,.77),
         (7,4):(-.14,.46,.58), (7,7):(.07,.41,-.56)}
HANGING = {(0,1):.74,(1,4):.71,(2,3):1.10,(4,1):1.21,(5,5):.65,
           (6,5):.92,(7,3):.87,(9,1):.79,(10,3):.77,(11,6):1.07,
           (13,3):1.22,(14,2):.64,(7,7):.72,(4,5):.93}


def hanging(plant,R,p,d,side,drop):
    """Straggling downward shoot on an otherwise high fork."""
    U=R.uniform
    h=min(drop,p.z-.71)
    if h<.38:return
    base=p+d*U(.29,.63)+side*U(-.25,.29)+UP*U(-.22,.1)
    end=base+d*U(.21,.53)-UP*h
    knee=base.lerp(end,.42)+side*U(-.23,.18)
    plant.limb((p,base,knee,end),(.043,.037,.022,.011),0,4,(0.,.09,.26,.51))
    for j,point in enumerate((base,knee,knee,end)):
        reach=point+side*U(-.58,.55)+d*U(.09,.46)-UP*U(.09,.37)
        flex=(.09,.26,.26,.51)[j]
        plant.limb((point,reach),(.022,.009),0,3,(flex,flex+.19))
        size=U(.28,.5)*(1.-.11*j)
        sprays(plant,R,reach,size,size*.86,R.randint(13,21),
               R.choice((2,2,3,4)),.16,.74,flex)


def tree(index,form,quality,mats):
    seed=SEED+index*73+quality*117
    R=Random(seed)
    U=R.uniform
    F=FORMS[form]
    plant=Plant()
    plant.detail=quality<2
    plant.far=quality>0
    if quality==0:
        plant.habit=HABIT[form]
        plant.age=Random(seed+920)
        plant.wood=Random(seed+1816)
        plant.wind=Random(seed+8063)
    joint,shoulder,second=bole(plant,R,F)
    rot=U(0,tau)
    for k in range(F.arms):
        a=rot+2.4*k+U(-.27,.27)
        length=F.span*(U(.15,.44) if k==0 else U(.63,1.06))
        at=U(.04,.52) if k%2 else U(.53,1.0)
        start=along(plant.leader,at) if plant.habit else joint.lerp(shoulder,at)
        if second is not None and cos(a)>.12:
            start=second
        twig=Vector((F.bias+cos(a)*length,sin(a)*length*.81,
                     6.42-F.slope*length*U(.44,1.43)+U(-.55,.34)))
        elbow=start.lerp(twig,U(.29,.59))+Vector((U(-.45,.43),U(-.44,.44),U(-.69,.24)))
        mid=elbow.lerp(twig,.7)+Vector((U(-.34,.45),U(-.3,.32),U(-.51,.18)))
        snapped=k==1 and F.damage=='snag'
        dead=(F.damage=='dry' and k in (1,3,4))
        if snapped:
            twig=mid+Vector((U(-.33,.21),U(-.25,.32),U(.59,1.69)))
        girth=1.
        if plant.habit:
            W=plant.wood.uniform
            # Knees dip or twist before turning up towards the light.
            outward=Vector((cos(a),sin(a),0.))
            side=Vector((-sin(a),cos(a),0.))
            elbow+=side*W(-.63,.68)+UP*W(-.65,.4)
            if (form,k) in KNOTS:
                elbow+=Vector(KNOTS[form,k])
            elbow.z=max(.9,elbow.z)
            mid+=outward*W(-.37,.32)+UP*W(-.38,.29)
            if (form,k)==(7,2):
                # A high crook in the long weather-side arm, then a dip
                # to the weight of the last leaves. Free the low forks.
                mid+=side*.61+UP*.8
                twig+=UP*.36
            girth=W(.79,1.27)
            if k in (0,2) and F.damage in ('','double'):
                girth*=1.21
            if form==7:
                if k in (2,7): girth*=.59
                elif k in (3,5): girth*=.78
            if snapped:
                twig+=UP*.53+side*W(-.32,.45)
                dieback(plant,mid,a,W(.9,1.36))
            elif k==2 or W(0.,1.)<.24:
                dieback(plant,elbow,a+W(-1.7,1.7),W(.49,1.51))
        arm=plant.limb((start,elbow,mid,twig),
                       (.116*girth,.084*girth,.054*girth,.056 if snapped else .031),int(dead),5)
        if plant.habit:
            middle=arm[arm.index(elbow):arm.index(mid)+1]
            if (form,k)==(7,2):
                hanging(plant,Random(seed+608),elbow,outward,side,1.36)
            if (form,k) in HANGING:
                hanging(plant,Random(seed+73*k+59),mid,outward,side,HANGING[form,k])
        if snapped:
            fingers(plant,R,elbow,mid,True)
            continue
        for i in range(R.randint(3,5)):
            az=a+U(-1.8,1.8)
            d=U(.44,1.62)
            tip=twig+Vector((cos(az)*d,sin(az)*d,U(-.53,.87)))
            at=U(.28,1) if i>0 else 1.
            p=along(middle,at) if plant.habit else elbow.lerp(mid,at)
            q=p.lerp(tip,U(.42,.76))+Vector((U(-.23,.23),U(-.31,.3),U(-.36,.13)))
            plant.limb((p,q,tip),(.053,.038,.014),int(dead),4)
            if dead or R.random()<F.air:
                if quality<2 or i==1: fingers(plant,R,q,tip,True)
            else:
                fans(plant,R,tip,F,quality,SHED.get((form,k),0.))
    if F.slope>.7 or F.damage=='double':
        for j in range(R.randint(2,4) if quality<2 else 1):
            lateral(plant,R,joint,rot+2.37*j,U(2.,F.span+.4),F,quality)
    elif quality<2 and F.damage in ('snag','pale'):
        lateral(plant,R,joint,rot-2.6,U(1.4,3.7),F,quality)
    if quality<2:
        tips(plant,seed+TIPS_SEED,quality)
        last_flush(plant,seed+FINE_SEED,quality)
        if quality==0: loose_tips(plant,seed,form)
    root_collar(plant,seed+ROOT_SEED,quality)
    if quality==0:
        suckers(plant,seed,SUCKERS[form])
        plant.skirt(F)
    elif quality==2:
        # From the low camera there is very little separation between
        # root and horizon. Keep little clumps on only one side of some
        # of the trees. They are 2-5 pixels high before the focus pull.
        if form in (0,2,3,5,8,10,13):
            W=Random(seed+856)
            scrub(plant,W,W.uniform(-2.65,2.36),-.83,W.uniform(1.12,1.82))
        plant.habit=HABIT[form]
        plant.skirt(F)
    return plant.mesh(F.name+'_%d_%02d'%(quality,index),mats)


# Small trees that failed before reaching the canopy. Set back into
# otherwise open skirts. Each entry gives a foot offset, height and lean.
SKELETONS = {4:(4.55,-3.4,4.01,-.57),11:(-3.85,16.2,3.71,-1.49),19:(-2.75,-2.,2.88,1.11)}
# Foot offset, length and heading in apron axes.
FALLEN = {6:(8.71,-1.2,5.93,2.37),16:(1.15,-1.38,6.05,1.04)}
# Several are caught up in the basal shoots, a few lie across bare soil.
SNAGS = {1:.64,3:-1.65,5:1.43,9:2.27,10:.57,12:2.11,13:-.93,14:1.48,
         17:-1.27,21:-3.61,23:-1.46,36:-2.61}
# Dense dark knots at a few of the existing tussocks.
THORNS = {1:2,4:1,5:1,6:3,9:1,11:1,12:2,13:1,14:3,16:2,17:1,19:2,21:2,25:1,36:2,41:1}


def snag(plant,R,x,y,h,lean):
    """Leafless thorn. A broken heartwood spear, one hanging branch,
    a few bare spurs below the top. Not all escaped the browsing line."""
    U=R.uniform
    a=Vector((x,y,-.12))
    b=a+Vector((lean*.37+U(-.27,.23),U(-.27,.36),h*.35))
    c=b+Vector((lean*.55+U(-.19,.29),U(-.55,.27),h*.29))
    d=c+Vector((lean*.08,U(-.35,.38),h*.25))
    end=d+Vector((U(-.43,.67),U(-.4,.37),h*.15))
    plant.limb((a,b,c,d,end),(.182,.112,.071,.057,.035),1,5)
    for j,p in enumerate((b,c,b,c,d,d)):
        direction=Vector(((-1)**j*U(.5,1),U(-.82,.64),0))*h*.33
        q=p+direction*.62+UP*U(-.27,.63)
        r=q+direction*.43+UP*U(.19,.92)
        if j==2:r.z-=.66
        tip=r+direction*U(.23,.69)+UP*U(-.63,.52)
        plant.limb((p,q,r,tip),(.078,.045,.03,.012),int(j>3),3)
        for k in range(R.randint(1,4)):
            birth=R.choice((q,r))
            s=birth+Vector((U(-.54,.41),U(-.36,.41),U(-.33,.57)))
            t=s+Vector((U(-.49,.42),U(-.39,.45),U(-.11,.54)))
            plant.limb((birth,s,t),(.031,.019,.006),1,3)
            if k==1:plant.limb((s,s+direction*.21+UP*.44),(.024,.007),0,3)


def down(plant,R,x,y,length,heading):
    """Dust covers the low part of the wood. Forks touching the ground
    hold the trunk up in two places. The larger two still have a stump."""
    U=R.uniform
    large=length>4.
    d=Vector((cos(heading),sin(heading),0))
    across=Vector((-d.y,d.x,0.))
    a=Vector((x,y,.025))
    g=1. if large else .55
    b=a+d*length*.28+across*U(-.33,.25)+UP*U(.26,.54)*g
    c=a+d*length*.68+across*U(-.26,.31)+UP*.12*g
    end=a+d*length-UP*.048
    if large:
        root=a-d*.12+UP*.49
        plant.limb((a-UP*.1,root,root+UP*.16+d*.23),(.21,.17,.087),0,5)
        for j in range(7):
            tip=root-d*U(.15,.62)+across*U(-.39,.71)+UP*U(-.45,.52)
            bend=root.lerp(tip,.6)+UP*U(-.09,.11)
            plant.limb((root,bend,tip),(.091,.062,.013),1,3)
        a=root-d*.07
        # The upper fork broke the fall first. Its back is bleached
        # and the old break lies half drifted over, between grazed stems.
        b.z=.098
        c.z=U(.16,.57)
        crook=b.lerp(c,.67)+across*U(.17,.62)
        crook.z=c.z+.12
        plant.limb((a,b,crook,c,end),(.169,.147,.106,.084,.025),1,5)
        arm=crook-d*U(.25,.54)+across*U(.24,.71)+UP*U(.33,.81)
        plant.limb((crook,arm,arm+UP*U(.15,.42)-d*.21),(.071,.044,.023),0,4)
        fingers(plant,R,crook,arm,True)
    else:
        plant.limb((a,b,c,end),(.161*g,.128*g,.084*g,.025),0,5)
        foot=b+across*.42*g
        foot.z=-.03
        plant.limb((b,foot),(.081*g,.032),0,4)
    for j in range(6 if large else 2):
        p=b if j==1 else c
        q=p+across*U(-.94,.83)*g+d*U(.21,1.72)*g+UP*U(.1,.66)*g
        r=q+across*U(-.42,.67)*g+d*U(.21,1.14)*g
        r.z=U(.18,.92)*g if j%3 else -.035
        plant.limb((p,q,r),(.076*g,.042*g,.021*g),int(j%2),3)
        if j==0 or large:
            branch=q-across*U(.28,.61)+UP*U(-.19,.45)*g
            plant.limb((q,branch),(.032,.009),1,3)


def scrub(plant,R,x,y,h):
    """Dense small thornbush, woody skirt beneath a compact patch of green."""
    U=R.uniform
    foot=Vector((x,y,-.101))
    aim=U(-pi,pi)
    pale=R.random()<.26
    lean=Vector((cos(aim),sin(aim),0))*h*.54
    for j in range(R.randint(5,8)):
        a=aim+2.37*j
        away=Vector((cos(a),sin(a),0.))
        p=foot+away*U(.04,.37)+UP*U(.14,.42)*h
        q=p+lean*U(.16,1.01)+away*U(.15,.46)+UP*h*U(.21,.67)
        plant.limb((foot,p,q),(.041,.024,.01),0,3)
        if j==2:continue
        r=U(.31,.59)*min(1.,h+.21)
        sprays(plant,R,q,r,r*.96,R.randint(9,19),4 if pale else 2,.21 if pale else .018,
               .42 if q.z>.8 else 0.)


def underwood(collection,mats,i,u,v):
    """Uneven drifts of dead culms and paler growth sheltered by the roots."""
    plant=Plant()
    R=Random(COVER_SEED+57*i)
    U=R.uniform
    left,right,high,count=SHELTER[i]
    # Clusters split, wander and dwindle at the edge of a patch.
    run=U(-.98,.98)
    nests=[U(-.25,.78)]+[U(left,right) for _ in range(2+count//10)]
    pods=Random(COVER_SEED+412*i)
    for j in range(count):
        x=R.choice(nests)+U(-.61,.65) if j%3 else U(left,right)
        y=x*run+U(-1.81,.68)
        h=high*U(.25,1.26)*(1.-.38*abs(x)/max(-left,right))
        # Fewer stems in the scuffed ring, irregular clumps outboard.
        h*=.3 if x*x+y*y<.86 else .92+.32*sin(x*1.35+y+.2*i)
        foot=Vector((x,y,-.065))
        pale=R.random()<.61
        for k in range(R.randint(11,21)):
            a=U(0,tau)
            direction=Vector((cos(a),sin(a),0.))
            width=Vector((-sin(a),cos(a),U(-.2,.2)))*U(.012,.039)
            root=foot+U(.0,.28)*direction
            top=root+UP*(h*U(.43,1.52)+.11)+U(.095,.45)*direction+Vector((.16*h,.02*h,0.))
            tip=top+direction*U(.08,.38)+UP*h*U(-.64,.38)
            low=root.lerp(top,.46)
            n=len(plant.v)
            plant.v.extend(tuple(q) for q in (root-width,low-width,top-.62*width,tip,
                                               top+.48*width,low+width,root+width))
            plant.flex.extend((0.,.06,.26,.43,.26,.06,0.))
            plant.f.append(tuple(range(n,n+7)))
            plant.mat.append(R.choice((4,5,5,5) if pale else (2,2,3,4,5)))
            if k==0 and h>.21 and pods.random()<.60:
                sprays(plant,pods,top,.21,.17,6,4,.5,0.)
        if h>.43 and j%4==0:
            # A few coarser, woody shoots at the heart of the patch.
            p=foot+UP*h*1.32+Vector((U(-.36,.36),.14,0.))
            plant.limb((foot,p),(.025,.006),1,3)
            sprays(plant,R,p,.38,.32,17,3,.15,0.)
    W=Random(COVER_SEED+1601*i)
    if i in SKELETONS:
        snag(plant,W,*SKELETONS[i])
    if i in FALLEN:
        down(plant,W,*FALLEN[i])
        if i==6: scrub(plant,W,8.25,-1.86,.94)
        else: scrub(plant,W,2.83,-1.14,.68)
    if i in SNAGS:
        down(plant,W,SNAGS[i],W.uniform(-4.13,-1.4),W.uniform(1.75,3.62),W.choice((.34,2.94,4.35)))
    for k in range(THORNS.get(i,0)):
        at=W.choice(nests)+W.uniform(-.95,.74)
        scrub(plant,W,at,at*run+W.uniform(-3.41,-.34),W.uniform(.74,1.69))
    if i==10:
        # Straw and thorn suckers shelter on the lee of this lone root.
        scrub(plant,W,-.43,-.34,.63)
        scrub(plant,W,-1.31,-.58,.37)
    name='Shelter_%03d'%i
    mesh,_=plant.mesh(name,mats)
    ob=bpy.data.objects.new(PREFIX+name,mesh)
    ob.location=base.at(u,v,base.GROUND_Z-ROOT_BURY)
    ob.rotation_euler=base.ROT
    ob.color=(1.,1.,1.,.87)
    collection.objects.link(ob)
    return ob


def inv_project(p,v):
    x,y,_=SIGHT
    return x+(p-x)*(v-y)/(-y)


def layout():
    R=Random(LAYOUT_SEED)
    U=R.uniform
    for p,v,form,h in MIDDLE:
        yield 'Canopy',inv_project(p,v),v,form,h,0
    for i,p in enumerate(BEHIND):
        v=U(base.TREES[3]-112,base.TREES[3]-15)
        variant=BACK_CHOICE.get(i,i%len(BACK_FORMS))
        yield 'Retreat',inv_project(p,v),v,variant,YOUNG.get(i,U(4.37,6.85)),1
    small=0
    for u,v,n,b in WINGS:
        for i in range(n+b):
            far=i>=n
            y=U(836,920) if far else v+U(-18,17)
            x=u+(i-(n-1)*.5)*U(4.1,9.63) if not far else u*(y+26)/(v+26)+U(-23,21)
            x=min(x,base.TREES[1]-12-U(0,13))
            yield 'Retreat' if far else 'Canopy',x,y,small%SMALL_FORMS,U(3.21,6.38) if far else U(*base.TREE_H),2
            small+=1
    for i,(p,v) in enumerate(STOOLS):
        yield 'Coppice',inv_project(p,v),v,STOOL_FORMS[i%len(STOOL_FORMS)],U(1.33,3.21),3


def heat_group():
    """A ray crossing warm air. Project to an intermediate plane 1 km out.

    The two layers move independently. All the visible depth ranks sample
    almost the same air in one narrow line of sight. No displacing the sky,
    runway, or aircraft. A separate field excites tender distal sprays.
    """
    ng=bpy.data.node_groups.new(PREFIX+'LastHeat','GeometryNodeTree')
    ng.is_modifier=True
    def socket(label,kind):
        return ng.interface.new_socket(label,in_out='INPUT',socket_type='NodeSocket'+kind)
    socket('Geometry','Geometry')
    keys={}
    for name,kind in (('Projected right','Vector'),('Origin','Vector'),('Vertical scale','Float'),
                      ('Local wind','Vector'),('Hot layer','Float'),('Phase','Float'),
                      ('Metres','Float')):
        keys[name]=socket(name,kind).identifier
    ng.interface.new_socket('Geometry',in_out='OUTPUT',socket_type='NodeSocketGeometry')
    link=ng.links.new
    def node(t,x,y,label=''):
        n=ng.nodes.new(t)
        n.location=x,y
        if label: n.label=label
        return n
    def put(inp,v):
        if isinstance(v,bpy.types.NodeSocket):
            link(v,inp)
        else:
            inp.default_value=v
    def math(op,x,y,a,b,c=None):
        n=node('ShaderNodeMath',x,y)
        n.operation=op
        put(n.inputs[0],a)
        put(n.inputs[1],b)
        if c is not None: put(n.inputs[2],c)
        return n.outputs[0]
    def vec(op,x,y,a,b):
        n=node('ShaderNodeVectorMath',x,y)
        n.operation=op
        put(n.inputs[0],a)
        put(n.inputs['Scale' if op=='SCALE' else 1],b)
        return n.outputs[1 if op=='DOT_PRODUCT' else 0]
    def xyz(x,y,a,b,c):
        n=node('ShaderNodeCombineXYZ',x,y)
        for i,value in enumerate((a,b,c)):put(n.inputs[i],value)
        return n.outputs[0]
    def remap(x,y,val,a,b,low,high):
        m=node('ShaderNodeMapRange',x,y)
        m.clamp=True
        for i,value in enumerate((val,a,b,low,high)): put(m.inputs[i],value)
        return m.outputs[0]
    def on_face(x,y,val):
        # Average the small, fast flutter across each leaflet.
        n=node('GeometryNodeFieldOnDomain',x,y)
        n.data_type='FLOAT'
        n.domain='FACE'
        link(val,n.inputs['Value'])
        return n.outputs['Value']
    def ebb(x,y,coord,drift,stretch,amount,label,detail=1.3):
        offset=vec('SCALE',x,y,drift,t)
        pos=vec('ADD',x+180,y,coord,offset)
        uvw=vec('MULTIPLY',x+360,y,pos,stretch)
        n=node('ShaderNodeTexNoise',x+540,y,label)
        n.noise_dimensions='3D'
        n.inputs['Scale'].default_value=1.
        n.inputs['Detail'].default_value=detail
        n.inputs['Roughness'].default_value=.45
        n.normalize=True
        link(uvw,n.inputs['Vector'])
        return remap(x+735,y,n.outputs['Fac'],.30,.70,-amount,amount)
    inp=node('NodeGroupInput',-2010,440).outputs
    position=node('GeometryNodeInputPosition',-2000,760).outputs[0]
    t=node('GeometryNodeInputSceneTime',-1240,990).outputs['Seconds']
    x=vec('DOT_PRODUCT',-1760,610,position,inp['Projected right'])
    h=node('ShaderNodeSeparateXYZ',-1750,340)
    link(position,h.inputs[0])
    z=math('MULTIPLY',-1560,340,h.outputs[2],inp['Vertical scale'])
    sight=vec('ADD',-1180,470,xyz(-1370,470,x,z,0.),inp['Origin'])
    # Two vertically elongated patterns blowing right across the field.
    warm=ebb(-910,820,sight,(-1.52,-.67,1.56),(.97,.53,1.),.145,'Slow refraction',.63)
    hot=ebb(-910,350,sight,(-1.12,-.85,3.56),(2.14,1.08,1.),.032,'Turbulence',.8)
    # Heat pools pass over a few boughs at a time, much wider and
    # slower than the distortion within them. Don't ripple every edge
    # equally throughout the hold.
    pool=ebb(-910,1270,sight,(-1.47,-.34,.76),(.22,.11,.28),.344,'Warm pockets',.3)
    waves=math('ADD',60,640,warm,hot)
    power=math('MULTIPLY',260,640,waves,inp['Hot layer'])
    power=math('MULTIPLY',440,790,power,math('ADD',160,1010,1.,pool))
    # Use metres here: the young trees, seen deep in the gaps, are
    # scaled instances. Pin the same height of trunk on every one.
    metres=math('MULTIPLY',-1550,60,h.outputs[2],inp['Metres'])
    rooted=remap(130,-10,metres,.16,2.38,0.,1.)
    # Adjacent twigs and leaves must sample the very same ray at
    # their point of contact, even if the two faces differ in size.
    dz=math('MULTIPLY',484,465,power,rooted)
    relief=xyz(690,640,0.,0.,dz)
    # Wind catches the outside of selected sprays. The flexible portion
    # starts well beyond the bole. Small fast flutter superposed on a gust.
    flex=node('GeometryNodeInputNamedAttribute',70,-510)
    flex.data_type='FLOAT'
    flex.inputs['Name'].default_value=PREFIX+'tender'
    shifted=vec('ADD',-1130,-320,position,xyz(-1370,-400,0,inp['Phase'],0))
    breeze=ebb(-910,-170,shifted,(0.,0.,1.43),(.39,.33,.64),.139,'Wind in the outer forks')
    quiver=ebb(-910,-610,shifted,(0.,0.,2.21),(1.52,1.31,1.69),.049,'Tip flutter')
    # A broad, low-amplitude bend crosses the outer shoots towards 020°.
    # Shared between overlapping trees unlike their individual flutter.
    pull=ebb(-910,-1080,sight,(-1.49,.07,.33),(.20,.14,.19),.082,'Bending of the stems',.5)
    swing=math('ADD',200,-210,breeze,on_face(2,-295,quiver))
    swing=math('ADD',393,-360,swing,pull)
    live=math('MULTIPLY',405,-660,flex.outputs[0],remap(120,-780,metres,.16,.59,0.,1.))
    # Broad fluctuations in the breeze. Scale the excursion of a
    # patch of leaf tips together without locking their phases.
    gust=ebb(-910,-1520,sight,(-1.43,.03,.52),(.27,.17,.52),.40,'Breeze through a gap',.4)
    take=math('MULTIPLY',360,-1050,live,math('ADD',130,-1090,1.,gust))
    movement=math('MULTIPLY',568,-240,take,swing)
    offset=vec('SCALE',770,-200,inp['Local wind'],movement)
    both=vec('ADD',900,340,relief,offset)
    move=node('GeometryNodeSetPosition',1120,490)
    link(inp['Geometry'],move.inputs['Geometry'])
    link(both,move.inputs['Offset'])
    link(move.outputs[0],node('NodeGroupOutput',1370,490).inputs[0])
    return ng,keys


def shimmer(ob,group,u,v,i):
    ng,keys=group
    mod=ob.modifiers.new(PREFIX+'Air','NODES')
    mod.node_group=ng
    x,y,z=SIGHT
    p=base.wide_u(u,v)
    angle=ob.rotation_euler.z-base.YAW
    c,s=cos(angle),sin(angle)
    sx,sy,sz=ob.scale
    slope=(u-x)/(v-y)
    scale=1000./(v-y)
    wx,wy,_=base.WIND_UV
    # Translation and Jacobian of the tree in camera angle space.
    mod[keys['Projected right']]=(scale*sx*(c-slope*s),scale*sy*(-s-slope*c),0.)
    mod[keys['Origin']]=(1000.*slope,(ob.location.z-z)*scale,0.)
    mod[keys['Vertical scale']]=sz*scale
    mod[keys['Metres']]=sz
    mod[keys['Phase']]=(i*47.2263)%111.
    mod[keys['Local wind']]=((wx*c+wy*s)/(sx*base.WIND_SPEED),(wy*c-wx*s)/(sy*base.WIND_SPEED),-.17/sz)
    strength=max(max(0.,1.-((p-mid)/width)**2) for mid,width in ZONES)
    mod[keys['Hot layer']]=(.53+.46*strength)/(sz*scale)


def build():
    collection=bpy.data.collections.new('GROVE')
    bpy.context.scene.collection.children.link(collection)
    mats=materials()
    air=heat_group()
    cache={}
    R=Random(TURN_SEED)
    U=R.uniform
    total=0
    shelter=0
    for i,(kind,u,v,index,h,quality) in enumerate(layout()):
        key=(quality,index)
        if key not in cache:
            form=BACK_FORMS[index] if quality==1 else index
            cache[key]=coppice(index,mats) if quality==3 else tree(index,form,quality,mats)
        me,top=cache[key]
        total+=len(me.polygons)
        ob=bpy.data.objects.new(PREFIX+kind+'_%03d'%i,me)
        collection.objects.link(ob)
        # Sparse new growth in the dry patches at the back of the grove.
        retain=.837 if kind=='Retreat' else .923-.046*sin(i*29.75)
        ob.location=base.at(u,v,base.GROUND_Z-ROOT_BURY)
        ob[PREFIX+'projected_u']=round(base.wide_u(u,v),3)
        ob.rotation_euler.z=base.YAW+U(-pi,pi)
        spread=U(.82,1.17)*sqrt(h/7.44)
        if i in TURN:
            ob.rotation_euler.z=base.YAW+TURN[i]
        spread*=SPREAD.get(i,1.)
        hue=CROWN_TINT[i] if quality==0 else (1.,1.,1.)
        retain=RETAIN.get(i,retain)
        if quality==2:
            spread*=1.23
            # The ends of the 28 mm view look across drier stands,
            # alternating lee pockets and very open crowns.
            retain=.69+.173*sin(.035*u+.019*v)+.078*sin(18.74*i)
            hue=CROWN_TINT[(7*i+index)%len(CROWN_TINT)]
        ob.color=(*hue,retain)
        if kind=='Coppice': spread*=1.94
        h=BROWSED_HEIGHT.get(i,h)
        ob.scale=(spread,U(.86,1.13)*spread,(min(h,STATIC_TOP)+ROOT_BURY)/top)
        if -16.<base.wide_u(u,v)<67.:
            shimmer(ob,air,u,v,i)
        if i in SHELTER:
            patch=underwood(collection,mats,i,u,v)
            shimmer(patch,air,u,v,i)
            shelter+=len(patch.data.polygons)
    total+=shelter
    source=shelter+sum(len(me.polygons) for me,_ in cache.values())
    print('GROVE',len(collection.objects)-len(SHELTER),'trees and stools in',len(cache),
          'meshes plus',len(SHELTER),'root patches,',
          source,'source faces,',total,'including linked copies')
