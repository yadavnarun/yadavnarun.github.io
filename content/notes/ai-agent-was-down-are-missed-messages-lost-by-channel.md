---
name: Which messages an outage loses
kind: Method
short: Your agent was down. A table by channel of what arrives late, what you have to fetch and what's gone, plus a small tested guard against answering two day old questions.
metaTitle: AI Agent Was Down: Are Missed Messages Lost? By Channel
metaDesc: What happens to WhatsApp, Slack, SMS, email and other messages after 5 minutes, 2 hours, 1 day or 1 week of downtime, and how to get them back.
h1: Our AI agent was down. Which messages are lost, and which arrive late?
published: 2026-12-26
updated: 2026-12-26
order: 91
group: Engineering
services: ai-automation, architecture-review
related: whatsapp-bot-wait-time-multiple-messages, bot-still-replies-after-human-takes-over-chat, ai-voice-agent-uptime-sla-what-vendors-commit-to, ai-agent-stopped-credits-ran-out-zero-balance
---

After two hours down, WhatsApp, HubSpot, Stripe, Shopify and inbound email arrive late by themselves. So does Outlook, unless your server kept timing out. Slack on its default settings, Twilio SMS, Intercom and Zendesk mostly don't: you fetch those. Messenger unsubscribes you after an hour, so fix that first. LINE messages are gone unless you turned redelivery on. That's from the official docs, and only if your server didn't answer 200 while it was broken.

## What happens to each channel

I read the official pages on 26 December 2026. I didn't take any of these services down to test it. The question for every cell: your server was unreachable or answered with errors, and now it's back. What happens to the messages from that gap?

- **late**: still inside the documented retry window, so it should come by itself.
- **fetch**: no documented retry covers it, but you can read it through the API.
- **gone**: the docs say it isn't kept, or there's no way to read it again.
- **last 4 hours late**: only messages from the end of the outage. The clock runs per message, not from when you went down.

^ By length of outage, alphabetical, read and not tested
| Channel | 5 minutes | 2 hours | 1 day | 1 week |
|---|---|---|---|---|
| Gmail push | late | late | late | fetch |
| HubSpot webhooks API | late | late | late, oldest at the limit | last day late, rest fetch |
| Instagram | late | fetch, or late: Meta's pages disagree | fetch, or late: Meta's pages disagree | fetch |
| Intercom | last minute late, rest fetch | last minute late, rest fetch | last minute late, rest fetch | last minute late, rest fetch |
| LINE | gone, unless redelivery is on | gone, unless redelivery is on | gone, unless redelivery is on | gone, unless redelivery is on |
| Mailgun forward() | late | late | last 8 hours late, rest gone unless stored | last 8 hours late, rest gone unless stored |
| Messenger | late, no schedule given | switched off: fetch | switched off: fetch | switched off: fetch |
| Microsoft Graph (Outlook, Teams) | late, or fetch if you kept timing out | late, or fetch if you kept timing out | last 4 hours late at best, rest fetch | expired unless renewed: fetch |
| Postmark inbound | late | late | last 10 hours late, rest fetch | last 10 hours late, rest fetch |
| SendGrid Inbound Parse | late | late | late | last 3 days late, rest dropped |
| Shopify | late | late | last 4 hours late at best, rest fetch | last 4 hours late at best, rest fetch |
| Slack, default | late | last 6 minutes late, rest fetch | last 6 minutes late, rest fetch | last 6 minutes late, rest fetch |
| Slack, Delayed Events on | late | late | late | last day late, rest fetch |
| Stripe | late | late | late | last 3 days late at best, rest fetch |
| Telegram | late | late, if it hasn't given up | late at best, oldest at the limit | last day late at best, rest gone |
| Twilio SMS | fetch | fetch | fetch | fetch |
| Twilio voice | call fails: call back | call fails: call back | call fails: call back | call fails: call back |
| Vonage SMS | late | late | late, oldest at the limit | last day late, rest fetch |
| WhatsApp Cloud API | late | late | late | late, oldest at the limit |
| Zendesk webhooks | fetch | fetch | fetch | fetch |

"At the limit" means the oldest messages are as old as the window itself. Don't count on those.

## Retries, switch-offs and how to fetch

The last column is also your answer for a second kind of outage. If your server said 200 and then crashed, the provider thinks you have the message and won't send it again. Fetching is the only way back, but drop the "failed" filters: Stripe's `delivery_success=false`, Postmark's `status=failed` and Zendesk's failed list skip everything you said 200 to. List all Stripe events, search Postmark for `processed`, and use Zendesk's ticket export. For LINE, SendGrid, Telegram and WhatsApp I found no way at all, so a 200 sent before you've saved the message loses it for good.

^ What the official pages say, read on 26 December 2026
| Channel | Automatic retries | Switched off after failures? | How to fetch |
|---|---|---|---|
| Gmail push | Pub/Sub [retries until you acknowledge](https://developers.google.com/workspace/gmail/api/guides/push), and keeps messages [7 days by default](https://docs.cloud.google.com/pubsub/docs/subscription-properties) | only if the watch isn't renewed for 7 days | `history.list` from your last `historyId`, ["typically available for at least one week"](https://developers.google.com/workspace/gmail/api/guides/sync) |
| HubSpot webhooks API | ["up to 10 times"](https://developers.hubspot.com/docs/api-reference/latest/webhooks/guide), spread over 24 hours. Workflow webhooks are separate: [up to three days](https://knowledge.hubspot.com/workflows/how-do-i-use-webhooks-with-hubspot-workflows) | no statement found | [Threads with `latestMessageTimestampAfter`](https://developers.hubspot.com/docs/api-reference/latest/conversations/conversations/guide.md), then their messages |
| Instagram | One Meta page: [unsubscribed after 1 hour](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks). Another: [retries for 36 hours](https://developers.facebook.com/documentation/instagram-platform/webhooks/setup), then dropped | yes, after 1 hour (one of two pages) | [Conversations API](https://developers.facebook.com/documentation/business-messaging/messenger-platform/conversations), only the 20 most recent messages per conversation |
| Intercom | ["retried only once after 1 minute"](https://developers.intercom.com/docs/references/webhooks/webhook-models) | yes, after more than 7 days of errors (private apps) | [Search conversations](https://developers.intercom.com/docs/references/rest-api/api.intercom.io/conversations/searchconversations) by `updated_at` |
| LINE | [Off by default](https://developers.line.biz/en/docs/messaging-api/receiving-messages/). When on, number and interval "aren't disclosed" | maybe, after "a long time" | None for text: "There is no API available to get the text again" |
| Mailgun forward() | [Six retries over 8 hours](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/receive-http). Never after a 200 or 406 | no statement found | Only if your route also has [`store()`](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/route-actions), up to 3 days |
| Messenger | "immediately try a few more times", then [unsubscribed after 1 hour](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks) | yes, after 1 hour | [Conversations API](https://developers.facebook.com/documentation/business-messaging/messenger-platform/conversations), only the 20 most recent messages per conversation |
| Microsoft Graph (Outlook, Teams) | ["up to 4 hours"](https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks), and up to 4 more to resend once you're back. If your server keeps timing out, it can drop notifications for good | expires: Outlook mail in under 7 days, Teams chat in 3 | [Delta query](https://learn.microsoft.com/en-us/graph/change-notifications-lifecycle-events), after renewing the subscription |
| Postmark inbound | [10 retries](https://postmarkapp.com/developer/webhooks/inbound-webhook), the last gap is 6 hours. A 403 stops them | no statement found | Search `status=failed`, then the [retry call](https://postmarkapp.com/developer/api/messages-api). Kept 45 days by default |
| SendGrid Inbound Parse | Queued, ["after 3 days will be dropped"](https://www.twilio.com/docs/sendgrid/for-developers/parsing-email/inbound-email), with no warning to you | no statement found | No statement found |
| Shopify | [8 times over 4 hours](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries) | yes, after 8 failures (Admin API subscriptions) | [Import the outage period](https://shopify.dev/docs/apps/build/webhooks/troubleshoot) through the API |
| Slack, default | [Three](https://docs.slack.dev/apis/events-api/): at once, after 1 minute, after 5 minutes | yes, over 95% failures in 60 minutes, from 1,000 events an hour | [`conversations.history`](https://docs.slack.dev/reference/methods/conversations.history/) for each channel |
| Slack, Delayed Events on | The same three, then [hourly for 24 hours](https://docs.slack.dev/apis/events-api/) | same as above | Same as above |
| Stripe | ["up to three days"](https://docs.stripe.com/webhooks) in live mode | yes, after "several days". A retry that comes due while it's off [ends that event's retries](https://docs.stripe.com/webhooks) | [List events](https://docs.stripe.com/events/manage-webhook-endpoints) with `delivery_success=false`, last 30 days |
| Telegram | ["a reasonable number of attempts"](https://core.telegram.org/bots/api), nothing kept longer than 24 hours | no statement found | `getUpdates` for what's still stored, with the webhook removed |
| Twilio SMS | [One retry](https://www.twilio.com/docs/usage/webhooks/webhooks-connection-overrides) by default, only if the connection fails, within 15 seconds. The newer settings API: [none](https://www.twilio.com/docs/usage/webhooks/webhook-settings) unless you ask | no statement found | [List messages](https://www.twilio.com/docs/messaging/api/message-resource) by `To` and `DateSent`, keep the inbound ones |
| Twilio voice | Same as SMS, then your [fallback URL](https://www.twilio.com/docs/usage/security/availability-reliability) or an error message | no statement found | [List calls](https://www.twilio.com/docs/voice/api/call-resource) by `StartTime` and call back |
| Vonage SMS | ["will keep resending it for the next 24 hours"](https://developer.vonage.com/en/messaging/sms/guides/inbound-sms) | no statement found | [Reports API](https://developer.vonage.com/en/reports/code-snippets/before-you-begin) with `direction=inbound` and `include_message=true`. No statement found on how long it keeps them |
| WhatsApp Cloud API | ["for up to 7 days"](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview), less and less often | no statement found | None: ["no APIs for fetching historical webhook data"](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/create-webhook-endpoint) |
| Zendesk webhooks | [409 up to three times, timeouts up to five](https://developer.zendesk.com/documentation/webhooks/creating-and-monitoring-webhooks/). 429 and 503 only with a `retry-after` under 60 seconds | no, but a circuit breaker pauses it for 5 seconds at a time | [Failed invocations](https://developer.zendesk.com/api-reference/webhooks/webhooks-api/webhooks/), up to 7 days, or the [ticket export](https://developer.zendesk.com/api-reference/ticketing/ticket-management/incremental_exports/) |

"No statement found" means I didn't see it on the pages I opened. It doesn't mean it can't happen. The Stripe switch-off is from [a support page](https://support.stripe.com/questions/why-is-stripe-trying-to-reach-my-webhook-endpoints), the other links are in the rows. The whole thing as a file, with quotes and the 200 case per channel: [missed-messages-by-channel.csv](/notes/missed-messages-by-channel.csv).

Three things I'd have got wrong without reading:

- **Meta has two answers for Instagram.** The Messenger Platform page says you're unsubscribed after 1 hour, and it names Instagram accounts. The Instagram Platform page says retries go on for 36 hours. I can't tell you which one your app gets, so check the subscription after anything longer than an hour.
- **The status code matters.** A 403 from a firewall ends Postmark's retries. A 406 ends Mailgun's. And a friendly maintenance page that answers 200 tells everyone you've got the message. While you're down, answer 503. Zendesk only retries a 503 that comes with a `retry-after` under 60 seconds.
- **A table that comes up for this question is off in places.** [This one](https://webhookrelay.pages.dev/blog/webhook-retries-by-provider) gives Shopify 19 attempts over 48 hours. Shopify says 8 over 4. It gives Twilio 11 attempts over a day, and Twilio's default is one retry. It gives HubSpot about 10 hours, and HubSpot says 24. It says Slack won't disable you. Slack says it can.

## Late can mean hours after you're back

Retries get rarer the longer you're away. So your server is up, the status page is green, and old messages keep dropping in. Mailgun, Postmark and Slack publish every gap, so for those it's just arithmetic:

```text python3 late-webhook-calculator.py (the 1 week rows are cut here)
provider                  outage   arrive by themselves  last ones up to
Mailgun forward()         5 min    100.0%                10 min after you're back
Mailgun forward()         2 h      100.0%                2 h after you're back
Mailgun forward()         24 h     33.0%                 4 h after you're back
Postmark inbound          5 min    100.0%                5 min after you're back
Postmark inbound          2 h      100.0%                1 h after you're back
Postmark inbound          24 h     43.1%                 6 h after you're back
Slack, default            5 min    100.0%                5 min after you're back
Slack, default            2 h      5.0%                  5 min after you're back
Slack, default            24 h     0.4%                  5 min after you're back
Slack, Delayed Events on  5 min    100.0%                5 min after you're back
Slack, Delayed Events on  2 h      100.0%                1 h after you're back
Slack, Delayed Events on  24 h     100.0%                1 h after you're back
```

That assumes messages come in evenly and every attempt during the outage fails. [late-webhook-calculator.py](/notes/late-webhook-calculator.py) takes your own outage in minutes. Microsoft gives the same warning in words: up to 4 hours to resend once you're back.

## The second problem: answering old questions

Now everything lands at once, out of order, some of it twice. An agent has no idea that "can you hold the blue one for me?" is from Thursday. It'll happily say yes.

The rule I'd use: **one decision per conversation, based on the newest message and on when the customer wrote it.**

1. **Drop repeats by message ID.** Use the ID of the message itself, not of the delivery. A Slack message you fetch has a `ts` and no `event_id`, so if you dedupe on `event_id` you'll process it twice.
2. **Take the age from the sender's timestamp,** never from when it reached you. [WhatsApp's docs](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview) say the same about showing messages.
3. **Fresh: answer once.** Only the newest message gets a reply, but the older unanswered ones go along as context. "hello??" makes no sense without the question before it.
4. **Stale: ask first.** "Sorry, we were offline. Do you still need this?" No refunds, bookings or cancellations until they say yes.
5. **Too old, or a colleague already replied: a person decides.**

WhatsApp has a hard edge here. You can only write freely for [24 hours after the customer's last message](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages). After that it has to be an approved template. So a message can arrive on day three, perfectly intact, and your agent isn't allowed to answer it normally. Messenger's window is [24 hours for most messages](https://developers.facebook.com/documentation/business-messaging/messenger-platform/policy) too.

My starting limits, which are a choice and not a standard:

^ Age limits in the script, change them to fit your customers
| Channel | Answer up to | Ask first up to | Then |
|---|---|---|---|
| Email | 1 day | 7 days | person |
| Messenger | 30 minutes | 23 h 50 min | person |
| SMS | 30 minutes | 1 day | person |
| WhatsApp | 30 minutes | 23 h 50 min | person |

I put that into [stale-message-guard.py](/notes/stale-message-guard.py), standard library only, and sent it a made-up backlog on 127.0.0.1 with a fake clock:

```text python3 stale-message-guard.py
10 deliveries, 2 duplicates, 6 conversations

who   channel   do         why                        newest message
Asha  whatsapp  answer     fresh                      hello??
Ben   whatsapp  ask_first  stale                      Can you hold the blue one for me?
Chen  whatsapp  person     too old                    Please cancel tomorrow's visit
Dina  sms       person     older than the last reply  What time do you close?
Eli   email     answer     fresh                      Could you resend my invoice?
Fay   sms       person     no usable time             Is anyone there?

one reply per delivery: 10 replies
with the guard: 2 answered, 1 asked first, 3 for a person

35 checks passed
```

The checks cover each limit to the second, 20 copies arriving together, a restart halfway, and a broken database, where it answers 503 so the provider tries again. I also broke the script in 15 ways on purpose, and the run failed all 15 times.

My first version had a bug that fits the topic: it dropped connections when 20 messages arrived together, because Python's little web server only queues 5 by default. Check that number on yours.

It waits until a conversation has been quiet for 60 seconds. If an even older message shows up after the reply, it goes to a person. So does anything new in a chat a person still has open. It doesn't read the text, so an urgent message only stands out if your people look at their list.

## The first hour after

1. **Turn on receiving, keep the agent quiet.** Save everything, answer 200 after saving, send nothing. Every minute you wait, more messages run out of retries.
2. **Write down when it started and ended,** in UTC. Every fetch needs it.
3. **Check what got switched off:** Messenger, Instagram, Shopify, Slack, Stripe. Then what expired: the Gmail watch and Microsoft Graph subscriptions. Fix these before you fetch, or you'll get a second gap.
4. **Fetch, shortest memory first.** Telegram keeps 24 hours, Mailgun's `store()` up to 3 days, Zendesk's list 7 days, Stripe 30. In busy Messenger chats only the last 20 messages can be read. Start a bit before the outage, the guard drops repeats.
5. **Let your team mark who they already answered.**
6. **Turn on the agent through the guard,** and give somebody the person list. Start with missed calls, because those people got an error message.
7. **Keep the guard on.** Late ones can come for hours, and on WhatsApp for days.

## Set this up before the next one

- **Split receiving from thinking.** A tiny service that only saves and answers 200 can stay up while the agent, the model or your last deploy is broken. Then most outages turn into a queue.
- **Flip the two switches that are off by default:** Delayed Events in Slack, webhook redelivery in LINE.
- **Give Twilio a fallback URL** somewhere else, for calls and for SMS. For calls, a recorded "we'll call you back" beats an error.
- **Alert before the shortest cut-off.** For Messenger that's 1 hour. Check from outside, by sending a test message through and looking for it in the database.
- **Compare every hour.** Fetch the last few hours from each channel that has an API and look for IDs you never saw. That also finds the 200-then-crash kind, which no retry fixes.
- **Keep message IDs longer than the longest window:** more than 7 days for WhatsApp, and 30 if you replay Stripe events.

## What I didn't check

- No provider was tested. Docs can be out of date, and Meta's two pages can't both be right for the same account.
- Shopify says it deletes the subscription after 8 failures in a row. It doesn't say if that's 8 tries of one message or 8 across all of them, so a busy shop might lose it sooner than 4 hours.
- The channel can go down too. If the provider itself has an outage, none of these windows apply.
- If a tool like a helpdesk or an automation platform sits between you and the channel, its retry rules count, not these.
- The Zendesk row is for its webhooks in Admin Center. I couldn't read the retry rules for its separate Conversations API.

## Quick answers

### Are WhatsApp messages lost if my bot is offline?

Not for up to 7 days, according to Meta's docs, if your server failed or was unreachable. If it answered 200 and lost the message afterwards, Meta has no API to fetch it again. And after 24 hours you can only reply with an approved template.

### Do missed texts to a Twilio number come back?

I found nothing in Twilio's docs that says they're delivered again later. By default there's one retry, only after a failed connection, and then your fallback URL. The texts are still in your message log, so list them by number and date.

### Should the agent answer everything it missed?

No. Answer the fresh ones once per conversation, ask first on the stale ones, and give the rest to a person.

## Sources

- [Gmail API: push notifications](https://developers.google.com/workspace/gmail/api/guides/push)
- [Google Pub/Sub: subscription properties](https://docs.cloud.google.com/pubsub/docs/subscription-properties)
- [HubSpot: webhooks API guide](https://developers.hubspot.com/docs/api-reference/latest/webhooks/guide)
- [Intercom: webhook models and retries](https://developers.intercom.com/docs/references/webhooks/webhook-models)
- [Intercom: pauses and suspensions](https://developers.intercom.com/docs/webhooks/webhook-notifications)
- [LINE: receiving messages and redelivery](https://developers.line.biz/en/docs/messaging-api/receiving-messages/)
- [Mailgun: receiving messages over HTTP](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/receive-http)
- [Meta: Messenger Platform webhooks](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks)
- [Meta: Instagram Platform webhook setup](https://developers.facebook.com/documentation/instagram-platform/webhooks/setup)
- [Meta: WhatsApp webhooks](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview)
- [Microsoft Graph: webhook delivery](https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks)
- [Microsoft Graph: subscription lifetimes](https://learn.microsoft.com/en-us/graph/api/resources/subscription?view=graph-rest-1.0)
- [Postmark: inbound webhook](https://postmarkapp.com/developer/webhooks/inbound-webhook)
- [SendGrid: inbound email](https://www.twilio.com/docs/sendgrid/for-developers/parsing-email/inbound-email)
- [Shopify: verify deliveries, retries](https://shopify.dev/docs/apps/build/webhooks/verify-deliveries)
- [Shopify: troubleshoot webhooks](https://shopify.dev/docs/apps/build/webhooks/troubleshoot)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Stripe: webhooks](https://docs.stripe.com/webhooks)
- [Telegram: Bot API](https://core.telegram.org/bots/api)
- [Twilio: webhook connection overrides](https://www.twilio.com/docs/usage/webhooks/webhooks-connection-overrides)
- [Twilio: fallback URLs](https://www.twilio.com/docs/usage/security/availability-reliability)
- [Vonage: inbound SMS](https://developer.vonage.com/en/messaging/sms/guides/inbound-sms)
- [Vonage: Reports API parameters](https://developer.vonage.com/en/reports/code-snippets/before-you-begin)
- [Zendesk: webhook retries and circuit breaker](https://developer.zendesk.com/documentation/webhooks/creating-and-monitoring-webhooks/)
