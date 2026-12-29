"""Wear of the glazing hardware. VISOR_Offset is signed distance in metres
normal to the trim line. Small work on the gasket travels with the rubber.
"""
from region_visor_optics import Graph

def mix_rough(g,value):
    g.connect(value,g.p.inputs['Roughness'])

def color(g):
    return tuple(g.p.inputs['Base Color'].default_value)

def tint(g,factor,col=None):
    g.connect(g.mix(factor,color(g),col if col else (.001,.001,.001,1)),g.p.inputs['Base Color'])

def bump(g,height,distance):
    n=g.node('Bump')
    n.inputs['Distance'].default_value=distance
    g.connect(height,n.inputs['Height'])
    g.connect(n.outputs[0],g.p.inputs['Normal'])

def grain(g):
    """Cross-grain coordinate, airframe position."""
    p=g.coord.outputs['Object']
    r=g.node('Attribute',attribute_name='VISOR_Offset').outputs['Fac']
    return p,r

def alloy(m):
    g=Graph(m)
    p,r=grain(g)
    # Tool path around the cut, interrupted by handling, polish and tarnish.
    x,y,z=g.split(p)
    track=g.combine(g.mul(x,.044),g.mul(y,.044),r)
    turn=g.noise(track,837,1.9,.61)
    polish=g.noise(p,39,4)
    etch=g.noise(p,491,2)
    tarnish=g.remap(g.add(polish,g.mul(etch,.39)),.62,1.,0,.49)
    # Tooling strokes taper, leaving a few brighter turns perceptible
    # where there is open sky above the land.
    hair=g.noise(g.combine(g.mul(x,.014),g.mul(y,.022),r),1360,1.6,.5)
    shine=g.mul(g.remap(hair,.518,.768),g.remap(polish,.31,.62,1.,.03))
    dark=g.mix(g.add(tarnish,g.mul(turn,.34)),color(g),(.055,.054,.047,1))
    # Burnishing on the inside shoulder only. Short patches of abrasion
    # follow the strip where the seal was pressed down with a tool.
    contact=g.remap(r,.014,.0178,1.,0.)
    rub=g.mul(contact,g.remap(g.mad(etch,.37,polish),.506,.842,.03,1.))
    score=g.mul(rub,g.remap(turn,.38,.79,.18,.97))
    polish=g.mad(shine,.55,score)
    g.connect(g.mix(polish,dark,(.63,.64,.625,1)),g.p.inputs['Base Color'])
    mix_rough(g,g.mad(polish,-.121,g.mad(turn,.176,g.mad(tarnish,.29,.215))))
    bump(g,g.mad(turn,.52,etch),.000061)
    g.lay_out()

def seal(m):
    g=Graph(m)
    p,r=grain(g)
    x,y,z=g.split(p)
    scuff=g.noise(p,53,3)
    grain1=g.noise(p,570,2,.64)
    trace=g.noise(g.combine(g.mul(x,.17),g.mul(y,.17),r),824,2)
    marks=g.mad(grain1,.29,g.mad(trace,.36,g.mul(scuff,.35)))
    compressed=g.node('Attribute',attribute_name='VISOR_Set').outputs['Fac']
    broad=g.noise(p,19.,3.,.58)
    # A narrow grey bloom clings to the outer ridge. Compression
    # brings up the flat warm grey and polishes its high points.
    high=g.remap(r,.004,.009,.0,.66)
    mark=g.mad(broad,.49,marks)
    lint=g.mul(high,g.remap(mark,.65,.99,.03,.52))
    patina=g.remap(mark,.572,.97,.035,.63)
    body=g.mix(patina,color(g),(.082,.074,.062,1.))
    heat=g.mul(compressed,g.remap(scuff,.21,.68,.11,.67))
    face=g.mix(heat,body,(.106,.098,.078,1))
    ridge=g.mul(g.remap(r,.0066,.0078),g.remap(r,.0085,.0097,1.,0.))
    burnish=g.mul(ridge,g.remap(mark,.571,.919,.01,.90))
    g.connect(g.mix(g.mad(burnish,.48,lint),face,(.179,.162,.138,1)),g.p.inputs['Base Color'])
    mix_rough(g,g.mad(burnish,-.23,g.mad(heat,-.21,g.mad(marks,.56,.181))))
    bump(g,g.add(marks,g.mul(grain1,.5)),.000245)
    g.lay_out()

def mastic(m):
    g=Graph(m)
    p,r=grain(g)
    coarse=g.noise(p,49.,3.1)
    grit=g.noise(p,793.,1.4)
    band=g.remap(r,-.0079,-.0056,1.,0.)
    # A cold reflection on the unabraded centre, with a paler line
    # where a blade was drawn along the very last bit of squeeze.
    mark=g.mad(grit,.48,coarse)
    powder=g.mul(band,g.remap(mark,.49,.97,.03,.78))
    tint(g,g.mad(grit,.26,powder),(.163,.137,.101,1.))
    mix_rough(g,g.mad(grit,.184,g.mad(powder,.26,.316)))
    bump(g,g.mad(coarse,.78,grit),.000129)
    g.lay_out()

def shoulder(m):
    g=Graph(m)
    p,r=grain(g)
    # Hem and the narrow channel under the turned edge. The cold enamel is
    # wiped by hand and carries a trace of polishing paste at each screw.
    fines=g.noise(p,331,3)
    change=g.noise(p,56,4)
    ledge=g.add(g.remap(r,.027,.037,1.,0.),g.remap(r,.058,.062))
    streak=g.remap(g.mad(fines,.38,change),.50,.84,.012,.56)
    soil=g.mad(ledge,streak,g.mul(fines,.091))
    screw=g.node('Attribute',attribute_name='VISOR_Fitting').outputs['Vector']
    strength=g.node('Attribute',attribute_name='VISOR_Rub').outputs['Fac']
    d=g.vec('SUBTRACT',p,screw)
    away=g.vec('LENGTH',d)
    # The forward side of the rolled shoulder collects a trace of polish.
    # Over about a third of the heads it has bled back with the airflow.
    # d and p are in aircraft space. Follow the rise of the nose.
    x,y,z=g.split(d)
    patch=g.noise(g.vec('MULTIPLY',p,(.39,1.,.93)),312.,2.7,.59)
    y=g.mad(x,g.mul(-.15,g.split(screw)[1]),y)
    z=g.mad(x,-.255,z)
    smear=g.remap(away,.005,.015,1.,0.)
    stain=g.mul(strength,g.remap(patch,.31,.74,.14,1.03))
    collar=g.remap(away,.005,.009,.76,0.)
    paste=g.mad(smear,stain,g.mul(collar,g.mul(change,.99)))
    # A narrow central tongue with a wider broken halo. At the ends
    # it tapers to nothing before the next fastener's field.
    back=g.remap(x,.002,.010)
    reach=g.remap(x,.006,g.mad(strength,.039,-.013),1.,0.)
    roll=g.mul(g.mul(back,reach),g.remap(strength,.61,.85))
    length=g.vec('LENGTH',g.combine(0.,y,z))
    trace=g.remap(length,.00073,g.mad(patch,.006,.0028),1.,0.)
    brush=g.noise(g.vec('MULTIPLY',p,(.145,1.,1.)),724.,1.85)
    hand=g.remap(g.mad(brush,.53,patch),.55,.95,.07,1.)
    wake=g.mul(g.mul(roll,trace),hand)
    skirt=g.mul(g.remap(length,.003,.0096,1.,0.),g.mul(roll,patch))
    slip=g.mad(paste,.44,g.mad(wake,.56,g.mul(skirt,.207)))
    # Patchy talc at the seam, breaking just over the edge in a few places.
    margin=g.remap(r,.0601,.0616)
    lead=g.mul(g.remap(change,.376,.703,.06,.47),margin)
    body=g.mix(g.add(lead,soil),color(g),(.194,.163,.112,1.))
    g.connect(g.mix(slip,body,(.079,.072,.064,1.)),g.p.inputs['Base Color'])
    mix_rough(g,g.mad(change,.157,g.mad(soil,.24,g.mad(slip,.19,.18))))
    bump(g,g.mad(fines,.71,g.add(change,slip)),.000095)
    g.connect(g.mad(fines,.111,g.mad(slip,.151,.052)),g.p.inputs['Coat Roughness'])
    g.lay_out()

def paint_lip(m):
    g=Graph(m)
    p=g.coord.outputs['Object']
    fibre=g.noise(p,627,2.7)
    iron=g.noise(p,155,3.3)
    rubbed=g.remap(g.mad(iron,.61,fibre),.584,1.304,.009,.37)
    tint(g,rubbed,(.22,.176,.113,1))
    mix_rough(g,g.mad(rubbed,.39,.223))
    bump(g,fibre,.000045)
    g.lay_out()

def screw(m):
    g=Graph(m)
    p=g.coord.outputs['Object']
    q=g.noise(p,279,2.3)
    individual=g.geom.outputs['Random Per Island']
    # A film of lacquer on a portion of the heads softens their outlines.
    oxide=g.mad(q,.276,g.mul(individual,.415))
    worn=g.mix(oxide,color(g),(.108,.093,.064,1))
    paint=g.remap(g.mad(q,.44,individual),.703,1.20,.0,.72)
    g.connect(g.mix(paint,worn,(.797,.784,.737,1)),g.p.inputs['Base Color'])
    g.connect(g.mad(paint,-.36,.51),g.p.inputs['Metallic'])
    mix_rough(g,g.mad(q,.204,g.mad(individual,.21,.156)))
    bump(g,q,.000056)
    g.lay_out()

def returning(m,level):
    """The rolled faces and the duller group from a different batch."""
    g=Graph(m)
    p=g.coord.outputs['Object']
    q=g.noise(p,287,2.6)
    n=g.noise(p,875,1.8)
    tone=g.mad(n,.67,g.mul(q,.54))
    tint(g,g.remap(tone,.38,.97,.02,.45),(.094,.093,.080,1.))
    mix_rough(g,g.mad(tone,.206,level))
    bump(g,g.mad(q,.62,n),.000046)
    g.lay_out()

def laminate(m):
    g=Graph(m)
    p,r=grain(g)
    polish=g.noise(p,32,3)
    grain1=g.noise(p,413,3)
    dark=g.remap(g.mad(grain1,.31,polish),.36,.86,.14,.77)
    # The PVB is slightly more yellow at the starboard aft, lower radius.
    near=g.vec('DISTANCE',p,(6.209,.637,.616))
    buff=g.remap(near,.025,.204,1,0)
    body=g.mix(dark,color(g),(.029,.031,.029,1))
    g.connect(g.mix(buff,body,(.42,.311,.162,1)),g.p.inputs['Base Color'])
    mix_rough(g,g.mad(grain1,.17,.139))
    g.lay_out()

def surface(mats):
    alloy(mats['land'])
    seal(mats['seal'])
    mastic(mats['mastic'])
    shoulder(mats['white'])
    paint_lip(mats['apron'])
    screw(mats['screw'])
    for key,level in (('old',.287),('steel',.151),('pin',.241),('new',.105)):
        returning(mats[key],level)
    laminate(mats['inter'])
