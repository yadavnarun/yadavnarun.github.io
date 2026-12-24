"""Does your tokenizer keep Hindi, Tamil, Bengali... words whole?

    python indic-tokenizer-check.py                      every tokenizer it can find
    python indic-tokenizer-check.py --file my.txt        same, on your own text (- for stdin)
    python indic-tokenizer-check.py --tokenizer mod:fn   your own function: str -> list of tokens
    python indic-tokenizer-check.py --demo               false matches in SQLite, before and after

Standard library only. If scikit-learn, bm25s, rouge_score, nltk, rapidfuzz or regex are
installed, their defaults get tested too. For each tokenizer you get:
    kept    words that come out as one unbroken token (joiners at the edges are ignored)
    blank   distinct words that produce no token at all, so no query can find them
    twins   distinct words whose tokens are identical to those of a different word
Sample text: Universal Declaration of Human Rights, article 1 (Malayalam: articles 3 and 6),
from the UDHR in XML project, http://efele.net/udhr
"""
import argparse, importlib, re, sqlite3, sys, unicodedata
from collections import Counter, defaultdict
from importlib.metadata import PackageNotFoundError, version

# The fix: start on a word character, then allow the Indic blocks (vowel signs, viramas) and
# the two zero-width joiners. The gap at 0964-0965 is the danda, which is a full stop.
WORD = r"\w[\w\u0900-\u0963\u0966-\u0DF3\u200C\u200D]*"

TEXT = {
 "Hindi": "सभी मनुष्यों को गौरव और अधिकारों के मामले में जन्मजात स्वतन्त्रता और समानता प्राप्त है । उन्हें बुद्धि और अन्तरात्मा की देन प्राप्त है और परस्पर उन्हें भाईचारे के भाव से बर्ताव करना चाहिए ।",
 "Bengali": "সমস্ত মানুষ স্বাধীনভাবে সমান মর্যাদা এবং অধিকার নিয়ে জন্মগ্রহণ করে। তাঁদের বিবেক এবং বুদ্ধি আছে; সুতরাং সকলেরই একে অপরের প্রতি ভ্রাতৃত্বসুলভ মনোভাব নিয়ে আচরণ করা উচিত।",
 "Punjabi": "ਸਾਰਾ ਮਨੁੱਖੀ ਪਰਿਵਾਰ ਆਪਣੀ ਮਹਿਮਾ, ਸ਼ਾਨ ਅਤੇ ਹੱਕਾਂ ਦੇ ਪੱਖੋਂ ਜਨਮ ਤੋਂ ਹੀ ਆਜ਼ਾਦ ਹੈ ਅਤੇ ਸੁਤੇ ਸਿੱਧ ਸਾਰੇ ਲੋਕ ਬਰਾਬਰ ਹਨ । ਉਨ੍ਹਾਂ ਸਭਨਾ ਨੂੰ ਤਰਕ ਅਤੇ ਜ਼ਮੀਰ ਦੀ ਸੌਗਾਤ ਮਿਲੀ ਹੋਈ ਹੈ ਅਤੇ ਉਨ੍ਹਾਂ ਨੂੰ ਭਰਾਤਰੀਭਾਵ ਦੀ ਭਾਵਨਾ ਰਖਦਿਆਂ ਆਪਸ ਵਿਚ ਵਿਚਰਣਾ ਚਾਹੀਦਾ ਹੈ ।",
 "Gujarati": "પ્રતિષ્ઠા અને અધિકારોની દૃષ્ટિએ સર્વ માનવો જન્મથી સ્વતંત્ર અને સમાન હોય છે. તેમનામાં વિચારશક્તિ અને અંતઃકરણ હોય છે અને તેમણે પરસ્પર બંધુત્વની ભાવનાથી વર્તવું જોઇએ.",
 "Tamil": "மனிதப் பிறிவியினர் சகலரும் சுதந்திரமாகவே பிறக்கின்றனர்; அவர்கள் மதிப்பிலும், உரிமைகளிலும் சமமானவர்கள், அவர்கள் நியாயத்தையும் மனச்சாட்சியையும் இயற்பண்பாகப் பெற்றவர்கள். அவர்கள் ஒருவருடனொருவர் சகோதர உணர்வுப் பாங்கில் நடந்துகொள்ளல் வேண்டும்.",
 "Telugu": "ప్రతిపత్తిస్వత్వముల విషయమున మానవులెల్లరును జన్మతః స్వతంత్రులును సమానులును నగుదురు. వారు వివేచన-అంతఃకరణ సంపన్నులగుటచే పరస్పరము భ్రాతృభావముతో వర్తింపవలయును.",
 "Kannada": "ಎಲ್ಲಾ ಮಾನವರೂ ಸ್ವತಂತ್ರರಾಗಿಯೇ ಜನಿಸಿದ್ದಾರೆ. ಹಾಗೂ ಘನತೆ ಮತ್ತು ಹಕ್ಕುಗಳಲ್ಲಿ ಸಮಾನರಾಗಿದ್ದಾರೆ. ವಿವೇಕ ಮತ್ತು ಅಂತಃಕರಣಗಳನ್ನು ಪಡೆದವರಾದ್ದರಿಂದ ಅವರು ಪರಸ್ಪರ ಸಹೋದರ ಭಾವದಿಂದ ವರ್ತಿಸಬೇಕು.",
 "Malayalam": "സ്വയരക്ഷാബോധത്തോടും സ്വാതന്ത്ര്യത്തോടും കൂടി ജീവിക്കുവാന്‍ ഏതൊരാള്‍ക്കും അധികാരമുണ്ട്‌. നിയമദൃഷ്ട്യാ ഏതൊരാള്‍ക്കും ഏതൊരു സ്ഥലത്തും അംഗീകരണത്തിനു അവകാശമുണ്ട്‌.",
 "Sinhala": "සියලු මනුෂ්‍යයෝ නිදහස්ව උපත ලබා ඇත. ගරුත්වයෙන් හා අයිතිවාසිකම්වලින් සමාන වෙති. යුක්ති අයුක්ති පිළිබඳ හැඟීමෙන් හා හෘදය සාක්ෂියෙන් යුත් ඔවුන්, ඔවුනොවුන්ට සැළකිය යුත්තේ සහෝදරත්වය පිළිබඳ හැඟීමෙනි.",
 "Urdu": "تمام انسان آزاد اور حقوق و عزت کے اعتبار سے برابر پیدا ہوئے ہیں۔ انہیں ضمیر اور عقل ودیعت ہوئی ہے۔ اس لئے انہیں ایک دوسرے کے ساتھ بھائی چارے کا سلوک کرنا چاہیئے۔",
 "English": "All human beings are born free and equal in dignity and rights. They are endowed with reason and conscience and should act towards one another in a spirit of brotherhood.",
}

def fts5(options):
    """Tokens exactly as SQLite's full-text index stores them."""
    def tokens(text):
        db = sqlite3.connect(":memory:")
        db.execute(f'CREATE VIRTUAL TABLE t USING fts5(x, tokenize="{options}")')
        db.execute("CREATE VIRTUAL TABLE v USING fts5vocab(t, instance)")
        db.execute("INSERT INTO t VALUES (?)", (text,))
        out = [r[0] for r in db.execute("SELECT term FROM v ORDER BY offset")]
        db.close()
        return out
    return tokens

FTS5_FIX = "unicode61 categories 'L* N* Co Mn Mc' tokenchars '\u200c\u200d' separators '\ufe0f'"  # fe0f: emoji selector

def find_tokenizers():
    pattern = lambda p: lambda text: re.findall(p, text.lower())
    lite = f"SQLite {sqlite3.sqlite_version} FTS5"
    yield r"re  \w+", pattern(r"\w+")
    yield "str.split()", lambda text: text.lower().split()
    yield f"{lite} unicode61 (default)", fts5("unicode61")
    yield f"{lite} ascii", fts5("ascii")
    yield f"{lite} FIXED", fts5(FTS5_FIX)
    yield "re  WORD (the fix)", pattern(WORD)
    def optional(package, build):
        try:
            return [(f"{package} {version(package)}{name}", fn) for name, fn in build()]
        except (ImportError, PackageNotFoundError):
            return []
    def sklearn():
        from sklearn.feature_extraction.text import TfidfVectorizer as V
        return [("", V().build_analyzer()), (" FIXED", V(token_pattern=WORD).build_analyzer())]
    def bm25s():
        from bm25s import tokenize
        run = lambda **kw: lambda t: tokenize(t, return_ids=False, show_progress=False, **kw)[0]
        return [("", run(stopwords=None)), (" FIXED", run(stopwords=None, token_pattern=WORD))]
    def rouge():
        from rouge_score.tokenizers import DefaultTokenizer
        return [("", DefaultTokenizer().tokenize)]          # fix: pass your own tokenizer object
    def nltk():
        from nltk.tokenize import wordpunct_tokenize
        return [(" wordpunct", lambda t: wordpunct_tokenize(t.lower()))]
    def rapidfuzz():
        from rapidfuzz import utils
        rows = [(" default_process", lambda t: utils.default_process(t).split())]
        if hasattr(utils, "default_process_with_marks"):
            rows.append((" ..._with_marks", lambda t: utils.default_process_with_marks(t).split()))
        return rows
    def regex():
        import regex
        return [(r" \w+", lambda t: regex.findall(r"\w+", t.lower()))]
    for package, build in [("scikit-learn", sklearn), ("bm25s", bm25s), ("rouge_score", rouge),
                           ("nltk", nltk), ("rapidfuzz", rapidfuzz), ("regex", regex)]:
        yield from optional(package, build)

JOINERS = "\u200c\u200d"

def real_words(text):
    """The answer key: cut at spaces, punctuation and symbols, and nowhere else."""
    spaced = "".join(" " if unicodedata.category(c)[0] in "PSZ" else c for c in text.lower())
    return [w for w in (x.strip(JOINERS) for x in spaced.split()) if w]

def check(tokenize, text):
    words = real_words(text)
    tokens = [t.strip(JOINERS).lower() for t in tokenize(text)]
    kept = sum((Counter(words) & Counter(tokens)).values())
    groups, blank = defaultdict(set), 0
    for word in set(words):
        key = tuple(t.strip(JOINERS) for t in tokenize(word))
        if key:
            groups[key].add(word)
        else:
            blank += 1
    twins = sum(len(g) for g in groups.values() if len(g) > 1)
    return kept, len(words), blank, twins, len(set(words))

DOCS = ["केला मीठा है",              # the banana is sweet
        "कील दीवार में है",           # the nail is in the wall
        "काली बिल्ली सो रही है",       # the black cat is sleeping
        "सेब की लाली देखो",           # look at the red of the apple
        "किताब मेज़ पर है"]            # the book is on the table

def demo():
    for name, options in [("default", "unicode61"), ("fixed", FTS5_FIX)]:
        db = sqlite3.connect(":memory:")
        db.execute(f'CREATE VIRTUAL TABLE docs USING fts5(body, tokenize="{options}")')
        db.executemany("INSERT INTO docs VALUES (?)", [(d,) for d in DOCS])
        hits = db.execute("SELECT body FROM docs WHERE docs MATCH ? ORDER BY rowid", ('"केला"',))
        print(f"{name}: query केला (banana)")
        for (body,) in hits:
            print("   ", body)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file"), ap.add_argument("--tokenizer")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo:
        return demo()
    if args.file:
        raw = sys.stdin.buffer.read() if args.file == "-" else open(args.file, "rb").read()
        texts = {"your text": raw.decode("utf-8")}
    else:
        texts = TEXT
    if args.tokenizer:
        sys.path.insert(0, "")
        module, _, name = args.tokenizer.partition(":")
        tools = [(args.tokenizer, getattr(importlib.import_module(module), name))]
    else:
        tools = list(find_tokenizers())
    print(f"Python {sys.version.split()[0]}\n")
    print(f"{'words kept whole, %':<42}" + "".join(f"{s[:9]:>10}" for s in texts))
    results = [(name, [check(fn, t) for t in texts.values()]) for name, fn in tools]
    for name, row in results:
        print(f"{name:<42}" + "".join(f"{100 * r[0] / max(r[1], 1):>9.0f}%" for r in row))
    first = next(iter(texts))
    print(f"\n{first}: {results[0][1][0][1]} words, {results[0][1][0][4]} distinct")
    print(f"{'':<42}{'kept':>8}{'blank':>8}{'twins':>8}")
    for name, row in results:
        kept, _, blank, twins, _ = row[0]
        print(f"{name:<42}{kept:>8}{blank:>8}{twins:>8}")

if __name__ == "__main__":
    main()
