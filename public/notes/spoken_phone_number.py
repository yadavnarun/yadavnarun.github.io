"""Turn spoken digits in a transcript into a phone number, or say "ask again".

English and Hindi (Devanagari or Latin script): double/triple, oh, tens,
hundreds, thousands, and words mixed with numerals. Python 3.9+, stdlib only.

  python3 spoken_phone_number.py UK "oh double seven double oh nine hundred one two three"
  python3 spoken_phone_number.py --test spoken-phone-fixtures.csv
  python3 spoken_phone_number.py --damage spoken-phone-fixtures.csv
"""
import csv, re, sys, unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

# What a complete number looks like. Swap in the plan for your own callers.
PLANS = {
    "UK": r"(0|\+?44)[1-9]\d{9}",
    "US": r"(\+?1)?[2-9]\d\d[2-9]\d{6}",
    "IN": r"(\+?91|0)?[6-9]\d{9}",
    "ANY": r"\+?\d{7,15}",
}


def norm(s):
    """Lower case, one spelling per Hindi word: no nukta, one nasal sign."""
    s = unicodedata.normalize("NFD", s.lower()).replace("\u093c", "").replace("ँ", "ं")
    s = re.sub("[\u200b-\u200d]", "", s).replace("’", "'").replace("छ:", "छः")
    return re.sub(r"\d", lambda m: str(int(m[0])), s)  # ७ -> 7


def table(text, start=0):
    return {norm(w): n for n, ws in enumerate(text.split(), start) for w in ws.split("/")}


# One word per value, spelling variants joined with "/".
DIGIT = {
    **table("zero/oh/o/nought/naught/nil one two three four five six seven eight nine"),
    **table("शून्य/ज़ीरो/जीरो/ओ एक/वन दो/टू तीन/थ्री चार/फोर/फ़ोर पाँच/पांच/पाच/फाइव छह/छः/छ/छे/सिक्स सात/सेवन आठ/एट नौ/नाइन"),
    **table("shunya/shoonya/sunya/jiro/jeero ek do teen/tin char/chaar paanch/panch/paach "
            "chhe/chhah/chah/chhai/che saat aath/aat nau"),
    "won": 1, "to": 2, "too": 2, "for": 4, "ate": 8,  # what a recogniser writes for a digit
}
TEENS = {
    **table("ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen", 10),
    **table("""दस ग्यारह बारह तेरह चौदह पंद्रह/पन्द्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस/बाइस तेईस/तेइस
      चौबीस पच्चीस छब्बीस सत्ताईस/सत्ताइस अट्ठाईस/अट्ठाइस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस
      अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस चौवालीस/चवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास
      इक्यावन बावन तिरपन/तिरेपन चौवन पचपन छप्पन सत्तावन अट्ठावन/अठावन उनसठ साठ इकसठ बासठ तिरसठ/तिरेसठ चौंसठ
      पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर
      उनासी/उन्यासी अस्सी इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी/सतासी अट्ठासी/अठासी नवासी नब्बे
      इक्यानवे/इक्यानबे बानवे/बानबे तिरानवे/तिरानबे चौरानवे/चौरानबे पचानवे/पंचानवे/पंचानबे छियानवे/छियानबे
      सत्तानवे/सत्तानबे/सतानवे अट्ठानवे/अट्ठानबे/अठानवे निन्यानवे/निन्यानबे""", 10),
    **table("""das gyarah barah terah chaudah pandrah solah satrah atharah unnees bees ikkees baees/bais
      teis chaubees pachees/pachchees chhabbees sattais atthais untees tees ikattis/iktees battees taintees
      chauntees paintees chhattees saintees adtees untalees chalees iktalees bayalees taintalees chauvalees
      paintalees chhiyalees saintalees adtalees unchaas pachaas/pachas ikyavan bavan tirpan chauvan pachpan
      chhappan sattavan atthavan unsath saath/sath iksath basath tirsath chaunsath painsath chhiyasath
      sadsath adsath unhattar sattar ikhattar bahattar tihattar chauhattar pachhattar chhihattar sathattar
      athhattar unasi assi ikyasi bayasi tirasi chaurasi pachasi chhiyasi sattasi atthasi navasi nabbe
      ikyanve banve tiranve chauranve pachanve chhiyanve sattanve atthanve ninyanve""", 10),
}
TENS = {w: 10 * n for w, n in table("twenty thirty forty/fourty fifty sixty seventy eighty ninety", 2).items()}
REPEAT = {norm(w): n for n, ws in {2: "double डबल", 3: "triple treble tripal ट्रिपल", 4: "quadruple"}.items()
          for w in ws.split()}
SCALE = {norm(w): n for n, ws in {100: "hundred sau सौ हंड्रेड", 1000: "thousand hazaar hazar हज़ार"}.items()
         for w in ws.split()}
PLUS = {"+", "plus", norm("प्लस")}
FILLER = set(map(norm, "um uh er erm hmm and then dash hyphen like aur phir और फिर".split()))
# Said after a digit, these mean the digits so far can't be trusted.
STOP = set(map(norm, """sorry wait actually scratch correction mean no not nahi nahin galat matlab extension ext
    times baar lakh crore million सॉरी नहीं गलत मतलब बार लाख करोड़ एक्सटेंशन""".split()))
# Real words that sound like digits. At the edge of a number they may be just words.
EDGE = set(map(norm, "to too for won ate oh o do दो".split()))


@dataclass
class Result:
    status: str          # "ok" or "ask"
    number: str = ""     # digits, with a leading + if the caller said "plus"
    reason: str = ""     # why to ask again
    inferred: bool = False  # True: other readings existed, only this one fits the plan


def readings(run):
    """Every digit string this run of tokens could mean."""
    run = [t for t in run if t not in FILLER]

    def small(i):  # a value from 1 to 99, and where it ends
        t = run[i] if i < len(run) else ""
        unit = DIGIT.get(run[i + 1], 0) if i + 1 < len(run) else 0
        if t in TENS:
            return (TENS[t] + unit, i + 2) if unit else (TENS[t], i + 1)
        v = int(t) if t.isdigit() and len(t) < 3 else DIGIT.get(t, TEENS.get(t, 0))
        return (v, i + 1) if v else None

    def scaled(i, scale):  # "nine hundred" -> 900, "nine hundred one" -> 900 or 901
        heads = scaled(i, 100) if scale == 1000 else []
        heads += [small(i)] if small(i) else []
        out = []
        for v, j in heads:
            if j < len(run) and SCALE.get(run[j]) == scale:
                out.append((v * scale, j + 1))
                rest = scaled(j + 1, 100) if scale == 1000 else []
                rest += [small(j + 1)] if small(j + 1) else []
                out += [(v * scale + w, k) for w, k in rest]
        return out

    @lru_cache(None)
    def walk(i):
        if i == len(run):
            return {""}
        t, steps = run[i], []
        if t in PLUS and i == 0:
            steps = [("+", 1)]
        elif t in REPEAT:  # only a single digit can be doubled
            n = run[i + 1] if i + 1 < len(run) else ""
            d = str(DIGIT.get(n, n))
            steps = [(d * REPEAT[t], i + 2)] if re.fullmatch(r"\d", d) else []
        else:
            steps = [(str(v), j) for v, j in scaled(i, 100) + scaled(i, 1000)]
            if t.isdigit():
                steps.append((t, i + 1))
            elif t in DIGIT:
                steps.append((str(DIGIT[t]), i + 1))
            elif small(i):
                steps.append((str(small(i)[0]), small(i)[1]))
        return {s + rest for s, j in steps for rest in walk(j)}

    return walk(0)


def parse(text, plan="UK"):
    fits = re.compile(PLANS[plan]).fullmatch
    tokens = re.findall(r"\+|\d+|[a-z']+|[\u0900-\u0963\u0966-\u097f]+", norm(text))
    number_word = lambda t: t.isdigit() or any(t in d for d in (DIGIT, TEENS, TENS, REPEAT, SCALE, PLUS))
    runs, run, seen = [], [], False
    for t in tokens + ["<end>"]:
        if number_word(t) or (t in FILLER and run):
            run.append(t)
            seen = seen or t not in EDGE and t not in REPEAT
            continue
        if run:
            runs.append(run)
            run = []
        if seen and t in STOP:
            return Result("ask", reason="correction or extra")
    found, inferred, longest = set(), False, 0
    for run in runs:
        if len(run) > 40:  # no phone number needs this many words, and the readings pile up
            return Result("ask", reason="too many number words")
        whole = readings(run)
        good = set(filter(fits, whole))
        if not good:  # "it's for two one two ..." -> try without the "for"
            trims = [run[1:]] * (run[0] in EDGE) + [run[:-1]] * (run[-1] in EDGE)
            good = {r for t in trims for r in readings(t) if fits(r)}
            inferred |= bool(good)
        inferred |= bool(good) and len(whole) > 1
        if not good:
            longest = max([longest, *(len(r.strip("+")) for r in whole)])
        found |= good
    if len(found) > 1:
        return Result("ask", reason="two possible numbers")
    if not found:
        return Result("ask", reason="incomplete number" if longest > 2 else "no number")
    if longest > 2:  # digits left over that belong to nothing
        return Result("ask", reason="extra digits")
    return Result("ok", found.pop(), inferred=inferred)


WORDS = {"en": "zero one two three four five six seven eight nine".split(),
         "hi": "शून्य एक दो तीन चार पाँच छह सात आठ नौ".split()}


def read_back(result, lang="en"):
    """What the agent says next. Built from the parsed digits, never from the transcript."""
    if result.status == "ask":
        return {"en": "Sorry, I didn't get all of that. Could you give me the number again, one digit at a time?",
                "hi": "माफ़ कीजिए, नंबर पूरा समझ नहीं आया। क्या आप एक-एक अंक करके दोबारा बताएँगे?"}[lang]
    d = result.number.lstrip("+")
    shape = {10: "3 3 4", 11: "1 3 3 4" if d[0] == "1" else "5 3 3", 12: "2 4 3 3"}.get(len(d), "3 3 3 3 3")
    groups, digits = [], iter(d)
    for size in map(int, shape.split()):
        groups.append(" ".join(WORDS[lang][int(c)] for _, c in zip(range(size), digits)))
    said = ", ".join(filter(None, groups))
    if "+" in result.number:
        said = {"en": "plus ", "hi": "प्लस "}[lang] + said
    slow = {"en": "Let me check that carefully. ", "hi": "ध्यान से जाँच लेते हैं। "}[lang] * result.inferred
    return slow + {"en": f"I have {said}. Is every digit right?", "hi": f"मैंने लिखा है: {said}। क्या हर अंक सही है?"}[lang]


def test(path):
    score, misses = {}, []
    for row in csv.DictReader(open(path, encoding="utf-8")):
        r = parse(row["text"], row["plan"])
        got, want = r.number or "ASK", row["expected"]
        kind = "correct" if got == want else "asked, but it was readable" if got == "ASK" else "WRONG NUMBER"
        score.setdefault(row["set"], Counter())[kind] += 1
        if got != want:
            misses.append(f"  {row['id']} {kind}: {row['text']}")
    for name, c in score.items():
        print(f"{name}: {sum(c.values())} phrases, " + ", ".join(f"{n} {k}" for k, n in c.most_common()))
    print("\n".join(misses))


def same(a, b):
    """Same number, with or without the country code?"""
    a, b = (re.sub(r"^44(?=\d{10}$)", "0", re.sub(r"^1(?=\d{10}$)", "", n.strip("+"))) for n in (a, b))
    return a == b


def damage(path):
    """Lose or repeat one word of every readable phrase, the way a bad line does."""
    rows = [r for r in csv.DictReader(open(path, encoding="utf-8")) if r["expected"] != "ASK"]
    for label, plan in (("with the plan", None), ("any 7 to 15 digits", "ANY")):
        for how, copies in (("one word lost", 0), ("one word repeated", 2)):
            c = Counter()
            for row in rows:
                w = row["text"].split()
                for i in range(len(w)):
                    r = parse(" ".join(w[:i] + [w[i]] * copies + w[i + 1:]), plan or row["plan"])
                    c["asked again" if not r.number else "still correct" if same(r.number, row["expected"]) else
                      "WRONG but marked inferred" if r.inferred else "WRONG NUMBER"] += 1
            print(f"{how}, {label}: {sum(c.values())} phrases, " + ", ".join(f"{n} {k}" for k, n in c.most_common()))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    if sys.argv[1] in ("--test", "--damage"):
        {"--test": test, "--damage": damage}[sys.argv[1]](sys.argv[2])
    else:
        result = parse(sys.argv[2], sys.argv[1])
        print(result)
        print(read_back(result))
