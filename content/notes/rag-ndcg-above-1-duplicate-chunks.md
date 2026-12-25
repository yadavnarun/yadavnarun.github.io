---
name: When nDCG goes above 1
kind: Debugging
short: Three chunks from one correct document can score 2.13 out of 1. I put the same rankings through eight formulas to see which mistake gives which number.
metaTitle: Why RAG nDCG Is Above 1, or Differs Between Tools
metaDesc: Repeated document ids push nDCG above 1. Two other mistakes move it quietly. The same rankings in eight formulas, plus a Python function that checks.
h1: Why RAG nDCG goes above 1: chunks that repeat the document id
published: 2026-12-26
updated: 2026-12-26
order: 39
group: Engineering
services: llm-application-development, architecture-review
related: search-that-says-nothing, how-many-eval-runs, extraction-accuracy-fresh-samples
---

nDCG goes above 1 when several chunks from one correct document each earn points, while the perfect ranking you divide by counts that document once. Three chunks from the only correct document score 2.13. Two other mistakes never pass 1 and are harder to spot: a perfect ranking that isn't cut at k scores too low, and one built only from what you retrieved scores too high.

## The same rankings in eight formulas

nDCG adds up points for correct results, with fewer points further down the list, then divides by what a perfect list would get. The arguments are all about that second number.

I made up six tiny rankings. Letters are documents, one letter per retrieved chunk, and k is 3. X and Y are always wrong.

^ The test cases, all made up
| Case | Retrieved, in order | Correct documents | What it tests |
|---|---|---|---|
| 1 | A A A | A | One document three times |
| 2 | A A X | A, B | A repeat, and B is missing |
| 3 | A X Y | A, B, C | Found one of three |
| 4 | A B C | A to F | Top 3 all correct, six exist |
| 5 | A X A | A | Second chunk of A has a low score |
| 6 | A A B | A, B | A repeat, then the other correct one |

^ nDCG for each case. Bold means it differs from the first row. Only scikit-learn was run, the rest is re-typed from source, not run
| Formula | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Standard, repeated ids collapsed | 1.000 | 0.613 | 0.469 | 1.000 | 1.000 | 1.000 |
| AutoRAG v2.18.5, legacy folder | **2.131** | **1.000** | 0.469 | 1.000 | **1.500** | **1.307** |
| Azure AI Evaluation 1.18.12 | 1.000 | 0.613 | 0.469 | 1.000 | **0.631** | 1.000 |
| LlamaIndex core 0.14.26 | **2.131** | **1.000** | 0.469 | **0.645** | **1.500** | **1.307** |
| ranx 0.3.21, or trec_eval 9.0.8 `ndcg_cut`, fed from a dict | 1.000 | 0.613 | 0.469 | 1.000 | **0.631** | 1.000 |
| scikit-learn 1.10.0, given only the retrieved list | 1.000 | **1.000** | **1.000** | 1.000 | **0.920** | 1.000 |
| trec_eval 9.0.8 plain `ndcg`, fed from a dict | 1.000 | 0.613 | 0.469 | **0.645** | **0.631** | 1.000 |
| TruLens 2.17.2 | 1.000 | 0.613 | 0.469 | 1.000 | 1.000 | **0.920** |

These are results for my inputs, some of them deliberately wrong for the tool. Azure's docs, for one, ask for unique ids. [The script](/notes/ndcg-library-comparison.py) prints every number here.

## Cause 1: one document, several chunks

[LlamaIndex](https://github.com/run-llama/llama_index/blob/v0.14.26/llama-index-core/llama_index/core/evaluation/retrieval/metrics.py) gives a point to every retrieved id that's in the expected set. [AutoRAG's metric](https://github.com/Marker-Inc-Korea/AutoRAG/blob/v2.18.5/legacy/autorag/evaluation/metric/retrieval.py) does the same. If the id repeats, so does the point:

```text case 1 by hand
points:   1/log2(2) + 1/log2(3) + 1/log2(4) = 1 + 0.631 + 0.5 = 2.131
perfect:  one correct document, first place               = 1
nDCG:     2.131
```

**Being above 1 is the lucky version, because you notice.** In case 2 the retriever never found B, and the repeat of A fills exactly the hole that B left. The score is a perfect 1.000. The right answer is 0.613. Average that over a few hundred questions and nothing looks odd, so check each question, not the mean.

You won't hit this with LlamaIndex's own evaluator on ordinary chunks: it [passes chunk ids](https://github.com/run-llama/llama_index/blob/v0.14.26/llama-index-core/llama_index/core/evaluation/retrieval/evaluator.py) (`node_id`), which are normally unique. AutoRAG's [data format](https://github.com/Marker-Inc-Korea/AutoRAG/blob/v2.18.5/legacy/docs/source/data_creation/data_format.md) asks for a unique id per passage too. It starts when you map chunks to documents because your labels are per document.

Other people have hit it. In 2026 it was reported for [TruLens](https://github.com/truera/trulens/issues/2746), [WeKnora](https://github.com/Tencent/WeKnora/issues/4993) and [a smaller RAG project](https://github.com/RashiChauhan67/esg-hybrid-rag/issues/1), and there's an [open pull request](https://github.com/run-llama/llama_index/pull/23534) for LlamaIndex.

### The quiet version: a dict

ranx and pytrec_eval take `{document: score}`, so an id can't repeat. But something has to decide which chunk's score survives, and in a plain Python dict the last one wins. In case 5, A is first with 0.9 and shows up again with 0.3. The 0.3 overwrites the 0.9, A drops below X, and a perfect result becomes 0.631.

With ranx and pytrec_eval that happens in your code. [Azure's evaluator](https://github.com/Azure/azure-sdk-for-python/blob/azure-ai-evaluation_1.18.12/sdk/evaluation/azure-ai-evaluation/azure/ai/evaluation/_evaluators/_document_retrieval/_document_retrieval.py) builds that dict itself. Its docs ask for a unique id per item, so collapse first. Keep the highest score per document. That's one of two options [ranx's maintainer suggests](https://github.com/AmenRa/ranx/issues/63), and the other is to use passage ids.

The trec_eval command line is stricter: it [prints "duplicate docs"](https://github.com/usnistgov/trec_eval/blob/v9.0.8/form_res_rels.c) and [exits with an error](https://github.com/usnistgov/trec_eval/blob/v9.0.8/trec_eval.c).

## Cause 2: the perfect ranking isn't cut at k

In case 4 all three results are correct. No top 3 could be better. LlamaIndex still says 0.645, because it divides by a perfect list of all six correct documents, and three results can't collect six results' worth of points.

trec_eval has both versions under different names. [`ndcg`](https://github.com/usnistgov/trec_eval/blob/v9.0.8/m_ndcg.c) uses every correct document, [`ndcg_cut`](https://github.com/usnistgov/trec_eval/blob/v9.0.8/m_ndcg_cut.c) cuts both sides at k. So two people using the same tool can report 0.645 and 1.000 for the same list.

The uncut one isn't wrong for a full ranking. It just isn't nDCG@k. scikit-learn's [docs](https://scikit-learn.org/1.10/modules/generated/sklearn.metrics.ndcg_score.html) put it well: "the normalization takes k into account so a perfect answer would still get 1.0".

## Cause 3: the perfect ranking only knows what you found

scikit-learn's `ndcg_score` takes two rows of numbers. It has no idea what you left out. Hand it labels for the three chunks you retrieved, and in case 3 it sees one correct item, in first place, and says 1.000. Two of three correct documents are missing and the score can't tell you.

This one is nasty because it rewards bad search: find one easy document, put it first, get full marks. Some people do it on purpose, to judge only the order. [Doug Turnbull calls it NDCG-local](https://softwaredoug.com/blog/2024/05/22/flavors-of-ndcg) and says recall then has to be measured separately. It's a mistake when you report it as plain nDCG@k. A [pull request for ragas](https://github.com/vibrantlabsai/ragas/pull/2816) had the same mistake until a commenter caught it this month.

Passing every document in the collection, with 0 for the ones you didn't retrieve, fixes case 3. There's one more trap. If you retrieved fewer than k documents, the missed ones are all tied at 0, and scikit-learn shares the leftover positions between them. I retrieved only A out of a five-document collection with A, B and C correct, and got 0.735 where the answer is 0.469. Missed documents were earning points.

## The rule, and a function that checks it

1. Turn chunk ids into document ids, and keep each document's first position.
2. Build the perfect ranking from every document known to be correct, found or not.
3. Cut both at k.

Retrieve more than k chunks, or you may run out of documents after step 1.

```python the core of ndcg-by-document.py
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
```

[ndcg-by-document.py](/notes/ndcg-by-document.py) is one file, standard library only. By default it stops on a repeated id. It also stops on a repeated id in your labels, which happens when you map chunk labels to documents and forget to collapse those too. It returns the correct documents you missed next to the score.

No function can know about a correct document nobody labelled. What it can do is look at the whole test set: `labels_look_copied()` tells you if no question has a single missed document. That can be honest on an easy set. It's also exactly what you get when somebody labelled only the search results.

The self-test runs 19,096 small cases (341 rankings with different labels, k and repeat modes) and none leaves the range from 0 to 1. I also compared it with scikit-learn on 2,000 random rankings with full labels and got the same scores.

## Even the fixes don't agree

Case 6 is A A B, with A and B correct. Is that perfect? There are two ways to remove a repeat:

^ Two fixes for the same ranking, k = 3
| Fix | What gets scored | nDCG | Who does it |
|---|---|---|---|
| Collapse | A B | 1.000 | The open pull requests for LlamaIndex and ragas |
| Keep the position, give 0 points | A (nothing) B | 0.920 | TruLens 2.17.2, the fix proposed for WeKnora |

Both stay at or below 1. They answer different questions. Collapse asks "did it rank the right documents?". Keep asks "how good is the list of chunks my model will read?", where a second chunk of A does take up room. (It treats that chunk as worthless, which isn't always fair.)

I'd use collapse when labels are per document, and write the choice next to the number. TruLens compares chunk text, not ids, so there a repeat means the same text twice.

## Recall, precision, MRR and MAP

^ The same repeats in the other metrics, for one question. Counting every chunk, then with ids collapsed
| Metric | A A A, correct A | A A X, correct A and B | X X A, correct A |
|---|---|---|---|
| Recall | **3.000**, 1.000 | **1.000**, 0.500 | 1.000, 1.000 |
| Precision | 1.000, 1.000 | **0.667**, 0.500 | **0.333**, 0.500 |
| MRR | 1.000, 1.000 | 1.000, 1.000 | **0.333**, 0.500 |
| MAP | **3.000**, 1.000 | **1.000**, 0.500 | **0.333**, 0.500 |

- **Recall** breaks the same way as nDCG if you count hits. LlamaIndex and AutoRAG both use sets, so theirs is fine. LlamaIndex's optional granular hit rate is the same idea without the set on the retrieved side, and gives 3.0 for A A A.
- **Precision** never passes 1, so it hides the problem. For A A X, counting chunks gives 0.667, LlamaIndex gives 0.500 (sets on both sides) and AutoRAG gives 0.333 (set of hits, divided by all chunks).
- **MRR** only looks at the first hit. Repeats of a wrong document above it push it down.
- **MAP** can go far above 1. LlamaIndex's average precision gives 3.0 for A A A. AutoRAG divides by the hits it found, so it stays at or below 1, but it averages per group of correct ids. With A and B as separate groups, which is how it reads a plain list, a perfect A B gets 0.75, not 1.

## When scoring per chunk is fine

If your labels are per chunk, don't collapse anything. Every chunk has its own id, three correct chunks from one document are three correct answers, and all of them are in the perfect ranking too. The score can't pass 1.

It fits when the question is "did the exact passage get in". Two things to watch:

- New chunk sizes make new ids, so the old labels are void. To compare chunkers, score by document, or label by position in the text.
- If each test question was generated from one chunk, that chunk is usually the only one marked correct. A neighbour with the same answer counts as wrong.

What breaks is mixing: chunks on top, documents underneath.

## Before you compare two numbers

Even without bugs, tools differ on graded labels. With A worth 3 and B worth 1, the order B A X scores 0.797 if the gain is the grade (scikit-learn, trec_eval, ranx's `ndcg`), and 0.710 if it's 2^grade - 1 (Azure, ranx's `ndcg_burges`). For yes/no labels it's the same.

So write down five things next to an nDCG: k, chunk or document, how repeats are handled, where the correct list came from, and the gain. And nDCG says nothing about questions with no correct document at all, because you'd divide by zero. Those need [their own test](/notes/search-that-says-nothing).

## Limits

- Six tiny made-up rankings show how a formula behaves. They don't say how often this happens in real data.
- Of the library rows I ran only scikit-learn. I re-typed the rest from source, so a typo of mine is possible. ranx is from its main branch, read on 25 December 2026. The other versions are in the table.
- I checked the metric functions, not every path that leads into them. A wrapper may remove repeats before the metric sees them.

## Quick answers

### Can nDCG be greater than 1?

Not if it's computed correctly with grades of 0 or more. The perfect ranking is the maximum, so 1 is the ceiling. Above 1 means the top and bottom of the fraction count different things. In RAG, first check for several chunks sharing one document id.

### Should I remove duplicates before or after cutting at k?

Before, if you report nDCG@k over documents: collapse, then take the first k documents. If you want to score the exact k chunks your model gets, cut first and give repeats zero points. Say which one you did.

### Why does scikit-learn give my retriever a perfect score?

You probably passed only the retrieved items. ndcg_score builds the perfect ranking from the labels you hand it, so a correct document you never retrieved doesn't exist for it.

## Sources

- [LlamaIndex 0.14.26: retrieval metrics](https://github.com/run-llama/llama_index/blob/v0.14.26/llama-index-core/llama_index/core/evaluation/retrieval/metrics.py)
- [LlamaIndex 0.14.26: retriever evaluator](https://github.com/run-llama/llama_index/blob/v0.14.26/llama-index-core/llama_index/core/evaluation/retrieval/evaluator.py)
- [AutoRAG v2.18.5: legacy retrieval metrics](https://github.com/Marker-Inc-Korea/AutoRAG/blob/v2.18.5/legacy/autorag/evaluation/metric/retrieval.py)
- [AutoRAG v2.18.5: legacy data format](https://github.com/Marker-Inc-Korea/AutoRAG/blob/v2.18.5/legacy/docs/source/data_creation/data_format.md)
- [Azure AI Evaluation 1.18.12: document retrieval evaluator](https://github.com/Azure/azure-sdk-for-python/blob/azure-ai-evaluation_1.18.12/sdk/evaluation/azure-ai-evaluation/azure/ai/evaluation/_evaluators/_document_retrieval/_document_retrieval.py)
- [scikit-learn 1.10: ndcg_score](https://scikit-learn.org/1.10/modules/generated/sklearn.metrics.ndcg_score.html)
- [Doug Turnbull, 22 May 2024: Flavors of NDCG](https://softwaredoug.com/blog/2024/05/22/flavors-of-ndcg)
- [ranx: nDCG source](https://github.com/AmenRa/ranx/blob/master/ranx/metrics/ndcg.py)
- [ranx issue 63: chunks that share a document id](https://github.com/AmenRa/ranx/issues/63)
- [pytrec_eval](https://github.com/cvangysel/pytrec_eval)
- [trec_eval 9.0.8: ndcg_cut](https://github.com/usnistgov/trec_eval/blob/v9.0.8/m_ndcg_cut.c)
- [trec_eval 9.0.8: ndcg](https://github.com/usnistgov/trec_eval/blob/v9.0.8/m_ndcg.c)
- [trec_eval 9.0.8: duplicate check](https://github.com/usnistgov/trec_eval/blob/v9.0.8/form_res_rels.c)
- [TruLens 2.17.2: ground truth metrics](https://github.com/truera/trulens/blob/trulens-2.17.2/src/feedback/trulens/feedback/groundtruth.py)
- [TruLens issue 2746](https://github.com/truera/trulens/issues/2746)
- [WeKnora issue 4993](https://github.com/Tencent/WeKnora/issues/4993)
- [esg-hybrid-rag issue 1](https://github.com/RashiChauhan67/esg-hybrid-rag/issues/1)
- [LlamaIndex pull request 23534](https://github.com/run-llama/llama_index/pull/23534)
- [ragas pull request 2816](https://github.com/vibrantlabsai/ragas/pull/2816)
