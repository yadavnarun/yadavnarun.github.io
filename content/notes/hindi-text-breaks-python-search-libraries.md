---
name: Search that shreds Hindi
kind: Debugging
short: Default tokenizers in scikit-learn, bm25s, SQLite and rouge_score cut Hindi words at every vowel sign or drop them. What breaks, and the one setting that fixes each.
metaTitle: Hindi Text Breaks BM25, TF-IDF and SQLite Search: the Fix
metaDesc: scikit-learn, bm25s and SQLite FTS5 split Hindi words at vowel signs, and rouge_score drops them. Tested fixes for each, plus a checker script.
h1: Why Python search libraries break Hindi text, and one fix for each
published: 2026-12-26
updated: 2026-12-26
order: 18
group: Engineering
services: llm-application-development, ai-automation
related: json-dumps-unicode-tool-result-tokens, parse-spoken-phone-number-double-triple-hindi, search-that-says-nothing, extraction-accuracy-fresh-samples, voice-agent-tts-text-filter-removes-words
---

Python's `\w` doesn't match Hindi vowel signs, so any tokenizer built on it cuts words apart at every matra. With default settings, scikit-learn and bm25s kept 4 of 33 words whole in a Hindi paragraph, SQLite FTS5 kept 4, and rouge_score kept none. Gujarati, Kannada, Malayalam, Tamil and Telugu got zero. The fix is one setting per library: a token pattern that includes the vowel signs, or two extra categories in FTS5.

## Words kept whole, by library and script

I ran article 1 of the Universal Declaration of Human Rights through each default. A word counts as kept if it comes out as one unbroken token.

^ Words kept whole with default settings. 12 to 45 words per script, Python 3.12, 24 December 2026. bm25s ran with its English stopword list off. Malayalam is articles 3 and 6.
| Script | bm25s 0.3.17 | NLTK 3.10.4 `wordpunct` | rouge_score 0.1.2 | scikit-learn 1.10.0 | SQLite 3.50.4 FTS5 |
|---|---|---|---|---|---|
| Bengali | 4% | 100% | 0% | 4% | 4% |
| Gujarati | 0% | 100% | 0% | 0% | 0% |
| Hindi | 12% | 100% | 0% | 12% | 12% |
| Kannada | 0% | 100% | 0% | 0% | 0% |
| Malayalam | 0% | 100% | 0% | 0% | 0% |
| Punjabi | 9% | 100% | 0% | 9% | 9% |
| Sinhala | 8% | 100% | 0% | 8% | 8% |
| Tamil | 0% | 100% | 0% | 0% | 0% |
| Telugu | 0% | 100% | 0% | 0% | 0% |
| Urdu | 97% | 100% | 0% | 97% | 100% |
| English | 97% | 100% | 100% | 97% | 100% |

With the fixes below, bm25s, scikit-learn and FTS5 all go to 100% in every row.

Urdu is mostly fine because its short vowels usually aren't written. Urdu and English lose 3% in two columns because those patterns drop one-letter words, like the English "a".

You can get the same table for your setup with [indic-tokenizer-check.py](/notes/indic-tokenizer-check.py). It needs only the standard library, tests whatever it finds installed, and takes your own text or your own tokenizer:

```bash run the checker
python indic-tokenizer-check.py                      # everything it can find
python indic-tokenizer-check.py --file my.txt        # your own text
python indic-tokenizer-check.py --tokenizer mod:fn   # your function: str -> list of tokens
```

## Why the words fall apart

किताब (book) looks like three letters. In Unicode it's five characters, and two of them are vowel signs with their own category:

```text what Python sees in किताब
क   Lo   letter KA
ि   Mc   vowel sign I
त   Lo   letter TA
ा   Mc   vowel sign AA
ब   Lo   letter BA
```

Python's docs define `\w` as [whatever `str.isalnum()` accepts, plus the underscore](https://docs.python.org/3/library/re.html). Marks (`Mc` and `Mn`) aren't in there. So `\w+` gives you `क`, `त`, `ब`.

Somebody reported exactly this for Devanagari, the script Hindi uses, [in April 2007](https://bugs.python.org/issue1693050). That one was closed as a duplicate. A [broader report about `\w`](https://github.com/python/cpython/issues/56940) from 2011 is still open, and Python 3.15.2 on my machine still splits हिन्दी into `ह`, `न`, `द`.

What happens next depends on the library:

```diagram The same sentence through three defaults
 मेरी पॉलिसी की किस्त कब कटेगी        ("when will my policy instalment be deducted")
        │
        ├─ \w+           ──► म र प ल स क क स त कब कट ग
        │                    12 pieces, 1 real word
        │
        ├─ \b\w\w+\b     ──► कब कट
        │                    pieces under 2 characters are thrown away
        │
        └─ [^a-z0-9]     ──► (nothing)
                             only ASCII survives
```

FTS5 behaves like the first line, for its own reason: it isn't using Python's regex, but its default token categories are [`L* N* Co`](https://sqlite.org/fts5.html), which also leaves marks out. scikit-learn and bm25s are the second line. rouge_score is the third.

## What it does to your results

Nothing crashes. You just get the wrong answers.

**SQLite matches the wrong word.** I put five sentences in an FTS5 table and searched for केला (banana). It becomes `क` then `ल`, so anything with those two pieces in a row matches:

```text indic-tokenizer-check.py --demo
default: query केला (banana)
    केला मीठा है                    the banana is sweet
    कील दीवार में है                 the nail is in the wall
    काली बिल्ली सो रही है             the black cat is sleeping
    सेब की लाली देखो                look at the red of the apple
fixed: query केला (banana)
    केला मीठा है                    the banana is sweet
```

(I added the English.) The apple matched across two separate words, की and लाली.

**scikit-learn and bm25s lose words completely.** किताब turns into three single letters, all too short, so the query is empty. In scikit-learn every document scored 0, including the one that says किताब. bm25s handed back all three documents with a score of 0, so if you never look at the score, that looks like an answer. They get false matches too: a search for कमल (lotus) also scored कमला, a woman's name.

**rouge_score gives a Hindi sentence 0.0 against itself.** If your Hindi summaries all score zero, check this before you blame the model.

**RapidFuzz calls different words identical.** With `processor=utils.default_process`, केला and कील score 100. Without a processor they score 57.

To see how common this is outside a five-line demo, I ran the [full Hindi declaration](http://efele.net/udhr/d/udhr_hin.txt), without the English header, through the checker with `--file`. It has 2,076 words, 653 of them distinct:

^ Full Hindi text of the declaration. "Same pieces" means the word can't be told apart from at least one other word
| Default | Words kept whole | Distinct words with no token at all | Distinct words with the same pieces as another |
|---|---|---|---|
| bm25s, scikit-learn | 206 of 2,076 | 230 of 653 | 213 of 653 |
| rouge_score | 0 of 2,076 | 653 of 653 | 0 |
| SQLite FTS5 | 232 of 2,076 | 0 | 165 of 653 |

So with the scikit-learn pattern, about two thirds of the vocabulary is either gone or mixed up with something else. This counts tokens. I didn't measure search quality, so I can't tell you how much better your results will get.

## The fix for each library

One pattern does the job for everything that takes a regex. A token starts with a word character, then may continue with anything in the Indic blocks or the two invisible joiners:

```python fixes.py, everything here was run
import re, sqlite3
import bm25s
from rapidfuzz import fuzz, utils
from rouge_score import rouge_scorer
from sklearn.feature_extraction.text import TfidfVectorizer

WORD = r"\w[\w\u0900-\u0963\u0966-\u0DF3\u200C\u200D]*"

docs = ["किताब मेज़ पर है।", "केला मीठा है।"]

# scikit-learn: also works on CountVectorizer
tfidf = TfidfVectorizer(token_pattern=WORD).fit(docs)

# bm25s: use the same pattern for documents and queries
tokens = bm25s.tokenize(docs, token_pattern=WORD)

# rouge_score: pass any object with a tokenize method
class IndicTokenizer:
    def tokenize(self, text):
        return re.findall(WORD, text.lower())

scorer = rouge_scorer.RougeScorer(["rouge1", "rougeL"], tokenizer=IndicTokenizer())

# SQLite FTS5: add the two mark categories and the two joiners, split on the emoji selector
db = sqlite3.connect(":memory:")
db.execute("""CREATE VIRTUAL TABLE docs USING fts5(body,
    tokenize="unicode61 categories 'L* N* Co Mn Mc' tokenchars '\u200c\u200d' separators '\ufe0f'")""")

# RapidFuzz: there's a second processor that keeps marks
fuzz.ratio("केला", "कील", processor=utils.default_process_with_marks)   # 57, was 100
```

Four things in there are easy to get wrong:

- **The gap in the range.** `\u0964` and `\u0965` are the danda and double danda, `।` and `॥`. They're full stops. The obvious range `\u0900-\u097F` includes them, and then है। and है are two different words.
- **`\u200C` and `\u200D`.** These zero-width characters sit inside real words. Without them, the pattern lost 2 of 12 Malayalam words and 1 of 26 Sinhala words.
- **`\uFE0F` in FTS5.** This invisible character comes after emoji like ❤️, and its category is `Mn`. Without the `separators` part, ❤️किताब with no space becomes one token, and a search for किताब misses it.
- **Existing indexes.** A new tokenizer doesn't change tokens you've already stored. Build the index again, and use the same setting for queries. In FTS5 the tokenizer is set when you create the table, so that means a new table.

If your tool takes a function, there's a shorter way: the third-party [`regex`](https://pypi.org/project/regex/) package counts marks as word characters, so `regex.findall(r"\w+", text)` kept 100% in all eleven rows. That's also why NLTK is fine. Its [3.10.4 changelog](https://github.com/nltk/nltk/blob/develop/ChangeLog) says all its patterns now go through that engine, and [an open issue](https://github.com/nltk/nltk/issues/4075) shows 3.9.2 still splitting Hindi. Check your version.

### Two shortcuts that only half work

**FTS5's `ascii` tokenizer** is the other option you'll run into. [A January 2025 comparison](https://audrey.feldroy.com/articles/2025-01-13-SQLite-FTS5-Tokenizers-unicode61-and-ascii) already showed it keeping Hindi words together where the default splits them. It treats every non-ASCII character as part of a word, though, including the danda. कटेगी didn't match a document ending in कटेगी। and "resume" stopped matching "résumé".

**`text.split()`** has the same problem with all punctuation. It's what the [rank_bm25 README](https://github.com/dorianbrown/rank_bm25) shows. In my test, a word at the end of a sentence scored 0 in every document until I swapped in the pattern above. On the Tamil paragraph, split kept 76% of the words.

## Libraries I read but didn't run

These weren't installed here, so this is from their source and docs on 24 December 2026:

^ Default tokenization in the source. "Same as" points to the patterns in the diagram above
| Library | Default | What to change |
|---|---|---|
| FastEmbed 0.10.0, `Qdrant/bm25` | [`\w+`](https://github.com/qdrant/fastembed/blob/v0.10.0/fastembed/sparse/utils/tokenizer.py) after replacing everything outside `[\w\s]` | No tokenizer argument that I could find. [Issue](https://github.com/qdrant/fastembed/issues/886) and [fix](https://github.com/qdrant/fastembed/pull/887) are open |
| gensim 4.4.0, `simple_preprocess` | [`\w` without digits](https://github.com/piskvorky/gensim/blob/4.4.0/gensim/utils.py), 2 to 15 characters | Tokenize yourself and pass lists of tokens |
| Haystack, `InMemoryDocumentStore` | Keeps marks [since 3.6.0](https://github.com/deepset-ai/haystack/releases/tag/v3.6.0), December 2026 | Upgrade. Saved pipelines keep their old regex, so change `bm25_tokenization_regex` in those |
| LangChain community, `BM25Retriever` | [`text.split()`](https://github.com/langchain-ai/langchain-community/blob/main/libs/community/langchain_community/retrievers/bm25.py) | `preprocess_func` |
| LlamaIndex, `BM25Retriever` | [Same as scikit-learn](https://github.com/run-llama/llama_index/blob/main/llama-index-integrations/retrievers/llama-index-retrievers-bm25/llama_index/retrievers/bm25/base.py) | `token_pattern` |
| TorchMetrics 1.9.0, `rouge_score` | [Same as rouge_score](https://github.com/Lightning-AI/torchmetrics/blob/v1.9.0/src/torchmetrics/functional/text/rouge.py) | `normalizer`. Setting only `tokenizer` isn't enough, because the cleanup runs before it |

bm25s has [two](https://github.com/xhluca/bm25s/pull/221) [open](https://github.com/xhluca/bm25s/pull/239) pull requests for this too, so its default may change. Rerun the checker after an upgrade.

## What this doesn't fix

- **Two spellings of the same letter.** क़ can be one code point or two, and they look identical. With the fixed tokenizer they still didn't match, until I ran `unicodedata.normalize("NFC", text)` on both sides.
- **Joiners at the end of a word.** Two of the 12 Malayalam words end in an invisible `\u200C`. The fixed tokenizers keep it, so the same word typed without it doesn't match. My checker ignores joiners at word edges, so the 100% doesn't show this.
- **Accent stripping.** scikit-learn's `strip_accents="unicode"` deletes the virama and the nukta, so हिन्दी becomes हिनदी. Leave it off for Indic text.
- **Urdu with vowel marks.** `WORD` covers Devanagari to Sinhala, not Arabic script. On the full Urdu text it kept 98%. The FTS5 setting and the `regex` package kept all but one of 2,239 words.
- **Thai, Khmer, Burmese.** They don't put spaces between words, so they need a real word segmenter.
- **Grammar.** किताब and किताबें are still two different words. That's a stemming question, and it only makes sense once the words arrive whole.
- **Odia.** The pattern includes its block, but I had no sample text and didn't test it.

The samples are one formal document, 12 to 45 words per script in the first table. Your percentages will move a bit with your text. Use `--file` and see.

## Quick answers

### Does this affect embeddings and vector search?

Not through these patterns. Embedding models come with their own tokenizer, which I didn't test here. If you run hybrid search, the keyword half is the part to check.

### Can I use the FTS5 trigram tokenizer for Hindi?

It indexes every three characters, so it doesn't care about word boundaries. But [queries under three characters match nothing](https://sqlite.org/fts5.html), and कल (yesterday or tomorrow) is two. It found nothing in my test.

### Does the fix change English results?

A little. `WORD` keeps one-letter words like "a" and "I", which scikit-learn and bm25s drop by default. For the old behaviour, change the final `*` to `+`, but then you also lose one-letter Hindi words like न (not).

## Sources

- [Python docs: `re`](https://docs.python.org/3/library/re.html)
- [Python issue 1693050: \w not helpful for non-Roman scripts, 2007](https://bugs.python.org/issue1693050)
- [CPython issue 56940: obsolete sense of \w, 2011](https://github.com/python/cpython/issues/56940)
- [SQLite docs: FTS5 tokenizers](https://sqlite.org/fts5.html)
- [scikit-learn docs: TfidfVectorizer](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)
- [FastEmbed issue 886: Bm25 splits Tamil, Hindi, Sinhala](https://github.com/qdrant/fastembed/issues/886)
- [Haystack 3.6.0 release notes](https://github.com/deepset-ai/haystack/releases/tag/v3.6.0)
- [NLTK issue 4075: \w follows the regex engine](https://github.com/nltk/nltk/issues/4075)
- [RapidFuzz changelog: default_process_with_marks](https://github.com/rapidfuzz/RapidFuzz/blob/main/CHANGELOG.rst)
- [UDHR in XML: the sample texts](http://efele.net/udhr/)
