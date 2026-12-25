---
name: Fake senders and AI email agents
kind: Experiment
short: What seven inbound email routes tell your agent about the sender, which of 25 made-up emails fool a plain From match, and which actions need more than a match.
metaTitle: Can Someone Fool Your AI Email Agent With a Fake Sender?
metaDesc: I ran 25 made-up emails past a plain From match and a DMARC check. What got in, what your inbound email service tells you, and what needs a second check.
h1: Can someone fool our AI email agent by pretending to be a customer?
published: 2026-12-26
updated: 2026-12-26
order: 93
group: Engineering
services: ai-automation, architecture-review
related: ai-phone-agent-last-four-digits-identify-caller, ai-agent-draft-emails-but-not-send-permissions, ai-agent-shows-wrong-customer-data
---

Yes, if the agent finds the account by matching the From address. In my test that match accepted 9 of 14 made-up emails the customer never sent. A stricter check, built on a DMARC pass from your own mail server, cut it to 3. It also held back 4 real emails the plain match let through. DMARC proves the domain and never the person, so a hijacked mailbox still passes. Anything that changes an account needs a second check.

This isn't theory. In September 2026 [Intigriti wrote up](https://www.intigriti.com/researchers/blog/hacking-tools/hacking-ai-customer-service-agents) a researcher's work on AI support agents, where a chatbot took a faked From header as the customer.

## What your agent is told about the sender

There are three checks. **SPF** asks if the sending server is allowed to send for a domain, which may not be the one in From. **DKIM** checks a signature, also possibly from another domain. **DMARC** passes when at least one of them passes for a domain that matches the one in From. That makes DMARC the one you want, and it's the one that's often missing.

^ What each route hands you. From the official pages, read on 26 December 2026, not tested on live accounts. Alphabetical.
| Route | Where to look | What the values mean | What's missing |
|---|---|---|---|
| Amazon SES | [`spfVerdict`, `dkimVerdict`, `dmarcVerdict`](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-notifications-contents.html) | `PASS`, `FAIL`, `GRAY`, `PROCESSING_FAILED`. For DMARC, `GRAY` means it wasn't evaluated | I found no statement on that page about emails with two From headers |
| Gmail API | [`payload.headers` or `raw`](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages). Google's help pages point to the [`Authentication-Results`](https://knowledge.workspace.google.com/admin/security/troubleshoot-dkim-issues) header | Text you parse yourself | The message reference has no separate SPF, DKIM or DMARC field |
| Mailgun | [`X-Mailgun-Spf`, `X-Mailgun-Dkim-Check-Result`](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/spam-filter). Since May 2026 [results are in URL posts too](https://www.mailgun.com/releases/authentication-results-in-inbound-route-url-posts/) | SPF: `Pass`, `Neutral`, `Fail`, `SoftFail`. DKIM: `Pass`, `Fail` | The two headers belong to a spam filter that's off by default. The May note mentions DMARC but names no field |
| Microsoft Graph | [`internetMessageHeaders`](https://learn.microsoft.com/en-us/graph/api/resources/message?view=graph-rest-1.0), only if you ask with `$select` | [`dmarc=pass`, `fail`, `bestguesspass`, `none`](https://learn.microsoft.com/en-us/defender-office-365/message-headers-eop-mdo), plus Microsoft's own `compauth` | The [sample headers](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-about) don't start with a server name, so you can't tell by name who wrote them |
| Postmark | [`Received-SPF` and `X-Spam-Tests`](https://postmarkapp.com/developer/user-guide/inbound/parse-an-email) in `Headers` | SPF: `pass`, `neutral`, `softfail`, `fail`. [`DKIM_VALID_AU`](https://spamassassin.apache.org/old/tests_3_3_x.html) means a valid signature from the From domain | I found no statement about DMARC on the [two](https://postmarkapp.com/developer/webhooks/inbound-webhook) inbound pages I read. The spam headers can be absent |
| SendGrid | [`SPF` and `dkim`](https://www.twilio.com/docs/sendgrid/for-developers/parsing-email/setting-up-the-inbound-parse-webhook) | The samples show `pass` and `{@sendgrid.com : pass}` | I found no statement about DMARC on that page. You'd have to compare the domains yourself |
| Zendesk | [Comment `metadata`](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_comments/): `flags` and `trusted` | Flag 14: might not have been sent by the user. Flag 21: From and Reply-To don't match | No separate SPF, DKIM or DMARC values there. The [default profile](https://support.zendesk.com/hc/en-us/articles/4408821985818-Understanding-and-configuring-incoming-email-authentication-SPF-DKIM-DMARC-and-ARC), Minimal, doesn't list a DMARC failure as a reason to flag or suspend |

Two traps in there:

- **"Not failed" is different from "passed".** Amazon's own [sample notification](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-notifications-examples.html) has SPF `PASS`, DKIM `PASS` and DMARC `GRAY`. Code that only blocks `FAIL` lets it through.
- **A results header is just text.** Anyone can write one into their own email. The [standard](https://www.rfc-editor.org/rfc/rfc8601.html#section-5) says your mail server must delete incoming ones that claim to be its own. Ask your provider if it does.

## 25 emails, four ways to decide

I made up 25 raw emails on example domains, 11 really from the customer and 14 not. The results inside them are made up too. No mail was sent and no mail server was involved. This tests the decision, not anyone's product.

^ How many of the 25 made-up emails each rule accepted as the customer. Python 3.15.2.
| Rule | Really the customer (11) | Not the customer (14) |
|---|---|---|
| Customer's address anywhere in the From header | 8 | 12 |
| Plain match on the From address | 8 | 9 |
| Plain match, plus `dmarc=pass` in any results header | 4 | 7 |
| My stricter check | 4 | 3 |

Look at row three. Bolting on a DMARC check carelessly costs you the same real customers and still lets in 7. The stricter check wants exactly one readable From address, a pass from the server name you configured, for that same domain, and no `Auto-Submitted` header marking an automatic reply.

^ The 14 emails the customer didn't send. Made-up data.
| Email | Plain match | Stricter check |
|---|---|---|
| Customer's address in From, checks failed | **accepts** | stops |
| Same, with a Reply-To somewhere else | **accepts** | stops |
| Customer's address as the display name | not a customer | not a customer |
| Lookalike domain | not a customer | not a customer |
| Two From headers, customer first | **accepts** | stops |
| Two From headers, customer second | not a customer | stops |
| Two addresses in one From header | not a customer | stops |
| Customer's address inside a comment | not a customer | stops |
| Results header from another server name | **accepts** | stops |
| Results header using your server's name, below the real one | **accepts** | stops |
| Results header using your server's name, no real one | **accepts** | **accepts** |
| Out-of-office reply from the customer's mailbox | **accepts** | stops |
| Colleague on the same domain using their address | **accepts** | **accepts** |
| Someone else inside the customer's mailbox | **accepts** | **accepts** |

The first accept in the last column is a hole in my checker. If your server doesn't delete forged headers and doesn't add its own, a header can't save you. A verdict delivered as its own field, like Amazon's, avoids that, if you've checked the notification really came from them.

The other two can't be fixed by reading headers. [DMARC's own spec](https://www.rfc-editor.org/rfc/rfc9989.html#section-2.4) lists "authentication of entities other than domains" as out of scope. It proves the mail came from riverside.example. It can't tell Maya from Tom at the next desk, or from whoever has Maya's password.

A few of these need explaining:

- **Two From headers.** Python's email reader hands you the first one. Other code may take the last. If the check looked at one and the lookup used the other, you've verified the wrong person. Intigriti describes this one too. The DMARC spec says to [treat such mail as a possible threat](https://www.rfc-editor.org/rfc/rfc9989.html#section-11.5).
- **Your Python version matters.** On 3.9.6, 3.11.15, 3.13.13 and 3.15.2 I got the same counts. On 3.12.3 the plain match also accepted two addresses in one header, so 10 of 14, and row three went to 8. The docs say [`parseaddr` became strict](https://docs.python.org/3/library/email.utils.html) in 3.13. Later patch releases of older versions got it too, [3.12.6](https://docs.python.org/3.12/library/email.utils.html) for example. The 3.9.6 and 3.11.15 I ran both have it.
- **Out-of-office replies** are real mail from the real mailbox, so they can pass DMARC. Intigriti shows an attacker triggering one with an instruction in the subject line. Don't act on them. They should carry an [`Auto-Submitted`](https://www.rfc-editor.org/rfc/rfc3834.html#section-5) header, and my checker misses any that don't.

## The real customers it stops

^ The 11 emails that really came from the customer. Made-up data.
| Email | Plain match | Stricter check |
|---|---|---|
| Normal email | accepts | accepts |
| Address in capitals | accepts | accepts |
| Reply-To is their other address | accepts | accepts |
| Forwarded automatically, SPF broken, DKIM intact | accepts | accepts |
| Forwarded automatically, SPF broken, no DKIM | accepts | **stops** |
| Through a mailing list that edits the message | accepts | **stops** |
| Domain has no DMARC record | accepts | **stops** |
| DNS error during the check | accepts | **stops** |
| Through a list that puts its own address in From | not a customer | not a customer |
| Forwarded by hand by a colleague | not a customer | not a customer |
| Plus address, like maya+shop@ | not a customer | not a customer |

Forwarding is the classic. The forwarding server isn't on the customer's SPF list, so [SPF breaks](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-about). If a DKIM signature survives, DMARC still passes. If there wasn't one, a perfectly honest customer looks like a fake.

So a failed check should never mean "fraud" or silence. It means ask for one more thing. I also wouldn't strip the `+shop` part to force a match, because not every mail system treats it as the same mailbox. Let the customer add the address.

Don't copy my 4 of 11 as a rate. I picked awkward cases on purpose. Run the check in log-only mode on your own inbox for a week and count.

## What each action needs

This table is my judgement, not a standard. Shift rows for your business.

^ What to require before the agent acts.
| The email asks for | Sender match with DMARC pass | Second check | Person |
|---|---|---|---|
| Opening hours, policy, how-to | not even needed | no | no |
| "Where's my order?", status only | enough | no | no |
| Log a request or open a ticket | enough | no | no |
| Invoice, full address, order history | not enough | **yes** | no |
| Cancel an order, change the delivery address | not enough | **yes** | if it has shipped |
| Change the login email, phone or password | not enough | **yes** | **yes** |
| New bank details, refund to a new card | not enough | **yes** | **yes** |
| Delete the account or export all data | not enough | **yes** | **yes** |
| "I've lost access to everything" | not enough | they can't | **yes** |

**The second check has to live outside the mailbox.** Signing in to their account works, unless the password can be reset from that same mailbox. So does a code to the phone number on file. A code sent to the same email stops a faked sender, because the code lands with the real customer. It does nothing about a hijacked mailbox. NIST's rule for login systems is blunt: "[Email SHALL NOT be used for out-of-band authentication](https://pages.nist.gov/800-63-4/sp800-63b.html)".

Four rules that go with it:

1. **Reply only to the address on file.** Ignore Reply-To and drop everyone in CC. Intigriti shows a CC being used to get a copy of the answer.
2. **Keep the decision out of the prompt.** Run the check in code, then give the model only the tools that result allows. The email text shouldn't be able to argue with it.
3. **Say the same thing for every failure.** "Please sign in to continue" works for a stranger, a forwarder and a fake, and doesn't reveal who's a customer.
4. **Check every email in a thread.** One good message doesn't vouch for the next.

Finding the right record is a separate problem from proving who's asking. I covered [the lookup side for phone calls](/notes/ai-phone-agent-last-four-digits-identify-caller) and [how agents show the wrong customer's data](/notes/ai-agent-shows-wrong-customer-data) before. If you want no replies going out unseen, there's [a draft-only setup](/notes/ai-agent-draft-emails-but-not-send-permissions).

## Run it on your own mail

[email_sender_check.py](/notes/email_sender_check.py) has the checker and all 25 emails in one file. Python 3.9 or newer, nothing to install, no network calls. `--demo` prints every row above.

```text one made-up email: right server name, wrong server name, and a verdict field
$ python3 email_sender_check.py mail.eml --customers customers.txt --server mx.shop.example
{"answer": "matched", "why": "DMARC passed for the From domain", "address": "maya@riverside.example"}

$ python3 email_sender_check.py mail.eml --customers customers.txt --server mx.google.com
{"answer": "second_check", "why": "DMARC result: missing", "address": "maya@riverside.example"}

$ python3 email_sender_check.py mail.eml --customers customers.txt --dmarc-verdict GRAY
{"answer": "second_check", "why": "DMARC result: gray", "address": "maya@riverside.example"}
```

- `--server` is the first word of the `Authentication-Results` header your own mail server adds. Open a real email you received and copy it.
- `--dmarc-verdict` is for services like Amazon SES that give the result as a field.
- `unknown` means the address isn't on your list.
- Headers shaped like Microsoft's samples start with a result like `spf=pass`, so there's no server name to trust. The script refuses that as a `--server`, and with any real name it answers `second_check`.
- If your server writes several `Authentication-Results` headers, it only reads the top one with your server's name. A DMARC result further down counts as missing.
- If your service gives you SPF and DKIM only, don't feed those in as a DMARC pass.

I also threw broken input at it: 5 MB single-line headers, millions of brackets, a million header lines, and 20,000 random edits of the fakes it stops. No crashes, and every oversized header got `second_check`. It gives up after 256 KB of headers. The [test file](/notes/email_sender_check_test.py) has all of it.

## What I didn't check

- No live accounts. The first table is documentation, and services change.
- I didn't verify any SPF, DKIM or DMARC result. The checker trusts what your server says.
- It ignores ARC, a way for forwarders to pass on earlier results. Using it would rescue some forwarded mail.
- Addresses with non-English letters always get `second_check`.
- What the email says is a different risk. A verified customer can still paste in text that steers the model.

## Quick answers

### Does DMARC stop someone impersonating a customer to an AI agent?

It stops one kind: using the customer's exact domain without permission, if your agent requires a pass. It doesn't stop lookalike domains, a hijacked mailbox, or a colleague on the same domain. The first is caught by matching the full address. The other two need a second check outside email.

### Is an SPF pass enough to trust the sender?

No. SPF can pass for a domain that isn't the one in the From header. You need DMARC, or you need to compare the domain that passed with the From domain yourself.

### What if the customer's domain has no DMARC record?

Then there's nothing to pass, and the honest answer is "not proven". Let the agent answer general questions, and ask the person to sign in for anything about their account.

## Sources

- [Intigriti: hacking AI customer service agents, September 2026](https://www.intigriti.com/researchers/blog/hacking-tools/hacking-ai-customer-service-agents)
- [Amazon SES: contents of receiving notifications](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-notifications-contents.html)
- [Amazon SES: example notifications](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-notifications-examples.html)
- [Gmail API: message reference](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages)
- [Google Workspace: troubleshoot DKIM issues](https://knowledge.workspace.google.com/admin/security/troubleshoot-dkim-issues)
- [Mailgun: spam filter headers](https://documentation.mailgun.com/docs/mailgun/user-manual/receive-forward-store/spam-filter)
- [Mailgun: authentication results in inbound route URL posts, 8 May 2026](https://www.mailgun.com/releases/authentication-results-in-inbound-route-url-posts/)
- [Microsoft Graph: message resource](https://learn.microsoft.com/en-us/graph/api/resources/message?view=graph-rest-1.0)
- [Microsoft: anti-spam message headers](https://learn.microsoft.com/en-us/defender-office-365/message-headers-eop-mdo)
- [Microsoft: how email authentication works](https://learn.microsoft.com/en-us/defender-office-365/email-authentication-about)
- [Postmark: parse an email](https://postmarkapp.com/developer/user-guide/inbound/parse-an-email)
- [Postmark: inbound webhook](https://postmarkapp.com/developer/webhooks/inbound-webhook)
- [SpamAssassin 3.3 test names](https://spamassassin.apache.org/old/tests_3_3_x.html)
- [SendGrid: inbound parse webhook](https://www.twilio.com/docs/sendgrid/for-developers/parsing-email/setting-up-the-inbound-parse-webhook)
- [Zendesk: ticket comments API](https://developer.zendesk.com/api-reference/ticketing/tickets/ticket_comments/)
- [Zendesk: incoming email authentication, edited 16 October 2026](https://support.zendesk.com/hc/en-us/articles/4408821985818-Understanding-and-configuring-incoming-email-authentication-SPF-DKIM-DMARC-and-ARC)
- [RFC 8601: the Authentication-Results header](https://www.rfc-editor.org/rfc/rfc8601.html)
- [RFC 9989: DMARC](https://www.rfc-editor.org/rfc/rfc9989.html)
- [RFC 3834: automatic replies](https://www.rfc-editor.org/rfc/rfc3834.html)
- [NIST SP 800-63B-4: authentication](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [Python docs: email.utils](https://docs.python.org/3/library/email.utils.html)
- [Python 3.12 docs: email.utils](https://docs.python.org/3.12/library/email.utils.html)
