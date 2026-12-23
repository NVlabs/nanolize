"""Salt, sunlight and service wear on the shared machinery house.

The atlas is computed directly in metres. No file input or render-time scripts.
The developed arch uses a continuous coordinate over the entire curved sheet.
"""
import math
import bpy
import numpy as np
import shared as s

PPM = 60                           # about 2.4 texels per cinema pixel
WIDTH, HEIGHT = 1024, 768
SPRING, SOLE = 2.1, .857
GABLE_SEAMS = (-1.835, -.876, .876, 1.835)
GABLE_Z = 2.085
GRILLE_Z = 3.68
BLEACHED = (0, 2, 5, 7)
BLACK_SEAMS = (2, 5, 8)
RUST_RIBS = (1, 3, 5, 6, 7)
LIFELINE_RIBS = (1, 4, 7, 9)
LATCHES = ((-1.832,1.77),(.874,1.77),(1.819,1.539))
STUD_PAIRS = (-2.358,-1.356,-.542,.562,1.264,2.211)
END_OFFSET, GABLE_MARGIN = 3., .275
BARREL_X, MARGIN = 6.36, .35


def linear(rgb):
    return np.array(s._rgba(rgb)[:3],dtype=np.float32)


def clamp(a):
    return np.clip(a,0.,1.)


class Sheet:
    def __init__(self, x0, z0, width, height, seed, colour):
        self.rng = np.random.default_rng(seed)
        self.shape = h,w = int(height*PPM),int(width*PPM)
        self.x0, self.z0 = x0,z0
        self.x = np.arange(w,dtype=np.float32)[None,:]/PPM + x0
        self.z = np.arange(h,dtype=np.float32)[:,None]/PPM + z0
        self.rgb = np.empty((h,w,3),dtype=np.float32)
        self.rgb[:,:,:] = linear(colour)
        self.streaks = self.cloud(.063,.87)
        self.grain = self.cloud(.024,.137)
        self.wash = self.cloud(.43,1.06)
        self.salt = self.cloud(.22,.23)
        self.rgb *= (1+.062*self.wash+.031*self.streaks+.036*self.grain+.041*self.salt)[:,:,None]
        # The thin pressed sheets buckle slightly between rivet lines.
        # R = gloss loss, G = relief in a 27 mm interval, around .50.
        self.rough = (.505+.069*self.wash+.048*self.grain+.045*self.salt)
        self.relief = .50+.039*self.salt+.007*self.grain+.053*self.wash

    def cloud(self, dx, dz):
        """Bilinear noise with physical correlation lengths."""
        h,w = self.shape
        x = np.arange(w,dtype=np.float32)/(dx*PPM)
        z = np.arange(h,dtype=np.float32)/(dz*PPM)
        a,c = x.astype(int),z.astype(int)
        u,v = x-a,(z-c)[:,None]
        g = self.rng.standard_normal((c[-1]+2,a[-1]+2))
        g = (g[:,a]*(1-u)+g[:,a+1]*u).astype(np.float32)
        return (g[c,:]*(1-v)+g[c+1,:]*v).astype(np.float32)

    def tint(self, colour, m):
        self.rgb += (linear(colour)-self.rgb)*clamp(m)[:,:,None]

    def rain(self, x0, z0, length, width, colour, depth, drift=0.):
        """A broad, faint tail and the narrow residue along the drain path."""
        t = (z0-self.z)/length
        down = clamp(1.-t)*clamp(110*(t+.011))
        w = width*(.22+.78*down)
        dx = self.x-x0+drift*t+.012*self.grain+.023*self.wash
        irregular = 1+.28*self.streaks+.15*self.grain
        run = depth*down*irregular*(.67*np.exp(-(dx/w)**2)+.33*np.exp(-(dx/(2.3*w))**2))
        self.tint(colour,run)
        self.rough += .16*run


    def weep(self, x, z, length, radius, colour, strength, drift=0.):
        """Small rusty core and wider tide mark from one weep point."""
        t = (z-self.z)/length
        down = clamp(1.19-t*.85)*clamp(66.*(t+.016))*clamp((1.-t)*7)
        w = radius*(.32+.68*down)
        u = (self.x-x+drift*t+.014*self.streaks+.009*self.grain)/w
        tail = down*(.81+.23*self.streaks+.16*self.grain)
        oxide = strength*tail*(np.exp(-u*u*2.08)+.315*np.exp(-u*u*.17))
        self.tint(colour,oxide)
        self.rough += .1*oxide

    def touch(self,x,z,rx,rz):
        # A short, square-ended brush pass.
        u,v = abs(self.x-x)/rx, abs(self.z-z)/rz
        area = clamp(7*(1.08-.10*self.grain-np.maximum(u,v)))
        self.tint('BB7514',area*(.86+.08*self.grain))
        self.rough -= .16*area

    def rivet(self,x,z,r,weight):
        # Faint compression ring in the chalk around each fitting. Use
        # squared distances so the fine strokes taper in the stored image.
        ds = ((self.x-x)/r)**2 + ((self.z-z)/r)**2
        self.tint('744119',weight*clamp(1-ds*.376)*(.89+.14*self.grain))

    def store(self, atlas, offset):
        x,z = offset
        ix = round(PPM*(self.x0+x))
        iz = round(PPM*(self.z0+z))
        h,w = self.shape
        colour,finish = atlas
        colour[iz:iz+h,ix:ix+w,:3] = np.clip(self.rgb,.004,.9)
        finish[iz:iz+h,ix:ix+w,0] = np.clip(self.rough,.28,.79)
        finish[iz:iz+h,ix:ix+w,1] = clamp(self.relief)


def gable(atlas, seed, east, ry, rz):
    """Small panel-to-panel shifts. Runs start in the recesses and fasteners."""
    board = Sheet(-2.94,SOLE-.18,5.88,4.92,seed,'D79F0E')
    y,z = board.x,board.z
    foot = z-SOLE
    radius = np.sqrt((y/ry)**2+(np.maximum(z-SPRING,0.)/rz)**2)
    # Creeping stain in the joint behind the curved edge flashing.
    of = (1.-radius)*ry
    board.tint('80521F', (.32+.087*board.streaks+.074*board.wash)*clamp((.38-of)*3.2))
    board.tint('7C441D', (.63+.068*board.streaks)*clamp((.78-foot)*1.34)**2)
    for i,(lo,hi) in enumerate(zip((-ry,)+GABLE_SEAMS, GABLE_SEAMS+(ry,))):
        panel = (y>=lo)&(y<hi)
        board.rgb *= (1+panel*(-.187,-.235,.041,.072,-.23)[i])[:,:,None]
        # The northern sheet was replaced. A deeper ochre bottom course
        # is often under the flashing and gets less sun than the gable.
        board.tint('EFC65D',panel*(.053,.018,.056,.585,.065)[i]*clamp(.99+.081*board.wash))
        board.rough += panel*(.041,.07,.012,-.129,.003)[i]
        board.tint('AA6B1B',panel*(z<GABLE_Z)*(.25,.43,.24,.29,.41)[i])
        board.tint('85461A', (.27+.081*board.streaks)*clamp(1-abs(y-lo)/.081))
        # Shallow crease in the sheet beside the folded edge. The
        # replacement panel on the north side still has some gloss.
        dx = (y-lo)/(hi-lo)
        crease = .5-dx+.14*board.wash
        board.rgb *= (1+panel*crease*(.161,.213,.107,.227,-.162)[i])[:,:,None]
        press = np.sin(np.pi*clamp(dx))
        board.relief += panel*press*(.152*board.wash+.113*board.salt+.037*board.streaks)
        board.relief -= panel*.14*clamp(1.-abs(y-lo-.067)/.064)
    board.tint('663018',.51*clamp(1-abs(z-(GABLE_Z-.026))/.107))
    board.tint('633C1E', .33*clamp(1.-abs(z-SOLE-.114)/.26))
    board.tint('F2C261',clamp((z-3.8)*.73)*clamp((of-.1)*4)*(.47+.12*board.salt))
    # Lost gloss just below the extractor. Two long mineral trails,
    # darkest at the sides of the sill itself.
    behind = clamp((.861-abs(y))/.13)*clamp((GRILLE_Z-.27-z)/.082)
    board.tint('674318',behind*clamp((z-2.12)/1.12)*(.45+.214*board.streaks))
    # A diffuse edge to the dust trapped by the rising flange and
    # interrupted tracks of rain flushing through the curved joint.
    bottom = clamp(1.09-(foot-.143)/.36)
    board.tint('664417',bottom*(.376+.17*board.salt+.219*board.streaks))
    board.tint('69411A',(.48+.22*board.streaks+.117*board.salt)*clamp((.259-of)*5.92))
    shadow = np.exp(-((of-.176)/.241)**2)
    board.rough -= .066*shadow
    # Water leaves the folded rim in irregular, branching tracks. Keep
    # the broad central panel quiet except directly under the extractor.
    for a,span,width,amount,d in ((-2.12,.96,.087,.41,-.064),(-1.861,.58,.057,.72,.001),
                                   (-.913,1.47,.131,.56,.017),(.818,.65,.086,.43,-.061),
                                   (1.857,1.74,.127,.38,.027),(2.243,.87,.06,.53,-.019)):
        crown = SPRING+rz*math.sqrt(1.-(a/ry)**2)
        board.rain(a,crown-.069,span,width,'7A451D',1.34*amount,d)
    for a in (-1.826,-.875,.882,1.83):
        board.rain(a-.031,GABLE_Z-.018,.79,.053,'704620',.52,.015)
    for x,h,drift in ((-.727,1.31,.05),(.708,.98,-.055)):
        board.rain(x,GRILLE_Z-.344,h,.141,'F6D893',.83,drift)
        board.rain(x+.027,GRILLE_Z-.376,.81*h,.06,'663815',.95,drift)
    for x in (-1.956,-.977,0.,.977,1.956):
        board.tint('88451B',clamp((.29-foot)/.19)*clamp(1-abs(y-x)/.158)*.59)
    if east:
        for i,(a,b) in enumerate(LATCHES):
            board.rivet(a,b,.129,.58)
            board.rain(a+.014,b-.041,(.84,.68,.43)[i],.124,'632B11',1.04,.044)
        for y0 in STUD_PAIRS:
            for d in (-.048,.048):
                board.rivet(y0+d,1.051,.036,.74)
        for y0 in (-2.653,2.65):
            board.rivet(y0,1.993,.172,.58)
        # Water collects where the hood meets a lap and drains
        # beside the extractor. Less scale high up under the return.
        for y0 in (-.87,.87):
            board.rivet(y0,GRILLE_Z+.373,.061,.59)
            board.rain(y0-.023,GRILLE_Z+.389,.835,.082,'97552A',.54,.027)
            board.rivet(y0*.87,GRILLE_Z-.35,.099,.54)
        board.tint('97622C', (.24+.097*board.wash)*clamp(.98-(of/.249)))
        for x,h in ((-2.518,.82),(2.584,.59)):
            board.rain(x,SPRING+.062,h,.084,'7F3813',.97,.026)
        board.touch(1.824,1.54,.323,.168)
        board.rain(1.463,2.402,.46,.131,'835320',.59,-.012)
        # Compression marks behind the fastenings of the two handles.
        for a in (-1.322,1.245):
            for u in (-.137,.137):
                board.rivet(a+u,1.421,.094,.57)
                board.rain(a+u,1.401,.36,.064,'663F23',.61,-.017)
        board.rain(-.826,GABLE_Z,.73,.039,'AE601E',.52)
        # Shallow beads pressed into the sheet beside the vertical
        # joints. Stop short of the sill and the arched flashing.
        edge = clamp((of-.10)*8.)*clamp((z-GABLE_Z-.032)*9.)
        for u in (-1.724,-.976,.998,1.941):
            w = y-u+.005*board.wash
            crease = np.exp(-(w/.044)**2)*edge
            board.relief -= .65*crease
            board.rough -= .074*crease
            board.tint('8E5511',.51*crease)
        # Discolouration tucked under the lip of each removable panel.
        # The sloping flange catches the sunlight along its upper edge.
        below = clamp((GABLE_Z-z)*38.)*np.exp(-((z-GABLE_Z)/.115)**2)
        board.tint('723C0F',below*(.72+.14*board.salt))
        board.rough += .093*below
        board.relief += .37*below
        for u in (-2.237,-.897,.891,2.226):
            board.tint('613714',bottom*np.exp(-((u-y)/.195)**2))
        # Oxidation along the retaining strips, marks beneath the
        # extractor and on the low panel where it gets lifted out.
        for u in (-1.835,-.876,.876,1.835):
            h = SPRING+rz*math.sqrt(1.-(u/ry)**2)
            board.weep(u-.041,h-.105,1.13 if u<0 else .72,.065,'672D10',.91,.012)
        for u,z0,length,w,dx in ((-2.398,3.429,.65,.053,.04),
                                  (-1.816,1.715,.738,.091,.028),
                                  (-.733,3.317,1.09,.057,-.042),
                                  (.698,3.317,.68,.069,.008),
                                  (.869,1.715,.551,.077,-.021),
                                  (1.449,2.382,.288,.093,.015),
                                  (2.457,3.26,1.23,.082,-.054)):
            board.weep(u,z0,length,w,'692E0E',.94,dx)
        # Bleaching over the arch and rub on the less sheltered bay.
        board.tint('FFE298',clamp((z-3.58)*.49)*clamp((of-.27)*4.)*
                   (.53+.14*board.wash+.13*board.streaks))
        board.tint('895218',bottom*clamp(.49+.256*board.wash+.15*board.grain))
    board.store(atlas, (END_OFFSET,GABLE_MARGIN if east else 5.4))


def barrel(atlas, seed, ribs, xw, xe, span):
    """One unrolled barrel, including the two short vertical window walls."""
    board = Sheet(xw-.18,SOLE-.17,xe-xw+.36,span+.34,seed,'945513')
    x,z = board.x,board.z
    # Height measured along the metal up from either eave.
    above = np.minimum(z-SOLE,span-(z-SOLE))
    board.tint('8B4A1A',clamp((.587-above)/.591)*(.44+.1*board.grain))
    for i,(l,r) in enumerate(zip(ribs,ribs[1:])):
        panel = (x>=l)&(x<r)
        if i in BLEACHED:
            board.tint('E6BB57',panel*clamp(above*.43)*
                       ((.50,.28,.39,.58)[BLEACHED.index(i)]+.172*board.wash+.065*board.streaks))
            board.rough += .095*panel
        else:
            # Old paint varies most on the broad exposure above the
            # brow of the windows. Keep one ochre panel fresher.
            board.tint('BB8022',panel*(.5 if i==3 else .18)*clamp(1.-board.wash*.35))
            board.rough -= .071*panel
        # Shallow oil canning, irregularly from panel to panel.
        p = np.sin(np.pi*clamp((x-l)/(r-l)))
        board.relief += panel*p*(.185+.096*board.wash+.073*board.salt)
        h = SOLE+span*.5-.997
        board.rain(l+.102,h,(3.25,.97,2.11)[i%3],.155,'4C3419',.81,-.045)
        if i in (1,3,4,7):
            board.rain(l+.744,h-.09,2.81,.071,'764719',.51,.078)
    for j,a in enumerate(ribs):
        m = (.53+.081*board.grain)*clamp(1.-abs(x-a)/.16)
        board.tint('8A4A21',m)
        if j in BLACK_SEAMS:
            patch = clamp((above-.851)*4.)*clamp(1.-abs(x-a+.036)/.213)
            board.tint('39261C',patch*(1.18+.17*board.grain))
            board.rough -= .16*patch
    for a,h,w in zip(RUST_RIBS,(.71,.85,.983,.637,.61),(.148,.111,.134,.085,.165)):
        board.weep(ribs[a],SPRING+.055,h,w,'4F2011',1.21,-.028)
    # Run-off from the three sheltered laps drains onto the barrel.
    for j,h in zip(BLACK_SEAMS,(2.46,2.07,1.53)):
        board.weep(ribs[j]+.183,SOLE+span*.5-1.14,h,.144,'3F2514',1.34,.08)
    board.touch(7.872,1.69,.361,.203)
    for a in (2.13,3.23,4.33,5.43,6.53):
        board.rain(a+.29,1.555,.64,.06,'60422A',.42,.03)
        for sign in (-1.,1.):
            board.rivet(a+.351*sign,2.16,.157,.57)
    for a in ribs:
        board.rivet(a,2.13,.135,.69)
    for i in LIFELINE_RIBS:
        board.rain(ribs[i],4.32,1.838,.162,'532914',.94,.045)
    board.rain(9.016,1.33,.46,.113,'573A28',.63,-.052)
    board.rain(10.522,1.31,.48,.063,'673D22',.77,.055)
    board.store(atlas, (BARREL_X-xw,MARGIN-SOLE))


def coat(obj, seed, ribs, xw, xe, ry, rz, under):
    """Give the existing closed shed one UV set and one locally packed skin."""
    angles = np.arange(17)*math.pi/32
    chord = np.hypot(ry*np.diff(np.cos(angles)),rz*np.diff(np.sin(angles)))
    developed = np.r_[SPRING-SOLE, SPRING-SOLE+np.cumsum(chord)]
    span = 2*float(developed[-1])
    colour = np.ones((HEIGHT, WIDTH, 4),dtype=np.float32)
    colour[:,:,:3] = linear(s.LUT_YELLOW)
    finish = np.ones_like(colour)
    finish[:,:,:2] = .5
    atlas = colour,finish
    gable(atlas, seed, True, ry, rz)
    gable(atlas, seed+1, False, ry, rz)
    barrel(atlas, seed+2, ribs, xw, xe, span)
    def pack(name,pixels):
        img = bpy.data.images.new('CROWN_'+name,WIDTH,HEIGHT,alpha=False)
        img.colorspace_settings.name = 'Non-Color'
        img.pixels.foreach_set(pixels.ravel())
        img.update()
        img.pack()
        return img
    me = obj.data
    uv = me.uv_layers.new(name='CROWN_Sheet')
    for face in me.polygons:
        if face.normal.z < -.96:
            continue
        east, west = face.normal.x > .9, face.normal.x < -.9
        for i in face.loop_indices:
            x,y,z = me.vertices[me.loops[i].vertex_index].co
            if east or west:
                u = END_OFFSET+y
                v = (GABLE_MARGIN if east else 5.4)+z
            else:
                if z <= SPRING:
                    d = z-SOLE
                else:
                    theta = math.atan2((z-SPRING)/rz,abs(y)/ry)
                    d = developed[round(theta*32/math.pi)]
                u = BARREL_X+x-xw
                v = MARGIN+(span-d if y>0 else d)
                if z>SPRING+.02:
                    face.use_smooth = True
            uv.data[i].uv = (u*PPM/WIDTH,v*PPM/HEIGHT)
    mat = s._Kit('CROWN_Coat').mat('Vault',s.LUT_YELLOW,.18,.53,noise=2.7,bump=.0031)
    me.materials[0] = mat
    me.materials.append(under)
    for face in me.polygons:
        if face.normal.z<-.96:
            face.material_index = len(me.materials)-1
    tree = mat.node_tree
    paint = tree.nodes.new('ShaderNodeTexImage')
    paint.image = pack('Enamel',colour)
    paint.location = (-773,511)
    paint.extension = 'EXTEND'
    tree.links.new(paint.outputs['Color'],tree.nodes['Principled BSDF'].inputs['Base Color'])
    sheet = tree.nodes.new('ShaderNodeTexImage')
    sheet.image = pack('Rolled sheet',finish)
    sheet.extension = 'EXTEND'
    sheet.location = (-1240,-401)
    rg = tree.nodes.new('ShaderNodeSeparateColor')
    rg.location = (-882,-402)
    tree.links.new(sheet.outputs['Color'],rg.inputs[0])
    p = tree.nodes['Principled BSDF']
    tree.links.new(rg.outputs['Red'],p.inputs['Roughness'])
    relief = tree.nodes.new('ShaderNodeBump')
    relief.location = (-365,-475)
    relief.inputs['Distance'].default_value = .027
    relief.inputs['Strength'].default_value = .73
    tree.links.new(rg.outputs['Green'],relief.inputs['Height'])
    tree.links.new(p.inputs['Normal'].links[0].from_socket,relief.inputs['Normal'])
    tree.links.new(relief.outputs['Normal'],p.inputs['Normal'])
    return mat
