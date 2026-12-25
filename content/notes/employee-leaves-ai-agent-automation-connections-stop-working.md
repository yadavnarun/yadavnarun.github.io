---
name: When the person who connected your agent leaves
kind: Checklist
short: What stops and what quietly keeps running when you turn off the account of whoever connected your AI agent, for 15 tools, with an order for the last week.
metaTitle: Employee Leaving? What Happens to AI Agent Connections
metaDesc: Turn off a leaver's account and some AI agent connections die while others keep running. What 15 tools' docs say, a sheet to fill in and a last-week plan.
h1: The person who connected our AI agent is leaving. What stops working when we turn off their account?
published: 2026-12-26
updated: 2026-12-26
order: 83
group: Engineering
services: ai-automation, architecture-review
related: ai-agent-handover-what-can-be-transferred, ai-agent-draft-emails-but-not-send-permissions, ai-agent-refund-limit-what-api-keys-can-restrict
---

Most things that sign in as that person stop: their Google and Microsoft logins, personal API keys, Zoho Flow connections. Things that sign in as themselves keep running: Slack bots and webhooks, service accounts, GitHub deploy keys, old Claude workspace keys. The second group is a security problem, because the leaver may still have the key. So move the first group before you turn the account off, and change the keys in the second group right after.

I went through the official docs of 15 tools and split them into 39 kinds of connection. 17 stop, 14 keep working, 2 let you choose, and for 6 I found no clear statement.

## What the docs say, tool by tool

^ Every row is read, not tested. Official pages, opened on 25 December 2026. Alphabetical, no ranking. "No statement" means I found none on the pages I opened.
| Tool | Suspended or turned off | Deleted or removed | Role changed | Who reconnects |
|---|---|---|---|---|
| Airtable | Automations that use an outside app [fail, synced tables stop updating](https://support.airtable.com/articles/4729571682-transferring-airtable-workspace-base-and-interface-ownership-before-leaving-a-company-or-organization). [Service accounts](https://support.airtable.com/docs/service-accounts-overview) keep working | Synced tables stop here too | A token can only do [what its owner can](https://support.airtable.com/docs/creating-personal-access-tokens) | A collaborator swaps in their own account |
| Claude API | No statement | [Personal keys stop](https://platform.claude.com/docs/en/manage-claude/api-keys). Service account keys and old workspace keys keep working | A key tied to one workspace stops if its owner loses that workspace | An organization admin makes a service account key |
| GitHub | No statement | [Personal tokens go inactive](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) once the person loses access. [Deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys) and [GitHub Apps](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/deciding-when-to-build-a-github-app) stay | Same rule: no access, no token | An organization owner installs an app, or someone with access makes a token |
| Google Workspace | [Resets their OAuth tokens](https://knowledge.workspace.google.com/admin/support/troubleshooting/identify-and-secure-compromised-accounts), so apps signed in as them should stop. Service accounts [don't belong to an employee](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts) | They [lose all services](https://support.google.com/a/answer/33314?hl=en). OAuth isn't named | No statement | Another user signs in and approves the app |
| HubSpot | You [pick a new app owner](https://knowledge.hubspot.com/integrations/manage-your-connected-apps) first. No statement on whether the connection survives | Private apps: [some API calls fail](https://developers.hubspot.com/docs/apps/legacy-apps/private-apps/overview). Service keys [keep working](https://developers.hubspot.com/changelog/service-keys) | No statement | A super admin rotates the private app's token |
| Make | I found no suspend option | If they delete their own profile, they [choose whether their connections go too](https://help.make.com/delete-your-profile). Make's API has [the same switch](https://developers.make.com/api-documentation/api-reference/users/user-organization-roles) for removing a user. The [admin page](https://help.make.com/organizations) doesn't say | No statement | Any team member. A [locked connection](https://help.make.com/locked-connections) only by its owner |
| Microsoft 365 and Entra | Delegated: no new tokens, and the current one lasts [about an hour](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access). Power Automate connections [break for everyone sharing them](https://learn.microsoft.com/en-us/troubleshoot/power-platform/power-automate/connections/troubleshoot-broken-connections). Application permissions [need no user](https://learn.microsoft.com/en-us/entra/identity-platform/app-only-access-primer) | Power Automate: same. Delegated: no separate statement | Delegated: the app only reaches [what the person can reach](https://learn.microsoft.com/en-us/entra/identity-platform/permissions-consent-overview) | Another user with access. An admin for application permissions |
| n8n | By SCIM: the account is disabled and [the workflows stay](https://docs.n8n.io/administer/manage-users-and-access/verify-user-identity/provision-users-with-scim). No statement on whether they still run | [Transfer or delete](https://docs.n8n.io/administer/manage-users-and-access/manage-users/add-and-remove-users), you pick. Then [publish again](https://docs.n8n.io/administer/manage-credentials/use-personal-credentials-in-projects) | Credentials held by the project keep working | An owner or admin transfers, someone republishes |
| Notion | No statement | [Personal tokens lose access](https://developers.notion.com/guides/get-started/personal-access-tokens). [Internal connections](https://developers.notion.com/guides/get-started/internal-integrations) keep theirs | A personal token loses the pages its owner loses | Any workspace owner |
| OpenAI API | No statement | Removing a member ["may disrupt"](https://help.openai.com/en/articles/4936812-managing-members-in-an-api-organization) whatever uses their keys. A person's key needs [an owner with a project role](https://developers.openai.com/api/docs/guides/rbac), so I'd expect it to stop. [Service accounts](https://developers.openai.com/api/docs/guides/api-keys) are separate from people | The key can't do more than its owner. Up to 15 minutes to apply | An organization or project owner makes a service account key |
| Salesforce | The OAuth error list has [`inactive_user`](https://help.salesforce.com/s/articleView?id=sf.remoteaccess_oauth_flow_errors.htm&language=en_US&type=5), so I'd expect their connections to fail. Their paused flows [can't resume](https://help.salesforce.com/s/articleView?id=000387821&language=en_US&type=1) | No statement | No statement | Someone else signs in, ideally an integration user |
| Shopify | [Staff pages](https://help.shopify.com/en/manual/your-account/users/manage-users) don't say what happens to apps. [Offline tokens](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/offline-access-tokens) have no user behind them. Online ones end within 24 hours | Same | Online tokens follow the person's permissions | Someone with the App developer role |
| Slack | [User tokens are revoked](https://slack.com/help/articles/360000446446-Manage-deactivated-members-apps-and-integrations) and some apps switch off. Bots, slash commands and webhooks stay on | Slack only describes deactivating | A user token has [the person's access](https://docs.slack.dev/authentication/tokens) | A workspace owner |
| Zapier | By SCIM: [moved to the account owner](https://help.zapier.com/hc/en-us/articles/8496291497741-Provision-user-accounts-with-SCIM) | [Zaps and connections transfer](https://help.zapier.com/hc/en-us/articles/8496281082253-Remove-members-from-your-Team-or-Company-account). Next Gen Zaps switch off, webhook URLs change. Private connections last 30 days or until they expire, you pick | No statement | The new owner |
| Zoho | Zoho Flow: live flows are [disabled](https://help.zoho.com/portal/en/kb/flow/user-guide/settings/settings-zoho-flow/articles/settings-flow-setup-connections) unless you transfer the connections first. Connections in [Deluge scripts](https://www.zoho.com/deluge/help/connections.html): no statement | Same | No statement | Its owner, the organization owner or an admin transfers. The new owner signs in again |

[Download the sheet (CSV)](/notes/employee-leaving-connections-sheet.csv). It has all 39 connections with sources, plus empty columns for your own: whose login, what breaks, the new login, and the day the test passed. Don't put keys in it.

## Every connection has two ends

This is where I'd expect most of the surprises. Your agent runs in one tool and signs in to another, and the leaver has an account in both.

```diagram Handing over one end doesn't move the other
 automation tool                      the other app
 +---------------------+   login     +----------------------+
 | owner: YOU          | ----------> | signed in as: LEAVER |
 | (transferred, fine) |             | (stops with them)    |
 +---------------------+             +----------------------+
```

Zapier says so itself: a shared connection keeps working [as long as the user's app account exists](https://help.zapier.com/hc/en-us/articles/8496281082253-Remove-members-from-your-Team-or-Company-account). So you take over the Zap, everything looks done, then IT closes the leaver's Salesforce user and it breaks. "Transferred" only means you own the box. Check whose login is inside it.

## Type one: the connection dies

At least somebody notices these. Four are sneakier than they look:

- **HubSpot fails in part.** The docs say "some API calls" fail after the private app's creator is removed. An agent that can still read contacts but can't write notes can look healthy for days.
- **Zapier changes the webhook URL.** The Zap has a new owner, and your form still posts to the old address. Any Next Gen Zap that was on is switched off until the new owner publishes it.
- **n8n acts as whoever published last.** A scheduled workflow runs as that person, so having a different owner isn't enough. After deleting them, someone has to republish. And if you delete a user through the API without `transferId`, their workflows and credentials are [gone for good](https://docs.n8n.io/administer/manage-users-and-access/manage-users/add-and-remove-users).
- **Make's locked connections have one keyholder.** Not even an admin can edit or reauthorize one. Ask the leaver to unlock theirs, or replace them.

## Type two: it keeps working for someone who left

A bot that survives is good for the business. What's bad is that the key might also sit in the leaver's notes, laptop or password manager. Turning off their account doesn't touch it.

This doesn't mean you suspect them. A key nobody watches is a risk with the nicest person in the world, and changing it protects them too. The ones to change:

- **Slack incoming webhooks.** The [URL contains the secret](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks), so anybody who has the URL can post.
- **Google service account keys.** By default they [never expire](https://docs.cloud.google.com/iam/docs/keys-create-delete).
- **GitHub deploy keys.** No expiry date, and not linked to who's in your organization.
- **Old Claude workspace keys.** Anthropic's page says they keep working after the people who set them up have left.
- **Shopify offline tokens.** The non-expiring kind works until the app is uninstalled or its secret is revoked.
- **Microsoft app secrets.** Whoever registers an app [becomes its owner](https://learn.microsoft.com/en-us/entra/identity/enterprise-apps/overview-assign-app-owners). Name a new owner and replace the secret.
- **Private Zapier connections.** You pick 30 days or "until the connections expire". The first can break a Zap a month later, the second has no fixed end date.
- **Their own logins inside your tools.** If you keep a Make connection signed in to their personal account, you're now using a former employee's login. Replace it.

## The last week, in order

1. **List everything, with them in the room.** Fill in the sheet. Start from the tools, because nobody remembers it all: Zapier's [CSV export](https://help.zapier.com/hc/en-us/articles/8496281082253-Remove-members-from-your-Team-or-Company-account) (from the Members page, and only while they're still a member), "My connections" in Make on their screen, "Installed by" in HubSpot, all personal tokens in Notion's settings.
2. **Pick the new login for each row.** The tool's own identity first: a service account, a bot, an app. If there isn't one, use a company account two people can get into. Moving it to the next employee's login just books the same problem again.
3. **Do the things only they can do.** Unlock Make connections. Explain the odd ones.
4. **Switch one connection at a time** and run the test below. Begin with whatever customers would notice first.
5. **Rehearse.** Two days before the end, on a quiet morning, turn the account off while they're still around to ask. Suspend, don't delete. Then let your slowest daily job run. This isn't a free undo: a reactivated Slack bot [gets a new token](https://slack.com/help/articles/360000446446-Manage-deactivated-members-apps-and-integrations), and Google logins will probably need approving again. If Zapier is hooked up to SCIM, their Zaps move to the account owner, and Zoho Flow deletes connections no flow uses.
6. **Last day: turn it off for real,** then change every key in the type two list that they could have seen. New key in, test, old key out.
7. **Delete later.** Wait until your slowest job has run once, often the month-end one. Google lets you restore a deleted user for [20 days](https://support.google.com/a/answer/33314?hl=en), Microsoft for [30](https://learn.microsoft.com/en-us/entra/fundamentals/users-restore).

If they have to go today, start at step 6 and accept that some things will break. Suspend, change the keys, then fix what stops.

## The test after each switch

"It says connected" isn't a test. These are from the docs too, I haven't run them on real accounts.

^ What to do after each switch, and what counts as a pass
| You switched | Do this | It passes when |
|---|---|---|
| Any connection | Send one made-up record through the whole thing | It arrives, and the other app's history shows the new login, not the leaver |
| Any key | After revoking the old key, make one harmless read with it | It's refused. OpenAI says a change can take [up to 15 minutes](https://developers.openai.com/api/reference/overview) |
| A Slack token | Call [`auth.test`](https://docs.slack.dev/reference/methods/auth.test) | It answers with the bot, not a person |
| A Notion token | Call [`/v1/users/me`](https://developers.notion.com/reference/get-self) | The owner in the answer isn't the leaver |
| A HubSpot private app | Ask for its [token info](https://developers.hubspot.com/docs/apps/legacy-apps/private-apps/overview), then test one read and one write | Both work, and you know whose `userId` it is |
| A webhook | Submit the real form | The run shows up on the new URL |
| OpenAI, all of it | [List the project's keys](https://developers.openai.com/api/reference/resources/admin/subresources/organization/subresources/projects/subresources/api_keys/methods/list) with `owner_project_access=inactive` | No key you still use is on the list |

Set a reminder for a month later and look at the run history once more. Weekly and monthly jobs hide well.

## What I couldn't settle

- I read docs and turned off no real accounts. Six of the 39 have no clear statement, and eight more are my reading of the docs. The sheet marks which.
- Make's admin page doesn't say what its Remove button does with connections. Look at the connection list right after you use it.
- Salesforce's help site only partly loaded for me, so that row is thinner than the others.
- Plans and settings change things. SCIM, single sign-on and enterprise policies can all behave differently from the button in the admin page.
- If the answer matters and the docs are silent, make a test user, connect something harmless, and suspend it.

If an outside agency is leaving, not an employee, use the [handover checklist](/notes/ai-agent-handover-what-can-be-transferred). That's about moving whole accounts.

## Quick answers

### Do Zaps stop when an employee leaves?

Not by default. When you remove a member, Zapier moves their Zaps and connections to another user, and Classic Zaps stay on or off as they were. Next Gen Zaps are switched off until the new owner publishes them, webhook URLs change, and a connection still dies if the leaver's account in the connected app is closed.

### Does suspending a Google Workspace user revoke their connected apps?

Google says suspending a user resets their sign-in cookies and OAuth tokens. The same guide lists revoking OAuth tokens as its own step, so do both. Service accounts are separate and aren't covered by this.

### Do Slack bots keep working after the person who installed them is deactivated?

Yes, according to Slack. Bot users, slash commands and incoming webhooks stay active. That person's user tokens are revoked, and apps that need their personal permissions may be switched off. If every collaborator on an internal app is deactivated, the app may be too.

### Should we delete the account or suspend it?

Suspend first. It blocks the person right away and still lets you go back and look things up. Delete once every connection has moved and your slowest job has run.

## Sources

- [Airtable: ownership before someone leaves](https://support.airtable.com/articles/4729571682-transferring-airtable-workspace-base-and-interface-ownership-before-leaving-a-company-or-organization)
- [Airtable: service accounts](https://support.airtable.com/docs/service-accounts-overview)
- [Claude: API key types](https://platform.claude.com/docs/en/manage-claude/api-keys)
- [GitHub: personal access tokens](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [GitHub: deploy keys](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/managing-deploy-keys)
- [GitHub: when to build a GitHub App](https://docs.github.com/en/apps/creating-github-apps/about-creating-github-apps/deciding-when-to-build-a-github-app)
- [Google Workspace: compromised accounts (17 December 2026)](https://knowledge.workspace.google.com/admin/support/troubleshooting/identify-and-secure-compromised-accounts)
- [Google Workspace: delete a user (17 December 2026)](https://support.google.com/a/answer/33314?hl=en)
- [Google Cloud: service account best practices (16 December 2026)](https://docs.cloud.google.com/iam/docs/best-practices-service-accounts)
- [Google Cloud: service account keys (16 December 2026)](https://docs.cloud.google.com/iam/docs/keys-create-delete)
- [HubSpot: connected apps (4 December 2026)](https://knowledge.hubspot.com/integrations/manage-your-connected-apps)
- [HubSpot: private apps](https://developers.hubspot.com/docs/apps/legacy-apps/private-apps/overview)
- [HubSpot: service keys, announced as a public beta in February 2026](https://developers.hubspot.com/changelog/service-keys)
- [Make: delete your profile](https://help.make.com/delete-your-profile)
- [Make: locked connections](https://help.make.com/locked-connections)
- [Make API: removing a user from an organization](https://developers.make.com/api-documentation/api-reference/users/user-organization-roles)
- [Microsoft: revoke user access (19 June 2026)](https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access)
- [Microsoft: broken Power Automate connections (31 March 2026)](https://learn.microsoft.com/en-us/troubleshoot/power-platform/power-automate/connections/troubleshoot-broken-connections)
- [Microsoft: delegated and application permissions](https://learn.microsoft.com/en-us/entra/identity-platform/permissions-consent-overview)
- [Microsoft: app-only access (21 May 2025)](https://learn.microsoft.com/en-us/entra/identity-platform/app-only-access-primer)
- [n8n: add and remove users](https://docs.n8n.io/administer/manage-users-and-access/manage-users/add-and-remove-users)
- [n8n: SCIM](https://docs.n8n.io/administer/manage-users-and-access/verify-user-identity/provision-users-with-scim)
- [n8n: who a workflow run acts as](https://docs.n8n.io/administer/manage-credentials/use-personal-credentials-in-projects)
- [Notion: internal connections](https://developers.notion.com/guides/get-started/internal-integrations)
- [Notion: personal access tokens](https://developers.notion.com/guides/get-started/personal-access-tokens)
- [OpenAI: API keys and service accounts](https://developers.openai.com/api/docs/guides/api-keys)
- [OpenAI: managing members](https://help.openai.com/en/articles/4936812-managing-members-in-an-api-organization)
- [OpenAI: permissions and roles](https://developers.openai.com/api/docs/guides/rbac)
- [Salesforce: OAuth errors](https://help.salesforce.com/s/articleView?id=sf.remoteaccess_oauth_flow_errors.htm&language=en_US&type=5)
- [Salesforce: flow interviews with an inactive owner (6 May 2026)](https://help.salesforce.com/s/articleView?id=000387821&language=en_US&type=1)
- [Shopify: access tokens](https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/offline-access-tokens)
- [Shopify: manage users](https://help.shopify.com/en/manual/your-account/users/manage-users)
- [Slack: deactivated members' apps](https://slack.com/help/articles/360000446446-Manage-deactivated-members-apps-and-integrations)
- [Slack: tokens](https://docs.slack.dev/authentication/tokens)
- [Zapier: remove members (25 November 2026)](https://help.zapier.com/hc/en-us/articles/8496281082253-Remove-members-from-your-Team-or-Company-account)
- [Zapier: SCIM (21 December 2026)](https://help.zapier.com/hc/en-us/articles/8496291497741-Provision-user-accounts-with-SCIM)
- [Zoho Deluge: connections](https://www.zoho.com/deluge/help/connections.html)
- [Zoho Flow: connections](https://help.zoho.com/portal/en/kb/flow/user-guide/settings/settings-zoho-flow/articles/settings-flow-setup-connections)
