"""nDCG@k by document, for a retriever that returns chunks. Standard library only.

Run the self-test:   python3 ndcg-by-document.py
Use it:              from the file, copy ndcg_at_k() and labels_look_copied()

ndcg_at_k(retrieved, relevant, k)
  retrieved  document ids, best first, one per chunk
  relevant   EVERY document known to be correct for this question, found or not:
             {"doc": grade} with grades above 0, or a plain list for yes/no labels
  repeats    "error"     stop if an id repeats (default, so you notice)
             "collapse"  keep each document's first position, close the gaps, then cut at k
             "keep"      cut at k first; a repeat scores 0 but still uses up its position
"""
import math


def ndcg_at_k(retrieved, relevant, k, repeats="error"):
    if isinstance(retrieved, (str, bytes)) or isinstance(relevant, (str, bytes)):
        raise TypeError("pass lists of ids, not one string")
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a whole number, 1 or more")
    if repeats not in ("error", "collapse", "keep"):
        raise ValueError("repeats must be 'error', 'collapse' or 'keep'")

    retrieved = list(retrieved)
    if not isinstance(relevant, dict):
        relevant = list(relevant)
        if len(relevant) != len(set(relevant)):
            raise ValueError("the correct-document list repeats an id: did you map chunk labels to documents?")
        relevant = {doc: 1 for doc in relevant}
    if not relevant:
        raise ValueError("no correct documents for this question: nDCG is undefined, so leave it out or fix the labels")
    if any(not math.isfinite(g) or g <= 0 for g in relevant.values()):
        raise ValueError("every grade must be a number above 0; leave wrong documents out")

    if repeats == "error" and len(retrieved) != len(set(retrieved)):
        raise ValueError("retrieved ids repeat: choose repeats='collapse' or 'keep'")
    if repeats == "collapse":
        retrieved = list(dict.fromkeys(retrieved))

    top, seen, dcg = retrieved[:k], set(), 0.0
    for rank, doc in enumerate(top, start=1):
        if doc not in seen:
            dcg += relevant.get(doc, 0) / math.log2(rank + 1)
        seen.add(doc)

    best = sorted(relevant.values(), reverse=True)[:k]
    ideal = sum(g / math.log2(rank + 1) for rank, g in enumerate(best, start=1))
    return {
        "ndcg": dcg / ideal,
        "documents_scored": len(seen),
        "missed": sorted((d for d in relevant if d not in seen), key=str),
    }


def labels_look_copied(questions):
    """True if no question has a correct document the retriever failed to return.

    questions: list of (retrieved, relevant). Pass the full retrieved lists, not the top k.
    True can be honest on an easy set. It is also what you get when someone
    labelled only the search results, and then nDCG can't see a miss.
    """
    questions = list(questions)
    if not questions:
        raise ValueError("no questions")
    return all(set(relevant) <= set(retrieved) for retrieved, relevant in questions)


def self_test():
    def score(*args, **kw):
        return round(ndcg_at_k(*args, **kw)["ndcg"], 3)

    def fails(*args, **kw):
        try:
            ndcg_at_k(*args, **kw)
        except (ValueError, TypeError):
            return True
        return False

    checks = [
        ("three chunks of the one right document", score(["A", "A", "A"], ["A"], 3, "collapse"), 1.0),
        ("a repeat can't hide a missed document", score(["A", "A", "X"], ["A", "B"], 3, "collapse"), 0.613),
        ("collapse closes the gap", score(["A", "A", "B"], ["A", "B"], 3, "collapse"), 1.0),
        ("keep leaves the wasted position", score(["A", "A", "B"], ["A", "B"], 3, "keep"), 0.92),
        ("missed documents count", score(["A", "X", "Y"], ["A", "B", "C"], 3), 0.469),
        ("ideal is cut at k", score(["A", "B", "C"], list("ABCDEF"), 3), 1.0),
        ("grades", score(["B", "A", "X"], {"A": 3, "B": 1}, 3), 0.797),
        ("missed ids are listed", ndcg_at_k(["A", "X"], ["A", "B"], 2)["missed"], ["B"]),
        ("repeats stop by default", fails(["A", "A"], ["A"], 2), True),
        ("repeated labels stop", fails(["A"], ["A", "A"], 2), True),
        ("empty labels stop", fails(["A"], [], 2), True),
        ("k of 0 stops", fails(["A"], ["A"], 0), True),
        ("one string stops", fails("AB", ["A"], 2), True),
        ("copied labels are flagged", labels_look_copied([(["A", "X"], ["A"]), (["B"], ["B"])]), True),
        ("real labels are not", labels_look_copied([(["A", "X"], ["A", "C"]), (["B"], ["B"])]), False),
    ]
    bad = 0
    for name, got, want in checks:
        ok = got == want
        bad += not ok
        print("ok  " if ok else "FAIL", name, got)

    # Every list of up to 4 positions over 4 documents, every label set, every k.
    import itertools
    count = 0
    for n in range(5):
        for ranking in itertools.product("ABCX", repeat=n):
            for size in (1, 2, 3):
                for right in itertools.combinations("ABC", size):
                    for k in (1, 2, 3, 4):
                        for mode in ("collapse", "keep"):
                            value = ndcg_at_k(ranking, right, k, mode)["ndcg"]
                            count += 1
                            bad += not -1e-12 <= value <= 1 + 1e-12
    print(f"{count:,} small cases, all between 0 and 1" if not bad else f"{bad} problems")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if self_test() else 0)
