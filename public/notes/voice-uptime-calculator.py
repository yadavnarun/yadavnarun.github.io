#!/usr/bin/env python3
"""What uptime can a voice agent promise, given the number written for each layer?

    python3 voice-uptime-calculator.py                      the example from the article
    python3 voice-uptime-calculator.py phone=99.95 speech=99.9 "llm=99.5|99.9" platform=99.9
    python3 voice-uptime-calculator.py --maintenance 360 platform=99.5
    python3 voice-uptime-calculator.py --rules              one bad month under four counting rules

"99.5|99.9" means a main provider and a backup. A call needs every layer.
The product assumes outages in different layers have nothing to do with each other.
"catch" is the share of the main provider's failures that the backup gets a fair go at:
100% is perfect independence and instant switching, 0% is no backup at all.
The incident log in --rules is made up. Not legal advice.

Standard library only. From https://narun.in/notes/ai-voice-agent-uptime-sla-what-vendors-commit-to (MIT licence)
"""
import argparse

MONTH = 30 * 24 * 60  # minutes
EXAMPLE = ["phone=99.95", "speech-to-text=99.9", "llm=99.5|99.9", "text-to-speech=99.9", "platform=99.9"]


def parse(text):
    name, eq, numbers = text.partition("=")
    try:
        values = [float(n) / 100 for n in numbers.split("|")]
    except ValueError:
        values = []
    if not (name and eq and len(values) in (1, 2) and all(0 <= v <= 1 for v in values)):
        raise SystemExit(f"can't read {text!r}: write name=99.9 or name=99.5|99.9, each 0 to 100")
    return name, values


def layer(values, catch):
    """Main works, or main is down and the backup catches it."""
    main, backup = values[0], values[1] if len(values) == 2 else 0
    return main + (1 - main) * catch * backup


def show(label, up):
    down = (1 - up) * MONTH
    print(f"  {label:<44}{up * 100:8.3f}%{down:9.1f} min")


def chain(layers, maintenance):
    print("one 30-day month                                uptime     down")
    for name, values in layers:
        show(name, values[0])
    has_backup = any(len(v) == 2 for _, v in layers)
    for catch in (0, 0.5, 0.9, 1) if has_backup else (0,):
        ups = [layer(v, catch) for _, v in layers]
        product = 1
        for up in ups:
            product *= up
        label = f"whole call, backup catches {catch:.0%}" if catch else "whole call, no backup"
        show(label, product)
        if not catch:
            show("  if outages never overlap", max(0, 1 - sum(1 - u for u in ups)))
            show("  if outages always overlap", min(ups))
        if maintenance:
            show(f"  plus {maintenance:g} min excluded maintenance", product * (1 - maintenance / MONTH))


def longer_than(errors, minutes, over=0.05):
    """Minutes above the error threshold, but only in runs of at least `minutes`."""
    down = run = 0
    for e in errors + [0]:
        if e > over:
            run += 1
        else:
            down += run if run >= minutes else 0
            run = 0
    return 1 - down / len(errors)


def average(errors, block):
    parts = [errors[i:i + block] for i in range(0, len(errors), block)]
    return 1 - sum(sum(p) / len(p) for p in parts) / len(parts)


def rules():
    errors = [0.0] * MONTH                      # share of requests failing, per minute, even traffic
    for day in range(30):                       # a 4-minute blip every day
        errors[day * 1440 + 600:day * 1440 + 604] = [1.0] * 4
    errors[20000:20030] = [1.0] * 30            # one 30-minute outage
    errors[30000:30360] = [0.04] * 360          # six hours with 4% of requests failing
    print("made-up month: 30 blips of 4 min, one 30 min outage, 6 h with 4% failing")
    show("requests that really failed", average(errors, MONTH))
    show("counts runs of 5+ min above 5% errors", longer_than(errors, 5))
    show("counts runs of 1+ min above 5% errors", longer_than(errors, 1))
    show("averages 5-minute success rates", average(errors, 5))
    show("averages 1-minute error rates", average(errors, 1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Uptime of a chain of vendors, with and without a backup.")
    ap.add_argument("layers", nargs="*", help="name=99.9 or name=99.5|99.9")
    ap.add_argument("--maintenance", type=float, default=0, help="minutes a month the contract doesn't count")
    ap.add_argument("--rules", action="store_true", help="score one made-up month under four counting rules")
    args = ap.parse_args()
    if len(args.layers) > 50 or not 0 <= args.maintenance <= MONTH:
        raise SystemExit(f"at most 50 layers, and maintenance between 0 and {MONTH} minutes")
    if args.rules:
        rules()
    else:
        chain([parse(t) for t in args.layers or EXAMPLE], args.maintenance)
