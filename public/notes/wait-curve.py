"""How long should your bot wait before it answers? Ask your own chat log.

Reads a CSV with the columns timestamp and sender (and chat, if you have more than one).
It never needs the message text, so leave that column out of the export.

    python3 wait-curve.py export.csv
    python3 wait-curve.py export.csv --skip bot --skip agent --cap 30 --draft 4

timestamp  Unix seconds, Unix milliseconds, or ISO 8601 with seconds
--skip     senders you don't want to measure (your bot, your staff). Their rows still end a turn.
--cap      longest a turn may be held open, counted from its first message, in seconds
--draft    seconds your bot needs to write a reply, used in the second table
--horizon  a message this many seconds after the last one starts a new turn
--ignore-others  keep a turn open when somebody else speaks in between (busy group chats)

Standard library only. Nothing leaves your machine.
"""
import argparse, csv, re, sys
from datetime import datetime, timezone

WAITS = (1, 2, 3, 5, 8, 10, 15, 20, 30, 45, 60)
MAX_ROWS = 1_000_000


def seconds(raw):
    raw = raw.strip()
    try:
        n = float(raw)
        if not 0 < n < 1e14:                      # also turns away nan and inf
            raise ValueError("not a time")
        return n / 1000 if n > 1e11 else n
    except ValueError:
        # Postgres writes 10:00:01.5+00. Python before 3.11 wants 10:00:01.500000+00:00
        raw = re.sub(r"\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), raw.replace("Z", "+00:00"))
        raw = re.sub(r"(:\d\d(?:\.\d+)?[+-]\d\d):?(\d\d)?$", lambda m: m[1] + ":" + (m[2] or "00"), raw)
        t = datetime.fromisoformat(raw)
        return (t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp()


def turns_from(rows, horizon=120, skip=(), ignore_others=False):
    """rows: (time, sender, chat). Returns (turns, how each one ended).

    A turn is a list of times: one sender, one chat, no gap longer than the horizon.
    It ends with ("other", gap) when somebody else spoke first, else ("quiet", None).
    """
    chats, turns, ends = {}, [], []
    for t, sender, chat in rows:
        chats.setdefault(chat, []).append((t, sender))
    for log in chats.values():
        log.sort(key=lambda r: r[0])              # stable: same second keeps file order
        open_turns = {}
        for t, sender in log:
            if not ignore_others:
                for other in [s for s in open_turns if s != sender]:
                    turn = open_turns.pop(other)
                    turns.append(turn)
                    gap = t - turn[-1]
                    ends.append(("other", gap) if gap <= horizon else ("quiet", None))
            if sender in skip:
                continue
            turn = open_turns.get(sender)
            if turn and t - turn[-1] <= horizon:
                turn.append(t)
                continue
            if turn:
                turns.append(turn)
                ends.append(("quiet", None))
            open_turns[sender] = [t]
        for turn in open_turns.values():
            turns.append(turn)
            ends.append(("quiet", None))
    return turns, ends


def play(turn, wait, cap=None, draft=0, cancel=False):
    """Replay one turn. cap=None is a fixed wait, otherwise the wait restarts on every message.
    Yields (messages in this reply, seconds from the last of them to the reply, drafts thrown away)."""
    i = 0
    while i < len(turn):
        first = last = turn[i]
        n, wasted = 1, 0
        while True:
            start = first + wait if cap is None else min(last + wait, first + max(cap, wait))
            nxt = turn[i + n] if i + n < len(turn) else None
            if nxt is not None and nxt <= start:
                last, n = nxt, n + 1
            elif nxt is not None and cancel and nxt < start + draft and nxt < first + max(cap, wait):
                last, n, wasted = nxt, n + 1, wasted + 1
            else:
                break
        yield n, start + draft - last, wasted
        i += n


def score(turns, wait, **how):
    follow = sum(len(t) - 1 for t in turns)
    replies = [r for t in turns for r in play(t, wait, **how)]
    return {
        "caught": sum(n - 1 for n, _, _ in replies) / follow if follow else 0,
        "wait": sum(w for _, w, _ in replies) / len(replies),
        "wasted": sum(x for _, _, x in replies) / len(replies),
        "extra": (len(replies) - len(turns)) / len(turns),      # replies beyond one per turn
    }


def read(path):
    rows, bad = [], 0
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as f:
        reader = csv.DictReader(f)
        try:
            names = {(n or "").strip().lower(): n for n in reader.fieldnames or []}
        except csv.Error:
            names = {}
        if "timestamp" not in names or "sender" not in names:
            sys.exit("I need a header row with at least: timestamp,sender")
        while True:
            try:
                row = next(reader)
            except StopIteration:
                break
            except csv.Error:                         # a field too long to be a time or a name
                bad += 1
                continue
            if len(rows) >= MAX_ROWS:
                sys.exit(f"More than {MAX_ROWS:,} rows. Cut the export into months and run it on one.")
            try:
                sender = row[names["sender"]].strip()
                if not sender:
                    raise ValueError("no sender")
                chat = (row[names["chat"]] or "").strip() if "chat" in names else ""
                rows.append((seconds(row[names["timestamp"]]), sender, chat))
            except (ValueError, AttributeError, TypeError, OverflowError):
                bad += 1
    return rows, bad


def main():
    p = argparse.ArgumentParser(description="Wait time against follow-up messages caught.")
    p.add_argument("csv")
    p.add_argument("--skip", action="append", default=[])
    p.add_argument("--cap", type=float, default=30)
    p.add_argument("--draft", type=float, default=4)
    p.add_argument("--horizon", type=float, default=120)
    p.add_argument("--ignore-others", action="store_true")
    a = p.parse_args()
    if min(a.cap, a.horizon) <= 0 or a.draft < 0:
        sys.exit("--cap and --horizon must be above 0, --draft can't be negative")

    rows, bad = read(a.csv)
    if bad:
        print(f"skipped {bad} rows I couldn't read")
    if not rows:
        sys.exit("No rows with a readable timestamp and a sender.")
    if len(rows) >= 20 and sum(t % 60 == 0 for t, _, _ in rows) > 0.5 * len(rows):
        sys.exit("Most of these times end in :00, so your export only keeps minutes. "
                 "That can't tell 3 seconds from 50. Export from the database or the webhook log.")
    turns, ends = turns_from(rows, a.horizon, set(a.skip), a.ignore_others)
    follow = sum(len(t) - 1 for t in turns)
    if not follow:
        sys.exit("Nobody sent two messages in a row, so there is nothing to wait for.")
    many = sum(len(t) > 1 for t in turns)
    print(f"{sum(map(len, turns)):,} messages, {len(turns):,} turns, "
          f"{many / len(turns):.0%} of turns have more than one message, {follow:,} follow-ups")
    if follow < 300:
        print("Fewer than 300 follow-ups: read this as a rough picture.")

    print(f"\n{'wait':>5} | {'fixed':^17} | {'restarts, cap ' + format(a.cap, 'g') + ' s':^17} | someone else")
    print(f"{'(s)':>5} | {'caught':>7} {'avg wait':>9} | {'caught':>7} {'avg wait':>9} | spoke before")
    for w in WAITS:
        if w > a.horizon:
            break
        f, r = score(turns, w), score(turns, w, cap=a.cap)
        cut = sum(e == "other" and g <= w for e, g in ends) / len(turns)
        print(f"{w:>5} | {f['caught']:>7.0%} {f['wait']:>7.1f} s | {r['caught']:>7.0%} {r['wait']:>7.1f} s | {cut:>7.0%}")

    print(f"\nWith a reply that takes {a.draft:g} s to write (wait restarts, cap {a.cap:g} s)")
    print(f"{'wait':>5} | {'let it finish':^18} | {'cancel and redo':^33}")
    print(f"{'(s)':>5} | {'caught':>7} {'to reply':>10} | {'caught':>7} {'to reply':>10} {'thrown away':>14}")
    for w in (0, 1, 2, 3, 5, 8, 10):
        k = score(turns, w, cap=a.cap, draft=a.draft)
        c = score(turns, w, cap=a.cap, draft=a.draft, cancel=True)
        print(f"{w:>5} | {k['caught']:>7.0%} {k['wait']:>8.1f} s | {c['caught']:>7.0%} {c['wait']:>8.1f} s "
              f"{c['wasted'] * 100:>7.0f} in 100")


if __name__ == "__main__":
    main()
