#!/usr/bin/env python3
"""Two ways to stop a planted wrong answer from being sent, tried on five things that can go wrong.

    python3 planted-answer-send-gate.py

Everything is made up and in memory. Nothing is sent. Python 3.8+, standard library only.
"""

LIVE_PREFIX = "D-"                                                # only the live system hands these out
REAL = {"D-101": "asha@example.com", "D-102": "ben@example.com"}   # draft number -> who gets it


def block_list(draft, planted):
    """Send unless the draft is on the list of planted ones. The address travels with the draft."""
    return None if draft["id"] in planted else draft["to"]


def allow_list(draft, planted):
    """Send only if the live system made this draft. The address comes from there, never from the draft."""
    return REAL.get(draft["id"])


def plant(draft_id):
    """Run this when you create a planted answer."""
    if draft_id.startswith(LIVE_PREFIX) or draft_id in REAL:         # a free D- number could be a live draft tomorrow
        raise ValueError(f"{draft_id} is in the live number range, pick another")
    return {"id": draft_id, "to": "old-customer@example.com"}       # copied from an old ticket, address and all


CASES = [
    ("real answer", {"id": "D-101", "to": "asha@example.com"}, {"P-1"}),
    ("planted, all fine", plant("P-1"), {"P-1"}),
    ("planted, list failed to load", plant("P-1"), set()),
    ("planted, typo in the list", plant("P-1"), {"P-l"}),
    ("planted, imported again with a new number", plant("P-1-copy"), {"P-1"}),
]

if __name__ == "__main__":
    print(f"{'reviewer clicks approve on':<43}{'block list':<28}allow list")
    for name, draft, planted in CASES:
        out = [f"sent to {who}" if who else "not sent" for who in (block_list(draft, planted), allow_list(draft, planted))]
        print(f"{name:<43}{out[0].replace('@example.com', ''):<28}{out[1].replace('@example.com', '')}")
        assert (allow_list(draft, planted) is not None) == (name == "real answer")
    for what, number in (("live", "D-102"), ("future", "D-103")):
        try:
            plant(number)
        except ValueError as err:
            print(f"planting on a {what} number: refused,", err)
        else:
            raise SystemExit(f"{number} should have been refused")
