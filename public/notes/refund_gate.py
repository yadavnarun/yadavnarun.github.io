"""A refund gate: caps per refund, per order and per 24 hours that hold under parallel requests.

    gate = RefundGate("refunds.db", provider, caps={"USD": {"each": 5000, "day": 20000}})
    gate.add_order("A-1001", "USD", 12000)              # from your shop, never from the model
    gate.request("ticket-81:A-1001", "A-1001", 3000)    # "accepted", "failed", "open" or "no: <reason>"
    gate.recover()                                      # at startup and every minute; returns keys for a person

Amounts are whole numbers in the currency's smallest unit. The agent gets a tool that calls request().
It must not hold the payment key, or it can walk around this file.

`provider` is your adapter, with two methods:
    refund(key, order_id, amount, currency)   Send `key` as the idempotency key. Return "accepted" (also for
                                              pending), or "failed" ONLY for a documented refusal.
                                              Raise for everything else, timeouts included.
    find(key)                                 "accepted", "failed", None if the provider has no such refund,
                                              or "waiting" (held for approval there): it stays open, nothing is sent.

One machine, one SQLite file. Standard library only, Python 3.9+. Test: python3 refund_gate_test.py
"""
import contextlib
import sqlite3
import time
from datetime import datetime, time as midnight
from zoneinfo import ZoneInfo

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (order_id TEXT PRIMARY KEY, currency TEXT NOT NULL, paid INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS refunds (key TEXT PRIMARY KEY NOT NULL, order_id TEXT NOT NULL, currency TEXT NOT NULL,
  amount INTEGER NOT NULL, state TEXT NOT NULL, created REAL NOT NULL, at REAL NOT NULL);
"""
# An open refund always counts, however old: the money may be gone.
COUNTED = "(state = 'open' OR (state = 'accepted' AND at >= ?))"


class RefundGate:
    def __init__(self, path, provider, caps, max_count=None, tz=None, resend_for=20 * 3600, clock=time.time):
        """tz=None counts the last 24 hours. tz="Asia/Kolkata" counts from local midnight.
        resend_for: seconds a key may be sent again. Keep it below your provider's key lifetime."""
        self.path, self.provider, self.caps, self.max_count = path, provider, caps, max_count
        self.tz, self.resend_for, self.clock = tz and ZoneInfo(tz), resend_for, clock
        with contextlib.closing(sqlite3.connect(path, timeout=30)) as db:
            with contextlib.suppress(sqlite3.OperationalError):  # another process is switching it right now
                db.execute("PRAGMA journal_mode = WAL")
            db.executescript(SCHEMA)

    @contextlib.contextmanager
    def _tx(self):
        with contextlib.closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("PRAGMA synchronous = FULL")
            db.execute("BEGIN IMMEDIATE")  # take the write lock BEFORE reading the totals
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def add_order(self, order_id, currency, paid):
        """paid = what was captured, minus refunds made outside this gate."""
        with self._tx() as db:
            db.execute("INSERT INTO orders VALUES (?, ?, ?) ON CONFLICT(order_id) DO UPDATE SET paid = excluded.paid",
                       (order_id, currency, paid))

    def _window_start(self, now):
        if not self.tz:
            return now - 86400
        return datetime.combine(datetime.fromtimestamp(now, self.tz).date(), midnight(), self.tz).timestamp()

    def _why_not(self, db, order, order_id, amount, now):
        if type(amount) is not int or amount <= 0:
            return "amount must be a positive whole number in the smallest unit"
        if not order:
            return "unknown order"
        currency, paid = order
        cap = self.caps.get(currency)
        if not cap:
            return f"no cap set for {currency}"
        if amount > cap["each"]:
            return "over the cap for one refund"
        used, = db.execute("SELECT COALESCE(SUM(amount), 0) FROM refunds WHERE order_id = ? AND state != 'failed'",
                           (order_id,)).fetchone()
        if used + amount > paid:
            return "more than is left on the order"
        start = self._window_start(now)
        used, = db.execute(f"SELECT COALESCE(SUM(amount), 0) FROM refunds WHERE currency = ? AND {COUNTED}",
                           (currency, start)).fetchone()
        if used + amount > cap["day"]:
            return "over the daily total"
        count, = db.execute(f"SELECT COUNT(*) FROM refunds WHERE {COUNTED}", (start,)).fetchone()
        if self.max_count is not None and count >= self.max_count:
            return "too many refunds today"

    def request(self, key, order_id, amount):
        """key names the decision (ticket + order). Your code makes it, not the model."""
        with self._tx() as db:  # step 1: check and reserve in one locked transaction
            old = db.execute("SELECT order_id, amount, state FROM refunds WHERE key = ?", (key,)).fetchone()
            if old:
                return old[2] if old[:2] == (order_id, amount) else "no: this key was used for another refund"
            order = db.execute("SELECT currency, paid FROM orders WHERE order_id = ?", (order_id,)).fetchone()
            now = self.clock()
            why = self._why_not(db, order, order_id, amount, now)
            if why:
                return "no: " + why
            db.execute("INSERT INTO refunds VALUES (?, ?, ?, ?, 'open', ?, ?)",
                       (key, order_id, order[0], amount, now, now))
        return self._send(key, order_id, amount, order[0])  # step 2: pay, with no lock held

    def _send(self, key, order_id, amount, currency):
        try:
            answer = self.provider.refund(key, order_id, amount, currency)
        except Exception:
            return "open"  # no answer is not a no: the reservation stays
        return self.settle(key, answer)  # step 3: write down what happened

    def settle(self, key, state):
        """Also for webhooks (a refund that fails days later) and for a person closing an open one."""
        if state not in ("accepted", "failed"):
            raise ValueError(f"unknown state {state!r}")
        allowed = "('open')" if state == "accepted" else "('open', 'accepted')"
        with self._tx() as db:
            db.execute(f"UPDATE refunds SET state = ?, at = ? WHERE key = ? AND state IN {allowed}",
                       (state, self.clock(), key))
            row = db.execute("SELECT state FROM refunds WHERE key = ?", (key,)).fetchone()
        return row[0] if row else "no: unknown key"

    def recover(self, older_than=60):
        """Close refunds left open by a crash or a timeout. Returns the keys only a person can close.
        older_than: seconds. Keep it above your API client's timeout, so it never overlaps a running request."""
        now, person = self.clock(), []
        with self._tx() as db:
            rows = db.execute("SELECT key, order_id, amount, currency, created FROM refunds "
                              "WHERE state = 'open' AND created <= ?", (now - older_than,)).fetchall()
        for key, order_id, amount, currency, created in rows:
            fresh = now - created < self.resend_for
            try:
                found = self.provider.find(key)
            except Exception:
                found = "no answer"
            if found in ("accepted", "failed"):
                self.settle(key, found)
            elif not fresh:
                person.append(key)  # the provider may have forgotten the key, so sending again could pay twice
            elif found is None:
                self._send(key, order_id, amount, currency)
        return person
