---
name: Last four digits as a customer lookup
kind: Tool
short: How often two customers share the same last four digits or birth date, by customer count. Plus a script that counts the clashes in your own customer list without showing any of it.
metaTitle: Last 4 Digits of a Phone Number: Enough to Find a Caller?
metaDesc: With 10,000 customers, 63% share their last four digits with someone. Clash table, a script for your own list, and what to do on two matches.
h1: Are the last four digits enough for an AI phone agent to find the right customer?
published: 2026-12-26
updated: 2026-12-26
order: 59
group: Engineering
services: voice-ai-agents, ai-automation
related: parse-spoken-phone-number-double-triple-hindi, ai-agent-tool-call-long-id-last-digits-wrong, ai-agent-test-cases, ai-agent-shows-wrong-customer-data, ai-phone-agent-duplicate-contacts-crm-phone-number-match, ai-email-agent-fake-sender-pretending-to-be-customer
---

No, unless your customer list is tiny. If phone endings are evenly spread, about 18% of 2,000 customers share their last four digits with someone else on the list. With 10,000 it's 63%. Birth date alone isn't enough either. Birth date plus last four almost always finds one record, even at 50,000 customers. But that only finds the record. It doesn't prove the caller is that person, so check that separately before sharing anything private.

## The clash table

^ Share of customers who have at least one other customer with the same value. Exact formula, assuming unrelated customers and evenly spread values. Birth dates are spread over 60 years.
| What the agent asks for | 500 customers | 2,000 | 10,000 | 50,000 |
|---|---|---|---|---|
| Last four digits | 4.9% | 18% | 63% | 99% |
| Birth date | 2.3% | 8.7% | 37% | 90% |
| Last six digits | 0.05% | 0.2% | 1.0% | 4.9% |
| Birth date + last four | under 0.01% | under 0.01% | under 0.01% | 0.02% |
| Birth date + last six | under 0.01% | under 0.01% | under 0.01% | under 0.01% |

This isn't the classic birthday problem, which asks whether any two people in the room match. For last four digits that's over 99% likely with only 500 customers. The table answers the question you care about: how many of your callers will hit it. For birth date plus last four at 10,000 customers, there's a 20% chance that even one matching pair exists in the whole list.

## One match can still be the wrong person

Say the agent mishears a digit, or the caller isn't a customer at all. Those four digits can still belong to somebody.

^ Chance that four random digits land on your customers. Same assumptions as above.
| Four wrong digits hit | 500 customers | 2,000 | 10,000 | 50,000 |
|---|---|---|---|---|
| At least one customer | 4.9% | 18% | 63% | 99% |
| Exactly one customer | 4.8% | 16% | 37% | 3.4% |

The second row is the nasty one. At 10,000 customers, more than a third of wrong numbers give you one clean, confident match to a stranger. So "exactly one result" can't be your rule. Ask for a second field every time, even when the first one looks perfect.

With six digits, a wrong number hits someone about 1% of the time at 10,000 customers. Better, but more digits are more chances to mishear. [Parsing spoken numbers and reading them back](/notes/parse-spoken-phone-number-double-triple-hindi) is its own job.

## Real birth dates are uneven, and it barely matters

You'd think real birthdays would wreck the neat maths. I took the actual number of US births on each day from 1994 to 2003 and the 2024 US population at each age from 18 to 99, then ran the same formula. The result hardly changed. What does move the number is who your customers are, and what your staff type when they don't know the date.

^ Share of customers with the same birth date as another customer. The first row is the even assumption, the rest use real US data. The default dates in the last two rows are made up.
| Birth dates in the list | 500 customers | 2,000 | 10,000 | 50,000 |
|---|---|---|---|---|
| Even over 60 years | 2.3% | 8.7% | 37% | 90% |
| US adults, real ages and birth days | 2.1% | 8.1% | 34% | 85% |
| Same, but everyone is 30 to 39 | 13% | 43% | 93% | over 99% |
| US adults, 1% on one default date | 3.1% | 9.0% | 35% | 85% |
| US adults, 5% on one default date | 6.9% | 12% | 36% | 85% |

- **A narrow age range hurts most.** If your customers are all in their thirties, birth date at 10,000 customers is worse than last four digits. It's still fine next to the last four: about 0.03% clash.
- **Default dates hurt a few people a lot.** With 5% of records on 01/01/1900, all of those customers clash with each other. Adding the last four helps, but at 10,000 customers the clash rate is more than 50 times what clean dates give.
- **Some default dates are real.** A US immigration spokesperson told [MPR News in 2009](https://www.mprnews.org/story/2009/12/29/january-1-birthdays) that 1 January is the date they assign when someone's birth date isn't known.

What I assumed: birth year is 2024 minus age, and the ten years of daily births stand in for every other year. US data only.

I didn't find a public count of real phone endings, so the last four row assumes they're even. If only half of the 10,000 endings were in use, 63% would become 86%.

## Postcodes and names

**Postcode** depends on how much of the street you serve, more than on your total. The UK's statistics office says a small-user postcode can hold up to 100 addresses, and that [15 is more typical](https://www.ons.gov.uk/methodology/geography/ukgeographies/postalgeography). Take 15, and one customer per home. If 1% of homes are customers, 13% of customers share a postcode with another one. At 5% of homes it's 51%, and at 10% it's 77%. I didn't work out US ZIP codes.

It's also a weak partner for the phone number: a family can share both.

**Names** clash more than you'd think. In [five healthcare organisations](https://pubmed.ncbi.nlm.nih.gov/23362505/), 16% to 41% of records had the same first and last name as another record. Adding birth date cut that to between 0.16% and 15%. The authors read the high numbers as a sign of duplicate records. In a [US death records file](https://pubmed.ncbi.nlm.nih.gov/27437044/) with over 85 million people, name plus birth date was unique for 98.81%.

Names are also hard to match over the phone. In a [study of confirmed duplicate patient records](https://pubmed.ncbi.nlm.nih.gov/27134610/), misspellings caused 53% of the first-name mismatches, and those were written records. I'd use a name to double-check, never as the main key. (I read the abstracts of these three studies, not the full papers.)

## Count the clashes in your own list

Your list has families, duplicates and junk that no formula knows about. [customer_id_clashes.py](/notes/customer_id_clashes.py) counts them. It runs on your computer, makes no network calls and prints counts only, never a name or number. Export your customers as a CSV and use your own column titles:

```text on 10,000 made-up customers
$ python3 customer_id_clashes.py customers.csv --phone Mobile --dob "Date of birth" --postcode Postcode --name "First name" "Last name"
10,000 customer rows
phone: 410 blank, 0 not readable
dob: 0 blank, 0 not readable
postcode: 0 blank, 0 not readable
name: 0 blank, 0 not readable

                           rows with it     clash          biggest group   if even
full phone number                 9,590     1,448   15.1%              5
last four                         9,590     6,225   64.9%              8     61.7%
last six                          9,590     1,497   15.6%              5      1.0%
birth date                       10,000     3,728   37.3%            338
postcode                         10,000     9,087   90.9%             11
name                             10,000     3,520   35.2%             32
name + birth date                10,000       410    4.1%              3
birth date + last four            9,590       389    4.1%              3
name + last four                  9,590       403    4.2%              3
postcode + last four              9,590     1,450   15.1%              5
birth date + postcode            10,000       429    4.3%              3
```

I put shared family phones, double entries and a default birth date into that list on purpose. Here's how to read yours:

- **Birth date + last four far above the first table?** It's probably the same people entered twice. Merge those first. No question the agent asks can separate two copies of one person.
- **Last six close to the full phone number?** Those are whole numbers that appear twice: a shared phone, or one person entered twice. More digits won't help. Merge the doubles, and ask for the birth date to split a family.
- **A huge biggest group?** That's a default value. The 338 here are all 01/01/1900. Treat it as blank in your lookup.
- **Lots "not readable"?** Spreadsheets turn long numbers into things like 4.477E+11, and the last digits are gone.

It treats two numbers as the same if the last ten digits match. In countries with nine-digit numbers, 06 12 34 56 78 and +33 6 12 34 56 78 count as different, so the full-number row comes out too low if your list mixes both styles. If your list mixes day-first and month-first dates, it can't tell. It stops at 2 million rows.

## Finding a record and proving who's calling

These are two jobs, and the last four digits only help with the first.

NIST, which writes the US government's identity guidelines, [splits them the same way](https://pages.nist.gov/800-63-4/sp800-63a.html). *Resolution* narrows it down to one unique person. *Verification* confirms the person in front of you is really them. For verification it says knowledge questions "SHALL NOT be used". Those guidelines cover online identity checks for US federal services, so they probably don't bind you, but the logic holds. Plenty of people know your birth date.

US phone companies have it as an actual rule. Before [discussing call records](https://www.law.cornell.edu/cfr/text/47/64.2010) with someone who rings in, they need a password that wasn't prompted by asking for biographical or account details. Without it, and with narrow exceptions, they can only send the records to the address on file or call the number on file. The [definition](https://www.law.cornell.edu/cfr/text/47/64.2003) of those biographical details names date of birth and home address.

^ How I'd split it. My suggestion, not a legal standard. Your industry may have its own rules.
| The caller wants to | Record found is enough | Needs proof too |
|---|---|---|
| Ask about opening hours | No record needed | |
| Leave a message or book a new visit | Yes | |
| Hear a balance, an address, an order or a result | | Yes |
| Change a phone number, address or payment | | Yes |

For proof, use something the caller has to hold or already set up: a code sent to the contact on file, a call back to the number on file, or a PIN. Never send it to a number they just gave you.

## What caller ID can and can't tell you

Use it as a free first answer. Look the number up quietly, then still ask for a second field.

- **It can be faked.** Ofcom says spoofing "[misleads the recipient of a call about who is calling them](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/calling-line-identification)".
- **It can be missing.** US callers can dial `*67` to [ask that their number isn't passed on](https://www.law.cornell.edu/cfr/text/47/64.1601). Don't treat that as suspicious.
- **"Verified" is about the number.** US carriers attach a grade to calls. As the FCC [describes it](https://www.federalregister.gov/documents/2026/07/09/2026-13874/enhancing-know-your-upstream-provider-requirements-and-strengthening-stirshaken-call-authentication) in a July 2026 proposal, an A means the provider knows its customer and has linked them to that number. My reading: it says nothing about who picked up the phone.
- **Even that grade goes wrong.** The same document quotes a banking industry analysis of 12,900 calls that faked the numbers of big banks, retailers and healthcare providers. More than half carried an A or a B.

## Two matches: what the agent should say

Don't read the options out. "Is that Priya or Daniel?" has just told a stranger who lives there. Ask for the next field, in the same words you'd use for one match or none:

```text the first two questions are the same for no match, one match and two
agent:  What are the last four digits of the phone number on your account?
caller: zero one two three
agent:  Thanks. And your date of birth?
caller: thirtieth of November, ninety-one
agent:  Got it, thank you. What can I do for you?
```

Easiest way to guarantee that: don't tell the model. The lookup hands back a next step, never the matches or how many there were.

```python the whole decision, from caller_lookup.py
ORDER = ["last4", "dob", "postcode"]   # what to ask for, in this order


def next_step(records, answers, need=2):
    """answers: what the caller has said so far, already cleaned up, e.g. {"last4": "0123"}.
    If they don't know one, pass "" for it. A blank never matches a blank in your records."""
    left = [r for r in records if all(v and r.get(k) == v for k, v in answers.items())]
    if len(left) == 1 and len(answers) >= need:
        return {"do": "found", "record": left[0]["id"], "verified": False}
    todo = [field for field in ORDER if field not in answers]
    return {"do": "ask", "field": todo[0]} if todo else {"do": "person"}
```

```text python3 caller_lookup.py, three made-up customers
two matches      {'do': 'ask', 'field': 'dob'}
one match        {'do': 'ask', 'field': 'dob'}
no match         {'do': 'ask', 'field': 'dob'}
two, then one    {'do': 'found', 'record': 'c2', 'verified': False}
misheard digits  {'do': 'ask', 'field': 'postcode'}
nothing fits     {'do': 'person'}
```

- `need=2` is what stops the lucky wrong match. A blank answer never matches a blank record, so an empty birth date can't count as the second field.
- `verified` is always `False` here. Only your proof step may change it, and the tools that read out private data should check it themselves.
- After the last field it goes to a person. That includes "we don't know you", so the agent never says who isn't a customer. Someone who already has the right digits and birth date can still work it out, because the questions stop early.
- Limit the tries per call and per number, or someone can sit there guessing.

I ran this as plain Python, not on live calls. Before launch, [test it](/notes/ai-agent-test-cases) with twins, a shared family phone, a wrong digit and someone who isn't a customer.

## Files

- [customer_id_clashes.py](/notes/customer_id_clashes.py): counts clashes in your CSV.
- [record-clash-maths.py](/notes/record-clash-maths.py): every number in the tables, for any customer count. The two public data links are in its header.
- [caller_lookup.py](/notes/caller_lookup.py): the decision above, with the demo.
- [customer_id_clashes_test.py](/notes/customer_id_clashes_test.py): 15 tests. They compare the maths with simulated lists and check that no value from the file reaches the screen.

All Python 3.9 or newer, standard library only.

## Quick answers

### How many customers can I have before last four digits stop working?

About 500 customers gives a 5% clash rate, and about 1,000 gives 10%, if the digits are evenly spread. A wrong number also has about the same chance of matching somebody. So even on a small list, ask for a second field.

### Is date of birth enough to verify a caller?

No. It helps find the record, but other people know it. US rules for phone companies list it as readily available biographical information, which can't be used to unlock call records. Use a code sent to the contact on file, a call back, or a PIN.

### What should a voice agent do when two customers match?

Ask for one more detail without saying that two records matched or naming anyone. If birth date and postcode still don't leave exactly one record, pass the call to a person.

## Sources

- [NIST SP 800-63A-4: identity proofing](https://pages.nist.gov/800-63-4/sp800-63a.html)
- [47 CFR 64.2010: safeguards on customer call records](https://www.law.cornell.edu/cfr/text/47/64.2010)
- [47 CFR 64.2003: definitions](https://www.law.cornell.edu/cfr/text/47/64.2003)
- [47 CFR 64.1601: caller number delivery and privacy](https://www.law.cornell.edu/cfr/text/47/64.1601)
- [FCC proposed rule on STIR/SHAKEN, Federal Register, 9 July 2026](https://www.federalregister.gov/documents/2026/07/09/2026-13874/enhancing-know-your-upstream-provider-requirements-and-strengthening-stirshaken-call-authentication)
- [Ofcom: calling line identification, updated 15 July 2026](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/calling-line-identification)
- [US births per day 1994 to 2003, CDC data published by FiveThirtyEight, CC BY 4.0](https://github.com/fivethirtyeight/data/tree/master/births)
- [US Census Bureau: 2024 population by single year of age](https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/national/asrh/nc-est2024-agesex-res.csv)
- [ONS: postal geography](https://www.ons.gov.uk/methodology/geography/ukgeographies/postalgeography)
- [McCoy et al. 2013: matching identifiers in health records](https://pubmed.ncbi.nlm.nih.gov/23362505/)
- [Name and birth date matching in the US Death Master File, 2016](https://pubmed.ncbi.nlm.nih.gov/27437044/)
- [Why patient matching is a challenge, 2016](https://pubmed.ncbi.nlm.nih.gov/27134610/)
- [MPR News: 1 January birthdays, 2009](https://www.mprnews.org/story/2009/12/29/january-1-birthdays)
