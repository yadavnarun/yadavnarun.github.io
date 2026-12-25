---
name: Taking over an AI agent: what transfers
kind: Checklist
short: Which accounts, numbers and workflows really move when you take over an AI agent, which you rebuild, and a sheet to fill in.
metaTitle: AI Agent Handover Checklist: What Actually Transfers
metaDesc: Taking over an AI agent from an agency or freelancer? What moves on Twilio, WhatsApp, OpenAI, n8n, Retell and Vapi, what gets lost, and a sheet to fill in.
h1: Taking over an AI agent from an agency or freelancer: what you can transfer and what you rebuild
published: 2026-12-26
updated: 2026-12-26
order: 26
group: Reference
services: ai-automation, voice-ai-agents, whatsapp-telegram-bots, mvp-development
related: questions-to-ask-ai-consultant, voice-agent-rollback-calls-in-progress, ai-agent-test-cases, ai-voice-agent-uptime-sla-what-vendors-commit-to, zero-data-retention-features-that-still-store-data, employee-leaves-ai-agent-automation-connections-stop-working
---

Code repos, Vercel and Supabase projects and Telegram bots change owner cleanly. Voice agents and workflows move as copies, usually without their saved logins. Twilio numbers go through support if the two accounts aren't related. A WhatsApp number can't move to another Meta business portfolio at all, and OpenAI files can't move between projects. So before anything else, find out whose Meta portfolio holds your WhatsApp number.

## What moves and what doesn't

^ From each vendor's own pages, read on 24 December 2026. I read the docs and didn't run these transfers. Alphabetical, no ranking.
| What you're taking over | Can it move? | How | What you lose or have to redo |
|---|---|---|---|
| Claude API organization | Not documented | I found no move between organizations on the [workspace](https://platform.claude.com/docs/en/manage-claude/workspaces) and [key](https://platform.claude.com/docs/en/manage-claude/api-keys) pages. Use your own organization and swap the key | Anything stored in the old workspace, like uploaded files |
| ElevenLabs agent | As a copy | [Copy it to another workspace](https://elevenlabs.io/docs/overview/administration/workspaces/overview), or have the whole workspace's ownership transferred. Enterprise workspaces can only copy inside their own billing group | Agent secrets. Phone numbers and past conversations aren't on the list of things that copy |
| GitHub repo | Yes | [Transfer it](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository). Accept within one day if it goes to a personal account | Almost nothing, and that includes the old owner, who stays on as a collaborator |
| Make scenario | As a copy | [Export and import a blueprint](https://help.make.com/blueprints) | Every connection |
| n8n Cloud, whole instance | Yes | [Change the owner's email](https://docs.n8n.io/deploy/use-n8n-cloud/configure-cloud/change-instance-ownership-or-username) to yours. It can't already belong to another n8n account | You can't rename the instance |
| n8n workflows | As a copy | Export and import [JSON](https://docs.n8n.io/build/manage-workflows/export-and-import) or an [n8n package](https://docs.n8n.io/build/manage-workflows/n8n-packages/how-import-works) (still in preview) | Credentials, run history. Packages bring data tables over empty |
| OpenAI files | No | "Resources [can't be moved between projects](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)." Upload them again in your own. Assistants and threads are gone for everyone: OpenAI [shut that API down](https://developers.openai.com/api/docs/assistants/migration) on 26 August 2026 | Every file ID your code points to |
| Retell agent | As a copy | [Download it and upload it](https://retell-ai-help-center.help.usepylon.com/articles/7555582349-managing-multiple-retell-ai-accounts-and-workspaces) to the new account | Numbers, knowledge bases, keys and webhooks [belong to one workspace](https://docs.retellai.com/accounts/workspace). The page doesn't say which of them the file covers |
| Supabase project | Yes | [Transfer it](https://supabase.com/docs/guides/platform/project-transfer) to your organization. The person doing it has to be a member there first | Data, URL and API keys all stay the same. Read the next section |
| Telegram bot | Yes | [BotFather](https://core.telegram.org/bots/features), `/mybots`, transfer ownership. You must have messaged the bot once | It's permanent. The page doesn't say whether the token changes |
| Twilio phone number | Through support | [Both owners approve](https://www.twilio.com/docs/api/errors/22132) and Twilio Support moves it. Inside one main account it's [an API call](https://www.twilio.com/docs/iam/api/subaccounts) | Number settings. Opt-outs and A2P registrations may need redoing too |
| Twilio WhatsApp sender | Through support | [A support ticket](https://www.twilio.com/docs/whatsapp/migrate-numbers-and-senders), and it goes [before the phone number](https://www.twilio.com/docs/iam/api/subaccounts) | Check who owns the Meta side first |
| Vapi assistant | As a copy | [Vapi's GitOps repo](https://docs.vapi.ai/config-as-code) pulls from one org and promotes to another | Phone numbers and credentials aren't exported |
| Vercel project | Yes | [Transfer it](https://vercel.com/docs/projects/transferring-projects), or use a 24-hour claim code if the other team isn't yours | Integrations, logs, log drains, sandboxes. Blob storage moves separately |
| WhatsApp number | No, if the portfolio changes | "A number [can't be moved to another business portfolio](https://developers.facebook.com/documentation/business-messaging/whatsapp/account-model-evolution)." Delete it there and register it in yours | Name approval, quality history, templates |
| WhatsApp templates | No, if the business changes | Templates migrate only [inside the same Meta business](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-migration) | Approval. You submit them again |
| Zapier Zaps and agents | As a copy | [Copy to another account](https://help.zapier.com/hc/en-us/articles/46011235054093-Copy-assets-to-another-account). Next Gen Zaps can't be copied | Connections, run history, webhook URLs. Copies arrive switched off |

That's 17 things: 5 change owner, 6 move as copies, 2 need support, 3 can't move and 1 isn't documented.

## The sheet to fill in

[Download the handover sheet (CSV)](/notes/ai-agent-handover-sheet.csv). It opens in Excel or Google Sheets. All 17 rows are in there with the route and the source link, plus 10 rows people forget, like who gets the error emails.

Fill in these columns with the old builder on the call:

- **Owner today** and **who pays today**. These can be two different people.
- **Owner after.** A company account, never someone's personal email.
- **Proof it worked.** Something you saw happen in your own account. "Called it from my phone, the log showed up on our side."
- **Old access to remove**, then the date the new key went live and the date the old one died.

Keep passwords and keys out of it. The sheet says which key, never what the key is.

## Clean transfers keep the old builder's keys

The easy ones look finished too early. The thing moves with its access still attached:

- **Supabase:** the project [keeps its API keys](https://supabase.com/docs/guides/platform/project-transfer). Any copy on the builder's laptop should still work. The builder also had to join your organization to do the transfer, so remove them after.
- **GitHub:** the original owner is [added as a collaborator](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository), and webhooks, secrets and deploy keys stay attached.
- **Vercel:** environment variables are [copied to your team](https://vercel.com/docs/projects/transferring-projects). They hold the same keys as before.
- **Telegram:** the page doesn't mention a new token, so make one with `/token` and update your server.
- **Claude API:** an old-style workspace key [keeps working after the people who set it up have left](https://platform.claude.com/docs/en/manage-claude/api-keys).

It also goes the other way. A personal Claude key stops working when its owner leaves the organization. An OpenAI key owned by a person [acts with that person's access](https://developers.openai.com/api/docs/guides/api-keys), and OpenAI says to run deployed apps on a service account. If your agent runs on the freelancer's personal key, removing the freelancer can take the agent down.

So the order is: new key, deploy, test, remove the person, kill the old key.

## WhatsApp: check this one first

Lots of guides still describe moving a WhatsApp number from one provider to another. Meta replaced that with a new account model, which it says would reach [all businesses by mid-October 2026](https://developers.facebook.com/documentation/business-messaging/whatsapp/account-model-evolution). The number now sits in a WhatsApp account that belongs to one business portfolio. Providers get access to it.

```diagram Whose Meta portfolio holds the number?
 yours ─────────► nothing has to move
                  share it with the new provider, set the routing,
                  then remove the old one

 the agency's ──► it can't be moved to yours
                  delete it there, register it again in yours
```

If it's in the agency's portfolio, plan around these:

- Only an admin of that portfolio can delete the number, and not if it sent a [paid message in the last 30 days](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers). An agent that sends paid reminders every day has to stop for a month first.
- Between deleting and registering again, the number [can't send or receive](https://docs.360dialog.com/docs/hub/migrations/move-a-number-to-alternate-business-portfolio). That's from 360dialog, a WhatsApp provider. Their page also lists what doesn't carry over: display name approval, official account status, quality history and templates.
- Disconnecting the number [doesn't free it](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/support/migrating-phone-numbers-among-solution-partners-programmatically). It has to be deleted.

If that portfolio only holds your stuff, becoming its admin and removing the agency might be less painful. That's my inference, I didn't find Meta recommending it.

The docs don't fully agree yet. Twilio's [migration page](https://www.twilio.com/docs/whatsapp/migrate-numbers-and-senders) still describes moving a number in from another provider, while Meta's page says that isn't supported on the new model. Twilio also offers to move senders between two Twilio accounts, and the page doesn't say what happens if two different portfolios own them. Ask in the ticket before you book a date.

## Is your agent in its own box?

One question predicts most of the pain: did the builder give you your own workspace, or are you one agent among their other clients?

- **Your own workspace, org or instance.** You may not need to transfer anything. Get made owner or admin, put your card in, swap the keys, remove them. Retell tells agencies to [create one workspace per client](https://docs.retellai.com/accounts/workspace), so ask if they did. ElevenLabs lets the owner hand over the workspace, and Supabase documents [handing over a whole organization](https://supabase.com/docs/guides/platform/project-transfer/transfer-ownership).
- **A shared one.** They can't give you the account without giving you their other clients. You get copies, and you're in the "as a copy" rows.
- **A Twilio subaccount.** This only looks like your own box. It hangs under the agency's main account, and Twilio's [self-serve transfer](https://www.twilio.com/docs/api/errors/21473) only works inside that family. To get out, you're back to a support ticket.

## Things that break without an error

- **Copies arrive switched off.** Zapier copies are off. n8n's command line imports are [deactivated by default](https://docs.n8n.io/deploy/host-n8n/keep-n8n-running/backup-and-restore). Everything looks right and nothing runs.
- **Webhook URLs change.** Zapier gives the copied Zap a new one. Your website form keeps posting to the old one, so the leads go to the old account.
- **Zapier's global variables freeze.** The copy gets [today's value](https://help.zapier.com/hc/en-us/articles/46011235054093-Copy-assets-to-another-account) instead of the variable.
- **People who texted STOP.** Twilio keeps opt-outs per account, and says that mapping [breaks when a number changes account](https://www.twilio.com/en-us/blog/guide-twilio-subaccounts). You can't just download the list either: Twilio's Advanced Opt-Out [doesn't report blocked numbers](https://www.twilio.com/docs/messaging/tutorials/advanced-opt-out) in the console or the API. Pull the STOP replies out of the message logs before the move and block those people yourself.
- **n8n credentials you can't open.** They're encrypted. Without the old instance's key, [the export can't be read](https://docs.n8n.io/deploy/host-n8n/keep-n8n-running/backup-and-restore). For a self-hosted n8n, take the whole `.n8n` folder and the database.
- **Old IDs in the code.** Vapi keeps [a different ID in each org](https://docs.vapi.ai/config-as-code) for the same assistant, and a file you upload again is a new file. Search your code and your website for the old IDs.

## Do it in this order

1. Fill in the first three blank columns of the sheet. Don't move anything yet.
2. Export what can't be recreated: recordings, transcripts, chat logs, STOP replies, knowledge base files, prompts.
3. Start the slow ones: the WhatsApp check, the Twilio ticket.
4. Run your [test cases](/notes/ai-agent-test-cases) on the old setup and save the results. That's your "before".
5. Build or accept everything in your accounts, with new keys and your card. Keep the old setup running.
6. Run the same tests on the new setup. Then make one real call and send one real message.
7. Switch the number, webhooks and forms over.
8. Remove the old builder everywhere and run the tests again. This is the step that finds the personal key nobody mentioned.
9. Revoke the old keys, wait for a normal busy day to pass, then let them delete their copy.

Pay the last invoice after step 8 if your contract allows it. And if you haven't hired anyone yet, [ask whose accounts it runs on](/notes/questions-to-ask-ai-consultant) and skip most of this page.

## What I couldn't confirm

- I read public docs. I didn't move real accounts, and support teams sometimes do things the docs don't mention.
- Retell's export instructions are on a help page last updated about a year ago. I didn't find a list of what's inside the file.
- "Not documented" means I didn't find it on the pages linked here. It may still be possible, so ask the vendor.
- Who owns the prompts and code is a contract question. This page only covers what the tools allow.

## Quick answers

### Can a Twilio number be transferred to a client's account?

Yes. If the accounts aren't under the same main account, Twilio Support does it, with the number, both account SIDs, approval from both sides, and the regulatory address or bundle ID if that number needs one. Set the number up again afterwards, because its configuration doesn't carry over automatically.

### Can I move a WhatsApp Business number from an agency's Meta account to mine?

Not directly. Meta says a number can't be moved to another business portfolio. An admin on the agency's side has to delete it, which is blocked for 30 days after its last paid message, and then you register it in your own portfolio.

### Can an OpenAI project be transferred to another organization?

I didn't find a documented way. OpenAI says files can't even be moved between projects. Create a project in your own organization, upload the files again, and change the key and the IDs in your code. If that code still calls assistants or threads, it's already broken: that API shut down on 26 August 2026.

### Do n8n credentials transfer with the workflow?

No. A normal workflow export has the credential names and IDs, so you connect them again. But check the HTTP Request nodes: n8n warns they can have login headers sitting right in the file. On self-hosted n8n you can export credentials too, but the new instance needs the same encryption key, or a decrypted export, which is all your passwords in plain text. I'd type in fresh ones.

## Sources

- [Meta: updates to WhatsApp Business accounts (14 December 2026)](https://developers.facebook.com/documentation/business-messaging/whatsapp/account-model-evolution)
- [Meta: WhatsApp business phone numbers and deleting them](https://developers.facebook.com/documentation/business-messaging/whatsapp/business-phone-numbers/phone-numbers)
- [Meta: phone number migration no longer supported](https://developers.facebook.com/documentation/business-messaging/whatsapp/solution-providers/support/migrating-phone-numbers-among-solution-partners-programmatically)
- [Meta: template migration](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/template-migration)
- [360dialog: move a number to another business portfolio](https://docs.360dialog.com/docs/hub/migrations/move-a-number-to-alternate-business-portfolio)
- [Twilio error 22132: number in another Twilio account](https://www.twilio.com/docs/api/errors/22132)
- [Twilio error 21473: transfers inside one account family](https://www.twilio.com/docs/api/errors/21473)
- [Twilio: subaccounts and exchanging numbers](https://www.twilio.com/docs/iam/api/subaccounts)
- [Twilio: subaccounts and opt-outs](https://www.twilio.com/en-us/blog/guide-twilio-subaccounts)
- [Twilio: Advanced Opt-Out](https://www.twilio.com/docs/messaging/tutorials/advanced-opt-out)
- [Twilio: migrate phone numbers and WhatsApp senders](https://www.twilio.com/docs/whatsapp/migrate-numbers-and-senders)
- [Telegram: bot features, transfer ownership](https://core.telegram.org/bots/features)
- [OpenAI: managing projects](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform)
- [OpenAI: Assistants API shutdown and migration](https://developers.openai.com/api/docs/assistants/migration)
- [OpenAI: API keys and service accounts](https://developers.openai.com/api/docs/guides/api-keys)
- [Claude: API key types](https://platform.claude.com/docs/en/manage-claude/api-keys)
- [Claude: workspaces](https://platform.claude.com/docs/en/manage-claude/workspaces)
- [ElevenLabs: workspaces](https://elevenlabs.io/docs/overview/administration/workspaces/overview)
- [Retell: workspaces](https://docs.retellai.com/accounts/workspace)
- [Retell help center: transferring agents between accounts](https://retell-ai-help-center.help.usepylon.com/articles/7555582349-managing-multiple-retell-ai-accounts-and-workspaces)
- [Vapi: config as code](https://docs.vapi.ai/config-as-code)
- [n8n: back up and restore](https://docs.n8n.io/deploy/host-n8n/keep-n8n-running/backup-and-restore)
- [n8n: export and import](https://docs.n8n.io/build/manage-workflows/export-and-import)
- [n8n: how package import works](https://docs.n8n.io/build/manage-workflows/n8n-packages/how-import-works)
- [n8n Cloud: change instance ownership](https://docs.n8n.io/deploy/use-n8n-cloud/configure-cloud/change-instance-ownership-or-username)
- [Make: blueprints](https://help.make.com/blueprints)
- [Zapier: copy assets to another account (1 December 2026)](https://help.zapier.com/hc/en-us/articles/46011235054093-Copy-assets-to-another-account)
- [GitHub: transferring a repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)
- [Vercel: transferring a project (14 December 2026)](https://vercel.com/docs/projects/transferring-projects)
- [Supabase: transfer a project (30 November 2026)](https://supabase.com/docs/guides/platform/project-transfer)
- [Supabase: transfer project ownership](https://supabase.com/docs/guides/platform/project-transfer/transfer-ownership)
