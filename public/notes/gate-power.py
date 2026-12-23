"""How far can you trust "90% on the test set" for an extractor?

    python3 gate-power.py

Four questions, standard library only, about 10 seconds:
  1. You ship if the score is at least 85%. How often does a small test set get that wrong?
  2. You ship only if the LOW END of the range clears 85%. How many values do you have to check?
  3. You fail the gate, get fresh documents and try again. How often does a bad extractor get through in the end?
  4. You keep fixing the errors you see in the same test set. How far does its score drift from the truth?
From https://narun.in/notes/extraction-accuracy-fresh-samples (MIT licence)
"""
import math
import random


def passes(true_score, items, gate=0.85):
    """Chance that a sample of this size scores at or above the gate."""
    need = math.ceil(gate * items - 1e-9)
    return sum(math.comb(items, k) * true_score ** k * (1 - true_score) ** (items - k) for k in range(need, items + 1))


def wilson(right, items, z=1.96):
    p, d = right / items, 1 + z * z / items
    mid = (p + z * z / (2 * items)) / d
    half = z * math.sqrt(p * (1 - p) / items + z * z / (4 * items * items)) / d
    return mid - half, mid + half


def low_end_passes(true_score, items, gate=0.85):
    """Chance that the low end of the 95% range is at or above the gate."""
    need = next((k for k in range(items + 1) if wilson(k, items)[0] >= gate), items + 1)
    return sum(math.comb(items, k) * true_score ** k * (1 - true_score) ** (items - k) for k in range(need, items + 1))


def items_needed(true_score, chance=0.8):
    """Smallest sample from which the low end keeps clearing the gate with this chance."""
    good = [low_end_passes(true_score, n) >= chance for n in range(10, 800)]
    return 10 + max((i + 1 for i, ok in enumerate(good) if not ok), default=0)


def tune_on_what_you_see(rng, kinds=400, items=60, rounds=5, start=0.6):
    """Documents come in many layouts, a few common and most rare (Zipf).

    The extractor starts out handling some layouts. Each round you look at the
    misses in your test set and fix those layouts. Then you score fresh documents.
    """
    weights = [1 / (k + 1) for k in range(kinds)]
    works = [rng.random() < start for _ in range(kinds)]
    total = sum(weights)
    test = rng.choices(range(kinds), weights, k=items)
    path = []
    for _ in range(rounds + 1):
        truth = sum(w for w, ok in zip(weights, works) if ok) / total
        path.append((sum(works[k] for k in test) / items, truth))
        misses = [k for k in dict.fromkeys(test) if not works[k]]
        for k in misses[:max(1, len(misses) // 2)]:
            works[k] = True
    return path


if __name__ == "__main__":
    print("gate: ship at 85% or more\n")
    print("items   truly 75%, passes   truly 80%, passes   truly 90%, rejected")
    for n in (20, 30, 50, 100, 200, 400):
        print(f"{n:5}   {passes(.75, n):17.0%}   {passes(.80, n):17.0%}   {1 - passes(.90, n):19.0%}")

    print("\nwhat a score really says (95% interval)")
    for right, items in ((27, 30), (45, 50), (90, 100), (360, 400), (30, 30)):
        low, high = wilson(right, items)
        print(f"  {right}/{items}: {low:.0%} to {high:.0%}")

    print("\nship only if the low end of the range is 85% or more: values to check for an 80% chance of passing")
    for score in (.90, .92, .95, .98):
        print(f"  truly {score:.0%}: {items_needed(score)}")

    print("\na truly 80% extractor against the plain 85% gate, 100 fresh values each time")
    for tries in (1, 2, 3, 5, 10):
        print(f"  passes at least once in {tries:2} tries: {1 - (1 - passes(.80, 100)) ** tries:.0%}")

    rng = random.Random(11)
    runs = [tune_on_what_you_see(rng) for _ in range(4000)]
    print("\nfix half the misses you can see, five times, same 60 documents")
    print("round   score on the test set   score on fresh documents")
    for i in range(6):
        seen = sum(r[i][0] for r in runs) / len(runs)
        truth = sum(r[i][1] for r in runs) / len(runs)
        print(f"{i:5}   {seen:21.0%}   {truth:24.0%}")
