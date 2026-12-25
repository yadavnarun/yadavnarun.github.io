---
name: The agent that saved over a colleague
kind: Experiment
short: An agent reads a record, thinks, and writes over what a colleague saved in between. Twelve tools' documented checks, the maths for how often, and five ways to write compared.
metaTitle: Can an AI Agent Overwrite a Colleague's CRM Change?
metaDesc: Yes, if a colleague saves between the agent's read and its write. What 12 tools document to stop it, how often it happens, and a tested safe write.
h1: Can our AI agent overwrite a change a colleague made a minute ago?
published: 2026-12-26
updated: 2026-12-26
order: 97
group: Engineering
services: ai-automation, llm-application-development
related: undo-ai-agent-changes-crm-records-restore-window, ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments, nobody-approves-ai-agent-action-timeout-default
---

Yes. The agent reads the record, thinks for a while, then writes from its old copy. If a colleague saved in between, their change can vanish with no error. Of 12 tools I read up on, eight document a way to refuse such a write, at least for some records, and most of them only do it if you ask. Sending only the changed fields helps, but it still leaves wrong records behind.

## Thirty seconds is enough

```diagram One record, one agent, one colleague
 10:00:00  agent reads        phone 555-0100, status new
 10:00:05  agent thinks       ...
 10:00:20  colleague saves    phone 555-0199
 10:00:30  agent writes all   phone 555-0100, status contacted
                              the new phone number is gone
```

Both saves worked, so both sides see a success. Programmers call this a lost update, or last write wins.

A minute ago is fine if the agent read the record after your colleague saved. What counts is the gap between the agent's read and its write.

## What your tool can do about it

The usual protection is a version check. The agent sends back the version it read, and the tool refuses if the record has moved on.

^ Official pages, read on 26 December 2026 and not tested. "I found no statement" means the linked pages don't say. It doesn't prove the check is missing. Alphabetical.
| Tool | Can it refuse a stale write? | What you send | What comes back | What an update touches |
|---|---|---|---|---|
| Airtable | [I found no statement](https://airtable.com/developers/web/api/update-record) | | | PATCH: only the fields sent. PUT clears the rest |
| Google Calendar | [Yes, if you ask](https://developers.google.com/workspace/calendar/api/guides/version-resources) | `If-Match` header with the event's `etag` | 412 | [patch](https://developers.google.com/workspace/calendar/api/v3/reference/events/patch): only the fields sent, lists are replaced. [update](https://developers.google.com/workspace/calendar/api/v3/reference/events/update): the whole event |
| Google Contacts | [Yes, always](https://developers.google.com/people/api/rest/v1/people/updateContact) | `metadata.sources.etag` in the person | 400, `failedPrecondition` | Only the fields named in `updatePersonFields` |
| HubSpot, contacts | [I found no statement](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide) | | | ["Provided property values will be overwritten"](https://developers.hubspot.com/docs/api-reference/2026-03/crm/objects/contacts/update-contact) |
| Microsoft Dataverse (Dynamics 365) | [Yes, if you ask](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/perform-conditional-operations-using-web-api), on [tables that have it switched on](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/optimistic-concurrency) | `If-Match` header with `@odata.etag` | 412 | [Every property you send](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/update-delete-table-rows), even if the value is the same |
| Notion | [I found no statement](https://developers.notion.com/reference/patch-page). There's a general [409](https://developers.notion.com/reference/status-codes) for "a data collision" | | | [Only the properties sent](https://developers.notion.com/reference/page-property-values). Lists are replaced |
| Pipedrive | [I found no statement](https://developers.pipedrive.com/docs/api/v2/openapi.yaml) | | | PATCH for deals in v2: only the fields sent |
| Salesforce | [Yes, if you ask](https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/api_rest.pdf) | `If-Unmodified-Since` header with a time. `If-Match` works on Account records only | 412 | The field values you send |
| Shopify | Only for [metafields](https://shopify.dev/docs/api/admin-graphql/latest/mutations/metafieldsSet) and [stock levels](https://shopify.dev/docs/api/admin-graphql/latest/mutations/inventorySetQuantities). For [customers](https://shopify.dev/docs/api/admin-graphql/latest/mutations/customerUpdate) and [products](https://shopify.dev/docs/api/admin-graphql/latest/mutations/productUpdate) I found no statement | `compareDigest`, `changeFromQuantity` | `STALE_OBJECT`, `CHANGE_FROM_QUANTITY_STALE` | [Tags you send](https://shopify.dev/docs/api/admin-graphql/latest/input-objects/CustomerInput) replace all tags. `tagsAdd` adds |
| Wix, contacts | [Yes, always](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts/contact-v4/update-contact) | `revision` | 409, `CONTACT_ALREADY_CHANGED` in v4. The [v5 page](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts-v5/update-contact) lists no code for it | The v4 example "updates only the given fields". For v5 I found no statement |
| Zendesk, tickets | [Yes, if you ask](https://developer.zendesk.com/documentation/ticketing/managing-tickets/creating-and-updating-tickets/) | `safe_update: true` and `updated_stamp` | 409, `UpdateConflict` | The [values you list](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/). `tags` replaces all tags |
| Zoho CRM | [Yes, if you ask](https://www.zoho.com/crm/developer/docs/api/v8/update-records.html) | `If-Unmodified-Since` header with a time | 412, `ALREADY_MODIFIED` | I found no statement about fields you leave out |

[The table as CSV](/notes/crm_stale_write_table.csv), with page dates and limits.

Two details that could bite you:

- **Timestamps have whole seconds** in the Salesforce, Zendesk and Zoho examples. Two saves in the same second can then look like one. That's my inference, and [the HTTP standard](https://www.rfc-editor.org/rfc/rfc9110.html) names the one-second resolution as a weakness too. It matters if a save triggers your agent, because then it reads right after somebody typed.
- **The check guards the agent's write only.** Dataverse says there's "currently no setting for it in a form of the web application". So a colleague with an old form open could still save over the agent. That's my inference too.

## How often it happens

You need three numbers: people's edits per record per working day, seconds between read and write, and agent writes per month. If edits land at random, the chance per write is:

```text
1 - e^(-edits per day × gap in seconds / seconds in the working day)
```

^ Share of writes where a person saved in the gap, and how many that is in 2,000 writes a month. 8-hour day, edits at random times.
| Read to write | 0.5 edits a day | 2 edits a day | 10 edits a day |
|---|---|---|---|
| 2 seconds | 0.003%, 0.1 | 0.014%, 0.3 | 0.069%, 1.4 |
| 30 seconds | 0.052%, 1.0 | **0.208%, 4.2** | 1.036%, 20.7 |
| 2 minutes | 0.208%, 4.2 | 0.830%, 16.6 | 4.081%, 81.6 |
| 10 minutes | 1.036%, 20.7 | 4.081%, 81.6 | 18.806%, 376.1 |
| 1 hour | 6.059%, 121.2 | **22.120%, 442.4** | 71.350%, 1,427.0 |

Look at the last row. If the agent reads, then [waits an hour for somebody's approval](/notes/nobody-approves-ai-agent-action-timeout-default), then writes, one write in five or so lands on a changed record. So read again after the approval.

Count edits on the records your agent touches. An average over the whole CRM is full of contacts nobody opens.

### Edits don't come at random

A customer calls. Your colleague has the record open and saves three times in ten minutes. If the agent works on that customer in the same ten minutes, with a 30-second gap, the chance is 13.9%, about 67 times the quiet rate. If just 5% of your 2,000 writes fall into moments like that, you get 17.9 collisions a month, up from 4.2.

I'd look at call summary agents first. They write right after the call, which is when people type their own notes.

These inputs are made up. Put yours in:

```text python3 crm_stale_write.py rate --busy-share 0.05 --busy-edits 3 --busy-minutes 10
Quiet record: 0.208% of writes have a person's edit in the gap
Colleague on the record: 13.9%
Together: 0.894%
Per month: 17.9 of 2,000 writes
Chance of at least one in a month: 100.0%
```

That last line is rounded. And a collision only hurts if the edit matters to what the agent writes. If a quarter of the edits do, enter a quarter of the edits.

## Five ways to write, same collisions

I wrote a small fake CRM and ran each case 10,000 times. A person saves once in every run, at a random moment between the agent's read and its write. Thinking takes 30 seconds, the final step 0.3. All records are made up.

^ Out of 10,000 runs. Lost: the person's edit is gone. Wrong mix: the edit is there, but the record no longer makes sense. The rest ended fine or, where noted, went to a person.
| What both did | Whole record | Changed fields only | Read again, then write | Version check, resend | Version check, safe_write |
|---|---|---|---|---|---|
| Different fields | **10,000 lost** | 0 | 0 | 0 | 0 |
| Same field | **10,000 lost** | **10,000 lost** | 101 lost, 9,899 to a person | **10,000 lost** | 0, all to a person |
| Both add a line to notes | **10,000 lost** | **10,000 lost** | 101 lost | **10,000 lost** | 0 |
| Two fields that belong together | **10,000 lost** | **10,000 wrong mix** | 101 wrong mix, 9,899 to a person | **10,000 wrong mix** | 0, all to a person |
| Decision based on an old value | **10,000 lost** | **10,000 wrong mix** | 101 wrong mix | **10,000 wrong mix** | 0 |

### What changed fields only doesn't protect

It fixes the first row, so do it anyway. It misses these:

- **Notes.** It's one field to the CRM. The agent sends old text plus its line, and the colleague's line is gone. Tags have the same problem where a write replaces the list.
- **Fields that belong together.** The agent moves a visit from Monday to Tuesday, a colleague moves the time from 09:00 to 16:00. The record now says Tuesday 16:00, and that slot isn't free. Neither of them chose it.
- **Old reasons.** The agent plans a call. Meanwhile a colleague ticks "do not contact". Both saves survive, and tomorrow somebody gets a call they asked not to get.

### A version check with a lazy retry does nothing

This is the column I'd check in your own code. The tool refuses, the code fetches the new version and sends the same answer again. Same losses as changed fields with no check at all, plus two extra requests.

It's easy to end up there. [Google's own Calendar sample](https://developers.google.com/workspace/calendar/api/guides/version-resources) fetches the latest event after a 412 and puts its own title back on. The comment in the code admits it: "You may want to have more complex logic here to resolve conflicts. In this sample we're simply overwriting the summary."

### If your tool has no check

Read again right before you write, compare with the first read, and stop if something changed. The 101 are the runs where the person saved in the last 0.3 of 30.3 seconds. With 2 edits a day and 2,000 writes a month, that's one collision in about two years. A shorter gap makes it rarer, and only a check inside the tool closes it.

A queue in front of your agents won't do it, because your colleague isn't in the queue.

## The safe write

1. Read the record and keep its version.
2. Decide. Send only the fields that change, with the version.
3. Refused? Read again and decide again from the fresh record. Never resend the old answer.
4. If a person changed a field you also want to change, stop and ask a person. Their value is newer.
5. Refused twice? Somebody is working in there. Give it to a person.

```python how you use it
from crm_stale_write import safe_write

def decide(record):
    if record["do_not_contact"]:
        return {}                              # nothing to do
    return {"next_step": "call tomorrow"}      # None would mean: ask a person

outcome, detail = safe_write(crm, 42, decide)  # "written", "nothing" or "person"
```

`crm` is a small class you write for your tool, with `read` and `write`. For notes, pass `can_merge=("notes",)`, so the agent's line goes under the colleague's. Better still, use a call that only adds, if your tool has one.

`decide` has to look at everything the decision depends on. If the visit time matters and `decide` ignores it, the retry will happily write the wrong mix.

[crm_stale_write.py](/notes/crm_stale_write.py) has the fake CRM, the calculator and `safe_write`, standard library only. [crm_stale_write_test.py](/notes/crm_stale_write_test.py) has 24 tests. One puts a person's save at every step of the write, one lets eight threads fight over the same notes field. I also broke the code in 24 ways, and the final tests catch all 24.

## Ask whoever built your agent

- Does it send the whole record or only what changed?
- Which header or field carries the version? If the answer is "none", what happens instead?
- After a 409 or 412, does it decide again or resend?
- Who gets the ones it gives up on?

Then try it in a test account. Pause the agent between read and write, change the record by hand, let it go on.

## What I didn't check

- No real CRM. The table is what the docs say. Ready-made connectors may not let you set these headers at all, so ask.
- The simulation has one save per run and situations I picked. It shows what each way of writing can and can't catch. It can't tell you how common each case is for you.
- The formula assumes a steady average rate. The busy example assumes the whole gap falls inside the call.
- If a write times out, you don't know if it landed. `safe_write` passes the error on. Run it again and it reads first, but `decide` must notice its own earlier line in the notes.
- If the damage is done, [this note on undoing agent changes](/notes/undo-ai-agent-changes-crm-records-restore-window) covers what can be brought back. Fields that turn blank with nobody else around are [a different bug](/notes/ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments).

## Quick answers

### Does HubSpot stop an agent from overwriting a newer change?

I found no statement about it on the contacts guide or the update pages. The update pages say the values you provide will be overwritten. So send only changed fields, read again right before the write, and test it in your own account.

### Is it enough that the agent is fast?

It helps a lot. Going from 30 seconds to 2 cuts collisions by about 15 times. But the model's thinking time is only part of the gap. Approvals, queues and retries count too.

## Sources

- [Airtable: update record](https://airtable.com/developers/web/api/update-record)
- [Google Calendar: get specific versions of resources (7 November 2026)](https://developers.google.com/workspace/calendar/api/guides/version-resources)
- [Google Calendar: events patch (4 December 2026)](https://developers.google.com/workspace/calendar/api/v3/reference/events/patch)
- [Google People API: updateContact (13 May 2025)](https://developers.google.com/people/api/rest/v1/people/updateContact)
- [HubSpot: contacts guide](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide)
- [HubSpot: update a contact](https://developers.hubspot.com/docs/api-reference/2026-03/crm/objects/contacts/update-contact)
- [Microsoft Dataverse: conditional operations (30 October 2026)](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/webapi/perform-conditional-operations-using-web-api)
- [Microsoft Dataverse: optimistic concurrency (2 September 2026)](https://learn.microsoft.com/en-us/power-apps/developer/data-platform/optimistic-concurrency)
- [Notion: page property values](https://developers.notion.com/reference/page-property-values)
- [Notion: status codes](https://developers.notion.com/reference/status-codes)
- [Pipedrive: API v2 specification](https://developers.pipedrive.com/docs/api/v2/openapi.yaml)
- [Salesforce: REST API Developer Guide, version 68.0 (9 October 2026)](https://resources.docs.salesforce.com/latest/latest/en-us/sfdc/pdf/api_rest.pdf)
- [Shopify: metafieldsSet, API 2026-10](https://shopify.dev/docs/api/admin-graphql/latest/mutations/metafieldsSet)
- [Shopify: inventorySetQuantities, API 2026-10](https://shopify.dev/docs/api/admin-graphql/latest/mutations/inventorySetQuantities)
- [Wix: update contact, v4](https://dev.wix.com/docs/api-reference/crm/members-contacts/contacts/contacts/contact-v4/update-contact)
- [Zendesk: protecting against ticket update collisions](https://developer.zendesk.com/documentation/ticketing/managing-tickets/creating-and-updating-tickets/)
- [Zoho CRM: update records, API v8](https://www.zoho.com/crm/developer/docs/api/v8/update-records.html)
- [RFC 9110: HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
