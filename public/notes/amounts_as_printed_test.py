#!/usr/bin/env python3
"""Tests for amounts_as_printed.py. Run: python3 amounts_as_printed_test.py   (both files in one folder)"""
import json
import os
import subprocess
import sys
from decimal import Decimal as D

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from amounts_as_printed import read_invoice, readings  # noqa: E402

NARROW, CURLY = "\u202f", "\u2019"
ONE = {     # printed text -> every value it can have
    "1.250": {"1.25", "1250"}, "1,250": {"1.25", "1250"}, "999.999": {"999.999", "999999"},
    "1250": {"1250"}, "12.50": {"12.5"}, "12,5": {"12.5"}, "1.2500": {"1.25"}, "0.125": {"0.125"}, "0,125": {"0.125"},
    ".75": {"0.75"}, "1.250,00": {"1250"}, "1,250.00": {"1250"}, "1.250,375": {"1250.375"}, "1250.375": {"1250.375"},
    "1.250.000": {"1250000"}, "1,00,000": {"100000"}, "12,34,567.89": {"1234567.89"}, "1,00,000.50": {"100000.5"},
    f"1{NARROW}250": {"1250"}, f"1{NARROW}250,00": {"1250"}, "1 250,375": {"1250.375"}, "48\u00a0900,50": {"48900.5"},
    f"1{CURLY}250.50": {"1250.5"}, "1'250": {"1250"}, "1'250.-": {"1250"}, "1.250,-": {"1250"}, "1.250,--": {"1250"},
    "-1.250,00": {"-1250"}, "1.250,00-": {"-1250"}, "(12.50)": {"-12.5"}, "\u221212,50": {"-12.5"},
    "€ 1.250,00": {"1250"}, "1.250,00 €": {"1250"}, "EUR1.250,00": {"1250"}, "Rs. 1,00,000": {"100000"},
    "US$ 1,250.00": {"1250"}, "1.250 kr.": {"1.25", "1250"}, "19 %": {"19"}, "7,7%": {"7.7"}, "12 kg": {"12"},
}
BAD = ["", " ", "abc", ".", ",", "-", "1.25.0", "1,25,0", "12.50.00", "1.250,00,00", "1..250", "1 25", "1.250.00", "1e3",
       "12-50", "1,250.00.1", "１２", "١٢", "1/2", "three", "1" * 31, "NaN", "Infinity"]


def inv(lines, currency=None, **rest):
    keys = ("quantity", "unit_price", "total")
    return {"currency": currency, "lines": [dict(zip(keys, line)) for line in lines], **rest}


INVOICES = [    # name, invoice, status, expected values
    ("shape: cents elsewhere", inv([("2", "1.250", "2.500,00")]), "settled", {"line 1 unit_price": "1250"}),
    ("shape: three-decimal price", inv([("40", "1,250", "50,00")]), "settled", {"line 1 unit_price": "1.250"}),
    ("shape: space already groups", inv([("40", "1,250", "50"), ("1", "12 500", "12 500")]), "settled", {"line 1 unit_price": "1.250"}),
    ("sums: tax under 1.000", inv([("2", "1.250", "2.500")], subtotal="2.500", tax_rate="19", tax="475", total="2.975"),
     "settled", {"total": "2975"}),
    ("nothing to go on", inv([("2", "1.250", "2.500")]), "ambiguous", None),
    ("quantity 1", inv([("1", "1.250", "1.250")], subtotal="1.250", total="1.250"), "ambiguous", None),
    ("quantity 1.000", inv([("1.000", "1.250", "1.250")]), "ambiguous", None),
    ("quantity 1.000 in EUR", inv([("1.000", "1.250", "1.250")], "EUR"), "settled", {"line 1 quantity": "1.000", "line 1 total": "1250"}),
    ("EUR", inv([("2", "1.250", "2.500")], "EUR"), "settled", {"line 1 total": "2500"}),
    ("JPY", inv([("2", "1,250", "2,500")], "JPY"), "settled", {"line 1 total": "2500"}),
    ("KWD", inv([("2", "1.250", "2.500")], "KWD"), "ambiguous", None),
    ("IQD, ISO and CLDR disagree", inv([("2", "1.250", "2.500")], "IQD"), "ambiguous", None),
    ("only a total", {"total": "1.250"}, "ambiguous", None),
    ("marks clash", inv([("1", "12,50", "12.50")]), "conflict", None),
    ("sums fit nowhere", inv([("3", "1.250", "9.750")], "EUR"), "conflict", None),
    ("discount line", inv([("2", "1.250", "2.500"), ("1", "-500", "-500")], subtotal="2.000"), "settled", {"subtotal": "2000"}),
    ("Indian", inv([("4", "25,000", "1,00,000")], "INR"), "settled", {"line 1 unit_price": "25000"}),
    ("rate in the other style, EUR", inv([("2", "1.250", "2.500")], "EUR", subtotal="2.500", tax_rate="80.0 %", tax="2.000", total="4.500"),
     "settled", {"total": "4500", "tax_rate": "80.0"}),
    ("rate in the other style, no currency", inv([("2", "1.250", "2.500")], subtotal="2.500", tax_rate="80.0 %", tax="2.000", total="4.500"),
     "ambiguous", None),
    ("a million has two marks", inv([("800", "1.250", "1.000.000")]), "settled", {"line 1 unit_price": "1250"}),
]


def main():
    n = 0
    for text, want in ONE.items():
        got = {v for v, _, _ in readings(text).values()}
        assert got == {D(w) for w in want}, (text, got)
        n += 1
    for text in BAD:
        try:
            raise AssertionError((text, readings(text)))
        except ValueError:
            n += 1
    for name, invoice, status, want in INVOICES:
        r = read_invoice(invoice)
        assert r["status"] == status, (name, r)
        assert all(r["values"][k] == v for k, v in (want or {}).items()), (name, r)
        n += 1

    def run(text, *flags):
        return subprocess.run([sys.executable, os.path.join(HERE, "amounts_as_printed.py"), "-", *flags],
                              input=text, capture_output=True, text=True, timeout=30)

    good = json.dumps(INVOICES[8][1])
    line = {"quantity": "1", "unit_price": "1.250", "total": "1.250"}
    for text, flags, code in ((good, (), 0), (good, ("--no-currency",), 1), ("{", (), 2), ("[]", (), 2), ("{}", (), 2),
                              ("[" * 100000, (), 2), ('{"total": 1.250}', (), 2), ('{"total": ["1"]}', (), 2),
                              ('{"lines": "abc"}', (), 2), ('{"lines": [1]}', (), 2), ('{"lines": null, "total": "1"}', (), 0),
                              (json.dumps({"total": "1" * 1000000}), (), 2), ("9" * 2000005, (), 2),
                              (json.dumps({"lines": [line] * 1000}), (), 1), (json.dumps({"lines": [line] * 1001}), (), 2)):
        p = run(text, *flags)
        assert p.returncode == code and "Traceback" not in p.stderr, (text[:60], p.returncode, p.stderr[-300:])
        n += 1
    print(f"{n} checks passed")


if __name__ == "__main__":
    main()
