"""C.S4 only. Two cut masks in the paint of the starboard cheek ledge."""
import numpy as np
import bpy
from look import _nodes

# Measured limits of the two original runs, in mm aft of the tip.
# Read forward on the starboard side. The narrow coordinate runs outboard.
RUNS = (('DO NOT STEP', 7446.95, 7079.60, 'CHEEK_Oxide'),
        ('NE PAS MARCHER', 6898.30, 6432.30, 'CHEEK_Faded'))
CAP = 37.76
AFT, LENGTH, HEIGHT = 7458, 1038, 48
PPMM = 6

# Cut outlines on a 38-unit cap. A pair is a straight cut, six numbers
# are two control points and the end of a cubic. Inside cuts leave counters.
O = [(14.8,0), (24.6,0,29.6,5.2,29.6,14), (29.6,24),
     (29.6,32.8,24.6,38,14.8,38), (5,38,0,32.8,0,24), (0,14),
     (0,5.2,5,0,14.8,0)]
Oi = [(14.8,6.3), (9.8,6.3,7.4,9,7.4,14), (7.4,24),
      (7.4,29,9.8,31.7,14.8,31.7), (19.8,31.7,22.2,29,22.2,24),
      (22.2,14), (22.2,9,19.8,6.3,14.8,6.3)]
P = [(0,38),(0,0),(15.9,0),(24.5,0,28,3.4,28,11.7),
     (28,19.7,24.2,23.7,15.6,23.7)]
Pi = [(7.5,6.2),(7.5,17.5),(15,17.5),(19.5,17.5,20.6,16.,20.6,11.7),
      (20.6,7.8,19.5,6.2,15,6.2)]
CUTS = {
    'D': (29, [(0,1.1),(0,.4,.4,0,1.1,0),(13.8,0),(25,0,29,4.,29,13.7),(29,24.3),
               (29,34.,25,38,13.8,38),(1.1,38),(.4,38,0,37.6,0,36.9)],
              [(7.5,6.3),(7.5,31.7),(13.5,31.7),(19.8,31.7,21.5,29.4,21.5,24),
               (21.5,14),(21.5,8.6,19.8,6.3,13.5,6.3)]),
    'O': (29.6,O,Oi),
    'N': (29.6, [(0,38),(0,0),(7.6,0),(22.6,24.6),(22.6,0),(29.6,0),
                 (29.6,38),(22.1,38),(7,13.4),(7,38)]),
    'T': (28, [(0,0),(28,0),(28,6.6),(17.8,6.6),(17.8,38),
               (10.2,38),(10.2,6.6),(0,6.6)]),
    'S': (28, [(27.4,10.9),(27,3.5,22.3,0,14,0),(5.9,0,.7,4.2,.7,11),
               (.7,17.6,4.8,20.1,10.2,21.4),(16,22.8),
               (19.4,23.6,20.6,25,20.6,27.6),(20.6,30.4,18.2,32,14,32),
               (9.3,32,7,30,6.9,26.4),(0,26.4),(0,34.1,5.4,38,14,38),
               (22.8,38,28,34,28,27),(28,20,23.8,17.6,17.6,16),
               (12,14.6),(9,13.8,8,12.5,8,10.3),(8,7.6,10.4,6,13.9,6),
               (18,6,20.1,7.8,20.5,10.9)]),
    'E': (25.7, [(0,0),(25.7,0),(25.7,6.3),(7.5,6.3),(7.5,15.4),
                 (23.2,15.4),(23.2,21.6),(7.5,21.6),(7.5,31.7),(25.7,31.7),
                 (25.7,38),(0,38)]),
    'P': (28,P+[(7.5,23.7),(7.5,38)],Pi),
    'A': (32, [(0,38),(11.3,0),(20.7,0),(32,38),(24.2,38),(21.9,29.5),
               (10.1,29.5),(7.8,38)], [(11.2,23.4),(15.35,7.45),
                                        (16.65,7.45),(20.8,23.4)]),
    'M': (36, [(0,38),(0,0),(8.5,0),(18,21.3),(27.5,0),(36,0),(36,38),
               (29,38),(29,13.3),(21,31.3),(15,31.3),(7,13.3),(7,38)]),
    'R': (30.5,P[:-1]+[(28,17.1,25.7,20.7,20.9,22.5),(30.5,38),
                        (21.9,38),(13.6,23.7),(7.5,23.7),(7.5,38)],Pi),
    'C': (29.1, [(29.1,12.6),(28.6,4.5,23.8,0,14.8,0),
                 (5,0,0,5.2,0,14),(0,24),(0,32.8,5,38,14.8,38),
                 (23.8,38,28.6,33.5,29.1,25.4),(21.8,25.4),
                 (21.4,29.7,19.3,31.7,14.8,31.7),(9.8,31.7,7.4,29,7.4,24),
                 (7.4,14),(7.4,9,9.8,6.3,14.8,6.3),
                 (19.3,6.3,21.4,8.3,21.8,12.6)]),
    'H': (29, [(0,0),(7.5,0),(7.5,15.4),(21.5,15.4),(21.5,0),(29,0),
               (29,38),(21.5,38),(21.5,21.9),(7.5,21.9),(7.5,38),(0,38)]),
}


def _outline(cuts, offset, scale):
    pts = [cuts[0]]
    for v in cuts[1:]:
        if len(v) == 2:
            pts.append(v)
        else:
            a,b,c,d = np.array([pts[-1], v[:2], v[2:4], v[4:]])
            t = np.arange(1,17)[:,None]/16.
            u = 1-t
            pts.extend(u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d)
    p = np.asarray(pts+[pts[0]],dtype=float)
    p[:,0] += offset
    p[:,1] = HEIGHT*.5 + (p[:,1]/38.-.5)*CAP
    return p*scale


def _cut(mask, letter, left, scale):
    """Mark the crossings of each scanline for even-odd filling."""
    _,*contours = CUTS[letter]
    for path in contours:
        p = _outline(path,left,scale)
        for a,b in zip(p[:-1],p[1:]):
            if a[1] > b[1]:
                a,b = b,a
            low,high = np.ceil([a[1]-.5,b[1]-.5]).astype(int)
            if high <= low:
                continue
            y = np.arange(low,high)
            x = a[0] + (y+.5-a[1])*(b[0]-a[0])/(b[1]-a[1])
            mask[y,np.floor(x+.5).astype(int)] ^= 1


def _spray(text, start, stop, seed):
    s = 2*PPMM
    mask = np.zeros((HEIGHT*s,LENGTH*s),dtype=np.uint8)
    widths = [CUTS[c][0] for c in text if c!=' ']
    # Open the tracking of the narrow, foreshortened letters within each
    # measured run. Keep the two word spaces distinct at shooting distance.
    space = 31.75 if text.startswith('DO') else 27.
    # Give facing uprights room. The bowl of the P can tuck over the
    # sloping A, and the O under the overhanging T. Distances in mm.
    kern = {'DO':.7, 'NO':.9, 'OT':-2.3, 'ST':-.7, 'TE':-.5, 'EP':1.9,
            'NE':1.85, 'PA':-2.65, 'AS':-.55, 'MA':0., 'AR':.2,
            'RC':-.85, 'CH':-.5, 'HE':1.9, 'ER':.6}
    pairs = [a+b for a,b in zip(text,text[1:]) if ' ' not in (a,b)]
    available = start-stop-sum(widths)-text.count(' ')*space
    tracking = (available-sum(kern[p] for p in pairs))/len(pairs)
    x = AFT-start
    webs = []
    for j,c in enumerate(text):
        if c==' ':
            continue
        if j:
            x += space if text[j-1]==' ' else tracking+kern[text[j-1:j+1]]
        w = CUTS[c][0]
        _cut(mask,c,x,s)
        # Short vertical webs across the bowls and A crossbar. P and R
        # are cut from the right to leave their strong upright intact.
        if c in 'DOA':
            y = HEIGHT/2 if c=='A' else 0
            half = .85 if c=='A' else 1.10
            webs.append((x+w/2-half,y,x+w/2+half,HEIGHT))
        if c in 'PR':
            y = HEIGHT/2-7.2
            webs.append((x+17,y-.9,x+w+1,y+.9))
        x += w
    np.bitwise_xor.accumulate(mask,axis=1,out=mask)
    for x0,y0,x1,y1 in webs:
        mask[round(y0*s):round(y1*s),round(x0*s):round(x1*s)] = 0
    film = mask.reshape(HEIGHT*PPMM,2,LENGTH*PPMM,2).mean(axis=(1,3),dtype='f')
    # A lightly feathered spray edge. Confine abrasion to its outer band,
    # with a much lower variation in solid pigment inside the cut.
    rng = np.random.default_rng(seed)
    def soften(a,r):
        for axis in (0,1):
            a = sum(np.roll(a,k,axis=axis) for k in range(-r,r+1))/(2*r+1)
        return a
    tooth = rng.standard_normal(film.shape,dtype='f')
    wear = soften(tooth,3)*7.
    patch = soften(tooth,14)*29.
    rim = soften(film,3)
    cover = np.clip(.5 + (rim-.5)*1.56+.125*wear+.075*tooth,0.,1.)
    # Larger patches of chalking where the spray was thinner. The
    # occasional scuff can graze an edge, never eat across a stroke.
    edge = np.clip((.96-soften(film,10))*2.7,0.,1.)
    rub = edge*np.clip((.08-.63*wear-.37*patch)*.40,0.,.73)
    # A little less pigment survived on the forward, faded run.
    density = .940 if text.startswith('DO') else .895
    depth = np.clip(density+.032*wear+.055*patch+.021*tooth,.78,.975)
    # The envelope of the actual plate stays sharp. A little dry overspray
    # can fall outside it, always fainter than a half-covered texel.
    cover = np.minimum(cover, .55*film+.45*rim)
    return cover*depth*(1-rub)


def _paint_mask():
    w,h = LENGTH*PPMM,HEIGHT*PPMM
    rgba = np.zeros((h,w,4),dtype='f')
    for i,(text,start,stop,_) in enumerate(RUNS):
        rgba[:,:,i] = _spray(text,start,stop,37604+i)
    rgba[:,:,3] = 1.
    im = bpy.data.images.new('S4_Strake cuts',w,h,alpha=False,is_data=True)
    im.colorspace_settings.name = 'Non-Color'
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im


def _register(mesh):
    """Develop the upper skin in the same coordinates as CHEEK. Each vertex
    already carries its distances to the root and tip in CHEEK_Chord."""
    uv = mesh.uv_layers.new(name='S4_Strake',do_init=False)
    chord = mesh.attributes['CHEEK_Chord'].data
    values = []
    for v,d in zip(mesh.vertices,chord):
        inner,outer,_ = d.vector
        side = inner+.014 - .543*(inner+outer+.014)
        values.append(((AFT-1000*v.co.x)/LENGTH,.5+1000*side/HEIGHT))
    for face in mesh.polygons:
        if face.normal.z > .5:
            for i in face.loop_indices:
                uv.data[i].uv = values[mesh.loops[i].vertex_index]
    return uv.name


def apply():
    blade = bpy.data.objects.get('CHEEK_Strake.Blade.S')
    old = bpy.data.objects.get('CHEEK_Strake.Warning.S')
    if blade is None or old is None:
        return
    # Keep the blade's roughness, grazing reflections and clear-coat normal.
    # Change only the pigment, on the visible side of this aircraft alone.
    slot = blade.material_slots['CHEEK_Blade']
    coat = slot.material.copy()
    coat.name = 'S4_Strake enamel'
    t = coat.node_tree
    node = _nodes(t)
    base = t.nodes['Principled BSDF'].inputs['Base Color']
    colour = base.links[0].from_socket
    chart = node('Strake coordinates','UVMap',-1670,-2500,uv_map=_register(blade.data))
    paint = node('Stencil coverage','TexImage',-1410,-2500,chart.outputs[0],
                 image=_paint_mask(),extension='CLIP',interpolation='Linear')
    channels = node('Cut masks','SeparateXYZ',-1030,-2500,paint.outputs[0])
    for i,(text,_,_,red) in enumerate(RUNS):
        ink = bpy.data.materials[red].diffuse_color[:]
        colour = node(text,'MixRGB',-760+260*i,-2260,
                      channels.outputs[i],colour,ink).outputs[0]
    t.links.new(colour,base)
    slot.material = coat
    # Remove the two fragment runs. No second surface, shadow or parallax.
    fragments = old.data
    bpy.data.objects.remove(old,do_unlink=True)
    if not fragments.users:
        bpy.data.meshes.remove(fragments)
