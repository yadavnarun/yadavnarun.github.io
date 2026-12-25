#!/usr/bin/env python3
"""approval_deadline.py: an approval that runs out. No answer means no action.

    desk = Desk("approvals.db", tell=send_to_slack)
    id = desk.ask("refund_order", {"order": "A-100", "amount": 40}, facts=read_facts(), ttl=4 * 3600)
    desk.decide(id, True, by="sam")             # from your button. "approved", "expired" or who was first
    desk.run(id, read_facts, refund_order)      # from your worker. Runs at most once, or not at all
    desk.sweep()                                # from cron, every minute: closes old requests, tells somebody

What it promises:
  * An answer counts only before the deadline. At the deadline it's already too late.
  * The first answer wins. The second one gets told what the first one was.
  * Facts are read again right before the action. Something changed: no action.
  * The action gets the arguments the person saw, nothing newer.
  * Expired, changed and unclear requests are reported through tell() until tell() works once.
What it can't promise: if the action fails or the process dies halfway, it may have happened. The
request ends as "unclear" and is never tried again by itself. Send request["id"] as idempotency key.

One SQLite file, so one machine. It trusts time.time() and the name you pass as `by`: check who
clicked before you call decide(). Python 3.9+, standard library only. MIT licence.
"""
import contextlib
import json
import sqlite3
import time
import uuid

REPORT = ("expired", "changed", "unclear")       # these need a person
TABLE = """CREATE TABLE IF NOT EXISTS request(
  id TEXT PRIMARY KEY, action TEXT, args TEXT, facts TEXT, asked REAL, deadline REAL,
  state TEXT, decided_by TEXT, start_by REAL, note TEXT DEFAULT '', told INTEGER DEFAULT 0)"""


def pack(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


class Desk:
    def __init__(self, path, tell, clock=time.time, start_within=300):
        """tell(request) gets a dict. start_within: seconds a yes stays good, and how long a run may take."""
        self.path, self.tell, self.clock, self.start_within = path, tell, clock, start_within
        with self._tx() as db:
            db.execute(TABLE)

    @contextlib.contextmanager
    def _tx(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")        # one writer at a time. Read the clock after this line
            yield db
            db.execute("COMMIT")
        finally:
            db.close()                           # no COMMIT yet: rolled back

    def _load(self, db, id):
        row = db.execute("SELECT * FROM request WHERE id=?", (id,)).fetchone()
        if row is None:
            raise KeyError(id)
        now = self.clock()
        if row["state"] == "waiting" and now >= row["deadline"]:
            return self._set(db, id, "expired", "nobody answered in time"), now
        if row["state"] == "approved" and now >= row["start_by"]:
            return self._set(db, id, "expired", "approved, but not started in time"), now
        return dict(row), now

    @staticmethod
    def _set(db, id, state, note=""):
        db.execute("UPDATE request SET state=?, note=?, told=0 WHERE id=?", (state, note, id))
        return dict(db.execute("SELECT * FROM request WHERE id=?", (id,)).fetchone())

    def ask(self, action, args, facts, ttl):
        if not 0 < ttl < float("inf"):
            raise ValueError("ttl must be a positive number of seconds")
        if not isinstance(args, dict) or not isinstance(facts, dict) or not facts:
            raise ValueError("args and facts must be dicts, with at least one fact that must still hold when it runs")
        id = uuid.uuid4().hex
        with self._tx() as db:
            now = self.clock()
            db.execute("INSERT INTO request(id, action, args, facts, asked, deadline, state) VALUES(?,?,?,?,?,?,'waiting')",
                       (id, action, pack(args), pack(facts), now, now + ttl))
        return id

    def get(self, id):
        with self._tx() as db:
            return self._load(db, id)[0]

    def decide(self, id, approve, by):
        """Returns the state after the click. Compare decided_by in get(id) to see whose click counted."""
        if approve is not True and approve is not False:
            raise TypeError("approve must be True or False")
        with self._tx() as db:
            row, now = self._load(db, id)
            if row["state"] == "waiting":
                row["state"] = "approved" if approve else "rejected"
                db.execute("UPDATE request SET state=?, decided_by=?, start_by=? WHERE id=?",
                           (row["state"], by, now + self.start_within, id))
        return row["state"]

    def claim(self, id, read_facts):
        """"go" for exactly one caller, who then does the action and calls finish(). Else the reason why not."""
        with self._tx() as db:
            row, now = self._load(db, id)
            if row["state"] != "approved":
                return row["state"]
            db.execute("UPDATE request SET state='running', start_by=? WHERE id=?", (now + self.start_within, id))
        old, problem = json.loads(row["facts"]), ""
        try:
            new = json.loads(pack(read_facts()))
            if pack(new) != row["facts"]:
                keys = [k for k in sorted({*old, *new}) if k not in old or k not in new or pack(old[k]) != pack(new[k])]
                problem = "; ".join(f"{k}: {old.get(k, 'missing')!r} -> {new.get(k, 'missing')!r}" for k in keys)
        except Exception as e:
            problem = f"couldn't read the facts again: {type(e).__name__}: {e}"
        with self._tx() as db:
            row, now = self._load(db, id)
            if not problem and row["state"] == "running" and now < row["start_by"]:
                return "go"
            self._set(db, id, "changed", problem or "reading the facts took too long")
        return "changed"

    def finish(self, id, ok, note=""):
        with self._tx() as db:
            if self._load(db, id)[0]["state"] not in ("running", "unclear"):
                raise RuntimeError("finish() without a claim() that said go")
            self._set(db, id, "done" if ok else "unclear", note)

    def run(self, id, read_facts, do):
        """claim, do(**args), finish. Returns (state, what do() returned)."""
        state = self.claim(id, read_facts)
        if state != "go":
            return state, None
        try:
            result = do(**json.loads(self.get(id)["args"]))
        except BaseException as e:
            self.finish(id, False, f"{type(e).__name__}: {e}")
            raise
        self.finish(id, True)
        return "done", result

    def sweep(self):
        """Close what ran out, then report. Two sweeps at once can report the same request twice."""
        with self._tx() as db:
            now = self.clock()
            for row in db.execute("SELECT id FROM request WHERE (state='waiting' AND deadline<=?)"
                                  " OR (state='approved' AND start_by<=?)", (now, now)).fetchall():
                self._load(db, row["id"])
            db.execute("UPDATE request SET state='unclear', note='started, never finished'"
                       " WHERE state='running' AND start_by<=?", (now,))
            rows = [dict(r) for r in db.execute(
                "SELECT * FROM request WHERE told=0 AND state IN (?,?,?) ORDER BY asked", REPORT)]
        failed = None
        for row in rows:
            try:
                self.tell({**row, "args": json.loads(row["args"]), "facts": json.loads(row["facts"])})
            except Exception as e:
                failed = e                       # the others still get reported, this one next time
                continue
            with self._tx() as db:
                db.execute("UPDATE request SET told=1 WHERE id=? AND state=?", (row["id"], row["state"]))
        if failed:
            raise failed
        return len(rows)
