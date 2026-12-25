#!/usr/bin/env python3
"""Tests agent_undo_journal.py against a small fake CRM, and next to a first version that
only saves a copy of each record and puts the copies back.

    python3 agent_undo_journal_test.py

Keep both files in one folder. Standard library only, no network. All records are made up.
The CRM and the journal are two separate SQLite files, because a real CRM can't share a
transaction with you. Two cases kill a real process halfway. Takes well under a minute.
"""
import json
import os
import random
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agent_undo_journal import Busy, Changed, Journal, Stopped  # noqa: E402

ROUNDS = 100


class FakeCRM:
    """Two tables, a bin, and a switch for every way a write can go wrong."""

    def __init__(self, path, conditional=True):
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA synchronous=OFF")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY, ref TEXT, binned INT DEFAULT 0,
                                                 name TEXT, email TEXT, phone TEXT, status TEXT);
            CREATE TABLE IF NOT EXISTS deals (id INTEGER PRIMARY KEY, ref TEXT, binned INT DEFAULT 0,
                                              title TEXT, contact_id INT);""")
        self.conditional, self.fault, self.late, self.meet = conditional, None, [], None

    def get(self, tbl, rec):
        row = self.db.execute(f"SELECT * FROM {tbl} WHERE id=? AND binned=0", (rec,)).fetchone()
        out = None if row is None else {k: row[k] for k in row.keys() if k not in ("id", "ref", "binned")}
        if self.meet:                      # both runs have read before either one writes
            self.meet()
        return out

    def _write(self, tbl, rec, fields, expect):
        fields = {k: v.lower() if k == "email" and v else v for k, v in fields.items()}   # tools tidy values
        test = dict(expect) if expect and self.conditional else {}
        sql = f"UPDATE {tbl} SET {', '.join(k + '=?' for k in fields)} WHERE id=? AND binned=0"
        sql += "".join(f" AND {k} IS ?" for k in test)
        return self.db.execute(sql, (*fields.values(), rec, *test.values())).rowcount

    def update(self, tbl, rec, fields, expect=None):
        fault, self.fault = self.fault, None
        if fault == "die before write":
            os.kill(os.getpid(), signal.SIGKILL)
        if fault == "timeout, lost":
            raise TimeoutError
        if fault == "timeout, late":
            self.late.append((tbl, rec, fields, expect))
            raise TimeoutError
        if fault == "person first":        # somebody edits between the agent's read and its write
            self.person(rec, **{k: "person" for k in fields})
        hit = self._write(tbl, rec, fields, expect)
        if fault == "die after write":
            os.kill(os.getpid(), signal.SIGKILL)
        if fault == "timeout, landed":
            raise TimeoutError
        meet, self.meet = self.meet, None
        out = self.get(tbl, rec) if hit else None
        self.meet = meet
        return out

    def deliver_late(self):
        while self.late:
            self._write(*self.late.pop(0))

    def create(self, tbl, fields, ref=None):
        fault, self.fault = self.fault, None
        cols = {**fields, "ref": ref}
        rec = self.db.execute(f"INSERT INTO {tbl} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                              tuple(cols.values())).lastrowid
        if fault == "timeout, landed":
            raise TimeoutError
        return rec, self.get(tbl, rec)

    def find(self, tbl, ref):
        row = self.db.execute(f"SELECT id FROM {tbl} WHERE ref=? AND binned=0", (ref,)).fetchone()
        return row and row["id"]

    def delete(self, tbl, rec):
        self.db.execute(f"UPDATE {tbl} SET binned=1 WHERE id=?", (rec,))

    def restore(self, tbl, rec):
        return bool(self.db.execute(f"UPDATE {tbl} SET binned=0 WHERE id=?", (rec,)).rowcount)

    def empty_bin(self):
        self.db.execute("DELETE FROM contacts WHERE binned=1")

    def links(self, tbl, rec):
        if tbl != "contacts":
            return []
        return [f"deal {r['id']}" for r in
                self.db.execute("SELECT id FROM deals WHERE contact_id=? AND binned=0", (rec,))]

    def person(self, rec, **fields):
        """A person edits a contact in the browser. The agent's code never sees it."""
        self._write("contacts", rec, fields, None)


class NumberIds:
    """The smallest tool: a dict whose keys are numbers. "1" finds nothing."""

    def __init__(self):
        self.rows = {1: {"status": "new"}, 2: {"status": "new"}}

    def get(self, tbl, rec):
        return dict(self.rows[rec]) if rec in self.rows else None

    def update(self, tbl, rec, fields, expect):
        self.rows[rec].update(fields)
        return self.get(tbl, rec)


class CopyBack:
    """The first version: save the whole record before a write, put the copies back, newest first."""

    def __init__(self, path, tool):
        self.tool, self.db = tool, sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.execute("CREATE TABLE IF NOT EXISTS copies (seq INTEGER PRIMARY KEY, run, op, tbl, rec, copy)")

    def _save(self, run, op, tbl, rec, copy):
        self.db.execute("INSERT INTO copies (run, op, tbl, rec, copy) VALUES (?,?,?,?,?)",
                        (run, op, tbl, rec, json.dumps(copy)))

    def update(self, run, tbl, rec, **fields):
        self._save(run, "update", tbl, rec, self.tool.get(tbl, rec))
        return self.tool.update(tbl, rec, fields)

    def create(self, run, tbl, **fields):
        rec, _ = self.tool.create(tbl, fields)
        self._save(run, "create", tbl, rec, None)
        return rec

    def delete(self, run, tbl, rec):
        self._save(run, "delete", tbl, rec, self.tool.get(tbl, rec))
        self.tool.delete(tbl, rec)

    def undo(self, *runs):
        marks = ",".join("?" * len(runs))
        for op, tbl, rec, copy in self.db.execute(
                f"SELECT op, tbl, rec, copy FROM copies WHERE run IN ({marks}) ORDER BY seq DESC", runs).fetchall():
            if op == "update":
                self.tool.update(tbl, rec, json.loads(copy))
            elif op == "create":
                self.tool.delete(tbl, rec)
            else:
                self.tool.restore(tbl, rec)
        return []


class World:
    def __init__(self, kind, folder, **crm):
        self.kind, self.folder = kind, folder
        self.crm = FakeCRM(os.path.join(folder, "crm.db"), **crm)
        self.j = kind(os.path.join(folder, "journal.db"), self.crm)
        self.ann, _ = self.crm.create("contacts", {"name": "Ann", "email": "old@example.com", "status": "new"})

    def ann_now(self, field="status"):
        now = self.crm.get("contacts", self.ann)
        return now and now[field]

    def flaky(self, fault, call, *args, **kw):
        self.crm.fault = fault
        try:
            call(*args, **kw)
        except TimeoutError:
            pass

    def set(self, value, run="r1"):
        self.j.update(run, "contacts", self.ann, status=value)

    def killed(self, fault):
        """The same write in another process, which is killed at a chosen moment."""
        done = subprocess.run([sys.executable, os.path.abspath(__file__), "--die", self.kind.__name__,
                               self.folder, str(self.ann), fault])
        assert done.returncode == -signal.SIGKILL


# ---- the cases. Each returns (what we want, what we got) ----

def plain(w):
    w.set("won")
    w.j.undo("r1")
    return "new", w.ann_now()


def twice(w):
    w.set("won"), w.set("lost")
    w.j.undo("r1")
    return "new", w.ann_now()


def tidied(w):
    w.j.update("r1", "contacts", w.ann, email="New@Example.com")
    w.j.undo("r1")
    return "old@example.com", w.ann_now("email")


def person_same_field(w):
    w.set("won")
    w.crm.person(w.ann, status="paused")
    w.j.undo("r1")
    return "paused", w.ann_now()


def person_other_field(w):
    w.set("won")
    w.crm.person(w.ann, phone="555-0101")
    w.j.undo("r1")
    return ("new", "555-0101"), (w.ann_now(), w.ann_now("phone"))


def person_in_between(w):
    w.set("won")
    w.crm.person(w.ann, status="paused")
    w.set("lost")
    w.j.undo("r1")
    return "paused", w.ann_now()


def person_picks_older_agent_value(w):
    w.set("won"), w.set("lost")
    w.crm.person(w.ann, status="won")
    w.j.undo("r1")
    return "won", w.ann_now()


def person_during_write(w):
    w.crm.fault = "person first"
    try:
        w.set("won")
    except Changed:
        pass
    w.j.undo("r1")
    return "person", w.ann_now()


def timeout_landed(w):
    w.flaky("timeout, landed", w.set, "won")
    w.j.undo("r1")
    return "new", w.ann_now()


def timeout_lost_then_person(w):
    w.flaky("timeout, lost", w.set, "won")
    w.crm.person(w.ann, status="paused")
    w.j.undo("r1")
    return "paused", w.ann_now()


def timeout_lost_then_again(w):
    w.set("won")
    w.flaky("timeout, lost", w.set, "paused")
    if w.kind is Journal:
        w.j.settle("r1")                   # without this the next write raises Busy
    w.set("lost")
    w.j.undo("r1")
    return "new", w.ann_now()


def timeout_create(w):
    w.flaky("timeout, landed", w.j.create, "r1", "contacts", name="Bo")
    w.j.undo("r1")
    return 0, w.crm.db.execute("SELECT count(*) FROM contacts WHERE name='Bo' AND binned=0").fetchone()[0]


def late(w):
    w.set("won")
    w.flaky("timeout, late", w.set, "lost")
    w.j.undo("r1")
    w.crm.deliver_late()                   # the slow request arrives after the undo
    w.first = w.ann_now()
    w.j.undo("r1")
    return "new", w.ann_now()


def created_unused(w):
    bo = w.j.create("r1", "contacts", name="Bo")
    w.j.update("r1", "contacts", bo, status="won")
    w.j.undo("r1")
    return None, w.crm.get("contacts", bo)


def created_linked(w):
    bo = w.j.create("r1", "contacts", name="Bo")
    w.crm.create("deals", {"title": "a person's deal", "contact_id": bo})
    w.j.undo("r1")
    return True, w.crm.get("contacts", bo) is not None


def created_linked_by_agent(w):
    bo = w.j.create("r1", "contacts", name="Bo")
    deal = w.j.create("r1", "deals", title="agent's deal", contact_id=bo)
    w.j.undo("r1")
    return (None, None), (w.crm.get("contacts", bo), w.crm.get("deals", deal))


def created_edited(w):
    bo = w.j.create("r1", "contacts", name="Bo")
    w.crm.person(bo, phone="555-0102")
    w.j.undo("r1")
    return True, w.crm.get("contacts", bo) is not None


def crash_before(w):
    w.killed("die before write")
    w.crm.person(w.ann, status="paused")
    w.j.undo("r1")
    return "paused", w.ann_now()


def crash_after(w):
    w.killed("die after write")
    w.j.undo("r1")
    return "new", w.ann_now()


def crash_in_undo(w):
    w.set("won"), w.set("lost")
    w.killed("undo")
    halfway = w.ann_now()
    w.j.undo("r1")
    return ("won", "new"), (halfway, w.ann_now())


def deleted(w):
    w.j.delete("r1", "contacts", w.ann)
    w.j.undo("r1")
    return "new", w.ann_now()


def deleted_bin_empty(w):
    w.j.delete("r1", "contacts", w.ann)
    w.crm.empty_bin()
    w.said = w.j.undo("r1")
    return None, w.ann_now()


def second_run_after(w):
    w.set("won", "r1"), w.set("lost", "r2")
    w.j.undo("r1")
    return "lost", w.ann_now()


def at_once(w, *undo):
    """Two runs write the same field at the same moment."""
    gate = threading.Barrier(2)

    def one(run, value):
        crm = FakeCRM(os.path.join(w.folder, "crm.db"), w.crm.conditional)
        j = w.kind(os.path.join(w.folder, "journal.db"), crm)

        def meet():
            try:
                gate.wait(0.03)
            except threading.BrokenBarrierError:
                pass
        crm.meet = meet
        try:
            j.update(run, "contacts", w.ann, status=value)
        except (Changed, Busy):
            pass
    pair = [threading.Thread(target=one, args=a) for a in (("r1", "won"), ("r2", "lost"))]
    [t.start() for t in pair], [t.join() for t in pair]
    w.j.undo(*undo)
    return w.ann_now()


def two_at_once_undo_both(w):
    return "new", at_once(w, "r1", "r2")


def two_at_once_undo_one(w):
    return "lost", at_once(w, "r1")        # whoever came first, the other run's value has to stay


CASES = [
    ("One field overwritten", plain, 1),
    ("The agent wrote the field twice", twice, 1),
    ("The CRM tidied the value while saving", tidied, 1),
    ("A person edited the same field afterwards", person_same_field, 1),
    ("A person edited another field afterwards", person_other_field, 1),
    ("Agent, then a person, then the agent again", person_in_between, 1),
    ("A person went back to the agent's first value", person_picks_older_agent_value, 1),
    ("A person edited during the agent's write", person_during_write, 1),
    ("Update timed out, but landed", timeout_landed, 1),
    ("Update timed out and was lost, then a person edited", timeout_lost_then_person, 1),
    ("Update timed out and was lost, the agent tried another", timeout_lost_then_again, 1),
    ("Update landed after the undo, then undo again", late, 1),
    ("Create timed out, but landed", timeout_create, 1),
    ("Created record, unused", created_unused, 1),
    ("Created record, linked by the same run", created_linked_by_agent, 1),
    ("Created record, a person linked a deal to it", created_linked, 1),
    ("Created record, a person filled in the phone", created_edited, 1),
    ("Killed between journal and write, then a person edited", crash_before, 1),
    ("Killed right after the write", crash_after, 1),
    ("Undo killed halfway, then run again", crash_in_undo, 1),
    ("Deleted, still in the bin", deleted, 1),
    ("Deleted, bin already empty (gone either way)", deleted_bin_empty, 1),
    ("A second run wrote after the first, undo the first", second_run_after, 1),
    ("Two runs at once, undo both", two_at_once_undo_both, ROUNDS),
    ("Two runs at once, undo one", two_at_once_undo_one, ROUNDS),
]
# without conditional writes nothing can close this gap, so it's not counted as a failure
KNOWN_GAP = person_during_write


def random_histories(count=300):
    """An agent and a person take random turns on two fields, and some writes time out.
    After the undo, each field must hold the last value the agent didn't write."""
    wrong = 0
    for seed in range(count):
        dice = random.Random(seed)
        with tempfile.TemporaryDirectory() as folder:
            w = World(Journal, folder, conditional=dice.random() < .5)
            want = {"status": "new", "phone": None}
            for step in range(dice.randint(1, 8)):
                field, value = dice.choice(list(want)), f"v{dice.randint(0, 3)}-{step}"
                if dice.random() < .4:
                    w.crm.person(w.ann, **{field: value})
                    want[field] = value
                else:
                    fault = dice.choice([None, None, "timeout, landed", "timeout, lost"])
                    w.flaky(fault, w.j.update, "r1", "contacts", w.ann, **{field: value})
                    w.crm.fault = None
                    w.j.settle("r1")
            for _ in range(dice.randint(1, 2)):
                w.j.undo("r1")
            wrong += {f: w.ann_now(f) for f in want} != want
    return count, wrong


def try_case(kind, case, **crm):
    with tempfile.TemporaryDirectory() as folder:
        w = World(kind, folder, **crm)
        want, got = case(w)
        return want == got, want, got


def die(kind, folder, ann, fault):
    crm = FakeCRM(os.path.join(folder, "crm.db"))
    j = {"Journal": Journal, "CopyBack": CopyBack}[kind](os.path.join(folder, "journal.db"), crm)
    if fault == "undo":
        crm.fault = "die after write"
        j.undo("r1")
    crm.fault = fault
    j.update("r1", "contacts", int(ann), status="won")


def main():
    bad = 0
    for title, crm in (("CRM with conditional writes", {}), ("CRM without them", {"conditional": False})):
        print(f"\n{title:<56} {'copy back':>10} {'journal':>10}")
        for name, case, rounds in CASES:
            cells = []
            for kind in (CopyBack, Journal):
                ok = sum(try_case(kind, case, **crm)[0] for _ in range(rounds))
                cells.append(f"{ok}/{rounds}" if rounds > 1 else "right" if ok else "WRONG")
                gap = case is KNOWN_GAP and not crm.get("conditional", True)
                bad += kind is Journal and ok < rounds and not gap
            print(f"{name:<56} {cells[0]:>10} {cells[1]:>10}")

    with tempfile.TemporaryDirectory() as folder:
        w = World(Journal, folder)
        w.j.wait = 0.05
        w.flaky("timeout, landed", w.set, "won")
        for want, run in ((Busy, "r2"), (Stopped, "r1")):
            if want is Stopped:
                w.j.undo("r1")
            try:
                w.set("lost", run)
                bad += 1
            except want as e:
                print(f"\n{want.__name__}: run {run} was not allowed to write", end="")
        print()
    tool = NumberIds()
    j = Journal(":memory:", tool, wait=0.05)
    try:
        j.update("r1", "contacts", 1, status={"JSON can't hold a set"})
        bad += 1
    except TypeError:
        print("TypeError: a value JSON can't hold was not sent")
    j.update("r1", "contacts", 1, status="won")            # the journal still works after that
    j.undo("r1")
    bad += tool.rows[1]["status"] != "new"
    with tempfile.TemporaryDirectory() as folder:          # created, its delete got lost, undone twice
        w = World(Journal, folder)
        bo, real = w.j.create("r1", "contacts", name="Bo"), w.crm.delete

        def lost(tbl, rec):
            raise TimeoutError
        w.crm.delete = lost
        w.flaky(None, w.j.delete, "r1", "contacts", bo)
        w.crm.delete = real
        w.j.undo("r1"), w.j.undo("r1")
        bad += w.crm.get("contacts", bo) is not None
    count, wrong = random_histories()
    bad += wrong
    print(f"\nRandom histories: {count}, wrong after the undo: {wrong}")
    print("Journal: " + (f"{bad} FAILED" if bad else "all as expected (one known gap without conditional writes)"))
    return bad


if __name__ == "__main__":
    if sys.argv[1:2] == ["--die"]:
        die(*sys.argv[2:])
    else:
        sys.exit(1 if main() else 0)
