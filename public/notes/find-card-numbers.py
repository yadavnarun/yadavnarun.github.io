"""Find card numbers that leaked into transcripts, logs or exports.

    python3 find-card-numbers.py transcripts/*.txt

Prints the file, the line and the last four digits only, never the full number.
Catches digits, digits split by spaces or dashes, and digits spelled out in English.
A hit means card data got somewhere it shouldn't. No hits doesn't prove you're clean.
From https://narun.in/notes/ai-voice-agent-card-payments (MIT licence)
"""
import re
import sys

WORDS = dict(zip("zero one two three four five six seven eight nine oh".split(), "01234567890"))
SPOKEN = re.compile(r"\b(?:(double|triple)[\s,.-]+)?(" + "|".join(WORDS) + r")\b", re.I)
# 14 or more digits with nothing but spaces, commas, dots or dashes between them
RUN = re.compile(r"\d(?:[\s,.-]*\d){13,}")


def luhn(digits):
    """The checksum every real card number passes."""
    total = 0
    for i, d in enumerate(map(int, reversed(digits))):
        d = d * 2 if i % 2 else d
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def card_length(digits):
    """How long a card starting with these digits should be, or 0 if none does."""
    if digits[:2] in ("34", "37"):
        return 15  # American Express
    if digits[:2] in ("30", "36", "38"):
        return 14  # Diners Club
    return 16 if digits[0] in "24568" else 0  # Visa, Mastercard, RuPay, Discover


def find_cards(text):
    """Return the last four digits of every likely card number in the text."""
    repeat = {"double": 2, "triple": 3}
    text = SPOKEN.sub(lambda m: WORDS[m[2].lower()] * repeat.get((m[1] or "").lower(), 1), text)
    found = []
    for run in RUN.findall(text):
        digits = re.sub(r"\D", "", run)
        start = 0
        while start < len(digits):
            size = card_length(digits[start:])
            card = digits[start:start + size]
            if size and len(card) == size and luhn(card):
                found.append(card[-4:])
                start += size
            else:
                start += 1
    return found


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    hits = 0
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8", errors="replace") as f:
            for number, line in enumerate(f, 1):
                for last4 in find_cards(line):
                    hits += 1
                    print(f"{path}:{number}: card ending {last4}")
    print(f"{hits} possible card numbers")
    sys.exit(1 if hits else 0)
