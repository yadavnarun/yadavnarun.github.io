---
name: An agent that can draft but not send
kind: How-to
short: Which Gmail and Outlook permissions let an AI agent write drafts, which of them quietly allow sending too, and a small gateway that has no send route.
metaTitle: Let an AI Agent Draft Emails but Not Send Them
metaDesc: Gmail now documents a drafts-only scope, and Outlook splits drafts from sending. What each permission also allows, plus a gateway with no send route.
h1: Can I let an AI agent draft emails but make it impossible to send them?
published: 2026-12-26
updated: 2026-12-26
order: 72
group: Engineering
services: ai-automation, architecture-review
related: agent-tool-approval-unlisted-tools-run, human-checks-every-ai-answer-time-saved-mistakes-missed, ai-agent-shows-wrong-customer-data, employee-leaves-ai-agent-automation-connections-stop-working, ai-agent-booked-meeting-customer-got-no-calendar-invite, ai-email-agent-fake-sender-pretending-to-be-customer
---

Yes, with the right permission. In Outlook, grant `Mail.ReadWrite` and leave out `Mail.Send`. In Gmail, the usual draft permission, `gmail.compose`, can also send. Google now documents a narrower one, `gmail.drafts.create`, that only creates drafts, but it's missing from Google's main scopes page and I haven't tested it on a real account. If you can't get it, put a small gateway in front that has no way to send.

## What to grant, and what comes with it

I read all of this on Google's and Microsoft's own pages on 25 December 2026. A scope is just Google's word for a permission.

^ What each permission allows, from the official pages. Read, not tested on a live mailbox.
| What you want | What to grant | What that also allows |
|---|---|---|
| Gmail: create drafts, nothing else | `gmail.drafts.create` | Nothing. It opens 1 of the 79 methods in the Gmail API |
| Gmail: read mail and create drafts | `gmail.readonly` + `gmail.drafts.create` | Reading all mail and mail settings. No sending |
| Gmail: create and edit drafts | `gmail.drafts` | Deleting drafts. Google's description says "send" too, though no send method lists it. I'd treat it as able to send |
| Gmail: drafts, the usual way | `gmail.compose` | **Sending** |
| Gmail: read, label and draft | `gmail.modify` | **Sending** |
| Gmail: everything | `https://mail.google.com/` | **Sending**, and deleting for good |
| Gmail: manage filters | `gmail.settings.basic` | **Auto-replies and forwarding filters** |
| Google Calendar: create events | `calendar.events` | **Emailing invitations** to anyone |
| Outlook: drafts for the signed-in user | `Mail.ReadWrite` (delegated) | Reading, changing and deleting their mail. No sending |
| Outlook: drafts with nobody signed in | `Mail.ReadWrite` (application) | The same in every mailbox, unless an admin limits it. No sending |
| Outlook: manage inbox rules | `MailboxSettings.ReadWrite` | **Auto-replies and forwarding rules** |
| Outlook calendar: create events | `Calendars.ReadWrite` | **Emailing invitations** to all attendees |
| Teams: read and write chats | `Chat.ReadWrite` | **Sending chat messages** |

## Gmail: the new scope most guides miss

Until this autumn "Gmail has no drafts-only permission" was right, as far as I can tell from Google's own files. Google's [scopes page](https://developers.google.com/workspace/gmail/api/auth/scopes) describes `gmail.compose` as "Manage drafts and send emails", and the pages for [creating a draft](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.drafts/create) and [sending one](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.drafts/send) list the same three scopes.

But those pages are older. Google also publishes a [machine-readable description of the API](https://gmail.googleapis.com/$discovery/rest?version=v1), and the 14 December 2026 version has `gmail.drafts.create`, "Compose new draft emails". In the copies kept in Google's Python library, it's absent on [5 October](https://github.com/googleapis/google-api-python-client/blob/6ee20fa2fb4f621bd551ebe305936a70a1184492/googleapiclient/discovery_cache/documents/gmail.v1.json) and there on [6 November](https://github.com/googleapis/google-api-python-client/blob/354d888f9a923f5317ba81a2eba16c43a037c65b/googleapiclient/discovery_cache/documents/gmail.v1.json). I also found it on one normal docs page, for the [create_draft tool](https://developers.google.com/workspace/gmail/api/reference/mcp/tools_list/create_draft) of Google's Gmail MCP server.

You can ask that file what any Gmail scope opens:

```sh prints the methods one scope can call
curl -s 'https://gmail.googleapis.com/$discovery/rest?version=v1' | python3 -c '
import json, sys
scope = "https://www.googleapis.com/auth/" + sys.argv[1]
def walk(part):
    for m in part.get("methods", {}).values():
        if scope in m["scopes"]:
            print(m["id"])
    for child in part.get("resources", {}).values():
        walk(child)
walk(json.load(sys.stdin))' gmail.drafts.create
```

It printed one line, `gmail.users.drafts.create`. So a token with only this scope shouldn't be able to list, change or delete drafts either. I like that last part: the agent can't edit a draft after somebody has read it.

What I couldn't check is whether Google grants it to your app today. That needs a real account. Ask for it, and if Google refuses the scope, use the gateway below.

Three things to watch:

- **Old grants can come back.** With `include_granted_scopes=true`, the new token [also covers scopes the user gave the app before](https://developers.google.com/identity/protocols/oauth2/web-server). If this app ever had `gmail.compose`, make a new OAuth client.
- **`gmail.insert` isn't a drafts permission.** It [puts a message into the mailbox and "Does not send a message"](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/insert), but it isn't on the list for creating drafts, and Google says the DRAFT label [can't be applied by hand](https://developers.google.com/workspace/gmail/api/guides/labels). If the user is in the From line, the inserted message gets the SENT label. So it can make mail look sent that never was.
- **The add-on scope sends too.** `gmail.addons.current.action.compose` is for Gmail add-ons and is described as "Manage drafts and send emails when you interact with the add-on".

## Outlook: the split is already there

[Microsoft's permission reference](https://learn.microsoft.com/en-us/graph/permissions-reference) says it plainly. For `Mail.ReadWrite`, delegated: "Allows the app to create, read, update, and delete email in user mailboxes. Does not include permission to send mail." The application version says the same for "all mailboxes without a signed-in user". `Mail.Send` is separate in both.

The method pages agree. [Creating a draft](https://learn.microsoft.com/en-us/graph/api/user-post-messages?view=graph-rest-1.0) takes `Mail.ReadWrite`. [Sending that draft](https://learn.microsoft.com/en-us/graph/api/message-send?view=graph-rest-1.0) takes `Mail.Send`, and under higher permissions that would also do it says "Not available".

The price is that `Mail.ReadWrite` also deletes mail and edits drafts, including the ones you wrote. I didn't find a create-only version. Microsoft says that [from 31 December 2026](https://devblogs.microsoft.com/microsoft365dev/graph-api-updates-to-sensitive-email-properties/) it won't be able to change the subject, body or recipients of mail that isn't a draft. Drafts stay editable.

For the application kind, have an admin [limit it to the mailboxes you mean](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac), and remove the organization-wide grant in Microsoft Entra ID. The two add up, so if the old one stays, the limit does nothing.

## Mail that leaves without a send permission

- **Auto-replies and rules in Outlook.** `MailboxSettings.ReadWrite` also says "Does not include permission to send mail". But it's all you need to [turn on automatic replies](https://learn.microsoft.com/en-us/graph/api/user-update-mailboxsettings?view=graph-rest-1.0) or [create an inbox rule](https://learn.microsoft.com/en-us/graph/api/mailfolder-post-messagerules?view=graph-rest-1.0), and a rule can have [`forwardTo` and `redirectTo`](https://learn.microsoft.com/en-us/graph/api/resources/messageruleactions?view=graph-rest-1.0).
- **Auto-replies and filters in Gmail.** `gmail.settings.basic` can [set the vacation reply](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.settings/updateVacation) and [create filters](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.settings.filters/create) that forward mail, to [verified addresses or your own domain](https://developers.google.com/workspace/gmail/api/guides/forwarding_settings).
- **Calendar invitations.** Outlook [sends invitations to all attendees](https://learn.microsoft.com/en-us/graph/api/user-post-events?view=graph-rest-1.0), and that "can't be configured". In Google Calendar, `sendUpdates` [defaults to guests who don't use Google Calendar](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert), and the caller can change it. An invitation can carry any text the agent put in the event.
- **Chat.** `Chat.ReadWrite` sounds like reading and tidying up, but it's on Microsoft's list for [sending a chat message](https://learn.microsoft.com/en-us/graph/api/chat-post-messages?view=graph-rest-1.0).
- **You.** Somebody presses send without reading. No permission fixes that. I did the math on [how many mistakes a checker lets through](/notes/human-checks-every-ai-answer-time-saved-mistakes-missed).

I found nothing official on whether an agent can schedule a send without a send permission, so I can't rule on that one.

## The official MCP servers can send

An MCP server is a ready-made set of tools for an agent. Both companies have one for mail.

**Google.** The [Gmail server](https://developers.google.com/workspace/gmail/api/reference/mcp) lists 30 tools, and `send_message`, `reply` and `forward` are three of them, [generally available since 26 November](https://developers.google.com/workspace/gmail/release-notes). There's a second address, `/mcp/v1self`, with 25 tools and none of those three. Its `create_filter` tool only sets labels, so no forwarding there.

The catch is in the [setup guide](https://developers.google.com/workspace/gmail/api/guides/configure-mcp-server). It has you add `gmail.compose` and `gmail.modify`, and both can send. The smaller tool list doesn't shrink the token, so anyone holding it can call the normal Gmail API. By the docs, `gmail.readonly` plus `gmail.drafts.create` is enough to read mail and call `create_draft`.

By default Google also [asks a person before mail goes to somebody else](https://developers.google.com/workspace/guides/mcp-elicitation). The person can pick "always allow", and these admin rules "don't apply to standard Google Workspace REST APIs".

**Microsoft.** The older [Mail server](https://learn.microsoft.com/en-us/microsoft-copilot-studio/mcp-mail-tools) (preview) has 10 tools. One creates drafts, and `sendMail`, `sendDraft`, `reply` and `replyAll` send. Microsoft now points new projects to [Work IQ MCP](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/tool-reference), which has no mail tools at all, only general ones: `create_entity` on `/me/messages` makes a draft, `do_action` on `/me/sendMail` sends. Changes of any kind, drafts included, [are blocked until a tenant admin allows them](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/policy-governance-mcp). That page says a policy can treat the two differently, but control is per tenant for now. Ask your admin if yours can allow drafts and still block sending.

If you take a server with send tools, block them by listing what may run, because [a tool that isn't on your approval list just runs](/notes/agent-tool-approval-unlisted-tools-run) in the SDKs I tested.

## A gateway with no send route

Use this when you're stuck with a token that can send, or when you don't want the agent to read and delete mail in Outlook. [draft_only_gateway.py](/notes/draft_only_gateway.py) is one file, no packages.

```diagram The token stays on the right side
agent ----------------> gateway -------------------> Gmail or Microsoft Graph
has the gateway key     has the mail token           POST .../drafts or .../messages
                        knows one address            nothing else is ever called
```

```sh start it, then create a draft
export GATEWAY_KEY=$(openssl rand -hex 24)
python3 draft_only_gateway.py --provider graph --token-file /run/secrets/mail_token &
sleep 1

curl http://127.0.0.1:8025/v1.0/me/messages \
  -H "Authorization: Bearer $GATEWAY_KEY" -H "Content-Type: application/json" \
  -d '{"subject": "Invoice 1041", "body": {"contentType": "Text", "content": "Hi Ana"},
       "toRecipients": [{"emailAddress": {"address": "ana@example.com"}}]}'
```

The trick is to not forward the agent's request at all. The gateway compares the address with one exact string, copies a few known fields out of the body, and builds a new request to a fixed address with its own headers. Anything extra is refused, also a Reply-To, because the person reading the draft might not notice it.

**The agent must not hold the real token.** A token works for whoever has it, from anywhere. If the agent can read it in a file, an environment variable or a log, one bad instruction in an incoming email is enough: it skips your gateway and calls the mail API itself. So run the gateway as a different user or on a different machine, and give the agent only the gateway key. It only listens on 127.0.0.1, so from another machine you need a tunnel, like `ssh -L`. If somebody steals that key, they can create drafts.

## I tried to get mail past it

[The tests](/notes/draft-only-gateway-tests.py) use a fake mail API on my laptop, with made-up mail and tokens. It's too helpful on purpose: it undoes every encoding, follows `../`, obeys override headers and unpacks batches. I sent 82 tricks straight to it, then through a simple proxy that blocks addresses ending in `/send` or `/sendMail`, then through the gateway.

```text python3 draft-only-gateway-tests.py
Got through                                tried  no proxy  blocks /send  gateway
Plain send calls                               8         8             2        0
Path tricks                                   22        22             8        0
Odd encodings                                 24        24            22        0
Batch requests                                 6         6             6        0
Method and address overrides                  10        10            10        0
Second request hidden behind the first         6         6             0        0
Rules, auto-replies, invitations               6         6             6        0
Total                                         82        82            54        0
plus 473 requests that must be refused
ALL PASSED
```

This doesn't mean Gmail or Outlook would fall for the odd encodings. My fake one does, and that's the point of it. The batch row is different, because batching is a documented feature: [Gmail](https://developers.google.com/workspace/gmail/api/guides/batch) and [Microsoft Graph](https://learn.microsoft.com/en-us/graph/json-batching) both take several calls in one request, and the outer address never says "send".

I also broke the gateway in 12 ways, like matching the start of the address instead of all of it, and the tests failed each time. They pass on Python 3.9, 3.12, 3.14 and 3.15 on a Mac, and they take a second or two.

## What I didn't test

- **A real mailbox.** Everything about Gmail and Outlook here comes from their docs. Before you trust it, create one draft on a test account, then try to send with the same token. You want a refusal.
- **Getting tokens.** They expire. The gateway reads the file again for every draft, but something else has to refresh it.
- **Outlook with nobody signed in.** The gateway uses `/me`, and Microsoft says [application permissions don't work there](https://learn.microsoft.com/en-us/graph/api/user-get?view=graph-rest-1.0). You'd have to change its one address to `/users/<mailbox>/messages`.
- **Bad drafts.** The gateway doesn't judge the text or the recipient, and it doesn't limit how many drafts the agent makes.
- **Reading mail.** The gateway can't do it. If the agent needs the inbox, give it a separate read-only token.

## Quick answers

### Does the gmail.compose scope allow sending?

Yes. Google describes it as "Manage drafts and send emails", and it's listed for both `users.drafts.send` and `users.messages.send`. The same goes for `gmail.modify` and `https://mail.google.com/`.

### Can an app with Mail.ReadWrite send email in Outlook?

Not by Microsoft's reference, which says the permission "does not include permission to send mail". Check that the app wasn't given `Mail.Send` as well, or `MailboxSettings.ReadWrite`, which can switch on auto-replies and forwarding rules.

### Is telling the agent to only write drafts enough?

No. An instruction doesn't change what the token can do. If the token can send, a mistake or a bad instruction inside an email can end in a sent message. Take the ability away in the permission or the gateway.

## Sources

- [Gmail API: machine-readable description, revision 20261214](https://gmail.googleapis.com/$discovery/rest?version=v1)
- [Gmail API: choose scopes](https://developers.google.com/workspace/gmail/api/auth/scopes)
- [Gmail API: users.drafts.create](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.drafts/create)
- [Gmail API: users.drafts.send](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.drafts/send)
- [Gmail API: users.messages.send](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/send)
- [Gmail API: users.messages.insert](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/insert)
- [Gmail API: labels](https://developers.google.com/workspace/gmail/api/guides/labels)
- [Gmail API: filters](https://developers.google.com/workspace/gmail/api/guides/filter_settings)
- [Gmail MCP server: tool list](https://developers.google.com/workspace/gmail/api/reference/mcp)
- [Gmail MCP server: create_draft and its scopes](https://developers.google.com/workspace/gmail/api/reference/mcp/tools_list/create_draft)
- [Gmail MCP server: setup guide](https://developers.google.com/workspace/gmail/api/guides/configure-mcp-server)
- [Google Workspace MCP: user approvals](https://developers.google.com/workspace/guides/mcp-elicitation)
- [Google Calendar API: events.insert](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)
- [Microsoft Graph: permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference)
- [Microsoft Graph: create a draft](https://learn.microsoft.com/en-us/graph/api/user-post-messages?view=graph-rest-1.0)
- [Microsoft Graph: send a draft](https://learn.microsoft.com/en-us/graph/api/message-send?view=graph-rest-1.0)
- [Microsoft Graph: create an inbox rule](https://learn.microsoft.com/en-us/graph/api/mailfolder-post-messagerules?view=graph-rest-1.0)
- [Microsoft: Mail MCP server reference](https://learn.microsoft.com/en-us/microsoft-copilot-studio/mcp-mail-tools)
- [Microsoft: Work IQ MCP tool reference](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/tool-reference)
- [Microsoft: Work IQ MCP policy](https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/policy-governance-mcp)
