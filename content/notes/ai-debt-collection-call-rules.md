---
name: Rules for AI debt collection calls
kind: Rules
short: Call hours, call limits, consent, recording and caller ID for AI collections calls in the US and India, from the official texts.
metaTitle: AI Debt Collection Calls: US and India Rules (2027 Update)
metaDesc: Hours, call limits, consent and recording rules for AI debt collection calls in the US and India. RBI's new recovery rules start 1 January 2027.
h1: AI debt collection calls: the US and India rules your agent has to follow
published: 2026-12-23
updated: 2026-12-23
order: 13
group: Reference
services: debt-collection-ai, voice-ai-agents, pci-dss-soc2-compliance
related: ai-voice-calls-india-trai-a2p-declaration, ai-voice-agent-card-payments, ai-agent-test-cases, legal-right-to-human-instead-of-ai-agent, how-long-to-keep-ai-agent-call-recordings-transcripts-logs
---

Using AI doesn't get you out of any collections rule. In the US, an AI voice counts as an artificial voice, so you generally need consent first, and Regulation F puts limits on when and how often you call. In India, RBI's new recovery rules start on 1 January 2027: calls only between 8am and 7pm, every call recorded, and records kept for six months.

## The short version

^ Checked against the official texts on 23 December 2026. The RBI rules in the India column apply from 1 January 2027. This is an engineer's summary, not legal advice.
| Topic | United States | India |
|---|---|---|
| Does AI change anything? | Yes. The FCC says AI voices are "artificial" voices, so you need the person's [prior consent](https://docs.fcc.gov/public/attachments/FCC-24-17A1.txt) unless an exemption applies | RBI's text doesn't mention AI at all. It puts the duties on the [bank](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0) or [NBFC](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13672&Mode=0) |
| Hours | Before 8am and after 9pm, [where the person is](https://www.consumerfinance.gov/rules-policy/regulations/1006/6/), is treated as inconvenient | [8am to 7pm](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0) only, unless the borrower expressly asked for another time. Messages count too |
| How often | More than [7 calls in 7 days](https://www.consumerfinance.gov/rules-policy/regulations/1006/14/) about one debt is presumed to break the rule. So is calling within 7 days of actually talking about it | No number. "[Excessively calling / messaging](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0)" is banned |
| What you say first | First contact: this is [an attempt to collect a debt](https://www.consumerfinance.gov/rules-policy/regulations/1006/18/) and information will be used for that. After that: this is from a debt collector. Artificial-voice calls also have to [say who's calling](https://www.law.cornell.edu/cfr/text/47/64.1200) | "[Threatening and / or anonymous calls](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0)" are banned |
| Your number | Artificial-voice calls must [give a phone number](https://www.law.cornell.edu/cfr/text/47/64.1200) | Banks, NBFCs and insurers had to move service and transactional calls to [1600-series numbers](https://trai.gov.in/sites/default/files/2025-11/PR_No.135of2025.pdf) in early 2026 |
| Recording | You don't have to record. If you do, [keep it 3 years](https://www.consumerfinance.gov/rules-policy/regulations/1006/100/) after the call | Calls have to be recorded, both the ones you make and the ones borrowers make to you. [Keep records six months](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0), and take steps like telling the borrower |
| When they say stop | A written request means [stop, with narrow exceptions](https://www.consumerfinance.gov/rules-policy/regulations/1006/6/). They can also tell you [not to use the phone](https://www.consumerfinance.gov/rules-policy/regulations/1006/14/). Withdrawn consent has to be honoured within [10 business days](https://www.law.cornell.edu/cfr/text/47/64.1200) | A request to avoid a certain time should [normally be honoured](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0) |

## New in India from 1 January 2027

On 6 August 2026 RBI changed the recovery rules for [commercial banks](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0) (Fourth Amendment Directions) and [NBFCs](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13672&Mode=0) (Third Amendment Directions). Small finance banks, payments banks and regional rural banks have their own versions. The parts that matter if software makes your calls:

- Calls and visits only from 08:00 to 19:00, unless the borrower expressly asked for another time. Messaging outside those hours is on the list of harsh practices.
- The lender has to log the time and number of calls and keep a recording. Six months, or longer if the case is in court.
- Talk about the dues only with the borrower or guarantor. Harassing relatives, friends or co-workers is banned.
- Lending service providers with a yearly turnover of ₹500 crore or more can now get their own [1601-series numbers](https://trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf) for service calls. TRAI opened that in November 2026.
- The lender has to list its recovery agencies on its website and update the list within seven days of a change.
- Recovery agents need a certificate from the Indian Institute of Banking and Finance. The text defines an agent as "a representative of a recovery agency" and doesn't say what that means for a bot. Ask your compliance team before you assume either way.

## US rules that catch AI agents out

- **Time zones.** If someone's phone number and address point to different time zones, the [official comments](https://www.consumerfinance.gov/rules-policy/regulations/1006/6/) say to call only when it's a fine time in all of them.
- **Counting.** The 7-in-7 limit is per person and per debt. Calls that never connect to the dialled number [don't count](https://www.consumerfinance.gov/rules-policy/regulations/1006/14/).
- **Language.** If the call is in Spanish, the required disclosures [have to be in Spanish too](https://www.consumerfinance.gov/rules-policy/regulations/1006/18/).
- **Your own debts.** Regulation F is about debt collectors. A lender collecting its own debts under its own name is [generally outside it](https://www.consumerfinance.gov/rules-policy/regulations/1006/2/). The FCC rule on artificial voices has no such carve-out for lenders in the ruling I read.
- **Saying "I'm an AI".** The FCC [proposed a rule](https://www.federalregister.gov/documents/2024/09/10/2024-19028/implications-of-artificial-intelligence-technologies-on-protecting-consumers-from-unwanted-robocalls) for this in 2024. The Federal Register still shows only the proposal. States can have their own rules, and I haven't covered those here.

## Put the rules in code, and let the model do the talking

I built [collections voice agents](/industries/debt-collection-ai) that handle 100K+ calls and chats a month. The one idea I'd push hardest: the model can choose the words, but it never decides whether a call is allowed.

^ Where each rule should live.
| Rule | Where it goes |
|---|---|
| Hours | A check right before dialling, using the person's time zone. If you're not sure of the zone, use the strictest one |
| Call limits | A counter per person and per debt that every dialler shares, human ones included |
| Opening disclosure | A fixed line that plays before the model gets a turn |
| Who's on the line | An identity check that has to pass before anyone mentions a debt |
| Stop requests | A classifier on everything the caller says. The flag is saved before the call ends, and texts and emails check it too |
| Records | Call log, recording and transcript, with a delete date set by country |

## Calls to test before you launch

- A call queued at 6:58pm in India that would connect at 7:01pm.
- The eighth call in seven days about the same debt.
- "Please don't call me again", said politely, in the middle of another sentence.
- The same thing in a different language.
- Someone else picks up and asks what it's about.
- "Am I talking to a robot?" Have it tell the truth.
- The borrower wants to pay by card right now. [Keep that away from the model](/notes/ai-voice-agent-card-payments).

To find the rest, [pull tests from your real calls](/notes/ai-agent-test-cases).

## Quick answers

### Is it legal to use AI for debt collection calls?

In the US and India, none of the rules I checked ban it. In the US you need prior consent for calls with an AI voice unless an exemption applies, plus the usual Regulation F limits. In India, RBI's recovery rules apply to the lender however the call is made. Check with a lawyer for your case.

### Does an AI caller have to say it's an AI in the US?

There's no final federal rule for that as of 23 December 2026. The FCC proposed one in 2024 and it hasn't been adopted. State laws can differ. I'd have the agent say it anyway, and always tell the truth when asked.

### What time can debt collectors call in India?

From 1 January 2027, RBI's directions for commercial banks and NBFCs allow recovery calls and visits only between 8am and 7pm, unless the borrower has expressly asked for another time.

## Sources

- [RBI: Commercial Banks, Responsible Business Conduct, Fourth Amendment Directions, 2026](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0)
- [RBI: NBFCs, Responsible Business Conduct, Third Amendment Directions, 2026](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13672&Mode=0)
- [TRAI: 1600-series for banks, NBFCs and funds (19 November 2025)](https://trai.gov.in/sites/default/files/2025-11/PR_No.135of2025.pdf)
- [TRAI: 1600-series for insurers (17 December 2025)](https://www.trai.gov.in/sites/default/files/2025-12/PR_No.151of2025.pdf)
- [TRAI: 1601-series for more sectors, including lending service providers (27 November 2026)](https://trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf)
- [FCC 24-17: AI voices are artificial voices (February 2024)](https://docs.fcc.gov/public/attachments/FCC-24-17A1.txt)
- [FCC proposed rule on AI-generated calls (September 2024)](https://www.federalregister.gov/documents/2024/09/10/2024-19028/implications-of-artificial-intelligence-technologies-on-protecting-consumers-from-unwanted-robocalls)
- [47 CFR 64.1200: rules for artificial-voice calls](https://www.law.cornell.edu/cfr/text/47/64.1200)
- [Regulation F, 1006.6: times, places and stop requests](https://www.consumerfinance.gov/rules-policy/regulations/1006/6/)
- [Regulation F, 1006.14: call limits](https://www.consumerfinance.gov/rules-policy/regulations/1006/14/)
- [Regulation F, 1006.18: disclosures](https://www.consumerfinance.gov/rules-policy/regulations/1006/18/)
- [Regulation F, 1006.100: keeping records](https://www.consumerfinance.gov/rules-policy/regulations/1006/100/)
