---
name: Does the AI reply count as first response
kind: Rules
short: What 14 help desks' own pages say about AI replies and first response time, plus one made-up log scored eight ways. The average went from 6 to 74 minutes.
metaTitle: Does an AI Agent Reply Count as First Response Time?
metaDesc: Some help desks count the AI agent's reply as first response, some don't, some depend on setup. What 14 help desks' docs say, a script and SLA wording.
h1: Does the AI agent's reply count as our first response time?
published: 2026-12-26
updated: 2026-12-26
order: 92
group: Engineering
services: ai-automation, architecture-review
related: what-counts-as-resolved-ai-agent-same-logs, bot-still-replies-after-human-takes-over-chat, ai-agent-acceptance-criteria-pass-mark-contract
---

It depends on your help desk, and sometimes on which report you open. BoldDesk, Intercom and Plain say an AI reply doesn't stop the first response clock. SleekFlow says it does. Zendesk says an AI reply on an email ticket can meet the SLA target. Gorgias has help pages saying both. So put your own rule in the agreement, and report the first answer from anyone next to the wait for a person.

## What each help desk says

"Clock" means first response time, or first reply time if that's the vendor's name for it. "I found no statement" means exactly that. It doesn't mean the AI reply is left out.

^ First response rules from official help pages, read on 26 December 2026, not tested in the products. Alphabetical order.
| Help desk | Does a bot reply stop the clock? | When does the clock start if a bot was first? | Where's the human-only number? |
|---|---|---|---|
| BoldDesk, chat | No. "[Any bot or AI agent replies are excluded](https://support.bolddesk.com/kb/article/21625) from FRT calculation" | When the customer "requests to speak with a human agent", or an agent takes the chat over | First Response Time itself |
| Freshdesk | Depends how it's sent. The Send Reply automation is "[not counted toward First Response SLA](https://support.freshdesk.com/en/support/solutions/articles/37626)". A reply through the API "using an agent's API key" counts. For an outside AI tool, the page says to post a public note through a webhook. I found no statement on its own Freddy AI Agent and the SLA | "after a ticket is created". I found no separate SLA rule for bot-first tickets | [Human First Response Time](https://support.freshdesk.com/en/support/solutions/articles/50000011780), "from human assignment to the first human reply" |
| Front | "[Auto-replies do not count as a reply](https://help.front.com/en/articles/2308)". I found no statement on Autopilot, its AI | From "the first inbound message". I found no separate rule | [First reply time (teammate)](https://help.front.com/en/articles/3763328) leaves out "suggest or auto-replies". It doesn't mention Autopilot. The [messages export](https://help.front.com/en/articles/2093) flags the first response and who gets credit, "including AI agents when applicable" |
| Gorgias | Two answers. Helpdesk metrics: "[AI Agent's replies count as a first response](https://docs.gorgias.com/en-US/how-metrics-are-calculated-406747)". Chat page: "an AI Agent message [doesn't stop the clock](https://docs.gorgias.com/en-US/measure-channel-performance-chat-8778293)" | For the handoff metric, "from AI Agent's last message" | "Human response time after AI handoff", or exclude AI Agent in the Agent filter |
| Help Scout | I found no statement. It's the wait for "[the first reply from your team](https://docs.helpscout.com/article/380-email)" | I found no statement | I found no statement |
| HubSpot | Depends on the field. First response date is the first one "[sent by a bot or user](https://knowledge.hubspot.com/inbox/hubspots-conversations-properties)". First response time runs to "the first response after the conversation is assigned" and doesn't say if a bot's counts. The [inbox SLA](https://knowledge.hubspot.com/inbox/set-slas-in-the-inbox) is the time "it takes a user to send a first reply" and doesn't mention bots | Agent first response time runs "after assignment" | First agent response date, Agent first response time |
| Intercom | No. "[Bot responses are not included](https://www.intercom.com/help/en/articles/3653556-responsiveness-report) in the 'First response time' metrics" | Two versions. One runs from [the customer's first message](https://www.intercom.com/help/en/articles/8921906-reporting-faqs), the other takes out time in the bot inbox | First response time, "Bot inbox time excluded" |
| Microsoft Dynamics 365 | The [current page](https://learn.microsoft.com/en-us/dynamics365/customer-service/develop/calculate-representative-metrics) times "a service representative" and doesn't say what an AI reply does | Current page: "after the customer starts a conversation". A [retired report](https://learn.microsoft.com/en-us/previous-versions/dynamics365/customer-service/implement/intraday-conversation-insights) used the bot's escalation time | Average first response time, if AI replies are left out. [Average conversation first wait time](https://learn.microsoft.com/en-us/dynamics365/customer-service/use/oc-metrics-dimensions) runs from the AI's escalation, but stops when a person accepts the chat, not when they reply |
| Plain | No. "[The timer only stops when a human team member replies](https://help.plain.com/article/do-workflow-automated-replies-count-toward-the-first-response-ti-oduvh28p8lq9oia6c0kqeul0)". But if the AI replies and sets the thread to Waiting for customer, [the timer is cancelled](https://help.plain.com/article/why-does-a-machine-user-snooze-cancel-the-frt-timer-kmm9qjt9ilucp9tykxtjrmnf) | SLA: the clock "keeps running until a human replies". Chart: threads the AI answered first "[are left out entirely](https://help.plain.com/article/first-response-time)" | The first response time SLA. The chart only covers threads a person answered first |
| Pylon | You choose, on its Advanced and Enterprise plans. Settings decide "[which replies count as a first response](https://docs.usepylon.com/pylon-docs/support-workflows/slas-and-timers): agent replies, trigger replies or human replies". I take "agent" to mean the AI agent | Chats: the first qualifying customer message. You can restart it when a chat becomes a ticket. Tickets: when the issue is created or the SLA policy is applied | Count human replies only |
| Salesforce | I found no statement. First response is [a milestone you set up](https://trailhead.salesforce.com/content/learn/projects/set-up-case-escalation-entitlements/create-entitlement-process) | I found no statement | I found no statement |
| SleekFlow | Yes. Time runs to the first reply "[regardless of whether the reply is sent by](https://help.sleekflow.io/en_US/analytics/conversation-analytics)" a person, an AI agent or an automated flow. A note on the same page says "Automated messages will not impact" these metrics, so test your flow messages | It has already stopped. A later human reply "does not affect first response time" | Filter "to include only selected human agents" |
| Zendesk | Two clocks. SLA on email: "[an AI agent public reply can fulfill](https://support.zendesk.com/hc/en-us/articles/11222974969882-Why-does-an-AI-agent-reply-on-an-email-ticket-fulfill-the-first-reply-time-SLA) the first reply time (FRT) SLA target". Plain metric, in the messaging and live chat section: "[most automated or bot-related actions](https://support.zendesk.com/hc/en-us/articles/4408821871642-Understanding-ticket-reply-time) in conversations aren't considered". I found nothing on AI emails in the plain metric | "ticket creation starts the first reply timer" | For messaging, [Assignment to first reply](https://support.zendesk.com/hc/en-us/articles/4724624097818), from the last assignment |
| Zoho Desk | It leaves out "[automated acknowledgement emails](https://help.zoho.com/portal/en/kb/desk/reports-and-dashboards/response-and-resolution-times/articles/response-time-cases-example-and-important-notes)". The SLA FAQ says "Any response sent after the SLA is triggered" is the first response. Neither page mentions AI replies | In messaging channels, SLA timers start when "[a bot or automation rule creates a ticket](https://help.zoho.com/portal/en/kb/desk/faqs/automation/articles/faqs-sla-service-level-agreement)" and assigns it | First Agent Response Time runs from assignment. It doesn't say if AI is excluded |

Four rows deserve a second look:

- **Zendesk** has two numbers with nearly the same name. Its docs say [not to confuse them](https://support.zendesk.com/hc/en-us/articles/4408829459866-Defining-SLA-policies). The SLA one can show 0 minutes because the AI answered an email. It also says [SLAs don't apply](https://support.zendesk.com/hc/en-us/articles/5600997516058-About-SLA-policies-and-how-they-work) to "AI agent tickets", meaning chats and calls the AI handled alone.
- **Freshdesk** cares about the wiring. The same AI text can stop the clock or not, depending on whether it goes out through an automation rule or an agent's API key.
- **Plain** has an SLA and a chart that treat the same ticket differently. The AI answers, then a person does: the SLA waits for the person, the chart drops the ticket.
- **Gorgias** contradicts itself. The page that counts AI replies was updated 9 days before I read it, the chat page 2 months before. The newer one may be right, but check your own chart.

For Salesforce, a help page called "Set Up Agentic Milestones for Cases (Beta)" exists, but only its title loaded for me. Read it if you're on Salesforce.

## One log, eight numbers

I made up 1,000 tickets and scored them with each kind of rule from the table. Nothing changes between the rows except the definition.

^ Same 1,000 made-up tickets under eight definitions. Calendar time, no business hours.
| Clock stops at, and starts from | Close to | Tickets | Average | Median | Within 60 min |
|---|---|---|---|---|---|
| 1. Any message, even automatic | SleekFlow | 1,000 | 6.4 min | 13 s | 96.4% |
| 2. AI or human | Gorgias helpdesk metrics, HubSpot First response date | 1,000 | 8.6 min | 14 s | 95.3% |
| 3. AI only | Gorgias [AI Agent metrics](https://docs.gorgias.com/en-US/how-metrics-are-calculated-ai-and-automation-5666070) | 870 | 13 s | 13 s | 100.0% |
| 4. Human, from first message | Plain's SLA, Intercom with bot time | 360 | 74.4 min | 47.6 min | 60.8% |
| 5. Human, from handoff | BoldDesk, Intercom without bot time | 360 | 68.6 min | 41.6 min | 65.8% |
| 6. Human, from the AI's last message | Gorgias after handoff | 230 | 70.5 min | 40.6 min | 67.0% |
| 7. Human, tickets the AI never touched | Plain's chart, Gorgias human median for its AI comparison | 130 | 65.1 min | 41.6 min | 63.8% |
| 8. Human, from last assignment | Zendesk Assignment to first reply | 360 | 44.6 min | 25.2 min | 78.3% |

The average goes from 6.4 to 74.4 minutes. The median goes from 13 seconds to 47.6 minutes. With a one-hour target you're at 95% or 61%, and no customer waited a second more or less.

"Close to" is my reading of the docs. No vendor's code ran here. In rule 5, tickets that went straight to a person start at the first message.

Rules 4 to 8 also hide something. 20 tickets were handed over and nobody has replied yet. They have no response time, so they're not in the average. Count them as misses and rule 5 drops from 65.8% to 62.4%.

### What's in the log

- 620 tickets the AI answers alone, 230 it answers and hands to a person who replies, 20 it hands over with no reply yet, 130 that go straight to a person. 31 of those last ones get an automatic "we got your email" first.
- The AI answers in 5 to 20 seconds. I set the time with the AI before a handoff to a median of 6 minutes, and this log came out at about 5.
- I set a person's wait to a median of 45 minutes from the moment one is needed. This log came out at 41.6. It's the same spread for every ticket, so the team is equally fast everywhere.
- Arrivals are random over one week. The random seed is fixed, so you get the same file.

### What depends on my mix

Almost all of the sizes. The human waits are my guess, so don't quote 74 minutes as a benchmark. I ran 200 other random seeds with the same settings: rule 2 averaged 7.5 to 15.0 minutes and rule 4 averaged 69.5 to 100.2. The gap was at least 6 times in all of them.

The share of tickets the AI answers first matters most. Here each ticket keeps its human wait, and only that share changes:

^ Average / median for the same made-up tickets as the AI answers more of them first.
| AI answers first on | AI or human | Human, from first message | Human, from handoff |
|---|---|---|---|
| 0% | 70.2 min / 43.1 min | 70.2 min / 43.1 min | 70.2 min / 43.1 min |
| 25% | 52.4 min / 27.8 min | 71.1 min / 45.5 min | 70.1 min / 44.7 min |
| 45% | 35.7 min / 10.5 min | 69.8 min / 44.8 min | 68.1 min / 43.0 min |
| 55% | 29.4 min / 19 s | 69.1 min / 45.0 min | 66.8 min / 41.9 min |
| 87% | 8.6 min / 14 s | 74.4 min / 47.6 min | 68.6 min / 41.6 min |

Two things here don't need my numbers. Once the AI answers first on more than half of your tickets, the median is just the AI's speed. And the "AI or human" average is roughly the share the AI didn't answer times your human wait: 13% of 65 minutes is about 8.5.

In real life the human columns will move too. If the AI takes the easy questions, people keep the slow ones. If it takes enough of them, the queue gets shorter. My log has neither effect.

## The two numbers to report

1. **First answer, from anyone.** Customer's first message to the first real reply, AI or human. Automatic acknowledgements don't count. This tells you if the AI is up and answering.
2. **Wait for a person.** From the moment a person is needed to the first human reply. This is your team's number.

Put the ticket count beside each one, and the number still waiting beside the second. When the AI does more, the first number drops and the second should stay honest.

Start the second clock when the customer first asks for a person, even if the AI keeps talking. If you start it when the AI finally lets go, an AI that stalls people for 40 minutes looks great.

If you compare with last year, use rule 4 for both periods. Before launch, all three columns in the table above are the same number.

## What to write in the agreement

This is an engineer's draft, not legal advice. Have a lawyer read it, and change the numbers in brackets.

```text response-time-clause.txt
RESPONSE TIMES

First answer. Time from the customer's first message to the first reply that
addresses the request, sent by the AI agent or by a person. Automatic
acknowledgements, greetings and queue updates don't count.
Target: [95]% within [1] minute.

Human response. Time from the handoff point to the first reply written or
approved by a person. Messages from the AI agent never stop this clock.
Target: [90]% within [60] minutes, during [support hours].

Handoff point. The earliest of: the customer asks for a person, the AI agent
passes the conversation on, or a person takes it over. If the AI agent never
replied, it's the customer's first message.

No reply yet. A conversation past its target with no reply is a miss. It's
counted in the period when the target passed.

Reporting. Each month: both percentages, the median and the number of
conversations behind each, and how many are still waiting for a person.
Averages can be shown but aren't targets.

Source. The report or field used for each number is [name], with settings
[list]. If the help desk or either party changes a definition or setting,
we report one month under both versions before the new one applies.
```

"Written or approved by a person" is there because plenty of teams send AI drafts after a human check. Decide if that counts before someone argues about it.

If you already signed something that only says "first response", check which rule the dashboard used on the day you signed. Then agree in writing on what the AI does to it.

## Run it on your own tickets

[first-reply-clock.py](/notes/first-reply-clock.py) is one file, Python 3.9+, nothing to install. The [sample log](/notes/first-reply-clock-log.csv) is the one from the table.

```bash
python3 first-reply-clock.py first-reply-clock-log.csv
python3 first-reply-clock.py your-log.csv --target 30
python3 first-reply-clock.py --mix
```

Your export needs one row per message, plus a row when someone asked for a person:

```text your-log.csv
ticket_id,time,sender
A1,2026-11-02T10:00:00,customer
A1,2026-11-02T10:00:12,ai
A1,2026-11-02T10:06:00,handoff
A1,2026-11-02T10:41:00,human
```

`sender` is customer, ai, auto or human. `handoff` and `assigned` are events. Mark an AI greeting as `auto`, because the script can't tell it from an answer. Without handoff rows, rule 5 skips those tickets and tells you how many. It doesn't know your business hours, so a weekend counts as waiting. The line that counts unanswered tickets as misses includes ones still inside the target. Files over 100 MB or a million rows are refused.

Then test the real thing: send one ticket, let the AI answer, wait ten minutes, reply as a person, and see which number your dashboard shows.

## Who already did part of this

[Digital Applied](https://www.digitalapplied.com/blog/when-an-ai-agent-owns-first-response) (August 2026) is the best comparison I found. It covers five platforms, explains why an instant reply makes this metric useless as a headline, and suggests a time-to-human metric measured from the start of the conversation. Read it for the argument.

It says the pages it checked for Zendesk, HubSpot, Zoho and Salesforce mostly don't settle bot replies. Three official pages now add to that. Zendesk answers it for AI replies on email. HubSpot has separate dates for the first bot, first agent and first "bot or user" response. Zoho leaves out acknowledgement emails. Those pages may have changed since August.

[My AskAI](https://myaskai.com/blog/what-is-time-to-first-response) also suggests tracking the first human response on escalated tickets.

"First response" isn't the only word that moves like this. I did the same exercise for [what counts as resolved](/notes/what-counts-as-resolved-ai-agent-same-logs).

## Quick answers

### Does an automatic "we got your email" count as a first response?

Usually not, going by the docs I read. Front, Plain and Zoho Desk leave automatic replies or acknowledgements out. SleekFlow's page says two things about automated flow messages. In Zendesk, a trigger that sends a public autoreply [does meet the SLA target](https://support.zendesk.com/hc/en-us/articles/4408829459866-Defining-SLA-policies). That needs its Copilot add-on.

### Why did our first response time drop to seconds after launching an AI agent?

Your report probably counts the AI's reply. Once the AI answers first on more than half of your tickets, the median becomes the AI's own speed. Check the wait from handoff to the first human reply to see if your team got faster.

### Should the AI's reply count towards our SLA?

It can, if both sides agree and it has its own line. A useful AI answer is a real answer for the customer. It shouldn't hide how long people wait for a person, so give that a separate target.

## Sources

- [BoldDesk: first response time for chat](https://support.bolddesk.com/kb/article/21625)
- [Freshdesk: SLA policies (modified 20 August 2026)](https://support.freshdesk.com/en/support/solutions/articles/37626)
- [Freshdesk: AI and human agent report (modified 1 December 2025)](https://support.freshdesk.com/en/support/solutions/articles/50000011780)
- [Front: first reply time](https://help.front.com/en/articles/2308)
- [Front: first reply time, teammate (15 May 2026)](https://help.front.com/en/articles/3763328)
- [Front: analytics messages export](https://help.front.com/en/articles/2093)
- [Gorgias: helpdesk performance metrics](https://docs.gorgias.com/en-US/how-metrics-are-calculated-406747)
- [Gorgias: chat performance](https://docs.gorgias.com/en-US/measure-channel-performance-chat-8778293)
- [Gorgias: AI and automation metrics](https://docs.gorgias.com/en-US/how-metrics-are-calculated-ai-and-automation-5666070)
- [Help Scout: email report](https://docs.helpscout.com/article/380-email)
- [HubSpot: conversations properties (11 February 2025)](https://knowledge.hubspot.com/inbox/hubspots-conversations-properties)
- [HubSpot: SLAs in the inbox (10 September 2026)](https://knowledge.hubspot.com/inbox/set-slas-in-the-inbox)
- [Intercom: responsiveness report](https://www.intercom.com/help/en/articles/3653556-responsiveness-report)
- [Intercom: reporting FAQs](https://www.intercom.com/help/en/articles/8921906-reporting-faqs)
- [Intercom: reporting metrics and attributes](https://www.intercom.com/help/en/articles/7022438-reporting-metrics-attributes)
- [Microsoft: service representative metrics](https://learn.microsoft.com/en-us/dynamics365/customer-service/develop/calculate-representative-metrics)
- [Microsoft: omnichannel metrics](https://learn.microsoft.com/en-us/dynamics365/customer-service/use/oc-metrics-dimensions)
- [Microsoft: retired intraday conversation report](https://learn.microsoft.com/en-us/previous-versions/dynamics365/customer-service/implement/intraday-conversation-insights)
- [Plain: automated replies and first response time (24 December 2026)](https://help.plain.com/article/do-workflow-automated-replies-count-toward-the-first-response-ti-oduvh28p8lq9oia6c0kqeul0)
- [Plain: first response time chart](https://help.plain.com/article/first-response-time)
- [Plain: AI status change cancels the timer (24 December 2026)](https://help.plain.com/article/why-does-a-machine-user-snooze-cancel-the-frt-timer-kmm9qjt9ilucp9tykxtjrmnf)
- [Pylon: SLAs and timers](https://docs.usepylon.com/pylon-docs/support-workflows/slas-and-timers)
- [Salesforce Trailhead: create an entitlement process](https://trailhead.salesforce.com/content/learn/projects/set-up-case-escalation-entitlements/create-entitlement-process)
- [SleekFlow: conversation analytics (6 October 2026)](https://help.sleekflow.io/en_US/analytics/conversation-analytics)
- [Zendesk: why an AI agent reply on email meets the SLA](https://support.zendesk.com/hc/en-us/articles/11222974969882-Why-does-an-AI-agent-reply-on-an-email-ticket-fulfill-the-first-reply-time-SLA)
- [Zendesk: understanding ticket reply time](https://support.zendesk.com/hc/en-us/articles/4408821871642-Understanding-ticket-reply-time)
- [Zendesk: defining SLA policies](https://support.zendesk.com/hc/en-us/articles/4408829459866-Defining-SLA-policies)
- [Zendesk: about SLA policies](https://support.zendesk.com/hc/en-us/articles/5600997516058-About-SLA-policies-and-how-they-work)
- [Zendesk: messaging metrics](https://support.zendesk.com/hc/en-us/articles/4724624097818)
- [Zoho Desk: response time cases and notes](https://help.zoho.com/portal/en/kb/desk/reports-and-dashboards/response-and-resolution-times/articles/response-time-cases-example-and-important-notes)
- [Zoho Desk: SLA FAQs](https://help.zoho.com/portal/en/kb/desk/faqs/automation/articles/faqs-sla-service-level-agreement)
- [Digital Applied: when an AI agent owns first response (17 August 2026)](https://www.digitalapplied.com/blog/when-an-ai-agent-owns-first-response)
- [My AskAI: what is time to first response](https://myaskai.com/blog/what-is-time-to-first-response)
