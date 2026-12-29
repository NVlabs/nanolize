"""Gando. A generator at some distance, dry air and one loose sheet."""
from pathlib import Path
import wave
import numpy as np
rate=48000
n=112*rate//24
t=np.arange(n)/rate
rng=np.random.default_rng(19730630)
f=np.fft.rfftfreq(n,1/rate)
def noise(lo,hi):
    a=np.fft.rfft(rng.standard_normal(n))
    a*=1/np.sqrt((1+(lo/(f+.01))**6)*(1+(f/hi)**6))
    v=np.fft.irfft(a)
    return v/v.std()
def gust(frame,w):
    return np.exp(-.5*((24*t+1-frame)/w)**2)
pitch=49.7+.18*noise(.3,1.3)
phi=2*np.pi*np.cumsum(pitch)/rate
engine=sum(np.sin(phi*i+rng.uniform(0,6.28))*g for i,g in [(1,.6),(2,.88),(3,.25),(4,.11),(6,.09),(10,.024)])
air=noise(63,255)+.27*noise(260,1350)
cloth=noise(590,3350)*(.29*gust(37,3)+.45*gust(60,4))*(1+.21*noise(12,75))
for at in (34.3,39,43,56.7,61.4,66,69,70.3):
    cloth+=noise(900,6100)*gust(at,rng.uniform(.10,.47))*rng.uniform(.1,.52)
cloth+=noise(134,430)*gust(69.8,.84)*.54
channels=[]
for k in range(2):
    layer=engine*(1+.045*noise(.5,2))*.8
    layer+=(.55*np.roll(air,k*7)+.37*noise(75,620)+.075*noise(800,4200))*(.76+.52*gust(43,16))
    layer+=np.roll(cloth,18*(1-k))*(1.05+k*.6)
    channels.append(layer)
s=np.stack(channels,axis=1)
s*=np.minimum(1,np.minimum(t,t[-1]-t)*45)[:,None]*.019
print('samples',len(s),'rms and peak dB',20*np.log10([np.mean(s*s)**.5,np.abs(s).max()]))
with wave.open(str(Path(__file__).with_name('ambience.wav')),'wb') as w:
    w.setparams((2,2,rate,n,'NONE','NONE'))
    w.writeframes((s*32767).round().astype('<i2').tobytes())
