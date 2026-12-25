#!/usr/bin/env python3
"""Where does the old help article still show up after you fix it?

Run it:  python old-help-article-demo.py
Needs:   Python 3.9+, standard library only (with SQLite FTS5, which most builds have).
         No network, no keys, no files written.

The help centre is made up: a shop changes its return window from 14 to 30 days.
The search is real: SQLite's built-in full-text search (FTS5, BM25 ranking).
The model is a dummy. It repeats the top search result and keeps a copy of every
request it was sent. So this shows WHICH TEXT REACHES THE MODEL in each case.
It can't show what a real model would answer when it sees both versions.
"""
import re
import sqlite3

OLD, NEW = "14 days", "30 days"
RETURNS = "You have {} from delivery to return an order. Items must be unused. The refund goes to your original card."

HELP = {
    "Returns and refunds": RETURNS,
    "Return an item without a receipt": "No receipt? Give us your order number or the email you used and we can still take the return.",
    "Exchange for another size": "Start an exchange from your order page. We send the new size once the first one is scanned by the courier.",
    "Refund not received": "Banks can take up to ten working days to show a refund after we send it.",
    "Track your order": "Open your order page to see the courier and the delivery date.",
    "Change the delivery address": "You can change the address until the order is packed.",
    "Cancel an order": "Cancel from your order page before the order is packed. After that, return it when it arrives.",
    "Gift cards": "Gift cards can't be returned or swapped for cash.",
    "Warranty for tents": "Tents have a two year warranty against broken poles and leaking seams.",
    "Damaged on arrival": "Send a photo of the damage and we replace the item.",
    "Delivery times": "Standard delivery takes three to five working days. Express arrives the next day.",
    "Shop opening hours": "Our shop is open from ten to six, Monday to Saturday.",
}
PDF_COPY = ("Store policy 2025 (PDF)", "Customers have 14 days to return an order. After 14 days we cannot give a refund.")

QUESTION = "How many days do I have to return an order?"
FOLLOW_UP = "So is day 20 still okay?"
PHRASINGS = [
    QUESTION,
    "What is your return policy?",
    "Can I still return something I got two weeks ago?",
    "How long do I have to send an order back?",
    "When is it too late for a refund?",
    "I want a refund, my order came last month",
    "Is there a time limit on returns?",
    "return window",
    "Can customers get a refund after three weeks?",
    "Do I get my money back if I return my order?",
]


class Index:
    """The agent's own copy of your content. It only changes when sync() runs."""

    def __init__(self, docs):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE VIRTUAL TABLE docs USING fts5(title, body, tokenize='porter')")
        self.sync(docs)

    def sync(self, docs):
        self.db.execute("DELETE FROM docs")
        self.db.executemany("INSERT INTO docs VALUES (?, ?)", docs.items())

    def search(self, text, k=3):
        words = " OR ".join(f'"{w}"' for w in re.findall(r"\w+", text.lower())[:50])
        sql = "SELECT title, body FROM docs WHERE docs MATCH ? ORDER BY bm25(docs) LIMIT ?"
        return self.db.execute(sql, (words, k)).fetchall() if words else []


class Chat:
    """A normal chat loop: instructions + everything said so far + fresh search results."""

    def __init__(self, index, instructions="Answer from the search results.", cache=None):
        self.index, self.cache = index, cache
        self.messages = [("instructions", instructions)]
        self.request = None                      # last thing the model was sent

    def forget_old_answers(self):
        """The fix for old chats: keep what the customer said, drop what the agent said and found."""
        self.messages = [m for m in self.messages if m[0] in ("instructions", "customer")]

    def ask(self, question, search_for=None):
        self.messages.append(("customer", question))
        if self.cache is not None and question in self.cache:
            self.request = None                  # the model is never called
            answer = self.cache[question]
        else:
            hits = self.index.search(search_for or question)
            results = "\n".join(f"{title}: {body}" for title, body in hits)
            self.messages.append(("search results", results))
            self.request = list(self.messages)
            answer = hits[0][1] if hits else "I don't know."   # the dummy model
            if self.cache is not None:
                self.cache[question] = answer
        self.messages.append(("agent's answer", answer))
        return answer


def where(request, phrase):
    """Which parts of the last request contain the phrase. 'earlier' = from a previous turn."""
    if request is None:
        return "model not called"
    last_question = max(i for i, (role, _) in enumerate(request) if role == "customer")
    found = []
    for i, (role, text) in enumerate(request):
        if phrase in text:
            found.append(role if i > last_question or role == "instructions" else "earlier " + role)
    return ", ".join(found) or "-"


def show(label, chat):
    print(f"{label:<44} | {where(chat.request, OLD):<48} | {where(chat.request, NEW)}")


def help_centre(days):
    return {title: body.format(days) for title, body in HELP.items()}


def main():
    before, after = help_centre(OLD), help_centre(NEW)
    index = Index(before)
    print(f"{'case':<44} | {'old text (14 days) is in':<48} | new text (30 days) is in")

    old_chat, old_chat_2, old_chat_3 = Chat(index), Chat(index), Chat(index)
    for chat in (old_chat, old_chat_2, old_chat_3):       # customers who asked before the fix
        chat.ask(QUESTION)
    cache = {}
    Chat(index, cache=cache).ask(QUESTION)

    chat = Chat(index)                                    # the page is fixed, the index isn't
    chat.ask(QUESTION)
    show("1 page fixed, index not synced, new chat", chat)

    index.sync(after)
    chat = Chat(index)
    chat.ask(QUESTION)
    show("2 index synced, new chat", chat)

    with_copy = Index({**after, PDF_COPY[0]: PDF_COPY[1]})
    chat = Chat(with_copy)
    chat.ask(QUESTION)
    show("3 synced, old PDF also indexed, new chat", chat)

    old_chat.ask(QUESTION)
    show("4 synced, old chat, same question", old_chat)
    old_chat_2.ask(FOLLOW_UP)
    show("5 synced, old chat, follow-up question", old_chat_2)

    chat = Chat(index, cache=cache)
    answer = chat.ask(QUESTION)
    show("6 synced, new chat, saved answer in cache", chat)
    print(f"{'':<44} |   the customer gets: {answer[:46]}...")

    chat = Chat(index, instructions="Answer from the search results. Returns are accepted within 14 days.")
    chat.ask(QUESTION)
    show("7 synced, new chat, rule in instructions", chat)

    old_chat_3.forget_old_answers()
    old_chat_3.ask(FOLLOW_UP, search_for=QUESTION + " " + FOLLOW_UP)
    show("8 case 5 with old answers dropped (fix)", old_chat_3)

    print(f"\nOld PDF still indexed, {len(PHRASINGS)} ways to ask, top 3 results each")
    count = {"both versions": 0, "only the old one": 0, "only the new one": 0, "neither": 0}
    old_above_new = 0
    for q in PHRASINGS:
        texts = [body for _, body in with_copy.search(q)]
        old = next((i for i, t in enumerate(texts, 1) if OLD in t), None)
        new = next((i for i, t in enumerate(texts, 1) if NEW in t), None)
        case = "both versions" if old and new else "only the old one" if old else "only the new one" if new else "neither"
        count[case] += 1
        old_above_new += bool(old and new and old < new)
        print(f"  old at {old or '-'}, new at {new or '-'}   {q}")
    print("  the model gets " + ", ".join(f"{name}: {n}" for name, n in count.items()))
    print(f"  when it gets both, the old one is ranked higher in {old_above_new} of {count['both versions']}")


if __name__ == "__main__":
    main()
