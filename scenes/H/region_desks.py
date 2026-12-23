"""The answer | used surfaces above and below the scopes.
Layout is edited in PLAN. Each movable unit is its own local mesh, named by
bay and support. Dimensions here are in mm, yaw in degrees. Local Y runs away
from the chair. No render-time dependencies and no alteration of other sets.
"""
import math
from math import pi, tau, sin, cos, radians
from random import Random

import bpy
import numpy as np
import region_desks_forms as forms
from mathutils import Vector, Matrix
import shared
import base

SEED = 6939601
INVENTORY = dict(Printout=14, Binder=8, Volume=13, Folder=7, Pad=5,
                 Strip=3, Coffee=6, Cup=5, Glass=3, Pencils=5, Clip=4,
                 Chart=3, Phone=3, Tabs=6, Log=3, Flip=4,
                 Slide=2, Reel=2, Packet=2, Scale=1, Specs=1, Pen=4,
                 Stain=6, Roll=1, References=1, Carton=1, Scrap=1)
WEAR = dict(Skew=7, Strike=4, Hinge=6, Rub=5, Ring=3, Flag=3,
            Peel=6, Fanfold=2, Tilt=2, Replacement=1, Ash=2, Dent=3)
# Numbers refer to one-based occurrence in PLAN. Keep independent variation
# between groups so moving an item doesn't reshuffle everything after it.
SKEW = (1, 3, 5, 6, 9, 11, 14)
STRUCK_PADS = (1, 2, 4, 5)
RUBBED = (1, 4, 6, 9, 12)
RINGED = (2, 4, 6)
FLAGGED = (2, 4, 6)
FANFOLDS = (7, 13)
TIPPED = (2, 4)
DENTED = (4, 8, 12)
CLIPPED = (2, 5, 8, 11)
TABBED = (1, 2, 3, 5, 7, 8)
REPLACEMENT = 5
# (station or bay, D writing shelf / T top / I inactive insert, X,
#  depth offset, yaw, [arguments]). For the vertical inserts the offset is
#  up the panel and the angle is about Y. Heights from the survey.
# All cups are to the side. The phone cords lie on their own shelves.
PLAN = {
    # Auxiliary writing shelves beside the staffed bays carry most of
    # the loose tools. Everything here is clear of the three hero stations.
    'References': [('R4A3','T',154,-6,-12)],
    'Carton': [('R4C2','T',121,-12,-19)],
    'Scrap': [('R4A3','D',243,14,-18)],
    'Slide': [('R1A6','D',-197,-28,-34),('R3B3','D',-468,-26,-21)],
    'Reel': [('R2A2','D',-21,3,-24),('R4C2','D',263,-37,19)],
    'Packet': [('R1A4','D',329,16,-14),('R4B3','D',234,-109,-7)],
    'Scale': [('R4B3','T',-456,26,-29)],
    'Specs': [('R4B5','D',-48,-25,-14)],
    'Pen': [('R2A2','D',163,-43,75),('R2A6','D',-211,-18,56),
            ('R3B5','D',-304,-127,19),('R4B5','D',-11,86,-24)],
    'Stain': [('R1A8','D',-552,-19,3),('R2A2','D',404,109,-34),
              ('R2A6','D',  94,-31,15),('R2B5','D',-108,2,9),
              ('R4A3','D',-236,88,-24),('R4B3','D',358,16,19)],
    'Log': [
        ('BOOSTER','D', 124, 7, -16),
        ('CAP_M',  'D',-455, 6, 16),
        ('R4A3',   'D',-460, 11,-23)],
    'Printout': [
        ('RETRO',  'D', 428, 1, -6, 11),
        ('R1A6',   'T', 321,-11,10,  8),
        ('SURGEON','D', 411,-10, 6, 16),
        ('R2A2',   'T', 396,-14, 2, 12),
        ('GNC',    'D',-419, 4, -9,  9),
        ('R2B5',   'T',-435,-15,-17, 21),
        ('R3A2',   'D', -78, 4, 6, 26),
        ('R3B1',   'D', 313, 5,  9, 17),
        ('AFLIGHT','T', 418, 2, 8, 11),
        ('FAO',    'D',-422, 5, -7, 14),
        ('NETWORK','D',-418, 6,-10, 28),
        ('PAO',    'D', 404,-10, 6, 25),
        ('R4B3',   'D',-319,-6, 12, 18),
        ('R4C2',   'T',-427, 22, -8, 32)],
    'Binder': [
        ('R1A4','D', -201,  5,  5),
        ('R2A2','T',   -9, -8, -6),
        ('R2B3','D',  303, -5, 12),
        ('R3A2','T',  -36,  5,  9),
        ('R3B3','D',   89,  0, -8),
        ('R3C2','D',  318,   4, -11),
        ('OPS', 'T', -110, -6,  7),
        ('R4C2','D', -171, -4,  9)],
    'Volume': [
        ('RETRO',  'T',-94, -3,  7, 29),
        ('SURGEON','T',346,  6, 82, 39),
        ('CAP_L',  'T',-299,-6, 11, 16),
        ('EECOM',  'T',213, 14,-12, 25),
        ('R2B5',   'T', -78, 23,  9, 36),
        ('INCO',   'T',213, -5,101, 43),
        ('R3B3',   'T',-301, 8,-13, 18),
        ('FAO',    'T', 136,-12,-15, 41,49.92),
        ('FAO',    'T', 184, 13, 69, 48),
        ('R4A3',   'T',-263,-31, 62, 45),
        ('OPS',    'T', 276, 38, 71, 19),
        ('DIR',    'T', 356,-12, -7, 51),
        ('DIR',    'T', 379, -6,  5, 29,51.05)],
    'Folder': [
        ('R1A4',   'T', 356,-31, -9, 2),
        ('TELMU',  'T', 407, 23, -3, 2),
        ('MGR',    'T',-354,-10, 160, 3)],
    'File': [('CAPCOM','T',-314, 1, -8, 1)],
    'Pad': [
        ('GUIDO',  'D',-418, -2, -7),
        ('CAP_L',  'D',-418,  7, -5),
        ('CONTROL','D', 407,  2,  6),
        ('FLIGHT', 'D', 427, -6,  7),
        ('MGR',    'D', 399,  1, -9)],
    'Strip': [('R1A4','I',-21,0,1.4), ('R3B3','I',9,19,-4.2), ('R4B3','I',-4,-7,3.5)],
    'Coffee': [
        ('R1A8',   'D',-428, 70,  -4),
        ('SURGEON','D',-452, 53, -35),
        ('R2B6',   'T', 468,-51, -18),
        ('R3A2',   'D', 187,-57,  21),
        ('R3B5',   'D',-325, 70, 153),
        ('R4C2',   'D',-528,-95, 149)],
    'Cup': [
        ('R2A2','D', 488,  9,  8),
        ('R2B5','D', -25,  74,-19),
        ('R2B6','T', 354,  91,-53),
        ('R4A3','D',-175, -42,-39),
        ('R2A6','D', -90,  59,-12)],
    'Glass': [
        ('R1A4',  'D', 199,  21, -3),
        ('EECOM', 'D',-413,  89, 14),
        ('R4B3',  'D',  88,-112,-16)],
    'Pencils': [
        ('R1A4',  'D', 334,-101, 18),
        ('R2A2',  'D', 298, -48, 65),
        ('R3B3',  'D',-257, -18,-67),
        ('R3C2',  'D', -29,-83, 47),
        ('R4B3',  'D', 194,  45, 48)],
    'Chart': [
        ('R1A6','D', 213,  6,  4),
        ('R3B5','D',-18, -22, -6),
        ('R4B5','D',-404, 23, 164)],
    'Phone': [
        ('R2B5','D', 284, 23, 12),
        ('R3A2','D',-417, 13, 18),
        ('R4A3','D',  40, 24,-13)],
    'Roll': [('R4C2','T',-138,-67,-13)],
    'Flip': [
        ('R1A8',  'T',-364,-31, 18),
        ('R2A6',  'D',-364, 69,-14),
        ('AFLIGHT','D',436,-16,-12),
        ('R4B3',  'D', -21, 58,-17)],
}
# Loose working copies caught under a manual, an open binder or a paper cup.
# Offset and angle relative to the article centre, in the *bay* axes.
# Last value is upward set on the free edge in mm, signed for left or right.
TUCKED = {
    ('Volume',2): [(-115,18,263,195,14,'Kraft',None,0),
                   (-157,7,217,278,-20,'Ivory',2,-19)],
    ('Printout',9): [(-89,0,300,232,-11,'Kraft',None,0),
                     (-145,9,236,274,13,'Ledger',0,-23)],
    ('Folder',3): [(113,15,288,241,17,'Grey',6,0),
                   (210,-16,253,275,-10,'Ivory',3,0)],
    ('Volume',1): [(-48, -9,226,241,-21,'Grey',6,0),
                   (-91, 27,187,225,18,'Ivory',5,-15)],
    ('Volume',3): [(60,-23,254,207, 8,'Kraft',None,0),
                   (82,-25,217,253,-7,'Bond',4,0),
                   (130,-12,203,252,19,'Ledger',2,19)],
    ('Volume',4): [(-10,9,297,236,12,'Kraft',None,0),
                   (-118,-12,205,268,14,'Grey',7,-17)],
    ('Binder',2): [(-241,-12,232,246,15,'Ledger',0,0),
                   (-298,30,201,229,-17,'Bond',1,-14)],
    ('Printout',8): [(-40,5,308,251,12,'Kraft',None,0),
                     (-72,17,283,219,1,'Grey',6,0),
                     (-101,-11,213,265,-15,'Ivory',4,-27)],
    ('Slide',2): [(9,23,185,246,-13,'Kraft',None,0),
                  (2,34,196,257,8,'Ledger',2,0),
                  (24,21,172,228,22,'Ivory',4,0)],
    ('Reel',1): [(-63,7,279,214,-9,'Kraft',None,0),
                 (-77,-20,278,208,17,'Ivory',1,0),
                 (-74,18,214,273,-9,'Ledger',5,-19)],
    ('Reel',2): [(67,28,239,271,17,'Grey',3,0),
                 (101,9,174,219,-11,'Ivory',5,22)],
    ('Scale',1): [(22,12,289,231,-4,'Kraft',None,0),
                  (48,10,264,216,15,'Ledger',3,0),
                  (86,9,202,260,25,'Ivory',4,17)],
    ('Specs',1): [(-1,-26,195,201,14,'Ivory',15,0)],
    ('Carton',1): [(9,19,273,214,7,'Kraft',None,0),
                   (69,-10,214,247,-16,'Grey',1,23)],
    ('Cup',5): [(20,-50,198,212,11,'Buff',0,22)],

    ('Volume',6): [(151, 12,254,274, -6,'Buff', 0,0),
                   (221,-27,231,260,  9,'Bond', 5,18)],
    ('Volume',7): [(-103,2,283,229,-14,'Kraft',None,0),
                   (-63, 19,225,285, 8,'Ledger', 6,0),
                   (-144, 2,194,223,-22,'Grey',2,-19)],
    ('Volume',9): [(-94,  3,368,248,-15,'Kraft', None,0),
                   (-151,  9,325,239,  9,'Bond', 1,-29)],
    ('Volume',10):[(-119, 14,374,248, 4,'Kraft',None,0),
                   (-138, 17,349,221,-6,'Ledger', 5,0),
                   (-189, 32,250,282,12,'Bond', 3,-23)],
    ('Binder',4): [(-233, -4,241,277, -9,'Grey', 0,-13)],
    ('Binder',5): [(162,-3,349,247,-9,'Kraft',None,0),
                   (212,8,319,234,5,'Grey',7,0),
                   (179,17,311,244,19,'Buff',1,24)],
    ('Binder',7): [(-272,-19,310,244, -8,'Buff', 4, 0),
                   (-328, 12,222,258, 22,'Ivory', 1,-22)],
    ('Cup',1):    [(  13,-40,169,207,-12,'Ledger', 1, 0)],
    ('Coffee',1): [(  67,-72,204,249, 19,'Grey',  0, 8)],
    ('Phone',1):  [(-142,-32,226,267,-11,'Ivory', 2,-21)],
}
# Paper, cloth, wax, glaze and hardware. Whites kept below the shirts.
PAPER = ('Bond', 'Ivory', 'Ledger', 'Grey', 'Buff')
CLOTH = ('Slate','Burgundy','Ink','Green','Taupe')
STOCK = {
    'Bond':('DEDBD2',.82), 'Ivory':('DBCFB6',.79), 'Ledger':('A9BEB2',.74),
    'Grey':('B3C0C9',.78), 'Buff':('D6BD91',.72), 'Edge':('A7987F',.83),
    'Manila':('BCA577',.72), 'Kraft':('918067',.74), 'Spine':('907E67',.66),
    'Graphite':('585650',.51), 'Carbon':(shared.CARBON,.38),
    'Slate':('495256',.52), 'Burgundy':('5E4037',.58), 'Ink':('2D343F',.46),
    'Green':('4C5A50',.52), 'Taupe':('746959',.61), 'Pale':('ABAB97',.69),
    'Cup':(shared.PORCELAIN,.50), 'Glaze':('BFBCAC',.23), 'Coffee':('321D13',.12),
    'PhoneBrown':('5B473D',.204), 'PhoneIvory':('B1A38C',.27),
    'Phenolic':('332F2F',.227), 'Rubber':('28272A',.54), 'Tin':(shared.DURAL,.29,.86),
    'Pencil':('BF8932',.41), 'Lead':('39393B',.40), 'Eraser':('9B6054',.62),
    'Celadon':('86918A',.26), 'Milk':('D7CEBB',.21), 'TeaGreen':('574F3E',.27),
    'Cellulose':('D0C090',.47), 'Lip':(base.LIP,.41),
    'Ash':('6A6760',.86), 'Bottle':('E3F0EC',.057), 'Tape':('CAB588',.28),
    'Nickel':(shared.DURAL,.34,.62), 'Ring':('79563B',.69), 'Tea':('AC9064',.72), 'Cork':('BB8546',.64),
    'Rolled':('EFEBDD',.42), 'GlazeTan':('917453',.26), 'Clay':('AD9F7E',.22),
    'Welt':('977346',.57), 'Cotton':('A99875',.84), 'Duck':('655D4F',.82)
}
def stock():
    import craft
    result = {}
    ink=forms.atlas()
    for key,(color,rough,*metal) in STOCK.items():
        m=bpy.data.materials.new('DESKS_'+key)
        m.use_nodes=True
        p=m.node_tree.nodes.get('Principled BSDF')
        m.diffuse_color=p.inputs['Base Color'].default_value=shared._rgba(color)
        m.roughness=p.inputs['Roughness'].default_value=rough
        if metal: m.metallic=p.inputs['Metallic'].default_value=metal[0]
        if key=='Bottle':
            # The flutes are polished, with a little diffuse return from
            # fine abrasion on the underside of this heavy soda-lime glass.
            p.inputs['Transmission Weight'].default_value=.942
            p.inputs['IOR'].default_value=1.515
            # Keep the short path through two glass walls from blacking
            # out the desk when indirect caustics are disabled.
            nt=m.node_tree
            paths=nt.nodes.new('ShaderNodeLightPath')
            through=nt.nodes.new('ShaderNodeBsdfTransparent')
            through.inputs[0].default_value=(.859,.899,.872,1.)
            mix=nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(paths.outputs['Is Shadow Ray'],mix.inputs[0])
            nt.links.new(p.outputs[0],mix.inputs[1])
            nt.links.new(through.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
            # Satin grind just on the upper bevel and finger rests.
            satin=m.copy()
            satin.name='DESKS_GroundLip'
            grind=craft.principled(satin)
            satin.roughness=grind.inputs['Roughness'].default_value=.28
            grind.inputs['Transmission Weight'].default_value=.57
            result['GroundLip']=satin
        if key=='Coffee': p.inputs['IOR'].default_value=1.34
        if key=='Cellulose': p.inputs['Transmission Weight'].default_value=.25
        if key=='Tape':
            # At this thickness refraction is negligible. Two interfaces
            # give a weak amber tint over the print and a glossy raised end.
            nt=m.node_tree
            through=nt.nodes.new('ShaderNodeBsdfTransparent')
            through.inputs[0].default_value=(.98,.948,.87,1.)
            mix=nt.nodes.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.681
            nt.links.new(p.outputs[0],mix.inputs[1])
            nt.links.new(through.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
        if key in CLOTH or key in ('Manila','Kraft','Edge','Cup','Welt','Cotton','Duck'):
            craft.vary(m,hue=.012,value=.19,rough=.14,scale=11.5)
        if key in ('Phenolic','PhoneIvory','PhoneBrown','Glaze','Celadon','Milk','GlazeTan','Clay'):
            craft.vary(m,hue=.005,value=.084,rough=.070,scale=12.)
        if key in PAPER:
            p.inputs['Specular IOR Level'].default_value=.28
            craft.vary(m,hue=.009,value=.102,rough=.10,scale=15.)
            sheet=m.copy()
            sheet.name='DESKS_InkOn'+key
            nt=sheet.node_tree
            p=nt.nodes.get('Principled BSDF')
            tex=nt.nodes.new('ShaderNodeTexImage')
            tex.image=ink
            tex.interpolation='Linear'
            tex.location=(-640,-90)
            mix=nt.nodes.new('ShaderNodeMixRGB')
            mix.blend_type='MULTIPLY'
            mix.inputs[0].default_value=.985
            nt.links.new(p.inputs[0].links[0].from_socket,mix.inputs[1])
            nt.links.new(tex.outputs[0],mix.inputs[2])
            nt.links.new(mix.outputs[0],p.inputs[0])
            result['InkOn'+key]=sheet
        result[key]=m
    return result

class Piece:
    """Clean local mesh per article. All child parts share its transform."""
    def __init__(self):
        self.v,self.f,self.m,self.slots,self.smooth=[],[],[],{},[]
        self.uv={}
    def face(self,indices,mat,smooth=False):
        self.f.append(tuple(indices))
        self.m.append(self.slots.setdefault(mat,len(self.slots)))
        self.smooth.append(smooth)
    def verts(self,points):
        a=len(self.v)
        self.v.extend(points)
        return list(range(a,len(self.v)))
    def skin(self,a,b,mat,smooth=False,closed=True):
        for j in range(0 if closed else 1,len(a)):
            self.face((a[j-1],a[j],b[j],b[j-1]),mat,smooth)
    def loft(self,levels,mat,smooth=False,cap=True):
        prev=None
        for level in levels:
            row=self.verts(level)
            if prev is not None: self.skin(prev,row,mat,smooth)
            elif cap: self.face(row[::-1],mat)
            prev=row
        if cap: self.face(row,mat)
    def block(self,c,d,mat,a=0):
        x,y,z=c
        u,v,h=[i*.5 for i in d]
        w=radians(a)
        self.loft([[(x+i*cos(w)-j*sin(w),y+i*sin(w)+j*cos(w),z+k)
                   for i,j in ((-u,-v),(u,-v),(u,v),(-u,v))] for k in (-h,h)],mat)
    def spin(self,profile,mat,n=24,x=0,y=0,cap=True,smooth=True):
        self.loft([[(x+r*cos(tau*j/n),y+r*sin(tau*j/n),z)
                   for j in range(n)] for r,z in profile],mat,smooth,cap)
    def tube(self,path,r,mat,n=7,smooth=True):
        path=list(map(Vector,path))
        levels=[]
        for i,p in enumerate(path):
            t=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            if i==0: u=t.orthogonal().normalized()
            u=(u-u.dot(t)*t).normalized()
            v=t.cross(u)
            a=r if isinstance(r,(float,int)) else r[i]
            levels.append([tuple(p+a*(cos(tau*j/n)*u+sin(tau*j/n)*v)) for j in range(n)])
        self.loft(levels,mat,smooth)
    def rounded(self,c,d,mat,r=3,b=.65,a=0,steps=2,taper=0):
        """Rounded board, shell or cast fitting, two rolled edges."""
        x,y,z=c
        w,h,k=d
        b=min(b,.46*k,r*.84)
        theta=radians(a)
        layout=((-k/2,b),(-k/2+b,0),(k/2-b,taper),(k/2,b+taper))
        rings=[]
        for dz,inset in layout:
            pts=[]
            for j,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
                for q in range(steps+1):
                    t=pi*.5*(j+q/steps)
                    rad=max(.08,r-inset)
                    u=sx*(w/2-inset-rad)+rad*cos(t)
                    v=sy*(h/2-inset-rad)+rad*sin(t)
                    pts.append((x+u*cos(theta)-v*sin(theta),
                                y+u*sin(theta)+v*cos(theta),z+dz))
            rings.append(pts)
        self.loft(rings,mat,True)

    def leaf(self,func,mat,style=None,us=5,vs=6,t=.26):
        """Thin bent sheet, UV in page space. func(u,v) gives outer surface.
        Arguments us/vs can be knot lists to concentrate vertices at bends.
        Each page has a back and edges, including the foldover on the books.
        """
        us=[j/us for j in range(us+1)] if isinstance(us,int) else us
        vs=[j/vs for j in range(vs+1)] if isinstance(vs,int) else vs
        fixed=t if isinstance(t,tuple) else (0,0,t)
        outside='InkOn'+mat if style is not None else mat
        for j,v in enumerate(vs):
            pts=[func(u,v) for u in us]
            top=self.verts(pts)
            deltas=[t(u,v) for u in us] if callable(t) else [fixed]*len(us)
            low=self.verts([(x-dx,y-dy,z-dz) for (x,y,z),(dx,dy,dz) in zip(pts,deltas)])
            if style is not None:
                for n,u in zip(top,us):
                    self.uv[n]=forms.uv(style,u,v)
            if j:
                self.skin(prev,top,outside,True,False)
                # Reverse winding about the SAME diagonal. Starting opposite
                # corners can expose the underside of a twisted sub-mm quad.
                for q in range(1,len(low)):
                    self.face((back[q-1],low[q-1],low[q],back[q]),mat,True)
                self.face((prev[0],top[0],low[0],back[0]),mat)
                self.face((prev[-1],back[-1],low[-1],top[-1]),mat)
            else:
                self.skin(low,top,mat,False,False)
            prev,back=top,low
        self.skin(top,low,mat,False,False)
    def sheet(self,c,d,mat,style=None,a=0,bend=None,us=5,vs=6,t=.26):
        """Place page by the centre of its underside."""
        xa,ya,z=c
        ct,st=cos(radians(a)),sin(radians(a))
        def point(u,v):
            x,y=d[0]*(u-.5),d[1]*(v-.5)
            dz=bend(u,v) if bend else 0.
            return xa+ct*x-st*y,ya+st*x+ct*y,z+t+dz
        self.leaf(point,mat,style,us,vs,t)
    def rotate(self,index,angle,offset=(0,0,0),axis='Z'):
        mat=Matrix.Rotation(radians(angle),3,axis)
        self.v[index:]=[tuple((mat@Vector(p))+Vector(offset)) for p in self.v[index:]]

    def place(self,coll,mats,name,loc,a):
        me=bpy.data.meshes.new(name)
        me.from_pydata([(x*.001,y*.001,z*.001) for x,y,z in self.v],[],self.f)
        for m in self.slots: me.materials.append(mats[m])
        me.polygons.foreach_set('material_index',self.m)
        me.polygons.foreach_set('use_smooth',self.smooth)
        if self.uv:
            target=me.uv_layers.new(name='DESKS_Document')
            uv=np.zeros((len(self.v),2),dtype=np.float32)
            uv[list(self.uv)]=list(self.uv.values())
            indices=np.empty(len(me.loops),np.int32)
            me.loops.foreach_get('vertex_index',indices)
            target.data.foreach_set('uv',uv[indices].ravel())
        me.update()
        me.set_sharp_from_angle(angle=radians(63))
        ob=bpy.data.objects.new(name,me)
        coll.objects.link(ob)
        ob.location=loc
        ob.rotation_euler.z=radians(a)
        return ob

# Irregular sheets ------------------------------------------------------------
def curl(u,v,high=10,reach=.34):
    """A thumbed corner rolling up over the last few centimetres."""
    return high*max(0,1-((1-u)+v)/reach)**2

def working_copies(g,sheets,yaw):
    """Press down the parts held under a book. Only the last free leaf turns up."""
    first=len(g.v)
    contact=[p for p in g.v if p[2]<1.0]
    xmin,ymin,_=np.min(contact,axis=0)
    xmax,ymax,_=np.max(contact,axis=0)
    theta=radians(-yaw)
    z=.025
    for x,y,w,d,a,mat,pattern,tip in sheets:
        thick=.39 if mat=='Kraft' else .22
        def loose(u,v):
            # Fade the curl clear of the footprint by a full grid cell.
            # Both axes matter on the little handbook set down on a diagonal.
            dx,dy=(u-.5)*w,(v-.5)*d
            b=theta+radians(a)
            px=cos(theta)*x-sin(theta)*y+cos(b)*dx-sin(b)*dy
            py=sin(theta)*x+cos(theta)*y+sin(b)*dx+cos(b)*dy
            spare=max(xmin-px,px-xmax,ymin-py,py-ymax)
            weight=min(1,max(0,(spare-math.hypot(w/16,d/14))/33))
            q=u if tip>0 else 1-u
            return weight*(curl(q,v,abs(tip),.46)+abs(tip)*(.31+.16*sin(pi*v))*q**9)
        g.sheet((x,y,z),(w,d),mat,pattern,a=a,bend=loose if tip else None,
                us=16 if tip else 2,vs=14 if tip else 2,t=thick)
        z+=thick+.035
    g.rotate(first,-yaw)
    g.v[:first]=[(x,y,h+z) for x,y,h in g.v[:first]]

def log(g,r,i):
    # The lone record at the empty station is deliberately quiet.
    w,d=((216,279),(206,264),(213,276))[i-1]
    g.sheet((0,0,.025),(w,d),('Bond','Ledger','Ivory')[i-1],(0,3,2)[i-1],
        bend=lambda u,v: curl(u,v,(13,17,15)[i-1],.44)+.8*(1-v)**8*sin(7*u)**2,
        us=8,vs=9,t=.19)

def clip(g,h):
    """Black spring clip gripping the *upper* packet. One silver arm folded."""
    gap=min(10.,h*.49)
    z=h+.2
    # Triangular jaws, piano hinges and loops of steel wire.
    path=[(131,z),(143,z+3.1),(148,z+.18),(148,z-gap-1.5),(143,z-gap-3.3),(131,z-gap)]
    for (ya,za),(yb,zb) in zip(path,path[1:]):
        k=len(g.v)
        g.block((0,0,0),(34,math.hypot(yb-ya,zb-za),.68),'Carbon')
        g.rotate(k,math.degrees(math.atan2(zb-za,yb-ya)),(-48,(ya+yb)*.5,(za+zb)*.5),'X')
    for side in (-1,1):
        x=-48+side*12
        g.tube([(x-5,131,z+1),(x+5,131,z+1)],1.24,'Carbon')
    g.tube([(-62,131,z+1),(-59,129,z+1),(-54,110,z+1),(-52,106,z+1.3),
            (-44,106,z+1.3),(-42,110,z+1),(-37,129,z+1),(-34,131,z+1)],.80,'Tin')
    g.tube([(-60,132,z-gap),(-55,154,z-gap+.5),(-53,158,z-gap+1),
            (-43,158,z-gap+1),(-41,154,z-gap+.5),(-36,132,z-gap)],.76,'Tin')

def ragged_stack(g,r,w,d,h,n=6,dent=False,scatter=5.,z0=0):
    """Vary section thickness, depth and skew. Shared rhythm of an impact
    on the near page edge is propagated down through successive gathers."""
    weights=[r.uniform(.3,1.6) for j in range(n)]
    step=(h-.02*(n-1))/sum(weights)
    notch=r.uniform(-.15,.35)
    pull=r.choice((-1,1))*r.uniform(.6,1.5)
    z=z0
    for j,v in enumerate(weights):
        strength=j/max(1,n-1)
        dx=scatter*(r.uniform(-.45,.45)+pull*strength)
        dy=scatter*(r.uniform(-1,1)+strength*.43)
        a=radians((r.uniform(-.45,.45)+pull*strength)*scatter*.42)
        def edge(u):
            return (8.+11*strength)*math.exp(-((u-notch)/.10)**2) if dent else 0
        def ring(offset,top):
            pairs=[(-.5,-.5),(notch-.14,-.5),(notch-.04,-.5),(notch,-.5),
                   (notch+.03,-.5),(notch+.135,-.5),(.5,-.5),(.5,.5),(-.5,.5)] if dent else [
                       (-.5,-.5),(-.25,-.5),(.27,-.5),(.5,-.5),(.5,.5),(-.5,.5)]
            ls=[]
            for u,v in pairs:
                x=u*(w-.6*top)
                y=v*d+(edge(u) if v<0 else 0)+r.uniform(-1.48,1.48)
                ls.append((x*cos(a)-y*sin(a)+dx,y*cos(a)+x*sin(a)+dy,offset))
            return ls
        g.loft([ring(z,0),ring(z+v*step,1)],r.choice(('Edge','Ivory','Grey','Edge','Buff')))
        z+=v*step+.02

def fanfold(g,r,i,w,d,h):
    """Continuous tractor stock. Two soft crease returns, with a full form
    on each panel. The free run is laid out in arc length from the fold."""
    moving=i==13
    # Positional samples through the folded stock in side view. The first
    # fold lies up at the back, second is almost flat against the packet.
    section=[(-.49,.40),(-.34,.42),(-.14,.48),(.04,.73),(.22,1.9),
             (.32,3.1),(.40,6.0),(.46,9.4),(.485,13.8),(.486,15.4),
             (.478,17.),(.44,17.9),(.34,16.6),(.13,10.),(-.08,6.7),
             (-.24,4.9),(-.35,4.5),(-.42,5.2),(-.44,6.9),(-.441,8.1)]
    back,hinge=9,len(section)-1
    across,along=20,20
    steps=hinge+along
    yaw=-4.8 if moving else 3.1
    strike=Matrix.Rotation(radians(yaw),3,'Z')
    grid=[]
    for j in range(across+1):
        u=j/across
        wing=2*u-1
        roll=2.8*wing*wing+1.6*sin(9*u)
        side=[]
        for n,(y,z) in enumerate(section):
            q=n/hinge
            lift=q*q*(roll+(2 if moving else -3)*wing)+curl(u,q,5.4)
            side.append(Vector(((u-.5)*w+3*q,y*d+wing*4*q,h+z+lift)))
        # The free leaf has a curl on just one end. Crosswise tension
        # flattens it on the other side. The last 60 mm fall back a little.
        for n in range(along):
            v=(n+.5)/along
            if moving:
                slope=3.7+6*(1-u)**2+32*(1-v)**4-25*v**3+5*sin(7*v+3*u)
                slope+=56*max(0,1-(u+1-v)/.54)**2
            else:
                slope=4.6+3.3*u+12*(1-v)**4-14*v**4+4*cos(6*v-3*u)
                slope+=29*max(0,1-(2-u-v)/.51)**2
            a=radians(slope)
            ds=.922*d/along
            side.append(side[-1]+Vector((.031*ds,cos(a)*ds,sin(a)*ds)))
        grid.append(side)

    def coords(u,v):
        return int(round(u*across)),int(round(v*steps))
    def paper_normal(u,v):
        j,n=coords(u,v)
        side=grid[j]
        tangent=side[min(steps,n+1)]-side[max(0,n-1)]
        return tuple(Vector((0,-tangent.z,tangent.y)).normalized()*.24)
    def map_sheet(u,v):
        j,n=coords(u,v)
        return tuple(grid[j][n])
    k=len(g.v)
    style=1 if moving else 6
    g.leaf(map_sheet,'Bond' if moving else 'Ledger',style,across,steps,t=paper_normal)
    stride=2*(across+1)
    for n in range(steps+1):
        # Print the return upside down on the hidden face.
        v=(section[n][0]+.49 if n<=back else .976*(hinge-n)/(hinge-back)
           if n<=hinge else (n-hinge)/along)
        for j in range(across+1):
            g.uv[k+stride*n+j]=forms.uv(style,j/across,v)

    if moving:
        # Flex around the crease, with the two edges answering the same
        # impulse a few frames apart. Each pose stores deltas in metres.
        g.air=[{},{}]
        # Hold the set in the first inch of paper. Integrate a changing
        # tangent along each fibre so the far corner cups into the draught
        # without stretching the printed rules as the leaf rises.
        for j,side in enumerate(grid):
            u=j/across
            delta=Vector((0,0,0))
            for n in range(hinge+1,steps+1):
                v=(n-hinge-.5)/along
                angle=(1.5+18*(1-u)**1.45)*(1-math.exp(-6*v))*(.59+.90*v)
                arm=side[n]-side[n-1]
                delta+=strike@(Matrix.Rotation(radians(angle),3,'X')@arm-arm)*.001
                for index in (k+stride*n+j,k+stride*n+j+across+1):
                    g.air[0][index]=delta*(1-u)
                    g.air[1][index]=delta*u
    g.rotate(k,yaw)

def air_return(ob,poses):
    """Baked, damped flex of the end of one fanfold in the gallery shot."""
    ob.shape_key_add(name='DESKS_Rest',from_mix=False)
    keys=ob.data.shape_keys
    keys.name='DESKS_LastFold'
    for lag,pose in enumerate(poses):
        bend=ob.shape_key_add(name=('DESKS_Draught','DESKS_Trail')[lag],from_mix=False)
        for n,vec in pose.items():
            bend.data[n].co+=vec
        for frame,value in ((-6,.20),(3,.065),(14,1.),(23,.12),
                            (30,.31),(40,.012),(45,.055),(50,0.)):
            bend.value=value
            bend.keyframe_insert(data_path='value',frame=frame+lag*3)
    act=keys.animation_data.action
    act.name='DESKS_AirReturn'
    for fc in act.fcurves:
        for k in fc.keyframe_points:
            k.interpolation='BEZIER'
            k.handle_left_type=k.handle_right_type='AUTO_CLAMPED'

def printout(g,r,i,h):
    fan=i in FANFOLDS
    w,d=((288,256) if fan else (r.choice((214,226,231,241)),r.choice((267,274,279))))
    if i in (2,6,10): w,d=257,219
    ragged_stack(g,r,w,d,h,r.randint(5,9),i in DENTED,scatter=4.3 if fan else (9.6 if i in (4,8,9,11,14) else 6.5))
    if fan:
        fanfold(g,r,i,w,d,h)
        return
    corner=r.uniform(4,10) + (3,7,14,10,19,1,0,26,12,0,15,24,0,29)[i-1]
    skew=i in SKEW
    clipped=i in CLIPPED
    # A slipped second sheet below the working copy.
    if skew:
        sign=-1 if i in (1,5,9,14) else 1
        g.sheet((sign*(8 if i==1 else 14),1,h+.02),(w,d),r.choice(PAPER),
                a=-sign*(5.5 if i==1 else 9.4),
                bend=lambda u,v: curl(u,v,.04),us=3,vs=3,t=.23)
    z=h+.30 if skew else h+.03
    # Several gathers spill away from a narrow pile on the supervisor's bay.
    if i in (6,12,14):
        for j in range(3):
            dx=(j-1)*16 if i!=12 else (1-j)*7
            g.sheet((dx,-6+j*1.7,z),(w-1,d-2),('Buff','Bond','Grey')[j],
                    7 if j==1 else None,a=12-9*j,us=2,vs=2,t=.42)
            z+=.46
    ang=0 if clipped else r.choice((-1,1))*r.uniform(1.,4.)
    dx=r.uniform(-3,3) if not skew else r.choice((7,-10))
    if i==14: dx,ang=30,-13
    elif i==6: dx,ang=-2,20
    elif i==12: dx,ang=17,-9
    elif i in (3,4,9): ang={3:-13,4:8,9:11}[i]
    elif i==8: dx=-14
    def wrinkle(u,v):
        # A bruised edge carries a shallow crease back into the leaf.
        a = 1-u if i in (3,4,5,8,14) else u
        nose=math.exp(-((u-.34)/.115)**2)*(1-v)**5 if i in DENTED else 0.
        return (curl(a,v,corner,.52)+curl(1-a,v,5.2,.31)+nose*8.5+
                1.76*sin(6*u+i)**2*(1-v)**4+v**5*(2*u-1)**2*(.14 if clipped else 6.2))
    page=(0,1,6,1,4,3,6,7,5,0,1,4,6,1)[i-1]
    color=('Ivory','Grey','Bond','Ledger','Buff','Ivory','Ledger','Bond',
           'Grey','Ivory','Ledger','Bond','Grey','Bond')[i-1]
    g.sheet((dx,2,z),(w,d),color,page,a=ang,bend=wrinkle,us=9,vs=8)
    if clipped:
        start=len(g.v)
        clip(g,z+.26)
        # Front lips sit 8 mm inside the actual edge, also on landscape sheets.
        g.rotate(start,ang,(dx,2+d*.5-139,0))

def chart(g,r,i):
    w,d=((347,221),(308,217),(361,219))[i-1]
    # Lower panels of the folded document, returned on the short edges.
    for j in range(3):
        g.block((-4*j,2-j*2,.36+j*.74),(w-11-j*3,d,.72),('Edge','Ivory','Ledger')[j],j*.55)
    # Creases across the printed grid, never a row of individual tiles.
    knots=[0,.085,.18,.264,.296,.302,.318,.41,.57,.632,.65,.67,.84,.96,1]
    if i==3:
        # A memory of the strong cross-fold, at one end still open by
        # about an inch. Compress the pleat in plan as the sheet rises.
        knots=[0,.045,.12,.18,.23,.28,.315,.333,.355,.38,.42,.47,.53,
               .58,.624,.65,.668,.68,.72,.785,.84,.91,.95,1]
        w-=22.
    def folds(u,v):
        if i==3:
            tent=43.*max(0.,1-abs(.333-u)/.154)**1.31*(.48+.52*v)
            lip=15.*math.exp(-abs(.668-u)*25.)
            return tent+lip*(1-.5*v)+3*(1-u)**5*(1-v)+curl(u,v,18)
        ridges=(21 if i==2 else 15)*math.exp(-abs(.30-u)*19)+10*math.exp(-abs(.65-u)*23)
        return ridges*(.65+.35*v)+7*(1-u)**10*(1-v)+curl(u,v,23 if i==2 else 14)
    g.sheet((0,0,2.26),(w,d),('Bond','Buff','Grey')[i-1],(6,5,4)[i-1],
            a=-1.36,bend=folds,us=knots,vs=7,t=.32)


# Binding and file stock ------------------------------------------------------
def tabs(g,r,x,d,h,index):
    """Staggered inserts peeping past the fore edge of the right-hand pages."""
    n=(5,4,6,3,6,5)[index-1]
    step=(d-28)/n
    flag=r.randrange(n) if index in FLAGGED else -1
    palette=('Manila','Buff','Slate','Kraft','Ledger','Ivory')
    for j in range(n):
        y=d*.5-13-(j+.5)*step+r.uniform(-6,6)
        z=3+h*(n-j)/(n+1)
        reach=r.uniform(17,26)
        mat=palette[(j+index)%6]
        g.rounded((x+reach*.5-3,y,z),(reach+8,step*.76,.76),mat,r=4,b=.18)
        if j==flag:
            # One loose paper marker with a small upward kick.
            g.sheet((x+16,y,z+.44),(44,step*.89),
                    ('Manila','Burgundy','Buff')[FLAGGED.index(index)],a=-11,
                    bend=lambda u,v: u**2*(14+7*v),us=6,vs=2,t=.42)

TURNED = {(4,1):('Bond',2), (5,1):('Ivory',7), (8,-1):('Bond',2)}
LEAF_GRID = (32,14)

def turned_page(g,i,s,w,x0,page):
    """One turned-up corner. Trace the sheet from the binding at fixed
    intervals along the stock. The outer ends curl to different radii."""
    nx,ny=LEAF_GRID
    step=w/nx
    grid=[]
    for j in range(ny+1):
        v=j/ny
        line=[]
        run=rise=0
        for k in range(nx+1):
            q=k/nx
            if k:
                a=q-.5/nx
                if i==8:
                    # One corner springs back towards the binding.
                    angle=(47+63*v**2)*max(0,(a-.44)/.56)**1.46
                elif i==5:
                    # A shallow arch beside the punched margin.
                    t=min(1,a/(.68+.16*v))
                    angle=(10+22*v*v)*sin(t*tau)
                else:
                    angle=(13+53*v**3)*max(0,(a-.57)/.43)
                run+=step*cos(radians(angle))
                rise+=step*sin(radians(angle))
            x,y,z=page(run/w if s>0 else 1-run/w,v)
            line.append((s*(x0+run),y,z+.73+rise))
        grid.append(line if s>0 else line[::-1])
    def position(u,v):
        return grid[round(ny*v)][round(nx*u)]
    color,style=TURNED[i,s]
    g.leaf(position,color,style,us=nx,vs=ny,t=.26)

def binder(g,r,i):
    slim=i in (2,7)
    w,d=((204,263) if i in (1,3,7) else (216,279))
    mat=('Green','Burgundy','Slate','Ink','Burgundy','Taupe','Green','Ink')[i-1]
    spine=34 if slim else (40 if i%3 else 46)
    root=spine*.5
    # Boards and metal lever rail. Creased bookcloth is visible at the hinges.
    for s in (-1,1):
        g.rounded((s*(root+w*.5+6),0,1.45),(w+9,d+16,2.9),mat,r=6,b=.81,steps=3)
    g.rounded((0,0,1.34),(spine-1,d+16,2.68),mat,r=2,b=.70)
    if i<=WEAR['Hinge']:
        for s in (-1,1):
            def hinge(u,v):
                return (s*root+13*(u-.5), (d+16)*(v-.5),
                    3.62+1.22*sin(61*v+12*u)*sin(pi*u)**2 + 1.38*sin(22*v+3*u)**2)
            g.leaf(hinge,'Spine' if i in (2,4,5) else mat,us=4,vs=22,t=.51)
    g.rounded((0,0,4.4),(21,d-8,3.2),'Graphite' if i in (2,4,7) else 'Tin',r=5,b=1.26)
    g.rounded((0,0,6.4),(2.1,d-17,1),'Graphite',r=.68,b=.33)
    for s in (-1,1):
        g.rounded((0,s*(d/2-4),6.3),(16,14,4.45),'Tin',r=3,b=1.4)
    ring=13.3 if slim else (14.8 if i==5 else 17.2)
    for y in (-108,0,108):
        # Paired nickel half rings meeting at a fine seam. The shoulders
        # stay nearly vertical as they pass through the punched margins.
        for side in (-1,1):
            g.tube([(side*ring*u,y,4.35+ring*v) for u,v in
                    ((.32,0),(.74,.13),(.94,.36),(1.,.6),(1.,1.34),
                     (.97,1.52),(.89,1.72),(.72,1.87),(.56,1.94),
                     (.37,1.98),(.005,2.))],2.32,'Nickel',10)
    total=r.uniform(19,24) if slim else r.uniform(22,33)
    left=total*(.20,.69,.31,.57,.76,.47,.25,.61)[i-1]
    for s,h in [(-1,left),(1,total-left)]:
        x0=ring-8.6
        # The sheets emerge curved from a slightly fanned, bound stack.
        offset=s*(x0+w/2)
        first=len(g.v)
        ragged_stack(g,r,w-5,d-3,h,n=6,scatter=3.35,z0=3.12)
        for n in range(first,len(g.v)):
            x,y,z=g.v[n]
            g.v[n]=(x+offset,y,z)
        if i in TABBED and s==1:
            tabs(g,r,x0+w,d,h,TABBED.index(i)+1)
        flex=(.65,1.,.15,1.2,1.45,.60,1.08,.44)[i-1]
        rise=min(11,2.+.35*ring+max(0,13-h)*.47)
        skew=(1.7,-6.,-2.,4.4,-3.,-2.,-8.,3.3)[i-1]
        def page(u,v):
            q=u if s==1 else 1-u
            # The bound edge stays punched on the rings. The sheets spread
            # open as the board relaxes and one or two corners stand proud.
            z=3.76+h+rise*(1-q)**5
            bow=sin(q*pi)**2*(1-v)**3
            if i==7 and s==1:
                z+=max(0.,1-abs(q-.63)/.28)**1.4*(.6+v)*8
            z+=flex*curl(q,v,10 if slim else 17,.54)+curl(q,1-v,7,.34)
            z+=1.1*sin(9*v+i)**2*q**4+bow*(7 if slim else 12)
            if slim: z=min(z,32.8)
            return (s*(x0+w*q),d*(v-.5)+q*skew*s,z)
        style=((15,3),(0,4),(3,7),(4,5),(2,3),(6,3),(15,7),(1,4))[i-1][int(s==1)]
        paper=(('Ivory','Ledger'),('Grey','Ivory'),('Bond','Buff'),('Ivory','Bond'),
               ('Ledger','Grey'),('Bond','Ivory'),('Grey','Ivory'),('Ledger','Grey'))[i-1][int(s==1)]
        # Match tessellation across the two sides of the narrow gap.
        grid=LEAF_GRID if (i,s) in TURNED else ((0,.042,.092,.185,.34,.61,.78,.89,.955,1),8)
        g.leaf(page,paper,style,*grid,t=.30)
        if (i,s) in TURNED:
            turned_page(g,i,s,w,x0,page)
        if s==-1 and i in (2,7):
            # A cut-down worksheet temporarily filed on the wrong side
            # of the punched margin. Its outer corner peels off the paper.
            def loose_index(u,v):
                a=radians(-16 if i==2 else 23)
                dx=(u-.5)*(135 if i==7 else 121)
                dy=(v-.5)*(176 if i==2 else 155)
                x=-.56*w-x0+cos(a)*dx-sin(a)*dy
                y=6+sin(a)*dx+cos(a)*dy
                q=(-x-x0)/w
                z=page(1-q,(y+q*skew)/d+.5)[2]
                return (x,y,min(33.7,z+.41+.92*(2*v-1)**2+curl(1-u,v,15,.72)))
            g.leaf(loose_index,'Ivory' if i==2 else 'Ledger',
                   7 if i==2 else 6,us=9,vs=10,t=.29)
        if i==6 and s==1:
            # An inserted divider, the loose outward corner curling off
            # the printed page. Visible from the aisle.
            def divider(u,v):
                x=41+170*u+15*v
                y=-109+170*v-17*u
                q=(x-x0)/w
                zz=page(q,(y+q*2.)/d+.5)[2]
                return (x,y,zz+1.12+curl(u,1-v,33,.72))
            g.leaf(divider,'Buff',15,us=10,vs=7,t=.44)

def volume(g,r,i,h,lift=0):
    """Case-bound manuals, a replacement and two pocket checklists."""
    w,d={1:(188,250),3:(159,207),4:(215,276),5:(214,277),6:(221,291),7:(158,213),
         9:(248,300),10:(192,252),11:(171,228),12:(243,305),13:(188,244)}.get(i,(212,277))
    mat=('Slate','Burgundy','Green','Ink','Manila','Taupe','Slate',
         'Green','Ink','Green','Slate','Ink','Taupe')[i-1]
    cover=1.5 if i in (5,7,11) else 2.8
    clearance=.46 if i==10 else .25
    ragged_stack(g,r,w-6,d-4,h-cover*2-clearance,n=7,scatter=2.1,z0=cover+.13)
    x=-.5*w-3
    for z in (cover*.5,h-cover*.5):
        g.rounded((3,0,z),(w+5,d+10,cover),mat,r=3.5,b=.67,steps=3)
    # A hollow, rolled cloth spine. Fraying concentrated at the ends,
    # where fingers lever the book off its shelf.
    g.rounded((x,0,h*.5),(10,d+9,h),mat,r=3.9,b=3.35,steps=4)
    g.rounded((x+8,0,h-.56),(3.5,d+7,1.44),'Kraft' if i==5 else 'Spine',r=1.24,b=.40)
    if i in (3,9):
        # Stretched file elastic catching the fore edge of the cover.
        u=.33*w
        g.block((u,0,h+.38),(6,d+10,.76),'Kraft',-2)
        for s in (-1,1):
            g.block((u+s*d*.01745,s*(d*.5+5.05),h*.5+.33),(6,.75,h+.55),'Kraft')
    if i in RUBBED:
        # Worn through the dye in two places on the crest and one on the
        # hinge side. Vary the reach of wear into the flat of the cover.
        rr=Random(8137+i)
        for sign in (-1,1):
            start=rr.uniform(6,18)
            span=rr.uniform(36,71)
            def scuff(u,v):
                t=v if sign==1 else 1-v
                bite=2.4+9.1*t**2+2.2*sin(13*t+i)**2
                return (x+11+bite*u,sign*(d/2-start-span*(1-t)),h+.078)
            g.leaf(scuff,'Duck' if i!=6 else 'Cotton',us=1,vs=12,t=.069)
        for sign in (-1,1):
            for j in range(3):
                y=sign*(d*.5-r.uniform(10,36))
                length=r.uniform(13,30)
                g.sheet((x+.68+j*1.13,y,h+.03),(r.uniform(.86,2.1),length),
                        'Spine' if j!=1 else 'Kraft',a=r.uniform(-3,2),us=1,vs=2,t=.09)
        # Worn strip along the convex case spine.
        g.leaf(lambda u,v:(x-5.10,d*(.5-u),h*(.16+.30*v+.095*sin(22*u+.15*v))),
               'Cotton' if i in (6,9,12) else 'Spine',us=19,vs=1,t=(-.20,0,0))
    if i in (1,2,6,9,10,12):
        # Long paper label facing outward when the book is put down sideways.
        g.leaf(lambda u,v:(x-5.28,d*(.18-u*.45),h*(.19+.62*v)),
               'Ivory',8+i%4,1,1,t=(-.17,0,0))
    if i in (2,3,4,7,9,10,11,13):
        g.sheet((r.uniform(-9,12),d*r.uniform(.12,.29),h+.06),
                (w*r.uniform(.48,.69),r.uniform(32,46)),
                r.choice(('Ivory','Buff','Grey')),8+(i%4),a=r.uniform(-3,3),
                bend=lambda u,v:curl(1-u,1-v,5.6 if i in (4,11,13) else .52,.42),
                us=7,vs=3,t=.24)
    if i==9:
        # A printout trapped between the FAO manuals, relaxing over the
        # short end of the lower one. Lay out its droop by arc length.
        run=np.linspace(0,1,33)
        slope=np.sin(pi*np.clip((run[:-1]+1/64-.48)/.48,0,1))**1.5
        dz=np.r_[0,np.cumsum(slope*(h+.705+.84)/sum(slope))]
        dy=np.r_[0,np.cumsum(np.sqrt((280/32)**2-np.diff(dz)**2))]
        def over_edge(u,v):
            n=round(u*32)
            return (-110+196*v+23*u,-24-dy[n],
                    h+1.18-dz[n]+curl(u,v,13,.37)+5*v**4*max(0,2*u-1)**3)
        g.leaf(over_edge,'Bond',1,us=32,vs=12,t=.31)
    if i==10:
        # An extra routing copy stuck inside the PAO manual. Its free end
        # spills left across the underlying papers, bent down by its weight.
        def tipped(u,v):
            run=max(0.,v-.24)/.76
            x=150*(u-.5)+run*28
            y=d*.5-42+193*v
            z=h-cover-.04-25*run**2*(3-2*run)+curl(u,1-v,15,.54)
            return (x,y,z)
        g.leaf(tipped,'Ivory',2,us=9,vs=12,t=.24)
    if i==REPLACEMENT:
        for sign in (-1,1):
            g.rounded((x+12,sign*(d*.5-17),h+.21),(28,31,.42),'Kraft',r=1,b=.13)
            g.spin([(3,h+.43),(3.2,h+.88),(2.3,h+1.38)],'Tin',12,x+16,sign*(d*.5-17))
    if i==13:
        # The loose end of a carbon copy droops across the fore edge of
        # the upper manual, just catching the edge of the book below.
        def enclosed(u,v):
            dx=max(0.,u-.339)/.661
            h0=19.-15.8*(dx*dx*(3-2*dx))
            return (54+116*u-5*v,125*(v-.5)-24+21*u,
                    h0+curl(u,v,15,.55)+2*sin(v*8)**2*dx)
        g.leaf(enclosed,'Grey',3,us=14,vs=6,t=.28)
    if i in (REPLACEMENT,11):
        # Two frayed strips of repair cloth folded over a split front lip.
        width=33 if i==11 else 46
        def bound(u,v):
            n=round(8*v)
            y,z=((.39,1.3),(.41,h*.58),(.39,h-1.),(.34,h+.11),(-.56,h+.42),
                 (-3,h+.47),(-11,h+.42),(-21,h+.42),(-32,h+.41))[n]
            # Walk up the front of the book then back onto its cover.
            return (w*.18+(u-.5)*width+3*v,-d*.5-5-y+(1.42*sin(14*u) if n==8 else 0),z)
        def thickness(u,v):
            t=min(1,max(0,(8*v-2)/2))
            return (0,-.34*cos(pi*.5*t),.34*sin(pi*.5*t))
        g.leaf(bound,'Duck' if i==REPLACEMENT else 'Welt',us=9,vs=8,t=thickness)
    if lift:
        g.v=[(x,y,z+lift) for x,y,z in g.v]

def folder(g,r,i,count):
    """Top-load paper files stacked by their semicircular tabs. A single
    closed one at CAPCOM. Thin covers are taped into the central crease."""
    for j in range(count):
        first=len(g.v)
        mat='Kraft' if count==1 else (('Green','Manila'),('Manila','Kraft'),
                                     ('Slate','Kraft','Manila'))[i-1][j]
        z=j*6.74
        g.rounded((0,0,z+.42),(304,234,.84),mat,r=4.5,b=.18,steps=3)
        xtab=(-84,81,-4)[(i+j)%3]
        g.rounded((xtab,118,z+.40),(99,18,.78),mat,r=6,b=.16,steps=3)
        g.sheet((xtab,122,z+.84),(68,8.1),'Buff',a=.66,us=1,vs=1,t=.21)
        last=count==3 and j==2
        if last:
            # A second copy pushed back into the file at an angle.
            g.block((3,1,z+3.18),(281,218,4.53),'Edge',1.6)
            def insert(u,v):
                x=187-289*u+24*v
                tail=max(0,(x-155)/56)
                return x,114-184*v-44*u,z+5.76-4.96*tail**2+7.8*(1-v)**5*tail**3
            g.leaf(insert,'Ivory',3,us=32,vs=8,t=.23)
        else:
            g.block((3,1,z+3.34),(281,218,4.88),'Edge',1.6)
        def cover(u,v):
            curl=(.4 if j<count-1 else 4.6)*u**11*v**3
            if last:
                curl+=11.4*u**4*(1-v)**2+3.3*sin(5*v)**2*u**6
                # A folded corner and the short crease behind it, on
                # the edge facing out of the supervisor's pile.
                curl+=12.7*max(0.,1-(u+1-v)/.49)**2
                curl+=2.8*math.exp(-((u+1-v-.36)/.081)**2)
            elif count>1 and j==count-1:
                curl+=(15 if i==2 else 11)*max(0,(u-v-.36)/.64)**2
            if j==count-1: curl+=2.7*sin(5*u)**2*(1-v)**4
            return (303*(u-.5),232*(v-.5),z+6.25+.39*(1-v)**8+curl)
        g.leaf(cover,mat,us=14 if last else 9,vs=9 if last else 6,t=.42)
        if last:
            # Bond the label to the cover at matching knots. The file was
            # set down almost backwards, the label reads from the chair.
            def label(u,v):
                x,y,h=cover((11-5*u)/14,(3-2*v)/9)
                return x,y,h+.24
            g.leaf(label,'Ivory',8,us=5,vs=2,t=.20)
        g.rounded((-150,0,z+3.25),(5,231,6.43),mat,r=2.3,b=1.7)
        a=0 if count==1 else (-12,3,16)[j]
        g.rotate(first,a,((j-(count-1)*.5)*57,8*j-5,0))
    if count==3:
        # A long form caught under the files at MGR. The left end is
        # pinched flat. The leading edge curls back on itself where
        # it has been rolled. Integrate the turn at fixed arc length.
        g.v=[(x,y,z+.36) for x,y,z in g.v]
        start=len(g.v)
        lines=[]
        for j in range(13):
            v=j/12
            x,z=138.,.31
            line=[]
            for n in range(41):
                u=n/40
                run=max(0.,(u-.025/2-.80)/.20)
                a=radians((11+82*(1-v)**1.9)*run**2)
                if n:
                    x+=9*cos(a)
                    z+=9*sin(a)
                drop=min(1,max(0,(u-.668)/.135))
                bow=(10.8-9.6*v)*sin(pi*min(1,max(0,(u-.36)/.32)))**2
                h=z-.568*drop**2*(3-2*drop)+bow
                line.append(((x,217*(v-.5)-19,h),(-.25*sin(a),0,.25*cos(a))))
            lines.append(line)
        def spread(u,v):
            return lines[round(12*v)][round(40*u)][0]
        def thickness(u,v):
            return lines[round(12*v)][round(40*u)][1]
        g.leaf(spread,'Ledger',7,40,12,t=thickness)
        # The file has its tab towards the chair.
        g.rotate(start,213)


def strike(g,r,i,z):
    """Short crossed-out graphite tick on four chart pads."""
    x=r.uniform(-26,39)
    y=r.uniform(-26,46)
    # A wax pencil retracing a rejected check. No list or numbers.
    for dx,dy in ((38,26),(47,-21)):
        g.tube([(x+dx*(u-.5),y+dy*(u-.5)+r.uniform(-1.12,1.12),z+.22)
                for u in (0,.15,.33,.55,.78,.88,1)],1.12,'Graphite',4)
    g.tube([(x-13,y+6,z+.21),(x-8,y-6,z+.21),(x+10,y+18,z+.21)],.95,'Lead',4)

def pad(g,r,i):
    h=4.3 if i in (2,4) else 3.42
    paper=(5.,3.5,6.8,10.,7.)[i-1]
    g.rounded((0,0,h*.5),(238,309,h),('Kraft','Slate','Spine','Burgundy','Green')[i-1],
              r=7,b=1.1,steps=3)
    start=len(g.v)
    ragged_stack(g,r,211,271,paper,5,scatter=2,z0=h+.03)
    g.rotate(start,0,(0,-7,0))
    z=h+paper+.1
    if i in (2,4,5):
        # A carbon copy retained in the jaws of the clip. The letter-size
        # pages pivot under its pressure bar as the free corners slip.
        g.sheet((-6,-7,z),(214,277),'Buff' if i==4 else 'Grey',a=-2.3,
                us=2,vs=2,t=.2)
        z+=.24
    def folded(u,v):
        return (curl(u,v,(8,23,9,26,12)[i-1],.56) + curl(1-u,v,(3,4,8,5,29)[i-1],.49)
                +2.6*max(0,v-.8)**2*sin(7*u)**2)
    slip=(.8,5.4,-2.6,4.8,6.9)[i-1]
    g.sheet((130*sin(radians(slip)),-7,z),(214,277),('Ivory','Bond','Grey','Bond','Ivory')[i-1],
            (4,2,0,7,5)[i-1],a=slip,bend=folded,us=9,vs=9)
    if i in STRUCK_PADS: strike(g,r,i,z+.26)
    # Folded spring pressing the top inch of the chart.
    g.rounded((0,140,h+1.2),(86,19,2.34),'Tin',r=5,b=.66)
    grip='Graphite' if i in (2,4,5) else 'Tin'
    g.rounded((0,125,z+1.25),(105,26,1.9),grip,r=4,b=.56)
    g.rounded((0,114,z+2.92),(102,6,2.2),'Tin',r=2,b=.78)
    for side in (-1,1):
        g.spin([(3.5,h+2.4),(3.44,h+3.1),(2,h+3.73)],'Graphite',10,side*34,142)
        g.tube([(side*40,136,h+2),(side*40,136,z+5),(side*37,133,z+8),
                (side*31,122,z+8),(side*26,117,z+3)],1.6,'Tin')
    g.tube([(-42,132,z+4),(42,132,z+4)],3.4,'Tin',12)
    g.tube([(-30,134,z+6),(-21,147,z+14),(-17,148,z+14),
            (17,148,z+14),(21,147,z+14),(30,134,z+6)],1.51,'Tin',8)

def strip(g,r,i):
    """A narrow log, a short conversion card and the cut end of a printout.
    All three start flush on the inactive inserts. The free end takes a
    different set in each. Thickness here follows the bend of the paper."""
    w=(71,131,103)[i-1]
    length=(245,189,262)[i-1]
    nx,ny=12,40
    grid={}
    for j in range(nx+1):
        u=j/nx
        z=length/2
        y=-.34
        for n in range(ny+1):
            q=n/ny
            if i==1:
                angle=9*q**3+(18+51*u**3)*q**7
            elif i==2:
                angle=(6+21*(1-u)**2)*q**3+23*math.exp(-((q-.65)/.11)**2)
            else:
                # Rolled stock, with one side of the cut a little dog-eared.
                angle=(44+105*(1-u)**2)*q**6+15*math.exp(-((q-.55)/.16)**2)
            a=radians(angle)
            if n:
                y-=sin(a)*length/ny
                z-=cos(a)*length/ny
            x=(u-.5)*w+(5.6 if i==3 else -1.8)*sin(pi*q)**2
            if i==3: x+=13.1*q**4*(1-u)**2
            jag=(.91*sin(31*u)+.31*cos(17*u)) if n==ny and i==3 else 0
            grid[j,ny-n]=((x,y,z+jag),(0,-.29*cos(a),.29*sin(a)))
    def paper(u,v):
        return grid[round(nx*u),round(ny*v)][0]
    def normal(u,v):
        return grid[round(nx*u),round(ny*v)][1]
    g.leaf(paper,('Ledger','Ivory','Bond')[i-1],11+i,us=nx,vs=ny,t=normal)
    for s in (-1,1):
        x=s*(.27,.34,.31)[i-1]*w
        wide=(20,26,22)[i-1]+s*3
        overlap=(21,16,27)[i-1]+s*3
        run=overlap+(18,23,15)[i-1]
        lean=r.uniform(-12,11)+(17 if s==1 and i==3 else -4)
        def patch(u,v):
            # The cellophane crosses paper to metal and peels at one corner.
            y=-.16-.36*min(1.,max(0.,(overlap+1.2-run*v)/.85))
            corner=u if s>0 else 1.-u
            y-=.025*sin(14*u)+(8+s*i)*v**7*(.25+.75*corner)
            return (x+(u-.5)*wide+lean*(v-.5),y,length*.5-overlap+run*v+(1.63*sin(u*23)+1.8*sin(u*4))*v**4)
        edge=overlap/run
        g.leaf(patch,'Tape',us=9,vs=(0,.62*edge,edge-.03,edge,edge+.04,.82,.91,1.),t=(0,-.12,0))

def pencils(g,r,i):
    """Painted hex cedar. One sharpened harder than its partner. Each sits
    on a flat and the slightly wider end of its ferrule."""
    for side in (-1,1):
        k=len(g.v)
        length=r.uniform(135,179)
        end=length*.5
        nib=r.uniform(13,21)
        paint=('Pencil','Pencil','Green','Pencil','Burgundy')[i-1] if side<0 else (
                'Slate','Lead','Pencil','Ink','Pencil')[i-1]
        def rail(rings,mat,n=6,polish=False):
            g.loft([[(x,rad*cos(tau*j/n),rad*sin(tau*j/n)+3.27+
                     .53*(x+end-nib)/(length-15-nib)) for j in range(n)]
                     for x,rad in rings],mat,polish)
        rail([(-end,.23),(-end+4,1.18)],'Lead',8)
        rail([(-end+4,1.20),(-end+nib,3.776)],'Manila',6)
        rail([(-end+nib,3.776),(end-16,3.776)],paint)
        rail([(end-16,3.77),(end-15,3.794),(end-14,3.65),(end-13,3.72),
              (end-12,3.68),(end-7,3.7),(end-6,3.79),(end-5,3.36)],'Tin',12,True)
        rail([(end-5,3.32),(end-1.1,3.24),(end,2.42)],'Eraser',12,True)
        if i==5:
            g.rotate(k,23 if side==1 else 170,(side*17,side*29,0))
        else:
            g.rotate(k,(180 if side==1 and i!=3 else 0)+side*r.uniform(2,8.1),
                     (r.uniform(-14,14),side*r.uniform(14,19),0))

def flip(g,r,i):
    """Spiral checklist. The last half inch turned back at a diagonal."""
    w,d=((132,192),(119,184),(141,211),(139,193))[i-1]
    g.rounded((0,0,.9),(w+9,d+8,1.8),CLOTH[i%5],r=4,b=.40)
    h=(8,5,13,9)[i-1]
    ragged_stack(g,r,w-2,d-2,h,4,scatter=1.6,z0=1.90)
    z=h+2.04
    size=(22,34,39,37)[i-1]
    def leaf(u,v):
        rise=max(0,size-w*(1-u))
        return (w*(u-.5),d*(v-.5)+rise*(1-v),z+.29+.45*(1-v)**5+curl(1-u,v,13 if i==4 else 7,.52))
    g.leaf(leaf,('Buff','Grey','Ivory','Ledger')[i-1],(0,15,2,2)[i-1],
            us=(0,.16,.39,.65,1-size/w,.89,1.),vs=6,t=.29)
    # Folded triangular tip rising off the face.
    a,b=w*.5,-d*.5
    g.loft([[(a-size,b,z+.85+t),(a,b+size,z+.85+t),(a-size+3,b+size-2,z+9+t)]
            for t in (0,.3)],'Buff' if i%2==0 else 'Ivory')
    for n in range(10):
        x=(n-4.5)*(w/10.9)
        y=d*.5-4
        cr=4.4+.5*h
        g.spin([(2.4,z+.32),(2.4,z+.55)],'Spine',8,x,y-3)
        g.tube([(x+3*t,y+3+7.6*cos(t*tau),cr+1+cr*sin(t*tau))
                for t in [j/13 for j in range(14)]],.84,'Tin',6)

# Drinks and glass -----------------------------------------------------------
def old_ring(g,r,radius,x,y,heavy=True):
    """Only the broken outer edge of a coffee stain, beside the new position."""
    # Old coffee collects at the low side of the foot. Leave a clean arc
    # facing the hand and a wide, paired tide line around the puddled side.
    mat='Ring' if heavy else 'Tea'
    phase=r.uniform(0,tau)
    for start,end in ((.0,1.35),(1.57,2.27),(3.,5.6),(5.74,5.89)):
        inn,out=[],[]
        for v in np.linspace(start,end,1+int((end-start)*9)):
            angle=v+phase
            rr=radius+r.uniform(-.33,.45)+.61*cos(7*angle)
            thickness=1.14+4.9*(.5+.5*sin(v*3.2))*r.uniform(.45,1.28)
            for path,rad in ((inn,rr-thickness),(out,rr+.34*thickness)):
                path.append((x+rad*cos(angle),y+rad*sin(angle),.05))
        g.skin(g.verts(out),g.verts(inn),mat,closed=False)
    for s in (-1,1):
        rr=r.uniform(1.6,3.5)
        g.spin([(rr,.045),(rr*.8,.07)],mat,9,x+radius+s*4,y+s*11)

def coffee(g,r,i):
    """Diner china and stoneware. Return the light in a rounded drinking lip,
    a thumb-worn handle and a little rise of liquid against the inner wall."""
    h=(89,78,83,96,85,76)[i-1]
    rim=(41,43,39,41,41,45)[i-1]
    foot=(29,26,30,33,28,30)[i-1]
    mat=('Glaze','Milk','Clay','GlazeTan','Clay','Glaze')[i-1]
    low=rim-(3 if i in (1,3,4) else 8)
    wall=rim-5.4
    profile=[(foot-4,3.3),(foot-3,.58),(foot-2,.0),(foot,.0),(foot+2,2.3),
             (foot+2.5,5),(low,15),(rim-1.7,h*.70),(rim-.4,h-10),
             (rim,h-4),(rim-.15,h-1.8),(rim-1.15,h-.5),(rim-2.6,h),
             (rim-4,h-.52),(rim-5.1,h-1.57),(wall,h-4.5),(low-5,17),
             (foot-4,10.8),(foot-8,10)]
    g.spin(profile,mat,40)
    # A different slip glaze exposed at the rim. Slip catches reflected
    # light from the nearest tube and separates the mug from the laminate.
    if i in (3,4,5):
        idx=g.slots.setdefault('Rolled',len(g.slots))
        for n in range(1+40*9,1+40*16): g.m[n]=idx
        if i==5:
            # Dark dipped slip below the cream lip at the Flight end.
            idx=g.slots.setdefault('GlazeTan',len(g.slots))
            for n in range(1+40*4,1+40*7): g.m[n]=idx
    if i in (1,4,5,6):
        g.spin([(rim-1.0,h-17),(rim-.32,h-10),(rim-.26,h-8)],'TeaGreen',40,cap=False)
    s=(.78,.72,.64,.82,.865,.91)[i-1]*h
    rr=low-5+(wall-(low-5))*(s-17)/(h-4.5-17)
    g.spin([(rr+.09,s+1.32),(rr-.40,s+.56),(rr-1.52,s+.1),
            (rr-3.3,s),(rr*.64,s-.04)],'Coffee',40,cap=False)
    g.face(range(len(g.v)-40,len(g.v)),'Coffee')
    grip=[(low-2,0,.24*h),(low+5,0,.24*h),(rim+13,0,.27*h),(rim+20,0,.35*h),
          (rim+24,0,.46*h),(rim+25,0,.57*h),(rim+24,0,.67*h),
          (rim+20,0,.753*h),(rim+14,0,.792*h),(rim+8,0,.81*h),
          (rim+2,0,.81*h),(rim-3,0,.80*h)]
    g.tube(grip,(8.7,8.4,7.15,6.5,6.12,6.23,6.43,6.52,6.64,7.2,8.1,8.35),mat,12)
    if i not in (1,3):
        dx,dy={2:(-82,-79),4:(59,88),5:(-53,-104),6:(-45,96)}[i]
        a=radians(-PLAN['Coffee'][i-1][4])
        old_ring(g,r,foot,dx*cos(a)-dy*sin(a),dx*sin(a)+dy*cos(a),i in RINGED)

def cup(g,r,i):
    """Plain waxed paper cups. One crushed at the foot, one on its side."""
    top=(38,36,38,41,40)[i-1]
    base_r=top-11
    h=(103,89,90,98,97)[i-1]
    profile=[(base_r-1,5),(base_r-1,1.2),(base_r-.8,.1),(base_r,0),
             (base_r+.25,.5),(base_r+.53,4),(top-2,h-6),
             (top-2,h-3.4),(top-.65,h-3.2),(top,h-2.26),(top,h-1.16),
             (top-.45,h-.46),(top-1.2,h),(top-2,h-.1),(top-2.7,h-.74),
             (top-2.95,h-1.89),(top-2.6,h-4.3),(base_r-.37,5.4)]
    def make(p):
        x,y,z=p
        phase=math.atan2(y,x)
        u=z/h
        # Tiny crease squeezing one side, eased with distance from the base.
        dent=(.22 if i==2 else .059)*max(0,cos(phase-2.2))**9*(1-u)**3
        if i==2:
            # Thumbed in on one side of the lip of the discarded cup.
            pinch=max(0,cos(phase+1.6))**6*u**3
            dent+=.27*pinch
            z-=8*pinch
        if i==4:
            pinch=max(0,cos(phase-1.99))**9*u**4
            dent+=.38*pinch
            z-=15*pinch
        return (x*(1-dent-.033*u),y*(1-dent+.035*u),z)
    g.spin(profile,'Cup',36)
    idx=g.slots.setdefault('Rolled',len(g.slots))
    for j in range(1+36*7,1+36*16): g.m[j]=idx
    if i==4:
        # The thin wax along the rolled rim still picks up the light
        # while the final half inch of the inner wall has dried dark.
        idx=g.slots.setdefault('Pale',len(g.slots))
        for j in range(1+36*16,1+36*17): g.m[j]=idx
        # Discarded cup. The dregs dried before it was knocked over.
        g.spin([(base_r+.89,17),(base_r+1.38,22),(base_r+1.56,26)],
               'Tea',36,cap=False)
    if i in (1,5):
        # Cups at opposite ends of the three chairs. The shaded paper
        # lining and the meniscus separate the rim from the upright.
        lining=g.slots.setdefault('Spine' if i==1 else 'Tea',len(g.slots))
        for j in range(1+36*16,1+36*17): g.m[j]=lining
        level=h-(10 if i==1 else 8.7)
        rr=(base_r-.37)+(top-2.6-base_r+.37)*(level-5.4)/(h-9.7)
        g.spin([(rr+.10,level+1.6),(rr-.60,level+.34),(rr-2,level),
                (rr*.52,level-.04)],'Coffee',36,cap=False)
        g.face(range(len(g.v)-36,len(g.v)),'Coffee')
        if i==5:
            # A line of heavier stock below the lip.
            g.spin([(top-2.9,h-22),(top-2.26,h-15),(top-1.9,h-12)],
                   'Pale',36,cap=False)
    g.v=[make(p) for p in g.v]
    # Overlapped waxed seam.
    g.leaf(lambda u,v:make(((base_r+.83+(top-2.39-base_r)*v)*cos(.16*u),
                            (base_r+.83+(top-2.39-base_r)*v)*sin(.16*u),
                            4+v*(h-9))),'Bond',us=2,vs=3,t=(.32,0,0))
    if i in TIPPED:
        if i==4:
            # Lay it down on the common tangent of the foot and the rolled rim.
            g.rotate(0,90-math.degrees(math.atan((top*.967-base_r)/(h-1.6))),
                     (-h*.5,0,0),'Y')
        else:
            # Squashed base of an empty cup.
            g.rotate(0,15,axis='Y')
            g.v=[(x,y,float(np.logaddexp(0,z))) for x,y,z in g.v]
        low=min(z for x,y,z in g.v)
        g.v=[(x,y,z-low) for x,y,z in g.v]

def butt(g,x,y,angle,run,flat):
    # Crushed cork, torn paper and a dark extinguished end. All are cold.
    k=len(g.v)
    radius=4.2
    def band(profile,mat):
        g.loft([[(d,rad*cos(tau*j/9),
                rad*(1-flat)*sin(tau*j/9)+radius*(1-flat))
                for j in range(9)] for d,rad in profile],mat,True)
    band([(-run*.5,3.84),(12-run*.5,radius)],'Cork')
    band([(12-run*.5,4.0),(run*.5-6,radius),(run*.5-3,3.73)],'Bond')
    band([(run*.5-3,3.82),(run*.5-.8,4.34),(run*.5,3.29)],'Carbon')
    g.rotate(k,angle,(x,y,9.99))

def glass(g,r,i):
    """Fluted press glass with four rests ground through the thick rim."""
    radius=(47,51,61)[i-1]
    h=(33,39,38)[i-1]
    profile=[(radius-21,2.35,0),(radius-17,1,0),(radius-16,0,0),
             (radius-11,0,0),(radius-8,1.22,.65),(radius-6,3.7,1),
             (radius-1.25,h-8,1),(radius,h-3,.33),(radius-.79,h-1,0),
             (radius-3,h,0),(radius-8.5,h,0),(radius-11,h-1.2,0),
             (radius-12,h-3,0),(radius-17,12,0),(radius-20,9.9,0)]
    n=96
    def point(j,rad,z,flute):
        a=tau*j/n
        rad-=flute*(1.38+1.38*cos(24*a))
        notch=10*max(0,cos(4*a))**4*max(0,(z-12)/(h-12))
        return (rad*cos(a),rad*sin(a),z-notch)
    g.loft([[point(j,*v) for j in range(n)] for v in profile],'Bottle',True)
    # Diffuse damage on the foot and its first bevel. The tall, clear
    # walls refract the worn band into the scallops at the base.
    idx=g.slots.setdefault('Pale',len(g.slots))
    for j in range(1+2*n,1+4*n):
        g.m[j]=idx
    edge=g.slots.setdefault('GroundLip',len(g.slots))
    for j in range(n):
        ground=cos(tau*4*(j-.5)/n)>.892
        for k in (range(7,12) if ground else (8,10)):
            g.m[1+k*n+j]=edge
    if i!=2:
        # Cold residue lying in a shallow crescent along one side.
        outer,inner=[],[]
        phase=2.19 if i==1 else 1.06
        for j in range(30):
            a=phase+j*.063
            wide=1.72+12.4*sin(pi*j/29)*r.uniform(.62,1.4)
            for line,rr in ((outer,radius-21.5+r.uniform(-1.,.7)),(inner,radius-23-wide)):
                line.append((rr*cos(a),rr*sin(a),10.26+.13*sin(a*16)))
        g.skin(g.verts(outer),g.verts(inner),'Ash',closed=False)
        for j in range(26):
            a=phase+r.uniform(-.31,2.)
            rr=radius-r.uniform(23,35)
            w=r.uniform(.5,2.8)
            g.spin([(w,9.89),(.31*w,10+r.uniform(.62,2.7))],r.choice(('Ash','Edge','Carbon')),
                   5,rr*cos(a),rr*sin(a))

    if i==1:
        butt(g,0,5,-17,34,.22)
    elif i==3:
        butt(g,5,-12,152,43,.09)
        butt(g,-8,7,13,26,.46)
        # A longer spent end rests in the near groove. The dust in the
        # two smaller trays stays on the bottom. Nothing burning.
        k=len(g.v)
        butt(g,0,0,0,61,.14)
        g.rotate(k,180,(53,0,18.11))

# Field telephone on the writing ledge ---------------------------------------
def cable(g,r,i,mat):
    """Compressed cord coming off a handset, relaxing into one uneven loop.
    The coil axis follows a spline. Arc length keeps the turns nested."""
    rest=(119,12,43)
    g.tube([rest,(129,9,41),(141,6,33),(149,.5,21),(151,-6,11)],
           (5.3,5.8,4.3,2.36,2.15),mat,10)
    depth=(88,107,130)[i-1]
    controls=[(151,25),(151,-7),(146,-39),(113,-depth*.80),(51,-depth),
              (-16,-depth+4),(-64,-depth-6),(-102,-depth+3),
              (-120,-depth+18),(-122,-55),(-92,-37)]
    if i==3:
        controls=[(151,25),(151,-7),(144,-56),(122,-124),(83,-138),
                  (40,-126),(16,-97),(-20,-70),(-81,-66),(-122,-55),(-92,-37)]
    elif i==1:
        controls=[(151,25),(151,-7),(143,-59),(106,-76),(55,-68),
                  (16,-66),(-34,-103),(-89,-112),(-117,-92),(-122,-55),(-92,-37)]
    def path(a,b,c,d,t):
        return (.5*(2*b+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t*t*t))
    pts=[]
    for j in range(len(controls)-3):
        pts.extend([path(*(np.array(p,dtype='f') for p in controls[j:j+4]),t)
                    for t in np.arange(0,1,.035)])
    pts=np.array(pts)
    length=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]
    turns=round(length[-1]/6.25)
    fraction=np.linspace(0,1,turns*8+1)
    arc=length[-1]*(fraction+.018*np.sin(tau*fraction))
    x=np.interp(arc,length,pts[:,0])
    y=np.interp(arc,length,pts[:,1])
    headings=np.arctan2(np.gradient(y),np.gradient(x))
    wire=[]
    for u,a,b,t in zip(fraction,x,y,headings):
        angle=u*tau*turns-pi*.5
        rad=5.75*min(1.,u*turns/2,(1-u)*turns/2)
        wire.append((a+cos(angle)*sin(t)*rad,b-cos(angle)*cos(t)*rad,
                     7.91+rad*sin(angle)+3.2*(1.-rad/5.75)))
    g.tube(wire,2.08,mat,6)
    x,y,z=wire[-1]
    g.tube([(x,y,z),(x+4,y+9,8.3),(-109,-40,8),(-96,-35,11),(-77,-32,13)],
           (2.07,2.05,2.12,3.9,5.4),mat,8)
    g.spin([(5.,11),(4.32,18)],'Graphite',10,-77,-31)

def phone(g,r,i):
    """Moulded phenolic handset and shallow no-dial cradle, with spring
    hook, screw-on caps and parallel mould lines along the grip."""
    mat=('Phenolic','PhoneIvory','PhoneBrown')[i-1]
    dark='Graphite' if i==2 else 'Carbon'
    # Rounded saddle on four pads.
    for s in (-1,1):
        for t in (-1,1):
            g.spin([(12,0),(12.1,3.76)],'Rubber',16,84*s,11+31*t)
    g.rounded((0,12,6.2),(219,107,6),dark,r=17,b=1.65,steps=5)
    g.rounded((0,12,15.6),(217,104,15),mat,r=18,b=3.8,steps=5,taper=4)
    g.rounded((0,12,23.8),(153,93,11),mat,r=14,b=3.2,steps=5,taper=6)
    g.rounded((-3,-25,29.35),(57,12,1.15),'Ivory' if i!=2 else 'Kraft',r=3,b=.55)
    for s in (-1,1):
        for t in (-1,1):
            g.rounded((s*51,12+t*24,35),(16,13,32),mat,r=5,b=3.33,steps=4)
            g.rounded((s*51,12+t*24,50),(15,12,4),dark,r=4,b=1.72,steps=3)
        g.rounded((s*48,12,32),(15,38,14),'Tin',r=4,b=2.6)
    # The handle blends into the angled shells. Flattened underside.
    cen=12
    sections=[]
    signed=lambda x: math.copysign(abs(x)**.61,x)
    for j in range(23):
        u=j/11-1
        x=u*89
        hz=63-8*u*u
        ry=16.+8.8*u**4
        rz=12+4.3*u*u
        sections.append([(x,cen+ry*signed(cos(tau*k/16)),hz+rz*signed(sin(tau*k/16)))
                         for k in range(16)])
    g.loft(sections,mat,True)
    for s in (-1,1):
        g.tube([(u*89,cen+s*(16.1+8.8*u**4),63-8*u*u)
                for u in np.linspace(-.82,.82,10)],.38,dark,5)
    for s in (-1,1):
        start=len(g.v)
        g.spin([(30.4,1),(31.6,1.55),(32.7,2.74),(32.7,9.25),
                (32.3,10.3),(31.2,11.1),(30.4,11.5)],mat,36)
        g.spin([(31,11.45),(31.2,12.96)],dark,36)
        g.spin([(30,12.85),(31.5,13.6),(31.5,14.2),(30.9,15.4),(28.8,19),
                (26.7,27),(24.4,33),(21.8,37),(18,39),(12,40.75),(6,41.6)],mat,36)
        g.spin([(25,0),(27,.5),(29,1.8)],dark,36)
        for j in range(0,36,2):
            x,y=32.64*cos(tau*j/36),32.64*sin(tau*j/36)
            g.tube([(x,y,4),(x,y,8)],.41,mat,4)
        g.rotate(start,-s*17,(s*94,cen,29.8),'Y')
    cable(g,r,i,'Rubber' if i!=2 else 'Spine')

def dispenser(g,r,i):
    """Weighted desktop tape holder like the one on the near console in
    cinema_mocr. Cast cheeks cradle a translucent roll on a black spindle."""
    g.rounded((0,0,1.95),(146,56,3.9),'Rubber',r=6,b=1.3,steps=3)
    g.rounded((0,0,10.7),(151,59,14.3),'Slate',r=8,b=3.4,steps=4,taper=2)
    # Shaped cheek plates in the XZ plane, out of the tape path.
    profile=[(-73,15),(71,15),(69,32),(67,35),(56,35),(50,32),
             (41,27),(27,24),(6,25),(-4,29),(-12,38),(-19,42),
             (-56,42),(-67,38),(-71,33)]
    for side in (-1,1):
        g.loft([[(x,side*21.8+dy,z) for x,z in profile] for dy in (5.5,-5.5)],'Slate')
        g.tube([(x,side*22,z) for x,z in reversed(profile[2:])],2.45,'Lip',7)
    g.rounded((59,0,34.5),(19,42,3.9),'Tin',r=2.6,b=.79)
    g.rounded((59,0,26.3),(15,37,16.7),'Slate',r=2.3,b=.84)
    # Annuli centred on the axle. The wound layers diffuse the cellulose.
    k=len(g.v)
    g.spin([(10,-24),(11,-23),(11,23),(10,24)],'Rubber',24)
    g.spin([(12,-12),(14,-12),(14,12),(12,12),(12,-12)],'Kraft',30,cap=False)
    g.spin([(14,-11.6),(27,-11.6),(28,-11.2),(28,11.2),(27,11.6),(14,11.6),(14,-11.6)],
           'Cellulose',48,cap=False)
    for s in (-1,1):
        g.spin([(6.3,s*24-.3),(6.3,s*24+.3)],'Tin',18)
    g.rotate(k,90,(-32,0,47),'X')
    g.leaf(lambda u,v:(-20+80*u,20*(v-.5),72.1-35.62*u-3.2*sin(pi*u)),
           'Tape',us=8,vs=2,t=.16)
    for j in range(11):
        g.block((68.24,-14+2.8*j,36.3),(1.2,1.48,3.75),'Tin')

# Things set down partway through work -----------------------------------------
def calculation(g,r,i):
    """Ten-inch white-faced bamboo slide rule, and a pocket one. The
    displaced tongue runs between two scales. Hairline on a sliding cursor."""
    length=286 if i==1 else 179
    w=44 if i==1 else 33
    reach=22 if i==1 else -19
    hand=51 if i==1 else -32
    spine='Welt' if i==1 else 'PhoneBrown'
    # Fixed stocks, joined across the back. Ivory faces laminated to the wood.
    g.rounded((0,0,1.24),(length,w,2.48),spine,r=2.4,b=.52)
    for j,sign in enumerate((-1,0,1)):
        x=reach if not sign else 0
        width=w/3.
        y=sign*width
        g.block((x,y,4.72),(length,width-.36,4.53),spine)
        g.rounded((x,y,7.66),(length,width-.33,1.44),
                  'Ivory' if sign else 'Rolled',r=.85,b=.28)
        # Actual C and D logarithmic spacing. At gallery scale, a shadow
        # of varying density, no machine-generated number legends.
        for n in range(10,101,1 if i==1 else 2):
            if n>60 and n%2:
                continue
            x0=x+(length-21)*(math.log10(n/10)-.5)
            y0=y-(width*.41 if sign>=0 else -width*.41)
            dy=width*(.76 if n%10==0 else .47 if n%5==0 else .24)
            dx=.89 if n%10==0 else .46
            if sign<0: y0-=dy
            g.face(g.verts(((x0-dx/2,y0,8.405),(x0+dx/2,y0,8.405),
                            (x0+dx/2,y0+dy,8.405),(x0-dx/2,y0+dy,8.405))),
                   'Burgundy' if j==2 and n%10==0 else 'Lead')
    for side in (-1,1):
        g.rounded((hand,side*(w*.5+1),6.42),(29,6,11.93),'Graphite',r=2,b=.69)
        g.block((hand,side*(w*.5-1.8),10.85),(30,5.9,2.1),'Tin')
        for n in (-1,1):
            g.spin([(1.42,12.),(1.35,12.45)],'Tin',8,hand+10*n,side*(w*.5+1))
    g.block((hand,0,9.71),(28,w-3,.94),'Tape')
    g.block((hand,0,10.29),(1.31,w-8,.15),'Carbon')
    # The empty stitched sheath. An old pressure mark and brass snap at
    # the open end. Sits just behind the rule, with an irregular throat.
    start=len(g.v)
    length+=16
    w+=20
    shade='PhoneBrown' if i==1 else 'Ink'
    g.rounded((0,0,2.),(length,w,4.),shade,r=8,b=1.22,steps=3)
    g.rounded((-12,0,8.),(length-24,w-4,14.),shade,r=7,b=3.3,steps=3,taper=1.8)
    g.rounded((length*.5-24,0,8.),(1.7,w-11,9.3),'Carbon',r=.8,b=.58)
    for sign in (-1,1):
        g.tube([(-length*.5+9,sign*(w*.5-6),14.1),
                (-14,sign*(w*.5-6),14.56),(length*.5-33,sign*(w*.5-6),14.2)],.62,'Welt',5)
    g.rounded((length*.5-40,0,15.36),(19,w-11,1.82),'Duck',r=3,b=.77)
    g.spin([(4.5,16.24),(4.25,17.12),(3.2,17.7)],'Tin',12,length*.5-40,0)
    g.rotate(start, -6 if i==1 else 7,(-41 if i==1 else 27,89 if i==1 else 75,0))

def roll_chart(g,r,i):
    """Rolled-up strip stock with an open core, a torn end and a last
    length that still remembers the roll. Axle parallel to local X."""
    radius,span=((36,143),(27,112))[i-1]
    inner=12 if i==1 else 8
    depth=span*.5
    roll=88 if i==1 else 64
    color='Ivory' if i==1 else 'Grey'
    # The rear turn comes down to its tangent. The print is on the inside
    # of the last section and is exposed as the paper runs towards us.
    g.spin([(inner,-depth),(radius-.52,-depth),(radius,-depth+.46),
            (radius,depth-.53),(radius-.67,depth),(inner,depth),(inner,-depth)],
           'Edge' if i==1 else 'Pale',32,cap=False)
    g.spin([(inner-1.3,-depth-1.2),(inner,-depth-1.2),(inner,depth+1.2),
            (inner-1.3,depth+1.2),(inner-1.3,-depth-1.2)],'Kraft',20,cap=False)
    g.rotate(0,90,(0,roll,radius+.46),'Y')
    # The loose end rises and breaks into a shallow diagonal crease.
    def ribbon(u,v):
        a=v*1.57
        edge=4.5*math.sin(41*u)*max(0,1-10*v)
        z=1.55*sin(12*v+3*u)**2 * sin(a*2)**2
        tip=(31 if i==1 else 18)*(1-v)**7*(.35+.65*u)
        return ((u-.5)*span+8*(1-v)**2,roll-(227 if i==1 else 202)*(1-v)+edge,.29+z+tip)
    g.leaf(ribbon,color,6 if i==1 else 4,us=13,vs=9,t=.26)
    # Last half turn still bound on the drum.
    def skin(u,v):
        a=pi*v
        return ((u-.5)*span,roll+(radius+.21)*sin(a),radius+.46-(radius+.16)*cos(a))
    def normal(u,v):
        return (0,-.14*sin(pi*v),.14*cos(pi*v))
    g.leaf(skin,color,us=3,vs=18,t=normal)

def packet(g,r,i):
    """Soft pack with a torn foil end and a plain paper matchbook."""
    dark='Burgundy' if i==1 else 'Slate'
    g.rounded((0,0,11.47),(56,82,22.94),'Ivory',r=4.8,b=2.65,steps=3,taper=1.5)
    # A thumb dent in the half-empty end.
    g.v=[(x+.033*z,y,z*(1-.27*max(0,y/41)**2*(.58+x/61))) for x,y,z in g.v]
    g.rounded((.6,-17,23.03),(48,30,.36),dark,r=1.8,b=.11)
    g.block((.6,-.13,23.06),(48,1.43,.24),'Welt')
    g.rounded((0,40,8.41),(49.8,4,11.75),'Tin',r=1,b=.35)
    for n in range(3):
        k=len(g.v)
        g.spin([(4.,0),(4.1,7+3*n)],'Cork',9)
        g.rotate(k,-90,(7.65*n-16,40,12),'X')
    def foil(u,v):
        return (18*u-17,42-14*v+2*sin(11*u),15+8*v+4.6*sin(u*7)*v+v*3*sin(u*18))
    g.leaf(foil,'Tin',us=10,vs=3,t=(0,.17,-.08))
    k=len(g.v)
    g.rounded((0,0,1.84),(42,52,3.68),'Kraft',r=2.45,b=1)
    g.rounded((0,1,4.36),(42,49,1.48),'Buff',r=1.42,b=.48)
    g.block((0,-14,5.23),(39,9,.31),'Graphite')
    g.block((-2,21,5.31),(9,1.32,.36),'Tin')
    g.rotate(k,-18 if i==1 else 29,(69,13 if i==1 else -18,0))

def scale(g,r,i):
    """Plain 12 inch rule. The nicked, darkened end sticks out of its file."""
    g.rounded((0,0,1.68),(312,31,3.36),'Welt',r=2.54,b=.58)
    g.rounded((0,0,3.55),(311,29,.46),'Manila',r=1.21,b=.18)
    g.block((0,-15.24,2.45),(311,1.21,2.49),'Tin')
    for n in range(97):
        x=25.4*(n/8-6)
        a=12 if n%8==0 else 9 if n%4==0 else 6 if n%2==0 else 4
        g.face(g.verts([(x,-14.,3.80),(x+.74,-14.,3.80),
                        (x+.74,-14.+a,3.80),(x,-14.+a,3.80)]),'Carbon')
    g.spin([(3.45,3.79),(3.45,3.87)],'Graphite',12,-146,5)

def spectacles(g,r,i):
    """Folded browline reading glasses beside a short leather case."""
    g.rounded((0,0,3.07),(166,75,6.14),'PhoneBrown',r=16,b=2.,steps=4)
    g.rounded((0,0,7.47),(164,74,6.3),'Duck',r=16,b=1.3,steps=4)
    g.rounded((0,0,13.65),(165,74,10.85),'PhoneBrown',r=16,b=3.5,steps=4)
    g.rounded((0,-37.1,7.3),(47,3.13,5.2),'Tin',r=1.42,b=.85)
    k=len(g.v)
    for sign in (-1,1):
        # Folded temples. The two tips overlap.
        z=2.1 if sign<0 else 6.2
        g.tube([(sign*x,y,h) for x,y,h in
                ((65,14,14),(65,14,z+2),(57,14,z),(-34,6,z),(-49,2,z),
                 (-55,-4,z),(-59,-14,z))],2.1,'Phenolic',7)
        # The nickel lower rim is thinner than the acetate brow.
        def eye(t,s):
            return (sign*(34+25.84*math.copysign(abs(cos(t))**.72,cos(t))),
                    19.5*math.copysign(abs(sin(t))**.75,sin(t))+2*cos(t),
                    11.5+s+.5*cos(t))
        points=[eye(j*pi/15,0) for j in range(31)]
        g.tube(points[:16],3.31,'Carbon',7)
        g.tube(points[15:],1.49,'Nickel',6)
        g.loft([[eye(sign*j*pi/15,v) for j in range(30)] for v in (-.64,.64)],'Bottle')
        g.tube([(sign*56,14,12),(sign*64,14,12),(sign*65,14,9)],2.21,'Carbon',6)
    g.tube([(-10,7,12),(-5,11,13),(5,11,13),(10,7,12)],1.62,'Tin')
    g.rotate(k,36,(-17,-97,0))

def ballpoint(g,r,i):
    """Capped pen with a clip, two thin nickel ends and an eraser nearby."""
    cap='Ink' if i%2 else 'Burgundy'
    g.spin([(3.1,-68),(4.8,-56),(5.3,18),(5.9,22),(5.9,65),(4.7,67)],
           cap,12)
    g.spin([(2.3,-72),(3.26,-68)],'Tin',12)
    g.spin([(5.89,15),(6.35,16.4),(6.34,19.8),(5.9,20.34)],'Tin',12)
    g.tube([(0,5,62),(0,7.1,61),(0,7.6,54),(0,7.6,32),(0,6.6,29)],1.2,'Tin')
    g.rotate(0,-90,(0,0,5.6),'Y')
    g.rotate(0,1.18,axis='Y')
    # Set down with the cap and tail both on the surface.
    z0=min(z for x,y,z in g.v)
    g.v=[(x,y,z-z0) for x,y,z in g.v]
    if i in (1,3):
        g.rounded((48,-34,5.15),(43,20,10.3),'Eraser',r=4.1,b=2.1,a=21)

def tide(g,r,i):
    """Earlier positions of mugs. Paired pale arcs mark a cup nudged aside."""
    radius=(27,32,27,30,28,27)[i-1]
    old_ring(g,r,radius,0,0,False)
    if i in (2,4):
        k=len(g.v)
        old_ring(g,r,radius,19,10,False)
        g.v[k:]=[(x,y,z+.02) for x,y,z in g.v[k:]]

def references(g,r,i):
    """Archive binder, weathered folder and pocket manual left by PAO.
    The bound volumes rest on one another. The memo between them buckles
    as it loses support from the file, clear of the edge of the cabinet."""
    # Cloth over heavy board, three thick sections and two dividers. The
    # unprinted end of the spine is reinforced with a strip of gummed cloth.
    g.rounded((0,0,2.1),(296,245,4.2),'Ink',r=6,b=.92)
    g.rounded((0,-118,33),(295,17,65.6),'Ink',r=7,b=4.8,steps=4)
    for j,(z,h,color) in enumerate(((4.2,22,'Edge'),(26.2,2,'Duck'),
                                  (28.2,12,'Ivory'),(40.2,1.3,'Kraft'),(41.5,20,'Pale'))):
        g.rounded((-2+j*.5,3,z+h/2),(276-j*2,218+j,h),color,
                  r=4,b=.67,a=(.35 if j%2 else -.28))
    g.rounded((0,0,63.5),(296,245,3.9),'Ink',r=5,b=.82)
    for j in (0,1):
        x=103*j-36
        # Index window and a rubbed patch at the taped end.
        g.leaf(lambda u,v:(x+(u-.5)*(127 if not j else 28),-126.61,
                           33+(v-.5)*(32 if not j else 51)),
               'Ivory' if j==0 else 'Duck',9 if j==0 else None,us=2,vs=2,t=(0,-.31,0))
    # Splayed routing copies lie between the binder and a stiff manila file.
    z=65.48
    for j,(dx,dy,w,d,a,color,style) in enumerate((
            (-18,9,274,208,-18,'Buff',7),(-41,8,271,187,5,'Ledger',2),
            (-49,13,288,203,-8,'Ivory',0))):
        g.sheet((dx,dy,z),(w,d),color,style,a=a,
                bend=(lambda u,v:curl(1-u,v,22,.21)) if j==2 else None,us=9,vs=6,t=.29)
        z+=.32
    start=len(g.v)
    g.rounded((0,0,z+.65),(294,228,1.3),'Kraft',r=3,b=.31)
    g.rounded((-1,4,z+7.4),(285,214,12.2),'Edge',r=2,b=.52)
    g.rounded((0,0,z+14.2),(294,228,1.42),'Kraft',r=3,b=.42)
    g.rounded((62,117,z+14.03),(92,21,1.58),'Manila',r=5.21,b=.52)
    g.rotate(start,-11,(10,-4,0))
    z+=14.96
    # Slim notebook pulled askew. A small divider is loose in the fold.
    start=len(g.v)
    for side in (-1,1):
        g.rounded((0,0,z+1.33+(side+1)*13),(178,228,2.66),'Green',r=4,b=.66)
    g.rounded((0,0,z+14.33),(171,219,23.34),'Ivory',r=3,b=.51)
    g.rounded((-85,0,z+14.42),(14,228,28.64),'Green',r=4,b=3)
    g.sheet((-5,43,z+28.69),(113,36),'Ledger',10,a=-2.6,us=2,vs=1,t=.23)
    g.block((48,0,z+29.10),(7,228,.82),'PhoneBrown')
    g.sheet((84,-38,z+14.54),(41,41),'Buff',a=-6,us=5,vs=3,
            bend=lambda u,v:7*u**3,t=.52)
    g.rotate(start,17,(28,10,0))

def supply(g,r,i):
    """Old earpiece carton with a slipped lid. Compressed grey fibreboard
    exposed at two corners. The torn packing slip curls out of the seam."""
    # Folded ends above a thin turned-in foot.
    g.rounded((0,0,38),(208,141,76),'Duck',r=4,b=1.3,steps=2)
    for sign in (-1,1):
        x=sign*77
        g.block((x,-70.83,38),(1.9,.49,59),'PhoneBrown')
    def label(u,v):
        loose=5.4*max(0,1-(1-u+v)/.47)**2
        return (117*(u-.5)-6,-70.84-loose,29+33*(v-.5)-6*(u-.5)+1.2*sin(32*u))
    g.leaf(label,'Pale',us=11,vs=3,t=(0,-.24,0))
    # Dull paper band over the lid. A bent return flap shows a thin
    # unprinted backing where the adhesive has let go.
    lid=len(g.v)
    g.rounded((0,0,75),(215,148,26),'Spine',r=5,b=.97,a=-1.2)
    g.rounded((0,0,88.23),(208,142,.44),'Kraft',r=4,b=.18,a=-1.2)
    g.sheet((17,2,88.48),(49,132),'Pale',a=7.7,us=7,vs=6,t=.24,
            bend=lambda u,v:curl(1-u,v,16,.66))
    # A corner rode up on the packing slip. Everything stuck to the
    # lid inclines by the same amount, preserving contact.
    g.rotate(lid,-3.7,(-5.,0,.22),axis='Y')
    def receipt(u,v):
        x=72+111*u+9*v
        sag=max(0,u-.28)/.72
        z=67.2-62*sag*sag*(3-2*sag)+curl(u,v,16,.56)
        return (x,116*(v-.5)-24*u,z)
    g.leaf(receipt,'Ivory',0,us=14,vs=7,t=.32)

def scrap(g,r,i):
    """A crushed piece of typing stock, knocked against the phone."""
    # A folded paper rosette with several facets pinched down. An open seam
    # makes both faces of the paper visible at the crown.
    n=26
    phase=[r.uniform(-.18,.18) for j in range(n)]
    sizes=[(.2,.19),(.58,.02),(.89,.12),(1,.39),(.95,.61),(.69,.89),
           (.26,.87),(.21,.66),(.06,.51)]
    prev=None
    for k,(rad,alt) in enumerate(sizes):
        ring=[]
        for j in range(n):
            a=tau*j/n+phase[j]*.44+.47*sin(k*.79)
            fold=1+.16*sin(8*a+k*.25)+.13*cos(3*a)+r.uniform(-.11,.15)
            z=alt*43+r.uniform(-.158,.129)*34
            ring.append((34*rad*fold*cos(a)+4*sin(k*1.4),27*rad*fold*sin(a),
                         max(z,.04)))
        row=g.verts(ring)
        if prev is not None:
            for j in range(n):
                g.face((prev[j-1],prev[j],row[j]),'Ivory')
                g.face((prev[j-1],row[j],row[j-1]),'Ivory' if k!=6 else 'Edge')
        else:
            g.face(row[::-1],'Ivory')
        prev=row
    g.face(row,'Ivory')

BUILDERS = dict(References=references, Carton=supply, Scrap=scrap,
                Slide=calculation, Reel=roll_chart, Packet=packet, Scale=scale,
                Specs=spectacles, Pen=ballpoint, Stain=tide, Log=log, Printout=printout, Binder=binder, Volume=volume,
                Folder=folder, File=folder, Pad=pad, Strip=strip,
                Coffee=coffee, Cup=cup, Glass=glass, Pencils=pencils,
                Chart=chart, Phone=phone, Flip=flip, Roll=dispenser)
def anchor(b,level,x,y):
    if level=='I':
        return base.local(b,x*.001,-.012,1.005+y*.001)
    desk=level=='D'
    center=(base.DESK_FRONT+base.DESK_BACK)*.5 if desk else (.025+.445)*.5
    return base.local(b,x*.001,center+y*.001,base.DESK if desk else base.TOP)

def build():
    coll=bpy.data.collections.new('DESKS')
    bpy.context.scene.collection.children.link(coll)
    mats=stock()
    for kind,placements in PLAN.items():
        for i,(station,level,x,y,angle,*args) in enumerate(placements,1):
            b=base.STATIONS.get(station) or base.BY_ID[station]
            seed=SEED+1024*sum((j+1)*ord(c) for j,c in enumerate(kind))+i
            g=Piece()
            BUILDERS[kind](g,Random(seed),i,*args)
            if (kind,i) in TUCKED:
                working_copies(g,TUCKED[kind,i],angle)
            name='DESKS_%s_%s_%s%02d'%(b.id,level,kind,i)
            if level=='I':
                g.rotate(0,angle,axis='Y')
                angle=0
            ob=g.place(coll,mats,name,anchor(b,level,x,y),angle)
            ob['bay']=b.id
            ob['group']=kind
            if base.shot_id()=='S2' and hasattr(g,'air'):
                air_return(ob,g.air)
