---
name: How long a chat bot should wait
kind: Experiment
short: People send one thought in three messages. I measured what each second of waiting buys on three public chat logs, and the popular 3 seconds buys very little.
metaTitle: How Long Should a WhatsApp Bot Wait Before Replying?
metaDesc: Three public chat logs, waits from 1 to 60 seconds. 3 seconds caught 5 to 9% of follow-ups. A script for your own log and a tested debounce.
h1: How long should your bot wait when people send five messages in a row?
published: 2026-12-26
updated: 2026-12-26
order: 45
group: Engineering
services: whatsapp-telegram-bots, ai-automation
related: voice-agent-end-of-turn-defaults, langgraph-retry-policy-default-errors-tool-runs-twice, trim-chat-history-tool-use-without-tool-result, bot-still-replies-after-human-takes-over-chat, customer-replied-cancel-appointment-text-unsubscribed-opt-out-words, ai-agent-was-down-are-missed-messages-lost-by-channel
---

I'd start at 5 seconds, restart the wait on every message, cap it at 30, and throw the reply away if another message lands while it's being written. No short wait catches most of them, though. In three public chat logs, none from WhatsApp, 3 seconds caught 5 to 9% of follow-up messages, 5 seconds 11 to 18%, and 15 seconds about half. 65 to 81% of turns were a single message, which waits for nothing. Measure your own log.

## What each second buys

A follow-up here is a message from the same person, within 120 seconds of their last one, with nobody else speaking in between. "Caught" means it made it into the same reply as the message before it.

^ Share of follow-ups caught. The wait restarts on every message, up to 30 seconds after the first one.
| Wait | Telegram groups | OpenStack rooms | Wiki community on Discord |
|---|---|---|---|
| 1 s | 1% | 2% | 2% |
| 3 s | 5% | 6% | 9% |
| 5 s | 11% | 11% | 18% |
| 8 s | 19% | 25% | 30% |
| 10 s | 29% | 31% | 37% |
| 15 s | 49% | 44% | 52% |
| 20 s | 58% | 53% | 61% |
| 30 s | 70% | 62% | 71% |
| Follow-ups measured | 1,270 | 1,468 | 1,231 |
| Turns that were one message | 81% | 65% | 73% |

The typical gap was the same everywhere: a median of 15 to 17 seconds. That makes sense if you think about what happens in it. The person has to type the next message.

I looked for a sweet spot and there isn't one below 15 seconds. From 3 to 15, every extra second buys roughly 3 to 5 more points. After that it's about 2, then 1.

Now the price. Take 100 turns. Waiting 5 seconds on every one of them saves 3 to 7 extra replies. Waiting 15 saves 13 to 30.

The numbers people pass around are 3 seconds in [an n8n template](https://n8n.io/workflows/19116-debounce-and-buffer-whatsapp-ai-replies-with-redis-and-google-gemini/), 8 in [Z-API's guide](https://omni.z-api.io/academy/articles/whatsapp-webhooks-out-of-order-message-sequencing/), 15 in [a DEV post](https://dev.to/einarcesar/implementing-a-scalable-message-buffer-for-natural-ai-conversations-in-n8n-poj). None of those pages shows a distribution behind its number. Z-API does tell you to log your own gaps for a week, which is the right advice.

## These logs are a stand-in

They're group chats, mostly tech people, and they're talking to each other, not to a bot. Your customers are on phones, one to one, asking about an order. Read the shape and distrust the digits.

- **Telegram:** a [public dataset of Russian-language programming groups](https://huggingface.co/datasets/ru-dataset/tg-ru-group-chats). I read 60 evenly spaced slices of 100 messages, 2016 to 2026.
- **OpenStack rooms:** the [#openstack-nova and #opendev logs](https://meetings.opendev.org/irclogs/), weekdays from 23 November to 23 December 2026. The first is on IRC, the second is [a Matrix room](https://opendev.org/). They differ a lot: 5 seconds caught 16% in one and 5% in the other.
- **Wiki community:** 30 days of [Miraheze's general channel](https://wm-bot.wmcloud.org/logs/%23miraheze/), where nearly every line is [relayed from its Discord](https://meta.miraheze.org/wiki/Discord).

The raw records stayed in memory, I saved only totals, and I left bots out. Then I tried to break the result:

- **Resampling whole slices or days** gives a 95% range of 7 to 15% for Telegram at 5 seconds, 8 to 14% for OpenStack and 16 to 21% for the wiki.
- **Counting a new turn after 60 or 300 seconds** instead of 120 moves the 5-second numbers by 2 points at most.
- **Ignoring other speakers,** so a turn stays open while others talk, drops them to 5, 8 and 10%. Some of those extra messages are answers to somebody, so my table is the kind version.
- **People differ more than the logs do.** Among regulars with at least 15 follow-ups, 5 seconds caught anywhere from none to 60% of a person's.

I also hoped to wait longer after a short first message like "hi". That predicted a follow-up in two logs and failed in the third, so I dropped it.

## Restarting the wait matters less than the seconds

A fixed wait starts at the first message and ends no matter what. A restarting one (debounce) starts over on each message. The three pages above split on it: the DEV post counts from the first message, the other two restart.

^ Follow-ups caught, fixed wait against restarting wait with a 30 second cap
| Wait | Telegram | OpenStack rooms | Wiki on Discord |
|---|---|---|---|
| 5 s | 10% / 11% | 11% / 11% | 17% / 18% |
| 10 s | 27% / 29% | 27% / 31% | 34% / 37% |
| 15 s | 46% / 49% | 39% / 44% | 48% / 52% |

Restarting won by 5 points at most, because most turns with more than one message have exactly two. I'd still restart. It costs almost nothing extra, and it's kinder to the person who sends six.

The cap did nothing at 5 seconds: 30 and 60 gave the same result. It's there for the one person who never stops typing.

## Keep listening while the reply is being written

Your model needs a few seconds anyway. If a new message lands in that time, bin the draft and start again with everything in it. The person waits exactly as long as before.

```diagram Same delay, second message caught
 answer once started            "hi" ── wait 5 s ──► write 4 s ──► reply to "hi"
                                                        ▲
                                                 "my order is late"   gets a second reply

 cancel and redo                "hi" ── wait 5 s ──► write ✗
                                                        ▲
                                                 "my order is late" ── wait 5 s ──► write 4 s ──► one reply
```

^ Follow-ups caught when a reply takes 4 seconds to write, 30 second cap
| Wait | Log | Let it finish | Cancel and redo | Drafts thrown away per 100 replies |
|---|---|---|---|---|
| 3 s | Telegram | 5% | 13% | 2 |
| 3 s | OpenStack rooms | 6% | 17% | 5 |
| 3 s | Wiki on Discord | 9% | 23% | 4 |
| 5 s | Telegram | 11% | 19% | 2 |
| 5 s | OpenStack rooms | 11% | 25% | 6 |
| 5 s | Wiki on Discord | 18% | 30% | 4 |

On paper, a 5 second wait plus a 4 second draft you're willing to bin works like a 9 second wait. Here it scores the same as 8, because these logs only have whole seconds and I count a tie against it. You pay with a few wasted model calls.

It only works until the reply is out or something real has happened. So keep bookings, refunds and emails out of the drafting step, and do them after the last check.

And look at what's left: even then, about 70 to 80% of follow-ups arrive after you've answered. So make the second reply good. Give the model the whole chat including what it just sent, and tell it to add to that instead of starting over.

## What the two platforms promise

^ Read on 25 December 2026. Telegram Bot API 10.5 of 22 November 2026. WhatsApp pages updated 17 June, 4 November and 4 December 2026.
| | Telegram | WhatsApp |
|---|---|---|
| Your typing indicator | "set for 5 seconds or less", cleared when your message arrives | Gone "once you respond, or after 25 seconds, whichever comes first". The same call marks the message as read |
| Can you see the user typing? | Not in the list of update types | I didn't find it in the messages webhook reference |
| Same message delivered twice | Failed webhooks are repeated. `update_id` lets you "ignore repeated updates" | Retries for up to 7 days "can result in duplicate webhook notifications" |
| Order coming in | `update_id` lets you "restore the correct update sequence" | Webhooks "can be delayed or arrive out of order" |
| Order of your own messages going out | I found no statement | "not guaranteed to match the order of your API requests". Wait for `delivered` before the next one |

Three things follow:

1. **On Telegram, send the typing action again every 4 seconds or so,** or it disappears while you're still writing.
2. **On WhatsApp you get 25 seconds.** If you show the indicator from the first message, wait plus writing has to fit in that. The page doesn't say if a second call extends it.
3. **Don't sort WhatsApp messages by `timestamp` alone.** It has one-second resolution, and Meta's docs say two events in the same second share a value. Break ties with the order they reached you.

One trap in a library: Vercel's [Chat SDK](https://chat-sdk.dev/docs/concurrency) has a strategy called `debounce` that, going by its docs (I didn't run it), processes only the last message in the window. The earlier ones are dropped, so "my order is 4412" can vanish behind "hello?". Its `burst` strategy keeps them. Both default to 1.5 seconds. Whatever you use, check whether it merges or replaces.

## A debounce that doesn't lose messages or answer twice

A common recipe goes: push to a list, wait, check that you're the newest, read the list, clear the list. A message that lands between the read and the clear is gone.

I ran that recipe on made-up traffic, 360 messages in 30 chats, with a 2 millisecond gap between read and clear. Over 18 runs it lost anywhere from 0 to 15. My version lost none and answered none twice, with repeated deliveries and six workers. The gap is my guess at one network round trip, so your losses will differ. The output below is one full run, and the counts change every time.

```text python3 chat-debounce-test.py
rules: ok
storm 0: 360 messages, 0 lost, 0 answered twice, 13 drafts redone
storm 1: 360 messages, 0 lost, 0 answered twice, 30 drafts redone
storm 2: 360 messages, 0 lost, 0 answered twice, 42 drafts redone
same storm, read-then-clear recipe: 360 messages, 7 lost, 0 answered twice
same storm, read-then-clear recipe: 360 messages, 5 lost, 0 answered twice
same storm, read-then-clear recipe: 360 messages, 5 lost, 0 answered twice
```

The idea is to never delete. Store ids per chat, because Telegram's `message_id` is only [unique inside one chat](https://core.telegram.org/bots/api#message). Every message is a row with a state, and one transaction right before sending decides:

```python the last check in chat-debounce.py
newer = db.execute("SELECT 1 FROM msg WHERE chat=? AND state='new' AND arrived<? LIMIT 1",
                   (chat, first + self.cap)).fetchone()
if newer:
    db.execute("UPDATE msg SET state='new', draft=NULL WHERE draft=?", (draft,))
    return False
db.execute("UPDATE msg SET state='sending', since=? WHERE draft=?", (now, draft))
return True
```

[chat-debounce.py](/notes/chat-debounce.py) is the whole thing on SQLite, with [its test](/notes/chat-debounce-test.py). I also broke it on purpose in ten ways (no cap, no duplicate check, no lock and so on), and the test failed all ten.

What it can't do:

- **Promise exactly one send if a worker dies around the send.** Nobody can tell from the inside whether that message went out. It won't resend. `unsure()` lists those chats so you can look.
- **Stop the model halfway.** It checks when the draft is done, so a cancelled draft runs to the end first. Hook in your SDK's abort if you want those seconds back.
- **Run across several machines.** SQLite is one box. On Postgres you'd lock per chat, and I haven't tested that.

## Get your own number

You need times and who spoke. No text, no names:

```sql a safe export
SELECT created_at AS timestamp,
       CASE WHEN from_customer THEN 'customer' ELSE 'us' END AS sender,
       conversation_id AS chat          -- hash it if it's a phone number
FROM messages;
```

Then run [wait-curve.py](/notes/wait-curve.py). This is the first table it printed for the Telegram sample:

```text python3 wait-curve.py export.csv --skip bot
5,949 messages, 4,679 turns, 19% of turns have more than one message, 1,270 follow-ups

 wait |       fixed       | restarts, cap 30 s | someone else
  (s) |  caught  avg wait |  caught  avg wait | spoke before
    1 |      1%     1.0 s |      1%     1.0 s |      5%
    2 |      3%     2.0 s |      3%     2.0 s |      8%
    3 |      5%     3.0 s |      5%     3.0 s |     10%
    5 |     10%     4.9 s |     11%     5.0 s |     16%
    8 |     17%     7.8 s |     19%     8.0 s |     24%
   10 |     27%     9.6 s |     29%    10.0 s |     28%
   15 |     46%    14.0 s |     49%    14.9 s |     38%
   20 |     55%    18.6 s |     58%    19.6 s |     46%
   30 |     70%    27.7 s |     70%    27.7 s |     56%
   45 |     81%    41.6 s |     81%    41.6 s |     66%
   60 |     87%    55.9 s |     87%    55.9 s |     71%
```

With the export above, use `--skip us`. The second table does the cancel comparison, and `--draft` takes your real writing time.

**Watch the last column if a bot is already live.** A bot that answers after 4 seconds ends every turn at 4 seconds, so your log can't show the follow-up that would have come at 12. Use chats answered by humans, or from before the bot. WhatsApp's own chat export can also be too coarse, because [Android keeps only minutes](https://arxiv.org/abs/2605.03687). The script refuses those.

Then pick it backwards: decide how long a customer may wait in total, subtract your writing time, and the rest is your wait.

## Quick answers

### Is 3 seconds enough for a WhatsApp bot?

It caught 5 to 9% of follow-ups in the logs I measured. It does stop the fastest double messages. If you like 3 seconds for speed, keep it and add cancelling, which brought it to 13 to 23% with a 4 second draft.

### Should I show the typing indicator while waiting?

I'd show it once writing starts. On WhatsApp it lasts 25 seconds at most and also marks the message as read. I have no data on whether seeing it makes people stop typing.

## Sources

- [Telegram Bot API](https://core.telegram.org/bots/api)
- [WhatsApp: typing indicators](https://developers.facebook.com/documentation/business-messaging/whatsapp/typing-indicators)
- [WhatsApp: sending messages and delivery sequence](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/send-messages)
- [WhatsApp: webhooks, retries and timestamps](https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/overview)
- [Chat SDK: overlapping messages](https://chat-sdk.dev/docs/concurrency)
- [Telegram RU Group Chats dataset](https://huggingface.co/datasets/ru-dataset/tg-ru-group-chats)
- [OpenDev chat logs](https://meetings.opendev.org/irclogs/)
- [OpenDev: contact info](https://opendev.org/)
- [Miraheze channel logs](https://wm-bot.wmcloud.org/logs/%23miraheze/)
- [Martin et al., response times in WhatsApp and Instagram chats, 2026](https://arxiv.org/abs/2605.03687)
