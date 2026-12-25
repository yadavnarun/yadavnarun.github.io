#!/usr/bin/env python3
"""How many DPI of your scan are left after an AI API shrinks the page, and how tall
the small print ends up in pixels.

    python small-print-dpi.py                          A4, 8 point, whole / 2 / 4 parts
    python small-print-dpi.py --page letter --points 6 8 10
    python small-print-dpi.py --page 4x9 --dpi 300     a receipt, inches
    python small-print-dpi.py --csv > sizes.csv        every combination, for a spreadsheet
    python small-print-dpi.py --check                  the docs' own worked examples

Rules are the ones Anthropic and OpenAI documented on 25 December 2026. They change,
so run --check against the current docs before you trust a number. Google documents a
token budget for Gemini and no pixel size, so there is nothing to calculate for it.

Letter heights use Arial: capitals and digits 0.716 of the point size, x-height 0.519.
Nothing is sent anywhere. Python 3.9+, standard library only.
"""
import argparse
import math
import sys

PAGES = {"a4": (210 / 25.4, 297 / 25.4), "letter": (8.5, 11.0)}
CAP, XH = 1467 / 2048, 1062 / 2048          # Arial's own OS/2 table


def patches(w, h, size):
    return math.ceil(w / size) * math.ceil(h / size)


def claude(w, h, edge, budget):
    """Same search as resized_size() in Anthropic's coordinates guide."""
    def fits(a, b):
        return max(math.ceil(a / 28), math.ceil(b / 28)) * 28 <= edge and patches(a, b, 28) <= budget
    if fits(w, h):
        return w, h
    if h > w:
        return claude(h, w, edge, budget)[::-1]
    ratio, lo, hi = w / h, 1, w             # as in the docs: mid * h / w rounds ties differently
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if fits(mid, max(round(mid / ratio), 1)):
            lo = mid
        else:
            hi = mid
    return lo, max(round(lo / ratio), 1)


def box(w, h, side):
    k = min(1, side / max(w, h))
    return max(round(w * k), 1), max(round(h * k), 1)


def openai_patch(w, h, side, budget):
    """Fit the pixel limit, then the 32 px patch budget. None = the API rejects it."""
    w, h = box(w, h, side)
    if budget and patches(w, h, 32) > budget:
        k = math.sqrt(32 * 32 * budget / (w * h))
        a, b = w * k / 32, h * k / 32
        k *= min(math.floor(a + 1e-9) / a, math.floor(b + 1e-9) / b)
        w, h = math.floor(w * k + 1e-9), math.floor(h * k + 1e-9)
    return (w, h) if patches(w, h, 32) <= 30000 else None


def openai_tile(w, h):
    w, h = box(w, h, 2048)
    k = min(1, 768 / min(w, h))
    return math.floor(w * k + 1e-9), math.floor(h * k + 1e-9)


RULES = [
    ("Anthropic: models before Claude 4.7", lambda w, h: claude(w, h, 1568, 1568)),
    ("Anthropic: Claude 4.7 and later", lambda w, h: claude(w, h, 2576, 4784)),
    ("OpenAI: gpt-4.1, 4o, 4o-mini, 5.1 (high, auto)", openai_tile),
    ("OpenAI: gpt-4.1-mini, 5.2 (all); 5.4 (low)", lambda w, h: openai_patch(w, h, 2048, 6144)),
    ("OpenAI: gpt-5.4 (high, auto); 5.5, 5.6 (high)", lambda w, h: openai_patch(w, h, 2048, 2500)),
    ("OpenAI: gpt-5.4 (original); 5.5 (original, auto)", lambda w, h: openai_patch(w, h, 6000, 10000)),
    ("OpenAI: gpt-5.5, 5.6, 6-astra (low)", lambda w, h: openai_patch(w, h, 512, None)),
    ("OpenAI: gpt-5.6, 6-astra (original, auto)", lambda w, h: openai_patch(w, h, 65535, None)),
    ("OpenAI: gpt-6-astra (high)", lambda w, h: openai_patch(w, h, 65535, 2500)),
]


def left(rule, page, dpi, parts=1, overlap=0.1):
    """DPI that reaches the model. 2 parts = top and bottom, 4 = two by two.
    Neighbours share a strip `overlap` of the page side wide."""
    w, h = page
    if parts > 1:
        h *= (1 + overlap) / 2
    if parts == 4:
        w *= (1 + overlap) / 2
    size = rule(round(w * dpi), round(h * dpi))
    return size and max(size) / max(w, h)


def ceiling(rule, page, parts, overlap, top=1200):
    """The most DPI the model can get. Scanning above this adds no pixels."""
    got = {d: v for d in range(30, top + 1) if (v := left(rule, page, d, parts, overlap))}
    if max(got) < top:
        return f"none, rejected above {max(got)}"
    best = max(got.values())
    return f"over {top}" if best > top - 1 else f"{best:.0f}"


def table(page, dpis, points, parts, overlap):
    for n in parts:
        print(f"\n== {'whole page' if n == 1 else f'{n} parts, {overlap:.0%} overlap'}: DPI left after resizing")
        print(f"{'':50}" + "".join(f"{'scan ' + str(d):>10}" for d in dpis) + "   no gain above")
        for name, rule in RULES:
            cells = [left(rule, page, d, n, overlap) for d in dpis]
            print(f"{name:50}" + "".join(f"{c:10.0f}" if c else f"{'REJECTED':>10}" for c in cells)
                  + "   " + ceiling(rule, page, n, overlap))
    d = dpis[-2] if len(dpis) > 1 else dpis[0]
    print(f"\n== pixels tall after resizing, {d} DPI scan (capital letter or digit / x-height, Arial)")
    print(f"{'':50}" + "".join(f"{f'{p:g}pt x{n}':>13}" for p in points for n in parts))
    for name, rule in RULES:
        row = ""
        for p in points:
            for n in parts:
                v = left(rule, page, d, n, overlap)
                row += f"{f'{p / 72 * v * CAP:.1f} / {p / 72 * v * XH:.1f}':>13}" if v else f"{'REJECTED':>13}"
        print(f"{name:50}{row}")


def csv(page, dpis, points, parts, overlap):
    print("rule,scan_dpi,parts,dpi_left,point_size,capital_px,x_height_px")
    for name, rule in RULES:
        for d in dpis:
            for n in parts:
                v = left(rule, page, d, n, overlap)
                for p in points:
                    tail = f"{v:.0f},{p:g},{p / 72 * v * CAP:.1f},{p / 72 * v * XH:.1f}" if v else f"rejected,{p:g},,"
                    print(f'"{name}",{d},{n},{tail}')


def check():
    std, high = RULES[0][1], RULES[1][1]
    astra = RULES[8][1]
    cases = [  # (what, got, documented)
        ("Anthropic 1075x1520 standard", std(1075, 1520), (924, 1307)),
        ("Anthropic 1075x1520 high-res", high(1075, 1520), (1075, 1520)),
        ("Anthropic 1000x1000 standard", std(1000, 1000), (1000, 1000)),
        ("Anthropic 1092x1092 standard", std(1092, 1092), (1092, 1092)),
        ("Anthropic 1920x1080 standard", std(1920, 1080), (1456, 819)),
        ("Anthropic 1920x1080 high-res", high(1920, 1080), (1920, 1080)),
        # Their table prints 1269x952. Their own reference code returns 1270x952, and so does this.
        ("Anthropic 2000x1500 standard (docs table: 1269)", std(2000, 1500), (1270, 952)),
        ("Anthropic 2000x1500 high-res", high(2000, 1500), (2000, 1500)),
        ("Anthropic 3840x2160 standard", std(3840, 2160), (1456, 819)),
        ("Anthropic 3840x2160 high-res", high(3840, 2160), (2576, 1449)),
        ("OpenAI 1024x1024 astra high", astra(1024, 1024), (1024, 1024)),
        ("OpenAI 2048x2048 astra high", astra(2048, 2048), (1600, 1600)),
        ("OpenAI 4096x512 astra high", astra(4096, 512), (4096, 512)),
        ("OpenAI 6000x6000 astra original", RULES[7][1](6000, 6000), None),
        ("OpenAI 6000x6000 astra high, patches", patches(*astra(6000, 6000), 32), 2500),
    ]
    bad = 0
    for what, got, want in cases:
        bad += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} {what}: {got or 'rejected'}")
    print(f"{len(cases) - bad} of {len(cases)} match. "
          "OpenAI's 768, 2048 and 6000 px rules have no worked example to check against.")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--page", default="a4", help="a4, letter or WIDTHxHEIGHT in inches")
    ap.add_argument("--dpi", type=int, nargs="+", default=[150, 200, 300, 600])
    ap.add_argument("--points", type=float, nargs="+", default=[8])
    ap.add_argument("--parts", type=int, nargs="+", default=[1, 2, 4], choices=[1, 2, 4])
    ap.add_argument("--overlap", type=float, default=0.1)
    ap.add_argument("--csv", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        sys.exit(1 if check() else 0)
    try:
        page = PAGES.get(a.page.lower()) or tuple(float(x) for x in a.page.lower().split("x"))
        w, h = page
    except ValueError:
        ap.error("--page is a4, letter or WIDTHxHEIGHT in inches, like 4x9")
    if not (0.5 <= min(w, h) and max(w, h) <= 60):
        ap.error("page sides must be between 0.5 and 60 inches")
    if not all(50 <= d <= 1200 for d in a.dpi) or not 0 <= a.overlap <= 0.5:
        ap.error("--dpi must be 50 to 1200 and --overlap 0 to 0.5")
    if not all(1 <= p <= 100 for p in a.points):
        ap.error("--points must be 1 to 100")
    if max(len(a.dpi), len(a.points), len(a.parts)) > 50:
        ap.error("at most 50 values each for --dpi, --points and --parts")
    if a.csv:
        return csv((min(w, h), max(w, h)), a.dpi, a.points, a.parts, a.overlap)
    print(f"Page {w:.2f} x {h:.2f} inches")
    table((min(w, h), max(w, h)), a.dpi, a.points, a.parts, a.overlap)
    print("\nGoogle: Gemini has a token budget per image and no documented pixel size.")


if __name__ == "__main__":
    main()
