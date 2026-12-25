---
name: A refund limit for your AI agent
kind: Experiment
short: What payment keys can limit, from six official docs, and a small tested gate for the part they can't: a daily total that holds when refunds come in parallel.
metaTitle: AI Agent Refund Limit: What API Keys Can and Can't Cap
metaDesc: Payment keys say who may refund, not how much. What six providers document, why a simple daily total leaks, and a small tested refund gate.
h1: Can you cap how much money an AI agent can refund?
published: 2026-12-26
updated: 2026-12-26
order: 73
group: Engineering
services: ai-automation, architecture-review
related: agent-tool-approval-unlisted-tools-run, langgraph-retry-policy-default-errors-tool-runs-twice, ai-agent-shows-wrong-customer-data, employee-leaves-ai-agent-automation-connections-stop-working
---

Yes, but don't expect the API key to do it. In the official docs of six payment providers I found permissions that say whether a key may refund, and none that say how much. Stripe comes closest with approval rules, set next to the key. They can check the amount of one refund and the number of requests. None of the six shows a daily total in money. That part goes in your own code, and the simple version leaks.

## What each permission can limit

^ Read on 25 December 2026. "Not on the page" means I didn't find it in the linked docs. It doesn't prove the setting doesn't exist. Rows are alphabetical.
| Provider | What the permission says | Amount per refund | Daily total in money | Number of refunds |
|---|---|---|---|---|
| Adyen | A role on the API credential. The [common payment roles](https://docs.adyen.com/development-resources/api-credentials/roles/) are broad, like "use our Checkout API", and [refunds](https://docs.adyen.com/online-payments/refund/) are part of that API. Only refunds without an original payment have a role of their own | Not on the page | Not on the page | Not on the page |
| PayPal | Refunds have [their own scope](https://github.com/paypal/paypal-rest-api-specifications/blob/main/openapi/payments_payment_v2.json): "Permission to initiate a refund on a capture transaction" | Not in the scope | Not in the scope | Not in the scope |
| Razorpay | One set of [API keys](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/), with no permissions to pick on that page. OAuth for partners has [read_only and read_write](https://razorpay.com/docs/partners/technology-partners/onboard-businesses/integrate-oauth/integration-steps/), each for all resources | Not on the page | Not on the page | Not on the page |
| Shopify | [refundCreate](https://shopify.dev/docs/api/admin-graphql/latest/mutations/refundCreate) needs the orders scope. [write_orders](https://shopify.dev/docs/api/usage/access-scopes) also covers normal order changes | Not on the page | Not on the page | Not on the page |
| Square | [PAYMENTS_WRITE](https://developer.squareup.com/docs/oauth-api/square-permissions) covers refunding and also taking payments. A [personal access token](https://developer.squareup.com/docs/build-basics/access-tokens) is unrestricted | Not on the page | Not on the page | Not in the permission. The API stops at [20 per payment](https://developer.squareup.com/docs/payments-api/refund-payments) |
| Stripe, the key | [None, Read or Write](https://docs.stripe.com/keys/restricted-api-keys) per resource | Not on the page | Not on the page | Not on the page |
| Stripe, approval rules | A [rule](https://docs.stripe.com/account/approvals) that pauses or blocks a refund before it runs | Yes, a threshold | Not on the page | Yes, requests "within a certain duration" |

Details that matter if you're setting this up:

- **Stripe:** tag the key as an [agent key](https://docs.stripe.com/keys#agent-keys) and refunds need approval by default. You can loosen that. Also, "only one active rule can apply to a given action", so put the amount and the count in one rule, joined with `or`.
- **Shopify:** there's a second door. [returnProcess](https://shopify.dev/docs/api/admin-graphql/latest/mutations/returnProcess) can issue refunds too, and it needs `write_returns` instead. In January 2026 [a developer asked](https://community.shopify.dev/t/proposal-orders-write-transactions-scope/28320) for a separate refund scope, because, by their account, an app had leaked its tokens and somebody used them for refunds. Shopify staff said they'd look at it. I don't see one on the scopes page today.
- **Square:** an [unlinked refund](https://developer.squareup.com/docs/refunds-api/unlinked-refunds) has no original payment, so there's no original amount to compare it with.

Most of them do stop you from refunding more than the payment. [Stripe](https://docs.stripe.com/refunds), [Adyen](https://docs.adyen.com/online-payments/refund/), [Razorpay](https://razorpay.com/docs/payments/refunds/), [Square](https://developer.squareup.com/docs/payments-api/refund-payments) and PayPal's spec all say so for normal refunds. On Shopify it's a field in the request, [allowOverRefunding](https://shopify.dev/docs/api/admin-graphql/latest/input-objects/RefundInput). It's off by default, and whoever writes the request can switch it on.

So here's my reading: with no approval rule and no gate, a leaked or confused key can refund every payment it can reach that's still refundable. On Shopify that's [the last 60 days of orders](https://shopify.dev/docs/api/usage/access-scopes) unless the app also has `read_all_orders`.

## A cap per refund isn't a budget

Say the agent can never refund more than 50.00 at once:

^ What still gets through a cap of 50.00 per refund
| What happens | Maths | Money out |
|---|---|---|
| 40 different orders | 40 x 50 | 2,000 |
| One 300.00 order, split up | 6 x 50 | 300 |
| One 50.00 refund on a 200.00 order. The answer gets lost, and it's tried 3 more times as a new refund | 4 x 50 | 200 instead of 50 |
| With a daily total of 200.00, just before and just after midnight | 2 x 200 | 400 within minutes |
| A daily total of 200 in each of 3 currencies | 3 separate caps | 200 of each |

A count puts a ceiling on the first one, but 10 a day at 50.00 is still 500, and it only touches the split-up order if it's below 6. So set both numbers low. If a Stripe rule asks a person above 20.00 or after 10 requests a day, the most that gets out unasked should be 10 x 20 = 200. That's my reading of the page. It doesn't say how long the duration can be, or what happens when requests arrive together, so try it in a sandbox first.

## The simple daily total leaks

This is what most people would write first: add up today's refunds, compare with the cap, pay, write it down. It works in every demo, because a demo has one chat.

I ran it against a fake bank on my laptop that takes 0.02 seconds to answer. Made-up orders, 50.00 each, a daily cap of 200.00. **Nothing here touched a real payment provider.** "Paid" is counted from the bank's list, not from the agent's.

^ 5 refund requests per worker, 30 rounds per row. Python 3.15, SQLite 3.54.
| Version | Running at once | Went over 200.00 | Worst round |
|---|---|---|---|
| Check, then pay | 8 threads | 30 of 30 | 550.00 |
| Check, then pay | 8 processes | 30 of 30 | 550.00 |
| Same, inside BEGIN and COMMIT | 8 threads or 8 processes | 30 of 30 | 1,600.00 |
| Same, with a lock in the program | 8 threads | 0 of 30 | 200.00 |
| Same, with a lock in the program | 8 processes | 30 of 30 | 550.00 |
| Check, then pay | 2 threads, same moment | 30 of 30 | 250.00 |
| Check, then pay | 2 threads, random pauses up to 0.2 s | 7 of 30 | 250.00 |
| **The gate below** | all of the above | **0 of 30 each** | **200.00** |

- **550.00 isn't random.** All eight read "0.00 so far" and pay. Then the first three results get written down, and after each one there's still room for one more. 8 + 3 = 11 refunds.
- **The transaction made it worse.** In SQLite, the write after the payment fails if someone else wrote in the meantime ([documented](https://www.sqlite.org/lang_transaction.html)). The money is gone and the log doesn't know, so the total stays low and it keeps paying. That's SQLite. I didn't run other databases.
- **The lock only helps inside one process.** Two servers have two locks.
- **Two chats are enough.** With random pauses it was 45 of 210 rounds over seven runs, between 4 and 9 per run, so yours will differ. That's the nasty kind, since it passes your test and fails on a busy day.

## The version that holds

Reserve first, pay second:

```diagram Three steps, and only the first one is locked
 agent asks for a refund
        │
        ▼
 1. lock, check all caps, write "open", unlock ──► no room: refused
        │
        ▼
 2. ask the provider, always with the same key
        │
        ├── accepted ──────► 3. "accepted", counts for 24 hours
        ├── refused ───────► 3. "failed", gives the room back
        └── no answer ─────► stays "open", keeps counting
```

The rule doing the work is the last line. **No answer isn't a no.** An open refund keeps using up the budget until someone knows what happened to it.

```python using it
gate = RefundGate("refunds.db", provider,
                  caps={"USD": {"each": 5000, "day": 20000}}, max_count=10)
gate.add_order("A-1001", "USD", 12000)            # from your shop, never from the model

# inside the agent's tool: the model picks the amount, your code fills in the rest
gate.request("ticket-81:A-1001", "A-1001", 3000)  # "accepted", "failed", "open" or "no: <reason>"

gate.recover()                                    # at startup and every minute
```

[refund_gate.py](/notes/refund_gate.py) is 146 lines with no dependencies. You write the small `provider` adapter for your payment API. [refund_gate_test.py](/notes/refund_gate_test.py) is the whole test, fake bank included. Put both in one folder and run `python3 refund_gate_test.py`.

^ What I threw at it. Cap 200.00 a day, all with the fake bank.
| Situation | What the gate did |
|---|---|
| Process killed after reserving, before paying | `recover` sends it with the same key. Paid once |
| Process killed after paying, before writing it down | `recover` finds it at the bank. The day ends at 200.00. Check-then-pay ended at 400.00 |
| 4 busy workers killed at random moments, 15 times | The day ended at exactly 200.00, and both books matched |
| Provider refuses, or the refund fails days later | The room comes back |
| Timeout, and the agent asks 5 times | "open" 5 times, paid at most once |
| Still open after 25 hours | Not sent again. Goes to a person, still counts |
| 8 requests of 30.00 at once on a 100.00 order | 3 paid |
| 23:59 and 00:01 | 200.00 in total by default. With a calendar day in the local time zone, 400.00 |
| Several currencies | One cap each. No cap set means no refund |

I also broke the gate on purpose in 20 ways, like not counting open refunds or dropping the order check. The test missed one at first (a window of 1 hour instead of 24), so I added a check for it. Now it catches all 20.

### Three choices you should know about

1. **It counts the last 24 hours, not the calendar day.** That kills the midnight trick and every time zone question. If finance wants calendar days, set `tz="Europe/Paris"` or yours, and know that two days can touch.
2. **It stops resending after 20 hours.** [Stripe](https://docs.stripe.com/api/idempotent_requests) may drop keys once they're 24 hours old, and [Shopify](https://shopify.dev/docs/apps/build/apis/graphql-admin/implementing-idempotency) does it after 24 hours. After that, the same key can pay again. Adyen says [7 to 14 days](https://docs.adyen.com/development-resources/api-idempotency/). Look yours up and change the number. What else goes wrong when [a tool runs twice](/notes/langgraph-retry-policy-default-errors-tool-runs-twice) is its own note.
3. **The key names the decision, not the attempt.** Ticket plus order, made by your code. If the model invents keys, every retry is a new refund. The price is that a second partial refund in the same ticket gets refused until your code gives it a new key.

One trap with Stripe: if an approval rule stops a refund, you get an `approval_required` error, but the refund isn't dead. A person can approve it within 14 days and then [it completes by itself](https://docs.stripe.com/account/approvals). So your adapter must not report that as "failed". Return "waiting" from `find`, and close it when the approval event comes in.

## What still needs a person

- **Picking the numbers.** Start from what you'd be fine losing on the worst day.
- **Everything the gate refuses.** Too big, too many, no cap for that currency. If a person approves those in chat, check that [the refund tool is really on the approval list](/notes/agent-tool-approval-unlisted-tools-run).
- **Refunds that stay open.** Someone has to look in the provider's dashboard, then call `settle(key, "accepted")` or `settle(key, "failed")`.
- **Refunds that fail later.** The customer still has no money. Stripe says you then need [another way to pay them](https://docs.stripe.com/refunds#failed-refunds).
- **Whether the refund is deserved.** The gate limits the damage. It has no idea if the parcel really was broken, or if [the order belongs to the person asking](/notes/ai-agent-shows-wrong-customer-data).

And the agent must not hold the payment key itself, or it can skip the gate. Keep the key in the service that runs the gate, with the fewest permissions you can give it. Refunds made by people in the dashboard don't pass through here either, so they don't count unless you add them.

## What I didn't check

- No real provider, not even a sandbox. The permission table is from reading. The gate ran against a fake bank only.
- One machine and one SQLite file. For several servers you need a shared database and a lock that covers the whole check, and I haven't run that.
- I killed processes. I didn't pull the power plug.
- Other providers. A daily total does exist elsewhere: [Pay.nl](https://support.pay.nl/en/knowledge/card-refund-limits-en) has one for card refunds, listed under payment terminals. So ask yours.
- Pages behind a login. Your dashboard or your contract may have limits the public docs don't mention.

## Quick answers

### Can a Stripe restricted key have a refund limit?

Not according to the docs page. A key gets None, Read or Write per resource. The amount threshold lives in approval rules, which are set up separately. You can limit a rule to agent keys.

### Should the agent say "you've been refunded"?

Only on "accepted", and even then "the refund is on its way" is safer, because it can still fail at the bank. On "open", say it's being checked.

## Sources

- [Stripe: restricted API keys](https://docs.stripe.com/keys/restricted-api-keys)
- [Stripe: API keys for autonomous agents](https://docs.stripe.com/keys#agent-keys)
- [Stripe: set up two-party approvals](https://docs.stripe.com/account/approvals)
- [Stripe: refunds](https://docs.stripe.com/refunds)
- [Stripe: idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [Shopify: API access scopes](https://shopify.dev/docs/api/usage/access-scopes)
- [Shopify: refundCreate, API version 2026-10](https://shopify.dev/docs/api/admin-graphql/latest/mutations/refundCreate)
- [Shopify: returnProcess](https://shopify.dev/docs/api/admin-graphql/latest/mutations/returnProcess)
- [Shopify: implementing idempotency](https://shopify.dev/docs/apps/build/apis/graphql-admin/implementing-idempotency)
- [Shopify developer forum: proposal for a separate refund scope, January 2026](https://community.shopify.dev/t/proposal-orders-write-transactions-scope/28320)
- [Square: OAuth permissions](https://developer.squareup.com/docs/oauth-api/square-permissions)
- [Square: refund payments](https://developer.squareup.com/docs/payments-api/refund-payments)
- [Square: unlinked refunds](https://developer.squareup.com/docs/refunds-api/unlinked-refunds)
- [PayPal: Payments API v2 specification, version 2.12](https://github.com/paypal/paypal-rest-api-specifications/blob/main/openapi/payments_payment_v2.json)
- [Adyen: API credential roles](https://docs.adyen.com/development-resources/api-credentials/roles/)
- [Adyen: refunds](https://docs.adyen.com/online-payments/refund/)
- [Adyen: API idempotency](https://docs.adyen.com/development-resources/api-idempotency/)
- [Razorpay: API keys](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/)
- [Razorpay: OAuth integration steps](https://razorpay.com/docs/partners/technology-partners/onboard-businesses/integrate-oauth/integration-steps/)
- [Razorpay: refunds](https://razorpay.com/docs/payments/refunds/)
- [Pay.nl: card refund limits](https://support.pay.nl/en/knowledge/card-refund-limits-en)
- [SQLite: transactions](https://www.sqlite.org/lang_transaction.html)
