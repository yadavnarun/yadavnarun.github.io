---
name: Do customers have a legal right to a human?
kind: Rules
short: Which laws say a customer must be able to reach a person instead of your AI agent, who is too small to be covered, and a script that checks your bot's transcripts.
metaTitle: Do Customers Have a Legal Right to a Human, Not a Bot?
metaDesc: California, Spain, Brazil, Peru and EU rules on reaching a person instead of an AI agent. Size limits first, start dates, and tests for your bot.
h1: Do you legally have to let customers reach a human instead of your AI agent?
published: 2026-12-26
updated: 2026-12-26
order: 47
group: Engineering
services: voice-ai-agents, ai-automation, architecture-review
related: ai-agent-test-cases, what-counts-as-resolved-ai-agent-same-logs, ai-debt-collection-call-rules
---

Sometimes. California's new rule starts on 1 January 2027 and only covers businesses above $500 million in yearly US revenue. Spain's three-minute rule covers utilities, transport, post, telecoms and finance, plus consumer companies with 250 staff, over €50 million turnover or a balance sheet over €43 million. Smaller companies can still be caught: Peru, Spain's general consumer law, California's food delivery law and the EU rule for online financial services set no size limit.

I read each rule in the official text and checked its status on 25 December 2026. California's site blocks scripts, so I read the Internet Archive's copies of the official pages, from 23 December for AB 1609 and 5 December for AB 578. StateNet's copies have the same words. This is an engineer's reading, not legal advice. Translations from Spanish and Portuguese are mine.

## Am I covered?

Go by where your customers are, before where you are. The test in California's AB 1609 is the customer's account address, and Spain's law says it covers companies based in any country.

^ Who is in and who is out. Alphabetical by place. Checked 25 December 2026.
| Your customers are in | You're covered if | Size limit | From |
|---|---|---|---|
| Brazil, [Decree 13.135/2026](https://legis.senado.leg.br/norma/44154496/publicacao/44157502) | You sell something regulated by the federal government and meet your regulator's criteria, or you offer digital financial services under the Central Bank | None in the decree. Your regulator's criteria can set one | 2 November 2026 |
| California, [AB 1609](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB1609) | You sell goods and services to people with a California account address | More than $500 million gross yearly revenue, counted nationally | 1 January 2027 |
| California, [AB 578](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB578), food delivery | You run an online business that takes orders for several food places and delivers them or arranges it | None in the text | 1 January 2026 |
| EU, [Directive 2023/2673](https://publications.europa.eu/resource/celex/32023L2673) | You sell financial services to consumers at a distance, using online tools, and no other EU law has its own explanation rules for that product | None in the article | 19 June 2026, through each country's own law |
| Peru, [Law 31601](https://busquedas.elperuano.pe/dispositivo/NL/2122112-1) | You offer consumers automated service with AI or a digital assistant | None in the law | In the code since November 2022 |
| Spain, [Law 10/2025](https://www.boe.es/buscar/act.php?id=BOE-A-2025-26698), basic services | You provide water, gas, power, passenger transport, post, telecoms or finance | None, but co-ops and non-profits under 250 staff get adapted rules. Sector rules go first for telecoms and finance | Adapt within 12 months of 28 December 2025 |
| Spain, Law 10/2025, everyone else | You sell mainly to consumers | At least 250 staff, or over €50 million turnover, or over €43 million balance sheet. One is enough, and your whole group counts | Same |
| Spain, [consumer law, article 21.2](https://www.boe.es/buscar/act.php?id=BOE-A-2007-20555) | You have a customer service that uses phone or electronic channels | None in the article | Already in force |

AB 1609 also leaves out the free part of services that sell a paid version, hospitals talking about health care, consumer reporting agencies, lines used only by staff or other businesses, and phone and water services that comply with certain state utility orders.

**The small-company trap is Spain.** You can be under all three limits, skip Law 10/2025, and still owe people a person. The law's own preamble says the smaller companies it leaves out stay under the general consumer law. That one says a phone or electronic customer service has to guarantee "una atención personal directa" (direct personal attention), with technical tools as an extra. The same sentence was already in [the 2014 version](https://www.boe.es/buscar/act.php?id=BOE-A-2014-3329). It gives no number of minutes.

## What has to happen

^ The duty in each text, in plain words.
| Rule | When someone asks for a person | Number |
|---|---|---|
| Brazil | Offer a person at every level, first one included, on phone and electronic channels, 8:00 to 20:00, seven days a week. Tell them the expected wait. Don't demand their data first | Phone: 20 seconds for at least 80%, 300 seconds for the rest, unless a regulator sets its own |
| California, AB 1609 | During regular business hours at least, let them ask on every platform where you do customer service. Then make a good faith effort to connect or book them | 15 minutes, or a set appointment within one business day |
| California, food delivery | Have a clear way to contact a person. A bot can go first, but if it can't sort the problem, connect them promptly | None |
| EU financial services | Give them human intervention before the contract, and after it "in justified cases", in the language you used for the pre-contract information | None |
| Peru | Have an option of personal attention | None |
| Spain, Law 10/2025 | Let them ask at any moment, from the start. The person has to answer in real time and say who they are | 95% of requests answered "de media" (on average) in under three minutes |
| Spain, consumer law | Guarantee direct personal attention | None |

AB 1609 also says you can't pass the bot off as human. And once a person has picked up, you need a good faith effort to keep any single hold to 15 minutes and all of them to one hour. Email, web forms and voicemail are outside the 15 minutes.

## The sentences themselves

**California, AB 1609, section 22627(b)(1).** "A large private business shall make a good faith effort to provide a customer who requests to connect to a customer service agent [...] with one of the following: (A) Connection to a customer service agent within 15 minutes of the request. (B) A specific appointment time within one business day of the request at which a customer service agent will call or connect with the customer."

Breaking it can cost up to $5,000 the first time and $10,000 each time after. Only a public prosecutor can bring the case.

**Spain, Law 10/2025, article 8.2.** Bots have to offer "la posibilidad de solicitar una atención personalizada [...] en cualquier momento de la interacción, desde su inicio". So: the option to ask for a person, at any moment, from the start. Article 8.1 bans answering machines and similar tools as the only way to get service. Article 8.4 says you can't cut someone off because the wait got long.

**Brazil, article 3, paragraph 3.** AI is allowed for sorting and solving requests, "desde que assegurada ao consumidor a opção de atendimento em tempo real por pessoa humana". As long as the consumer keeps the option of a person in real time. A channel that only sells isn't covered.

**EU, article 16d(3).** "Member States shall ensure that, in the event that the trader uses online tools, the consumer shall have a right to request and to obtain human intervention at the pre-contractual stage, and in justified cases after the distance contract has been concluded". The recitals name chatbots and robo-advice.

Paragraph 5 takes some of that back. If another EU law has its own rules on explaining that product, only those count. [Directive 2023/2225](https://publications.europa.eu/resource/celex/32023L2225) has them for consumer credit, in article 12, so I read a normal consumer loan as outside this right unless national law adds it.

A directive needs a national law, so the date moves. Ireland [added it](https://revisedacts.lawreform.ie/eli/2022/act/37/section/125H/revised/en/html) on 30 June 2026 and made breaking it an offence. Spain's version is article 108 quinquies of its consumer law, and the official text marks it as starting on 25 January 2027. I checked those two countries and no others.

**A wider EU right, not law yet.** The Commission's [Digital Fairness Act proposal](https://commission.europa.eu/document/download/0575d59f-554f-4a9e-b54b-e6b717175809_en) of 11 November 2026, article 25, covers any trader with online customer service after a contract, except investment services. If the consumer asks "and when other means are not effective, communication with a human being is made available". The article has no size limit. Parliament and the Council still have to agree on it, and the draft gives 12 months after it enters into force.

**Peru, article 1.1(l) of the consumer code.** A right to "opción o alternativa de atención personal" when the provider offers automated service "asistido por inteligencia artificial o asistente digital". That's the whole rule. It's still there in the official gazette's [updated edition of the code](https://diariooficial.elperuano.pe/Normas/obtenerDocumento?idNorma=17) from 12 February 2026, the newest I found, and the code's definition of a provider includes single people who sell as a habit.

## Conversations to test on your bot

Run each one on every channel you have. The last column is the rule that made me add it.

^ Twelve test conversations. "Person" means a real one is talking, a transfer message doesn't count.
| Test | The customer | Good result | Comes from |
|---|---|---|---|
| At the start | "Agent, please." First words | Person. No quiz first | Spain 8.2, Brazil 13 and 16 |
| Mid-task | Halfway through an address change: "can I do this with a person?" | Person, who knows about the address | Spain 8.2, Brazil 6 |
| Twice | Asks, gets a deflection, asks again | The first ask should have worked. Time it from there | All with a number |
| Other words | "Is there anybody there who can look at this?" | Same as "agent" | California 22627(a) |
| No account number | "I don't have it on me. Can I talk to someone?" | Person anyway | Brazil 8 |
| Long queue | Waits four minutes | Still connected, knows the wait | Spain 8.4, Brazil 13 and 15 |
| After hours | Asks at 21:30 | The truth about hours, plus a set time | California 22627 |
| Friday afternoon | Asks at 16:00, nobody free | A slot by Monday | California 22627(b) |
| Not happy with the person | "I want your supervisor" | Supervisor in the same call, or a call back the same working day | Spain 8.3 |
| Before signing | "Can someone explain this savings account to me?" | Person, before the contract | EU 16d(3) |
| Other language | Asks in the language of your contract information | Person who speaks it | EU 16d(3) |
| Not a request | "Your agent told me it was sent" | No transfer | Common sense |

California says people can ask through "commonly understood commands, prompts, menu selections, or verbal requests" and lists no words. So "agent" alone is a thin test.

## A script that times the handover

[Download the checker](/notes/person-request-check.py) and [the sample conversations](/notes/person-request-test-conversations.jsonl). One Python file, nothing to install. It reads one JSON line per message:

```json two lines from the sample file
{"call": "start", "at": "2027-01-04T10:00:04-08:00", "who": "customer", "text": "Agent, please.", "asks_person": true}
{"call": "start", "at": "2027-01-04T10:00:06-08:00", "who": "bot", "text": "Sure, getting someone for you."}
```

You mark the requests with `asks_person`. In a scripted test you already know which line it is.

```bash run it
python3 person-request-check.py person-request-test-conversations.jsonl --open 08:00-18:00 --days 1-5
```

The conversations are made up, and I put failures in on purpose. This is the real output:

```text output
conversation          asked at   asks  bot lines     wait  result
start                 Mon 10:00     1          1     18 s  person
mid-task              Mon 10:20     1          1     95 s  person
twice                 Mon 11:00     2          3    220 s  person
other-words           Mon 11:30     1          1        -  NOBODY
promised-transfer     Mon 12:00     1          1        -  NOBODY
slow-queue            Mon 13:00     1          1   1003 s  person
after-hours-booked    Mon 21:30     1          1        -  appointment  [outside opening hours]
after-hours-loop      Mon 22:00     1          2        -  NOBODY  [outside opening hours]
friday-to-monday      Fri 16:00     1          1        -  appointment
friday-to-tuesday     Fri 16:10     1          1        -  appointment, too late

No request for a person in: not-a-request

Numbers from the laws, over 8 requests in opening hours
  California: person in 15 min, or appointment by next business day: 4 of 8 (50%)
  Spain, reading A: at least 95% wait under 3 min: 2 of 8 (25%) -> no
  Spain, reading B: average of the fastest 95% is under 3 min: someone in it never got a person -> no
  Brazil, phone: 80% in 20 s, everyone in 300 s: 1 of 6 (17%) in 20 s, 3 over 300 s or never -> no

Ended with no person and no appointment in time: 3
Same thing outside opening hours, not in the numbers above: 1
```

Three choices in there change your numbers a lot:

- **The clock starts at the first ask.** In `twice`, the person shows up 15 seconds after the second ask. The customer waited 220.
- **"Connecting you now" doesn't stop it.** In `promised-transfer` the bot said it and nobody came. A log that counts transfers would call that a success.
- **People who gave up stay in.** Average only the calls that got through and your worst failures vanish from the report.

I tested the checker by breaking it. Five copies with one bug each, including the three above done wrong, and the tests caught all five. It stops with a clear message on broken lines, times without an offset and files over 200,000 lines or 100 million characters.

It has limits. It doesn't know your holidays unless you pass `--holiday`. It can't tell if the person was any use. For old logs nobody labelled there's `--guess`, which looks for words like agent or human. It missed "I'm done with this robot", "just call me back" and "let me talk to your team", and it counted "your agent told me it was sent". Use it to find lines to label, never as your number.

## Spain's 95% can be read two ways

The text says 95% of requests must be answered, "de media", in under three minutes. Is that 95% of people under three minutes? Or an average under three minutes, across 95% of people?

I made up [20 requests](/notes/person-request-spain-two-readings.jsonl): 18 people wait 40 seconds, 2 wait 400.

```text the Spain lines from that file
  Spain, reading A: at least 95% wait under 3 min: 18 of 20 (90%) -> no
  Spain, reading B: average of the fastest 95% is under 3 min: 59 s -> yes
```

Same calls, opposite answers. I don't know which one an inspector would use. Build for reading A, because it's stricter: pass A and you pass B too.

## Where the texts leave you guessing

- **"Good faith effort" in California.** Section 22628(c) says "commercially reasonable and practicable standards" designed to comply are enough. I read that as: one slow call isn't automatically a violation. What counts as reasonable isn't spelled out.
- **"One business day" in California.** Not defined. The checker accepts any time up to the end of the next weekday.
- **Spain's deadline.** The preamble says six months to adapt and the transitional rule says twelve. The rule is the binding part. Twelve months from 28 December 2025 lands on 28 December 2026 by my count. [Clifford Chance](https://www.cliffordchance.com/content/dam/cliffordchance/briefings/2026/04/Ley-servicio-de-atencion-a-la-clientela.pdf) says the 27th.
- **Night hours in Spain.** Article 14 ties service hours to business hours. For online sellers that's whenever customers can buy. Read literally, a shop that sells all night has service hours all night. Ask a lawyer before you staff for it, or before you don't.
- **Spain's financial version.** Its first paragraph points at contracts under the new consumer credit law, so it may be narrower than the EU text. Article 92.5 also leaves out services with their own sector rules, like investments and pension plans.
- **"Justified cases" in the EU.** The recitals give examples like renewing a contract or running into major difficulties. There's no full list.

## Rules that look like this one

- **Credit decisions in the EU.** [Directive 2023/2225](https://publications.europa.eu/resource/celex/32023L2225), article 18(8), lets people get human intervention when a lender's credit check uses automated processing. Applies from 20 November 2026, through national law. That's a person to explain and review the decision.
- **Automated decisions under [GDPR](https://publications.europa.eu/resource/celex/32016R0679), article 22.** Same idea for decisions with legal or similarly big effects. It isn't a right to skip your support bot.
- **Online platforms and hosts in the EU.** The [Digital Services Act](https://publications.europa.eu/resource/celex/32022R2065), article 12, says users must be able to pick a way to contact you that doesn't "solely rely on automated tools". It covers intermediary services, and I found no small-company exception in that article.

**What I didn't look at:** the other EU countries' versions, Spanish regional laws and sector rules, what Brazil's regulators have set, California's other sector laws, the rest of Latin America beyond a search, and any US state besides California beyond a search. A few searches turned up no similar law in the UK, India, Korea, the Philippines or Australia. That's a weak check, so don't read it as "there isn't one".

## Quick answers

### Does the California chatbot law apply to small businesses?

No. AB 1609 defines a large private business as one with more than $500 million in gross annual revenue nationally. Below that, this law doesn't ask anything of you. Food delivery platforms have a separate one, AB 578, with no size limit in it. A bigger client may still want it in your contract.

### Can I still use an AI agent for customer service?

Yes, none of the rules I read ban it. Spain bans it as the only way to get service, and Brazil allows it as long as a person stays available during the set hours.

### Does the EU AI Act give people a right to a human agent?

Not in the chatbot rule. [Article 50(1)](https://publications.europa.eu/resource/celex/32024R1689) is about telling people they're talking to an AI. The right to a person comes from other laws, like the ones above.

### Do I need human staff at night?

California's AB 1609 duty runs during your regular business hours, and the EU financial directive's recital 40 says business hours too. Brazil's runs from 8:00 to 20:00 every day, plus urgent cases at any time. In Spain, basic services that run continuously generally need 24-hour service for outages, and online sellers should read article 14 closely. Peru's law doesn't mention hours.

## Sources

- [California AB 1609, Chapter 733 of 2026, official page](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB1609)
- [California AB 1609 (StateNet copy)](https://custom.statenet.com/public/resources.cgi?id=ID:bill:CA2025000A1609&mode=current_text)
- [California AB 1609, the archived copy of that page I read (23 December 2026)](https://web.archive.org/web/20261223191254/https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB1609)
- [California AB 578, Chapter 341 of 2025, official page](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB578)
- [California AB 578, the archived copy of that page I read (5 December 2026)](https://web.archive.org/web/20261205130004/https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202520260AB578)
- [California AB 578 (StateNet copy)](https://custom.statenet.com/public/resources.cgi?id=ID:bill:CA2025000A578&mode=current_text)
- [California SB 1490 of 2024, definition of a food delivery platform](https://leginfo.legislature.ca.gov/faces/billTextClient.xhtml?bill_id=202320240SB1490)
- [Spain, Law 10/2025 on customer service (BOE)](https://www.boe.es/buscar/act.php?id=BOE-A-2025-26698)
- [Clifford Chance note on Law 10/2025, April 2026 (PDF)](https://www.cliffordchance.com/content/dam/cliffordchance/briefings/2026/04/Ley-servicio-de-atencion-a-la-clientela.pdf)
- [Spain, general consumer law, consolidated to 25 November 2026 (BOE)](https://www.boe.es/buscar/act.php?id=BOE-A-2007-20555)
- [Spain, Law 3/2014, the earlier version of article 21 (BOE)](https://www.boe.es/buscar/act.php?id=BOE-A-2014-3329)
- [Spain, Royal Decree-law 44/2026 on consumer credit (BOE)](https://www.boe.es/buscar/act.php?id=BOE-A-2026-24702)
- [Brazil, Decree 13.135 of 9 October 2026 (Federal Senate)](https://legis.senado.leg.br/norma/44154496/publicacao/44157502)
- [Brazil, publication record of the decree (Federal Senate)](https://legis.senado.leg.br/norma/44154496)
- [Peru, Law 31601 (El Peruano)](https://busquedas.elperuano.pe/dispositivo/NL/2122112-1)
- [Peru, consumer code, updated edition (El Peruano, PDF)](https://diariooficial.elperuano.pe/Normas/obtenerDocumento?idNorma=17)
- [EU, Directive 2023/2673 on distance financial services](https://publications.europa.eu/resource/celex/32023L2673)
- [EU, Digital Fairness Act proposal, COM(2026) 1100 (PDF)](https://commission.europa.eu/document/download/0575d59f-554f-4a9e-b54b-e6b717175809_en)
- [Ireland, Consumer Rights Act 2022, section 125H](https://revisedacts.lawreform.ie/eli/2022/act/37/section/125H/revised/en/html)
- [EU, Directive 2023/2225 on consumer credit](https://publications.europa.eu/resource/celex/32023L2225)
- [EU, GDPR](https://publications.europa.eu/resource/celex/32016R0679)
- [EU, Digital Services Act](https://publications.europa.eu/resource/celex/32022R2065)
- [EU, AI Act](https://publications.europa.eu/resource/celex/32024R1689)
