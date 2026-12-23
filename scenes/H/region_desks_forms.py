"""Ink density for the loose documents. Drawn here, packed in the file.
The forms give the stacks different values at 20 to 50 pixels per page.
No file inputs. Data rows are limited to the four earlier points in HISTORY.
"""
import bpy
import numpy as np
import base

# Four by four contact sheet. Top to bottom within each cell.
N = 400
M = N*4
# Single-stroke lettering on a 4 by 6 grid. A coordinate pair is X then Y.
TYPE = {
  'A':'0602204246 0343','B':'06003041423303 3344453606','C':'4130100105163645',
  'D':'06002041452606','E':'40000646 0333','F':'400006 0333','G':'41201001051636454323',
  'H':'0006 4046 0343','I':'0040 2026 0646','J':'004045361605',
  'K':'0006 4004 1336','L':'000646','M':'0600234046','N':'06004640',
  'O':'103041453616050110','P':'06003041423303','Q':'103041453616050110 2446',
  'R':'06003041423303 2346','S':'413010010213334445361605','T':'0040 2026',
  'U':'000516364540','V':'002640','W':'00052623364540','X':'0046 4006',
  'Y':'002340 2326','Z':'00400646','/':'4006',
  '0':'103041453616050110 0541','1':'112026 1636','2':'01103041420646',
  '3':'004023334445361605','4':'3036 30040444','5':'400003334445361605',
  '6':'4130100105163645443303','7':'004016','8':'103041423313020110 1304051636454433',
  '9':'43130201103041453616','-':'0343','.':'1626',':':'1222 1525', ' ':''
}
def atlas():
    field=np.ones((M,M),np.float32)
    def path(points,w=1,d=.56):
        # Darkness d on white stock. Stroke widths in plate pixels.
        for (a,b),(c,e) in zip(points,points[1:]):
            steps=1.5*max(abs(c-a),abs(e-b))
            x=np.rint(np.linspace(a,c,1+int(steps))).astype(int)
            y=np.rint(np.linspace(b,e,1+int(steps))).astype(int)
            for j in range(w):
                for k in range(w):
                    tile[y+j-w//2,x+k-w//2]=np.minimum(tile[y+j-w//2,x+k-w//2],1-d)
    def rule(x,y,x1,y1,w=1,d=.52):
        if x==x1:
            tile[y:y1+1,x:x+w]=1-d
        elif y==y1:
            tile[y:y+w,x:x1+1]=1-d
        else:
            path(((x,y),(x1,y1)),w,d)
    def write(s,x,y,em=2,w=1,d=.80,yscale=1.):
        for letter in s:
            for run in TYPE[letter].split():
                path([(x+int(run[k])*em,y+int(run[k+1])*em*yscale)
                    for k in range(0,len(run),2)],w,d)
            x+=6*em
    def box(l,t,r,b,w=1,d=.62):
        rule(l,t,l,b,w,d)
        rule(r,t,r,b,w,d)
        rule(l,t,r,t,w,d)
        rule(l,b,r,b,w,d)
    def sprockets():
        for x in (12,388):
            for y in range(14,395,17):
                tile[y-3:y+4,x-3:x+4]=.27
                tile[y-1:y+2,x-4:x+5]=.33
            rule(22 if x==12 else 378,6,22 if x==12 else 378,393,2,.38)
    def tone(x0,y0,x1,y1,value):
        t=tile[y0:y1,x0:x1]
        np.minimum(t,value,out=t)
    def caption(s,x,y,end,em=3):
        # Camera-ready artwork on a duplicated form, reversed from black.
        write(s,x,y,em,3,.97)
        t=tile[y-8:int(y+6*em)+9,x-10:end]
        t[:]=1.-.87*t
    for number in range(16):
        i,j=number%4,number//4
        tile=field[j*N:j*N+N,i*N:i*N+N]
        if number in (0,1,2,3):
            # Blank ledger, line printer, clipboard and log.
            if number==1: sprockets()
            header=('FLIGHT LOG','DESCENT','APOLLO 11','LOG')[number]
            if number==2:
                caption(header,48,20,226)
            else:
                write(header,41,15,4.4,4)
            write(('GET','PDI','TIME','GMT')[number],302,30,1.6)
            rule(37,50,362,50,5,.88)
            xs=[(38,106,361),(38,95,186,275,361),(38,119,310,361),(38,157,225,361)][number]
            step=(15,18,23,13)[number]
            if number==1:
                # Continuous line-printer stock, with the guide bands
                # kept broad enough to survive the grazing gallery view.
                for y in range(81,350,3*step):
                    tone(23,y,378,y+step+9,.51)
                tone(37,55,363,79,.37)
                hdr=('SEC','H FT','SINK','V FT/SEC')
                for k,name in enumerate(hdr): write(name,xs[k]+6,61,1.52,2,.98)
                for n,row in enumerate(base.HISTORY[:4]):
                    for k,value in enumerate(row):
                        write(str(value),xs[k]+7,85+n*step,1.95,2,.94)
            elif number==0: write('TIME',47,62,1.4)
            elif number==2: write('GET',48,61,1.4)
            elif number==3:
                write('TIME',44,61,1.4)
                write('PDI SEC',161,61,1.4)
            if number!=1: write('NOTES',xs[-2]+6,62,1.4)
            for y in range(80,370,step): rule(38,y,361,y,2 if number==2 else 1,.64)
            for x in xs: rule(x,52,x,y,3,.79)
            rule(38,y,361,y,3,.75)
            if number!=1:
                tone(38,55,362,80,.41)
                tone(39,80,xs[1],y,.74)
                if number==3:
                    for n,row in enumerate(base.HISTORY[:4]):
                        sec=row[0]-base.PDI_BACK
                        stamp=base.clock(base.at_second(sec,'S1'),'S1',gmt=True)
                        write(stamp,43,83+n*step,1.74,2,.79,.78)
                        write(str(row[0]),164,83+n*step,1.74,2,.79,.78)
        elif number in (4,5,6,7):
            # Engineering grids, with just the recorded returns up to PDI+304.
            wide=number in (4,6)
            if number==6: sprockets()
            title=('HEIGHT','VELOCITY','TRAJECTORY','FLIGHT PLAN')[number-4]
            if number in (5,7): caption(title,48,17,255,3.15)
            else: write(title,42,19,3.45,4)
            write('APOLLO 11',264,28,1.65)
            rule(40,50,360,50,4,.83)
            cols=20 if wide else 16
            rows=20 if number in (4,5) else 15
            for n in range(cols+1):
                x=40+n*(320//cols)
                rule(x,70,x,70+rows*13,1 if n%4 else 3,.37 if n%4 else .73)
            for n in range(rows+1):
                y=70+n*13
                rule(40,y,360,y,1 if n%5 else 3,.41 if n%5 else .77)
            if number in (4,5):
                series=[(40+elapsed/2,330-260*(h/55000 if wide else v/6000))
                        for elapsed,h,_,v in base.HISTORY[:4]]
                path(series,6,.95)
                for x,y in series:
                    x,y=int(x),int(y)
                    rule(x-4,y,x+4,y,2,.94)
                    rule(x,y-4,x,y+4,2,.94)
                write('FT' if wide else 'FT/SEC',44,345,1.65)
                write('SEC',323,345,1.65)
                tone(40,70,360,331,.84 if wide else .77)
                box(40,70,360,330,3,.90)
            else:
                box(40,276,360,362,2)
                for x in (108,281): rule(x,276,x,362,2)
                for y in (300,320,340): rule(40,y,360,y,2)
                for label,x in [('GET',46),('NOTES',116),('TIME',287)]: write(label,x,283,1.8,2)
                tone(40,276,360,300,.56)
                if number==7:
                    tone(40,70,120,266,.61)
                    tone(120,70,360,97,.44)
        elif number in (8,9,10,11):
            # Wide paste-on bookplates. Print aspect is set by physical labels.
            title=('MISSION RULES','FLIGHT PLAN','PROCEDURES','APOLLO 11')[number-8]
            box(15,27,385,373,4,.75)
            write(title,(400-len(title)*25.2)/2,110,4.2,6,.91,4.)
            rule(49,252,352,252,4,.74)
            subtitle=('APOLLO 11','APOLLO 11','INDEX','LM')[number-8]
            write(subtitle,48,276,2.9,4,.79,3.)
        elif number in (12,13,14):
            # Narrow reference slips with a paper margin for tape.
            slip=number-12
            # Conversion slips use the same four early descent samples as
            # the charts. The marks are prior readings, never the alarm list.
            if slip==1:
                # Cut-down time conversion card with a reversed title.
                caption('PDI',42,53,139,4.5)
                write('APOLLO 11',198,61,3.25,3,.84,.72)
                box(30,101,373,371,4,.84)
                rule(33,146,372,146,4,.83)
                rule(144,103,144,372,4,.82)
                tone(34,105,371,145,.60)
                tone(35,150,142,370,.78)
                write('SEC',45,116,4.1,3,.90,.76)
                write('GET',166,116,4.1,3,.90,.76)
                for n,row in enumerate(base.HISTORY[:4]):
                    t=base.at_second(row[0]-base.PDI_BACK,'S1')
                    y=164+55*n
                    write(str(row[0]),48,y,4.4,4,.90,.81)
                    write(base.clock(t,'S1'),157,y,3.75,3,.90,.81)
                    rule(33,y+39,370,y+39,3,.77)
                continue
            if slip==2:
                sprockets()
                for y in range(99,358,42): tone(32,y,373,y+21,.68)
                area=tile[39:69,33:370]
                area[:]=1.
                write('VELOCITY',47,46,6.3,4,.96,.39)
                area[:]=1.-.84*area
            else:
                write('HEIGHT',34,48,6,4,.89,.38)
            box(30,75,374,377,3,.64)
            rule(32,95,373,95,3,.81)
            write('SEC',46,81,3,2,.88,.40)
            write(('FT','GET','FT/SEC')[slip],185,81,3,2,.88,.40)
            rule(145,75,145,376,5,.81)
            tone(32,77,374,96,.39)
            tone(32,98,145,377,.61)
            for n,y in enumerate(range(98,357,(13,16,21)[slip])):
                if n<4:
                    elapsed,height,_,speed=base.HISTORY[n]
                    write(str(elapsed),51,y+3,3,2,.84,.39)
                    write(str(speed if slip==2 else height),181,y+3,3,2,.84,.39)
                rule(31,y+(20 if slip==2 else 11),374,y+(20 if slip==2 else 11),2,.58)
        else:
            caption('INDEX',60,53,216,4.6)
            for n,name in enumerate(('LM','GUIDANCE','CONTROL','FLIGHT','PROCEDURES','NETWORK')):
                y=105+n*41
                write(name,62,y+10,3,3,.84)
                rule(56,y-2,350,y-2,2,.50)
                box(311,y+7,333,y+23,3,.80)
            rule(57,350,350,350,2,.67)
    im=bpy.data.images.new('DESKS_Typescript',M,M,alpha=False)
    im.colorspace_settings.name='Non-Color'
    rgba=np.empty((M,M,4),np.float32)
    rgba[:,:,:3]=field[::-1,:,None]
    rgba[:,:,3]=1.
    im.pixels.foreach_set(rgba.ravel())
    im.update()
    im.pack()
    return im

def uv(tile,u,v):
    return ((tile%4+.01+.98*u)*.25,(3-tile//4+.01+.98*v)*.25)
