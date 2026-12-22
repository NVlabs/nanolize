"""Small hand-made stroke alphabet. The drawings are generated once and packed with the set."""
import bpy, numpy as np, random, math
# points from the cap line down. A slash lifts the pencil.
HAND={
'A':'091612305269/1555','B':'0900/003050614404/045466583909',
'C':'601003061959','D':'0900305266683909','E':'60000969/0444',
'F':'600009/0454','G':'61301103061848696434','H':'0009/6069/0564',
'I':'103050/3039/1959','J':'1060/50472908','K':'0009/6005/2569',
'L':'000969','M':'0900366069','N':'09006960','O':'511003071959676251',
'P':'091050625404','Q':'511003071959676251/4669','R':'0900/003061534405/2469',
'S':'61100214245758491907','T':'0060/3139','U':'000719496760',
'V':'00293960','W':'0019354960','X':'0069/6009','Y':'003560/3539',
'Z':'00600969','0':'2410030719496762503024','1':'133039/1959','2':'02205062450969',
'3':'0060244567693908','4':'400666/5159','5':'601004345466584909',
'6':'50301205194967654415','7':'006029/1554','8':'305153150729596634032030',
'9':'654515031140627638','-':'0564', '.':'2938',"'":'3022','/':'6009',
'+':'0565/3139',':':'2223/2627','!':'3026/2829',' ':'','*':'0256/5206/3038'
}
def ink_sheet(tag,seed):
    rng=random.Random(seed)
    n=896 if tag=='House cues' else 512
    h=n*4//3 if tag!='Exchange' else n
    s=n/896
    page=np.ones((h,n),np.float32)
    def stroke(p,q,w=2.2,shade=.8):
        x,y=p[0]*s,p[1]*s
        dx,dy=q[0]*s-x,q[1]*s-y
        w*=s
        l=max(0,int(x+min(0,dx)-w-2))
        r=min(n,int(x+max(0,dx)+w+3))
        b=max(0,int(y+min(0,dy)-w-2))
        t=min(h,int(y+max(0,dy)+w+3))
        if r<=l or t<=b:return
        xx,yy=np.meshgrid(np.arange(l,r)-x,np.arange(b,t)-y)
        f=np.clip((dx*xx+dy*yy)/(dx*dx+dy*dy+.00001),0,1)
        dist=np.sqrt((xx-f*dx)**2+(yy-f*dy)**2)
        pressure=np.clip((w+.75-dist)*.88,0,1)*shade
        tile=page[b:t,l:r]
        np.minimum(tile,1-pressure,out=tile)
    def pen(x,y,string,size=38,shade=.91):
        slope=rng.uniform(-.018,.012)
        start=x
        for ch in string:
            cap=size*rng.uniform(.89,1.1)
            slant=rng.uniform(.016,.29)
            wide=cap*rng.uniform(.81,1.04)
            baseline=y+(x-start)*slope+size*rng.uniform(-.048,.06)
            for seg in HAND[ch].split('/'):
                pts=[]
                for a,b in zip(seg[::2],seg[1::2]):
                    u=float(a)/9+rng.uniform(-.028,.028)
                    v=float(b)/9+rng.uniform(-.027,.027)
                    pts.append((x+wide*(u+slant*(1-v)),baseline+v*cap))
                for p,q in zip(pts,pts[1:]):
                    stroke(p,q,cap*rng.uniform(.047,.07),rng.uniform(.88,1)*shade)
            x+=wide*(.54 if ch in ' .:\'' else .87)
        return x
    def scratch(x,y):
        for j in range(3):
            stroke((x-4,y+8+9*j),(x+rng.uniform(108,122),y+14-j*6),rng.uniform(1.6,2.6),.86)
    if tag=='House cues':
        pen(69,143,"RAIN AT DYER'S SIDING",47)
        stroke((62,226),(792,209),2.3)
        for i,(r,t,note) in enumerate([('R1  II','8.46','DEPOT'),('R2   I','9.06','RAIN'),('R3  II','9.26','PRINT POOR'),('R4   I','9.46','SPLICE'),('R5  II','10.06',''),('R6   I','10.26','')]):
            y=302+102*i
            pen(79,y,r,42)
            pen(327,y,t,43)
            pen(571,y+5,note,27,.83)
        pen(574,713,'10.05',31,.67)
        scratch(574,713)
        pen(565,814,'10.25',30,.66)
        scratch(566,814)
        stroke((106,867),(158,864),2.5,.95)
        stroke((96,872),(166,868),1.6,.89)
        pen(310,916,'END 10.47',47)
        pen(120,1042,'LIGHTS FULL',65,.97)
        stroke((123,1129),(597,1121),2.9)
    elif tag=='Carbons':
        pen(59,85,'OCT  78    ARCS',54)
        for i in range(11):
            y=204+81*i
            stroke((35,y-20),(856,y-20),1.3,.41)
            pen(56,y,str(7+i),34)
            pen(237,y,'I     II',34)
            pen(589,y,rng.choice(['4 + 4','5 + 3','3 + 3','4 + 3']),37)
        for x in (186,516):stroke((x,177),(x,1083),1.6,.4)
    elif tag=='Exchange':
        pen(148,354,'EXT  2',141)
    shade=np.array([.521,.453,.337]) if tag=='House cues' else np.array([.393,.351,.251])
    rgb=page[::-1,:,None]*shade
    rgb*=np.random.default_rng(seed).normal(1,.037,(h,n,1))
    img=bpy.data.images.new('BREAK_'+tag,n,h,alpha=False)
    pix=np.ones((h,n,4),np.float32)
    pix[:,:,:3]=np.clip(1.055*rgb**(1/2.4)-.055,0,1)
    img.pixels.foreach_set(pix.ravel());img.pack()
    return img
