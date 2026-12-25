"""Collect the short messages of one turn, answer them once. SQLite, standard library only.

A message is saved before you say 200 to the webhook, so a restart loses nothing.
The wait restarts on every message, up to a cap. If a message lands while the reply is
being written, the draft is thrown away and the turn is answered again with everything in it.

    box = Inbox("inbox.db", wait=5, cap=30)
    box.add(message_id, chat_id, sent_at, text)      # in the webhook handler, then return 200
    while True:                                      # in one or more workers
        answer_one(box, write, send) or time.sleep(0.2)

write(chat, texts) returns the reply. send(chat, reply) posts it.
"""
import sqlite3, time, uuid
from contextlib import closing, contextmanager

TABLE = """CREATE TABLE IF NOT EXISTS msg(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, chat TEXT NOT NULL,
  sent_at REAL NOT NULL, arrived REAL NOT NULL, body TEXT NOT NULL,
  state TEXT NOT NULL DEFAULT 'new', draft TEXT, since REAL,
  UNIQUE(chat, id))"""                              # Telegram repeats message ids across chats


class Inbox:
    def __init__(self, path, wait=5, cap=30, lease=60):
        # lease: longer than your slowest reply. A worker silent for that long counts as dead.
        self.path, self.wait, self.cap, self.lease = path, wait, cap, lease
        with self._tx() as db:
            db.execute(TABLE)
            db.execute("CREATE INDEX IF NOT EXISTS by_state ON msg(state, chat)")

    @contextmanager
    def _tx(self):
        with closing(sqlite3.connect(self.path, timeout=30, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")            # one writer at a time, across processes too
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                db.execute("ROLLBACK")
                raise

    def add(self, id, chat, sent_at, body, now=None):
        """False means we already had this message: the platform delivered it twice.
        A photo or voice note has no text, so pass a placeholder like "[photo]"."""
        with self._tx() as db:
            return db.execute(
                "INSERT INTO msg(id, chat, sent_at, arrived, body) VALUES(?,?,?,?,?) "
                "ON CONFLICT(chat, id) DO NOTHING",
                (id, chat, sent_at, time.time() if now is None else now, body)).rowcount == 1

    def claim(self, now=None):
        """Take one turn that has gone quiet (or hit the cap). None if nothing is due."""
        now, draft = time.time() if now is None else now, uuid.uuid4().hex
        with self._tx() as db:
            db.execute("UPDATE msg SET state='new', draft=NULL WHERE state='drafting' AND since<?",
                       (now - self.lease,))
            due = db.execute(
                """SELECT chat FROM msg WHERE state='new' AND chat NOT IN
                     (SELECT chat FROM msg WHERE state='drafting' OR (state='sending' AND since>=?))
                   GROUP BY chat HAVING min(max(arrived)+?, min(arrived)+?) <= ?
                   ORDER BY min(arrived) LIMIT 1""",
                (now - self.lease, self.wait, self.cap, now)).fetchone()
            if not due:
                return None
            db.execute("UPDATE msg SET state='drafting', draft=?, since=? WHERE chat=? AND state='new'",
                       (draft, now, due[0]))
            texts = [b for b, in db.execute(
                "SELECT body FROM msg WHERE draft=? ORDER BY sent_at, seq", (draft,))]
        return draft, due[0], texts

    def may_send(self, draft, now=None):
        """The last check before sending. False: throw the reply away, the turn is open again."""
        now = time.time() if now is None else now
        with self._tx() as db:
            chat, first = db.execute(
                "SELECT chat, min(arrived) FROM msg WHERE draft=? AND state='drafting'", (draft,)).fetchone()
            if chat is None:                         # our lease ran out and somebody else has it
                return False
            newer = db.execute("SELECT 1 FROM msg WHERE chat=? AND state='new' AND arrived<? LIMIT 1",
                               (chat, first + self.cap)).fetchone()
            if newer:
                db.execute("UPDATE msg SET state='new', draft=NULL WHERE draft=?", (draft,))
                return False
            db.execute("UPDATE msg SET state='sending', since=? WHERE draft=?", (now, draft))
            return True

    def sent(self, draft):
        with self._tx() as db:
            db.execute("UPDATE msg SET state='sent' WHERE draft=? AND state='sending'", (draft,))

    def unsure(self, now=None):
        """Turns where we died around the send. They may or may not have gone out: go and look."""
        now = time.time() if now is None else now
        with self._tx() as db:
            return db.execute("SELECT DISTINCT chat, draft FROM msg WHERE state='sending' AND since<?",
                              (now - self.lease,)).fetchall()


def answer_one(box, write, send):
    job = box.claim()
    if not job:
        return False
    draft, chat, texts = job
    reply = write(chat, texts)                       # your model call. Nothing irreversible in here.
    if box.may_send(draft):
        send(chat, reply)
        box.sent(draft)
    return True
