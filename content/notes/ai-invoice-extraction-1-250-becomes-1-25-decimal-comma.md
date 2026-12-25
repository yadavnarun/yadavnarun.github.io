---
name: 1.250 became 1.25
kind: Debugging
short: 1.250 means 1,250 on a German invoice and 1.25 on a US one. What number parsers do with it, how often the sums on the invoice settle it, and a script that says when it can't tell.
metaTitle: AI Invoice Extraction Turns 1.250 Into 1.25: Why and Fix
metaDesc: Why amounts come out 1,000 times too small or too big, what Python and JavaScript parsers do with 1.250, and a script that checks the sums or says unclear.
h1: Why does AI invoice extraction turn 1.250 into 1.25?
published: 2026-12-26
updated: 2026-12-26
order: 94
group: Engineering
services: llm-application-development, ai-automation
related: ai-agent-swaps-day-and-month-03-04-date-format, 98-percent-field-accuracy-how-many-documents-need-review, ai-misreads-small-print-scanned-invoice-dpi-after-resizing
---

Because 1.250 is two numbers. A German invoice means 1,250, a US one means 1.25, and something in your pipeline picks one without telling you. Python's `float()` and JavaScript's `Number()` always pick 1.25. No parser can know from that text alone. The fix: have the model return each amount exactly as printed plus the currency, choose the decimal mark from the whole invoice, check the sums, and send what's still open to a person.

I tested the code after the model. No model and no OCR ran here, and all amounts and invoices are made up.

## What parsers do with it

I took 16 values and wrote each one in six styles: German `1.250,00`, French `1 250,00` (with the narrow no-break space), Swiss `1’250.00`, Indian `1,00,000.00`, US `1,250.00` and plain `1250.00`. Some have cents, some are printed without decimals, some have three decimals. That's 96 amounts.

^ 96 made-up amounts per row. Wrong means a number came back, no error, and it's not the right one. Alphabetical, not a ranking
| Parser | Setting | Right | Silently wrong | Rejected | 1.250 | 1.250,00 |
|---|---|---|---|---|---|---|
| Babel 2.16.0 | `de_CH` | 48 | 3 | 45 | 1.250 | rejected |
| Babel | `de_DE` | 31 | **41** | 24 | 1250 | 1250.00 |
| Babel | `de_DE`, strict | 31 | 13 | 52 | 1250 | 1250.00 |
| Babel | `en_IN` or `en_US` | 57 | **19** | 20 | 1.250 | 1.25 |
| Babel | `en_IN` or `en_US`, strict | 53 | 7 | 36 | 1.250 | rejected |
| Babel | `fr_FR` | 60 | 8 | 28 | 1.250 | rejected |
| compromise 14.22.0 | `numbers()` | 57 | **19** | 20 | 1.25 | 1.25 |
| JavaScript | `Number()`, `JSON.parse` | 39 | 3 | 54 | 1.25 | rejected |
| JavaScript | `parseFloat()` | 41 | **55** | 0 | 1.25 | 1.25 |
| JavaScript | commas removed, then `parseFloat()` | 57 | **39** | 0 | 1.25 | 1.25 |
| json_repair 0.63.5 | amount as a JSON number | 39 | **21** | 36 | 1.25 | a string |
| Pydantic 2.14.4 | `float` or `Decimal` | 39 | 3 | 54 | 1.25 | rejected |
| Pydantic | `float`, strict, amount as a string | 0 | 0 | 96 | rejected | rejected |
| Python | `float()`, `Decimal()`, `json.loads` | 39 | 3 | 54 | 1.25 | rejected |
| Python | commas removed, then `float()` | 57 | **19** | 20 | 1.25 | 1.25 |
| Sugar 2.0.6 | `toNumber()` | 57 | **39** | 0 | 1.25 | 1.25 |
| Zod 4.6.7 | `z.coerce.number()` | 39 | 3 | 54 | 1.25 | rejected |
| Zod | `z.number()`, amount as a string | 0 | 0 | 96 | rejected | rejected |

`fr_FR` and `de_CH` gave the same counts with and without strict mode.

- **The plain parsers aren't the worst.** They refuse most of what they don't know. The 3 they get wrong are `1.250`, `48.900` and `100.000`, and those are the ones that hurt.
- **"Just remove the commas" is worse.** `12,50` turns into 1250, a hundred times too much. `parseFloat` [stops at the first character it can't use](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/parseFloat) and keeps what it has, so `1,250.00` is 1.
- **Babel is right when you know the style.** With the matching locale it got 16 of 16, in all five locales. With the wrong one, strict mode still let 3 to 13 through.
- **A better type doesn't help.** `Decimal("1.250")` is exact, and exactly wrong.

Other tools guess the other way. The source of [price-parser](https://github.com/scrapinghub/price-parser/blob/master/price_parser/parser.py), which I read and didn't run, treats three digits after the mark as "likely to be a thousand separator". Then a fuel price of 1.259 is 1259.

Two of the texts in my list, `1.250` and `1,250`, stand for two different values each. Any rule that always answers gets some of them wrong.

**Don't ask the model for a number.** JSON numbers [only know the decimal point](https://www.rfc-editor.org/rfc/rfc8259#section-6) and have no thousands separator. If your schema says `"type": "number"`, the model has to choose, and you never see what was printed.

## Can the sums settle it?

Often, but there's a hole. Take this invoice:

```text no currency, no cents
2 x 1.250 = 2.500
1 x 4.500 = 4.500
subtotal    7.000
19 % tax    1.330
total       8.330
```

Every sum works if these are thousands. Every sum also works if they're 1.25 and 4.5. Multiply all the money on an invoice by 1,000 and quantity times price, the line sum, the tax and the total still agree. Sums can't see a mistake that hits everything equally.

What breaks the tie is one amount that isn't ambiguous. Make the subtotal 2.500 and the tax is `475`. Now 19% of 2.5 isn't 475, so it's thousands.

I generated 1,000 invoices of each kind, 1 to 6 lines, about half with German marks and the rest with US ones, and let my script loose on them:

^ Made-up invoices, 1,000 per row. How many ambiguous amounts are settled after each step
| What the invoice looks like | Ambiguous amounts | By the other amounts' shape | Plus sums | Plus currency | Invoices still open |
|---|---|---|---|---|---|
| Cents on every amount | 2,800 | 2,800 | 2,800 | 2,800 | 0 |
| No decimals printed | 9,519 | 0 | 2,797 | 9,519 | 718 before currency, then 0 |
| No decimals, every quantity is 1 | 9,228 | 0 | 2,628 | 9,228 | 662, then 0 |
| No decimals, weights like 1.500 | 13,151 | 100 | 4,289 | 13,151 | 704, then 0 |
| Three-decimal prices, totals with cents | 5,945 | 5,945 | 5,945 | 5,945 | 0 |
| Three-decimal currency (KWD) | 8,001 | 6,110 | 6,110 | 6,110 | 287, and it stays 287 |

None of the settled ones were wrong. The shares depend on the prices I made up, but the rule behind them doesn't:

- **One amount with cents settles the money on the page.** `12,50` can only be a decimal comma.
- **No decimals anywhere: it's open when every price, every total and the tax are between 1,000 and 999,999.** That was true for all 718 open invoices in row two, and for none of the 282 settled ones. Under 1,000 there's no separator, from a million on there are two. A tax of 0 doesn't help: zero is zero both ways.
- **Quantity 1 doesn't make it harder than quantity 2.** A plain quantity never helps, whatever it is.

### How many readings survive

If you let every amount choose its own mark, sums get much weaker. I counted every combination where all sums work:

^ Same invoices, no assumption about style. Number of combinations that pass every sum
| Kind | Exactly 1 | 2 | 3 or 4 | 5 or more | Most |
|---|---|---|---|---|---|
| Cents on every amount | 1,000 | 0 | 0 | 0 | 1 |
| No decimals printed | 282 | 718 | 0 | 0 | 2 |
| No decimals, every quantity is 1 | 338 | 662 | 0 | 0 | 2 |
| No decimals, weights like 1.500 | 18 | 32 | 202 | 748 | 65 |
| Three-decimal prices, totals with cents | 60 | 221 | 234 | 485 | 64 |
| Three-decimal currency (KWD) | 713 | 287 | 0 | 0 | 2 |

Look at `1.250 x 1,250 = 1.562,50`. That's 1,250 pieces at 1.25, or 1.25 pieces at 1,250. Same total. Six lines like that give you 2 to the power of 6, so 64 readings. That's why you pick the mark once per document and not once per amount.

## The currency closes most of the hole

A euro total has no third decimal, so `8.330 EUR` as a total is 8,330. The official list is ISO 4217. I counted [the version published on 17 September 2026](https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml):

^ Decimals per currency in ISO 4217
| Decimals | Currencies |
|---|---|
| 0 | BIF, CLP, DJF, GNF, ISK, JPY, KMF, KRW, PYG, RWF, UGX, UYI, VND, VUV, XAF, XOF, XPF |
| 2 | 139 codes, including EUR, USD, GBP, CHF and INR |
| 3 | BHD, IQD, JOD, KWD, LYD, OMR, TND |
| 4 | CLF, UYW |

Three warnings:

- **Unit prices don't follow it.** The [Peppol e-invoice rules](https://docs.peppol.eu/poacc/billing/3.0/bis/) allow amounts up to two decimals, but say the unit price "does not set restrictions on number of decimals". So use the currency on totals only.
- **The lists disagree.** [Unicode CLDR](https://github.com/unicode-org/cldr/blob/main/common/supplemental/supplementalData.xml) gives the Iraqi dinar 0 decimals, ISO gives it 3. Forint, rupiah and Colombian peso are 0 in CLDR and 2 in ISO. My script leaves IQD to a person.
- **My test can't catch this step being wrong.** None of my euro invoices print a third decimal on a total. If a supplier of yours does that on all of them, turn the step off.

## The fix, in order

**1. Get the text, not a number.** I haven't measured this wording on a model:

```json one amount in the extraction schema
"unit_price": {
  "type": ["string", "null"],
  "description": "Exactly as printed, with every dot, comma, space and apostrophe. Do not convert or reformat. null if it isn't on the page."
}
```

Same for quantity, line total, subtotal, tax rate, tax and total. Ask for the currency as a three-letter code.

**2. Decide once per document.** [amounts_as_printed.py](/notes/amounts_as_printed.py) is one file, standard library only. It looks at the shape of all amounts, then the sums, then the currency:

```bash the invoice from above, as JSON with every amount in quotes
python3 amounts_as_printed.py invoice.json
```

```text output, shortened
"status": "ambiguous",
"why": "every sum works in each reading (5 checked)",
"readings": [ {... "total": "8.330"}, {... "total": "8330"} ]
```

Add `"currency": "EUR"` and run it again:

```text output, shortened
"status": "settled",
"settled_by": ["EUR has 2 decimals"],
"values": {... "line 1 unit_price": "1250", ... "total": "8330"},
"sums_checked": 5,
"sums_off": []
```

The third answer is `conflict`: no reading makes the sums work. `3 x 1.250 = 9.750` gets that, because it's wrong both ways, so something was misread. The exit code is 0 only when it's settled and no sum is off. If there was nothing to check that's 0 too, so look at `sums_checked`.

**3. Send the rest to a person, with both readings.** "Is the total 8.33 or 8,330?" takes a second to answer. "Please check this invoice" doesn't. Save the answer for that supplier as a hint for next time.

**4. Test with the nasty ones.** `1.250`, `1,250`, `12,50`, `1.250,00`, `1,00,000` and one with a narrow space. If your test invoices all have cents, you'll never see this bug.

## The mistake I made first

My first version used one mark for the whole page, quantities too. That sounds safe, and on my clean invoices it was never wrong. Then I printed the quantities with three decimals in the *other* style, `2.000` for 2 next to a price of `1.250` for 1,250. The script read 2 x 1.25 = 2.50, all sums fine, and called it settled.

^ 6,000 made-up invoices where the quantities use the other mark
| How the script decides | Right | Wrong and called settled | Sent to a person |
|---|---|---|---|
| One mark for the page, no currency | 23 | **2,345** | 3,632 |
| Quantities get their own mark, no currency | 3,655 | 0 | 2,345 |
| Quantities get their own mark, plus currency | 5,716 | 0 | 284 |

So now it gives the quantities their own mark. That costs something: it's why the weights row above has 704 open invoices before the currency step. The tax rate gets no vote either. With `19.0 %` on the euro invoice from above, an earlier version took that point as proof and settled on 8.330 instead of 8,330, all sums fine. I don't know how many real invoices mix marks. If the unit price or the line total is missing, there's nothing to check a quantity against. Then it assumes the same mark and says so in `settled_by`.

I also changed one random digit in 6,000 invoices, like a bad scan would. The script never picked the wrong mark. 3,710 were a conflict, 87 ambiguous, 2,107 settled with a warning that a sum is slightly off. The last 96 went through clean. 95 of those were off by one in the last printed digit, which looks like rounding, and one had a price of 5,902 where 5,900 was right.

## Who covers part of this already

[Parseur](https://parseur.com/blog/multilingual-invoice-extraction-benchmark), a vendor, tested six extraction tools in October 2026, its own included, and two got numbers 1,000 times wrong. One read a quantity of `1.200` as 1.2. In the other, every unit price and line total on the Japanese and Korean invoices was 1,000 times too small. Quantity times price can't see that. A check against the total could have on the Japanese one, because the total came back as 0.01.

[ServiceNow's docs](https://www.servicenow.com/docs/r/xanadu/source-to-pay-operations/accounts-payable-operations/invoice-data-trans-logic.html) (Xanadu release) say it looks at the other separators on the invoice first, and leaves amounts like `100,251` and `100.251` empty if that doesn't help. That's honest. [Tungsten's docs](https://docshield.tungstenautomation.com/KTA/en_us/740-uc0n6j0c5s/help/sd/ScriptDocumentation/c_DecimalSeparatorControl.html) detect the mark per document and let you set it by script. In the pages I opened, I didn't find a count of what the sums can and can't settle.

## Limits

- Parsers and arithmetic only. How often your model drops a comma or "helpfully" reformats an amount is a different test, and [accuracy per document](/notes/98-percent-field-accuracy-how-many-documents-need-review) is how I'd measure it.
- Discounts and shipping have to be lines. Several tax rates on one invoice, or prices that include tax, end in `conflict` or need fields left out.
- Differences up to 0.5% count as a warning and not as a conflict, because a wrong mark is off by far more.
- It reads digits 0 to 9 only. Amounts over 30 characters or more than 1,000 lines are refused.
- One version of each library, on Python 3.12 and Node 24.

Everything's here: [the script's tests](/notes/amounts_as_printed_test.py), [the invoice test](/notes/amount-sums-test.py), the parser tests for [Python](/notes/amount_parsers.py) and [JavaScript](/notes/amount_parsers.mjs), and [every amount with every parser as CSV](/notes/amount-parser-results.csv).

## Quick answers

### Is 1.250 one thousand two hundred fifty or 1.25?

Both are correct, depending on who wrote it. With a German-style comma for decimals it's 1,250. With a decimal point it's 1.25. Look for another amount on the same page that has cents.

### Does Babel's strict mode fix it?

No. It rejects amounts that don't fit the locale, like `1.250,00` in `en_US`. But `1.250` fits both, so `en_US` says 1.25 and `de_DE` says 1250, strict or not.

### If the invoice total adds up, are the amounts right?

Not for this bug. If all the money is 1,000 times too small, everything still adds up. You need one amount that can only be read one way, like one with cents, a tax of `475` or a total of a million, or you need the currency.

## Sources

- [ISO 4217 list one, SIX, published 17 September 2026, read on 26 December 2026](https://www.six-group.com/dam/download/financial-information/data-center/iso-currrency/lists/list-one.xml)
- [Unicode CLDR supplemental data, main branch, read on 26 December 2026](https://github.com/unicode-org/cldr/blob/main/common/supplemental/supplementalData.xml)
- [Peppol BIS Billing 3.0: amounts, unit prices and rounding](https://docs.peppol.eu/poacc/billing/3.0/bis/)
- [RFC 8259: JSON numbers](https://www.rfc-editor.org/rfc/rfc8259#section-6)
- [Babel: parse_decimal](https://babel.pocoo.org/en/latest/api/numbers.html)
- [MDN: parseFloat](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/parseFloat)
- [price-parser source, master branch, read on 26 December 2026](https://github.com/scrapinghub/price-parser/blob/master/price_parser/parser.py)
- [Parseur: multilingual invoice extraction benchmark, 8 December 2026](https://parseur.com/blog/multilingual-invoice-extraction-benchmark)
- [ServiceNow: invoice data transformation logic](https://www.servicenow.com/docs/r/xanadu/source-to-pay-operations/accounts-payable-operations/invoice-data-trans-logic.html)
- [Tungsten: decimal separator detection](https://docshield.tungstenautomation.com/KTA/en_us/740-uc0n6j0c5s/help/sd/ScriptDocumentation/c_DecimalSeparatorControl.html)
