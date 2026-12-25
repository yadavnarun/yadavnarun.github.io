---
name: When an account behind your agent hits zero
kind: Method
short: What stops when one of the accounts behind an AI agent runs out of credit, what the customer gets, and how to find out first. A table of 12 services, an SDK test and a small error sorter.
metaTitle: AI Agent Stopped Working? What Happens When Credits Run Out
metaDesc: What stops when OpenAI, Twilio, Make, Zapier or Retell credit runs out, whether work is held or lost, the error codes and an alert checklist.
h1: Our AI agent ran out of credit. Will customers notice before we do?
published: 2026-12-26
updated: 2026-12-26
order: 96
group: Engineering
services: ai-automation, architecture-review
related: ai-agent-was-down-are-missed-messages-lost-by-channel, llm-sdk-default-timeouts-retries, ai-voice-agent-uptime-sla-what-vendors-commit-to
---

Probably yes. When one account behind an AI agent hits zero, calls go unanswered or replies stop, while your site and dashboards can still look healthy. Zapier holds the work, and so does Make until its queue is full. n8n Cloud fails every run a trigger starts. Auto top-up helps, but a monthly cap or a declined card can switch it off. So alert on the "no money" error itself, and send a real test message on a schedule.

Two public reports show how long it can take. One agency wrote that a client's website chat was down for [close to two months](https://community.retellai.com/t/two-workspaces-silently-started-returning-402-credit-balance-exhausted/3521) before anyone noticed the empty balance. Another team ran [63 hours](https://blog.rezscore.com/dev/dev-the-chatbot-kept-talking-after-the-api-balance-hit-zero/) with an empty model account and green health checks. Their backup model kept chatting, which hid it.

## What stops, by service

I read the official pages on 26 December 2026. I didn't empty any account to test this, so every row is read, not tested. "No statement" means I looked on the linked pages and found nothing. It doesn't mean nothing happens.

^ At zero balance or at the plan's limit. Alphabetical, read and not tested
| Service | What stops, how fast | What the customer gets | The work | Error | Warning and auto top-up | What can still stop it |
|---|---|---|---|---|---|---|
| Anthropic | [API calls](https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage). Speed: no statement | Up to your app | No statement | [402 `billing_error`](https://platform.claude.com/docs/en/api/errors) documented, [400 reported](https://github.com/anthropics/anthropic-sdk-typescript/issues/618) | Auto-reload. Low-balance warning: no statement | [A spend limit you set, or the monthly cap](https://platform.claude.com/docs/en/api/rate-limits) |
| ElevenLabs Agents | [New conversations](https://elevenlabs.io/docs/changelog/2026/12/7), refused at the start. Running calls: no statement | On the web, [a generic reason](https://elevenlabs.io/docs/changelog/2026/11/9). Phone: no statement | Refused | `quota_exceeded`, `payment_issue` | [Usage email](https://elevenlabs.io/docs/help-center/account/general/can-i-be-notified-when-im-running-low-on-credits), if you switch it on. Alert on rejected conversations, on by default. [Auto Top Up](https://elevenlabs.io/docs/overview/administration/pay-as-you-go) with Pay As You Go, usage based billing on older plans | A failed top-up, a monthly purchase cap if 2FA is off, or [the maximum you set](https://elevenlabs.io/docs/help-center/account/general/how-do-i-change-the-usage-based-billing-threshold-for-my-account) |
| Google Gemini API, Prepay | [All keys in all projects](https://aistudio.google.com/docs/billing) on that billing account, together, after a delay of about 10 minutes | Up to your app | No statement | [402 `payment_required`](https://aistudio.google.com/docs/api-errors) documented, [429 reported](https://discuss.ai.google.dev/t/429-resource-exhausted-your-prepayment-credits-are-depleted-but-ai-studio-billing-page-is-inaccessible/169541) | Auto-reload. Low-balance warning: no statement | The monthly auto-charge limit |
| Make | [Scenarios](https://www.make.com/en/pricing). Speed: no statement | No statement | **Held** in the webhook queue. When it's full, [400 `Queue is full`](https://help.make.com/webhooks) | [`OperationsLimitExceededError`](https://help.make.com/fix-errors-and-warnings) | [Email at 90% and 100%](https://help.make.com/how-to-track-credits), sometimes 75%. Auto-purchase | [Auto-purchase stops at your plan's number of credits. A failed payment](https://help.make.com/extra-credits) |
| n8n Cloud | [Every run a trigger or webhook starts](https://support.n8n.io/article/can-you-reset-my-executions), at once. On paid plans, chat runs aren't affected | No statement | **Not queued.** You retry failed runs by hand | `Execution limit reached. Consider upgrading your plan.` | No statement on that page | Not applicable |
| OpenAI | [API calls](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing), "may not stop immediately" | Up to your app | No statement | [429 `credit_balance_exhausted`](https://developers.openai.com/api/docs/guides/error-codes) | Auto recharge. Email if it fails. Low-balance warning: no statement | The monthly recharge limit |
| Retell | [Calls and chat](https://docs.retellai.com/accounts/billing), at zero | No statement. [A user reported](https://community.retellai.com/t/error-credit-balance-exhausted-please-top-up-to-continue/3254) inbound calls stopped working | No statement | [`credit_exhausted`](https://docs.retellai.com/reliability/debug-call-disconnect) on the call, 402 on the API | Auto recharge, tries up to three cards. Email if all are declined | Your spending limit, even with credits left |
| Twilio | [The whole account](https://www.twilio.com/docs/usage/fraud-response-guide/engage), "not often" right at zero | [The call isn't answered](https://www.twilio.com/docs/api/errors/10003). What they hear: no statement | [Queued outgoing texts fail](https://www.twilio.com/docs/api/errors/30002). Incoming texts: no statement | 10003 call, [20005](https://www.twilio.com/docs/api/errors/20005) API, 30002 text | Balance trigger, auto-recharge | A recharge that "wasn't available" |
| Vapi | [New calls](https://docs.vapi.ai/billing/manage-billing-and-credits), at zero with auto-reload off. Running calls: no statement | [The phone might never ring](https://docs.vapi.ai/calls/troubleshoot-call-connection-errors), ring with no answer, or drop | No statement | [`call.start.error-subscription-insufficient-credits`](https://docs.vapi.ai/calls/call-ended-reason) | Auto-reload. Low-balance warning: no statement | A failed payment freezes the account |
| Vonage | [The APIs](https://developer.vonage.com/en/account/guides/payments), at zero | No statement | **Your numbers "are cancelled"**, or ["may be"](https://developer.vonage.com/en/dashboard/control/billing-and-payments) on another page | [`low-balance`](https://developer.vonage.com/en/api-errors) | Email at a level you set, auto reload | Bank transfer: no auto reload |
| WhatsApp, no payment method | [Replies after the month's free ones](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing) | No reply | Not delivered | [131042](https://developers.facebook.com/documentation/business-messaging/whatsapp/support/error-codes) covers payment problems | No statement | No statement |
| Zapier, Classic Zaps | [New runs](https://help.zapier.com/hc/en-us/articles/8496181445261), at the task limit | No statement | **Held, not lost.** [You replay them](https://help.zapier.com/hc/en-us/articles/37454233721869) | Status `held` | [Email at 80% and 100%](https://help.zapier.com/hc/en-us/articles/8496196837261). Pay-per-task | [3 times your plan's tasks](https://help.zapier.com/hc/en-us/articles/15279018245901), or the owner turning it off |

[Download the table as CSV](/notes/zero-balance-by-service.csv). It has an exact quote and all the links for each row.

Some pages don't agree. Make's FAQ says queued webhooks are processed "once your scenarios resume", and its error page says scheduling is disabled. So check that every scenario is really on again. Anthropic and Google document a 402, and users report something else: a 400 at Anthropic, [as late as November](https://blog.rezscore.com/dev/dev-the-chatbot-kept-talking-after-the-api-balance-hit-zero/), and a 429 at Google in [June](https://discuss.ai.google.dev/t/429-resource-exhausted-your-prepayment-credits-are-depleted-but-ai-studio-billing-page-is-inaccessible/169541) and [August](https://discuss.ai.google.dev/t/429-prepayment-credits-are-depleted-despite-funded-prepay-balance/180245). Handle both. The August account still showed credit, so check the balance before you pay again.

## One message, start to finish

A customer calls, the agent books a slot, and a Zap puts it in your calendar. That's four or five accounts. Here's where each can fail without telling you:

```diagram Where an empty account goes quiet
 customer calls
      │
      ▼
 phone account ─────► empty: not answered, the agent never sees a call
      │
      ▼
 voice platform ────► empty: refused, "read" requests still work
      │
      ▼
 model account ─────► empty: looks like heavy traffic, or a backup hides it
      │
      ▼
 "You're booked!"
      │
      ▼
 automation ────────► at its limit: held or failed, nobody gets the booking
```

- **The phone account.** If the call never reaches your agent, there's no failed conversation in the agent's logs. You see a quiet day. That's my inference from Twilio's error page.
- **The health check.** In that two-month case, reading agents and chats kept returning 200. Only starting a chat failed. Retell's staff [confirmed why](https://community.retellai.com/t/two-workspaces-silently-started-returning-402-credit-balance-exhausted/3521): reads skip the balance check.
- **The model.** OpenAI sends the same 429 status for "empty" and "too busy".
- **The last step.** This is the nasty one. The caller heard a yes, and the booking sits in a held run.
- **The alarm.** On n8n Cloud, error workflows [fail at the limit too](https://support.n8n.io/article/can-you-reset-my-executions). If your alert is a workflow there, or a text from the same phone account, it dies with the thing it watches.

## What your code sees

I pointed the SDKs at a fake server on my laptop that gives each vendor's out-of-credit reply. The requests are made up, no real API was called, and outside network traffic was blocked. Everything is on default settings unless the row says otherwise.

^ One call to an empty account, 26 December 2026. Times are rounded.
| Client | Reply | Requests | Gave up after | Exception | Same exception as |
|---|---|---|---|---|---|
| `openai` 3.76.1 | 429, old or new code | 3 | 1 to 2 s | `RateLimitError` | too busy |
| `openai-agents` 0.30.0 | 429, old or new code | 3 | 1 to 2 s | `RateLimitError` | too busy |
| `langchain-openai` 1.8.11 | 429, old or new code | 3 | 1 to 2 s | `OpenAIRateLimitError` | too busy |
| the same with `.with_retry()` | 429, old or new code | **9** | about 8 s | `OpenAIRateLimitError` | too busy |
| `litellm` 1.115.0 | 429, old or new code | 3 | 1 to 2 s | `RateLimitError` | too busy |
| `pydantic-ai-slim` 2.84.0 | 429, old or new code | 3 | 1 to 2 s | `ModelQuotaExceededError` | nothing else here |
| `openai` 3.76.1 | plain 402 | 1 | at once | `APIStatusError` | nothing else here |
| `anthropic` 2.25.0 | 400, low credit | 1 | at once | `BadRequestError` | **a broken request** |
| `anthropic` 2.25.0 | 402 `billing_error` | 1 | at once | `PaymentRequiredError` | nothing else here |
| `anthropic` 2.25.0 | 429, monthly cap | 3 | 1 to 2 s | `EnforcedSpendLimitReachedError` | nothing else here |
| `google-genai` 3.12.0 | 402 | 1 | at once | `ClientError` | too busy |
| the same with `HttpRetryOptions()` | 429, reported text | **5** | about 17 s | `ClientError` | too busy |

The old OpenAI code is `insufficient_quota`, the new one `credit_balance_exhausted`. The JavaScript SDK (6.49.0, not the latest) also sent 3 requests and threw `RateLimitError`.

The retries only cost seconds. The bigger problem is the label. If your dashboard counts `RateLimitError` as "busy", an empty account looks like a popular day. OpenAI's page says retrying [won't restore access](https://developers.openai.com/api/docs/guides/error-codes) and tells you to read `error.code`. OpenAI's code was there in every client I ran, in the exception or in its text. You just have to look.

One unknown: a server can send `x-should-retry: false`, and then the OpenAI SDK stopped after 1 request. I don't know whether the real API sends that with this error.

## A small error sorter

[money_error.py](/notes/money_error.py) takes an SDK exception, a logged status and body, or a call-ended reason. It answers `no_money`, `too_busy`, `bad_key` or `other`.

```python page someone, don't retry
from money_error import sort_error

try:
    answer = ask_model(message)
except Exception as e:
    if sort_error(e) == "no_money":
        page_someone(e)          # once per incident, not once per customer
    answer = FALLBACK_LINE       # fixed text, not written by a model
```

```text from the command line
$ python3 money_error.py 429 '{"error": {"code": "credit_balance_exhausted"}}'
no_money
$ python3 money_error.py credit_exhausted
no_money
```

"No money" includes limits you set yourself, because a person has to act there too. It got all 61 fake replies in the SDK test right, and its [own tests](/notes/money_error_test.py) pass 45 of 45. I wrote both the sorter and the tests, so that's not proof for a vendor that isn't in there. Three traps are built in:

- Anthropic's low-credit 400 can only be recognised by its text. If they reword it, the sorter says `other`. So page on a pile of `other` as well.
- `quota_exceeded` means no credits at ElevenLabs and a daily quota at Google. The status decides.
- Twilio's and WhatsApp's number codes only count when you pass `vendor="twilio"` or `vendor="whatsapp"`. Twilio also suspends accounts over policy, so check the balance first.

The SDK test is [out-of-credit-sdk-test.py](/notes/out-of-credit-sdk-test.py), and [this](/notes/out-of-credit-node-test.mjs) is the JavaScript one.

## The one-page checklist

One row per account: phone, voice platform, model, automation, WhatsApp, and anything they call.

**Who**

- **Card holder:** name, and when the card expires.
- **Second contact** who can log in and pay today. Try it once.
- **Where billing emails go.** A shared inbox. In the Retell case, staff said one possible reason no email went out was that nobody on the workspace had the billing role.

**Money**

- Auto top-up is on, and the threshold covers your busiest weekend.
- Every cap is written down: top-up cap, spending limit, plan limit. Any of them can stop you with a working card.
- A backup card, where the vendor allows one.

**Alarm**

- Page on the first `no_money`. Don't wait for a percentage.
- Every 15 minutes, send one real test message through the paid path. Loading a page or listing agents doesn't count.
- Alert when there are no finished conversations during opening hours.
- The alarm runs on none of the accounts it watches.
- If you have a backup model, alert when it takes over.

**Fallback line**

- Chat: "Our assistant can't answer right now. Leave your number and a person will get back to you." Fixed text in your code.
- Calls: "Sorry, our assistant isn't available. Please call [second number] or leave a message." A recorded file, not a voice generated on the empty account.
- If the phone account itself is empty, that line can't play. Put a second number from a different provider on your website.

**After you pay**

- Wait. Twilio says 5 to 10 minutes, OpenAI says a few. Google says bank transfers can take days.
- Send a test message yourself.
- Replay held runs and retry failed ones by hand. Check [how old they are](/notes/ai-agent-was-down-are-missed-messages-lost-by-channel) first, so nobody gets a two day old answer.

The 15 minutes and the wording are my picks. Change them.

## What I didn't check

- No account was emptied, so the vendor behaviour is what their pages say.
- Vendors change these rules. Retell moved older workspaces to prepaid credits [on 30 September 2026](https://docs.retellai.com/deprecation-notice/2026/09-30_legacy_billing).
- Twilio's help centre and Vonage's support articles wouldn't load for me. I used their developer docs.
- I tested one version of each SDK, without streaming.
- The two outage stories are what those teams wrote. I can't verify them.

## Quick answers

### Is OpenAI's insufficient_quota the same as a rate limit?

No, but both arrive as HTTP 429 and the Python SDK raises `RateLimitError` for both. Read `error.code`. `credit_balance_exhausted` and `insufficient_quota` mean money or a limit, and waiting a few seconds won't help. `rate_limit_exceeded` and `slow_down` mean slow down and try again.

### Does auto-recharge mean we can't run out?

No. OpenAI, Google and Make all document a cap on automatic top-ups, and cards get declined. On Retell a monthly spending limit pauses calls even when there are credits left.

### Do we lose messages when Zapier or Make runs out?

Mostly held. Zapier keeps the trigger data for Classic Zaps and you replay the runs. Make queues webhooks until the queue is full, then rejects new ones. n8n Cloud doesn't queue: runs started by a trigger or webhook fail, and you retry them by hand.

## Sources

- [OpenAI: prepaid API billing](https://help.openai.com/en/articles/8264644-setting-up-and-managing-prepaid-api-billing)
- [OpenAI: error codes](https://developers.openai.com/api/docs/guides/error-codes)
- [Anthropic: paying for API usage](https://support.claude.com/en/articles/8977456-how-do-i-pay-for-my-claude-api-usage)
- [Anthropic: API errors](https://platform.claude.com/docs/en/api/errors)
- [Anthropic: rate and spend limits](https://platform.claude.com/docs/en/api/rate-limits)
- [Anthropic TypeScript SDK: issue 618, the 400 for low credit](https://github.com/anthropics/anthropic-sdk-typescript/issues/618)
- [Google: Gemini API billing](https://aistudio.google.com/docs/billing)
- [Google: Gemini API errors](https://aistudio.google.com/docs/api-errors)
- [ElevenLabs: changelog, 7 December 2026](https://elevenlabs.io/docs/changelog/2026/12/7)
- [ElevenLabs: Pay As You Go and Auto Top Up](https://elevenlabs.io/docs/overview/administration/pay-as-you-go)
- [Make: what happens when credits run out](https://www.make.com/en/pricing)
- [Make: webhooks](https://help.make.com/webhooks)
- [Make: errors and warnings](https://help.make.com/fix-errors-and-warnings)
- [n8n: the execution limit](https://support.n8n.io/article/can-you-reset-my-executions)
- [Retell: billing](https://docs.retellai.com/accounts/billing)
- [Retell: disconnection reasons](https://docs.retellai.com/reliability/debug-call-disconnect)
- [Retell forum: two workspaces silently returning 402](https://community.retellai.com/t/two-workspaces-silently-started-returning-402-credit-balance-exhausted/3521)
- [RezScore: the chatbot kept talking after the balance hit zero](https://blog.rezscore.com/dev/dev-the-chatbot-kept-talking-after-the-api-balance-hit-zero/)
- [Twilio: error 10003](https://www.twilio.com/docs/api/errors/10003)
- [Twilio: error 20005](https://www.twilio.com/docs/api/errors/20005)
- [Twilio: error 30002](https://www.twilio.com/docs/api/errors/30002)
- [Vapi: billing and credits](https://docs.vapi.ai/billing/manage-billing-and-credits)
- [Vapi: call connection errors](https://docs.vapi.ai/calls/troubleshoot-call-connection-errors)
- [Vonage: payments](https://developer.vonage.com/en/account/guides/payments)
- [Meta: WhatsApp pricing rules](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing)
- [Zapier: Classic Zap limits](https://help.zapier.com/hc/en-us/articles/8496181445261)
- [Zapier: held runs](https://help.zapier.com/hc/en-us/articles/37454233721869)
