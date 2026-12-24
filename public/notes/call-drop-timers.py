#!/usr/bin/env python3
"""Which timer killed my call? Ranks documented defaults by how close they are.

  python3 call-drop-timers.py CONNECT END              one call
  python3 call-drop-timers.py CONNECT END LAST_AUDIO   also try timers that start at silence
  python3 call-drop-timers.py calls.csv                many calls, columns: connect,end[,last_audio]
  python3 call-drop-timers.py --chance                 how often a random hangup matches a row

Times are ISO (2026-12-24T10:00:00Z), clock times (10:00:32) or plain seconds. CONNECT is when the call was
answered (200 OK), not when it started ringing. LAST_AUDIO is the last packet you got.
Options: --within 3 (seconds of slack), --session-expires 1800 (from your own SIP trace).

These are defaults read in docs and source code on 2026-12-24. Yours may be changed.
A match is a suspect, not proof. Standard library only, no network.
"""
import argparse
import csv
import re
from datetime import datetime

# seconds, clock starts at ("answer" or "silence"), what it is
TIMERS = [
    (15, "silence", "LiveKit SIP media_timeout: no RTP since the last packet"),
    (30, "answer", "LiveKit SIP media timeout: no RTP since the call connected"),
    (32, "answer", "SIP: the answering side never got the ACK (RFC 3261, 64*T1)"),
    (60, "silence", "Plivo media timeout, or Twilio RTP timeout (62 on SIP public edges)"),
    (60, "silence", "nginx proxy_read_timeout, or AWS ALB idle timeout, on your WebSocket"),
    (120, "silence", "Gemini Live client inactivity"),
    (300, "answer", "Cloud Run request timeout, or Google STT stream limit"),
    (300, "silence", "Pipecat idle timeout, or FreeSWITCH sample rtp-timeout-sec"),
    (480, "answer", "Amazon Nova Sonic connection limit"),
    (600, "answer", "ElevenLabs or Vapi maximum duration, or an older Gemini Live connection"),
    (600, "silence", "Retell end_call_after_silence_ms, or API Gateway WebSocket idle"),
    (900, "answer", "Gemini Live audio session without context compression"),
    (1800, "answer", "Vapi workflow maximum duration"),
    (3600, "answer", "OpenAI or Azure Realtime, Exotel stream, Retell maximum, newer Gemini connection"),
    (7200, "answer", "OpenAI GPT-Live SIP call, Vonage length_timer, API Gateway WebSocket"),
    (14400, "answer", "Plivo, Telnyx or Twilio maximum call duration"),
    (86400, "answer", "LiveKit SIP maximum call duration"),
]


def session_timers(expires):
    """RFC 4028, section 10. Counted from the answer, so only the first cycle."""
    return [
        (expires // 2, "answer", f"SIP session timer {expires}: refresh refused (408 or 481)"),
        (expires // 2 + 32, "answer", f"SIP session timer {expires}: refresh never answered"),
        (expires - min(32, expires // 3), "answer", f"SIP session timer {expires}: no refresh ever arrived"),
    ]


ZONES = set()


def when(text):
    try:
        return float(text)
    except ValueError:
        # Python before 3.11 only reads fractions of 3 or 6 digits, so pad them.
        text = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), text.strip())
        if re.match(r"\d\d:\d\d:\d\d", text):
            text = "2000-01-01T" + text  # clock time only, so a call over midnight needs dates
        try:
            t = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            raise SystemExit(f"can't read this time: {text}")
        ZONES.add(t.tzinfo is not None)
        if len(ZONES) > 1:
            raise SystemExit("some times have a time zone and some don't, so the difference would be wrong")
        return t.timestamp()


def matches(timers, call, within):
    connect, end, *rest = call
    for seconds, start, name in timers:
        if name.startswith("LiveKit SIP media timeout") and rest and rest[0] > connect:
            continue  # audio did arrive, so the longer first wait is out
        began = rest[0] if start == "silence" and rest else connect
        off = (end - began) - seconds
        if abs(off) <= within:
            note = "  (needs LAST_AUDIO to check)" if start == "silence" and not rest else ""
            yield abs(off), off, seconds, start, name + note


def chance(timers, within):
    print(f"Share of random hangup times that land within {within:g} s of a row:")
    points = {seconds for seconds, _, _ in timers}
    for low, high in ((5, 60), (60, 300), (300, 900), (900, 3600)):
        ticks = [low + i / 10 for i in range((high - low) * 10)]
        hit = sum(any(abs(t - p) <= within for p in points) for t in ticks)
        print(f"  {low:>4} to {high:>4} s   {hit / len(ticks):4.0%}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("times", nargs="*")
    ap.add_argument("--within", type=float, default=3)
    ap.add_argument("--session-expires", type=int, default=1800)
    ap.add_argument("--chance", action="store_true")
    a = ap.parse_args()
    timers = TIMERS + session_timers(a.session_expires)

    if a.chance:
        return chance(timers, a.within)
    if len(a.times) == 1:
        with open(a.times[0], newline="", encoding="utf-8-sig") as f:
            rows = [[when(c) for c in row if c.strip()] for row in csv.reader(f) if row and row[0].strip().lower() != "connect"]
        if not rows:
            ap.error("no calls in that file")
    elif len(a.times) in (2, 3):
        rows = [[when(t) for t in a.times]]
    else:
        ap.error("give CONNECT END [LAST_AUDIO], or one CSV file")
    for r in rows:
        if len(r) < 2 or r[1] < r[0] or (len(r) > 2 and not r[0] <= r[2] <= r[1]):
            ap.error(f"times out of order or missing: {r}")

    lasted = sorted(r[1] - r[0] for r in rows)
    print(f"{len(rows)} call(s), lasted {lasted[0]:.1f} to {lasted[-1]:.1f} s after the answer")
    found = {}
    for r in rows:
        for gap, off, seconds, start, name in matches(timers, r, a.within):
            found.setdefault((seconds, start, name), []).append((gap, off))
    if not found:
        return print(f"No row within {a.within:g} s. Look for a person, a crash or your own hangup code.")
    ranked = sorted(found.items(), key=lambda kv: (-len(kv[1]), sum(g for g, _ in kv[1]) / len(kv[1])))
    for (seconds, start, name), offs in ranked:
        off = sum(o for _, o in offs) / len(offs)
        print(f"{len(offs):>3}/{len(rows)} calls  {seconds:>5} s from {start:<7}  {off:+5.1f} s  {name}")


if __name__ == "__main__":
    main()
