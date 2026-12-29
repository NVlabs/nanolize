"""
Unroll the parked shell by actual frame and section angle. Make one small
RGB data texture: absorption by dirt, change of gloss, and skin relief.
It's generated from geometry and service stations here and packed in the file.
No view direction or lighting enters the map.
"""
from math import pi, tau, cos, sin, sqrt
import numpy as np
import bpy
import shared

# Extra developed length at the opening between the two halves of the nose.
SLIP = .110
X = (0,5.5,5.502+SLIP,16+SLIP,43+SLIP,shared.LENGTH+SLIP)
U = (0,1140,1170,3328,5376,6144)
NX,NY = U[-1],1024
JOINTS = (8.02,10.97,12.375,15.58,18.78,22.,25.19,28.39,31.58,34.79,
          37.98,41.18,44.38,46.51,48.62,51.,53.27)
SEED = 376001
SECTORS = 160
FOREBODY_RINGS = 59
MAP_NAME = 'JET_Developed'
CLEAN = (.0,.5,.5)
# Station, angle, angular run and width of residual wash marks on port.
RUNOFF = ((2.55,1.09,.41,.018),(4.807,1.14,.31,.012),
          (5.418,1.13,.55,.023),(6.455,1.16,.32,.013),
          (7.052,1.158,.46,.022),(7.76,1.161,.42,.017),
          (11.984,.95,.51,.015),(11.976,1.769,.44,.011))


def texture_chart(me):
    """The common pressure tube has 160 sectors, plus two cap faces."""
    n=SECTORS
    nr=len(me.vertices)//n
    assert nr*n==len(me.vertices) and len(me.polygons)==(nr-1)*n+2
    x=np.array([me.vertices[j*n].co.x+SLIP for j in range(nr)])
    x[:FOREBODY_RINGS]=np.linspace(0,shared.NOSE_JOINT,FOREBODY_RINGS)
    a=np.interp(x,X,U)/NX
    uv=np.zeros((len(me.loops),2),dtype='f')
    chart=uv[:(nr-1)*n*4].reshape(nr-1,n,4,2)
    chart[:,:,[0,3],0]=a[:-1,None,None]
    chart[:,:,[1,2],0]=a[1:,None,None]
    q=(.5-np.arange(n)/n)
    q[q<=0]+=1
    chart[:,:,[0,1],1]=q[None,:,None]
    chart[:,:,[2,3],1]=q[None,:,None]-(1/n)
    # End plates, only a couple of pixels in silhouette.
    uv[-n*2:-n,1]=.5
    uv[-n:,0],uv[-n:,1]=1,.5
    layer=me.uv_layers.new(name=MAP_NAME)
    layer.data.foreach_set('uv',uv.ravel())


def expfall(q):
    return np.exp(-q*q)


def ramp(q):
    r=np.clip(q,0,1)
    return r*r*(3-2*r)


def noise(rng,h,w,m,n):
    """Band limited value noise in the unrolled chart."""
    vals=rng.normal(size=(m+1,n+1)).astype('f')
    x=np.linspace(0,n-.0001,w,dtype='f')
    y=np.linspace(0,m-.0001,h,dtype='f')
    i=x.astype('i')
    j=y.astype('i')
    u=ramp(x-i.astype('f'))[None,:]
    v=ramp(y-j.astype('f'))[:,None]
    f=vals[:,i]*(1-u)+vals[:,i+1]*u
    return f[j,:]*(1-v)+f[j+1,:]*v


class Shell:
    def __init__(self):
        self.rng=np.random.default_rng(SEED)
        self.x=np.interp(np.arange(NX)+.5,U,X).astype('f')
        self.q=(tau*((np.arange(NY)+.5)/NY-.5)).astype('f') # port is positive
        self.data=np.zeros((NY,NX,4),dtype='f')
        self.data[:,:,:3]=CLEAN
        self.data[:,:,3]=1
        self.fine=noise(self.rng,NY,NX,273,1439)
        self.patch=noise(self.rng,NY,NX,39,216)

    def zone(self,x0,x1,q0=-pi,q1=pi):
        """Work only on local windows in the map."""
        a,b=self.x.searchsorted([x0,x1])
        c,d=self.q.searchsorted([q0,q1])
        sel=np.s_[c:d,a:b]
        R,G,B,_=self.data[sel].transpose(2,0,1)
        return self.x[None,a:b],self.q[c:d,None],self.fine[sel],self.patch[sel],R,G,B

    def skin(self):
        # Tiny deflection between frames, strongest near joints, plus the
        # compound tooling marks of rolled and polished sheet. Avoid rows.
        x,q,f,g,D,S,H=self.zone(0,shared.LENGTH+SLIP)
        broad=noise(self.rng,NY,NX,11,61)
        flanks=ramp((np.abs(q)-.29)/.76)
        S+=.018*f+.051*g+.057*broad
        D+=.011*np.maximum(0.,g+.68*broad+.22*f)
        H+=.038*g+.093*broad
        X0=x-np.where(x>5.5,SLIP,0).astype('f')
        t=(X0-13.885)/.533
        stiffness=noise(self.rng,NY,NX,18,91)
        hollow=(.043+.038*stiffness)*np.cos(tau*t)
        H+=flanks*(hollow+.042*stiffness)
        for j,z in enumerate(JOINTS):
            x,q,f,g,D,S,H=self.zone(z+SLIP-.15,z+SLIP+.15)
            a=x-z-SLIP
            G=expfall((a-.012)/.030)
            D+=G*(.037+.010*f+.017*g)
            S+=G*(.058+.026*g)
            H-=(.050+.029*g)*expfall(a/.042)
        # Freshly sprayed fuselage bay and one newer cover on the radome.
        x,q,f,g,D,S,H=self.zone(12.3+SLIP,15.62+SLIP)
        S-=.149*ramp((q-.99)/.018)*ramp((2.414-q)/.018)*ramp((x-SLIP-12.375)/.017)*ramp((15.58+SLIP-x)/.017)
        x,q,f,g,D,S,H=self.zone(2.1,5.5)
        S+=.162*ramp((1.063+.077*(x-2.54)/2.96-np.abs(q))/.028)*ramp((x-2.19-.31*ramp(np.abs(q)/1.06))/.020)
        # Subtle matt field under the radome. The probe boot has been handled.
        x,q,f,g,D,S,H=self.zone(0,2.19)
        S+=.066+.22*expfall(x/.126)
        D+=.113*expfall(x/.092)*np.clip(1+.19*f+.26*g,.2,1.6)
        H[:,:110]*=ramp(x[:,:110]/.43)

    def seam(self):
        # Settled dust only on the aft side of the moving edge. No extra
        # outlines along the upper curve where it crosses the rim.
        x,q,f,g,D,S,H=self.zone(5.464,5.89)
        a=x-5.506
        edge=expfall(a/(.056+.005*g))*ramp((a+.01)/.014)
        D+=edge*(.294+.052*f+.078*g)*ramp((np.abs(q)-.35)/.60)
        S+=.20*edge
        H+=.078*expfall((a-.009)/.014)
        # Dirt gathers at the ends of the visor tracks, taking the finish off.
        x,q,f,g,D,S,H=self.zone(2.54,5.50)
        dist=np.abs(q)-(1.063+.077*(x-2.54)/2.96)
        D+=expfall((dist-.013)/.029)*(.092+.026*f+.048*g)
        S+=.105*expfall((dist-.012)/.061)

    def sheet(self):
        """Adjacent enamel batches between the transverse joins, a younger
        shoulder, and a slight draw in the sheet between successive frames.
        Keep each run long, particularly on the white upper half. The top
        takes wear from access to the aerials and work at the instruments.
        """
        # Two courses per bay. Dirt film absorbs incident light. The change
        # of polish is independent, including renewal of several panels.
        stations=(5.502,)+JOINTS+(55.,)
        shade=((.056,.090),(.068,.051),(.038,.105),(.031,.011),
               (.088,.071),(.047,.086),(.052,.047),(.036,.068),
               (.062,.099),(.107,.083),(.083,.035),(.013,.061),
               (.041,.048),(.009,.095),(.08,.106),(.068,.028),
               (.046,.073),(.068,.056))
        for i,(lo,hi) in enumerate(zip(stations,stations[1:])):
            x,q,f,g,D,S,H=self.zone(lo+SLIP,hi+SLIP,-.04,pi)
            x=x-lo-SLIP
            u=x/(hi-lo)
            shoulder=(1.08 if i<3 else 1.59)
            lower=ramp((q-shoulder+.009)/.018)
            a,c=shade[i]
            inlet=ramp((q+.04)/.09)*ramp((pi-q)/.13)
            setoff=inlet*(a+(c-a)*lower)
            D+=setoff*(.96+.13*g+.055*f)
            S+=1.76*(setoff-.053*inlet)
            # Broader hollows transmitted through the hoop stiffeners.
            # Suppress the effect at the crest and around the tip.
            ripples=expfall((q-.43)/.99)
            H+=inlet*(.044*g+.041*np.cos(5*q+i))*(np.sin(pi*u)**2)*ripples
            if i in (0,2,4,5,9,12,14,15):
                H-=inlet*(.106+.025*g)*expfall((q-shoulder)/.029)
                D+=inlet*(.040+.011*f)*expfall((q-shoulder)/.012)
        # Covered radome and the slow transition from composite to metal.
        x,q,f,g,D,S,H=self.zone(.01,5.5)
        D+=ramp(x/.24)*(.082-.054*ramp((x-2.153)/.017)+.008*g+.006*f)
        # Track the changing width of the washed strip on the crown.
        x,q,f,g,D,S,H=self.zone(8.+SLIP,45.+SLIP,-.92,.92)
        t=(x-8-SLIP)/37
        edge=.424+.028*g+.011*f+.058*np.sin(x*1.29)
        area=ramp((edge-np.abs(q))/.292)*ramp(t*5)*ramp((1-t)*9)
        grain=noise(self.rng,len(q),x.size,21,39)
        S+=area*(.192+.162*grain+.089*g)
        H+=area*(.123*g+.097*grain)
        # A little more give in the skin alongside the ramp joints and
        # where the bolted window doublers stop. No change in silhouette.
        for j in JOINTS[:13]:
            x,q,f,g,D,S,H=self.zone(j+SLIP-.22,j+SLIP+.22,-.92,.92)
            H-=expfall((x-j-SLIP)/.089)*(.145+.050*g)*expfall(q/.64)

    def traces(self):
        """Wash water draws residue down from locks. Thin slipstream trails
        turn aft from a vent, a gasket end or a proud fastener. Widths
        below are in metres, heights relative to the fuselage centre.
        """
        # start x, z, aft travel, vertical drop, half width, initial density
        runs=[(6.33,.178,.037,.41,.018,.26),(7.065,.152,.024,.37,.017,.29),
              (7.71,.201,.071,.34,.034,.205),(7.89,-.34,.075,.471,.031,.205),
              (6.54,-.905,.042,.315,.022,.29),(7.704,-.825,.109,.38,.027,.288),
              (9.74,-.976,.046,.25,.028,.31),(10.57,-.901,.016,.32,.022,.238),
              (11.246,-.655,.033,.288,.038,.25),(11.91,-.55,.025,.53,.033,.28),
              (11.984,.738,.055,.692,.026,.278),(11.988,-.318,.059,.472,.017,.234),
              (13.663,-.31,.057,.472,.033,.23),(14.11,-.31,.029,.525,.021,.21),
              (18.977,-.181,.084,.564,.024,.226),(29.61,.05,.115,.653,.031,.245),
              (46.74,.42,.026,.62,.028,.302),(48.02,-.18,.082,.41,.061,.29),
              (48.99,-.161,.053,.445,.021,.266),
              (7.864,-.346,.848,.077,.018,.239),(7.744,-.82,.92,.103,.029,.225),
              (10.812,-.876,.86,.053,.022,.31),(11.622,-.985,.715,.027,.021,.241),
              (18.996,-.185,1.235,.041,.023,.231),(29.661,.032,.82,.044,.031,.232),
              (46.81,.442,1.345,.138,.036,.356),(49.07,-.154,1.86,.067,.052,.348)]
        for i,(station,z0,dx,dz,w,density) in enumerate(runs):
            x,q,f,g,D,S,H=self.zone(station+SLIP-.18,station+SLIP+dx+.18,.45,3.12)
            x=x-SLIP
            a,c=np.array([shared._hermite(shared._LOW,u)[1:] for u in x[0]],dtype='f').T
            z=(a+c+(c-a)*np.cos(q))*.5
            s=sqrt(dx*dx+dz*dz)
            u=((x-station)*dx-(z-z0)*dz)/(s*s)
            cross=((x-station)*dz+(z-z0)*dx)/s
            cross+=.0031*f+.0057*g+.009*np.sin(4.3*u+i)*ramp(u*3.)
            v=cross/(w*(1.15+.41*ramp(u)))
            fall=ramp(1-u)*ramp((u+.03)*19.)
            split=expfall(v)+.325*expfall((v+.81)/.31)+.31*expfall((v-.46)/2.65)
            clear=.61 if station<12.5 else .93
            D+=clear*fall*density*split*np.clip(.86+.29*f+.31*g,.25,1.61)
            S+=fall*expfall(v/1.92)*(.241+.048*g)
        # Dirt caught in the rolled sill, sprayed clear on either side.
        x,q,f,g,D,S,H=self.zone(11.012+SLIP,11.966+SLIP,1.91,2.38)
        a,c=np.array([shared._hermite(shared._LOW,u-SLIP)[1:] for u in x[0]],dtype='f').T
        z=(a+c+(c-a)*np.cos(q))*.5
        D+=expfall((z+.691+.005*g)/.037)*(.173+.064*g+.043*f)*expfall((x-11.49-SLIP)/.351)

    def washed(self):
        """Traces of runoff from the visor, window sills and hinge pins.
        Each path follows gravity down the curved skin, clear of the
        polished shoulder.
        """
        for station,q0,dq,w in RUNOFF:
            start=station+(SLIP if station>5.5 else 0)
            x,q,f,g,D,S,H=self.zone(start-.15,start+.15,q0-.06,q0+dq)
            d=(q-q0)/dq
            y=x-start-.004*f-.007*g-.012*d
            line=expfall(y/w)+.37*expfall((y+.017)/(.44*w))
            fall=ramp(1-d)*ramp(1+d*9)*np.clip(.94+.47*g+.35*f,0.,1.64)
            D+=.107*fall*line
            S+=.19*fall*expfall(y/(3*w))
        # Very small variations in shine at the skin laps just below the
        # openings. Under a uniform reflection the frame pitch can show
        # through the enamel, especially near the door doublers.
        x,q,f,g,D,S,H=self.zone(2.2,18.+SLIP,.66,2.76)
        streaks=noise(self.rng,len(q),x.size,12,282)
        rolled=noise(self.rng,len(q),x.size,6,31)
        zone=ramp((q-.66)/.56)*ramp((2.76-q)/.49)*ramp((x-2.2)/.83)*ramp((18.-x)/1.42)
        sheen=zone*(streaks*.021+rolled*.085)
        D+=zone*np.maximum(0.,.012*streaks+.02*rolled+.004*f)
        S+=sheen
        H+=.68*sheen

    def cockpit(self):
        # Broken runs tucked below each sliding side light, on both sides.
        for k,(start,stop) in enumerate(((6.294,7.05),(7.184,7.93))):
            x,q,f,g,D,S,H=self.zone(start+SLIP-.08,stop+SLIP+.08,-1.5,1.5)
            z=.196+.020*(x-6.294-SLIP)
            w,a,c=np.array([shared._hermite(shared._LOW,u-SLIP) for u in x[0]],dtype='f').T
            sill=np.arccos((2*z-a-c)/(c-a))
            gap=(np.abs(q)-sill)*w
            h=expfall((gap-.031-.006*f)/.022)
            ends=ramp((x-SLIP-start)/.06)*ramp((stop+SLIP-x)/.052)
            uneven=ramp(.67+.55*g+.36*f)
            D+=ends*(.363*h*uneven+.074*expfall((gap-.065)/.087))
            S+=ends*uneven*h*.19
        # Small wash marks on the strake root. Increased curvature close to
        # its attachment bends a real reflection, without colouring a highlight.
        x,q,f,g,D,S,H=self.zone(5.90+SLIP,7.96+SLIP)
        z=-.343+.014*(x-6-SLIP)
        w,a,c=np.array([shared._hermite(shared._LOW,u-SLIP) for u in x[0]],dtype='f').T
        dist=(np.abs(q)-np.arccos((2*z-a-c)/(c-a)))*w
        fade=ramp((x-6.01)/.47)*ramp((8.05-x)/.09)
        D+=fade*expfall((dist-.054)/.048)*(.134+.031*f+.056*g)
        H+=fade*expfall(dist/.073)*.206

    def door(self):
        # Finger polish and rubs at the handle and the sill of the entrance.
        x,q,f,g,D,S,H=self.zone(10.79+SLIP,12.22+SLIP,.17,2.58)
        w,a,c=np.array([shared._hermite(shared._LOW,u-SLIP) for u in x[0]],dtype='f').T
        z=(c+a)/2+((c-a)/2)*np.cos(q)
        x=x-SLIP
        dx=np.abs(x-11.5)-(.475-.152)
        dz=np.abs(z-.234)-(.90-.152)
        dist=(np.hypot(np.maximum(dx,0),np.maximum(dz,0))+np.minimum(np.maximum(dx,dz),0)-.152)
        door=ramp((-dist-.008)/.021)
        S+=.127*door
        D-=.036*door
        H-=.204*expfall(dist/.054)
        D+=(.067+.031*g+.014*f)*expfall(dist/.039)
        for j,(u,v,h,l,rot) in enumerate(((11.55,.203,.236,.139,-.32),(11.349,-.591,.295,.081,.049))):
            a=(x-u)*cos(rot)+(z-v)*sin(rot)
            b=(z-v)*cos(rot)-(x-u)*sin(rot)
            r=np.hypot(a/h,b/l)
            field=expfall(r+.037*f+.078*g)
            D+=field*(.184+.045*f+.053*g)
            S+=field*(.313+.093*f+.076*g)-.195*expfall((r-.42)/.19)
        # A rubbed path at the base and short drip below the handle shaft.
        D+=.131*expfall((x-11.46-.029*z)/.012)*ramp((.205-z)/.043)*ramp((z+.093)/.21)
        # A few strokes on the outside of the arc around the lift lever
        # and shallow scuffs where the stair lip has met the threshold.
        radius=np.hypot(x-11.45,z-.234)
        arc=ramp((11.55-x)/.171)*ramp((z-.091)/.12)
        rub=expfall((radius-.141+.002*f)/.013)*arc*(.77+.26*f)
        D+=.085*rub
        S-=.278*rub
        lip=expfall((z+.634+.007*g+.005*f)/.019)*expfall((x-11.421)/.286)
        D+=lip*np.clip(.193+.112*f+.067*g,.0,.44)
        S-=lip*.206
        for u,v,h,l,rise in ((11.176,-.667,.026,.07,-.53),
                              (11.281,-.661,.016,.074,-.29),
                              (11.672,-.65,.041,.031,.17)):
            mark=expfall((x-u-.007*g)/h)*expfall((z-v-rise*(x-u))/.061)
            scuff=expfall((z-v-rise*(x-u)+.003*f)/.008)*expfall((x-u)/l)
            D+=.142*mark+.27*scuff
            S+=.254*mark-.322*scuff
            H-=.166*scuff

    def fittings(self):
        # Compressed enamel along two close rows of flush fasteners. The
        # fasteners are subpixel in S2, but the draw is several times wider
        # and can still be read in the moving return on the skin.
        for offset,step,lo,hi in ((10.986,.101,-.482,.93),(12.017,.101,-.482,.93),
                                 (5.603,.113,-.667,.049),(8.065,.096,-.742,.67)):
            x,q,f,g,D,S,H=self.zone(offset+SLIP-.104,offset+SLIP+.104,.45,2.819)
            x=x-SLIP
            a,c=shared._hermite(shared._LOW,offset)[1:]
            z=(a+c+(c-a)*np.cos(q))*.5
            feet=ramp((z-lo+.034)/.036)*ramp((hi+.034-z)/.036)
            dz=(z-lo+step*.5)%step-step*.5
            dimples=expfall((x-offset)/.018)*expfall(dz/.021)*feet
            D+=dimples*(.085+.021*f+.022*g)
            H-=dimples*(.069+.017*f)
        # Grime in the wet edge at the wing root. Follow the actual curved
        # pressure shell section just beyond the fillet, above and below.
        x,q,f,g,D,S,H=self.zone(17.2+SLIP,44.+SLIP,1.42,2.89)
        z=1.44*np.cos(q)
        u=x-SLIP
        active=ramp((u-17.62)/.51)*ramp((44.-u)/3.)
        for top in (False,True):
            y=np.full_like(u,1.34)
            for _ in range(3):
                h=np.array([shared._wing_z(a,b,top) for a,b in zip(u[0],y[0])],'f')[None,:]
                y=np.sqrt(np.maximum(.01,1.44**2-h*h))
            gap=(z-h)*(1 if top else -1)
            dust=active*expfall((gap-.019+.008*f)/.046)*(.173+.038*g+.041*f)
            D+=dust
            S+=.97*dust
            H-=.089*active*expfall(gap/.078)

    def tail(self,station,angle,length,width,drop=.015,nose=False):
        # A short, grey fan aft of a disturbed fastener or lock. One side
        # catches slightly more residue, the tapered end breaks into streaks.
        start=station if nose else station+SLIP
        x,q,f,g,D,S,H=self.zone(start-.065,start+length,angle-.34,angle+.34)
        t=(x-start)/length
        fall=ramp((t+.07)/.13)*ramp(1-t)**1.8
        v=q-angle-drop*t
        v+=.002*f+.003*g
        shape=expfall(v/(width*(1.24+.89*t)))
        fan=shape+.47*expfall((v-width*.77)/(.37*width))
        D+=fall*fan*(.284+.051*f+.067*g)
        S+=fall*shape*.205

    def closures(self,covers):
        for i,(x,z,w,h) in enumerate(covers):
            _,a,c=shared._hermite(shared._LOW,x)
            q=np.arccos((2*z-a-c)/(c-a))
            u,v,f,g,D,S,H=self.zone(x+SLIP-w,x+SLIP+w,q-.3,q+.3)
            r=np.hypot((u-x-SLIP)/(w*.55),(v-q)/(h*.61))
            H-=expfall(r)*.27
            D+=expfall(r)*(.117+.037*g+.027*f)
            # Dirt gathers at the back edge. Repeated opening wipes an
            # unequal crescent under each lip, tangent to the round end.
            ux=u-x-SLIP
            vz=(c-a)*.5*(np.cos(v)-np.cos(q))
            edge=np.hypot(np.maximum(0.,np.abs(ux)-(w-h)*.5),vz)-h*.5
            rub=expfall((edge-.027+.0043*f)/.039)
            rub*=expfall((ux-(.036,-.061,-.013)[i])/(.143,.087,.128)[i])
            rub*=ramp((-vz-.034)*23.)
            D+=expfall(edge/.019)*(.161+.046*f+.031*g)-.126*rub
            S+=expfall(edge/.024)*.203-(.233+.048*g)*rub
        self.tail(3.41,1.402,.47,.035,-.093,True)
        self.tail(4.809,.635,.54,.020,-.012,True)
        self.tail(7.74,2.139,.727,.020,.016)
        self.tail(9.73,2.276,.93,.015,-.033)

    def crown(self):
        for i,(x,dia) in enumerate(zip(shared.CROWN_X,shared.PORT_D)):
            x+=SLIP
            u,q,f,g,D,S,H=self.zone(x-.87,x+.87,-.62,.62)
            radius=(.16 if i==1 else dia/2+.007)
            d=np.hypot(u-x,q*1.44)
            # A cloth made a few partial passes on the lacquer around each
            # bezel. Keep the chrome and optical glass in the original assembly.
            wiped=expfall((d-radius-.020)/.176)
            for j in range(4):
                a=.714*j+1.783*i
                r=np.hypot(u-x-.094*cos(a),q*1.44-.114*sin(a))
                r+=.0027*f
                wiped+=.28*expfall((r-radius-.023*j)/.018)
            # The cloth reaches well past the window itself and leaves a
            # broken arc on the port shoulder, where a hand could reach.
            for j in range(3):
                start=(.21,.275,.235,.24)[i]
                arc=np.hypot(u-x+.052*(j-1),q*1.44-.133)
                arc+=.004*g+.002*f
                wiped+=.42*expfall((arc-start-.053*j)/.048)
            S-=wiped*(.365+.038*g+.028*f)
            D-=.056*ramp(wiped)
            D+=.11*expfall((d-radius)/.014)*(.79+.21*f)
            # The very shallow draw at the rim of each reinforced bay
            # affects the angle of the clear coat just past the wipe.
            r=.44 if i==1 else .373
            H-=expfall((d-r)/.068)*(.32+.051*g)
            # The cloth stops at different reaches. A little dull residue
            # outside the wiped area breaks up the reflected cloud edge.
            fringe=expfall((d-r-.144-.026*g)/.078)
            S+=fringe*(.265+.064*g+.029*f)*ramp(.58+.41*g+.22*f)

    def window_belt(self,exits,turnlocks):
        """Panel pressure, wiped acrylic surrounds and occasional traces
        of dirt. Continuous through the red and the lacquer below it.
        """
        def patch(x0,y0,width,s):
            # Narrow zone on this flank. Height z is relative to the
            # pressure tube axis, as in shared.WINDOW_Z.
            q0,q1=sorted((-s*.86,-s*1.98))
            x,q,f,g,D,S,H=self.zone(x0+SLIP-width,x0+SLIP+width,q0,q1)
            a,c=np.array([shared._hermite(shared._LOW,u-SLIP)[1:] for u in x[0]],dtype='f').T
            z=.5*(c+a)+.5*(c-a)*np.cos(q)
            return x-SLIP-x0,z-y0,f,g,D,S,H

        def rounded(dx,dz,a,c,r):
            u,v=np.abs(dx)-a+r,np.abs(dz)-c+r
            return np.hypot(np.maximum(0,u),np.maximum(0,v))+np.minimum(np.maximum(u,v),0)-r

        for s,k,_ in exits:
            x,z,f,g,D,S,H=patch(13.885+.533*k,.087,.55,s)
            d=rounded(x,z,.277,.646,.134)
            H-=(.185+.027*g)*expfall(d/.052)
            S+=ramp(-d/.03)*.133
            D+=expfall(d/.047)*(.111+.019*f+.018*g)
            D+=.094*expfall((x+.23)/.028)*expfall((z-.01)/.26)
        for s in (-1,1):
            for j,station in enumerate(shared.WINDOW_X):
                x,z,f,g,D,S,H=patch(station,shared.WINDOW_Z,.263,s)
                d=rounded(x,z,.095,.137,.072)
                H-=(.118+.029*g)*expfall(d/.047)
                S+=expfall(d/.087)*(.157+.032*g)
                D+=expfall(d/.037)*(.065+.022*f+.027*g)
                # Thin film trailing from the lower corner of a few seals.
                if j in (3,5,11,12,17,20,25,30,34,37,41):
                    y=x-.06+.112*z+.007*g+.003*f
                    line=expfall(y/.016)+.4*expfall(y/.05)
                    D+=(.21+.033*f+.056*g)*line*ramp((-z-.11)/.046)*ramp((.56+z)/.39)
            for j,h,_ in turnlocks:
                x,z,f,g,D,S,H=patch(shared.WINDOW_X[j],h,.39,s)
                dx=np.abs(x)-.223
                rub=expfall(dx/.087)*expfall(z/.062)
                D+=rub*(.14+.025*f+.021*g)
                S+=rub*(.142+.04*g)
                D+=.128*ramp((z+.29)/.29)*ramp(-z/.05)*expfall((dx+.005*f+.007*g)/.015)

    def pack(self):
        self.data[0:2,:2,:3]=CLEAN
        im=bpy.data.images.new('JET_Lacquer',width=NX,height=NY,alpha=False,float_buffer=False)
        im.colorspace_settings.name='Non-Color'
        im.pixels.foreach_set(np.clip(self.data,0.,1.).ravel())
        im.update()
        im.pack()
        return im


def band_finish(b,image):
    """Use the same developed sheet under the red, with a thinner coat."""
    m=b.finish('Band.lacquer','red')
    for suffix in ('','.001'):
        me=bpy.data.objects[b.prefix+'.Cheatline'+suffix].data
        me.materials[0]=m
        chart=me.uv_layers.new(name=MAP_NAME)
        uv=[]
        for v in me.vertices:
            x,y,z=v.co
            _,a,c=shared._hermite(shared._LOW,x)
            q=np.arccos((2*z-c-a)/(c-a))
            uv.append((np.interp(x+SLIP,X,U)/NX,.5+(-q if y>0 else q)/tau))
        idx=np.empty(len(me.loops),dtype='i')
        me.loops.foreach_get('vertex_index',idx)
        chart.data.foreach_set('uv',np.array(uv,dtype='f')[idx].ravel())

    t=m.node_tree
    def add(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    link=t.links.new
    p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    uv=add('UVMap',-1500,-183)
    uv.uv_map=MAP_NAME
    sample=add('TexImage',-1230,-183)
    sample.image=image
    link(uv.outputs[0],sample.inputs[0])
    rgb=add('SeparateColor',-898,-183)
    link(sample.outputs[0],rgb.inputs[0])
    mix=add('MixRGB',-222,686)
    mix.inputs[1].default_value=p.inputs['Base Color'].default_value
    mix.inputs[2].default_value=shared._linear('#483832')
    link(rgb.outputs[0],mix.inputs[0])
    link(mix.outputs[0],p.inputs['Base Color'])
    dull=add('MapRange',-500,-182)
    dull.inputs[3].default_value=.025
    dull.inputs[4].default_value=.35
    link(rgb.outputs[1],dull.inputs[0])
    link(dull.outputs[0],p.inputs['Coat Roughness'])
    bump=add('Bump',-270,-570)
    bump.inputs['Distance'].default_value=.0061
    bump.inputs['Strength'].default_value=.82
    link(rgb.outputs[2],bump.inputs['Height'])
    link(bump.outputs[0],p.inputs['Normal'])
    link(bump.outputs[0],p.inputs['Coat Normal'])
    # The oxidised topcoat on the red belt goes duller and paler, mainly
    # where a panel lifts out. Preserve the exact size and rake of the band.
    import region_jet_panels as panels
    w,h=4096,96
    x=12.+34.*(np.arange(w,dtype='f')[None,:]+.5)/w
    z=-.073+.8*(np.arange(h,dtype='f')[:,None]+.5)/h
    rng=np.random.default_rng(SEED+221)
    g=noise(rng,h,w,7,82)
    f=noise(rng,h,w,66,1552)
    worn=np.zeros_like(g)
    for u,v,l in ((14.84,.554,1.265),(28.77,.123,1.335),(37.18,.46,1.932)):
        worn+=(.243+.057*g+.018*f)*expfall((x-u)/l)*expfall((z-v)/.296)
    # Chalking where the retainer was lifted to change a sheet. Only
    # partial arcs, strongest on the first batch and one renewed plug.
    for j in (2,4,5,7,10,12,17,24,29,38):
        dx=x-shared.WINDOW_X[j]
        dz=z-shared.WINDOW_Z
        u,v=np.abs(dx)-.024,np.abs(dz)-.064
        rim=np.hypot(np.maximum(u,0),np.maximum(v,0))-.081
        draw=expfall((rim-.013+.003*f)/.021)
        scuff=ramp(.44+.53*g+.26*f+(-1)**j*dx*2.86-2.2*dz)
        worn+=.46*draw*scuff
        # The finish under each changed seal is younger on one side.
        worn+=.17*expfall((rim-.03)/.074)*scuff
    x0=x-.33*(z-.017)/.62-12.22
    edge=np.minimum(.31-np.abs(z-.327),np.minimum(x0,32.84-x0))
    scrape=np.zeros_like(g)
    for u,v,l in ((12.435,.394,.115),(13.647,.017,.43),(15.582,.637,.26),
                  (18.99,.017,.29),(22.034,.637,.64),(26.73,.637,.18),(28.99,.637,.67),
                  (29.538,.017,.58),(32.031,.637,.61),(37.944,.017,.42),
                  (40.614,.637,.33),(44.723,.017,.271)):
        scrape+=expfall((x-u)/l)*expfall((z-v)/.163)
    chip=ramp((.013+.008*f-edge)/.009)*ramp(scrape*(.72+.58*f+.32*g))
    worn+=.012*f+.021*g
    obs=[bpy.data.objects[b.prefix+'.Cheatline'+suffix] for suffix in ('','.001')]
    flake=panels.project('JET_Groundcoat',obs,(12.,46.,-.073,.727),
                         (worn,chip,scrape))
    weather,loss,_=panels.sample(m,flake)
    for k,(fade,pigment) in enumerate(((weather,'#B96358'),(loss,'#B2AAA1'))):
        c=add('MixRGB',-668+k*254,1015)
        link(fade,c.inputs[0])
        link(p.inputs['Base Color'].links[0].from_socket,c.inputs[1])
        c.inputs[2].default_value=shared._linear(pigment)
        link(c.outputs[0],p.inputs['Base Color'])


def apply(b,skin,covers,exits,turnlocks):
    texture_chart(skin.data)
    a=Shell()
    a.skin()
    a.sheet()
    a.seam()
    a.door()
    a.fittings()
    a.cockpit()
    a.closures(covers)
    a.crown()
    a.washed()
    a.traces()
    a.window_belt(exits,turnlocks)
    # Retain the name of the glint material so look passes can still target it.
    m=b.mat('white')
    # Preserve clean enamel on uncharted parts and explicit interfaces for the
    # lighting pass. Avoid undefined texture coordinates on the fin and gear.
    clean=b.finish('Bare.enamel','white')
    for key in ('meshes','curves'):
        for me in getattr(bpy.data,key):
            if me==skin.data or not me.name.startswith(b.prefix+'.'):
                continue
            for i,mat in enumerate(me.materials):
                if mat==m:
                    me.materials[i]=clean
    t=m.node_tree
    p=next(n for n in t.nodes if n.type=='BSDF_PRINCIPLED')
    p.location=(192,364)
    next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL').location=(548,364)
    def node(kind,x,y):
        n=t.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def link(f,to,k):
        t.links.new(f,to.inputs[k])
    def remap(f,x,y,start,stop):
        r=node('MapRange',x,y)
        link(f,r,0)
        r.inputs[3].default_value=start
        r.inputs[4].default_value=stop
        return r.outputs[0]
    # One non-colour map for the developed monocoque only.
    uv=node('UVMap',-1510,-210)
    uv.uv_map=MAP_NAME
    sample=node('TexImage',-1290,-210)
    sample.image=a.pack()
    band_finish(b,sample.image)
    sample.extension='EXTEND'
    link(uv.outputs[0],sample,0)
    rgb=node('SeparateColor',-925,-210)
    link(sample.outputs[0],rgb,0)
    mix=node('MixRGB',-234,596)
    mix.inputs[1].default_value=p.inputs['Base Color'].default_value
    mix.inputs[2].default_value=shared._linear('#524739')
    link(rgb.outputs[0],mix,0)
    link(mix.outputs[0],p,'Base Color')
    rough=node('Math',-234,226)
    rough.operation='ADD'
    link(p.inputs['Roughness'].links[0].from_socket,rough,0)
    link(remap(rgb.outputs[1],-505,174,-.175,.175),rough,1)
    # Upper surfaces kept polished around the optics. The sides and
    # underside have weathered between washes. Use the developed position
    # on the shell, independent of view and of the incoming light.
    sep=node('SeparateXYZ',-1244,-655)
    link(uv.outputs[0],sep,0)
    center=node('Math',-1037,-684)
    center.operation='SUBTRACT'
    link(sep.outputs[1],center,0)
    center.inputs[1].default_value=.5
    angle=node('Math',-849,-686)
    angle.operation='ABSOLUTE'
    link(center.outputs[0],angle,0)
    weather=node('MapRange',-657,-811)
    weather.label='Weathered lower skin'
    weather.interpolation_type='SMOOTHSTEP'
    link(angle.outputs[0],weather,0)
    weather.inputs[1].default_value=.50/tau
    weather.inputs[2].default_value=1.41/tau
    flank=weather.outputs[0]
    def surface(f,x,y,socket,inc):
        n=node('Math',x,y)
        n.operation='MULTIPLY_ADD'
        n.use_clamp=True
        link(flank,n,0)
        n.inputs[1].default_value=inc
        link(f,n,2)
        link(n.outputs[0],p,socket)
    surface(remap(rgb.outputs[1],-504,-474,.008,.216),-50,-412,'Coat Roughness',.076)
    # Polishing varies the optical depth of the clear coat as well as
    # the width of its specular return. Preserve the smooth deep flank.
    m=node('MapRange',-492,-156)
    m.interpolation_type='SMOOTHSTEP'
    link(rgb.outputs[1],m,0)
    for j,val in enumerate((.345,.975,.97,.215),1):
        m.inputs[j].default_value=val
    combined=node('Math',-272,-117)
    combined.operation='MULTIPLY'
    link(m.outputs[0],combined,0)
    link(remap(rgb.outputs[0],-527,-332,1.,.43),combined,1)
    surface(combined.outputs[0],-50,-104,'Coat Weight',-.297)
    surface(rough.outputs[0],-50,200,'Roughness',.047)
    p.inputs['Metallic'].default_value=.013
    bump=node('Bump',-269,-706)
    bump.inputs['Distance'].default_value=.0086
    bump.inputs['Strength'].default_value=.82
    link(rgb.outputs[2],bump,'Height')
    link(bump.outputs[0],p,'Normal')
    link(bump.outputs[0],p,'Coat Normal')
