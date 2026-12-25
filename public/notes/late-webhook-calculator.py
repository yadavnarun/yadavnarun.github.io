#!/usr/bin/env python3
"""After an outage: how many messages still arrive by themselves, and how long after you're back?

    python3 late-webhook-calculator.py            5 minutes, 2 hours, 1 day, 1 week
    python3 late-webhook-calculator.py 90         an outage of 90 minutes

Python 3.9+, standard library only, no network. It's arithmetic on published retry schedules
(read 26 December 2026), not a measurement. It assumes messages come in evenly, every attempt
during the outage fails at once, and each gap starts when the attempt before it failed.
Only providers that publish every gap are in here.
"""
import sys

GAPS = {   # minutes between one attempt and the next
    "Mailgun forward()": [10, 15, 30, 60, 120, 240],
    "Postmark inbound": [1, 5, 10, 10, 10, 15, 30, 60, 120, 360],
    "Slack, default": [0, 1, 5],
    "Slack, Delayed Events on": [0, 1, 5] + [60] * 24,
}


def outcome(gaps, outage):
    """outage in minutes -> (share that arrives by itself, longest wait after recovery in minutes)"""
    at, wait = 0, 0
    for gap in gaps:
        if at < outage:        # worst case: an attempt failed a moment before you came back
            wait = max(wait, gap)
        at += gap
    return min(1, at / outage), wait


def words(minutes):
    return f"{minutes:g} min" if minutes < 60 else f"{minutes / 60:g} h"


if __name__ == "__main__":
    try:
        outages = [float(a) for a in sys.argv[1:]] or [5, 120, 1440, 10080]
        if not all(0 < o <= 525600 for o in outages):
            raise ValueError
    except ValueError:
        sys.exit("give the outage in minutes, more than 0 and at most 525600 (a year)")
    print(f"{'provider':<26}{'outage':<9}{'arrive by themselves':<22}last ones up to")
    for name, gaps in GAPS.items():
        for o in outages:
            share, wait = outcome(gaps, o)
            print(f"{name:<26}{words(o):<9}{f'{share:.1%}':<22}{words(wait)} after you're back")
