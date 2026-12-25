---
name: Undoing what the agent did
kind: Method
short: What 12 tools let you restore after a bad agent run, for how long, and a small tested undo journal for the changes they don't cover.
metaTitle: Can You Undo What an AI Agent Changed? 12 Tools Checked
metaDesc: Deleted records often come back for 7 to 90 days. Overwritten fields mostly don't. Restore rules for 12 tools, plus a tested undo journal.
h1: If your AI agent changes the wrong records, can you undo it?
published: 2026-12-26
updated: 2026-12-26
order: 80
group: Engineering
services: ai-automation, architecture-review
related: ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments, agent-tool-approval-unlisted-tools-run, delete-customer-data-from-ai-agent-what-stays, nobody-approves-ai-agent-action-timeout-default, ai-agent-overwrote-colleague-change-crm-last-write-wins
---

Deleted records, usually yes. Overwritten fields, often not. I read the official docs of 12 tools that agents write to. Nine keep deleted records for a stated time, from 7 to 90 days. Only two describe a way to put an old value back into the live record: HubSpot, for 14 days, and Google Sheets, by rolling back the whole file. So save the old value yourself before every write.

## What each tool can bring back

^ Official pages, read on 25 December 2026. "I found no statement" means the linked pages don't say. It doesn't prove the feature is missing. Rows are alphabetical.
| Tool | Deleted record | Overwritten field | Changes made through the API or an app | Who can restore |
|---|---|---|---|---|
| Airtable | [7 days](https://support.airtable.com/articles/4837035377-managing-trash-in-airtable) in the base's trash | Old values are [view-only](https://support.airtable.com/articles/3516802427-record-level-revision-history-in-airtable), for 2 weeks to 3 years by plan. A [snapshot](https://support.airtable.com/docs/taking-and-restoring-base-snapshots) comes back as a new base | API edits show up in the history. Undo doesn't reach them | Editors and up, for records |
| Freshdesk | [30 days](https://support.freshdesk.com/support/solutions/articles/217539-spam-and-trash) in Trash | I found no way back. The [activity log](https://support.freshdesk.com/support/solutions/articles/37589-viewing-ticket-activity-history) keeps only a timestamp for text fields | The API has [delete and restore](https://developers.freshdesk.com/api/) calls | I found no statement |
| Gmail | [30 days](https://support.google.com/mail/answer/7401?hl=en) in Trash. On Workspace, an admin gets [25 more](https://support.google.com/a/answer/112445?hl=en) | Doesn't apply to received mail. Deleted drafts are gone | [trash](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/trash) uses the bin. [delete](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/delete) "cannot be undone" | The user, then an admin |
| Google Calendar | [30 days](https://support.google.com/calendar/answer/37113?hl=en) in that calendar's trash | I found no statement | Deleted events keep their details on the organizer's calendar ["so that they can be restored"](https://developers.google.com/workspace/calendar/api/v3/reference/events) | Anyone who can change events there |
| Google Sheets | Rows: [version history](https://support.google.com/docs/answer/190843?hl=en). A whole file: [30 days](https://support.google.com/drive/answer/2375102?hl=en) in Trash | Version history, for the whole file. No period given, and versions may be merged | ["Each time the content changes"](https://developers.google.com/workspace/drive/api/guides/change-overview) there's a new revision. The API isn't named | Anyone who can edit the file |
| HubSpot | [90 days](https://knowledge.hubspot.com/records/restore-deleted-records) | [14 days](https://knowledge.hubspot.com/object-settings/restore-crm-changes), on paid plans | Contacts deleted by API [go to the bin](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide). Field restore lists "an installed integration app". Plain API calls aren't named | Deleted: people who can add and edit users. Fields: Super Admin |
| Outlook mail, Exchange Online | [14 days](https://learn.microsoft.com/en-us/exchange/security-and-compliance/recoverable-items-folder/recoverable-items-folder) after leaving Deleted Items. An admin can set up to 30 | Old copies are kept only if the mailbox is on hold or under a retention policy | [permanentDelete](https://learn.microsoft.com/en-us/graph/api/message-permanentdelete?view=graph-rest-1.0) hides it from Outlook. [Admins](https://learn.microsoft.com/en-us/exchange/recipients-in-exchange-online/manage-user-mailboxes/recover-deleted-messages) can still get it until the period ends | The user, then an admin |
| Pipedrive | [30 days](https://support.pipedrive.com/en/article/restore-data) | I found no restore. The [changelog](https://developers.pipedrive.com/docs/api/v1/openapi.yaml) in the API has old and new values | API deletes get the [same 30 days](https://developers.pipedrive.com/docs/api/v1/Deals) | Depends on plan and permissions |
| Salesforce | [15 days](https://trailhead.salesforce.com/content/learn/modules/large-data-volumes/perform-data-deletes-and-extracts), or less if the bin fills up | I found no restore. [Field history](https://trailhead.salesforce.com/content/learn/modules/field-audit-trail-basics/get-started-with-field-audit-trail) covers up to 20 fields per object, for 18 months, or up to 24 through the API | Bulk API hard delete skips the bin. It's off by default | I found no statement |
| Shopify, products | [Never](https://help.shopify.com/en/manual/products/add-update-products). "Deleted products can't be restored" | I found no restore. The [activity log](https://help.shopify.com/en/manual/shopify-admin/activity-logs) has some old values, for 18 months, starting 6 October 2026 | [Same for the API](https://shopify.dev/docs/api/admin-graphql/latest/mutations/productDelete). App changes are logged | Nobody. Owner and admins can read the full log |
| WooCommerce, products | There's a trash. WordPress empties its own after [30 days](https://developer.wordpress.org/advanced-administration/wordpress/wp-config/) by default, but that page doesn't name products | I found no statement | [force=true](https://developer.woocommerce.com/docs/apis/rest-api/v3/products/) deletes for good. The default is false | I found no statement |
| Zendesk | [30 days](https://support.zendesk.com/hc/en-us/articles/4408835089050-Viewing-and-recovering-deleted-tickets) | I found no restore. Ticket audits keep the [previous value](https://developer.zendesk.com/documentation/ticketing/reference-guides/ticket-audit-events-reference/) | [Delete and restore](https://developer.zendesk.com/api-reference/ticketing/tickets/tickets/) both work by API. Archived tickets come back only that way | Admins, and agents with permission |

For Salesforce I used Trailhead, its training site, because the help pages wouldn't load for me.

## Three things to know before you rely on it

**A history isn't an undo.** Five of the 12 (Airtable, Pipedrive, Salesforce, Shopify, Zendesk) can show you at least some old values, but I found no button there that puts them back. Somebody has to copy them over, or write a script. That's fine for 10 records and awful for 4,000.

**Agent changes get fewer buttons.** HubSpot lets you restore a single value from its history, but that action ["only appears when the source is a CRM UI edit, import, or workflow"](https://knowledge.hubspot.com/records/view-record-property-history). In Airtable, you ["can't undo an edit made"](https://support.airtable.com/articles/3516802427-record-level-revision-history-in-airtable) by an automation or through the API. So test the restore with a change your agent made. A change you made by hand proves nothing.

**Some calls skip the bin.** Don't hand these to an agent:

- Gmail `messages.delete`. It needs the full `https://mail.google.com/` scope, while moving to Trash works with `gmail.modify`.
- Google Calendar's "This and following events" and "All following". Those events never reach the trash.
- HubSpot's [GDPR delete](https://developers.hubspot.com/docs/api-reference/legacy/crm/objects/contacts/gdpr/gdpr-delete-contact), Zendesk's permanent delete, Salesforce's hard delete, `force=true` in WooCommerce.
- Any product delete in Shopify. Archive instead.

## The journal: write it down first

The idea is old. Before each write, save the old value, the new value, the record ID and the run ID. To undo a run, walk back through the list, newest first.

```python how you use it
from agent_undo_journal import Journal

j = Journal("journal.db", YourTool())       # a small class around your CRM
j.update("run_7", "contacts", 12, email="new@example.com")

for line in j.undo("run_7"):
    print(line)
```

The part that matters is one check: **only touch a field that still holds what the agent put there.** Here's a made-up run. The agent changed Ann's status, email and phone, and created a second contact. Then a person fixed the phone and linked a deal to the new contact. The agent's last write timed out, but it had landed.

```text what undo printed
undone update contacts 1 status: back to 'won'
kept   create contacts 2: in use by deal 1
kept   update contacts 1 phone: now '555-0199', the agent wrote '555-0100' over None
undone update contacts 1 email: back to 'old@example.com'
undone update contacts 1 status: back to 'new'
```

The "kept" lines are your to-do list. A person decides those.

## The hard cases

I tested it against a small fake CRM in SQLite with made-up records. Next to it ran the version most people would write first: copy the whole record before each write, then put the copies back in reverse order.

^ Is the record right after the undo? 13 of the 25 cases, Python 3.15
| What happened | Put the copies back | Journal |
|---|---|---|
| The agent wrote the same field twice | right | right |
| A person edited that field afterwards | **wipes their edit** | right |
| A person edited a different field afterwards | **wipes their edit** | right |
| The person went back to the agent's first value | **wipes their edit** | right |
| Update timed out, but it had landed | right | right |
| Update timed out and was lost, then a person edited | **wipes their edit** | right |
| Create timed out, but it had landed | **record stays** | right |
| Created record, a person linked a deal to it | **deletes it anyway** | right |
| Killed between journal and write, then a person edited | **wipes their edit** | right |
| Killed right after the write | right | right |
| The undo itself was killed halfway, then run again | right | right |
| Two runs at once, undo both, 100 rounds | 100 right | 100 right |
| Two runs at once, undo only one, 100 rounds | **0 right** | 100 right |

Over all 25 cases, putting copies back was wrong in 12. The journal got all 25 when the CRM supports conditional writes, meaning "write this only if the old value is still there". Without that it got 24. The one it can't win: a person saves in the split second between a read and a write, the agent's or the undo's.

What makes it work:

- **No answer is its own state.** After a timeout or a crash the entry stays open, and the next write to that record is refused until `settle()` has looked. New value there: it landed. Old value: it didn't, as far as we can see now. Something else: a person was there, or the tool tidied the value, so leave it and report it.
- **Creates carry a tag.** If the answer gets lost, you never learn the new ID. So the journal puts its own reference into the record and searches for it later. Your tool needs a searchable field for that.
- **Stop at the first conflict.** If a person's value blocks the newest change to a field, older changes to that field stay too. Otherwise the undo could jump over the person's decision.
- **One writer per record.** I took that rule out to see. Undoing one of two runs then failed in 9 of 100 rounds with conditional writes, and in 90 of 100 without. That's down to timing, so your numbers will differ.
- **Store what the tool stored.** My fake CRM lowercases emails. Compare with what you sent and every one looks like a person edited it.

My first version had a bug here too: a lost write followed by a good one blocked the undo. Random histories found it, and 300 of them are now in the test, with 0 wrong.

Conditional writes exist in real tools. Google Calendar takes an [If-Match header](https://developers.google.com/workspace/calendar/api/guides/version-resources), Zendesk has [safe_update](https://developer.zendesk.com/documentation/ticketing/managing-tickets/creating-and-updating-tickets/). Both check the whole record, so an unrelated edit makes you read again.

I'm not the first to say undo should respect people. [This piece on CRM syncs](https://sdtimes.com/crm/your-crm-sync-is-lossy-heres-what-ai-agents-need-to-do-instead/) refuses an undo once a person has worked the record. It also has a trap I'd copy into your tests: if your "create" sometimes matches an existing record, record which one happened, or the undo deletes somebody's real customer.

## What no undo can fix

- **Sent messages.** Gmail's Undo Send lasts [30 seconds at most](https://support.google.com/mail/answer/2819488?hl=en).
- **Invitations and cancellations.** Deleting a meeting from the organizer's calendar through Microsoft Graph [sends a cancellation](https://learn.microsoft.com/en-us/graph/api/event-delete?view=graph-rest-1.0) to the attendees. In Google Calendar, guests of a restored event have to RSVP again.
- **Automations that already ran.** HubSpot says restoring a workflow's changes [won't restore](https://knowledge.hubspot.com/workflows/restore-workflow-crm-property-changes) what other workflows did because of it. A webhook that fired has fired.
- **The undo is a write as well.** Setting a status back can trigger the same automations again. HubSpot recommends turning the workflow off before you restore. I'd do the same for anything that listens to those fields.
- **What people did with the wrong value** while it was there.

So sort the agent's tools by this. A field can be journaled. An email needs [a person's OK](/notes/agent-tool-approval-unlisted-tools-run) before it goes out, and money needs [a hard limit](/notes/ai-agent-refund-limit-what-api-keys-can-restrict).

## Before you give it write access

1. Take permanent deletes away from the token, or at least from the tool list.
2. Send every agent write through the journal. One tool that goes around it leaves a hole.
3. Name the person who can restore. In HubSpot that needs a Super Admin, and you don't want to find out who that is at 6pm on a Friday.
4. Do a fire drill in a test account: let the agent change 20 records, edit three by hand, undo, compare.
5. Fix the cause as well. [Blanked-out fields](/notes/ai-agent-overwrites-fields-with-null-strict-mode-optional-arguments) often come from the tool's schema.

## What I didn't check

- I read the docs of the 12 tools. I didn't try a restore in any of them, and plans and windows change.
- The journal ran against SQLite only. You write the small class for your tool, and that's where new bugs will live.
- If a slow request lands after the undo, the journal can't know. It says "not there now", and running `undo` again picks it up. My test covers that.
- If a person types exactly the value the agent wrote, it looks like the agent's.
- If a write times out and the tool tidied the value or filled in defaults, the journal can't tell that from a person's edit. It leaves it and puts it on your list.
- Stop other runs that write to the same records before you undo. To undo several runs, pass them in one call, `j.undo("run_7", "run_8")`. One at a time, older run first, can leave the older run's value behind.
- If your tool raises an error in the middle of an undo, the undo stops there. Run it again. A record that raises every time blocks everything older, so fix that one first.
- Deleting a created record again is two steps, look and delete. If a person links something to it in between, it still goes to the bin.
- The journal is full of customer data. Protect it like the CRM and [delete it on a schedule](/notes/delete-customer-data-from-ai-agent-what-stays).

[agent_undo_journal.py](/notes/agent_undo_journal.py) is the journal, standard library only. Put [agent_undo_journal_test.py](/notes/agent_undo_journal_test.py) in the same folder and run `python3 agent_undo_journal_test.py` for all 25 cases. Use it on a test account first.

## Quick answers

### Can HubSpot undo changes made by an AI agent?

Partly. Super Admins on paid plans can roll supported records back to a point in the last 14 days, and the source list includes installed integration apps. The page doesn't mention plain API calls, so try it with your own agent's changes. Deleted records can be restored for 90 days.

### Isn't a daily backup enough?

It helps with a disaster. For one bad run it's clumsy, because restoring yesterday's copy also throws away what people did today. You'd have to pick out the agent's changes anyway, and that's what the journal records.

## Sources

- [Airtable: managing trash](https://support.airtable.com/articles/4837035377-managing-trash-in-airtable)
- [Airtable: record-level revision history](https://support.airtable.com/articles/3516802427-record-level-revision-history-in-airtable)
- [Airtable: snapshots](https://support.airtable.com/docs/taking-and-restoring-base-snapshots)
- [Freshdesk: spam and trash (23 October 2026)](https://support.freshdesk.com/support/solutions/articles/217539-spam-and-trash)
- [Freshdesk: ticket activity history](https://support.freshdesk.com/support/solutions/articles/37589-viewing-ticket-activity-history)
- [Gmail: delete or recover messages](https://support.google.com/mail/answer/7401?hl=en)
- [Google Workspace: restore a user's deleted email](https://support.google.com/a/answer/112445?hl=en)
- [Google Calendar: delete an event](https://support.google.com/calendar/answer/37113?hl=en)
- [Google Docs and Sheets: find what's changed](https://support.google.com/docs/answer/190843?hl=en)
- [HubSpot: restore CRM changes (16 November 2026)](https://knowledge.hubspot.com/object-settings/restore-crm-changes)
- [HubSpot: restore deleted records (7 October 2026)](https://knowledge.hubspot.com/records/restore-deleted-records)
- [HubSpot: property history (16 October 2026)](https://knowledge.hubspot.com/records/view-record-property-history)
- [Microsoft: Recoverable Items in Exchange Online (18 December 2026)](https://learn.microsoft.com/en-us/exchange/security-and-compliance/recoverable-items-folder/recoverable-items-folder)
- [Pipedrive: restore data](https://support.pipedrive.com/en/article/restore-data)
- [Salesforce Trailhead: data deletes and extracts](https://trailhead.salesforce.com/content/learn/modules/large-data-volumes/perform-data-deletes-and-extracts)
- [Salesforce Trailhead: field history and Field Audit Trail](https://trailhead.salesforce.com/content/learn/modules/field-audit-trail-basics/get-started-with-field-audit-trail)
- [Shopify: store activity log](https://help.shopify.com/en/manual/shopify-admin/activity-logs)
- [Shopify: delete a product](https://help.shopify.com/en/manual/products/add-update-products)
- [WooCommerce REST API: products](https://developer.woocommerce.com/docs/apis/rest-api/v3/products/)
- [Zendesk: recovering deleted tickets (1 May 2026)](https://support.zendesk.com/hc/en-us/articles/4408835089050-Viewing-and-recovering-deleted-tickets)
- [Zendesk: ticket audit events](https://developer.zendesk.com/documentation/ticketing/reference-guides/ticket-audit-events-reference/)
- [SD Times: CRM syncs and AI agents (23 November 2026)](https://sdtimes.com/crm/your-crm-sync-is-lossy-heres-what-ai-agents-need-to-do-instead/)
