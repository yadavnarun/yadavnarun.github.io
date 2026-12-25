---
name: Card payments with an AI voice agent
kind: How-to
short: Keep the card number away from the model, the transcript and the recording. The flow, the PCI rules and a leak checker.
metaTitle: AI Voice Agent Card Payments: Keep the LLM Out (PCI DSS)
metaDesc: How an AI voice agent can take card payments without the LLM, transcript or recording getting the card number. The flow, the PCI rules, what to test.
h1: How an AI voice agent takes card payments without the LLM getting the card number
published: 2026-12-23
updated: 2026-12-23
order: 12
group: Reference
services: pci-dss-soc2-compliance, voice-ai-agents, debt-collection-ai
related: ai-debt-collection-call-rules, voice-agent-rollback-calls-in-progress, ai-agent-test-cases, ai-agent-traces-customer-data-default-settings, mask-customer-data-before-llm-what-gets-through, ai-phone-agent-last-four-digits-identify-caller, how-long-to-keep-ai-agent-call-recordings-transcripts-logs
---

Give the card step to something that isn't the LLM. The agent agrees the amount, a fixed payment step takes over, the caller types the card on the keypad, and the agent only hears back "paid" and the last four digits. With the key tones masked, the number never reaches the model, the transcript, the logs or the recording.

## Why a rule in the prompt isn't enough

You can tell the model never to repeat a card number. By then the number has already been through:

- the speech-to-text service that heard it
- the request you sent to the LLM
- the transcript
- your traces, logs and error reports
- the call recording
- any analytics tool that reads the above

Every one of those now holds or carries card data, and your PCI assessor will ask about each of them. The fix is making sure the number never enters that part of the system.

## What the PCI rules say

^ From the PCI Security Standards Council. Checked 23 December 2026.
| Rule | Source |
|---|---|
| You can't keep the security code (CVV) in a call recording after the payment is authorised | [PCI SSC FAQ 1210](https://www.pcisecuritystandards.org/faqs/1210) |
| That's true even if you don't keep the card number next to it | [PCI SSC FAQ 1533](https://www.pcisecuritystandards.org/faqs/1533) |
| Key tones count. Anyone with the right equipment can turn raw tones back into digits | PCI SSC telephone guide, section 6.4 |
| Masking the tones properly can take the phone system, the agent and the CRM out of scope | PCI SSC telephone guide, section 6.4.1 |
| Pausing the recording only helps the recording. The agent and the phone system stay in scope | PCI SSC telephone guide, section 6.5.1 |
| Internet calls that carry card data are in scope where you control them | [PCI SSC FAQ 1153](https://www.pcisecuritystandards.org/faqs/1153) |
| PCI rules don't override local laws about keeping recordings | [PCI SSC FAQ 1210](https://www.pcisecuritystandards.org/faqs/1210) |

The telephone guide is from 2018 and talks about human agents. Swapping in an AI agent is my reading: if pausing the recording still leaves a person who hears the digits in scope, I'd assume the same for a speech-to-text service and an LLM that hear them.

## Three ways to take the card

^ In all three, the LLM only gets the result.
| Way | How it works | Watch out for |
|---|---|---|
| Keypad | A payment step at your phone provider collects the digits. Twilio's [Pay step](https://www.twilio.com/docs/voice/twiml/pay), for example, takes keypad input only, keeps the digits out of its logs and returns the last four | Raw key tones ending up in your own recording |
| Payment link | You text a link and the caller pays on their phone | Some callers can't or won't open a link in the middle of a call |
| Spoken digits | A separate speech-to-text inside your PCI zone hears the number. The main one doesn't | The most work by far. You own that zone and everything in it |

I'd start with the keypad. Go for spoken digits only if your callers really can't use one.

## The flow, step by step

1. The agent confirms the amount and says what's about to happen.
2. A fixed state or a small classifier decides that the payment step starts now. The LLM doesn't get to make that call alone.
3. Audio stops going to the main speech-to-text and the LLM. The recording pauses or gets masked audio.
4. The payment step collects the card number, expiry and security code, and sends them to your payment processor.
5. It returns three things: paid or failed, the last four digits, and a reference.
6. The agent comes back with only that, confirms the payment and carries on with the call.

## What spots the payment step?

Something has to decide "now we're taking a card". I use a small classifier for that and keep every generative model out of the card path. There's a [case study](/work/rifa-voice-ai) if you want the background.

Why a classifier? It can only answer with a label from a fixed list. It has no way to read a card number back to someone, whatever the caller says to it.

## Break it before your callers do

- The caller blurts out the whole number before you ask for it.
- The caller reads the security code out loud after the payment step has ended.
- The card gets declined. Does the retry go through the same safe step?
- The caller keeps talking while typing.
- The call drops halfway through the digits.
- The first split second of each key tone slips past the masking. The PCI guide calls this DTMF bleed.

After each one, search the transcripts, logs and traces for the test card. I wrote [find-card-numbers.py](/notes/find-card-numbers.py) for that. It's plain Python with nothing to install, it catches numbers people spell out ("four two four two", "double five"), and it prints only the last four digits. Expect some false alarms from long IDs. And a clean result doesn't prove you're clean.

## Before you go live

I'm an engineer, not a PCI assessor (they're called QSAs). Get yours to confirm the scope before you take a real card. If you want the engineering side done, that's [what I do](/services/pci-dss-soc2-compliance).

## Quick answers

### Can an AI voice agent take card payments and stay PCI compliant?

Yes, if card data never reaches the AI part. Use a separate payment step for the digits, mask the key tones, and give the agent only the result. Your assessor still has to confirm the scope.

### Is it enough to redact card numbers from the transcript afterwards?

No. By then the number has already been through speech-to-text and probably the LLM. Keep redaction as a safety net behind a separate payment step.

### Can I just pause the call recording?

That helps the recording and nothing else. PCI's telephone guide says pausing doesn't take the agent or the phone system out of scope.

## Sources

- [PCI SSC FAQ 1210: call recordings and security codes (June 2025)](https://www.pcisecuritystandards.org/faqs/1210)
- [PCI SSC FAQ 1533: sensitive data without the card number](https://www.pcisecuritystandards.org/faqs/1533)
- [PCI SSC FAQ 1153: card data over internet calls](https://www.pcisecuritystandards.org/faqs/1153)
- [PCI SSC: Protecting Telephone-Based Payment Card Data (November 2018)](https://listings.pcisecuritystandards.org/documents/Protecting_Telephone_Based_Payment_Card_Data_v3-0_nov_2018.pdf)
- [Twilio docs: Pay](https://www.twilio.com/docs/voice/twiml/pay)
