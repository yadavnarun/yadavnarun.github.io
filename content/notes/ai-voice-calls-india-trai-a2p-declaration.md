---
name: India's A2P rule for AI voice calls
kind: Rules
short: Outbound AI calls in India have to be declared to your telecom operator first. The clauses, the dates, and the ten-day gap in the Gazette.
metaTitle: TRAI A2P Rule: Do AI Voice Calls Need a Declaration?
metaDesc: Outbound AI voice calls in India must be declared to your operator first. TRAI's exact words, what's in force, who must act, and the Gazette date problem.
h1: AI voice calls in India: what TRAI's A2P declaration rule actually says
published: 2026-12-26
updated: 2026-12-26
order: 23
group: Reference
services: voice-ai-agents, debt-collection-ai
related: ai-debt-collection-call-rules, ai-voice-agent-card-payments, voice-agent-rollback-calls-in-progress
---

Yes, if your software places the call. Since November 2026, regulation 4 of TRAI's commercial communications rules says every sender must tell its telecom operator in advance that it uses A2P (application-to-person) calls, and which numbers they come from. Undeclared calls are treated as spam. Having a live human on the line doesn't get you out of it. The 5 paise per minute charge that came with the rule is on hold.

## What's in force, clause by clause

I read the [Gazette copy of the Third Amendment](https://egazette.gov.in/WriteReadData/2026/276548.pdf) (5 of 2026), which changes the 2018 regulations (TCCCPR 2018 for short), and the [Gazette copy of the Fourth](https://egazette.gov.in/WriteReadData/2026/277766.pdf) (9 of 2026). Quotes are from the English text, which wins if the Hindi differs.

^ Status as checked on 24 December 2026. "Starts" is counted from publication in the Official Gazette. This is an engineer's reading, not legal advice.
| Clause | Exact words | Starts | Who has to act |
|---|---|---|---|
| 2(ea), definition | "a voice call that is initiated by an application, software system, or automated platform without direct human dialling and delivered to an individual telecom subscriber, including using autodialling, robo-calls and/ or pre-recorded/ artificial voice technologies" | After 30 days. In force | Nobody. It defines the term |
| 4, declaration | "Every Sender shall declare to the Originating Access Provider (OAP), in advance, about the use of Application-to-Person (A2P) calls, along with the details such as Calling Line Identification (CLI) ranges" | After 60 days. In force | You, the sender. Your operator records it on the DLT platform, the shared ledger operators run |
| 4, proviso | "any such call made by a Sender without prior declaration to the OAP, shall be treated as Unsolicited commercial communication" | After 60 days. In force | Your operator "shall take action" |
| 21A, spam flags | Operators flag a caller ID as "Suspected high probability UCC CLI" | After 30 days. In force | Operators |
| 25, complaints | "corroborate the complaint data with the data of Senders detected as suspected of sending UCC" | After 90 days. From 28 December 2026 at the latest, see below | Operators |
| 35A, charge | "upto Rs. 0.05 (five paisa only) per minute" | On hold. No date set | Operators, between themselves |

UCC means unsolicited commercial communication. The OAP is the operator that gave you the numbers.

The charge is easy to get wrong. It was due to start with the declaration. Then the Fourth Amendment said 35A starts "from such date as the Authority may, by notification in the Official Gazette, appoint". I checked TRAI's [regulations list](https://www.trai.gov.in/release-publication/regulations) and its December press releases on 24 December and found no such date.

## The Gazette has two dates on it

Every deadline here counts from "the date of their publication in the Official Gazette". The regulation never prints that date as a calendar day. The Gazette copy gives you two candidates:

- The masthead says Friday, 18 September 2026, issue No. 561.
- The ID on the same page is CG-DL-E-28092026-276548, which has 28 September in it, and the PDF's own metadata says it was created on 28 September 2026 at 18:43 IST.

^ My arithmetic. TRAI hasn't published these days that I could find. "After 60 days" is read as day 61.
| Group | Counting from 18 September | Counting from 28 September |
|---|---|---|
| After 30 days | 19 October 2026 | 29 October 2026 |
| After 60 days, the declaration | 18 November 2026 | 28 November 2026 |
| After 90 days | 18 December 2026 | 28 December 2026 |

I think the later column is the stronger reading. In [Chatha Rice Mills](https://api.sci.gov.in/supremecourt/2020/1226/1226_2020_33_1501_24054_Judgement_23-Sep-2020.pdf) (2020) the Supreme Court applied a notification from the moment it was uploaded to the e-Gazette. The judgment also quotes a 2015 government memo: "The date of publishing shall be the date of e-publication on official website by way of electronic gazette". That's my inference. I found no ruling on this regulation.

What it changes:

- **The declaration is in force on both counts.** Declare now.
- **The 90-day items are settled from 28 December 2026.** Between 18 and 27 December they're only in force on the earlier count.
- **Calls made between 18 and 27 November are the grey area.** If someone challenges those, ask a lawyer which date applies.

The Fourth Amendment has the same split: masthead 4 November, ID and file date 7 November. Both come before the charge could have started, so on either count 35A never kicked in.

There wasn't a free-for-all before November either. The [February 2025 version of regulation 4](https://www.trai.gov.in/sites/default/files/2025-02/Regulation_12022025.pdf) already said senders must notify the operator "in advance, about the use of Auto Dialer or Robo-Calls as well as the intended objective of such calls in writing". The 2026 version adds the number ranges, the DLT record, and the line that makes undeclared calls spam.

## Does your kind of call count?

The definition turns on who starts the call. What happens after pickup doesn't come into it.

^ Rows marked "inference" are mine. The others follow the text or TRAI's reasoning.
| Call | A2P? | Why |
|---|---|---|
| AI agent dials a customer | Yes | Software starts it, and artificial voice is named |
| Dialler calls, then connects a human | Yes | TRAI was asked to exclude live agents and refused |
| AI calls back after a web form | Yes, inference | Software still starts it. A stakeholder asked for requested callbacks to be left out, and the final text has no such exception |
| Reminder or service call, no selling | Yes | TRAI says the rules "apply to all A2P calls" |
| Human clicks a number, software connects it | Unclear | "Without direct human dialling" doesn't settle it. One company [asked for click-to-call to be left out](https://www.trai.gov.in/sites/default/files/2026-04/MyOperator_Response_TCCCPR_3rd_Amendment_2026_v2.pdf), and the final text has no such exception. I'd declare, and ask your operator in writing |
| Customer calls you, AI answers | No, inference | The customer started it. The amendment never discusses inbound AI agents |
| Inbound AI later places a call out | Yes, inference | The second call is a new one, started by software |

On live agents, TRAI's reason is blunt: "it will be technically not feasible for the Access Providers to identify in which case there is human agent participating in the A2P, and in which case it is not." It adds that calls from the designated series don't pay the charge anyway, then says there's "no necessity of any change" to the definition.

## Who declares, you or your voice vendor?

The duty sits on the "Sender", and [the definition](https://www.trai.gov.in/sites/default/files/2026-11/CR_10112026.pdf) is wide. It covers whoever owns the number, whoever made the call or "caused" it to be made, and whoever's goods or services are being offered. So a business and its calling vendor can both fit. That's my reading.

TRAI also says that if an intermediary's numbers are used for spam, operators act against the intermediary's telecom resources, "without prejudice to any other regulatory action" against the business.

If your vendor says it's handled, ask to see the operator's confirmation, with the number ranges on it.

## Declaring doesn't make any number OK

Regulation 3 is separate. Commercial calls have to come from registered senders using number series set aside for them.

^ Series named in TRAI's own releases.
| Series | For | Used by |
|---|---|---|
| 140 | [Promotional calls](https://www.trai.gov.in/sites/default/files/2026-07/PR_No91of2026.pdf) | Any sector, after registering |
| 1600 | [Service and transactional calls](https://www.trai.gov.in/sites/default/files/2026-07/PR_No91of2026.pdf) | Banking, finance and insurance entities, and government |
| 1601 | Service and transactional calls | [Utilities, courier and logistics](https://www.trai.gov.in/sites/default/files/2026-08/PR_No113of2026_1.pdf) first, then [more sectors](https://www.trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf) from November 2026, with size limits |

These series are exempt from the 35A **charge**. Regulation 4 has no matching exception, so I'd declare A2P calls from 140, 1600 and 1601 numbers too. That's an inference from what the clause leaves out.

Consent is separate again. Nothing in regulation 4 says a declared call can skip consent or do-not-disturb preferences. If you collect debts, India's [call hours and recording rules](/notes/ai-debt-collection-call-rules) come on top.

## What happens if you skip it

Regulation 4 points to "the provisions of these regulations" and doesn't name a penalty. The ladder for complaints against unregistered callers, in regulation 25, looks like this:

1. Five unique complaints in ten days, or three plus a spam flag, and the operator suspends outgoing service on the numbers used and opens an investigation. The Annexure puts matching complaints with flags in the 90-day group.
2. You get five business days to answer.
3. First violation: outgoing service barred for 15 days on **all** your telecom resources, "irrespective of whether those telecom resources were actually used or not".
4. After that: everything disconnected for one year, plus a blacklist.

Step 3 is the scary one. If your human team's lines are in the same company's name, one bad AI campaign could take them down too. If the numbers were allotted to your vendor, regulation 25 aims at the vendor's lines.

There's a second route that needs no complaints. Under 21A, already in force, five or more of your numbers flagged within ten days gets your KYC (identity records) rechecked. The second time, operators check in person, and a mismatch or misuse means the same 15-day bar on everything. After that, misuse means the one-year cut-off.

Not declaring can also be caught without a complaint. TRAI's memorandum says that if it's "detected so upon investigation/inspection, all such calls shall be treated as UCC". It doesn't say which step of either ladder applies.

## What to send your operator

I found no TRAI form or format for the declaration. The clause only names number ranges, plus "any other details as specified by the Authority from time to time". This is what I'd send. Lines marked * go beyond what the clause names.

```text a2p-declaration.txt
To: [operator that issued the numbers]
Subject: Declaration of A2P calls under regulation 4, TCCCPR 2018

Sender's legal name: *
Sender's DLT registration ID: *
We use A2P calls from the CLI ranges below.

CLI range | Series (140/1600/1601/other) | Purpose * | AI voice, recorded, or dialler to human *
          |                              |           |

Vendor placing the calls, if any: *
Date of first A2P call from each range: *

Please confirm in writing:
1. The date this declaration was received.
2. That it is recorded on the DLT platform, with these ranges.
3. Any other details you need from us.
4. How we add or remove a range.
```

Then put the declared ranges in your dialler as an allowlist. If a caller ID isn't on it, the call doesn't go out. New numbers get bought in a hurry, and that's how an undeclared one slips in.

## Quick answers

### Does TRAI require an AI caller to say it's an AI?

I found no such rule in the Third Amendment. The declaration goes to the operator, and where its reasoning talks about disclosure, it means spam flags and call-blocking apps. Other laws may apply to your sector. I'd have the agent say it anyway.

### Do inbound AI voice agents need an A2P declaration?

Probably not for calls the customer places. The definition covers calls "initiated by an application, software system, or automated platform". That's an inference, because TRAI doesn't discuss inbound agents in the amendment. Any callback your software makes is a different call.

### Is the 5 paise A2P charge active?

No, as of 24 December 2026. The Fourth Amendment put regulation 35A on hold until TRAI picks a date in the Gazette. When it starts, it's a charge between operators, capped at Rs 0.05 per minute. Whether yours passes it on is between you and them.

## Sources

- [Gazette of India: TCCCPR Third Amendment, 5 of 2026](https://egazette.gov.in/WriteReadData/2026/276548.pdf)
- [Gazette of India: TCCCPR Fourth Amendment, 9 of 2026](https://egazette.gov.in/WriteReadData/2026/277766.pdf)
- [TRAI: Press Release 119 of 2026 on the Third Amendment](https://www.trai.gov.in/sites/default/files/2026-09/PR_No119of2026.pdf)
- [TRAI: consolidated TCCCPR 2018, November 2026, for reference only](https://www.trai.gov.in/sites/default/files/2026-11/CR_10112026.pdf)
- [TRAI: MyOperator's comments on the draft, April 2026](https://www.trai.gov.in/sites/default/files/2026-04/MyOperator_Response_TCCCPR_3rd_Amendment_2026_v2.pdf)
- [TRAI: TCCCPR Second Amendment, February 2025](https://www.trai.gov.in/sites/default/files/2025-02/Regulation_12022025.pdf)
- [TRAI: list of regulations, checked 24 December 2026](https://www.trai.gov.in/release-publication/regulations)
- [TRAI: 140 and 1600 series, 10 July 2026](https://www.trai.gov.in/sites/default/files/2026-07/PR_No91of2026.pdf)
- [TRAI: 1601 series, phase one, 10 August 2026](https://www.trai.gov.in/sites/default/files/2026-08/PR_No113of2026_1.pdf)
- [TRAI: 1601 series, phase two, 27 November 2026](https://www.trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf)
- [Supreme Court of India: Union of India v. G.S. Chatha Rice Mills, 23 September 2020](https://api.sci.gov.in/supremecourt/2020/1226/1226_2020_33_1501_24054_Judgement_23-Sep-2020.pdf)
