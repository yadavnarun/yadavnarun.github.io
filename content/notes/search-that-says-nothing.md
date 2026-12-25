---
name: A search that can say nothing
kind: Experiment
short: I gave my search a 570 MB model just to say "nothing found". On fresh queries, one plain number did about as well.
metaTitle: Vector Search With No Results: Cosine Cut-off vs Reranker
metaDesc: Vector search always returns something. I compared a 570 MB reranker with a plain cosine cut-off for saying no, on 80 fresh queries, and how to set it.
h1: My search needed a 570 MB model to say "nothing found". Then I tested that
published: 2026-12-23
updated: 2026-12-23
order: 7
group: Engineering
services: llm-application-development, architecture-review
related: extraction-accuracy-fresh-samples, hindi-text-breaks-python-search-libraries, how-many-eval-runs, ai-agent-test-cases, rag-ndcg-above-1-duplicate-chunks
---

Plain nearest-neighbour search can't come back empty. It returns the closest items even when nothing is close, so you need a separate rule for "no results". In Scrollback, my open-source app for saved links, I used a second, bigger model for that: it reads the query and the note together and scores the match (a cross-encoder). Then I tested it on 80 queries it had never seen. It was right about as often as a plain cut-off on the similarity score the search already gives you (cosine), and roughly 50 times slower on my laptop's CPU. Where you put the cut-off turned out to matter more than which model gives the score, and the right place depends on how often your users search for something you don't have.

## The problem nobody shows in the demo

Ask a vector index for "how to unclog a kitchen sink" in a library about video editing and sourdough. You'll get five results, neatly ranked. [Azure's docs](https://learn.microsoft.com/en-us/azure/search/vector-search-how-to-query) say it plainly: you get k results, similar or not, unless you set a threshold.

For a chatbot on top it's worse, because the model will happily write an answer from five irrelevant notes.

So [Scrollback](https://github.com/yadavnarun/scrollback) does this:

```diagram Where the refusing happens
 query ──► word search ─────────────► keep, the words matched
   │
   └─────► vector search, nearest 50 ──► gate ──► keep or drop
                                          │
                                 cross-encoder reads the query and
                                 the item together, gives a score.
                                 Below -6: drop it
```

Word matches are trusted. Anything that matched only by meaning has to get past the gate. The gate is bge-reranker-v2-m3, compressed to int8. It's 570 MB, and it's where nearly all the search time goes.

## Why I believed in it

I had an eval, and the eval said so. These are from the header of the [eval script](https://github.com/yadavnarun/scrollback/blob/main/backend/scripts/eval_retrieval.py) in the repo, 69 questions with an answer and 6 without, at my first cut-off of -7:

^ Full search path, December 2026
| Setup | Models on disk | Right items in top 5 | Hindi only | How high the first right one is (MRR) | Came back empty when it should |
|---|---|---|---|---|---|
| Large embedder + this reranker | 1.13 GB | 94.6% | 88.3% | 97.1 | 6 of 6 |
| Same, with a small English reranker | 0.68 GB | 84.5% | **52.2%** | 94.2 | 5 of 6 |
| Same, no reranker | 0.56 GB | **98.4%** | 92.8% | 87.6 | **0 of 6** |

Look at the last row. Without the reranker the search finds more, puts the best one a bit lower, and never says no. The "a bit lower" isn't the vectors' fault: cosine alone put a right note first on every one of those questions. Merging it with word search is what messed up the order, and the reranker repairs most of that. So it does two jobs, repairing the merge and refusing. A slightly worse order in a short list I could live with. No refusing I couldn't, so that's the job I tested.

The middle row is a cheap lesson. The popular small reranker is trained on English. If your users write in Hindi, it throws away half the right answers. And "multilingual" on the label isn't enough: on [one Hindi benchmark](https://arxiv.org/abs/2607.22042) this reranker scores 68, and a newer multilingual one of about the same size scores 19.

I added four harder "no answer" queries, moved the cut-off from -7 to -6, got 10 out of 10 with recall at 91.8%, and called it done.

## What I got wrong

Two things. I picked the cut-off by looking at the same 10 queries I then reported. And I never tested the boring option properly. Scrollback does drop anything under cosine 0.70, and it didn't refuse a single query in that table. The [model card](https://huggingface.co/intfloat/multilingual-e5-large) would have told me why: this embedder puts nearly everything between 0.7 and 1.0. My cut-off was sitting on the floor.

So I had a coding agent write 80 new queries: 40 the library can answer, 20 about something else entirely, and 20 nasty ones where the library covers the subject but doesn't have the answer. "Where to get a watch battery replaced", in a library with an article on how quartz watches work.

For each rule the cut-off comes from the old queries only. The new ones just get scored with it. The cross-encoder reads the 16 nearest notes here. The app gives it up to 50.

^ Cut-offs chosen on the old queries, scored on 40 + 40 fresh ones
| Rule | Answered, right item in top 5 | Correctly empty | Time per search |
|---|---|---|---|
| Always show the nearest 5 | 40 of 40 | 0 of 40 | about 10 ms |
| Cosine at least 0.82 | 34 of 40 | 37 of 40 | about 10 ms |
| Cross-encoder at least -5.5 | 37 of 40 | 34 of 40 | about 500 ms |
| Both scores added up | 39 of 40 | 31 of 40 | about 500 ms |

The -6 rule I shipped answered 37 and came back empty 33 times out of 40. The full app also trusts word matches, so it can't do better than that. That's 82% at best, not the 100% I'd been quoting to myself.

Count the mistakes: cosine makes 9, the cross-encoder 9, both together 10. They trade one kind for the other, so compare them without a cut-off. AUC is the chance that a query with an answer scores higher than one without:

```bars How well each score separates "has an answer" from "doesn't". 0.5 is a coin flip
Cosine | 0.958 | 0.958, no extra model
Cross-encoder | 0.955 | 0.955, 570 MB
Both added up | 0.972 | 0.972, not clearly better
```

The difference between the first two is somewhere between -0.05 and +0.04 with 95% confidence. On this data I can't tell them apart.

[A paper from December](https://arxiv.org/abs/2612.00868) tests the exact reranker I use. It doesn't compare it with cosine, but it does show how weak the signal is. (Its authors are promoting their own model, so I only looked at the rows about the others.) Shown a list with the answer in it and the same list with the answer taken out, my reranker scored 0.67 at telling them apart. The best one in that part of the test got 0.78. Their explanation for much of the gap in refusing is where the cut-off sits, not the model.

Split by difficulty, each has a side. On near misses the cross-encoder is slightly ahead (0.944 against 0.927). On far-off queries cosine is (0.989 against 0.966). Neither gap is clear with 20 queries each. This library is also easy: cosine put a right note first for all 40.

Somebody else ran a similar check on [500 questions](https://dev.to/gde03/relevance-is-not-answerability-six-signals-and-none-of-them-beat-plain-cosine-2f14) and got the same tie at a much worse level: 0.742 for a cross-encoder, 0.753 for plain cosine. Only 30 of the 500 had no answer though, so that tie is as loose as mine.

## How often is there really no answer?

Half of my test queries have no answer. That's handy for testing and nothing like real life. If one search in ten has no answer, wrongly hiding a good result hurts nine times as often as wrongly showing a bad one.

So I picked the cut-off again for different mixes, still on the old queries, and counted mistakes on the new ones:

^ Wrong results per 100 searches
| Searches with no answer | Always show the nearest 5 | Cosine | Cross-encoder |
|---|---|---|---|
| 5% | 5.0 | **2.4** (cut-off 0.79) | 5.1 |
| 10% | 10.0 | **4.8** (0.79) | 9.2 |
| 20% | 20.0 | 9.5 (0.81) | 9.0 |
| 50% | 50.0 | 11.2 (0.82) | 11.2 |

Two things to take from it:

- **A cut-off tuned on a 50/50 test is too strict for real traffic.** Keep cosine at 0.82 when only one search in twenty has no answer, and you make about 15 mistakes per 100. Having no rule at all makes 5.
- **Cosine looks better at the top, and I still can't call it.** With 40 queries of each kind, the range for the difference at 10% runs from 12 fewer mistakes to 2 more. The real range is wider, because I only had 10 old no-answer queries to pick each cut-off on. You can see that noise in the table: at 10%, leaving the cross-encoder at -5.5 would have given 8.2 mistakes, better than the 9.2 from picking again.

So count it first. Take 100 real searches and mark the ones your library can't answer. Getting that number wrong cost me more mistakes than picking the other model did.

## Where each one fails

- **Cosine falls off a cliff.** Going from 0.80 to 0.84 takes "answered" from 92% to 62%. This embedder squeezes all its scores into a narrow band, and the band is different for every model. Change the embedder and your number is meaningless.
- **The cross-encoder has odd opinions.** "Chess openings for beginners" matched a Hindi note on how to write video hooks, score -3.0. It has a name, at least. Researchers call these [phantom hits](https://arxiv.org/abs/2411.11767), and they found them in this same model: a high score for a text that has nothing to do with the query. Nobody has fully explained them. Every extra note you let it read is one more chance to get one.
- **Both get fooled by the subject, on different queries.** The cross-encoder let "vim won't quit" through to a note on Vim shortcuts, and "postgres won't start after upgrade" to one about job queues. Cosine blocked those two and let "can you freeze steak twice" through to a note on salting steak. A Hindi question about taking money out of a mutual fund fooled both. These models score "about the same thing". Whether the note answers the question is something else.

Would a language model fix that last part? I assumed so, and the evidence is mixed. The dev.to author tried a small model trained to judge answers, and it did worse than cosine. I haven't seen a fair test with a big one. In the December paper, models built to answer yes or no were no better at spotting the missing answer than ordinary rerankers. Where they did clearly better was negation, like "hotels *without* a pool". So try one on your near misses before you pay for it on every search.

If a chatbot answers from your results, measure the *final answer* and not only the gate. In [a medical test with 250 questions that had no answer in the library](https://arxiv.org/abs/2612.28091), one model made something up 12% of the time with plain word search and 33% with the strongest vector search. Better search found more convincing wrong material.

## How I'd set it up today

1. **Trust word matches,** if all the words are in there. Any single word isn't enough, or "vim won't quit" comes straight back.
2. **Start with a cosine cut-off.** No new model. Find the number with step 3.
3. **Write two query lists**, at least 40 each: has an answer, doesn't. Make half of the second list near misses. Count how often each kind happens for real and weight the mistakes by that. Choose the cut-off on one part and report it on a part you haven't touched.
4. **Try the cross-encoder last**, and make it beat step 2 on the untouched part. If its only job is to say no, try letting it read only the nearest note. In my test that looked just as good as reading 16 (37 answered and 36 empty, against 37 and 34), for a sixteenth of the reading. But I found that on the same 80 queries, so it needs new ones before I'd trust it.
5. **Store the cut-off next to the model name,** and check it again when the model changes, the library gets a lot bigger, or people start searching for different things.
6. **Show weak matches as weak.** "Nothing exact, but these are close" costs you nothing and covers the mistakes of every rule above.

## Before you copy this

- 73 short notes, and 80 queries written for this test. Nobody typed them into a real search box. Only 8 of the 80 are in Hindi, too few to say anything about Hindi on its own.
- Your library is bigger and messier. More notes means more chances for a wrong one to score high, and long documents get cut into chunks, which changes the scores.
- Each cut-off was picked with only 10 old no-answer queries, so it's a rough number.
- A coding agent wrote the queries and marked which ones have an answer. No second person checked. "Near miss" is a judgement call too. Some people would be happy to get the Vim note.
- I haven't ripped the reranker out of Scrollback. That needs the same test on a real library first, and there the text the two models see isn't identical.
- With 40 and 40, a gap of a few points could be hiding. What I can say is that the big model has to prove itself, and in my test it didn't.

[search-nothing.py](/notes/search-nothing.py) has all 80 queries, picks the cut-offs and prints every number after the first table. It needs the Scrollback repo for the notes, about 1.1 GB of models, and two minutes.

## Quick answers

### Can I use a cosine cut-off on hybrid search?

On the vector part, yes. Not on the merged score. Reciprocal rank fusion adds up positions, so the top result gets about the same score whether it's perfect or terrible.

### What cut-off should I use?

There isn't one to copy. 0.82 is right for one compressed multilingual-e5 model on my notes. Make the two lists and find yours.

### Is a reranker useless then?

No. Reordering long lists of messy documents is what it's made for, and I didn't test that. I only tested whether it can say no.

## Sources

- [Scrollback on GitHub](https://github.com/yadavnarun/scrollback)
- [Azure AI Search: vector queries](https://learn.microsoft.com/en-us/azure/search/vector-search-how-to-query)
- [bge-reranker-v2-m3 model card](https://huggingface.co/BAAI/bge-reranker-v2-m3)
- [Instinct-Reranker: From Ranking to Decisions in Retrieval, 2026](https://arxiv.org/abs/2612.00868)
- [Drowning in Documents: Consequences of Scaling Reranker Inference, 2024](https://arxiv.org/abs/2411.11767)
- [Faithful or Silent? Retrieval design and abstention in medical RAG, 2026](https://arxiv.org/abs/2612.28091)
- [Towards Trustworthy Reranking, 2024](https://arxiv.org/abs/2402.12997)
- [Relevance is not answerability, dev.to](https://dev.to/gde03/relevance-is-not-answerability-six-signals-and-none-of-them-beat-plain-cosine-2f14)
