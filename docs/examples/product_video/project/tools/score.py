"""Write the score: two seconds of two decaying tones, stereo, as a 16-bit WAV file."""
import math
import struct
import sys
import wave

RATE, SECONDS = 48000, 2


def sample(i):
    t = i / RATE
    left = 0.3 * math.sin(2 * math.pi * 220 * t) * math.exp(-t)
    right = 0.3 * math.sin(2 * math.pi * 330 * t) * math.exp(-t / 2)
    return struct.pack("<hh", int(left * 32767), int(right * 32767))


with wave.open(sys.argv[1], "wb") as out:
    out.setnchannels(2)
    out.setsampwidth(2)
    out.setframerate(RATE)
    out.writeframes(b"".join(sample(i) for i in range(RATE * SECONDS)))
