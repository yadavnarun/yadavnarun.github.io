"""Stateful PCM16 <-> 8 kHz mu-law converter for phone calls. Standard library only, Python 3.12+.

    from phone_audio_convert import PhoneOut, PhoneIn

    out = PhoneOut(24000)          # one per call, never shared and never rebuilt per chunk
    ulaw = out.feed(pcm_chunk)     # any chunk size, even an odd number of bytes
    ulaw += out.flush()            # when the bot has finished talking

    mic = PhoneIn(16000)           # one per call
    pcm = mic.feed(ulaw_frame)

Self-test:  python3 phone_audio_convert.py
"""
import math
import sys
from array import array
from math import gcd, sumprod


def ulaw_to_int(byte):
    byte = ~byte & 0xFF
    size = (((byte & 0x0F) << 3) + 132 << (byte >> 4 & 7)) - 132
    return -size if byte & 0x80 else size


def int_to_ulaw(sample):                      # same steps as audioop.lin2ulaw
    sample >>= 2
    mask = 0x7F if sample < 0 else 0xFF
    size = min(abs(sample), 8159) + 33
    seg = size.bit_length() - 6
    return (0x7F if seg >= 8 else seg << 4 | size >> seg + 1 & 0x0F) ^ mask


DECODE = [ulaw_to_int(b) for b in range(256)]
ENCODE = bytes(int_to_ulaw(s if s < 32768 else s - 65536) for s in range(65536))


class Resampler:
    """Low-pass filter plus rate change. Keeps its history between calls."""

    def __init__(self, src, dst, zeros=16):
        self.up, self.down = dst // gcd(src, dst), src // gcd(src, dst)
        wide = max(self.up, self.down)
        self.size = math.ceil(2 * zeros * wide / self.up)          # taps per output sample
        n, cut = self.size * self.up, 0.92 / wide                  # 24k to 8k: cuts at 3.68 kHz
        h = []
        for i in range(n):
            x = i - (n - 1) / 2
            sinc = cut if x == 0 else math.sin(math.pi * cut * x) / (math.pi * x)
            w = 2 * math.pi * (i + 0.5) / n
            h.append(sinc * (0.42 - 0.5 * math.cos(w) + 0.08 * math.cos(2 * w)))   # Blackman
        gain = self.up / sum(h)
        self.taps = [[v * gain for v in h[p::self.up]][::-1] for p in range(self.up)]
        self.reset()

    def reset(self):
        self.buf, self.pos = [0.0] * (self.size - 1), 0

    def feed(self, samples):
        self.buf.extend(samples)
        out, buf, pos, up, size = [], self.buf, self.pos, self.up, self.size
        while pos // up + size <= len(buf):
            i = pos // up
            y = round(sumprod(self.taps[pos % up], buf[i:i + size]))
            out.append(max(-32768, min(32767, y)))
            pos += self.down
        used = min(pos // up, len(buf))
        del buf[:used]
        self.pos = pos - used * up
        return out

    def flush(self):
        out = self.feed([0.0] * (self.size // 2))
        self.reset()
        return out


class PhoneOut:
    """PCM16 little-endian mono in, raw 8 kHz mu-law out."""

    def __init__(self, src_rate=24000):
        self.rs, self.odd = Resampler(src_rate, 8000), b""

    def feed(self, chunk):
        chunk = self.odd + chunk
        cut = len(chunk) & ~1                 # half a sample waits for the next chunk
        chunk, self.odd = chunk[:cut], chunk[cut:]
        pcm = array("h", chunk)
        if sys.byteorder == "big":
            pcm.byteswap()
        return bytes(ENCODE[s & 0xFFFF] for s in self.rs.feed(pcm))

    def flush(self):
        self.odd = b""
        return bytes(ENCODE[s & 0xFFFF] for s in self.rs.flush())

    def reset(self):                          # caller interrupted: forget the old sentence
        self.odd = b""
        self.rs.reset()


class PhoneIn:
    """Raw 8 kHz mu-law in, PCM16 little-endian mono out."""

    def __init__(self, dst_rate=16000):
        self.rs = Resampler(8000, dst_rate)

    def feed(self, ulaw):
        pcm = array("h", self.rs.feed([DECODE[b] for b in ulaw]))
        if sys.byteorder == "big":
            pcm.byteswap()
        return pcm.tobytes()


def _tone_db(hz, src=24000, dst=8000):
    """Level of a tone after the resampler, compared with what went in."""
    x = [16000 * math.sin(2 * math.pi * hz * i / src) for i in range(src)]
    y = Resampler(src, dst).feed(x)[400:]
    return 10 * math.log10(sum(v * v for v in y) / len(y) / (16000 ** 2 / 2) + 1e-12)


if __name__ == "__main__":
    import random
    rnd = random.Random(1)
    pcm = array("h", (int(9000 * math.sin(i * i / 9e5)) for i in range(48000))).tobytes()
    whole = PhoneOut()
    a = whole.feed(pcm) + whole.flush()
    parts, b, i = PhoneOut(), b"", 0
    while i < len(pcm):
        n = rnd.randint(1, 3000)              # odd sizes on purpose
        b += parts.feed(pcm[i:i + n])
        i += n
    b += parts.flush()
    print("random chunks == one piece:", a == b, "|", len(a), "bytes for 2 s")
    for hz in (300, 1000, 3000, 3400, 4500, 5000, 7000, 11000):
        print(f"{hz:>6} Hz in, 24k to 8k: {_tone_db(hz):6.1f} dB")
