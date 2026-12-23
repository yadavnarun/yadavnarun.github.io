# AI voice agents for debt collection

URL: https://narun.in/industries/debt-collection-ai

AI debt collection agents call and message customers, verify identity, explain the balance, negotiate a payment plan within your rules, and take payment securely, at a scale and consistency a human team can't match. As founding engineer at Rifa I built such a system, which handles 100K+ calls and chats a month and recovers $500K+ a month.

## Sound familiar?

- Your agents spend most of their time on calls that don't connect or don't pay.
- Scripts and disclosures aren't followed consistently.
- Taking card payments over the phone puts your call recordings in PCI scope.

## What you get

- Outbound and inbound voice agents for collections
- Chat and SMS follow-ups
- Payment plans negotiated within your rules
- PCI DSS-safe payment capture
- Call quality monitoring and compliance auditing

## Done before, in production

- $500K+ a month recovered through the voice and chat system at Rifa
- 100K+ AI calls and chats a month; in-house ASR transcribes 25K calls a day, human and AI
- PCI DSS card capture with no generative model in the card data path

## Who you'll work with

Narun Yadav, AI consultant and engineer: founding engineer at Rifa (voice agents handling 100K+ calls a month) and Floworks (YC W23, function calling engine published on arXiv). He scopes, builds and hands over the work himself. More: https://narun.in/about

## How it works

1. 30-min call
2. Written scope with a fixed price per milestone
3. Working software every week, on your infrastructure
4. Handover: you own the code, accounts and docs

## FAQ

### Is it legal to use AI agents for debt collection?

In the US and India, none of the collections rules I've checked ban it. The usual rules still apply: consent, call hours, call limits, disclosures and recording. I put those in code, so the model never decides whether a call is allowed. My note on AI debt collection rules lists them with official sources. Check with a lawyer for your case.

### What changes for collections calls in India in 2027?

From 1 January 2027, RBI's directions for commercial banks and NBFCs allow recovery calls only between 8am and 7pm unless the borrower expressly asked for another time. Calls have to be recorded, and the records kept for six months.

### Can the AI agent take the payment on the call?

Yes. A separate payment step collects the card on the keypad and the agent only hears back that it was paid and the last four digits. The card number never reaches the LLM.

---
Narun Yadav · mail@narun.in · Book a free 30-min call: https://l.narun.in/meet · https://narun.in
_Last updated 2026-12-23._
