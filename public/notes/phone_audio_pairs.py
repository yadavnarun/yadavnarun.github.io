"""What each wrong format pairing does to a voice: length, level while talking, level in the pauses.

Standard library, Python 3.12+. Needs phone_audio_convert.py in the same folder.

    python3 phone_audio_pairs.py              # built-in synthetic voice
    python3 phone_audio_pairs.py voice.wav    # your own: 24 kHz, 16-bit, mono

Levels are RMS against 32768, per 20 ms, with any constant offset removed (you can't hear that part).
"""
import base64
import math
import random
import sys
import wave
from array import array

from phone_audio_convert import DECODE, ENCODE, Resampler

RATE = 24000


def voice(seconds=6.0, seed=7):
    """Buzz through three resonances, hiss for the s sounds, faint room noise in the pauses."""
    rnd, out, phase = random.Random(seed), [], 0.0
    bands = [(650, 0.97, 1.0), (1400, 0.96, 0.5), (2600, 0.95, 0.25)]
    mem = [[0.0, 0.0] for _ in bands]
    last = 0.0
    for i in range(int(seconds * RATE)):
        t = i / RATE
        beat = t % 0.75                                    # 0.45 s buzz, 0.1 s hiss, 0.2 s pause
        phase += (125 + 25 * math.sin(2 * math.pi * 0.4 * t)) / RATE
        pulse = 0.0
        if phase >= 1:
            phase -= 1
            pulse = 1.0 if beat < 0.45 else 0.0
        v = 0.0
        for (f, r, g), m in zip(bands, mem):
            y = pulse * g + 2 * r * math.cos(2 * math.pi * f / RATE) * m[0] - r * r * m[1]
            m[1], m[0] = m[0], y
            v += y
        n = rnd.uniform(-1, 1)
        hiss = (n - last) * 900 if 0.45 <= beat < 0.55 else 0.0
        last = n
        out.append(max(-32768, min(32767, round(v * 7000 + hiss + rnd.gauss(0, 2)))))
    return out


def le16(s):
    a = array("h", s)
    if sys.byteorder == "big":
        a.byteswap()
    return a.tobytes()


def as_pcm(b):
    a = array("h", b[:len(b) & ~1])
    if sys.byteorder == "big":
        a.byteswap()
    return a


def ulaw(s):
    return bytes(ENCODE[v & 0xFFFF] for v in s)


def alaw(s):
    def one(v):
        v >>= 3
        mask = 0xD5 if v >= 0 else 0x55
        v = v if v >= 0 else -v - 1
        seg = max(0, v.bit_length() - 5)
        return (seg << 4 | (v >> max(1, seg) & 0x0F)) ^ mask
    return bytes(map(one, s))


def as_ulaw(b):
    return [DECODE[x] for x in b]


def levels(sig, talk):
    """Stretch the talk/pause map over the signal, then average the energy in each part."""
    n, sums = len(sig), {True: [0.0, 0], False: [0.0, 0]}
    for k, on in enumerate(talk):
        part = sig[k * n // len(talk):(k + 1) * n // len(talk)]
        mean = sum(part) / len(part)
        sums[on][0] += sum((v - mean) ** 2 for v in part)
        sums[on][1] += len(part)
    return [10 * math.log10(e / max(c, 1) / 32768 ** 2 + 1e-12) for e, c in (sums[True], sums[False])]


def talk_map(s, frame=480):
    e = [sum(v * v for v in s[i:i + frame]) for i in range(0, len(s) - frame + 1, frame)]
    return [x > max(e) * 1e-4 for x in e]


def main(path=None):
    if path:
        with wave.open(path) as w:
            assert (w.getframerate(), w.getsampwidth(), w.getnchannels()) == (RATE, 2, 1), "24 kHz 16-bit mono please"
            s24 = list(as_pcm(w.readframes(w.getnframes())))
    else:
        s24 = voice()
    s24 = s24[:len(s24) // 480 * 480]
    talk, secs = talk_map(s24), len(s24) / RATE
    s16, s8 = Resampler(RATE, 16000).feed(s24), Resampler(RATE, 8000).feed(s24)
    swap = array("h", as_pcm(le16(s24)))
    swap.byteswap()
    rows = [
        ("What was sent", "What it was read as", None, None),
        ("mu-law 8k", "mu-law 8k (correct)", as_ulaw(ulaw(s8)), 8000),
        ("PCM16 24k", "mu-law 8k", as_ulaw(le16(s24)), 8000),
        ("PCM16 8k", "mu-law 8k", as_ulaw(le16(s8)), 8000),
        ("mu-law 24k", "mu-law 8k", as_ulaw(ulaw(s24)), 8000),
        ("mu-law 16k", "mu-law 8k", as_ulaw(ulaw(s16)), 8000),
        ("A-law 8k", "mu-law 8k", as_ulaw(alaw(s8)), 8000),
        ("mu-law, base64 twice", "mu-law 8k", as_ulaw(base64.b64encode(ulaw(s8))), 8000),
        ("mu-law 8k", "PCM16 8k", as_pcm(ulaw(s8)), 8000),
        ("mu-law 8k", "PCM16 24k", as_pcm(ulaw(s8)), 24000),
        ("PCM16 8k", "PCM16 16k", s8, 16000),
        ("PCM16 8k", "PCM16 24k", s8, 24000),
        ("PCM16 24k", "PCM16 16k", s24, 16000),
        ("PCM16 24k, one byte off", "PCM16 24k", as_pcm(le16(s24)[1:]), 24000),
        ("PCM16 24k, bytes swapped", "PCM16 24k", swap, 24000),
        ("PCM16 24k stereo", "PCM16 24k mono", [v for v in s24 for _ in (0, 1)], 24000),
    ]
    for sent, read, sig, rate in rows:
        if sig is None:
            print(f"{sent:<26}{read:<22}{'length':>7}{'talking':>9}{'pauses':>9}")
            continue
        on, off = levels(sig, talk)
        print(f"{sent:<26}{read:<22}{len(sig) / rate / secs:>6.2f}x{on:>9.1f}{off:>9.1f}")
    import io
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(b"")
    head = as_ulaw(f.getvalue())
    print(f"\nWAV header read as mu-law: {len(head)} bytes, {len(head) / 8:.1f} ms, peak {max(map(abs, head))}")
    print("Padding byte 0x00:", DECODE[0], "| 0xFF:", DECODE[255], "| 0x7F:", DECODE[127], "| 0xD5 (A-law silence):", DECODE[0xD5])


if __name__ == "__main__":
    main(*sys.argv[1:2])
