---
name: The bot replied after I took over
kind: Experiment
short: A person took over the chat and the bot answered anyway. How often that happens, seven races I ran on my laptop, and a send guard that stops it as far as the channel allows.
metaTitle: Bot Still Replies After a Human Takes Over? Here's Why
metaDesc: The bot checked for a human before it started writing. The odds of a late reply, tested fixes, a send guard, and how six channels mark human messages.
h1: A person took over the chat. Why did the bot still reply?
published: 2026-12-26
updated: 2026-12-26
order: 75
group: Engineering
services: ai-automation, architecture-review
related: whatsapp-bot-wait-time-multiple-messages, user-closes-chat-does-ai-agent-keep-running, langgraph-retry-policy-default-errors-tool-runs-twice, customer-replied-cancel-appointment-text-unsubscribed-opt-out-words, ai-agent-was-down-are-missed-messages-lost-by-channel
---

Because the bot checked for a human when the customer's message came in, and the person took over while the model was still writing. Nobody checked again. With a 6 second reply and 30 seconds of silence between messages, that hits about 17% of takeovers at a random moment. Check again before every send and it's about 0.6%. To know when the bot is really quiet, put takeover and send behind the same lock.

## The gap

The usual advice is a flag. [One n8n answer](https://community.n8n.io/t/how-to-stop-ai-from-responding-after-a-human-interfere/254600) from January 2026 puts it like this: "When a message comes in, check the status". Good start. But the answer is only true for that instant.

```diagram One takeover, one late reply
 customer writes      person takes over
      │                      │
      ▼                      ▼
 bot: "human here?" ──► model writes, 6 s ──► send
       no                                      ▲
                                    nobody asks again here
```

People have hit this in real products. A [feature request at respond.io](https://roadmap.respond.io/feature-request/p/ai-agent-user-takeover-conversation) from October 2025, marked complete since, says that after a manual reassignment "the AI Agent still replies to the last received message before reassignment".

## How often it happens

Say the person steps in at a random moment that has nothing to do with what the bot is doing. Then the chance is the share of the clock the bot spends on a reply:

```text check at the start
chance = (writing + sending) / (writing + sending + customer's silence)
         (6 + 0.2) / (6 + 0.2 + 30) = 17%
```

With a second check right before the send, only the sending part is left on top: 0.2 / 36.2 = 0.6%.

There's one more number, and people forget it: the lag. If someone answers from their phone, your database hears about it later, through a webhook. The lag gets added to the top of both.

^ Takeovers where a bot message still arrives. Sending takes 0.2 s, the customer is quiet for 30 s. All times are made up.
| Bot needs | Check at the start | Check before sending | Start, 2 s lag | Before sending, 2 s lag |
|---|---|---|---|---|
| 3 s | 10% | 0.6% | 16% | 6.6% |
| 6 s | 17% | 0.6% | 23% | 6.1% |
| 10 s | 25% | 0.5% | 30% | 5.5% |
| 20 s | 40% | 0.4% | 44% | 4.4% |

I checked the formula against a simulation with 400,000 takeovers per row. Without lag, both agreed within 0.2 points, also when reply times and silences varied a lot. The averages are enough, as long as the lag is short next to the silence.

**The assumption matters.** If people get an alert for the same message the bot is answering, they don't come at a random moment. Say they need 60 seconds on average, spread out exponentially. With the check at the start, a 6 second reply then gets out in 10% of takeovers and a 20 second one in 29%. If they step in because the bot just said something stupid, the bot is probably done writing and the number is lower.

Two things I like about the formula:

- **A slow agent makes it worse.** Every tool call adds seconds to the top.
- **Waiting a bit longer before the last check doesn't help.** You move the gap, you don't shrink it. Only a shorter lag or a faster send does.

Your own numbers: `python3 takeover-simulator.py --reply 8 --quiet 45 --lag 2`.

## Four designs, seven races

Next I ran it for real: four bot processes and one person process on one shared SQLite file, 200 chats per cell. The model is a `sleep` of 0.4 to 0.8 seconds, sending takes 30 ms, and the chats, the person and the refund are made up. The channel takes whatever it gets.

- **Start:** read the flag when the message arrives.
- **Once more:** read it again before the first send.
- **Every time:** read it before every send, retry and tool.
- **Guard:** claim every send in the same transaction lock the takeover uses.

I count a reply as late if it reaches the channel after the person was told "it's yours".

^ Chats out of 200 where the bot still did something after the person was told it's theirs. In the last row there's no person, only two bots. One run, seed 1.
| Race | Start | Once more | Every time | Guard |
|---|---|---|---|---|
| Taken over while the model writes | 200 | 0 | 0 | 0 |
| Taken over within 30 ms of the send, on purpose | 177 | 64 | 66 | 0 |
| Three messages in one reply, taken over in between | 200 | 200 | 6 | 0 |
| Send times out, taken over before the retry | 200 | 200 | 0 | 0 |
| Taken over and handed back while it writes | 200 | 200 | 200 | 0 |
| Refund that starts after the takeover | 93 | 90 | 0 | 0 |
| Two workers, same message: customer gets it twice | 200 | 200 | 200 | 0 |

Two more seeds gave the same zeros, and the cells between 6 and 177 moved by up to 19. In one extra run a 200 came out as 183, so yours will differ a bit. The scenes are built to hurt, so don't read them as rates. Row two aims at the worst 60 ms on purpose. Rates are in the first table.

What I take from it:

- **Checking before every send gets you most of the way.** If you change one thing today, change that. Include retries, because your HTTP client may do those without asking you.
- **A true/false flag can't handle a quick hand-back.** The person takes over, answers, gives the chat back. The old draft wakes up, sees "no human" and goes out. That needs a slow reply or a job stuck in a queue, but then it happens every time. Use a number that goes up on every change, and read it when the message arrives. If the worker reads it after the queue, the old message gets a fresh number and goes out.
- **A second worker doesn't care about your flag.** Both read "no human", both send.

## What the guard does

```python the bot's side and the person's side
turn = guard.start(chat)                 # when the message arrives. None: a person has it
text = slow_model(...)
status, _ = guard.send(chat, turn, f"{message_id}/1", lambda: post(chat, text))
# "blocked" means stop the whole reply

still_going = guard.take_over(chat, "sam")   # empty list: it's yours, and quiet
guard.hand_back(chat)
```

Every takeover and every hand-back raises the turn number. A send first claims its key, and that only works if the bot still owns the chat, the turn is the same and nobody claimed that key before:

```python the claim in takeover_guard.py
with self._tx() as db:                       # BEGIN IMMEDIATE
    if self._chat(db, chat) != (BOT, turn):
        return False
    return db.execute(
        "INSERT INTO step VALUES(?, ?, ?, ?, 'going', '') ON CONFLICT(chat, key)"
        " DO UPDATE SET state='going', turn=excluded.turn WHERE state='not sent'",
        (chat, key, turn, kind)).rowcount == 1
```

Then the part that got row two to zero. The takeover looks for a message that's leaving right now, and waits for it before it says "it's yours". It waits 5 seconds at most. If the send takes longer, you get it back as "going", and it can still arrive. The late message isn't gone: in 74 of those 200 chats one still arrived after the person pressed the button. But they saw it before they started typing.

**Tools.** `guard.act()` does the same for a refund or a booking. If it hasn't started, it never will. If it's running, it finishes, and `take_over` returns it as "going" right away, so the person knows that a refund is on its way. I wouldn't kill it halfway, for [reasons I tested here](/notes/user-closes-chat-does-ai-agent-keep-running).

**Timeouts.** After a timeout nobody knows if the message went out. The guard marks it "unsure", tells the person and never sends it again. The price: if it really got lost, the customer gets nothing until somebody looks. If a delivery webhook proves it failed, call `guard.settle(chat, key, "not sent")` and send again.

The [tests](/notes/takeover-guard-test.py) also kill a worker in the middle of a send, and let six processes fight over 180 messages during takeovers. I broke the guard on purpose in 23 ways and they caught 20. The other three don't let anything out: two drop one of two checks that cover each other (owner and turn number), and one changes SQLite's lock mode, where the first statement is a write anyway.

## What no guard can fix

Your lock ends where the channel's API begins. If the channel can't "send only if no human is here", there's a gap between your claim and the message arriving, and all you can do is tell the person about it.

It's bigger when they answer in an app you don't control. No button, no lock, only an echo afterwards. The guard then has the same gap as a plain check: lag plus sending time. In the alerted case above, a lag longer than the reply makes the last check useless, because the echo shows up after the bot has sent. So give people a takeover button where you can, or set the flag when they open the chat to type. Their typing time then covers the lag.

## How six channels mark a human

^ From official docs, read on 25 December 2026. I ran none of these.
| Channel | How you see that a person wrote | What the docs say about a late bot message |
|---|---|---|
| Intercom, API 2.19 | Topic `conversation.admin.replied`. Fin and bots have `conversation.operator.replied`. The author also has `from_ai_agent` | I found no statement |
| Messenger | Echo with `is_echo` and the sender's `app_id`. The Page inbox has its own ID | With a default app set, a send fails with code 10, subcode 2018300, if "another app controls the conversation". Without one, all apps can respond "without restrictions" |
| Slack | No `bot_id` and `bot_profile`. Their presence means a bot sent it. The `user` ID tells you if it's staff or customer | I found no statement |
| Telegram Business, Bot API 10.5 | `business_message` from the account's owner, without `sender_business_bot`. That field names the bot that "actually sent the message". Skip `is_from_offline`: away, greeting or scheduled | I found no statement |
| WhatsApp, Business app plus Cloud API (coexistence) | Webhook `smb_message_echoes`, for messages sent in the app or on a linked device | I found no statement |
| WhatsApp, Conversation Routing | `control_taken` goes to the app that lost the chat | A Service message from an app that doesn't own the chat "is rejected with an API error". Templates still go out, and the escalation partner's message takes the chat |
| Zendesk, Sunshine Conversations | `author.type` is `business`, for your bot too. `activeSwitchboardIntegration` says who's in charge | Ownership is "a matter of signalling, not of permissions". Everyone can write at any time |

"No `bot_id`" and "without `sender_business_bot`" are my reading. The docs only say what the field means when it's there.

**The two Meta rows with a rejection are the interesting ones.** There the channel does the last check for you. It works between apps, so your bot and your inbox must be two different ones. If one app sends for both, Meta sees one sender. And don't give the bot's app the permission to take control. On WhatsApp the business also needs a routing setup and has to accept extra terms, the person's app must be the escalation partner to take a chat, and I found nothing on what a reply from the Business app does to ownership.

Four traps:

- **Your own bot can look like a human.** Echoes include what your app sends. On Messenger, put your own `metadata` on every bot message and skip those.
- **Meta prints two IDs for the Page inbox:** `26390203743090` on the echo page and `263902037430900` on the routing page. Log a real echo before you hard-code one.
- **On Intercom, bot replies can show up under the admin topic too.** A developer [asked about that](https://community.intercom.com/api-webhooks-23/webhooks-bot-s-replies-in-conversation-admin-replied-topic-14573) in May 2026. The forum team's advice was to deduplicate by part ID and look at the author's flags, `from_ai_agent` and `is_ai_answer`.
- **WhatsApp has no endpoint that tells you who owns a chat.** You have to keep that yourself, from webhooks.

## Limits

- One Mac, Python 3.15.2, SQLite 3.54.1, one local file. For several machines you need the same idea on a shared database, with a row lock per chat. I haven't tested that.
- The model, the channel and the people are fake. Real people don't step in at random, so measure reply time, silence and lag in your own log.
- The guard doesn't stop the model. It throws the draft away at the end, so you still pay for it.
- Your `post` has to be a normal function that returns when the message is out. With an async one the claim would close before anything was sent, so the guard raises an error.
- If a worker dies in the middle of a send, every later takeover of that chat waits the 5 seconds until you call `guard.settle`.
- It doesn't merge messages. For a customer who writes three in a row, see [how long a bot should wait](/notes/whatsapp-bot-wait-time-multiple-messages).

Files: [takeover_guard.py](/notes/takeover_guard.py) is the guard, about 130 lines. [takeover-simulator.py](/notes/takeover-simulator.py) prints the chances, and with `--race` the second table, in about two minutes. Standard library only, no API key.

## Quick answers

### Is it enough to check the flag right before sending?

For most chats, nearly. It took a 6 second bot from 17% to 0.6% in my numbers. Do it before every message, every retry and every tool, and use a counter instead of true/false so an old draft can't survive a hand-back.

### Can I delete the late message?

I didn't test that. Even where a channel lets you delete, the customer may have read it already. A short note from the person who took over is probably better.

### What should the bot do with the draft it couldn't send?

Throw it away, or show it to the person as a suggestion. When they hand the chat back, start fresh with the whole conversation, including what they wrote.

## Sources

- [Intercom webhook topics](https://developers.intercom.com/docs/references/webhooks/webhook-models)
- [Intercom API 2.19: conversation part author](https://developers.intercom.com/docs/references/rest-api/api.intercom.io/models/conversation_part_author)
- [Messenger: message echoes](https://developers.facebook.com/documentation/business-messaging/messenger-platform/webhooks/webhook-events/message-echoes)
- [Messenger: Conversation Routing](https://developers.facebook.com/documentation/business-messaging/messenger-platform/conversation-routing)
- [Messenger: Business Agent and third-party apps](https://developers.facebook.com/documentation/business-messaging/messenger-platform/conversation-routing/meta-business-agent-partner-apps)
- [Messenger: error codes](https://developers.facebook.com/documentation/business-messaging/messenger-platform/error-codes)
- [Slack: bot_message event](https://docs.slack.dev/reference/events/message/bot_message)
- [Telegram Bot API](https://core.telegram.org/bots/api#message)
- [WhatsApp: smb_message_echoes webhook](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/smb_message_echoes)
- [WhatsApp: thread control](https://developers.facebook.com/documentation/business-messaging/whatsapp/conversation-routing/thread-control)
- [WhatsApp: thread lifecycle](https://developers.facebook.com/documentation/business-messaging/whatsapp/conversation-routing/thread-lifecycle)
- [Zendesk: switchboard](https://developer.zendesk.com/documentation/conversations/messaging-platform/programmable-conversations/switchboard/)
- [Zendesk: receiving messages](https://developer.zendesk.com/documentation/conversations/messaging-platform/programmable-conversations/receiving-messages/)
- [Intercom community: bot replies in the admin topic](https://community.intercom.com/api-webhooks-23/webhooks-bot-s-replies-in-conversation-admin-replied-topic-14573)
- [n8n community: how to stop AI after a human steps in](https://community.n8n.io/t/how-to-stop-ai-from-responding-after-a-human-interfere/254600)
- [respond.io roadmap: user takeover](https://roadmap.respond.io/feature-request/p/ai-agent-user-takeover-conversation)
