---
name: Duplicate contacts from phone calls
kind: Experiment
short: Why a phone agent keeps adding people you already have. What nine CRMs check on create, 2,000 test lookups across ten number formats, and a script that lists the duplicates in your export.
metaTitle: AI Phone Agent Duplicate Contacts in Your CRM: Why and Fix
metaDesc: Callers give a number, several CRMs match on email. What nine CRMs check on create, a test of phone matching rules, and a script to find your duplicates.
h1: Why does our AI phone agent keep creating duplicate contacts in the CRM?
published: 2026-12-25
updated: 2026-12-25
order: 81
group: Engineering
services: voice-ai-agents, ai-automation
related: ai-phone-agent-last-four-digits-identify-caller, parse-spoken-phone-number-double-triple-hindi, ai-agent-shows-wrong-customer-data
---

Because the caller gives you a phone number and no email, and several CRMs only spot duplicates by email. So the agent has to search by phone first, and that search misses when the number is stored in another format, or when the contact was created seconds ago. Put every number in one format, let one call at a time decide per number, and compare names before you attach or create anything.

## What your CRM checks when the agent creates a contact

Look yours up here first. If phone isn't checked, nothing stops the second contact except your own code.

^ A plain create call through the API, from official docs read on 25 December 2026. Alphabetical. I read these and didn't call any of them.
| CRM | Same email exists | Same phone exists |
|---|---|---|
| ActiveCampaign | [Fails with a 422](https://developers.activecampaign.com/reference/create-a-new-contact) | Email is normally required. If phone-only contacts are on and there's no email, the phone must be unique |
| Allo | Page doesn't say | [Fails with a 409](https://help.withallo.com/en/v2/api-reference/crm/create-person) that includes the existing IDs, unless you allow duplicates |
| Attio | [Throws an error](https://docs.attio.com/rest-api/endpoint-reference/people/create-a-person-record) | Phone [isn't marked unique](https://docs.attio.com/docs/standard-objects/standard-objects-people), email is |
| Follow Up Boss | [Creates a new person](https://docs.followupboss.com/reference/people-post) by default. With `deduplicate=true` you get the existing one back | Same as email |
| HighLevel | [Fails with a 400](https://marketplace.gohighlevel.com/docs/ghl/contacts/create-contact) if your location doesn't allow duplicates by email | Same, if it doesn't allow duplicates by phone |
| HubSpot | Email is the [primary unique identifier](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide) | Phone isn't named as an identifier. A first name alone is enough to create a contact |
| Microsoft Dataverse (Dynamics 365) | [Creates it](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/create-entity-web-api). Duplicate detection is off for API creates unless you send `MSCRM.SuppressDuplicateDetection: false` and have active rules | Same as email |
| Wix | [Fails by default](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts-v5/create-contact) | Fails by default. Only the main phone counts, not extra ones |
| Zoho CRM | [Rejected](https://www.zoho.com/crm/developer/docs/api/v8/insert-records.html) as `DUPLICATE_DATA` | Rejected only if you marked the phone field [as unique](https://www.zoho.com/crm/developer/docs/api/v8/upsert-records.html) |

I left out Close, Intercom, Keap, Pipedrive, Salesforce and Zendesk, because I couldn't find or open an official page that settles it. To find out, create the same made-up person twice in a test account.

## Which phone lookup finds the contact

I made 200 contacts, 40 each for Australia, France, Germany, the UK and the US, and stored every one in ten formats. Then each one "called" from their own number in the `+447700900123` style that [Twilio, for example, sends](https://www.twilio.com/docs/voice/twiml). After that, 100 people who aren't in the list called too, ten times each.

The contacts are made up, and so are the format shares: each format gets an equal tenth. All numbers come from ranges set aside for film and drama by [NANPA](https://web.archive.org/web/20261214060306/https://www.nanpa.com/numbering/555-line-numbers), [Ofcom](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama), the [Bundesnetzagentur](https://bundesnetzagentur.de/DE/Fachthemen/Telekommunikation/Nummerierung/DramaNumbers/artikel.html), [Arcep](https://www.arcep.fr/uploads/tx_gsavis/25-2215.pdf) and [ACMA](https://web.archive.org/web/20250112123032/https://www.acma.gov.au/phone-numbers-use-tv-shows-films-and-creative-works).

^ 2,000 lookups by contacts and 1,000 by strangers. Every miss becomes a duplicate if the agent creates on "not found".
| Lookup rule | Contact missed | Found, plus somebody else | Stranger matched to a contact |
|---|---|---|---|
| Exact text | 1,800 | 0 | 0 |
| All digits, punctuation removed | 1,320 | 0 | 0 |
| Last 10 digits | 720 | 0 | 0 |
| Last 9 digits | 400 | 0 | 80 |
| Last 8 digits | 400 | 320 | 240 |
| Last 7 digits | 400 | 802 | 240 |
| Normalised, every number read as UK | 1,040 | 0 | 0 |
| Normalised with each contact's own country | 0 | 0 | 0 |

Don't read the last row as 100% accuracy. I wrote both the formats and the normaliser, so it only shows that the ten formats are covered. The stranger column depends on my list too. I planted numbers that share an ending in two area codes, like 212 555 0110 and 312 555 0110.

What the misses are made of:

- **Last ten digits is a US habit.** French and Australian numbers have nine digits after the leading 0. Stored as `(02) 7010 1220`, the last ten are 0270101220. The caller ID ends in 1270101220, because the 1 of +61 slid in. Same phone, no match.
- **Extensions and `.0` break every last-digits rule.** `07700 900 123 ext. 204` ends in 204. A spreadsheet export that turns the number into `7700900123.0` ends in an extra zero. Those two formats are all 400 misses at last nine.
- **Going shorter finds nobody new.** From nine digits to seven, the misses stay at 400 and the wrong people pile up.
- **The default country matters more than the digits rule.** With everything read as UK, over half the lookups missed. Worse, 330 of the 2,000 stored numbers silently turned into a different UK number that looks valid. This is a real setting: Close [reads a number without a country code](https://developer.close.com/api/resources/contacts/create) using the requesting user's country, or the US.

So store `+` and country code in every record, and fix old records with the contact's own country, never one default for the whole list.

Then search the way your CRM wants it. HubSpot says to [leave the country code out](https://developers.hubspot.com/docs/api-reference/latest/crm/search-the-crm) when searching phone numbers. Zendesk wants [digits only, without the plus](https://developer.zendesk.com/documentation/voice/talk-partner-edition/retrieving-the-zendesk-user-id-of-a-caller), and a leading `*` to catch other formats.

## Three callers no format can fix

**Withheld caller ID.** Twilio sends the word [`anonymous`](https://www.twilio.com/en-us/changelog/changes-to-withheld-caller-id-behavior) in place of the number, or [another word like `unknown`](https://www.twilio.com/docs/voice/twiml). Strip that down to digits and you get an empty string, which equals every contact with no phone. In my little check it matched four of five records, the four without a number. Older records may hold `266696687`, which is ANONYMOUS typed on a keypad. Treat all of these as no number: skip the lookup and ask.

**A shared phone.** A family or an office can be several real people on one number. A phone match gives you candidates. Ask for the name and compare it yourself, without [reading the options out](/notes/ai-phone-agent-last-four-digits-identify-caller).

**The same person on another phone.** No rule finds them, because the number really is new. Ask if they've been in touch before and under which number or email. Prove who they are before you open that record or add the new number to it.

## Two calls at once

Someone hangs up and redials. A webhook gets sent twice. Both runs search, both find nobody, both create. I ran that against a pretend CRM, 100 pairs per box:

^ Pairs that ended with the right number of contacts, out of 100. Pretend CRM in memory, two threads per pair.
| What the agent does | Same person, same moment | Same person, right after, search lags | Two people, one phone | Same person, name misheard |
|---|---|---|---|---|
| Search, then create | 0 | 0 | 100 | 0 |
| Same, with a lock per number | 100 | 0 | 0 | 100 |
| CRM refuses a second contact with that number | 100 | 100 | 0 | 100 |
| Lock, own list, compare names | 100 | 100 | 100 | 0 |

The second column is the sneaky one. A lock makes the calls take turns, but the second one still searches an index that hasn't caught up. HubSpot says new records [may take a few moments](https://developers.hubspot.com/docs/api-reference/latest/crm/search-the-crm) to show up in search. Aircall says its Salesforce integration can create a duplicate when two calls come [less than five minutes apart](https://support.aircall.io/en-gb/articles/23862324493597), for this reason.

So keep a small table of your own: number, name, contact ID. Write to it right after the create, and read it along with the CRM search while you hold the lock.

No row wins everywhere. Comparing names keeps two people apart, and it makes a second contact when speech-to-text turns Priya into Pria. I'd still take that one and put the pair on a list for a person, because HubSpot, for one, [can't unmerge records](https://knowledge.hubspot.com/records/merge-records).

```diagram What the agent does with a caller's number
 caller ID
    │
    ├─ withheld or blank ──► no lookup, ask for a number
    ▼
 put it in + format, take the lock for that number
    │
    ▼
 read your own list AND search the CRM
    │
    ├─ nobody ────────────► create, write it to your list
    ├─ same name ─────────► use that contact
    └─ other name(s) ─────► create, put the pair on the check list
    │
    ▼
 release the lock
```

One more source of twins: retries. HighLevel's docs warn that [retrying a create that timed out](https://marketplace.gohighlevel.com/docs/ghl/contacts/create-contact) can make a second contact. Check whether the first one landed before you send it again.

## Find the duplicates you already have

[crm_duplicate_check.py](/notes/crm_duplicate_check.py) reads a CSV export and lists duplicate groups by each rule, plus the shared numbers to check by hand. It never merges, changes the file or goes online. It prints your record IDs and the last three digits, no names.

```text on 20 made-up contacts, using the column titles in that file
$ python3 crm_duplicate_check.py made-up-crm-contacts.csv --id "Record ID" --name "First name" "Last name" --phone Phone Mobile --email Email --country Country --default-country GB
20 contacts

rule                          groups  contacts
same email                         1         2
same phone, exact text             0         0
same last 10 digits                4        10
same phone, normalised             6        14
  same name too                    4         8
  a name is missing                1         2
  shared number                    2         6

phone fields: 20 blank, 17 ok, 2 withheld, 1 damaged by a spreadsheet

Same number and same name. Probably one person:
  number ending 123: 101, 103
  number ending 120: 107, 108
  number ending 220: 109, 110
  number ending 142: 113, 114

Same number, a name is missing. Check:
  number ending 177: 115, 116

Shared number: different names or extensions. Check by hand, don't merge on the number:
  number ending 123: 101, 102, 103, 104
  number ending 100: 105, 106
```

- **Start with "same name too".** Those are the safest to merge, but look first. A parent and child can share a name and a phone.
- **A group can be in two lists.** The number ending 123 has Priya twice, Daniel once and an "Unknown Caller".
- **Look at the phone fields line.** Lots of "no country code" means you need a country column or a default. Lots of "wrong length for its country" can mean the country you gave is wrong.

## Where the normaliser stops

- It reads local formats for Australia, Canada, France, Germany, the UK and the US. Numbers from elsewhere only count if they start with + or with what the contact's own country dials first for abroad: 011 in the US and Canada, 0011 in Australia, 00 in the other three. Their digits stay as typed.
- It checks length and first digit. It can't tell if a number is in use.
- It refuses to guess: `7.7009E+09`, two numbers in one field, or a German number that could start with either the country code or an area code.
- German direct-dial endings are part of the number, so `030 23125-0` and `030 23125-120` count as two numbers. For a German office, check by company too.
- There are proper phone libraries. I had none on this machine, so I haven't compared.

The race test is threads on one laptop, not live calls. The lock expires after 30 seconds, so a slower CRM call could still let a second one in. The lock and the list sit in a SQLite file, which only covers calls on one machine. On several servers, put both in a database they all share.

## Files

- [crm_duplicate_check.py](/notes/crm_duplicate_check.py): the checker, up to 300,000 rows. `normalise()` in it is what the agent can use too.
- [crm_duplicate_check_test.py](/notes/crm_duplicate_check_test.py): 15 tests.
- [made-up-crm-contacts.csv](/notes/made-up-crm-contacts.csv): the 20 contacts above.
- [phone-match-test.py](/notes/phone-match-test.py): the lookup table, plus misses per format and country.
- [crm-race-test.py](/notes/crm-race-test.py): the two-calls table. `handle_call()` is the last row.

Python 3.9 or newer, standard library only.

## Quick answers

### Can I just make the phone number unique in the CRM?

Only if your customers never share a phone. It stops duplicates from fast repeat calls, but in my test it also turned two people on one phone into a single contact every time. For families and offices, keep the number non-unique and compare names.

### Should an AI agent merge duplicates by itself?

I wouldn't let it. A shared number looks just like a duplicate from the outside, and some CRMs can't undo a merge. Let the agent flag the pair and let a person decide.

### Is matching on the last 10 digits good enough?

For a US-only list with clean fields, often. In my test it missed every contact with an extension or a stray `.0`, and French and Australian numbers in local formats. Store the full number with its country code and match on that.

## Sources

- [ActiveCampaign: create a contact](https://developers.activecampaign.com/reference/create-a-new-contact)
- [Allo: create person](https://help.withallo.com/en/v2/api-reference/crm/create-person)
- [Attio: create a person record](https://docs.attio.com/rest-api/endpoint-reference/people/create-a-person-record)
- [Attio: people object](https://docs.attio.com/docs/standard-objects/standard-objects-people)
- [Close: create a contact](https://developer.close.com/api/resources/contacts/create)
- [Follow Up Boss: create a person](https://docs.followupboss.com/reference/people-post)
- [HighLevel: create contact](https://marketplace.gohighlevel.com/docs/ghl/contacts/create-contact)
- [HubSpot: contacts API guide](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide)
- [HubSpot: search the CRM](https://developers.hubspot.com/docs/api-reference/latest/crm/search-the-crm)
- [HubSpot: merge records](https://knowledge.hubspot.com/records/merge-records)
- [Microsoft: create a table row with the Web API (27 October 2026)](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/create-entity-web-api)
- [Wix: create contact](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts-v5/create-contact)
- [Wix: matching and duplicate contacts](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts-v5/matching-contacts)
- [Zendesk: finding a caller by phone number](https://developer.zendesk.com/documentation/voice/talk-partner-edition/retrieving-the-zendesk-user-id-of-a-caller)
- [Zoho CRM API v8: insert records](https://www.zoho.com/crm/developer/docs/api/v8/insert-records.html)
- [Zoho CRM API v8: duplicate check fields](https://www.zoho.com/crm/developer/docs/api/v8/upsert-records.html)
- [Aircall: duplicates from consecutive calls in Salesforce](https://support.aircall.io/en-gb/articles/23862324493597)
- [Twilio: what's in the From field](https://www.twilio.com/docs/voice/twiml)
- [Twilio: withheld caller ID change (17 May 2023)](https://www.twilio.com/en-us/changelog/changes-to-withheld-caller-id-behavior)
- [NANPA: 555 line numbers (archived 14 December 2026)](https://web.archive.org/web/20261214060306/https://www.nanpa.com/numbering/555-line-numbers)
- [Ofcom: numbers for drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama)
- [Bundesnetzagentur: drama numbers](https://bundesnetzagentur.de/DE/Fachthemen/Telekommunikation/Nummerierung/DramaNumbers/artikel.html)
- [Arcep decision 2025-2215: French numbering plan](https://www.arcep.fr/uploads/tx_gsavis/25-2215.pdf)
- [ACMA: numbers for creative works (archived 12 January 2025)](https://web.archive.org/web/20250112123032/https://www.acma.gov.au/phone-numbers-use-tv-shows-films-and-creative-works)
