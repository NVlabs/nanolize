"""AS-506, launch morning. Joint details reconstructed for the port by arm 2.
The rising vehicle carries all the metal and coatings. No free ice here.
"""
from math import pi, tau, cos, sin, radians, hypot
import random
import base as b
import shared as s
from region_stack import (Fittings, Surface, SEED, SKIRT_FLUTES, INTER_FLUTES,
                          _place, _xyz, _chord, Q, R)


def _finish(sh):
    return tuple(sh.p.inputs[key].links[0].from_socket
                 for key in ('Base Color','Roughness','Normal'))


def _multiply(sh,x,y,l):
    v=sh.make('VectorMath',l)
    v.operation='SCALE'
    sh.put(v.inputs[0],x)
    sh.put(v.inputs['Scale'],y)
    return v.outputs[0]


def _time(sh):
    """Speed of film draining off the outside of the flange is in range time."""
    flow=sh.make('Value',2,'Range time')
    for f,t in b.samples(1,1):
        flow.outputs[0].default_value=t
        flow.outputs[0].keyframe_insert('default_value',frame=f)
    a=sh.mat.node_tree.animation_data.action
    a.name='STACK_Water draining from joins'
    return flow.outputs[0]


def _distance_below(sh,z):
    # Only the down-slope side of each flange. Above the ledge the paint is clean.
    d=sh.math('SUBTRACT',25.30,z,1)
    for h in (18.675,11.922,10.31,6.786):
        y=sh.math('SUBTRACT',h,z,1)
        val=sh.math('MULTIPLY_ADD',sh.math('LESS_THAN',y,-.012,2),28.,3,y)
        d=sh.math('MINIMUM',d,val,4)
    return d


def pressed_finish(dark,mt):
    """Thin, broken trails left by wash and condensate in the low pans.
    The very ends are new and wet, the long diffuse lines underneath are old.
    A different press and pass of the spray gun for adjoining sheets.
    """
    m=mt['carbon' if dark else 'porcelain'].copy()
    m.name='STACK_Pressed '+('carbon' if dark else 'porcelain')
    sh=Surface(m,b.datum())
    painted,matte,normal=_finish(sh)
    stamp=sh.make('Attribute',1,'Gauge and primer')
    stamp.attribute_name='STACK_press'
    balance=stamp.outputs['Fac']
    x,y,z=sh.make('SeparateXYZ',0).outputs
    sh.put(x.node.inputs[0],sh.xyz)
    d=_distance_below(sh,z)
    stain=sh.noise(sh.scale(sh.xyz,(1,1,.147)),11.7,3.4,.55,name='Tarnished bedding')
    rag=sh.noise(sh.xyz,27.,3.8,.62,name='Fretting')
    grooves=sh.noise(sh.scale(sh.xyz,(1.,1.,.014)),24.,2.2,.53,name='Runoff from lip')
    water=sh.remap(grooves,.515,.68,0.,1.,3,'Water paths')
    edge=sh.remap(d,.012,.231,1.,0.,5)
    mud=sh.math('MULTIPLY',edge,sh.remap(rag,.24,.69,.86,.12,5),6)
    mist=sh.remap(d,.006,sh.remap(stain,.32,.72,.07,.89,3),1.,0.,5)
    old=sh.math('MULTIPLY_ADD',mist,sh.remap(grooves,.24,.69,.08,.47,5),6,mud)
    # Sparse trails lengthen and brighten as the runoff enters a fresh stretch.
    travel=sh.math('MULTIPLY_ADD',_time(sh),.171,4,.39)
    reach=sh.math('MULTIPLY',water,travel,5)
    fade=sh.remap(sh.math('SUBTRACT',reach,d,6),-.018,.065,0.,1.,7)
    damp=sh.math('MULTIPLY',fade,sh.remap(stain,.32,.61,.06,.94,5),8)
    wash=sh.math('MULTIPLY_ADD',damp,.91,8,old)
    # The front rack catches sun. Temper the highlights with the flatter
    # zinc primer at the apex, and keep detail in the black channels.
    coat=sh.remap(balance,.0,1.,.55 if dark else .613,2.15 if dark else 1.156,6)
    layer=_multiply(sh,painted,coat,7)
    surf=sh.remap(wash,.01,1.25,0.,.244 if dark else .697,9,'Edges of wet sheets')
    sh.pigment(surf,layer,s._rgba('766B5F' if dark else '716755'),10)
    damped=sh.math('MULTIPLY_ADD',damp,-.30,8,matte)
    satin=sh.math('MULTIPLY_ADD',balance,.169,9,sh.math('SUBTRACT',damped,.076,8))
    sh.put(sh.p.inputs['Roughness'],sh.math('MAXIMUM',.141,satin,10))
    coats=sh.math('MULTIPLY_ADD',damp,.35,9,.122)
    sh.put(sh.p.inputs['Coat Weight'],coats)
    film=sh.bump(damp,.00135,.88,9,normal,'Last of the water')
    sh.put(sh.p.inputs['Normal'],film)
    sh.put(sh.p.inputs['Coat Normal'],film)
    # A soft paint return over the first ridge at station II. On the real
    # article the mask was pulled around flutes, never over the stencilled II.
    current=sh.p.inputs['Base Color'].links[0].from_socket
    h=sh.math('ABSOLUTE',x,l=1)
    whiskers=sh.remap(rag,.26,.77,-.003,.015,5)
    feather=sh.remap(sh.math('SUBTRACT',h,whiskers,6),-.004,.007,1.,0.,8)
    sh.pigment(sh.math('MULTIPLY',feather,.36 if dark else .85,9),
               current,s._rgba('968D7F' if dark else '453F39'),11)
    return m


def stamped(k,mt):
    paint={key:pressed_finish(key=='carbon',mt) for key in ('porcelain','carbon')}
    for name,n in (('SV.Thrust skirt',SKIRT_FLUTES),('SV.Intertank',INTER_FLUTES)):
        o=b.obj(name)
        for sl in o.material_slots:
            for label,m in paint.items():
                if sl.material==mt[label]:sl.material=m
        a=o.data.attributes.new('STACK_press','FLOAT','POINT')
        rng=random.Random(603+n)
        # Calendering is deepest near the folds. Slots are consistent around
        # the circumference. Each neighbouring panel has its own base finish.
        shade=.54
        pitch=(.37,.32,.43,.52,.59,.59,.53,.46,.39,.32,.38,.43)
        length=0
        gauges=[]
        for i in range(n):
            if length==0:
                length=rng.randint(3,9)
                shade=rng.uniform(-.11,.153)
            length-=1
            off=shade+rng.uniform(-.038,.038)
            if rng.random()<.109:off-=.12
            gauges.extend(p+off for p in pitch)
        for i,d in enumerate(a.data):
            d.value=gauges[i%len(gauges)]+rng.uniform(-.064,.064)


def _flush(batch,az,u,z,x,r,face,edge,phase,n=8):
    """The primed return round a countersunk head. Back buried in the sheet."""
    batch.spun(az,u,z,((x-.0008,r,None),(x+.0019,r*.81,edge)),n,phase,face)


def _cover(batch,a,z,w,h,tone,seal,edge,rng):
    front=5.079
    batch.panel(a,0.,z,5.048,5.066,w+.018,h+.018,seal,.047,.003,curve=True)
    batch.panel(a,0.,z,5.064,front,w,h,tone,.044,.004,curve=True,side=edge)
    # The latch is slightly off centre on the swing side.
    batch.panel(a,.026,z+.013,front-.002,front+.003,.079,.048,edge,.009,.001)
    batch.panel(a,.026,z+.010,front+.0025,front+.006,.062,.018,seal,.004,.001)
    for j in range(8):
        u=(w/2-.029)*(-1,1,1,-1,0,0,-1,1)[j]
        v=(h/2-.031)*(-1,-1,1,1,-1,1,0,0)[j]
        x=front-(w/2-.027)**2/(2*front)
        m=rng.choice((edge,edge,'cap',tone,'dull'))
        batch.stud(a,u,z+v,x,.0105,m,7,rng.uniform(-pi,pi),.005,True)


def bay_hardware(k,mt):
    """Press buttons and inspection lids clustered at webs. Four small
    groups of bright new crowns where the fastener bank has been reworked.
    """
    rng=random.Random(506113)
    batch=Fittings(k,mt,b.datum(),'Web fasteners')
    intervals=((5.563,6.744),(6.84,10.28),(10.364,11.868))
    for i in (40,41,45,48,49,53,55,56,57,61,62,66,69,70,74):
        a=(i+.71)*tau/SKIRT_FLUTES
        dark=i>=56
        face='black' if dark else 'white'
        edge='shadow' if dark else 'off'
        for j,(lo,hi) in enumerate(intervals):
            if j==0 and 52<=i<=59:continue
            if j==2 and i in (40,61):continue
            holes=(lo+.067,lo+.154,hi-.068) if j!=1 else (
                   lo+.06,lo+.162,lo+.384,hi-.278,hi-.168,hi-.066)
            for h in holes:
                m=rng.choice((face,edge,face,'dull' if not dark else 'burnt'))
                if i in (48,55,56,66) and h<7.29:m='cap'
                _flush(batch,a,rng.uniform(-.005,.006),h+rng.uniform(-.001,.001),
                      5.028,rng.uniform(.010,.013),m,'dull' if not dark else 'black',rng.random())
    # Reinstalled banks at the end of a repair, cropped-off sealant on one side.
    for i in (45,49,52,56,58,65,69):
        a=(i+.221)*tau/SKIRT_FLUTES
        for h in (7.408,7.515,8.105,8.564,8.977,9.372,9.464):
            _flush(batch,a,.0,h,5.056,.0093,
                   rng.choice(('white','off','cap') if i<56 else ('black','shadow','dull')),
                   'dull' if i<56 else 'black',rng.random(),7)
    batch.end()
    batch=Fittings(k,mt,b.datum(),'Inspection lids')
    for i,h,w,d in ((42.3,8.896,.305,.397),(50.22,10.638,.227,.213),
                    (60.4,7.86,.24,.305),(62.23,11.35,.29,.348),(67.24,9.70,.38,.263)):
        pale=i<56
        _cover(batch,i*tau/SKIRT_FLUTES,h,w,d,'light' if pale else 'dark',
               'dull' if pale else 'seal','off' if pale else 'black',rng)
    batch.end()


def fin_square(k):
    """Fresh stencil enamel on the brushed panels. Ink pulled with the mask
    in a few spots, tide marks blown off the upper spar."""
    m=k.mat('Stencilled fin porcelain','E6E3D8',.105,.412)
    sh=Surface(m,None)
    xyz=sh.make('SeparateXYZ',0)
    sh.put(xyz.inputs[0],sh.xyz)
    x,y,z=xyz.outputs
    shad=sh.noise(sh.scale(sh.xyz,(1,1,.102)),16,3,.55,name='Laps in paint')
    runs=sh.noise(sh.scale(sh.xyz,(1,1,.059)),46,2.5,.63,name='Rinsed coating')
    lost=sh.noise(sh.xyz,75,3.5,.67,name='Torn return')
    dx=sh.math('SUBTRACT',.36,sh.math('ABSOLUTE',x,l=1),2)
    dz=sh.math('SUBTRACT',.43,sh.math('ABSOLUTE',z,l=1),2)
    d=sh.math('MINIMUM',dx,dz,3)
    lip=sh.remap(d,.002,.034,1.,0.,4)
    stain=sh.remap(runs,.605,.733,.0,.42,4)
    wipe=sh.remap(z,-.31,.43,.125,1.,5)
    patch=sh.math('MULTIPLY_ADD',stain,wipe,6,sh.math('MULTIPLY',lip,.082,5))
    patch=sh.math('MULTIPLY_ADD',shad,.18,7,patch)
    sh.pigment(patch,s._rgba('EFEDE0'),s._rgba('867D6A'),8)
    paint=sh.p.inputs['Base Color'].links[0].from_socket
    teeth=sh.math('MULTIPLY_ADD',lost,.042,4,-.0216)
    chip=sh.remap(sh.math('SUBTRACT',teeth,d,5),-.0018,.0012,0.,.93,7)
    sh.pigment(chip,paint,s._rgba('625E50'),9)
    sh.put(sh.p.inputs['Metallic'],sh.math('MULTIPLY_ADD',chip,.64,7,.107))
    sh.put(sh.p.inputs['Roughness'],sh.remap(shad,.24,.69,.31,.60,6))
    sh.put(sh.p.inputs['Normal'],sh.bump(lost,.00029,.52))
    return m


def _gores(mt,which):
    """Dark thermal cladding up to the rolled edge. Above it a line of primer,
    rivet stains and streaks follow each gore down the actual divergent slope.
    """
    m=mt[which].copy()
    m.name='STACK_Cowl '+which
    sh=Surface(m,None)
    paint,matte,norm=_finish(sh)
    xyz=sh.make('SeparateXYZ',0)
    sh.put(xyz.inputs[0],sh.xyz)
    x,y,z=xyz.outputs
    a=sh.math('ARCTAN2',y,sh.math('SUBTRACT',x,s.SV_F1_RING,1),2)
    if which=='aft':
        seam=sh.math('MULTIPLY_ADD',a,12/pi,3,.5)
    else:
        aa=sh.math('ABSOLUTE',a,l=2)
        # At the half shell the splices are at .154, .555, .995 and 1.36 rad.
        i=sh.math('LESS_THAN',aa,.35,3)
        j=sh.math('GREATER_THAN',aa,1.175,3)
        l=sh.math('GREATER_THAN',aa,.775,3)
        middle=sh.math('MULTIPLY_ADD',l,.440,4,.555)
        center=sh.math('MULTIPLY_ADD',i,-.401,4,sh.math('MULTIPLY_ADD',j,.365,4,middle))
        seam=sh.math('MULTIPLY',sh.math('SUBTRACT',aa,center,5),2.38,6)
    coord=sh.make('CombineXYZ',3,'Along the seams')
    sh.put(coord.inputs[0],sh.math('MULTIPLY',a,1.733,2))
    sh.put(coord.inputs[1],sh.math('MULTIPLY',z,.081,2))
    sh.put(coord.inputs[2],sh.math('MULTIPLY',y,.034,2))
    u=coord.outputs[0]
    rolled=sh.noise(u,3.2,3.7,.53,4,'Rolled sheet')
    caught=sh.noise(u,31,3.3,.62,4,'Trailing wipe')
    grain=sh.noise(sh.xyz,28.,4.4,.57,3,'Variation in primer')
    nearest=sh.math('ABSOLUTE',sh.math('PINGPONG',seam,.5,6),l=6)
    width=sh.remap(caught,.27,.679,.009,.184,5)
    splice=sh.remap(nearest,.007,width,1.,0.,7)
    skirt=which=='aft'
    end=sh.math('SUBTRACT',5.5 if skirt else 5.542,z,4)
    if not skirt:end=sh.math('ABSOLUTE',end,l=4)
    rim=sh.remap(end,.008,sh.remap(caught,.29,.717,.05,.29,5),1.,0.,6)
    layer=sh.math('MULTIPLY_ADD',splice,.76,7,rim)
    grime=sh.math('MULTIPLY',sh.remap(grain,.27,.76,.17,.82,6),layer,7)
    water=sh.remap(caught,.556,.737,.0,.26 if skirt else .20,6)
    breakage=sh.math('MULTIPLY_ADD',water,sh.remap(rolled,.31,.72,.15,1.,5),8,grime)
    # Worn-through shoulder of the sealant. Polished to the backing only here.
    dry=sh.remap(rolled,.25,.67,.79 if skirt else .864,1.17 if skirt else 1.093,6)
    orig=_multiply(sh,paint,dry,8)
    dark=which=='carbon'
    patina='99816C' if skirt else '66594B' if dark else '645C50'
    sh.pigment(sh.remap(breakage,.02,1.1,.0,.34 if dark else .685,8),
               orig,s._rgba(patina),10)
    var=sh.math('MULTIPLY_ADD',rolled,.287,7,sh.math('SUBTRACT',matte,.145,6))
    sh.put(sh.p.inputs['Roughness'],sh.math('MAXIMUM',.184,
            sh.math('MULTIPLY_ADD',breakage,-.20,8,var),10))
    sh.put(sh.p.inputs['Normal'],sh.bump(layer,.0019,.56,10,norm,'Strip seal'))
    return m


def _hatch(batch,a,z,w,h,rng,white):
    """Stepped inspection cover rolled to the cowl surface, with a rubber
    rebate and a low retaining lip over the quick-turn fasteners."""
    from region_stack import _cowl_radius, _cowl_pin
    radius=_cowl_radius(z)
    mid='white' if white else 'dark'
    mat='off' if white else 'black'
    corner=.03
    def ring(inset,lift):
        x0=w/2.-inset
        y0=h/2.-inset
        c=corner-.61*inset
        outline=((-x0+c,-y0),(0,-y0),(x0-c,-y0),(x0,-y0+c),
                 (x0,y0-c),(x0-c,y0),(0,y0),(-x0+c,y0),(-x0,y0-c),(-x0,-y0+c))
        j=len(batch.v)
        for u,v in outline:
            batch.v.append(_xyz(a+u/radius,_cowl_radius(z+v)+lift,z+v))
        return j
    ring(0,-.003)
    for d,t,surface in ((.001,.005,mat),(.006,.009,mat),(.01,.009,'dull'),
                       (.013,.006,'felt'),(.017,.006,'felt'),(.019,.009,mid)):
        j=ring(d,t)
        batch.join(j-10,10,surface)
    for side in (-1,1):
        face=(j+1,j+2,j+3,j+4,j+5,j+6) if side>0 else (j+6,j+7,j+8,j+9,j,j+1)
        batch.face(face,mid)
        for v in (-h/2+.049,.006,h/2-.049):
            u=a+side*(w/2-.048)/radius
            pt=len(batch.v)
            _cowl_pin(batch,u,z+v,.013,rng.choice((mat,'cap','dull')))
            for n in range(pt,len(batch.v)):
                x,y,h0=batch.v[n]
                f=1+.009/_cowl_radius(h0)
                batch.v[n]=(x*f,y*f,h0)


def fairing_detail(k,mt):
    from region_stack import SECONDARY,_cowl_pin
    coats={mt[src]:_gores(mt,src) for src in ('aft','porcelain','carbon')}
    square=fin_square(k)
    rng=random.Random(11071)
    for letter in SECONDARY:
        p=b.fin(letter)
        for o in p.children:
            if o.name.startswith('SV.ID patch'):
                o.material_slots[0].material=square
            if o.name.startswith('SV.Engine cowl'):
                for slot in o.material_slots:
                    if slot.material in coats:slot.material=coats[slot.material]
        # A is picked up by the deck and port lenses, C only at the edge.
        if letter=='D':continue
        batch=Fittings(k,mt,p,'Shroud closeouts '+letter)
        if letter=='A':
            _hatch(batch,1.163,6.438,.254,.334,rng,True)
            _hatch(batch,.761,8.263,.230,.182,rng,True)
            _hatch(batch,.420,5.056,.28,.19,rng,False)
        else:
            _hatch(batch,-.800,6.01,.245,.37,rng,False)
        sign=1 if letter=='A' else -1
        for a in (.163,.563,1.003,1.37):
            for z in (5.611,5.769,6.297,6.539,7.656,7.828,8.616,8.94):
                _cowl_pin(batch,sign*(a+.008),z,.014,rng.choice(
                     ('white','off','dull','off','cap') if sign>0 else ('black','dark','burnt')))
        # Stop the sealant under the shoulder. Retainer pairs cluster near
        # each sheet edge, with an extra screw on two of the replacement panels.
        for j in range(5):
            t=sign*(j+.5)*pi/12
            for offset in (-.012,.009):
                _cowl_pin(batch,t+offset,5.298+rng.uniform(-.018,.019),
                          .016,rng.choice(('dull','cap','burnt')))
        batch.end().location.x=s.SV_F1_RING


def break_line(xyz,weights,primary,stage):
    """The thin feet of the sheet fracture first. Narrow notches end in the
    flange. Warp only the few rows at each end, with a monotone falloff so the
    neighbouring triangles cannot turn inside out. Keep the adhesion order."""
    import numpy as np
    from region_stack import _waver
    rng=np.random.default_rng(166+('SIC','SII','SIVB').index(stage))
    rows,cols=weights.shape
    reach=.414 if primary else .20
    bands=13 if primary else 8
    z=xyz[:,2].reshape(rows,cols)
    for index,top in enumerate((False,True)):
        sl=slice(None,bands) if not top else slice(-1,-1-bands,-1)
        macro=_waver(rng,(2,cols),27,1)[0]
        micro=_waver(rng,(2,cols),98,1)[0]
        chips=np.clip(.59*macro+.4*micro+.84*(.43-weights[sl][0]),0.,1.)
        chips*=reach*(.57+.43*rng.random(cols))
        # Account for original jitter along each meridian. Compress by
        # physical distance so the last two rows never fold over one another.
        strip=z[sl]
        depth=abs(strip[-1]-strip[0])
        cut=np.minimum(chips,.61*depth)
        strip+=(-1 if top else 1)*abs(strip-strip[-1])/depth*cut


def crust(k,stage,ice,thick,weak):
    """Keep the photographed white of the outer deposit, a deeper blue on
    fresh fracture faces, and uneven opacity over thinning, wet spots. All
    four decals see the same mask and the same colder substrate."""
    import numpy as np
    primary=stage=='SIC'
    m=ice.material_slots[0].material.copy()
    m.name='STACK_Coarse rime '+stage
    ice.material_slots[0].material=m
    sh=Surface(m,ice.parent)
    cloud=sh.noise(sh.xyz,2.75 if primary else 4.1,3,.6,1,'Loose grains')
    grain=sh.noise(sh.xyz,12.,3.1,.59,1,'Agglomeration')
    # Regular facet spacing must never become the plate pattern. The granular
    # field and thickness sit in vehicle coordinates while the mask moves.
    density=np.clip((thick-(.018 if primary else .007))/
                    (.023 if primary else .013)-.15*weak,0.,1.)
    values=ice.data.attributes.new('STACK_density','FLOAT','POINT')
    values.data.foreach_set('value',np.ascontiguousarray(density.ravel(),dtype='f'))
    cover=sh.make('Attribute',1,'Thickness')
    cover.attribute_name=values.name
    a=sh.math('MULTIPLY_ADD',grain,.37,3,sh.math('MULTIPLY',cloud,.63,2))
    trace=sh.math('MULTIPLY_ADD',cover.outputs['Fac'],.44,4,sh.math('MULTIPLY',a,.56,3))
    sh.pigment(sh.remap(trace,.14,.654,0.,1.,6),
               s._rgba('C0CCD1' if primary else 'B6C4C7'),s._rgba('F9FDFB'))
    # A light break, 1–2 pixels at the long lens, with a cool edge in shade.
    seam=k.mat('Ice cross section','A6B6B8',.012,.55,noise=17,bump=.0027)
    ice.data.materials.append(seam)
    ice.modifiers['SV.Broken edges'].material_offset_rim=1
    sh.put(sh.p.inputs['Roughness'],sh.remap(trace,.1,.71,.544,.865,6))


def upper_paint(k,mt):
    """Faint changes in finish of the warmer insulated panels, behind the
    red stencils. The LH2 shoulder carries a thin damp wash below the rime."""
    for stage,name in (('SII','SV.Tank'),('SIVB','SV.Hydrogen')):
        p=b.datum(stage)
        warm=k.mat('Insulation '+stage,'DEDACF',.045,.491)
        sh=Surface(warm,p)
        lay=sh.noise(sh.scale(sh.xyz,(1,1,.32)),2.02,3,.47,name='Foam layup')
        mottled=sh.noise(sh.xyz,1.01,4,.58,name='Binder')
        streaks=sh.noise(sh.scale(sh.xyz,(1,1,.056)),5.82,3,.64,name='Condensate')
        band=sh.remap(sh.z(),52.43 if stage=='SII' else 77.52,
                      51.01 if stage=='SII' else 76.,.0,.84,4)
        chill=sh.math('MULTIPLY',sh.remap(streaks,.33,.72,0.,.48,5),band,6)
        shade=sh.math('MULTIPLY_ADD',lay,.61,4,sh.math('MULTIPLY',mottled,.39,3))
        shade=sh.math('SUBTRACT',shade,chill,7)
        sh.pigment(sh.remap(shade,-.08,.847,0.,1.,8),
                   s._rgba('B3B3A9'),s._rgba('EDEBDF'))
        sh.put(sh.p.inputs['Roughness'],sh.remap(shade,.06,.79,.29,.64,8))
        sh.put(sh.p.inputs['Normal'],sh.bump(lay,.007,.69))
        for o in p.children:
            if o.name.startswith(name) and o.material_slots[0].material==mt['porcelain']:
                o.material_slots[0].material=warm


def pressure_paint(mt,dark):
    """Butt welds dressed flush. Warm S-IC tank has no cryogenic coating,
    just thin satin enamel and a few streaks drawn off the rolled seams."""
    m=mt['carbon' if dark else 'porcelain'].copy()
    m.name='STACK_Tank '+('ink' if dark else 'white')
    sh=Surface(m,b.datum())
    paint,matte,normal=_finish(sh)
    xyz=sh.make('SeparateXYZ',0)
    sh.put(xyz.inputs[0],sh.xyz)
    x,y,z=xyz.outputs
    field=sh.noise(sh.scale(sh.xyz,(1.0,1.0,.74)),1.64,3,.53,name='Primer')
    spray=sh.noise(sh.scale(sh.xyz,(1.,1.,.196)),4.06,3,.53,name='Fan of spray')
    vertical=sh.noise(sh.scale(sh.xyz,(1.,1.,.027)),22.7,3.5,.60,name='Runs')
    grit=sh.noise(sh.xyz,34.,3.,.62,name='Trimming the tape')
    w1=sh.math('SUBTRACT',z,13.56,1)
    w2=sh.math('SUBTRACT',z,16.89,1)
    nearest=sh.math('MINIMUM',sh.math('ABSOLUTE',w1,l=2),sh.math('ABSOLUTE',w2,l=2),3)
    joint=sh.remap(nearest,.014,sh.remap(spray,.285,.72,.046,.201,4),1.,0.,5)
    repair=sh.math('MULTIPLY_ADD',joint,sh.remap(grit,.3,.69,.22,.78,5),6,0.)
    flange=sh.math('SUBTRACT',18.65,z,1)
    head=sh.math('MINIMUM',flange,sh.math('SUBTRACT',z,12.037,1),2)
    damp=sh.remap(head,.014,sh.remap(vertical,.445,.743,.059,1.261,4),1.,0.,5)
    tide=sh.math('MULTIPLY',damp,sh.remap(spray,.33,.686,.076,.83,4),6)
    flaking=sh.math('MULTIPLY_ADD',repair,.356,7,tide)
    # At the centre of the field large changes are gloss alone. Keep the
    # dust and pale rubbed marks close to where there is a working edge.
    lap=sh.math('MULTIPLY_ADD',spray,.71,4,sh.math('MULTIPLY',field,.29,3))
    gain=sh.remap(lap,.288,.725,.48 if dark else .873,1.802 if dark else 1.083,5)
    tone=_multiply(sh,paint,gain,6)
    a=sh.remap(flaking,.011,1.,0.,.228 if dark else .317,7)
    sh.pigment(a,tone,s._rgba('726B5E' if dark else '716855'),9)
    value=sh.p.inputs['Base Color'].links[0].from_socket
    toward=sh.math('MINIMUM',sh.math('ABSOLUTE',x,l=2),
                   sh.math('ABSOLUTE',y,l=2),3)
    # Keep a fine return of the neighbouring colour along the cardinal seams.
    pulled=sh.math('MULTIPLY_ADD',grit,.034,4,-.015)
    taper=sh.remap(sh.math('SUBTRACT',toward,pulled,5),-.001,.003,1.,0.,6)
    a=sh.math('MULTIPLY',taper,.263 if dark else .689,7)
    sh.pigment(a,value,s._rgba('887F74' if dark else '393433'),10)
    matt=sh.math('MULTIPLY_ADD',field,.292,6,sh.math('SUBTRACT',matte,.136,5))
    wet=sh.math('MULTIPLY_ADD',tide,-.198,7,matt)
    sh.put(sh.p.inputs['Roughness'],sh.math('MAXIMUM',.197,wet,8))
    sh.put(sh.p.inputs['Coat Weight'],sh.math('MULTIPLY_ADD',tide,.34,7,.157))
    w=sh.bump(field,.017,.93,8,normal,'Pressed shell')
    n=sh.bump(repair,.00088,.69,9,w,'Seam dressing')
    sh.put(sh.p.inputs['Normal'],n)
    sh.put(sh.p.inputs['Coat Normal'],n)
    return m


def enamel(k,mt):
    stock={mt[s]:pressure_paint(mt,s=='carbon') for s in ('porcelain','carbon')}
    for ob in b.datum().children:
        if ob.name.startswith('SV.RP-1') or (ob.name.startswith('SV.Strake')
              and 12.6<ob.data.vertices[0].co.z<18.3):
            for sl in ob.material_slots:
                if sl.material in stock:sl.material=stock[sl.material]
    # The short return of white beneath II is visible on FMT 19. Three
    # pale marks across two dark sectors in L10 and L23. Widths inferred.
    batch=Fittings(k,mt,b.datum(),'Station registers')
    for station in (Q,):
        j=len(batch.v)
        for i in range(15):
            x=.175*i/14
            for z in (11.912,11.972):
                batch.v.append(_xyz(station+x/5.079,5.080,z))
            if i:
                batch.face((j,j+2,j+3,j+1),'white',True)
                j+=2
    for t in (pi/8,pi+pi/8):
        for u in (-.245,0.,.245):
            a=t+u/R
            batch.panel(a,0.,12.584,5.027,5.035,.137,.12,
                        'white' if u else 'off',.022,.0016,side='black')
            for x in (-.049,.049):
                _flush(batch,a,x,12.584,5.035,.007,'dull','cap',0.)
    batch.end()


def heel_detail(k,mt):
    """Shallow service fittings on the machined steel down at the heel.
    Keep off the working top surface and the vertical guides for the pins.
    Safety wire and counterbores are inferred at the scale of this casting."""
    rng=random.Random(SEED+505)
    batch=Fittings(k,mt,b.datum(),'Shoe plugs and lock rings')
    # Two adjoining shoes in the deck camera. The port camera sees north.
    for t in (Q,pi):
        # The most exposed plugs have been opened with a socket.
        for i in (-1,1):
            u=i*.111
            batch.spun(t,u,5.996,((5.367,.03,None),(5.371,.029,'felt'),
                       (5.372,.024,'burnt'),(5.373,.020,'cap')),12,cap='seal')
            batch.stud(t,u,5.996,5.373,.013,'dull',6,rng.random(),.005,True)
            # Stamped wire retainers over the shoulder studs, centres left bare.
            for j,h in enumerate((5.891,6.069)):
                u=i*.287
                batch.spun(t,u,h,((5.372,.0185,None),(5.375,.018,'burnt'),
                            (5.376,.012,'dull' if j else 'cap'),
                            (5.376,.009,'high'),(5.374,.008,'black')),10,cap='seal')
            points=[]
            for x,w,z in ((5.369,.273,5.907),(5.381,.274,5.914),(5.383,.282,5.952),
                          (5.382,.287,5.967),(5.380,.293,6.001),(5.377,.300,6.040),
                          (5.370,.304,6.050)):
                points.append(_place(t,x,w*i,z))
            k.tube('Lock wire',points,.0016,mt['cap'],b.datum(),res=1)
            # Silver mark across nut and washer shows whether either has turned.
            phi=rng.uniform(-.92,.78)
            idx=len(batch.v)
            for x,r0 in ((5.388,.012),(5.388,.021),(5.380,.026),
                         (5.374,.029),(5.372,.035),(5.366,.042)):
                r=r0+rng.uniform(-.001,.001)
                for q in (-.003,.004):
                    batch.v.append(_place(t,x,i*(.154+r*cos(phi)-q*sin(phi)),
                                            5.846+r*sin(phi)+q*cos(phi)))
                j=len(batch.v)-2
                if j>idx:
                    f=(j-2,j,j+1,j-1)
                    batch.face(f if i>0 else f[::-1],'white')
        # The narrow bleed slots follow the actual recess in the shared lug.
        for y in (-.044,-.022,0.,.022,.044):
            batch.panel(t,y,6.341,5.102,5.105,.006,.041,'burnt',.002,.001)
    batch.end()

    # Compressed and polished die prints across the centre of the contact plate.
    sh=Surface(mt['worn'],None)
    paint,matte,norm=_finish(sh)
    wipe=sh.noise(sh.scale(sh.xyz,(1,.067,1)),111,3,.57,name='Pull marks')
    press=sh.noise(sh.xyz,19.,4,.59,name='Milled lands')
    x,y,z=sh.make('SeparateXYZ',0).outputs
    sh.put(x.node.inputs[0],sh.xyz)
    w=sh.math('ABSOLUTE',x,l=2)
    mark=sh.remap(w,.036,sh.remap(wipe,.25,.67,.041,.14,4),1.,0.,5)
    exposed=sh.math('MULTIPLY',mark,sh.remap(press,.286,.69,.39,1.,4),6)
    sh.pigment(exposed,paint,s._rgba('71654F'),9)
    sh.put(sh.p.inputs['Roughness'],sh.remap(exposed,0.,1.,.507,.215,8))
    sh.put(sh.p.inputs['Normal'],sh.bump(wipe,.00025,.61,8,norm))


def beads(k):
    """Runnels still adhering to the enamel. Water accumulates at a foot or
    under a weld. Advancing heads slide, leave a thin bright track and stop
    at the next seam. Native keys only, in the flight article's time base."""
    rng=random.Random(SEED+2908)
    pale=k.mat('Beads on white','B6AD97',.07,.165)
    dark=k.mat('Beads on lacquer','464649',.23,.129)
    for m in (pale,dark):
        p=m.node_tree.nodes.get('Principled BSDF')
        p.inputs['Coat Weight'].default_value=.93
        p.inputs['Coat Roughness'].default_value=.066
        p.inputs['Coat IOR'].default_value=1.334
    def bead(a,r,z,travel,early,width,length,shade):
        width*=1.12
        # One profile cut normal to the surface, with a pendant nose and pinched tail.
        vs=[]; faces=[]
        for scale,offset,l in ((1.,0.,0.),(.48,width*.76,1.19)):
            start=len(vs)
            u=0.
            for h,w,d in ((0.,.27,.0),(.041,.91,.67),(.112,1.,.77),
                          (.23,.71,.50),(.4,.38,.38),(.72,.25,.31),(.96,.19,.17),(1.,.075,.0)):
                u+=rng.uniform(-.086,.086)
                j=len(vs)
                for x,depth in ((-1.,-.00080),(-.61,.692*d*width*scale),
                                (0.,d*width*scale),(.61,.703*d*width*scale),(1.,-.00080)):
                    vs.append((depth,(u+x*w)*width*scale+offset,length*(h*scale+l)))
                if j>start:
                    for n in range(j,j+4):
                        faces.append((n-5,n-4,n+1,n))
        item=k.mesh('Drawn bead',vs,faces,shade,b.datum(),smooth=True)
        item.rotation_euler.z=a
        item.location=_xyz(a,r,z)
        start=early+rng.uniform(-1.27,1.17)
        span=rng.uniform(2.05,4.01)
        for f,t in b.samples(1,1):
            drop=s._ease((t-start)/span)
            # Unequal speed along one stroke. The film arrests then releases.
            roll=drop*.72+.28*s._ease((drop-.16)/.38)
            item.location.z=z-travel*roll
            item.keyframe_insert('location',index=2,frame=f)
            # Pull out the filament as the drop breaks surface tension.
            # It then beads up again. The head stays touching the panel.
            stretch=s._ease((drop-.092)/.362)*(1.-s._ease((drop-.442)/.389))
            item.scale.z=.82+.625*stretch
            item.scale.y=1.-.144*stretch
            item.keyframe_insert('scale',index=2,frame=f)
            item.keyframe_insert('scale',index=1,frame=f)
        item.animation_data.action.name='STACK_Adhering run'
    # Under the intertank drains or on a dressed weld, only on the near side.
    for deg,h in ((65.,18.39),(66.23,18.37),(85.16,18.41),(85.60,18.45),
                  (106.0,18.22),(106.60,18.34),(106.84,18.52),
                  (92.3,16.59),(92.52,16.56),(114.47,16.61),
                  (78.77,13.34),(103.36,13.273),(103.09,13.26)):
        a=radians(deg)
        x,y,z=_chord(a*R,h)
        bead(a,hypot(x,y)-.0004,z,rng.uniform(.52,.99),3.62,
             rng.uniform(.0048,.0099),rng.uniform(.051,.151),pale if deg<90 else dark)
    # In the straight channels between two pressed flanges. Avoid the fastener rows.
    for i,z in ((43,9.978),(46,9.65),(47,10.07),(50,10.021),(51,10.096),(54,9.882),
                (59,9.63),(60,9.764),(64,9.82),(65,9.942),(67,9.795),(68,10.089),
                (45,11.56),(50,11.616),(58,11.562),(63,11.394)):
        a=(i+rng.uniform(.56,.883))*tau/SKIRT_FLUTES
        bead(a,5.02715,z,rng.uniform(.865,1.78) if z<11 else rng.uniform(.53,.86),4.58,
             rng.uniform(.0049,.0101),rng.uniform(.055,.163),pale if i<56 else dark)


def splices(k,mt):
    """End seams of short reinforcing strips pressed across a frame.
    Each follows the bead and where there is no bead it returns to the rib."""
    rng=random.Random(1848)
    batch=Fittings(k,mt,b.datum(),'Band saddle clips')
    for h,indices in ((6.79,(44,48,53,57,64,70)),(10.32,(42,49,58,67))):
        for i in indices:
            crown=5.060
            dark=i>=56
            cover='black' if dark else 'white'
            worn='burnt' if dark else 'off'
            if i in (48,58,64):cover=worn
            half=rng.uniform(.027,.046)
            end=rng.uniform(.095,.124)
            a=(i+.224)*tau/SKIRT_FLUTES
            # Centre is flush against the rounded belt. Halved section
            # has a small lead-in at the end and a flat where a stud sits.
            points=((-end,.009,-.011),(-end,.005,-.002),(-end+.006,0.,.002),
                    (-.058,0.,.002),(-.042,0.,.010),(-.029,0.,.011),
                    (.029,0.,.011),(.046,0.,.008),(.055,0.,.003),
                    (end-.006,0.,.003),(end,.006,.0),(end,.011,-.010))
            for row,(dz,lost,dx) in enumerate(points):
                w=half-lost
                j=len(batch.v)
                for y,d in ((-w,-.015),(-w,-.003),(-w+.004,0.),(w-.004,0.),(w,-.003),(w,-.015)):
                    batch.v.append(_place(a,crown+dx+d,y,h+dz))
                if row:
                    for idx in range(5):
                        q=j+idx
                        face=(q-6,q-5,q+1,q)
                        batch.face(face,cover if idx in (1,2,3) else worn)
            for sign in (-1,1):
                m=rng.choice(('cap','dull',worn)) if i%5 else 'cap'
                x=crown+(.003 if sign>0 else .002)
                batch.stud(a,0.,h+sign*(end-.024),x,.0125,m,7,rng.random(),.005,True)
    batch.end()


def seal_runs():
    """Contact prints at the masts. Old oxide under the disconnected sockets
    is lighter than the little fresh wet runs on the face."""
    import bpy
    m=bpy.data.materials.get('STACK_Flight.Scuffed service faces')
    if not m:return
    sh=Surface(m,None)
    paint,rough,normal=_finish(sh)
    x,y,z=sh.make('SeparateXYZ',0).outputs
    sh.put(x.node.inputs[0],sh.xyz)
    u=sh.math('ABSOLUTE',y,l=1)
    v=sh.math('SUBTRACT',u,.201,2)
    flow=sh.noise(sh.scale(sh.xyz,(1.,1.,.09)),86.,3.2,.59,name='Draw-down')
    crumbs=sh.noise(sh.xyz,32.,4.1,.64,name='Oil')
    bottom=sh.remap(z,.05,-.124,.0,1.,4)
    run=sh.remap(z,-.115,sh.remap(flow,.27,.74,-.174,-.52,4),1.,0.,6)
    joint=sh.remap(sh.math('ABSOLUTE',v,l=3),.052,.161,1.,0.,5)
    taper=sh.math('MULTIPLY',sh.math('MULTIPLY',bottom,joint,6),run,7)
    drain=sh.math('MULTIPLY',taper,sh.remap(flow,.30,.63,.095,.87,5),8)
    mask=sh.math('MULTIPLY',drain,sh.remap(crumbs,.26,.66,.45,1.,6),9)
    sh.pigment(mask,paint,s._rgba('362D26'),10)
    sh.put(sh.p.inputs['Roughness'],sh.math('MAXIMUM',.123,
            sh.math('MULTIPLY_ADD',mask,-.38,9,rough),10))
    sh.put(sh.p.inputs['Coat Weight'],sh.math('MULTIPLY',mask,.573,10))
    sh.put(sh.p.inputs['Normal'],sh.bump(mask,.002,.65,9,normal,'Contact oil'))
