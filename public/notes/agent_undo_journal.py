#!/usr/bin/env python3
"""An undo journal for an AI agent that writes to other people's tools.

Before each write it saves the old value, the new value, the record ID and the run ID
in a small SQLite file. undo("run_7") walks that list backwards. It only touches a field
that still holds what the agent put there. Everything else is left alone and reported.

    j = Journal("journal.db", YourTool())
    j.update("run_7", "contacts", 12, email="new@example.com")
    for line in j.undo("run_7"):
        print(line)

YourTool is a small class around your CRM, calendar or shop:

    get(table, id)                     the record as a dict, or None. Leave out fields the tool
                                       changes on its own, like updated_at
    update(table, id, fields, expect)  write, return the stored record. Return None and write
                                       nothing if a field in `expect` has another value now. If
                                       the tool can't check that itself, read and compare first
    create(table, fields, ref)         create, save `ref` in a field you can search,
                                       return (id, stored record)
    find(table, ref)                   the ID of the record with that ref, or None
    delete(table, id)                  delete, into the bin if there is one
    restore(table, id)                 True if it came back from the bin
    links(table, id)                   what points at this record, as a list of strings

Any of them may raise. If a write raises, nobody knows if it landed, and the journal
treats it that way. Values have to fit in JSON, so turn dates into strings.
Python 3.9+, standard library only. The journal holds customer data, so protect it like
the CRM and delete it on a schedule.
"""
import json
import sqlite3
import time
import uuid

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  seq INTEGER PRIMARY KEY, at REAL, run TEXT, op TEXT, tbl TEXT, rec, field TEXT,
  old TEXT, new TEXT, state TEXT);
CREATE TABLE IF NOT EXISTS claims (tbl TEXT, rec TEXT, run TEXT, PRIMARY KEY (tbl, rec));
CREATE TABLE IF NOT EXISTS stopped (run TEXT PRIMARY KEY);
"""
# sent = about to write, or no answer yet      done    = the tool confirmed it
# absent = not there when we looked            unclear = neither the old nor the new value
# refused = the tool said no, nothing written  undoing = about to put it back
# undone  = put back                           kept    = left alone


class Busy(Exception):
    """Another run is writing this record, or a write to it was never settled."""


class Changed(Exception):
    """Somebody changed the record between our read and our write. Read again, then decide."""


class Stopped(Exception):
    """This run was undone, so it may not write any more."""


def same(a, b):
    """Two whole records are equal. Empty fields don't count."""
    return {k: v for k, v in a.items() if v is not None} == {k: v for k, v in b.items() if v is not None}


class Journal:
    def __init__(self, path, tool, wait=10):
        self.tool, self.wait = tool, wait
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    # ---- writing ----

    def _claim(self, run, tbl, rec):
        """One writer per record, so the old value we save is really the one we overwrite."""
        end = time.monotonic() + self.wait
        while True:
            if self.db.execute("INSERT OR IGNORE INTO claims SELECT ?,?,? WHERE NOT EXISTS "
                               "(SELECT 1 FROM stopped WHERE run=?)", (tbl, str(rec), run, run)).rowcount:
                return
            if self.db.execute("SELECT 1 FROM stopped WHERE run=?", (run,)).fetchone():
                raise Stopped(run)
            if time.monotonic() > end:
                raise Busy(f"{tbl} {rec}")
            time.sleep(0.005)

    def _read(self, tbl, rec):
        try:
            return self.tool.get(tbl, rec)
        except BaseException:
            self._release(tbl, rec)                        # nothing was sent, so nothing to settle
            raise

    def _release(self, tbl, rec):
        self.db.execute("DELETE FROM claims WHERE tbl=? AND rec=?", (tbl, str(rec)))

    def _note(self, run, op, tbl, rec, changes):
        """changes: [(field, old, new)]. On disk before anything is sent."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            seqs = [self.db.execute(
                "INSERT INTO entries (at, run, op, tbl, rec, field, old, new, state) VALUES (?,?,?,?,?,?,?,?,'sent')",
                (time.time(), run, op, tbl, rec, f, json.dumps(old), json.dumps(new))).lastrowid
                for f, old, new in changes]
        except BaseException:                              # say, a value JSON can't hold. Nothing was sent
            self.db.execute("ROLLBACK")
            self._release(tbl, changes[0][0] if rec is None else rec)
            raise
        self.db.execute("COMMIT")
        return seqs

    def _set(self, seq, state, **cols):
        cols["state"] = state
        self.db.execute(f"UPDATE entries SET {', '.join(c + '=?' for c in cols)} WHERE seq=?", (*cols.values(), seq))

    def update(self, run, tbl, rec, **fields):
        self._claim(run, tbl, rec)
        now = self._read(tbl, rec)
        todo = {f: v for f, v in fields.items() if now is not None and now.get(f) != v}
        if not todo:
            self._release(tbl, rec)
            if now is None:
                raise KeyError(f"{tbl} {rec}")
            return now
        old = {f: now.get(f) for f in todo}
        seqs = self._note(run, "update", tbl, rec, [(f, old[f], todo[f]) for f in todo])
        stored = self.tool.update(tbl, rec, todo, old)     # if this raises, the claim stays
        for seq, f in zip(seqs, todo):
            if stored is None:
                self._set(seq, "refused")
            else:                                          # keep what the tool made of it
                self._set(seq, "done", new=json.dumps(stored.get(f)))
        self._release(tbl, rec)
        if stored is None:
            raise Changed(f"{tbl} {rec}")
        return stored

    def create(self, run, tbl, **fields):
        ref = uuid.uuid4().hex                             # finds the record if the answer gets lost
        self._claim(run, tbl, ref)
        seq, = self._note(run, "create", tbl, None, [(ref, None, fields)])
        rec, stored = self.tool.create(tbl, fields, ref)
        self._set(seq, "done", rec=rec, new=json.dumps(stored))
        self._release(tbl, ref)
        return rec

    def delete(self, run, tbl, rec):
        self._claim(run, tbl, rec)
        now = self._read(tbl, rec)
        if now is not None:
            seq, = self._note(run, "delete", tbl, rec, [(None, now, None)])
            self.tool.delete(tbl, rec)
            self._set(seq, "done")
        self._release(tbl, rec)

    # ---- after a timeout or a crash ----

    def settle(self, run):
        """Look up every write that has no answer. Only call it when the run isn't running."""
        for e in self.db.execute("SELECT * FROM entries WHERE run=? AND (state='sent' OR "
                                 "(state='absent' AND op='create'))", (run,)).fetchall():
            old, new, rec = json.loads(e["old"]), json.loads(e["new"]), e["rec"]
            if e["op"] == "create":
                rec = self.tool.find(e["tbl"], e["field"])
                self._set(e["seq"], "done" if rec is not None else "absent", rec=rec)
                continue
            now = self.tool.get(e["tbl"], rec)
            if e["op"] == "delete":
                state = "done" if now is None else "absent"
            else:
                value = None if now is None else now.get(e["field"])
                state = "done" if value == new else "absent" if value == old else "unclear"
            self._set(e["seq"], state)
        self.db.execute("DELETE FROM claims WHERE run=?", (run,))

    # ---- undo ----

    def undo(self, *runs):
        """Walk back everything these runs did, newest first. Safe to run again."""
        for run in runs:
            self.db.execute("INSERT OR IGNORE INTO stopped VALUES (?)", (run,))
            self.settle(run)
        marks = ",".join("?" * len(runs))
        report, blocked, moved = [], set(), set()
        for e in self.db.execute(f"SELECT * FROM entries WHERE run IN ({marks}) ORDER BY seq DESC", runs).fetchall():
            key = (e["tbl"], str(e["rec"]), e["field"])
            # an entry from an earlier undo only counts if a late write just moved this field
            if e["state"] == "refused" or (e["state"] == "undone" and key not in moved):
                continue
            if e["state"] == "absent" and not self._landed_late(e):
                report.append(f"absent {e['op']} {e['tbl']} {e['rec']}: not there now. If it was only slow, undo again")
                continue
            state, why = getattr(self, "_undo_" + e["op"])(e, key in blocked)
            if state == "kept":
                blocked.add(key)                           # and leave older writes to it alone too
            else:
                moved.add(key)
            self._set(e["seq"], state)
            field = f" {e['field']}" if e["op"] == "update" else ""
            report.append(f"{state:6} {e['op']} {e['tbl']} {e['rec']}{field}: {why}")
        return report

    def _landed_late(self, e):
        now = self.tool.get(e["tbl"], e["rec"]) if e["op"] != "create" else None
        if e["op"] == "update":
            return now is not None and now.get(e["field"]) == json.loads(e["new"])
        ours = self.db.execute("SELECT 1 FROM entries WHERE tbl=? AND CAST(rec AS TEXT)=? AND op='create' "
                               "AND state='undone'", (e["tbl"], str(e["rec"]))).fetchone()
        return e["op"] == "delete" and now is None and not ours     # or our own undo deleted it

    def _undo_update(self, e, blocked):
        old, new = json.loads(e["old"]), json.loads(e["new"])
        now = self.tool.get(e["tbl"], e["rec"])
        if now is None:
            return "kept", "the record is gone"
        value = now.get(e["field"])
        if e["state"] == "undoing" and value == old:
            return "undone", "was already back"            # an earlier undo died right here
        if blocked or value != new:
            return "kept", f"now {value!r}, the agent wrote {new!r} over {old!r}"
        self._set(e["seq"], "undoing")
        if self.tool.update(e["tbl"], e["rec"], {e["field"]: old}, {e["field"]: new}) is None:
            return "kept", "changed while we were undoing"
        return "undone", f"back to {old!r}"

    def _undo_create(self, e, blocked):
        now = self.tool.get(e["tbl"], e["rec"])
        if now is None:
            return "undone", "already gone"
        links = self.tool.links(e["tbl"], e["rec"])
        if links:
            return "kept", "in use by " + ", ".join(links)
        if not same(now, json.loads(e["new"])):
            return "kept", "somebody changed it since"
        self._set(e["seq"], "undoing")
        self.tool.delete(e["tbl"], e["rec"])
        return "undone", "deleted again"

    def _undo_delete(self, e, blocked):
        if self.tool.get(e["tbl"], e["rec"]) is not None:
            return ("undone", "was already back") if e["state"] == "undoing" else ("kept", "somebody restored it")
        self._set(e["seq"], "undoing")
        if self.tool.restore(e["tbl"], e["rec"]):
            return "undone", "restored from the bin"
        return "kept", "not in the bin, the old copy is in the journal"
