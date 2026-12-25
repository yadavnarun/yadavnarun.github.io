"""Can an agent overwrite what a colleague just typed? A fake CRM, a calculator and a safe write.

Standard library only. Nothing here opens a network connection. All records are made up.

  python3 crm_stale_write.py                      five ways to write, compared on the fake CRM
  python3 crm_stale_write.py rate                 how often it happens, with the default numbers
  python3 crm_stale_write.py rate --edits 2 --seconds 30 --writes 2000
  python3 crm_stale_write.py rate --busy-share 0.05 --busy-edits 3 --busy-minutes 10

To use safe_write() with your own CRM, write a small class with two methods:
  read(record_id)                       returns (fields as a dict, version)
  write(record_id, changes, version)    raises Stale if the record is no longer at that version
"""
import argparse
import copy
import math
import random
import sys


class Stale(Exception):
    """The record changed after we read it. In a real CRM: a 409 or a 412."""


# ---------------------------------------------------------------- the safe write

def safe_write(crm, record_id, decide, can_merge=()):
    """Write only if nobody touched the record since we read it. Returns (outcome, detail).

    decide(record) returns the fields to change, {} for nothing to do, or None for "ask a person".
    It must work from the record it is given, because it runs again on fresh data after a conflict.
    can_merge names fields whose new value is built from the current one, like a line added to notes.
    """
    first, version = crm.read(record_id)
    record = first
    for attempt in (1, 2):
        wanted = decide(copy.deepcopy(record))     # a copy, so decide can edit lists in place
        if wanted is None:
            return "person", "the agent could not decide"
        changes = {k: v for k, v in wanted.items() if k not in record or record[k] != v}
        if not changes:
            return "nothing", "no change needed"
        # Somebody else changed a field we also want to change. Their value is newer. Don't guess.
        clash = sorted(k for k in changes if k not in can_merge and record.get(k) != first.get(k))
        if clash:
            return "person", "also changed by someone else: " + ", ".join(clash)
        try:
            crm.write(record_id, changes, version)
            return "written", ", ".join(sorted(changes))
        except Stale:
            if attempt == 1:
                record, version = crm.read(record_id)
    return "person", "the record changed twice while the agent was working"


# ---------------------------------------------------------------- how often it happens

def chance(edits, seconds, period_seconds):
    """Chance of at least one edit in the gap, if edits land at random at a steady average rate."""
    return -math.expm1(-edits * seconds / period_seconds)


def rate(edits=2.0, hours=8.0, seconds=30.0, writes=2000, busy_share=0.0, busy_edits=3.0,
         busy_minutes=10.0):
    quiet = chance(edits, seconds, hours * 3600)
    busy = chance(busy_edits, seconds, busy_minutes * 60)
    mixed = (1 - busy_share) * quiet + busy_share * busy
    return {"quiet": quiet, "busy": busy, "mixed": mixed, "per_month": mixed * writes,
            "at_least_one": -math.expm1(writes * math.log1p(-mixed)) if mixed < 1 else 1.0}


# ---------------------------------------------------------------- the fake CRM

class FakeCRM:
    """One record and a clock. A person's edit is applied when the clock passes its time."""

    def __init__(self, record, edits=()):
        self.fields, self.version, self.now = dict(record), 1, 0.0
        self.edits = sorted(edits, key=lambda e: e[0])     # (time, function(fields) -> changes)

    def wait(self, seconds):
        self.now += seconds
        while self.edits and self.edits[0][0] <= self.now:
            self._save(self.edits.pop(0)[1](dict(self.fields)))

    def _save(self, changes):
        self.fields.update(changes)
        self.version += 1

    def read(self, record_id):
        return dict(self.fields), self.version

    def write(self, record_id, changes, version=None):
        if version is not None and version != self.version:
            raise Stale(record_id)
        self._save(changes)


# ---------------------------------------------------------------- five made-up situations

START = {"status": "new", "phone": "555-0100", "visit_day": "Mon", "visit_time": "09:00",
         "notes": "Met at the fair.", "do_not_contact": False, "next_step": ""}
OPEN_SLOTS = {("Mon", "09:00"), ("Mon", "16:00"), ("Tue", "09:00")}
AGENT_LINE, PERSON_LINE = "\nAgent: asked for a quote.", "\nColleague: wants a call in May."


def move_visit(record):          # the customer asked for Tuesday
    ok = ("Tue", record["visit_time"]) in OPEN_SLOTS
    return {"visit_day": "Tue"} if ok else None


def add_note(record):            # skips the line if it is already there, so a rerun is harmless
    return {} if AGENT_LINE in record["notes"] else {"notes": record["notes"] + AGENT_LINE}


def plan_call(record):
    return {} if record["do_not_contact"] else {"next_step": "call tomorrow"}


# name, what the agent does, what the person does, the person's edit survived?, record makes sense?
CASES = [
    ("different fields", lambda r: {"status": "contacted"}, lambda r: {"phone": "555-0199"},
     lambda r: r["phone"] == "555-0199", lambda r: True),
    ("same field", lambda r: {"phone": "555-0142"}, lambda r: {"phone": "555-0199"},
     lambda r: r["phone"] == "555-0199", lambda r: True),
    ("notes, both add a line", add_note, lambda r: {"notes": r["notes"] + PERSON_LINE},
     lambda r: PERSON_LINE in r["notes"], lambda r: True),
    ("two fields that belong together", move_visit, lambda r: {"visit_time": "16:00"},
     lambda r: r["visit_time"] == "16:00",
     lambda r: (r["visit_day"], r["visit_time"]) in OPEN_SLOTS),
    ("decision based on an old value", plan_call, lambda r: {"do_not_contact": True},
     lambda r: r["do_not_contact"], lambda r: not (r["do_not_contact"] and r["next_step"])),
]


# ---------------------------------------------------------------- five ways to write

class Slow:
    """Adds the agent's thinking time and the short gap before a write to the fake CRM."""

    def __init__(self, crm, think, gap, check_version=True):
        self.crm, self.think, self.gap, self.check = crm, think, gap, check_version

    def read(self, record_id):
        return self.crm.read(record_id)

    def deciding(self, decide):
        def slow(record):
            self.crm.wait(self.think)
            return decide(record)
        return slow

    def write(self, record_id, changes, version):
        if not self.check:                      # look again, compare, then write without a check
            if self.crm.read(record_id)[1] != version:
                raise Stale(record_id)
            version = None
        self.crm.wait(self.gap)
        self.crm.write(record_id, changes, version)


def whole_record(crm, decide, think, gap):
    record, _ = crm.read(1)
    crm.wait(think + gap)
    crm.write(1, {**record, **decide(record)})
    return "written"


def changed_fields(crm, decide, think, gap):
    record, _ = crm.read(1)
    crm.wait(think + gap)
    crm.write(1, decide(record))
    return "written"


def look_again(crm, decide, think, gap):
    slow = Slow(crm, think, gap, check_version=False)
    return safe_write(slow, 1, slow.deciding(decide), can_merge=("notes",))[0]


def version_blind_retry(crm, decide, think, gap):
    record, version = crm.read(1)
    crm.wait(think + gap)
    changes = decide(record)
    try:
        crm.write(1, changes, version)
    except Stale:                               # fresh version, same old answer
        crm.write(1, changes, crm.read(1)[1])
    return "written"


def version_safe_write(crm, decide, think, gap):
    slow = Slow(crm, think, gap)
    return safe_write(slow, 1, slow.deciding(decide), can_merge=("notes",))[0]


WAYS = [("whole record", whole_record), ("changed fields only", changed_fields),
        ("read again, then write", look_again), ("version check, resend", version_blind_retry),
        ("version check, safe_write", version_safe_write)]


def compare(runs=10000, think=30.0, gap=0.3, seed=7):
    """In every run a person saves once, at a random moment between the agent's read and its write."""
    rng = random.Random(seed)
    times = [rng.uniform(0, think + gap) for _ in range(runs)]
    table = {}
    for case, decide, person, survived, sensible in CASES:
        for way, write in WAYS:
            lost = wrong = asked = 0
            for t in times:
                crm = FakeCRM(START, [(t, person)])
                asked += write(crm, decide, think, gap) == "person"
                crm.wait(1e9)
                lost += not survived(crm.fields)
                wrong += survived(crm.fields) and not sensible(crm.fields)
            table[case, way] = (lost, wrong, asked)
    return table


# ---------------------------------------------------------------- command line

def number(low, high):
    def parse(text):
        value = float(text)
        if not low <= value <= high:            # also refuses nan
            raise argparse.ArgumentTypeError(f"must be between {low:g} and {high:g}")
        return value
    return parse


def main(argv=None):
    p = argparse.ArgumentParser(description="Can an agent overwrite what a colleague just typed?")
    sub = p.add_subparsers(dest="command")
    c = sub.add_parser("compare", help="five ways to write (the default)")
    c.add_argument("--runs", type=number(1, 100000), default=10000)
    r = sub.add_parser("rate", help="how often it happens")
    r.add_argument("--edits", type=number(0, 10000), default=2, help="people's edits per record per working day")
    r.add_argument("--hours", type=number(0.1, 24), default=8, help="hours in the working day")
    r.add_argument("--seconds", type=number(0, 86400), default=30, help="from the agent's read to its write")
    r.add_argument("--writes", type=number(1, 1e9), default=2000, help="agent writes per month")
    r.add_argument("--busy-share", type=number(0, 1), default=0, help="share of writes made while a colleague is on that record, 0 to 1")
    r.add_argument("--busy-edits", type=number(0, 10000), default=3, help="edits in such a stretch")
    r.add_argument("--busy-minutes", type=number(0.1, 1440), default=10, help="how long the stretch lasts")
    a = p.parse_args(argv)

    if a.command == "rate":
        x = rate(a.edits, a.hours, a.seconds, a.writes, a.busy_share, a.busy_edits, a.busy_minutes)
        print(f"Quiet record: {x['quiet']:.3%} of writes have a person's edit in the gap")
        if a.busy_share:
            print(f"Colleague on the record: {x['busy']:.1%}")
            print(f"Together: {x['mixed']:.3%}")
        print(f"Per month: {x['per_month']:.1f} of {a.writes:,.0f} writes")
        print(f"Chance of at least one in a month: {x['at_least_one']:.1%}")
        return 0

    runs = int(getattr(a, "runs", 10000))
    table = compare(runs)
    print(f"{runs:,} runs per line. A person saves once between the agent's read and its write.\n")
    for case, *_ in CASES:
        print(case)
        print(f"  {'':27}{'edit lost':>10}{'wrong mix':>11}{'to a person':>13}")
        for way, _ in WAYS:
            lost, wrong, asked = table[case, way]
            print(f"  {way:27}{lost:>10,}{wrong:>11,}{asked:>13,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
