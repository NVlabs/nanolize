"""Static fittings on the deployed legs. The shared axles and oleos set
the stroke. All the dimensions here are local to the parent leg, in metres.
Fairleads and fittings are a reconstruction from the two gear photographs.
"""
from math import sin, cos, tau
from mathutils import Vector

MAIN = ((-1,'P'),(1,'S'))
SIDES = (-1,1)
BEND_STEPS = 5
FEEDS = (-.044,0,.044)


class Fittings:
    """Batch the turned parts per leg. Axial dimensions run along a bolt,
    rod or pipe from its mounting point to the turned edge.
    """
    def __init__(self,b,parent):
        self.b,self.parent=b,parent
        self.v,self.f,self.mats,self.ids,self.smooth=[],[],[],[],[]

    def face(self,ids,material,rounded=False):
        self.f.append(ids)
        if material not in self.mats:
            self.mats.append(material)
        self.ids.append(self.mats.index(material))
        self.smooth.append(rounded)

    def turn(self,p,d,profile,n=16):
        start=Vector(p)
        z=Vector(d).normalized()
        x=z.orthogonal().normalized()
        y=z.cross(x)
        circle=[cos(i*tau/n)*x+sin(i*tau/n)*y for i in range(n)]
        for i,(h,r,metal) in enumerate(profile):
            a=len(self.v)
            self.v.extend(start+h*z+r*delta for delta in circle)
            if i:
                for j in range(n):
                    k=(j+1)%n
                    self.face((a-n+j,a-n+k,a+k,a+j),metal,n>=12)
            else:
                self.face(tuple(reversed(range(a,a+n))),metal)
        self.face(tuple(range(a,a+n)),metal)

    def fastener(self,p,d,r):
        self.turn(p,d,((-.13*r,r,'steel'),(.10*r,r,'Plating'),(.17*r,.94*r,'Nickel')))
        self.turn(p,d,((.14*r,.71*r,'Honed'),(.46*r,.71*r,'Honed'),(.53*r,.63*r,'Plating')),6)
        self.turn(p,d,((.50*r,.33*r,'steel'),(.59*r,.30*r,'steel')),12)

    def sleeve(self,p,d,r,l,metal,lip='Plating',n=16):
        # Straight shoulder, rolled ends.
        k=min(l*.18,r*.18)
        self.turn(p,d,((0,.91*r,lip),(k,r,lip),(l-k,r,metal),(l,.93*r,lip)),n)

    def build(self,key):
        ob=self.b.mesh('Gear.fittings.'+key,self.v,self.f,self.mats[0],parent=self.parent)
        for m in self.mats[1:]:
            ob.data.materials.append(self.b.mat(m))
        ob.data.polygons.foreach_set('material_index',self.ids)
        ob.data.polygons.foreach_set('use_smooth',self.smooth)


def nose(b,get,curve):
    """Saddles on the fixed leg, swaged steering unions and stay lock."""
    post=get('Gear.N')
    g=Fittings(b,post)
    down=(0,0,-1)
    for h,r,w in ((1.685,.132,.049),(2.22,.125,.056),(2.46,.146,.049)):
        g.sleeve((0,0,-h),down,r,w,'Honed','Nickel',24)
    # A clevis around the narrow part of the aft brace, a lock above it.
    a,c=Vector((.05,0,-2.51)),Vector((.61,0,-1.075))
    g.sleeve(a.lerp(c,.287),c-a,.060,.211,'Honed')
    g.sleeve(a.lerp(c,.682),c-a,.063,.062,'Plating')
    g.sleeve(a.lerp(c,.904),c-a,.078,.099,'steel')
    for s in SIDES:
        out=(0,s,0)
        g.fastener((.0,s*.309,-2.61),out,.044)
        g.sleeve((.61,s*.067,-1.075),out,.093,.046,'steel')
        g.sleeve((-.107,s*.127,-1.48),out,.066,.038,'Honed')
        # Rigid return runs up the forward face of the strut, clipped to
        # its two bands. Keep clear of the sliding piston and scissors.
        pts=[(-.127,.221,-.858),(-.162,.212,-.922),(-.176,.119,-1.29),
             (-.174,.098,-1.48),(-.152,.075,-1.568),(-.119,.067,-1.704),
             (-.115,.064,-1.926),(-.116,.068,-2.247),(-.135,.095,-2.332),
             (-.164,.127,-2.414),(-.157,.144,-2.535),(-.092,.156,-2.602),
             (-.057,.154,-2.61)]
        b.line('Steering.return',curve([(x,s*y,z) for x,y,z in pts],5),.012,
               'Honed',parent=post)
        for x,y,h in ((-.119,.067,1.69),(-.116,.068,2.232)):
            g.sleeve((x,s*y,-h),down,.023,.037,'steel')
            g.sleeve((x,s*y,-h-.035),down,.019,.038,'Plating','Honed',6)
        g.sleeve((-.057,s*.154,-2.61),(-1,0,.08),.035,.060,'Plating','Honed',6)
        g.sleeve((-.157,s*.141,-2.481),(.13,s*.145,-1),.021,.049,'Honed')
        g.sleeve((.08,s*.215,-2.621),(.085,-s*.022,-.12),.020,.047,'Nickel')
        g.sleeve((.092,s*.139,-2.441),(.085,-s*.015,.292),.046,.115,'Honed')
        g.fastener((.21,s*.146,-2.088),out,.031)
    g.build('N')


def fairleads(b,get):
    """Round hose bends between the fixed points of the brake pipes.
    Clip to the barrel. Bends below the last clip allow for the stroke.
    """
    for i in range(len(MAIN)*len(FEEDS)):
        ob=get('Hydraulic'+('.%03d'%i if i else ''))
        cv=ob.data
        pts=[Vector(p.co[:3]) for p in cv.splines[0].points]
        rounded=[pts[0]]
        for a,p,c in zip(pts,pts[1:],pts[2:]):
            reach=.45*min((a-p).length,(c-p).length,.274)
            start=p+reach*(a-p).normalized()
            end=p+reach*(c-p).normalized()
            for j in range(BEND_STEPS+1):
                t=j/BEND_STEPS
                rounded.append((1-t)**2*start+2*t*(1-t)*p+t*t*end)
        rounded.append(pts[-1])
        cv.splines.clear()
        spline=cv.splines.new('POLY')
        spline.points.add(len(rounded)-1)
        for p,xyz in zip(spline.points,rounded):
            p.co=(*xyz,1.)


def mains(b,get,curve):
    fairleads(b,get)
    for s,key in MAIN:
        post=get('Gear.'+key)
        g=Fittings(b,post)
        # The side brace folds at the transverse pin. Bolt head and
        # keeper stand proud on the forward face of that pin.
        u,v=Vector((0,-s*.10,-1.59)),Vector((0,-s*1.24,-.54))
        g.fastener((-.115,v.y,v.z),(-1,0,0),.091)
        g.sleeve(u.lerp(v,.818),v-u,.105,.182,'Honed')
        g.sleeve(u.lerp(v,.086),v-u,.090,.145,'Plating')
        g.sleeve(u.lerp(v,.393),v-u,.086,.038,'Honed')
        for sign in SIDES:
            g.sleeve((sign*.044,v.y,v.z),(sign,0,0),.118,.065,'steel')
        # Hydro-mechanical lock and return along the underside of the stay.
        run=[(-.137,.103,-1.736),(-.179,.132,-1.68),(-.178,.254,-1.587),
             (-.103,.46,-1.361),(-.084,.617,-1.191),(-.09,.981,-.87),
             (-.11,1.164,-.713),(-.065,1.228,-.634),(-.061,1.252,-.579)]
        b.line('Stay.return',curve([(x,-s*y,z) for x,y,z in run],4),.013,'Honed',parent=post)
        g.sleeve((-.125,-s*.106,-1.741),(-1,-s*.53,.72),.031,.06,'Plating','Honed',6)
        g.sleeve((-.087,-s*.58,-1.235),v-u,.020,.064,'steel')
        # The inboard fittings are visible through the gap between the
        # main gear door and the ducts in the low view.
        for x in FEEDS:
            g.sleeve((x+.088,-s*.148,-3.106),(.122,-s*.042,.108),.021,.068,'Plating','steel',6)
            g.sleeve((x+.045,-s*.179,-1.267),(0,0,-1),.019,.058,'Plating','Honed')
        for h in (.46,1.31,2.29):
            g.sleeve((-.063,-s*.158,-h),(1,0,0),.045,.22,'steel')
            g.fastener((-.062,-s*.158,-h),(-1,0,0),.037)
        g.sleeve((0,0,-1.57),(0,0,-1),.197,.069,'steel','Nickel',24)
        g.sleeve((0,0,-2.526),(0,0,-1),.196,.036,'Honed','Plating',24)
        g.build(key)

        # The rocking beam bears on the centre crosspin. A pair of webs
        # carries the load from the journal down to the beam in park.
        p=Fittings(b,get('Oleo.'+key))
        for sign in SIDES:
            out=(0,sign,0)
            p.sleeve((0,sign*.082,0),out,.142,.084,'steel','Honed',24)
            p.fastener((0,sign*.213,0),out,.103)
            p.fastener((-.382,sign*.178,.377),out,.041)
            for end in SIDES:
                p.turn((end*.189,sign*.059,-.279),(-end*.18,sign*.068,.276),
                       ((0,.032,'Honed'),(.037,.036,'Honed'),(.234,.061,'Plating')),14)
        p.build(key+'.Bearing')
