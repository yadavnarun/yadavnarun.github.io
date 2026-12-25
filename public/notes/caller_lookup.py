#!/usr/bin/env python3
"""Decide what a phone agent does next when it looks up a caller. Run it to see the demo.

The model gets one of three answers: ask for a field, go to a person, or found.
It never hears how many records matched, or anything that's in them. MIT licence.
"""
ORDER = ["last4", "dob", "postcode"]   # what to ask for, in this order


def next_step(records, answers, need=2):
    """answers: what the caller has said so far, already cleaned up, e.g. {"last4": "0123"}.
    If they don't know one, pass "" for it. A blank never matches a blank in your records."""
    left = [r for r in records if all(v and r.get(k) == v for k, v in answers.items())]
    if len(left) == 1 and len(answers) >= need:
        return {"do": "found", "record": left[0]["id"], "verified": False}
    todo = [field for field in ORDER if field not in answers]
    return {"do": "ask", "field": todo[0]} if todo else {"do": "person"}


if __name__ == "__main__":
    made_up = [
        {"id": "c1", "last4": "0123", "dob": "1984-03-09", "postcode": "ZZ1 1AA"},
        {"id": "c2", "last4": "0123", "dob": "1991-11-30", "postcode": "ZZ1 1AA"},
        {"id": "c3", "last4": "0456", "dob": "1991-11-30", "postcode": "ZZ2 2BB"},
    ]
    for label, answers in [
            ("two matches", {"last4": "0123"}),
            ("one match", {"last4": "0456"}),
            ("no match", {"last4": "0999"}),
            ("two, then one", {"last4": "0123", "dob": "1991-11-30"}),
            ("misheard digits", {"last4": "0456", "dob": "1984-03-09"}),
            ("nothing fits", {"last4": "0999", "dob": "1970-05-05", "postcode": "ZZ9 9ZZ"})]:
        print(f"{label:16}", next_step(made_up, answers))
