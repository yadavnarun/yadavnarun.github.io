#!/usr/bin/env python3
"""Two calls, one number: how many contacts do you end up with?

    python3 crm-race-test.py

A pretend CRM in memory, whose search can lag behind its creates. Nothing leaves your computer.
Each pair of calls runs in two threads. All names are made up and the numbers are in Ofcom's
drama range. handle_call() is the version to copy, together with OwnList. phone must already be
in one format (+447700900123), or None if the caller ID was withheld. OwnList is a SQLite file, so
it only works for calls on one machine. On several servers, use a database they all share.
Python 3.9 or newer, standard library only.
"""
import os
import sqlite3
import tempfile
import threading
import time
from collections import Counter

ROUNDS = 100
API = 0.003          # seconds per pretend CRM request


class PretendCRM:
    def __init__(self, lag=0.0, phone_is_unique=False):
        self.rows, self.lag, self.unique, self.lock = [], lag, phone_is_unique, threading.Lock()

    def search(self, phone):
        time.sleep(API)
        now = time.monotonic()
        with self.lock:
            return [r for r in self.rows if r["phone"] == phone and now - r["at"] >= self.lag]

    def create(self, phone, name):
        time.sleep(API)
        with self.lock:
            if self.unique:
                for r in self.rows:
                    if r["phone"] == phone:
                        return r["id"]                 # refused: "already exists, here's the id"
            self.rows.append({"id": len(self.rows) + 1, "phone": phone, "name": name, "at": time.monotonic()})
            return len(self.rows)


class OwnList:
    """A small table of your own: who has called from which number, plus one lock per number."""
    def __init__(self, path):
        self.path = path
        with self.open() as db:
            db.execute("CREATE TABLE IF NOT EXISTS locks (phone TEXT PRIMARY KEY, until REAL)")
            db.execute("CREATE TABLE IF NOT EXISTS known (phone TEXT, name TEXT, contact_id INTEGER)")
        db.close()

    def open(self):
        return sqlite3.connect(self.path, timeout=10, isolation_level=None)

    def acquire(self, phone, hold=30.0, give_up=10.0):
        db, end = self.open(), time.monotonic() + give_up
        try:
            while time.monotonic() < end:
                db.execute("DELETE FROM locks WHERE phone = ? AND until < ?", (phone, time.time()))
                try:
                    db.execute("INSERT INTO locks VALUES (?, ?)", (phone, time.time() + hold))
                    return
                except sqlite3.IntegrityError:         # the other call has it
                    time.sleep(0.002)
            raise TimeoutError(f"no turn for {phone}")
        finally:
            db.close()

    def run(self, sql, *values):
        db = self.open()
        try:
            return db.execute(sql, values).fetchall()
        finally:
            db.close()


def search_then_create(crm, own, phone, name):
    if not crm.search(phone):
        crm.create(phone, name)


def with_lock(crm, own, phone, name):
    own.acquire(phone)
    try:
        search_then_create(crm, own, phone, name)
    finally:
        own.run("DELETE FROM locks WHERE phone = ?", phone)


def handle_call(crm, own, phone, name):
    """Lock the number, read your own list and the CRM, compare names, then create."""
    if not phone:                                      # withheld caller ID: nothing to match on
        return None, "ask for a number"
    if not name:
        return None, "ask for a name"
    own.acquire(phone)
    try:
        known = own.run("SELECT contact_id, name FROM known WHERE phone = ?", phone)
        known += [(r["id"], r["name"]) for r in crm.search(phone)]
        for contact_id, known_name in known:
            if (known_name or "").casefold() == name.casefold():
                return contact_id, "same person"
        contact_id = crm.create(phone, name)
        own.run("INSERT INTO known VALUES (?, ?, ?)", phone, name, contact_id)
        return contact_id, "check by hand" if known else "new"
    finally:
        own.run("DELETE FROM locks WHERE phone = ?", phone)


STRATEGIES = (
    ("Search, then create", search_then_create, False),
    ("Same, with a lock per number", with_lock, False),
    ("CRM refuses a second contact with that number", search_then_create, True),
    ("Lock, own list, compare names", handle_call, False),
)
CASES = (   # title, second caller's name, both at once, search lag, contacts there should be
    ("same person, same moment", "Priya Shah", True, 0.0, 1),
    ("same person, right after", "Priya Shah", False, 0.05, 1),
    ("two people, one phone", "Daniel Shah", True, 0.0, 2),
    ("same person, name misheard", "Pria Shah", True, 0.0, 1),
)


def one_round(strategy, unique, second, together, lag, folder, n):
    crm, own = PretendCRM(lag, unique), OwnList(os.path.join(folder, f"{n}.db"))
    phone, gate, errors = f"+447700900{n % 1000:03d}", threading.Barrier(2), []

    def call(name):
        try:
            if together:
                gate.wait(timeout=5)
            strategy(crm, own, phone, name)
        except Exception as e:                          # a crash must not look like a good result
            errors.append(e)

    threads = [threading.Thread(target=call, args=(x,)) for x in ("Priya Shah", second)]
    for t in threads:
        t.start()
        if not together:
            t.join()
    for t in threads:
        t.join()
    os.remove(own.path)
    if errors:
        raise errors[0]
    return len(crm.rows)


def main():
    with tempfile.TemporaryDirectory() as folder:
        for title, second, together, lag, want in CASES:
            print(f"\n{title} (should end with {want})")
            for label, strategy, unique in STRATEGIES:
                seen = Counter(one_round(strategy, unique, second, together, lag, folder, n) for n in range(ROUNDS))
                print(f"  {label:<48}right in {seen[want]:>3} of {ROUNDS}   contacts: {dict(sorted(seen.items()))}")


if __name__ == "__main__":
    main()
