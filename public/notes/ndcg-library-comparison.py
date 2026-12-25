"""Score the same made-up rankings with the nDCG formulas of several libraries.

Run:  python3 ndcg-library-comparison.py
Standard library only. If scikit-learn is installed its real ndcg_score runs too.

Everything except scikit-learn is RE-TYPED FROM SOURCE, NOT RUN. Versions read on 25 December 2026:
  AutoRAG       tag v2.18.5, legacy/autorag/evaluation/metric/retrieval.py
  Azure         azure-ai-evaluation 1.18.12, _document_retrieval.py (always cuts at 3)
  LlamaIndex    llama-index-core 0.14.26, evaluation/retrieval/metrics.py
  ranx          master branch, setup.py says 0.3.21, metrics/ndcg.py
  trec_eval     v9.0.8, m_ndcg.c and m_ndcg_cut.c (what pytrec_eval calls)
  TruLens       trulens-2.17.2, feedback/groundtruth.py
Letters are documents, one per retrieved chunk. A to F can be correct, X and Y never are.
"""
import math

K = 3


def dcg(gains):
    return sum(g / math.log2(i + 2) for i, g in enumerate(gains))


def standard(ranked, scores, right):
    ranked = list(dict.fromkeys(ranked))[:K]
    return dcg([d in right for d in ranked]) / dcg([1] * min(len(right), K))


def llamaindex(ranked, scores, right):
    return dcg([d in right for d in ranked]) / dcg([1] * len(right))


def autorag(ranked, scores, right):
    return dcg([d in right for d in ranked]) / dcg([1] * min(len(right), len(ranked)))


def by_score(ranked, scores):
    """What a dict {doc: score} does: a later chunk overwrites an earlier one."""
    table = {}
    for doc, score in zip(ranked, scores):
        table[doc] = score
    return sorted(table, key=table.get, reverse=True)


def azure(ranked, scores, right):
    top = by_score(ranked, scores)[:K]
    return dcg([d in right for d in top]) / dcg([1] * min(len(right), K))


def ranx_or_trec_cut(ranked, scores, right):       # the same sum for yes/no labels
    return azure(ranked, scores, right)


def trec_ndcg(ranked, scores, right):              # the measure called plain "ndcg"
    return dcg([d in right for d in by_score(ranked, scores)]) / dcg([1] * len(right))


def trulens(ranked, scores, right):
    gains = [d in right and d not in ranked[:i] for i, d in enumerate(ranked)][:K]
    return dcg(gains) / dcg([1] * min(len(right), K))


def sklearn_retrieved_only(ranked, scores, right):
    return ndcg_score([[int(d in right) for d in ranked]], [scores], k=K)


CASES = [
    ("1 same document three times", "AAA", (.9, .8, .7), "A"),
    ("2 a repeat hides a miss",     "AAX", (.9, .8, .7), "AB"),
    ("3 found 1 of 3",              "AXY", (.9, .8, .7), "ABC"),
    ("4 top 3 all correct, 6 exist", "ABC", (.9, .8, .7), "ABCDEF"),
    ("5 weak second chunk",         "AXA", (.9, .8, .3), "A"),
    ("6 repeat, then the other one", "AAB", (.9, .8, .7), "AB"),
]
FORMULAS = [
    ("standard, ids collapsed", standard), ("AutoRAG", autorag), ("Azure", azure),
    ("LlamaIndex", llamaindex), ("ranx / trec ndcg_cut", ranx_or_trec_cut),
    ("trec_eval ndcg", trec_ndcg), ("TruLens", trulens),
]


# The other metrics. "naive" counts every matching position.
def others(ranked, right):
    n, hit = len(ranked), [d in right for d in ranked]
    ap = sum(sum(hit[:i + 1]) / (i + 1) for i in range(n) if hit[i])
    first = next((1 / (i + 1) for i in range(n) if hit[i]), 0)
    return {"recall": sum(hit) / len(right), "precision": sum(hit) / n, "MRR": first, "MAP": ap / len(right)}


def autorag_map(ranked, right):
    total = 0
    for doc in right:                              # one group of correct ids per document
        hit = [d == doc for d in ranked]
        at = [sum(hit[:i + 1]) / (i + 1) for i in range(len(hit)) if hit[i]]
        total += sum(at) / len(at) if at else 0
    return total / len(right)


def main():
    try:
        global ndcg_score
        import sklearn
        from sklearn.metrics import ndcg_score
        FORMULAS.append((f"sklearn {sklearn.__version__}, RUN", sklearn_retrieved_only))
    except ImportError:
        print("(scikit-learn not installed, skipping it)\n")

    print("nDCG, k = 3")
    for name, ranked, scores, right in CASES:
        print(f"  case {name}: got {' '.join(ranked)}, correct {' '.join(right)}")
    print(f"\n{'':26}" + "".join(f"{'case ' + c[0][0]:>8}" for c in CASES))
    for name, formula in FORMULAS:
        print(f"{name:26}" + "".join(f"{formula(list(r), s, set(w)):8.3f}" for _, r, s, w in CASES))

    print("\nGrades A=3, B=1, order B A X")
    for name, gain in (("gain = grade", lambda g: g), ("gain = 2^grade - 1", lambda g: 2 ** g - 1)):
        print(f"  {name:20}{dcg([gain(1), gain(3), 0]) / dcg([gain(3), gain(1)]):.3f}")

    print("\nOther metrics       naive   ids collapsed")
    for ranked, right in (("AAA", "A"), ("AAX", "AB"), ("XXA", "A")):
        naive, clean = others(ranked, right), others("".join(dict.fromkeys(ranked)), right)
        print(f"  got {' '.join(ranked)}, correct {' '.join(right)}")
        for metric in naive:
            print(f"    {metric:14}{naive[metric]:7.3f}{clean[metric]:10.3f}")
    print(f"\nAutoRAG MAP on a perfect A B: {autorag_map('AB', 'AB'):.3f}")

    if "ndcg_score" in globals():
        docs = ["A", "B", "C", "X", "Y"]
        right = [[int(d in "ABC") for d in docs]]
        print("\nsklearn, all 5 documents passed, missed ones scored 0. Correct: A B C")
        print(f"  got A X Y  k=3: {ndcg_score(right, [[.9, 0, 0, .8, .7]], k=3):.3f}")
        print(f"  got A only k=3: {ndcg_score(right, [[.9, 0, 0, 0, 0]], k=3):.3f}   (by the standard rule: "
              f"{standard(['A'], None, set('ABC')):.3f})")


if __name__ == "__main__":
    main()
