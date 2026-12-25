---
name: Uptime promises for voice agents
kind: Rules
short: What 23 LLM, speech, phone and agent platform services put in writing about uptime, and what that adds up to for one phone call.
metaTitle: AI Voice Agent Uptime SLA: What Vendors Put in Writing
metaDesc: Uptime numbers, downtime rules and credit caps for 23 LLM, speech, phone and agent platform services, quoted from their own pages. Plus a calculator.
h1: AI voice agent uptime: what the vendors commit to in writing, and what you can promise
published: 2026-12-26
updated: 2026-12-26
order: 32
group: Reference
services: voice-ai-agents, architecture-review, ai-automation
related: llm-failover-lost-tool-calls, voice-agent-rollback-calls-in-progress, questions-to-ask-ai-consultant, voice-agent-stops-hearing-caller-silent-websocket, legal-right-to-human-instead-of-ai-agent, how-many-human-agents-after-ai-takes-calls, ai-phone-agent-how-many-simultaneous-calls-buffer, ai-agent-was-down-are-missed-messages-lost-by-channel, ai-agent-stopped-credits-ran-out-zero-balance
---

Chain five layers that each keep a typical written number and the whole call comes out at 99.15% to 99.5% a month. That's roughly 3.6 to 6 hours of allowed downtime. A perfect LLM backup gets my example to 99.65%. Plenty of vendors publish less than you'd think: of 23 services I checked on 25 December 2026, I found both an uptime number and a credit percentage for 11. None of those 11 is an agent platform.

## What each vendor has in writing

I read the SLA, the terms and, where those had no number, the vendor's own product or plans page. "No public SLA found" and "Not found" mean exactly that: I looked on the public pages and didn't see it. Enterprise customers can have private terms I can't see. Rows are alphabetical, and this isn't legal advice.

### The LLM

^ LLM services, checked 25 December 2026. Quotes link to the page they come from.
| Service | Written number | Who and what it covers | What counts as down | What's left out | Most you get back | In their words |
|---|---|---|---|---|---|---|
| Amazon Bedrock | 99.9% a month, per region | Bedrock APIs. No plan named | Each 5-minute slot is scored by its share of requests that didn't return a 500, then averaged | Causes outside AWS's control, your own config, software that makes the model crash repeatedly | 100% (below 95%). First step is 10% | "[any Request that returns a 500 error code](https://aws.amazon.com/bedrock/sla/)". Dated 4 October 2023 |
| Anthropic Claude API | No public SLA found. Old Priority Tier: a 99.5% target | Priority Tier is no longer sold. Standard gets "best-effort availability" | Not found | Not found | Not found | "[Priority Tier targets 99.5 percent uptime](https://platform.claude.com/docs/en/api/service-tiers)" |
| Google Gemini on Google Cloud | 99.5% a month, or **95%** for models on the short-term list | `generateContent` and `streamGenerateContent` | More than 5% of valid requests return a 5xx, for 5 minutes or more in a row | Pre-release features, requests grounded with Google Search, quota errors, deadlines shorter than the default | 50% | "[the SLO’s Uptime Percentage will be 95%](https://cloud.google.com/vertex-ai/generative-ai/sla)". Dated 7 December 2026 |
| Microsoft Foundry Models | 99.9% a month | Models sold by Azure, which [includes all Azure OpenAI models](https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure). Not the Developer tier | Share of requests that return an error code, worked out per minute, then averaged | Previews, going over quota, third-party software, network trouble outside their data centres, a monthly maintenance window | 25% (below 99%) | "[The Developer tier of the Foundry Models service is not covered by this SLA](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services)". Dated December 2026 |
| OpenAI API | 99.9% on Scale Tier and [Fast mode](https://openai.com/api-fast-mode/). Standard: no public number found | Enterprise customers. Fast mode is the old Priority processing | Not found | Not found. Fast mode traffic that gets downgraded to Standard isn't eligible | Credits exist, percentage not found | "[Scale Tier traffic offers a 99.9% uptime SLA](https://openai.com/api-scale-tier/)" |

### Speech

^ Speech-to-text and text-to-speech, checked 25 December 2026.
| Service | Written number | Who and what it covers | What counts as down | What's left out | Most you get back | In their words |
|---|---|---|---|---|---|---|
| Amazon Polly and Transcribe | 99.9% a month, per region | Each service's API. No plan named | Each 5-minute slot is scored by its share of requests without a 5xx, then averaged | Causes outside AWS's control, your own config or inputs | 100% (below 95%). First step is 10% | "[any Request that returns an error code in the 5xx range](https://aws.amazon.com/ai/services/language-sla/)". Dated 28 November 2023 |
| AssemblyAI | 99.9% a month | Customers with an order form | Not defined in the SLA. The FAQ says when "a significant number of requests" fail. Credits count whole hours | Announced maintenance, their regular maintenance windows, third-party connections | 10% (1% per full hour) | "[up to a maximum of ten (10) Service Credits in a given calendar month](https://www.assemblyai.com/legal/service-level-agreement)". Dated 13 April 2026 |
| Cartesia | No public SLA found. Product page says 99.9% | The page doesn't say which plan | Not found | Not found. The terms are "as is" and "as available" | Not found | "[A 99.9% uptime SLA.](https://www.cartesia.ai/learn/cartesia-sonic)" |
| Deepgram | No public SLA found. Product pages say 99.9% and [99.99%](https://deepgram.com/platform) | Deepgram Dedicated, the single-tenant product | Not found | Not found. The [terms](https://deepgram.com/terms) are "as is" and "as available" | Not found | "[99.9% uptime, backed by enterprise-grade SLAs](https://deepgram.com/dedicated)" |
| ElevenLabs speech API | No public SLA found | Enterprise gets custom terms | Not found | Not found. The [terms](https://elevenlabs.io/terms-of-use) are "as is" and "as available" | Not found | "[Custom terms & assurance around DPA/SLAs](https://elevenlabs.io/pricing)" |
| Google Speech-to-Text and [Text-to-Speech](https://cloud.google.com/text-to-speech/sla) | 99.9% a month, each | Each service. No plan named | More than 5% of valid requests return an HTTP 500, for 1 minute or more | Alpha and beta features, quota errors, third-party software | 50% | "[a period of one or more consecutive minutes of Downtime](https://cloud.google.com/speech-to-text/sla)". Dated 9 January 2020 (Speech-to-Text) |
| Microsoft Azure AI Services | 99.9% a month | Foundry Tools APIs. The section doesn't list Speech by name, so check | Failed requests divided by all requests. Repeats within 5 minutes of an error don't count | Previews, going over quota, third-party software, network trouble outside their data centres, a monthly maintenance window | 25% (below 99%) | "[Total Transaction Attempts less Failed Transactions divided by Total Transaction Attempts](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services)". Dated December 2026 |

### The phone line

^ Phone and calling services, checked 25 December 2026.
| Service | Written number | Who and what it covers | What counts as down | What's left out | Most you get back | In their words |
|---|---|---|---|---|---|---|
| Amazon Connect Customer | 99.99% a month, per region | Credits need Enterprise Support and a Well-Architected Review | A 5-minute slot where every contact flow fails, in all your instances | Phone carriers, internet, your own config and load tests | 100% (below 95%). First step is 5% | "[all contact flows fail to execute for inbound and outbound calls](https://aws.amazon.com/connect/sla/)". Dated 28 April 2026 |
| Plivo | The [SLA page](https://www.plivo.com/legal/sla/) has no uptime number. Sales page says 99.99% | The sales page says "available", without a plan | Not found | Phone carriers and third-party services, for support | Not found | "[We offer a 99.99% uptime SLA](https://www.plivo.com/twilio-alternative/)". Dated 20 December 2024 (SLA page) |
| SignalWire Cloud | 99.95% a month | Each account | 5-minute periods marked unavailable by SignalWire's own monitoring | Carriers, scheduled maintenance, beta features, single failed calls | 10% | "[an isolated incident/failure (e.g., a single failed call)](https://share.signalwire.com/hubfs/PDFs/Service-Level-Agreement.pdf)". Dated 1 January 2026 |
| Sinch | 99.95% a month | Messaging, voice, video and verification, on an order form | 1 minute or more of not answering requests or not placing calls | Announced maintenance, congestion or failure in other networks | No credit in the document | "[Sinch will use reasonable endeavours that the Service will be available](https://sinch.com/legal/terms-and-conditions/other-sinch-terms-conditions/messaging-service-level-agreement-sla/)". Dated 16 December 2026 |
| Telnyx | 99.99% on a summary page. The [terms](https://telnyx.com/terms-and-conditions-of-service) have no number | Core voice and messaging | Monthly minutes, but "downtime" isn't defined | Maintenance with 72 hours' notice, internet routing outside Telnyx | 50% (below 99%) | "[99.99% uptime SLA for core voice and messaging services](https://telnyx.com/ai/sla.md)". Dated 21 April 2026 |
| Twilio APIs | 99.95% a month. 99.99% with Enterprise Edition | All APIs branded Twilio | Minutes the API is "unavailable for use" | Anything under 5 minutes, carriers, announced and emergency maintenance, beta | 10%, not counting carrier fees | "[is less than five (5) minutes of continuous unavailability](https://www.twilio.com/en-us/legal/service-level-agreement/twilio-apis)". Dated 9 April 2026 |

### The agent platform

^ Voice agent platforms, checked 25 December 2026.
| Service | Written number | Who and what it covers | What counts as down | What's left out | Most you get back | In their words |
|---|---|---|---|---|---|---|
| Bland | 99.9% on the [plans page](https://www.bland.ai/pricing). The terms have no number | All three plans on that page | Not found | Not found | Not found | "[PROVIDED "AS IS" WITHOUT WARRANTIES OF ANY KIND](https://www.bland.ai/legal/terms)". Dated 30 November 2026 (terms) |
| ElevenAgents (ElevenLabs) | No public SLA found | The terms mention commitments, "if any" | Not found | Phone connectivity, and any system you plug in yourself | Not found | "[service level commitments do not apply to telecommunications connectivity](https://elevenlabs.io/agents-terms)". Dated 9 October 2026 |
| LiveKit Cloud | 99.99% on the [plans page](https://livekit.com/pricing), as an objective | LiveKit's realtime network, on all four plans | Not found | Not found | None, unless you have a separate Enterprise agreement | "[service objectives only and do not entitle Customer to service credits](https://livekit.com/legal/terms-of-service)". Dated 19 November 2026 (terms) |
| Retell AI | 99.5% in the terms. The [docs](https://docs.retellai.com/reliability/reliability-overview) say over 99.9% | Everyone on the standard terms | Not defined | Up to 6 hours of maintenance a month, force majeure | No credit in the terms | "[commercially reasonable efforts to maintain at least 99.5% uptime](https://www.retellai.com/legal/terms-of-service)". Dated 25 October 2026 (terms) |
| Vapi | 99% or 99.9%, on the [plans page](https://vapi.ai/pricing) | 99% with Pro, 99.9% with Premier. No number on the others | Not found | The terms point to a separate SLA, which I couldn't find in public. Third-party providers you turn on or bring yourself are out | Not found | "[Except as provided under a service level agreement](https://vapi.ai/terms-of-service)". Dated 14 September 2026 (terms) |

All 23 rows are in [voice-agent-sla-table.csv](/notes/voice-agent-sla-table.csv), with the check date and the quote for each. Bandwidth and Vonage aren't in there because their legal pages returned a 403 to me.

## Four things to check before you copy a number

**Which model.** Google's SLA has a footnote: models on its short-term list get 95%, which allows 36 hours of downtime a month. On the day I checked, [that list](https://docs.cloud.google.com/gemini/platform/models/model-versions) included `gemini-4-hydrogen`, `gemini-3.7-flash` and `gemini-3.6-flash`. `gemini-3.8-flash` was on the longer list, so it gets 99.5%.

**Whether speech-to-speech is covered at all.** Google's SLA names two methods, `generateContent` and `streamGenerateContent`. The [Live API](https://docs.cloud.google.com/gemini-enterprise-agent-platform/reference/models/live-api), the one you'd use for a realtime voice agent, runs over a WebSocket with different messages, and the SLA doesn't mention it. OpenAI's Scale Tier and Fast mode pages don't mention Realtime models either. They could still be covered somewhere I didn't find, so ask in writing.

**Which page wins.** Retell's docs say over 99.9%, its terms say 99.5%, and the terms say they control if there's a conflict with an order form or SLA, unless that document says otherwise. AssemblyAI's SLA measures by month, while its [FAQ](https://www.assemblyai.com/docs/faq/what-is-your-api-uptime-sla) says uptime is measured by year. A bad day that breaks a monthly 99.9% can fit inside a yearly one.

**What maintenance does to it.** 99.5% with up to six hours of maintenance left out really allows 574 minutes off in a 30-day month. That's 98.67%, if the percentage only applies to the time that counts.

## The same month, scored four ways

The definition of downtime matters as much as the number. I made up one bad month: a 4-minute blip every day, one 30-minute outage, and six hours where 4% of requests fail. Then I scored it with rules of the kinds these SLAs use, assuming even traffic and that every failure returns an error code the rule counts.

^ One made-up 30-day month under four counting rules
| How downtime is counted | Rule used by | Reported uptime | Keeps a 99.9% promise? |
|---|---|---|---|
| Runs of 5+ minutes above 5% errors | Google Gemini | 99.931% | yes |
| Runs of 1+ minute above 5% errors | Google speech | 99.653% | no |
| Average of 5-minute success rates | Amazon Bedrock, Polly, Transcribe | 99.619% | no |
| Average of 1-minute error rates | Microsoft Foundry Models | 99.619% | no |

Requests really failed 0.381% of the time. The first rule sees 30 minutes of trouble out of the 150 where everything was down. Twilio also ignores anything under five minutes, though it doesn't publish an error threshold.

Slow answers don't count as down under any of these four rules, only errors do. Google, Microsoft and [OpenAI](https://openai.com/api-fast-mode/) have separate speed promises for some paid tiers, measured in tokens per second. Ask about those too, because a caller hears a slow agent as a broken one.

Four dead minutes can drop every live call. So keep your own per-minute log, because a vendor's number can be perfectly true and still leave those minutes out.

## The number for the whole call

A call needs every layer at once, so you multiply:

```diagram One call, five layers, and a backup for one of them
 caller ─► phone ─► speech-to-text ─► LLM ─► text-to-speech ─► caller
           99.95%       99.9%        99.5%        99.9%
                                       │
                                       └─ main down? ─► backup LLM 99.9%

 the agent platform runs all of it: 99.9%
```

^ The example chain over a 30-day month. Values are typical ones from the tables, not a real stack.
| Setup | Uptime | Allowed downtime |
|---|---|---|
| No backup | 99.152% | 366 min |
| LLM backup catches 50% of failures | 99.401% | 259 min |
| LLM backup catches 90% | 99.600% | 173 min |
| LLM backup catches 100% | 99.650% | 151 min |
| Five layers at 99.9%, no backup | 99.501% | 216 min |

The formulas, if you'd rather do it in a sheet:

```text the maths
chain          = layer1 x layer2 x layer3 ...
main + backup  = main + (1 - main) x catch x backup
allowed down   = (1 - chain) x 43,200 minutes
```

**The assumption.** Multiplying treats outages in different layers as independent. They aren't: two of your vendors may sit in the same cloud region. What that does depends on where it happens.

- **In the chain, overlap helps you.** If two layers are down in the same minute, you lose that minute once. With the layer numbers held fixed, my example goes from 99.150% if outages never overlap to 99.500% if they always do. The product sits almost at the bottom of that range, so it's a careful number to use.
- **In a backup pair, overlap hurts you.** If the same thing takes out both, the backup is worth nothing for that outage. That's the `catch` value. It also has to cover slow detection, calls lost during the switch, and a backup that [answers but drops tool calls](/notes/llm-failover-lost-tool-calls).

The 100% row is a ceiling. I'd plan with 50% to 90% until you've tested the switch, and that range is my guess, not data. Also, one backup only fixes one layer. After it, the other four still cost you about 151 minutes.

If your platform's number already includes speech or the LLM, don't count that layer twice. Ask which parts it covers, because most of the pages above don't say.

### Run it with your own numbers

[voice-uptime-calculator.py](/notes/voice-uptime-calculator.py) is one file, standard library only:

```bash use it
python3 voice-uptime-calculator.py phone=99.95 speech=99.9 "llm=99.5|99.9" platform=99.9
```

```text output
one 30-day month                                uptime     down
  phone                                         99.950%     21.6 min
  speech                                        99.900%     43.2 min
  llm                                           99.500%    216.0 min
  platform                                      99.900%     43.2 min
  whole call, no backup                         99.251%    323.4 min
    if outages never overlap                    99.250%    324.0 min
    if outages always overlap                   99.500%    216.0 min
  whole call, backup catches 50%                99.501%    215.8 min
  whole call, backup catches 90%                99.700%    129.7 min
  whole call, backup catches 100%               99.750%    108.1 min
```

`"llm=99.5|99.9"` is a main provider and a backup. `--maintenance 360` takes off minutes the contract doesn't count. `--rules` prints the four-way scoring from above.

## A miss doesn't pay for your lost calls

The credit is a share of what you paid that one vendor. The [AWS](https://aws.amazon.com/bedrock/sla/), [Google speech](https://cloud.google.com/speech-to-text/sla), [Microsoft](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services), [Twilio](https://www.twilio.com/en-us/legal/service-level-agreement/twilio-apis) and [AssemblyAI](https://www.assemblyai.com/legal/service-level-agreement) documents all call it your only remedy, in one wording or another. If your LLM is down and you promised your client a credit on the whole service, the gap is yours.

You also have to ask for it. AssemblyAI gives you 10 days after the month ends. Twilio and SignalWire give you 30. Google gives you 30 days from when you become eligible, and Microsoft gives Azure customers 60 days from the incident. AWS wants it by the end of the second billing cycle after the incident, with request logs. So log every failed request with its time and error code from day one.

## A clause idea you can adapt

This works from either side of the table. It's a starting point for your lawyer, and I'm not one. Fill in the brackets.

```text uptime-clause.txt
1. Commitment. The Voice Agent will be Available for at least [99.0]% of
   the minutes in each calendar month.

2. Available. A minute counts as Available if a test call placed from
   outside the system is answered, hears a greeting within [5] seconds, and
   gets a relevant spoken reply to one fixed question. Test calls run every
   [1] minute. A failed test is repeated once, straight away, before the
   minute counts as down.

3. No minimum length. Every down minute counts, however short the outage.

4. Partial failure. If more than [5]% of real calls in a [5]-minute period
   fail because of the system, those minutes count as down.

5. Upstream vendors. The vendors in Schedule A are part of the Voice Agent.
   Their outages count as down, except for a layer marked "no backup" in
   Schedule A, where they are reported separately.

6. Not counted. Maintenance announced [72] hours ahead, up to [2] hours a
   month, outside [business hours]. Failures in the client's own systems.

7. Backup. The backup for each layer that has one is tested with live
   traffic or test calls every [month], and the result is shared.

8. Report. By day [5] of each month the provider sends the minute-by-minute
   log, the uptime figure and the cause of each outage.

9. Credit. [x]% of that month's fee for each full [0.1]% below the
   commitment, up to [y]%. Applied automatically, no claim needed.

Schedule A: layer | vendor | written uptime | link and date checked | backup
```

Line 5 is the one to argue about. A buyer wants every vendor inside. A builder can only carry a layer with no backup if the price of a bad month is survivable. Marking it openly beats finding it in an exclusions list later.

For the number in line 1, run the calculator, then go lower than it says. The written numbers leave out maintenance and short outages, and your own bugs aren't in them at all. If you have three months of your own test-call logs, use those instead.

## How I checked, and what's missing

- I opened every page in the tables on 25 December 2026. In the SLAs I read the uptime, credit and exclusion sections. In the long terms of service I searched for uptime, service levels, availability and credits instead of reading every clause.
- I matched the quotes word for word against the live pages, or against the published document for Microsoft and SignalWire.
- These are promises. I didn't measure anyone's real uptime, and a high number here doesn't mean a service is up more.
- Where a sales page has a number and the legal page doesn't, I wrote down both. I can't tell you which one a court would pick.
- Private enterprise agreements can be better or worse than all of this.
- Vendors edit these pages. Google's Gemini SLA alone lists five earlier versions, four of them from 2026. Save a copy with the date when you sign.

## Quick answers

### Does OpenAI have an uptime SLA for the API?

Yes for some traffic. OpenAI lists 99.9% for Scale Tier and for Fast mode, the renamed Priority processing, and says the Fast mode SLA applies to Enterprise customers only. I found no public number for Standard processing. The credit percentage isn't on those pages. Scale Tier stops before GPT-5.6. Newer models use [Reserved Tier](https://openai.com/api-reserved-tier/), where the SLA is the one for the processing mode you pick.

### Does Anthropic have an uptime SLA for the Claude API?

I found no public one. The docs say Priority Tier targets 99.5%, but that tier is no longer sold, and Standard gets best-effort availability. Anthropic's changelog [mentions customer SLAs](https://claude.com/changelog/status-page-uptime-from-requests), so private terms do exist. Ask for yours.

### Can I promise 99.9% uptime for an AI voice agent?

Not from the written numbers alone. Five layers at 99.9% multiply to about 99.5%. To get near 99.9% you'd need a tested backup for nearly every layer, including the phone line and the platform.

## Sources

- [Amazon Bedrock SLA](https://aws.amazon.com/bedrock/sla/)
- [Amazon Connect Customer SLA](https://aws.amazon.com/connect/sla/)
- [Amazon ML Language Services SLA (Polly, Transcribe)](https://aws.amazon.com/ai/services/language-sla/)
- [Anthropic: service tiers](https://platform.claude.com/docs/en/api/service-tiers)
- [AssemblyAI SLA](https://www.assemblyai.com/legal/service-level-agreement)
- [Bland terms](https://www.bland.ai/legal/terms)
- [Cartesia terms](https://www.cartesia.ai/legal/terms)
- [Deepgram terms](https://deepgram.com/terms)
- [ElevenLabs: ElevenAgents terms](https://elevenlabs.io/agents-terms)
- [Google Cloud: Gemini SLA](https://cloud.google.com/vertex-ai/generative-ai/sla)
- [Google Cloud: Speech-to-Text SLA](https://cloud.google.com/speech-to-text/sla)
- [Google Cloud: Text-to-Speech SLA](https://cloud.google.com/text-to-speech/sla)
- [LiveKit terms](https://livekit.com/legal/terms-of-service)
- [Microsoft: SLA for Online Services, December 2026](https://www.microsoft.com/licensing/docs/view/Service-Level-Agreements-SLA-for-Online-Services)
- [OpenAI: Fast mode](https://openai.com/api-fast-mode/)
- [OpenAI: Scale Tier](https://openai.com/api-scale-tier/)
- [Plivo service levels](https://www.plivo.com/legal/sla/)
- [Retell AI terms](https://www.retellai.com/legal/terms-of-service)
- [SignalWire Cloud SLA](https://share.signalwire.com/hubfs/PDFs/Service-Level-Agreement.pdf)
- [Sinch SLA](https://sinch.com/legal/terms-and-conditions/other-sinch-terms-conditions/messaging-service-level-agreement-sla/)
- [Telnyx SLA summary](https://telnyx.com/ai/sla.md)
- [Twilio APIs SLA](https://www.twilio.com/en-us/legal/service-level-agreement/twilio-apis)
- [Vapi terms](https://vapi.ai/terms-of-service)
