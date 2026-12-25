---
name: They replied CANCEL and got unsubscribed
kind: How-to
short: Why a customer who replies CANCEL to an appointment text stops getting your messages, which words do it on 15 services, and how they get back in.
metaTitle: Customer Replied CANCEL and Got Unsubscribed From Texts
metaDesc: CANCEL is an opt-out word on 13 of 15 SMS services I checked. The word list, 60 test replies, safer reminder wording and how customers opt back in.
h1: A customer replied CANCEL to an appointment text and now gets nothing from you
published: 2026-12-25
updated: 2026-12-25
order: 79
group: Engineering
services: ai-automation
related: bot-still-replies-after-human-takes-over-chat, ai-booking-agent-wrong-hour-timezone-clock-change, whatsapp-bot-wait-time-multiple-messages
---

They meant the appointment. Your SMS service heard "stop texting me". CANCEL is an opt-out word on 13 of the 15 services I checked, usually next to STOP, END, QUIT and UNSUBSCRIBE, so your texts to that person are now blocked. Leave the block alone. Cancel the visit, call or email them, and if they want texts again, they send START to the same number. Then take CANCEL out of your reminder.

## Is this what happened to you?

Open the conversation and look at their last message. If it's one word from the table below, that's your answer. The error on your next text confirms it:

- **Bird:** [`E12077`](https://bird.com/docs/guides/sms/opt-outs-and-keywords)
- **HighLevel:** "[Cannot send messages as DND is active for SMS](https://help.gohighlevel.com/support/solutions/articles/48001213941-lc-messaging-policy)"
- **Plivo:** [error 200](https://www.plivo.com/docs/messaging/concepts/dnd-service)
- **Telnyx:** [`40300`, "Blocked due to STOP message"](https://developers.telnyx.com/docs/messaging/messages/advanced-opt-in-out)
- **Twilio:** [error 21610](https://www.twilio.com/docs/api/errors/21610)

It's a common trap. A [feature request at DriveCentric](https://drivecentric.canny.io/feature-requests/p/do-not-opt-out-of-text-for-cancel-to-an-appointment-confirmation-reminder), which makes software for car dealers, got 122 votes for exactly this. Even Telnyx's own [appointment tutorial](https://developers.telnyx.com/docs/messaging/messages/appointment-reminder) has a sample that says "Reply CONFIRM to confirm or CANCEL to cancel", and CANCEL is on Telnyx's opt-out list.

## Which words do it

^ Default words and matching rules on each company's own pages, read on 25 December 2026. "Not documented" means I didn't find it on the pages I read. It doesn't mean there is no rule.
| Service | Opts out | Opts back in | Matching rule | What gets blocked |
|---|---|---|---|---|
| [Adobe Journey Optimizer](https://experienceleague.adobe.com/en/docs/journey-optimizer/using/channels/mobile/mobile-opt-out) | STOP, QUIT, CANCEL, END, UNSUBSCRIBE, **NO** | SUBSCRIBE, YES, UNSTOP, START, CONTINUE, RESUME, BEGIN | Not documented | The sender that got the reply |
| [Artera](https://artera.helpjuice.com/sms-basics/cancel-opt-out-workflow) (US) | STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, QUIT, PARAR | START, YES, UNSTOP, INICIAR | Whole message | The line that got the reply |
| [AWS End User Messaging](https://docs.aws.amazon.com/sms-voice/latest/userguide/keywords-required.html) | ARRET, CANCEL, END, OPT-OUT, OPTOUT, QUIT, REMOVE, STOP, TD, UNSUBSCRIBE | START, UNSTOP (named for toll-free, you add them) | [Unclear](https://docs.aws.amazon.com/sms-voice/latest/userguide/keywords.html): "begins with a keyword" in one place, "contains an opt-out keyword" in another | Your AWS account |
| [Bird](https://bird.com/docs/guides/sms/opt-outs-and-keywords) | STOP named. The full list depends on the country | START | Not documented | One sender, one customer |
| [Customer.io](https://docs.customer.io/messaging/channels/sms/opt-outs/keyword-opt-out.md) | STOP, CANCEL, UNSUBSCRIBE, OPTOUT, END, QUIT, REVOKE, STOPALL | START, UNSTOP | Not documented. It says it "normalizes" words, not how | The sender that got the reply |
| [Gladly](https://help.gladly.com/docs/opt-out-of-sms-messages) | STOP, CANCEL, UNSUBSCRIBE, END, QUIT, STOPALL, REVOKE, OPTOUT | START, YES, UNSTOP | Whole message, one word | The number that got the reply |
| [HighLevel](https://help.gohighlevel.com/support/solutions/articles/155000004684-configure-sms-compliance-settings) | STOP, STOPALL, CANCEL, UNSUBSCRIBE, END, QUIT | [START, YES, UNSTOP](https://help.gohighlevel.com/support/solutions/articles/48001213941-lc-messaging-policy) | Not documented | The contact |
| [Infobip](https://www.infobip.com/docs/sms/compliance) (toll-free) | STOP | START, UNSTOP | Not documented | The toll-free number |
| [Klaviyo](https://help.klaviyo.com/hc/en-us/articles/29928896469531) | STOP, QUIT, END, CANCEL, UNSUBSCRIBE, REVOKE, OPT OUT ([US list](https://help.klaviyo.com/hc/en-us/articles/35575786638107)) | START, UNSTOP | **Contains the word.** Whole message if you switch it | Not documented |
| [OneSignal](https://documentation.onesignal.com/docs/en/sms-consent-keyword-management) | STOP, UNSUBSCRIBE, CANCEL | START, UNSTOP, YES | Not documented | The sender that got the reply |
| [Plivo](https://www.plivo.com/docs/messaging/concepts/dnd-service) | STOP, END, QUIT, CANCEL, UNSUBSCRIBE, UNSUB, STOP ALL | START, YES, RESUME, UNSTOP, GO | Whole message, going by its examples | The number, or the whole 10DLC campaign |
| [RingCentral](https://developers.ringcentral.com/guide/messaging/sms/high-volume/opt-out) (High Volume SMS) | STOP, UNSUBSCRIBE, QUIT, CANCEL, END | START, SUBSCRIBE, RESUME, CONTINUE, UNSTOP | Not documented | That pair of numbers |
| [Telnyx](https://developers.telnyx.com/docs/messaging/messages/advanced-opt-in-out) | STOP, STOPALL, STOP ALL, UNSUBSCRIBE, CANCEL, END, QUIT, REVOKE, OPT OUT, OPTOUT, OPT-OUT | START, UNSTOP | [Whole message](https://support.telnyx.com/en/articles/1270091-sms-opt-out-keywords-and-stop-words) | Every number on the messaging profile |
| [Twilio](https://help.twilio.com/articles/223134027) | STOP, STOPALL, UNSUBSCRIBE, CANCEL, END, REVOKE, OPTOUT, QUIT | START, YES, UNSTOP | Whole message, one word | The number, plus the Messaging Service if you send through one |
| [Vonage](https://developer.vonage.com/en/opt-out-assist/guides/key-word-setup) (short codes) | STOP, END, QUIT, CANCEL, UNSUBSCRIBE, REVOKE, OPT OUT | START, JOIN | Not documented | [The number that got the reply](https://developer.vonage.com/en/opt-out-assist/technical-details) |

If your booking software isn't here, ask its support which SMS service it uses. US toll-free numbers can differ: [AWS](https://docs.aws.amazon.com/sms-voice/latest/userguide/keywords-required.html) and [Telnyx](https://support.telnyx.com/en/articles/6989758-toll-free-opt-out-words) say STOP is the only opt-out word there.

Same table with the exact quotes: [sms-opt-out-words-by-provider.csv](/notes/sms-opt-out-words-by-provider.csv).

## Which replies get caught

The matching rule decides whether "cancel my 3pm" is a cancelled visit or a lost customer. So I made up 60 replies to a reminder and ran them through the rules, using the seven opt-out words in the US rule: STOP, QUIT, END, REVOKE, OPT OUT, CANCEL and UNSUBSCRIBE. START, UNSTOP and YES count as opting back in. This is my own code, written from the docs. I didn't text any real service.

^ 20 of the 60 made-up replies. "Strict" ignores only upper and lower case and outer spaces. "Cleaned" also ignores punctuation and emoji.
| Reply | Whole message, strict | Whole message, cleaned | First word | Contains |
|---|---|---|---|---|
| CANCEL | opts out | opts out | opts out | opts out |
| Cancel. | - | opts out | opts out | opts out |
| cancel 😞 | - | opts out | opts out | opts out |
| Cancel my 3pm | - | - | opts out | opts out |
| Can I cancel my 3pm? | - | - | - | opts out |
| Don't cancel, I'm on my way | - | - | - | opts out |
| Canceled | - | - | - | - |
| End of the day works better | - | - | opts out | opts out |
| I'll stop by at 5 | - | - | - | opts out |
| Which room is the quit smoking class? | - | - | - | opts out |
| STOP 🛑 | - | opts out | opts out | opts out |
| Stop texting me | - | - | opts out | opts out |
| Can you please stop texting me | - | - | - | opts out |
| Don't text me again | - | - | - | - |
| SOTP | - | - | - | - |
| ARRET (French, on the AWS list) | - | - | - | - |
| PARAR (Spanish, on the Artera list) | - | - | - | - |
| No | - | - | - | - |
| YES | opts in | opts in | opts in | opts in |
| Yes, see you then | - | - | opts in | opts in |

^ All 60. 20 were written as real requests to stop texts, 40 as something else. These count my made-up set. They aren't rates for your customers.
| Rule | Not asking to stop, blocked anyway (of 40) | Asking to stop, caught (of 20) |
|---|---|---|
| Whole message, strict | 2 | 4 |
| Whole message, cleaned | 6 | 7 |
| First word | 11 | 9 |
| Contains | 18 | 11 |

- **A bare CANCEL is caught by every rule.** No setting here saves a reminder that asks for it.
- **Every rule missed real requests.** Even "contains" missed 9 of 20, like "Don't text me again" and "SOTP". Somebody has to read the replies. Some services add a check on meaning: Klaviyo's is [on by default](https://help.klaviyo.com/hc/en-us/articles/35737275447067) for US subscribers, Telnyx's is [optional](https://developers.telnyx.com/docs/messaging/messages/advanced-opt-in-out).
- **Punctuation is a gap in the docs.** I found nothing from the whole-message services on "Cancel." with a full stop. Text it from your own phone and see.
- **The list matters as much as the rule.** With every word in the table switched on, "ARRET" and "PARAR" are caught, and so is a plain "No", because it's on Adobe's list. "ARRÊT" with its accent still wasn't caught in my code.
- **If you write your own matcher, compare whole words.** A plain text search for "stop" also finds "unstop", and a search for "end" finds "weekend".

## Reminder wording that doesn't clash

Never ask for a word on the list. Use a letter, or a link:

```text two reminders with no clash
Oak Clinic, 555-0100: your visit is Tue 5 Jan, 3pm. Reply C to confirm or R if you can't make it. Reply STOP to end texts.

Oak Clinic, 555-0100: your visit is Tue 5 Jan, 3pm. Need another time? oakclinic.example/v/123 or call us. Reply STOP to end texts.
```

C and R aren't on any list above. DriveCentric fixed its reminder the same way, with C and R. Your system has to understand those letters, and a person should see anything it doesn't.

- **Don't write "Reply STOP to cancel".** Next to an appointment, that reads like "cancel my visit". "STOP to end texts" has one meaning.
- **Leave the word "cancel" out.** My guess is that people type back the words they see.
- **"Reply YES or NO" is risky.** NO opts out on one list. YES opts back in on seven, so an old customer answering an old text can switch texts on without knowing it.

I wouldn't just switch CANCEL off at the service. [Twilio](https://help.twilio.com/articles/360034798533) lets you, but the US rule still counts the word, so honouring it becomes your job.

## What to do with a caught reply

^ My suggestion for a small clinic, salon or service business.
| They wrote | Texts | Booking | Staff |
|---|---|---|---|
| CANCEL, alone, after a reminder | Off, and stay off | Cancel it if there's exactly one upcoming visit. More than one: a person asks | Call or email today to confirm |
| Cancel my 3pm | If the service didn't block it, still on | Cancel it, confirm by text | Nothing, unless it fails |
| STOP or UNSUBSCRIBE | Off, and stay off | Leave it alone | Note that reminders are off, call or email instead |
| Please stop texting me | Switch them off yourself, today | Leave it alone | Same |

The reply shouldn't get lost: [Twilio](https://help.twilio.com/articles/223134027), [Telnyx](https://developers.telnyx.com/docs/messaging/messages/appointment-reminder) and [Vonage](https://developer.vonage.com/en/opt-out-assist/technical-details) say they still pass it to your system. Make it create a task for a person, because your "visit cancelled" text will be blocked too. If a bot answers your texts, it needs [the same stop signal as when a person takes over](/notes/bot-still-replies-after-human-takes-over-chat).

Don't text them from your second number. The block may not cover it, but the person asked you to stop, and [Plivo](https://www.plivo.com/docs/messaging/concepts/dnd-service) and [Bird](https://bird.com/docs/guides/sms/opt-outs-and-keywords) both warn against it.

Check shared phones too. [Artera](https://artera.helpjuice.com/sms-basics/cancel-opt-out-workflow) opts out every patient linked to the number, so one parent's CANCEL can end reminders for the whole family.

## How they get back in

1. Ask once, when you call or email about the visit: "Your reply also switched off our reminders. Do you want them back?" If they say no, that's the end of it.
2. They text **START** from their own phone, to the same number they replied to. [Telnyx](https://support.telnyx.com/en/articles/1270091-sms-opt-out-keywords-and-stop-words) and [Twilio](https://help.twilio.com/articles/223134027) both say it has to be that number. Just the word: [Plivo](https://www.plivo.com/docs/messaging/concepts/dnd-service) ignores it with punctuation or other words.
3. Use START, not YES. On [US toll-free numbers at Twilio](https://www.twilio.com/docs/messaging/tutorials/advanced-opt-out), YES won't lift the block.
4. Send a normal reminder and check that it arrives. Your booking tool and the SMS service can each keep a list. [Customer.io](https://docs.customer.io/messaging/channels/sms/opt-outs/keyword-opt-out.md) says clearing its own doesn't clear the provider's.

Some services let staff lift a block. Only do that when the customer has clearly asked for texts again, and write down who asked and when. "They probably meant the appointment" isn't a request.

## The US rule, in short

This part is US only and it isn't legal advice. Other countries have their own rules, and I haven't covered them.

The FCC changed its opt-out rule in a [final rule published on 26 October 2026](https://www.federalregister.gov/documents/2026/10/26/2026-21821/enhancing-the-ability-of-consumers-to-control-the-robocalls), in force since 25 November 2026. It replaced the "one opt-out stops everything" part that had been delayed to 31 January 2027. I found no later change in the Federal Register up to today. For texts covered by the rule:

- **"Cancel" is on the official list**, with stop, quit, end, revoke, opt out and unsubscribe. I found no exception for appointment texts.
- **You can name replying as the only way to opt out**, if every text says so clearly. Showing one word is enough, but all seven have to work. In the table, Klaviyo (for the US), Telnyx and Vonage's short codes list all seven. Customer.io, Gladly and Twilio have OPTOUT without the space. The others leave out at least REVOKE on the page I read, so ask them.
- **If you haven't named a method, any reasonable one counts.** "Please don't text me anymore" has to be honoured, keyword or not. I'd honour it either way.
- **An opt-out from a plain reminder can cover just that kind of message.** One sent in reply to marketing covers all your marketing. Your SMS service may block more than the rule asks.
- **The deadline is a reasonable time, at most ten business days.**
- **The confirmation text may only confirm.** The [earlier version](https://www.ecfr.gov/on/2026-11-01/title-47/section-64.1200) let it ask which messages you meant to stop. That line is gone, and the FCC has [asked for comments](https://www.federalregister.gov/documents/2026/10/26/2026-21820/modernizing-the-ability-of-consumers-to-control-robocalls) on whether to allow it. So ask by phone or email.

Clinics that text without consent under the healthcare exemption have a [stricter set](https://www.ecfr.gov/current/title-47/section-64.1200): every text must offer STOP, and opt-outs count immediately.

## Check your own texts

[sms-reply-word-check.py](/notes/sms-reply-word-check.py) needs only Python and sends nothing. Put it in one folder with the [word table](/notes/sms-opt-out-words-by-provider.csv) and the [60 made-up replies](/notes/sms-made-up-test-replies.csv):

```bash check a reminder, then a file of replies
python3 sms-reply-word-check.py --reminder "Your visit is Tue 5 Jan, 3pm. Reply YES or NO. Reply STOP to cancel."
python3 sms-reply-word-check.py sms-made-up-test-replies.csv --provider Twilio
```

```text what the first one prints
CLASH  asks for NO: opt-out word on 1 of 15 lists (Adobe Journey Optimizer)
CLASH  "STOP to cancel" can be read as "cancel my visit". Write "STOP to end texts".
NOTE   asks for YES: opt-in word on 7 of 15 lists. If somebody has opted out, it can opt them back in
```

For your own replies, use a text file with one per line. The most useful ones to read are the requests to stop that no column caught.

## Quick answers

### Does CANCEL unsubscribe someone from texts?

On most services, yes, when it's the whole message. It's a documented opt-out word on 13 of the 15 services I checked. The other two, Bird and Infobip, don't print a full list on the pages I read.

### Can I undo it, since they only meant the appointment?

Not on a guess. Cancel the visit, then ask them by phone or email. If they want texts again, they send START to the same number.

### Does "cancel my appointment" also unsubscribe them?

It depends on the matching rule. Artera, Gladly, Plivo, Telnyx and Twilio document whole-message matching, so it shouldn't there. Klaviyo's default catches the word anywhere in the message.

## Sources

- [FCC final rule on revoking consent, Federal Register, 26 October 2026](https://www.federalregister.gov/documents/2026/10/26/2026-21821/enhancing-the-ability-of-consumers-to-control-the-robocalls)
- [FCC proposed rule, Federal Register, 26 October 2026](https://www.federalregister.gov/documents/2026/10/26/2026-21820/modernizing-the-ability-of-consumers-to-control-robocalls)
- [47 CFR 64.1200, current text](https://www.ecfr.gov/current/title-47/section-64.1200)
- [Adobe Journey Optimizer: opt-out management](https://experienceleague.adobe.com/en/docs/journey-optimizer/using/channels/mobile/mobile-opt-out)
- [Artera: cancel and opt-out workflow](https://artera.helpjuice.com/sms-basics/cancel-opt-out-workflow)
- [AWS End User Messaging: required opt-out keywords](https://docs.aws.amazon.com/sms-voice/latest/userguide/keywords-required.html)
- [AWS End User Messaging: keywords](https://docs.aws.amazon.com/sms-voice/latest/userguide/keywords.html)
- [Bird: opt-outs and keywords](https://bird.com/docs/guides/sms/opt-outs-and-keywords)
- [Customer.io: opt-outs](https://docs.customer.io/messaging/channels/sms/opt-outs/keyword-opt-out.md)
- [Gladly: opt-out of SMS messages](https://help.gladly.com/docs/opt-out-of-sms-messages)
- [HighLevel: SMS compliance settings](https://help.gohighlevel.com/support/solutions/articles/155000004684-configure-sms-compliance-settings)
- [HighLevel: messaging policy](https://help.gohighlevel.com/support/solutions/articles/48001213941-lc-messaging-policy)
- [Infobip: SMS compliance](https://www.infobip.com/docs/sms/compliance)
- [Klaviyo: compliance keywords](https://help.klaviyo.com/hc/en-us/articles/29928896469531)
- [Klaviyo: opt-out keywords for the US, updated 3 November 2026](https://help.klaviyo.com/hc/en-us/articles/35575786638107)
- [OneSignal: SMS consent keywords](https://documentation.onesignal.com/docs/en/sms-consent-keyword-management)
- [Plivo: DND service](https://www.plivo.com/docs/messaging/concepts/dnd-service)
- [RingCentral: opt-in and opt-out for High Volume SMS](https://developers.ringcentral.com/guide/messaging/sms/high-volume/opt-out)
- [Telnyx: advanced opt-in and opt-out](https://developers.telnyx.com/docs/messaging/messages/advanced-opt-in-out)
- [Telnyx: opt-out keywords and stop words](https://support.telnyx.com/en/articles/1270091-sms-opt-out-keywords-and-stop-words)
- [Twilio: support for opt-out keywords](https://help.twilio.com/articles/223134027)
- [Twilio: Advanced Opt-Out](https://www.twilio.com/docs/messaging/tutorials/advanced-opt-out)
- [Vonage: Opt-Out Assist keyword set-up](https://developer.vonage.com/en/opt-out-assist/guides/key-word-setup)
