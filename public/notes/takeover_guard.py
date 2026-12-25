"""A send guard for a chat that a bot and a person share. Standard library only, SQLite.

The bot asks for a turn, writes, and must claim every message and every action with that turn.
Taking over or handing back changes the turn, so an old draft can't get out.

    guard = Guard("chats.db")
    turn = guard.start(chat)                      # when the message arrives. None: a person has this chat
    text = slow_model(...)
    status, _ = guard.send(chat, turn, f"{customer_message_id}/1", lambda: post(chat, text))
    # "sent", "blocked" (stop this whole reply) or "not sent" (call send again later)

    still_going = guard.take_over(chat, "sam")    # empty list: it's yours and the bot is quiet
    guard.hand_back(chat)

Raise NotSent inside post() only if the channel surely refused the message. Any other error, a
timeout for example, comes back to you and the message is marked "unsure". It is never sent again.
post() must be a normal function that returns when the message is out, not an async one.

One machine only: every process has to open the same local file. MIT licence.
From https://narun.in/notes/bot-still-replies-after-human-takes-over-chat
"""
import os
import sqlite3
import threading
import time
from contextlib import contextmanager

BOT = "bot"


class NotSent(Exception):
    """The channel surely did not take this message."""


class Guard:
    def __init__(self, path):
        self.path, self.local = path, threading.local()
        with self._tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS chat(id TEXT PRIMARY KEY, owner TEXT, turn INTEGER)")
            db.execute("CREATE TABLE IF NOT EXISTS step(chat TEXT, key TEXT, turn INTEGER, kind TEXT,"
                       " state TEXT, note TEXT, PRIMARY KEY(chat, key))")

    @contextmanager
    def _tx(self):
        if getattr(self.local, "pid", None) != os.getpid():      # one connection per thread and process
            self.local.db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
            self.local.pid = os.getpid()
        db = self.local.db
        db.execute("BEGIN IMMEDIATE")                            # one writer at a time, across processes
        try:
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise

    def _chat(self, db, chat):
        db.execute("INSERT OR IGNORE INTO chat VALUES(?, ?, 1)", (chat, BOT))
        return db.execute("SELECT owner, turn FROM chat WHERE id=?", (chat,)).fetchone()

    # the bot's side

    def start(self, chat):
        with self._tx() as db:
            owner, turn = self._chat(db, chat)
        return turn if owner == BOT else None

    def claim(self, chat, turn, key, kind="message"):
        with self._tx() as db:
            if self._chat(db, chat) != (BOT, turn):
                return False
            return db.execute(
                "INSERT INTO step VALUES(?, ?, ?, ?, 'going', '') ON CONFLICT(chat, key)"
                " DO UPDATE SET state='going', turn=excluded.turn WHERE state='not sent'",
                (chat, key, turn, kind)).rowcount == 1

    def settle(self, chat, key, state, note=""):
        with self._tx() as db:
            db.execute("UPDATE step SET state=?, note=? WHERE chat=? AND key=?", (state, note, chat, key))

    def send(self, chat, turn, key, post, kind="message"):
        if not self.claim(chat, turn, key, kind):
            return "blocked", None
        try:
            result = post()
            if hasattr(result, "__await__"):
                raise TypeError("post() is async, so nothing was sent yet. Give send() a normal function")
        except NotSent as error:
            self.settle(chat, key, "not sent", str(error))
            return "not sent", None
        except BaseException as error:                           # timeout, cancel, bug: it may have gone out
            self.settle(chat, key, "unsure", repr(error)[:200])
            raise
        self.settle(chat, key, "sent", repr(result)[:200])
        return "sent", result

    def act(self, chat, turn, key, work):
        """The same for a tool that changes something: a refund, a booking, an email."""
        return self.send(chat, turn, key, work, "action")

    # the person's side

    def take_over(self, chat, who, wait=5.0):
        """The bot can't start anything new from here on. Waits up to `wait` seconds for a message that is
        leaving right now, then lists what is still running or unclear, so the person knows before they type."""
        if who == BOT:
            raise ValueError(f"a person can't be called {BOT!r}")
        with self._tx() as db:
            owner, turn = self._chat(db, chat)
            if owner != who:
                db.execute("UPDATE chat SET owner=?, turn=turn+1 WHERE id=?", (who, chat))
        end = time.monotonic() + wait
        while True:
            with self._tx() as db:
                rows = db.execute("SELECT key, kind, state, note FROM step WHERE chat=? AND"
                                  " (state='going' OR (state='unsure' AND turn=?))", (chat, turn)).fetchall()
            leaving = any(kind == "message" and state == "going" for _, kind, state, _ in rows)
            if not leaving or time.monotonic() > end:
                return rows
            time.sleep(0.02)

    def hand_back(self, chat):
        with self._tx() as db:
            if self._chat(db, chat)[0] != BOT:
                db.execute("UPDATE chat SET owner=?, turn=turn+1 WHERE id=?", (BOT, chat))

    def steps(self, chat):
        """Everything the bot sent, did or tried. Show it to the person, and to the bot afterwards."""
        with self._tx() as db:
            return db.execute("SELECT key, kind, state, note FROM step WHERE chat=? ORDER BY rowid", (chat,)).fetchall()
