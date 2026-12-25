---
name: How long to keep AI call records
kind: Rules
short: One table of keep-at-least and keep-no-longer rules for AI agent calls, transcripts and logs, quoted from the official texts. Plus a script that lists what is overdue.
metaTitle: How Long to Keep AI Call Recordings, Transcripts and Logs
metaDesc: Retention rules for AI agent calls, transcripts and logs, quoted from US, EU, French and Indian texts, with start dates, conflicts and a checking script.
h1: How long do you have to keep AI agent call recordings, transcripts and logs?
published: 2026-12-25
updated: 2026-12-25
order: 67
group: Engineering
services: architecture-review, voice-ai-agents
related: delete-customer-data-from-ai-agent-what-stays, zero-data-retention-features-that-still-store-data, ai-voice-agent-card-payments
---

It depends on what the call was for. US telemarketing records: at least 5 years. US debt collection recordings: at least 3 years after the call. Logs of high-risk AI in the EU: at least six months, starting December 2027. For an ordinary support call, none of the texts I read sets a minimum, and GDPR says to delete it once you no longer need it. Card security codes have to go once the payment is authorised.

## The table

I opened every text below on 25 December 2026. This is an engineer's reading and not legal advice.

^ Sorted by record type. "At least" means don't delete earlier. "At most" means don't keep longer.
| Record | Who it applies to | How long | Clock starts | The words | In force |
|---|---|---|---|---|---|
| Any personal data, so recordings, transcripts and logs too | Anyone under GDPR | At most as long as you need it. No number | Not spelled out | "[for no longer than is necessary for the purposes for which the personal data are processed](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng)", Article 5(1)(e) | 25 May 2018 |
| Card security code spoken on a call | Anyone who has to follow PCI DSS | Zero after the payment is authorised | Authorisation | "[Storage of card validation codes or values … in any form of digital audio recording … after authorization is therefore a violation](https://www.pcisecuritystandards.org/faqs/1210/)" | FAQ dated June 2025 |
| Collections calls, India | Commercial banks, for calls to and from the borrower, recovery agents included | At least 6 months, longer if it's in court | The call | "[preserved for a period of six months from the date the call was made](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0)" | 1 January 2027 |
| Collections call recordings, US | Debt collectors under Regulation F | At least 3 years, if you record | The call | "[must retain the recording of each such telephone call for three years after the date of the call](https://www.ecfr.gov/current/title-12/section-1006.100)" | 30 November 2021 |
| Other collections records, US, call logs included | Same | At least 3 years | The last collection activity on the debt | "[until three years after the debt collector's last collection activity on the debt](https://www.ecfr.gov/current/title-12/section-1006.100)" | 30 November 2021 |
| Health privacy paperwork, US | HIPAA covered entities. The security rule covers their business associates too | At least 6 years | Created, or last in effect if later | "[for 6 years from the date of its creation or the date when it last was in effect](https://www.ecfr.gov/current/title-45/section-164.316)" | Last amended January 2013 |
| Logs of a high-risk AI system | The provider (Article 19) and the company using it (Article 26(6)) | At least 6 months | Not spelled out | "[of at least six months, unless provided otherwise in applicable Union or national law](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng)" | 2 December 2027 or 2 August 2028, see below |
| Staff calls recorded for training or quality, France | Employers | At most 6 months. A recommendation | The recording | "[6 mois maximum à compter de l'enregistrement](https://www.cnil.fr/sites/default/files/2026-04/referentiel_durees_de_conservation_gestion_des_ressources_humaines.pdf)" (six months at most from the recording) | Updated 29 January 2026 |
| Telemarketing records, US | Sellers and telemarketers, once a campaign has more than one interstate call | At least 5 years | The record is made. For scripts, when you stop using them | "[for a period of 5 years from the date the record is produced unless specified otherwise](https://www.ecfr.gov/current/title-16/section-310.5)" | 16 May 2024. Call details 15 October 2024 |

EUR-Lex blocks scripts, so I read the same EU files from the EU Publications Office, including the AI Act text as amended on 27 July 2026. The US rules are the eCFR text as of 22 December 2026.

**Not covered:** the UK (the official pages wouldn't open for me, so I left it out), Canada, Australia, US state law, and every other country not named above. In the EU I read the EU texts and the French regulator, and no other national law. Banking, insurance and securities have their own recording rules, and I didn't go through those either. The FCC has its own US calling rules on top. One example: a do-not-call request has to be [honoured for 5 years](https://www.ecfr.gov/current/title-47/section-64.1200).

## Four things people get wrong

**The US telemarketing number changed.** It was [24 months](https://www.federalregister.gov/documents/2024/04/16/2024-07180/telemarketing-sales-rule) until May 2024. It's 5 years now. I found a call recording guide updated in October 2026 that still says 24 months, so check the year on whatever your policy was copied from.

**The EU AI Act dates moved.** [Regulation 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng) pushed the log rule from August 2026 to 2 December 2027 for the uses listed in Annex III, and to 2 August 2028 for AI inside regulated products. It's the only amendment the EU's own database lists today. A system already in use before its date is only caught [if its design changes significantly after it](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), with a separate 2030 deadline for public authorities.

**The French regulator has more than one number up.** Its [old page on recorded calls](https://www.cnil.fr/fr/lecoute-et-lenregistrement-des-appels-sur-le-lieu-de-travail) says six months and is marked obsolete. A [short answer](https://www.cnil.fr/fr/cnil-direct/question/269) says one year at most. The table it published in April 2026 says six months. I'd go with that one. It was written about human staff, so using it for an AI agent is my stretch.

**HIPAA has no number for the call itself.** The six years are for policies and required paperwork. The US health department says the Privacy Rule "[does not include medical record retention requirements](https://www.federalregister.gov/documents/2013/01/25/2013-01073/modifications-to-the-hipaa-privacy-security-enforcement-and-breach-notification-rules-under-the)" and points to state law.

## Recording, transcript and log can have different dates

**US sales calls.** The rule lists what to keep: who called, both numbers, date, time, duration, the script, how the call ended, consent, do-not-call requests. The audio of every call isn't on that list. It comes in through consent. The FTC says that if you [ask for consent by voice](https://www.federalregister.gov/documents/2024/04/16/2024-07180/telemarketing-sales-rule), the record has to include a recording of both the question and the answer. If someone agrees by voice to be charged, and it isn't an ordinary credit or debit card payment, a spoken yes on its own only counts if it's [audio-recorded](https://www.ecfr.gov/current/title-16/section-310.3). A free trial that turns paid, on a card you already had, needs [a recording of the entire transaction](https://www.ecfr.gov/current/title-16/section-310.4).

For an AI caller, I'd treat each version of the prompt as a "telemarketing script" and keep it for 5 years after its last call. The rule doesn't mention prompts. That's my reading.

**US collections.** You don't have to record. If you do, the audio runs from the call. Everything else that shows you followed the rules [runs from the last activity on the debt](https://www.ecfr.gov/current/title-12/chapter-X/part-1006/appendix-Supplement%20I%20to%20Part%201006), and that can be years later. The official comments name call logs. I'd put transcripts there too, so a transcript may have to outlive its own audio.

## Where "keep" meets "delete"

^ My way out of each one. The quoted rules are in the table above.
| Keep | Delete | What I'd do |
|---|---|---|
| EU high-risk logs, 6 months | A 90-day clean-up job you set up yourself | Move those logs out of that job before the rule starts. The Act does let data protection law override the six months, so strip the logs down to what you need |
| US collections audio, 3 years | Card code, zero | Pause the recording while the card is read, or [keep the card away from the agent](/notes/ai-voice-agent-card-payments). Otherwise you hold a file you can't keep and can't delete. The [PCI FAQ](https://www.pcisecuritystandards.org/faqs/1210/) has a fallback for that, with extra controls and yearly checks |
| US sales records, 5 years | GDPR, if you call people in the EU | Don't assume the US rule wins. GDPR's [exception for legal duties](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng) in Article 17(3)(b) talks about "Union or Member State law". Ask a lawyer about this one |
| Proof that a contract was agreed by phone, France | Quality recordings, 6 months | Two purposes, two stores. The CNIL [suggests separating them](https://www.cnil.fr/fr/lenregistrement-des-conversations-telephoniques-afin-detablir-la-preuve-de-la-formation-dun-contrat), and says the default time limit for contract claims is five years. Its April 2026 table gives 5 years too, using a sale as the example |

A "keep at least" rule covers the records it names. It doesn't let you keep everything else from the same call for just as long.

## Which one are you?

```diagram Start with what the call is for, then add the last box to all three
What is the call for?
|
+-- Support
|     Does the bot also sell or upsell to people in the US?
|       yes -> treat those calls as sales, below
|       no  -> no minimum in these texts. Pick a short period
|              and write down why
|
+-- Outbound sales
|     US consumers  -> call details, consent, scripts: 5 years
|     US businesses -> mostly exempt from that rule
|     Audio         -> 5 years if it's your proof of consent,
|                      otherwise only while you need it
|
+-- Debt collection
      US, for someone else -> audio: 3 years from the call
                              the rest: 3 years from last activity
      India, bank loans    -> 6 months, longer if in court

All three: card codes never stay in the audio.
           In the EU, check if the AI is on the high-risk list.
           Legal hold? Stop deleting.
```

- **Support bot.** Calls a customer starts on their own are [exempt from the US telemarketing rule](https://www.ecfr.gov/current/title-16/section-310.6), except for "any instances of upselling included in such telephone calls". So one helpful "want to upgrade?" can turn a support call into a 5-year record.
- **Outbound sales.** Calls to businesses are [mostly exempt](https://www.ecfr.gov/current/title-16/section-310.6), with office and cleaning supplies as the odd exception. Keep the field that says which kind of call it was. You'll need it to prove the exemption.
- **Debt collector.** A lender collecting its own debts in its own name is [generally outside Regulation F](https://www.ecfr.gov/current/title-12/section-1006.2). The rest of the calling rules are in [my collections note](/notes/ai-debt-collection-call-rules).

A plain support bot isn't on the EU's high-risk list as I read it. An agent that scores someone's credit, ranks job applicants, sorts emergency calls or does emotion recognition is, unless a narrow exception applies.

## A script that lists what's overdue

Download the [script](/notes/recording-retention-check.py), the [example rules](/notes/recording-retention-rules-example.csv) and [12 made-up calls](/notes/recording-retention-made-up-calls.csv). It only needs Python. Put your own periods in the rules file, then point it at a CSV or at a folder with one subfolder per type. It only prints. There's no delete in it.

```sh run it
python3 recording-retention-check.py recording-retention-rules-example.csv recording-retention-made-up-calls.csv --today 2026-12-25
```

```text what it prints for the made-up calls
Checked for 2026-12-25. Report only, nothing was deleted.

PAST: Past its date, should be gone (2)
  call-007  [support_call]  delete by 2026-12-24 (our own policy)
  call-011  [card_code_in_audio]  delete by 2026-12-25 (PCI DSS 3.3.1)

CONFLICT: Rules disagree, a person has to decide (1)
  call-006  [eu_high_risk_agent_log]  keep until 2027-02-01 (EU AI Act Article 26(6)), delete by 2026-10-30 (our own clean-up job)

UNKNOWN: Can't tell (3)
  call-004  [us_collections_call_log]  last_collection_activity is missing or not year-month-day
  call-010  [support_call]  date is missing or not year-month-day
  call-012  [voicemail]  no rule for type 'voicemail'

HOLD: On legal hold, keep (1)
  call-009  [support_call]  the hold column says yes

TOO YOUNG: Too young to delete (3)
  call-002  [us_collections_recording]  keep until 2026-12-25 (12 CFR 1006.100(b))
  call-003  [us_collections_call_log]  keep until 2027-06-10 (12 CFR 1006.100(a))
  call-005  [us_sales_call_details]  keep until 2029-11-02 (16 CFR 310.5(a))

OK: May be deleted, or kept a while longer (2)
  call-001  [us_collections_recording]  minimum is over, no delete date set
  call-008  [support_call]  delete by 2026-12-25 (our own policy)

No delete date in your rules for: us_collections_recording, us_collections_call_log, us_sales_call_details
```

- `call-006` is the clean-up job from the table above. Two rules disagree, so a person has to decide. The six-month rule hasn't started yet. The example pretends it has.
- `call-003` is from 2022 and still can't go, because someone last worked that debt in 2024.
- `call-010` has the date `03/04/2026`. That's two different days depending on where you live, so the script refuses to guess.
- The last line lists every type that has a minimum and no delete date. If those calls fall under GDPR, that's a gap you have to fill.

I tried to break it with 38 checks: leap days, the first and last day of each period, broken files, linked folders, odd file names, a file over its two-million-line limit. A test folder was byte for byte the same after a run. The dates are only as good as your CSV, and it can't see copies in backups, traces or your vendor's systems.

For those copies, see [what stays behind after a delete](/notes/delete-customer-data-from-ai-agent-what-stays) and [which features still store data under zero retention](/notes/zero-data-retention-features-that-still-store-data).

## Quick answers

### How long should I keep AI chatbot transcripts?

None of the texts I read sets a number for ordinary support chats. Under GDPR you pick a period you can justify, write it down, and delete on time. If the chat is a US debt collection record, it's likely at least 3 years after the last collection activity.

### Does the EU AI Act make me keep chatbot logs for six months?

Only if the system counts as high-risk, and only from 2 December 2027 for the uses in Annex III or 2 August 2028 for AI inside regulated products. An ordinary support bot normally isn't high-risk.

### Do I have to record AI sales calls in the US?

The federal telemarketing rule doesn't ask for audio of every call. It wants call details, consent and scripts for 5 years. If you ask for consent by voice, though, you need a recording of the question and the answer. A free trial that turns into a paid plan on a card you already had needs the whole call. State law can add more.

## Sources

- [16 CFR 310.5: telemarketing records](https://www.ecfr.gov/current/title-16/section-310.5)
- [16 CFR 310.6: telemarketing exemptions](https://www.ecfr.gov/current/title-16/section-310.6)
- [16 CFR 310.3: recorded payment authorization](https://www.ecfr.gov/current/title-16/section-310.3)
- [16 CFR 310.4: recording a free trial sale](https://www.ecfr.gov/current/title-16/section-310.4)
- [FTC final rule, 16 April 2024: two years becomes five](https://www.federalregister.gov/documents/2024/04/16/2024-07180/telemarketing-sales-rule)
- [47 CFR 64.1200: FCC calling rules](https://www.ecfr.gov/current/title-47/section-64.1200)
- [12 CFR 1006.100: debt collection records](https://www.ecfr.gov/current/title-12/section-1006.100)
- [12 CFR 1006.2: who is a debt collector](https://www.ecfr.gov/current/title-12/section-1006.2)
- [Regulation F, Supplement I: the official comments](https://www.ecfr.gov/current/title-12/chapter-X/part-1006/appendix-Supplement%20I%20to%20Part%201006)
- [45 CFR 164.316: HIPAA security paperwork](https://www.ecfr.gov/current/title-45/section-164.316)
- [45 CFR 164.530: HIPAA privacy paperwork](https://www.ecfr.gov/current/title-45/section-164.530)
- [HHS final rule, 25 January 2013: no medical record retention period](https://www.federalregister.gov/documents/2013/01/25/2013-01073/modifications-to-the-hipaa-privacy-security-enforcement-and-breach-notification-rules-under-the)
- [GDPR, Regulation 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng)
- [EU AI Act, Regulation 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng)
- [Regulation 2026/1744: the new AI Act dates](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)
- [CNIL: HR retention periods, April 2026 (French, PDF)](https://www.cnil.fr/sites/default/files/2026-04/referentiel_durees_de_conservation_gestion_des_ressources_humaines.pdf)
- [CNIL: recorded calls at work, marked obsolete (French)](https://www.cnil.fr/fr/lecoute-et-lenregistrement-des-appels-sur-le-lieu-de-travail)
- [CNIL: short answer on recorded calls (French)](https://www.cnil.fr/fr/cnil-direct/question/269)
- [CNIL: recording calls to prove a contract (French)](https://www.cnil.fr/fr/lenregistrement-des-conversations-telephoniques-afin-detablir-la-preuve-de-la-formation-dun-contrat)
- [PCI SSC FAQ 1210: card data in audio recordings](https://www.pcisecuritystandards.org/faqs/1210/)
- [RBI: Commercial Banks, Responsible Business Conduct, Fourth Amendment Directions, 2026](https://www.rbi.org.in/scripts/NotificationUser.aspx?Id=13665&Mode=0)
