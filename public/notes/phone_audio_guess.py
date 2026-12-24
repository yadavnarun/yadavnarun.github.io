"""Guess which audio format a pile of raw bytes is. Standard library, Python 3.9+.

    python3 phone_audio_guess.py dump.raw                # raw bytes
    python3 phone_audio_guess.py payload.txt             # base64 text is decoded for you, one payload or many
    python3 phone_audio_guess.py dump.raw --seconds 4.2  # you know how long it should last: get the rate

Idea: decode the bytes every possible way, and see which way makes each sample easiest to predict
from the two before it. The right format needs the fewest bits. Random bytes need 8 per byte.
The sample rate is not in the bytes. You need a clock for that, hence --seconds.
"""
import base64
import math
import re
import struct
import sys


def ulaw_to_int(b):
    b = ~b & 0xFF
    v = (((b & 0x0F) << 3) + 132 << (b >> 4 & 7)) - 132
    return -v if b & 0x80 else v


def alaw_to_int(b):
    b ^= 0x55
    seg, v = b >> 4 & 7, (b & 0x0F) << 4
    v = v + 8 if seg == 0 else v + 264 << seg - 1
    return v if b & 0x80 else -v


ULAW, ALAW = [ulaw_to_int(b) for b in range(256)], [alaw_to_int(b) for b in range(256)]


def pcm16(data, order):
    n = len(data) // 2
    return struct.unpack(f"{order}{n}h", data[:2 * n])


# name: (decode, bytes per sample, distance to the next possible value)
FORMATS = {
    "mu-law": (lambda d: [ULAW[b] for b in d], 1, lambda v: 8 << max(0, (abs(v) + 132).bit_length() - 8)),
    "A-law": (lambda d: [ALAW[b] for b in d], 1, lambda v: 16 << max(0, abs(v).bit_length() - 9)),
    "PCM16 little-endian": (lambda d: pcm16(d, "<"), 2, lambda v: 1),
    "PCM16 little-endian, starts one byte late": (lambda d: pcm16(d[1:], "<"), 2, lambda v: 1),
    "PCM16 big-endian": (lambda d: pcm16(d, ">"), 2, lambda v: 1),
}


def bits_per_byte(x, width, step, block=80):
    """Average cost of writing the samples down, if you may predict each from the two before it."""
    total = count = 0
    for s in range(2, len(x) - 1, block):
        n = min(block, len(x) - s)
        now, a, b = x[s:s + n], x[s - 1:s - 1 + n], x[s - 2:s - 2 + n]
        aa, bb = sum(v * v for v in a) + 1, sum(v * v for v in b) + 1
        ab, na, nb = (sum(map(lambda p, q: p * q, u, v)) for u, v in ((a, b), (now, a), (now, b)))
        det = aa * bb - ab * ab
        p, q = ((na * bb - nb * ab) / det, (nb * aa - na * ab) / det) if det > 0 else (0, 0)
        miss = [abs(v - p * i - q * j) for v, i, j in zip(now, a, b)]
        steps = [step(v) for v in now]
        scale = max(sum(miss) / n, sum(steps) / n / 2)
        total += sum((m / scale) / math.log(2) - math.log2(min(1, k / (2 * scale))) for m, k in zip(miss, steps))
        total += 12                                         # price of the predictor itself
        count += n * width
    return total / count


def container(d):
    """Things that announce themselves."""
    if d[:4] == b"RIFF" and d[8:12] == b"WAVE":
        i = d.find(b"fmt ")
        if i < 0 or len(d) < i + 24:
            return "WAV file with the header cut short"
        code, ch, rate, _, _, bits = struct.unpack("<HHIIHH", d[i + 8:i + 24])
        kind = {1: "PCM", 3: "float", 6: "A-law", 7: "mu-law"}.get(code, f"codec {code}")
        return f"WAV file: {kind}, {bits}-bit, {rate} Hz, {ch} channel(s). Strip the header before you stream it."
    for magic, name in ((b"ID3", "MP3"), (b"OggS", "Ogg, probably Opus"), (b"fLaC", "FLAC"), (b"\x1aE\xdf\xa3", "WebM")):
        if d.startswith(magic):
            return name + " file. Decode it, these are not samples."
    if len(d) > 4 and d[0] == 0xFF and d[1] & 0xE6 == 0xE2 and 0 < d[2] >> 4 < 15 and d[2] >> 2 & 3 < 3:
        v1 = d[1] & 8                                       # MP3 without a tag: is there a next frame?
        kbps = ((0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320) if v1 else
                (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160))[d[2] >> 4]
        hz = (44100, 48000, 32000)[d[2] >> 2 & 3] // {3: 1, 2: 2, 0: 4}.get(d[1] >> 3 & 3, 1)
        size = (144 if v1 else 72) * kbps * 1000 // hz + (d[2] >> 1 & 1)
        if d[size:size + 1] == b"\xff" and d[size + 1] == d[1]:
            return "MP3 frames. Decode them, these are not samples."
    return None


def guess(data, limit=16000):
    """Returns (format or None, how sure, note, {format: bits per byte})."""
    name = container(data)
    if name:
        return name, "certain", "", {}
    if len(data) < 32:
        return None, "low", "Too few bytes to tell.", {}
    n = len(data) // 4
    if n > 40:
        f = struct.unpack(f"<{n}f", data[:4 * n])
        if all(v == 0 or 1e-12 < abs(v) < 4 for v in f) and any(f):
            return "float32 little-endian", "high", "", {}
    if len(set(data)) <= 2:
        what = {0xFF: "mu-law silence", 0x7F: "mu-law silence", 0xD5: "A-law silence", 0x55: "A-law silence",
                0x00: "PCM silence. As mu-law it is a full-scale offset"}.get(max(data, key=data.count), "constant bytes")
        return None, "low", f"Nothing but {what}. Capture some speech.", {}
    # skip ahead to the busiest stretch, pauses say little
    if len(data) > limit:
        starts = range(0, len(data) - limit + 1, max(2, (len(data) - limit) // 16 & ~1))
        at = max(starts, key=lambda s: len(set(data[s:s + limit:7])))
        data = data[at:at + limit]
    cost = {k: bits_per_byte(dec(data), w, step) for k, (dec, w, step) in FORMATS.items()}
    first, second = sorted(cost, key=cost.get)[:2]
    if cost[first] > 7.6:
        return None, "low", "Every reading looks like noise: compressed, encrypted, or already broken.", cost
    gap = (cost[second] - cost[first]) * math.sqrt(len(data) / 160)
    return first, "high" if gap > 1.5 else "medium" if gap > 0.5 else "low", "", cost


def rates(name, size, seconds=None):
    width = 1 if "law" in name else 4 if "float" in name else 2
    known = (8000, 16000, 22050, 24000, 44100, 48000)
    if seconds:
        real = size / width / seconds
        near = min(known, key=lambda r: abs(math.log(real / r)))
        return f"{real:.0f} samples per second of real time, closest standard rate {near} Hz"
    return "would last " + ", ".join(f"{size / width / r:.2f} s at {r}" for r in known if width > 1 or r <= 24000)


def main(argv):
    path = argv[0]
    seconds = float(argv[argv.index("--seconds") + 1]) if "--seconds" in argv else None
    data = open(path, "rb").read()
    layers = 0
    while len(data) > 15 and re.fullmatch(rb"[A-Za-z0-9+/=\s]+", data):
        parts = [p[:-1] if len(p) % 4 == 1 else p for p in b"".join(data.split()).split(b"=")]   # "=" ends a payload
        data, layers = b"".join(base64.b64decode(p + b"=" * (-len(p) % 4)) for p in parts), layers + 1
    if layers:
        print(f"base64 text, decoded {layers} time(s)" + (". Twice is a bug: encode once." if layers > 1 else ""))
    name, sure, note, cost = guess(data)
    print(f"{len(data)} bytes -> {name or 'no idea'} (confidence: {sure}) {note}".rstrip())
    for k in sorted(cost, key=cost.get):
        print(f"   {cost[k]:5.2f} bits per byte  {k}")
    if name and sure != "certain":
        print("rate:", rates(name, len(data), seconds))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
