"""What audioop.ratecv does to phone audio: tones that fold back, and drift from passing None.

Needs audioop: Python 3.12 or older, or 3.13+ with the audioop-lts package.
Needs phone_audio_convert.py in the same folder (Python 3.12+), for comparison.

    python3.12 -W ignore phone_audio_ratecv.py
"""
import audioop
import math
from array import array

from phone_audio_convert import Resampler


def tone(hz, rate, seconds=1):
    return array("h", (round(16000 * math.sin(2 * math.pi * hz * i / rate)) for i in range(rate * seconds)))


def level(x):
    x = x[400:-400]
    return 10 * math.log10(sum(v * v for v in x) / len(x) / (16000 ** 2 / 2) + 1e-12)


def chunked(pcm, src, dst, size, keep):
    out, state = b"", None
    for i in range(0, len(pcm), size * 2):
        part, new = audioop.ratecv(pcm[i:i + size * 2], 2, 1, src, dst, state)
        state = new if keep else None
        out += part
    return out


x = tone(5000, 24000)
print("24k to 8k is just every third sample:",
      audioop.ratecv(x.tobytes(), 2, 1, 24000, 8000, None)[0] == x[::3].tobytes())
half = audioop.ratecv(x.tobytes(), 2, 1, 24000, 16000, None)[0]
print("24k to 16k to 8k, same thing:        ",
      audioop.ratecv(half, 2, 1, 16000, 8000, None)[0] == x[::3].tobytes())

print("\ntone in   comes out at   ratecv   ratecv(1,1)   with a filter")
for hz in (1000, 3000, 5000, 6000, 7000, 9000, 11000):
    x = tone(hz, 24000)
    plain, soft = (array("h", audioop.ratecv(x.tobytes(), 2, 1, 24000, 8000, None, 1, w)[0]) for w in (0, 1))
    lands = min(hz % 8000, 8000 - hz % 8000)
    print(f"{hz:>6} Hz {lands:>9} Hz {level(plain):>8.1f} {level(soft):>13.1f} {level(Resampler(24000, 8000).feed(x)):>15.1f}")

print("\none minute of audio, length error in ms")
print(f"{'':<16}{'chunk':>14}{'state kept':>12}{'None':>8}")
for src, dst, sizes in ((8000, 16000, (160,)), (8000, 24000, (160,)), (24000, 8000, (480, 500, 512, 1024, 2048))):
    minute = bytes(2 * 60 * src)
    for size in sizes:
        err = [round((len(chunked(minute, src, dst, size, k)) / 2 / dst - 60) * 1000) for k in (True, False)]
        print(f"{src:>6} to {dst:<6}{size:>8} samples{err[0]:>11}{err[1]:>9}")
