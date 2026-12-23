"""The minute noise left in a receiver after the voice has cleared.

Synthesize a continuous, quiet stereo stem. No sample library or dialogue.
"""
from pathlib import Path
import wave

import numpy as np

RATE = 48_000
SAMPLES_PER_FRAME = RATE // 24
N = 140 * SAMPLES_PER_FRAME


def generate():
    rng = np.random.default_rng(1024558)
    t = np.arange(N) / RATE
    freq = np.fft.rfftfreq(N, 1 / RATE)

    def noise(low, high):
        # Soft skirts, no mains tone, no element on a regular pulse.
        spectrum = np.fft.rfft(rng.standard_normal(N))
        shape = (freq / np.hypot(freq, low))**4 / np.hypot(1., (freq/high)**4)
        x = np.fft.irfft(shape*spectrum, n=N)
        return x / x.std()

    def ramp(start, end):
        u = np.clip((t-start)/(end-start), 0., 1.)
        return u*u*(3.-2.*u)

    # The upper band vanishes first. A little correlated low air remains
    # under the card change, then settles to silence before the master hold.
    hiss = noise(580, 2950) * np.exp(-t/.68) * (1-ramp(1.35, 2.7))
    bed = noise(120, 680) * np.exp(-t/3.4)
    side = noise(240, 1200) * np.exp(-t/2.5)
    mid = .77*hiss + .46*bed
    envelope = ramp(0., .023) * (1-ramp(2.82, 116/24))
    stereo = np.column_stack([mid+.12*side, mid-.12*side]) * envelope[:,None]
    stereo *= 10**(-49/20) / np.max(np.abs(stereo))
    pcm = np.rint(stereo*32767.).astype('<i2')
    assert pcm.shape == (280000,2)
    assert not pcm[116*SAMPLES_PER_FRAME:].any()
    return pcm


if __name__ == '__main__':
    pcm = generate()
    dest = Path(__file__).with_name('ambience.wav')
    with wave.open(str(dest),'wb') as stream:
        stream.setparams((2,2,RATE,N,'NONE','not compressed'))
        stream.writeframes(pcm.tobytes())
    with wave.open(str(dest),'rb') as stream:
        print(dest, stream.getparams())
    level = pcm.astype(float) / 32768.
    print('Peak %.2f dBFS, RMS %.2f dBFS' %
          (20*np.log10(np.max(np.abs(level))), 10*np.log10(np.mean(level**2))))
