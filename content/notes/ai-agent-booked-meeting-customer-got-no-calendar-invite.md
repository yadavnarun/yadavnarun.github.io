---
name: Booked, but no invite
kind: Debugging
short: Why a meeting sits in your calendar while the customer gets nothing. What twelve booking routes document, a request checker, and a four-address test.
metaTitle: AI Agent Booked the Meeting but No Calendar Invite Sent
metaDesc: Google's default emails guests on other calendars and skips guests on Google Calendar. What 12 booking routes document, plus a four-address test.
h1: Your AI agent booked the meeting. Why did the customer get no calendar invite?
published: 2026-12-26
updated: 2026-12-26
order: 87
group: Engineering
services: ai-automation, llm-application-development
related: ai-booking-agent-wrong-hour-timezone-clock-change, ai-agent-draft-emails-but-not-send-permissions, ai-agent-test-cases
---

If your agent books through Google Calendar, check the request for `sendUpdates` first. When it's missing, Google's documented default is `externalOnly`: guests who use another calendar get an email, guests on Google Calendar don't. Add `sendUpdates=all` to the URL. If it's already there, check that the customer is really in `attendees`, and that the tool in the middle passes the setting on.

I read every page and source file here on 26 December 2026. I didn't test any of it on a live calendar, so this is what's documented, not what landed in an inbox.

## What Google says today, and what it said in November

Google has two pages on this, and they agree. Both now say something else than they did in November.

^ Google's own words on sendUpdates, before and after the pages were updated on 4 December 2026
| Page | Archived in November | Read on 26 December |
|---|---|---|
| [Insert reference](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert) | "Whether to send notifications about the creation of the new event. Note that some emails might still be sent. The default is `false`." ([6 November](https://web.archive.org/web/20261106060617/https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)) | "Guests who should receive notifications about the creation of the new event. The default is `externalOnly`." |
| [Notifications guide](https://developers.google.com/workspace/calendar/api/concepts/reminders) | "To send email notifications to attendees", call insert or update "and set the sendUpdates parameter to "all" or "externalOnly"." ([27 November](https://web.archive.org/web/20261127155520/https://developers.google.com/workspace/calendar/api/concepts/reminders)) | "the sendUpdates parameter defaults to "externalOnly", which sends email notifications to non-Google Calendar attendees only." |

The old guide sounds like nothing goes out unless you ask. The old reference gave `false` as the default, which isn't even one of the three allowed values: `all`, `externalOnly` and `none`.

So older answers can be wrong about this. A [Power Platform issue from January 2024](https://github.com/microsoft/PowerPlatformConnectors/issues/3185), still open, says the default is "none".

I can't tell if the behaviour changed too, or only the text. Google [announced in 2018](https://workspaceupdates.googleblog.com/2018/10/non-google-calendar-users-receive-email-updates.html) that people who don't use Google Calendar "will now always be sent an email", so my guess is that the text caught up.

## Why your test passed

You tested with one address. It could only show you one side of the split.

- **You used an Outlook address.** It gets the email. Then a customer on Google Calendar books and gets none.
- **You used a colleague's Google account.** No email, but the event shows up in their calendar, because [Google adds it directly](https://developers.google.com/workspace/calendar/api/concepts/inviting-attendees-to-events) when the organizer is a contact, a coworker or someone they've dealt with before. It does the same for anyone if the guest's setting is "From everyone". Looks fine. Your customer might fit none of those.

The second one is nasty. If the customer's setting is "Only if the sender is known" and they don't know you, the event isn't added until they click a button in the invitation email. Under the default, the API docs say Google Calendar guests aren't sent that email. So they could end up with nothing at all.

*Could*, because Google's own pages don't line up here. [Calendar Help](https://support.google.com/calendar/answer/13159188?hl=en) says about that same setting: "If an event isn't added to your calendar, you get an invitation email." It doesn't mention API bookings. That's why the test plan below has a stranger's Gmail in it.

You also can't tell from the address. A company domain can run on Google Calendar, and `externalOnly` is described by calendar, not by the part after the @.

## What each route documents

^ Documented behaviour when a booking is created, in alphabetical order. Read on 26 December 2026, not tested on a live calendar.
| Route | Invite email by default? | What changes it | Where that sits |
|---|---|---|---|
| Cal.com | Yes. It ["emails a calendar invite to the hosts and guests"](https://cal.com/help/event-types/calendar-invites.md) | [Disable default confirmation emails](https://cal.com/help/event-types/disable-confirmation.md), or [guest notifications](https://cal.com/help/enterprise/guest-notification-settings.md) for an organization | Booking link, Confirmation tab. Organization settings |
| Calendly | Yes, as a calendar invitation or as an email with an event file. The help page calls the first ["most common"](https://calendly.com/help/calendly-scheduling-notifications), the API docs say the default is [`email`](https://developer.calendly.com/docs/api-guides/event-type-notifications.md) | Switch the type. Neither can be turned off | Event type, Notifications and automations. `confirmation_type` in the API |
| Flowise, Google Calendar tool | Yes, all guests. The [source](https://github.com/FlowiseAI/Flowise/blob/main/packages/components/nodes/tools/GoogleCalendar/core.ts) defaults to `all` | Send Updates to | Additional parameters of the tool |
| Google Calendar API | [Only guests outside Google Calendar](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert) | `sendUpdates` | Query parameter, in the URL |
| Google Calendar MCP server | Yes. ["Default: ALL"](https://developers.google.com/workspace/calendar/api/v3/reference/mcp/tools_list/create_event). The same page says an unspecified level "depends on the action", so set it | `notificationLevel` | Argument of the `create_event` tool |
| LangChain, `CalendarCreateEvent` | Google's default. The [source](https://github.com/langchain-ai/langchain-google/blob/main/libs/community/langchain_google_community/calendar/create_event.py) sends no value | Nothing in the create tool. Update, move and delete do have `send_updates` | You'd have to write your own tool |
| Make, Google Calendar | I found no statement. The [app page](https://apps.make.com/google-calendar) lists the modules, not their fields | I found no statement | Look inside the module |
| Microsoft Graph | Yes, ["the server sends invitations to all attendees"](https://learn.microsoft.com/en-us/graph/api/user-post-events?view=graph-rest-1.0) | Nothing, it "can't be configured" | Nowhere |
| n8n, Google Calendar node | Google's default. The field starts empty and the [source](https://github.com/n8n-io/n8n/blob/master/packages/nodes-base/nodes/Google/Calendar/GoogleCalendar.node.ts) only passes it on when it's set | Send Updates | Additional Fields |
| Power Automate, Google Calendar | I found no statement. The [connector page](https://learn.microsoft.com/en-us/connectors/googlecalendar/) lists an attendees field and no notification field | I found nothing | I found nothing |
| Power Automate, Office 365 Outlook | I found no statement for [Create event (V4)](https://learn.microsoft.com/en-us/connectors/office365/). Graph's rule may apply, but the page doesn't say so | I found nothing | I found nothing |
| Zapier, Google Calendar | Depends on the action. Quick Add: ["no invitation is sent"](https://help.zapier.com/hc/en-us/articles/8495964746381-Common-Problems-with-Google-Calendar). For an invitation, the same page points to Create Detailed Event | The action you pick. I found no notification field [listed](https://zapier.com/apps/google-calendar/integrations) for either | The action step |

Two rows deserve a second look.

**Google against Google.** The plain API defaults to `externalOnly`, Google's own MCP server to `ALL`. Try the idea in a chat over MCP, rebuild it on the API, and by the docs your Google guests stop getting emails. Also, `notificationLevel` is a tool argument, so the model can fill it in. Pin it in code if you can.

This matters more soon. Google says that from 1 February 2027 external AI agents [must use its Workspace MCP servers or its command-line tool](https://developers.google.com/workspace/tools-safety) to get at Workspace data. "Internal agentic use cases" can stay on the REST API. I can't tell you which one yours is. If it's external, the setting to check becomes `notificationLevel`.

**Cal.diy on purpose.** That's the open source fork of Cal.com, so the hosted product may differ. Its [source](https://github.com/calcom/cal.diy/blob/main/packages/app-store/googlecalendar/lib/CalendarService.ts) writes to Google with `sendUpdates: "none"`, and its [booking email](https://github.com/calcom/cal.diy/blob/main/packages/emails/templates/attendee-scheduled-email.ts) carries the calendar file. That's fine too. Someone has to send the email, just decide who.

## The fix, and four things that look like a fix

```text what the request should look like
POST https://www.googleapis.com/calendar/v3/calendars/primary/events?sendUpdates=all

{"summary": "Demo call",
 "start": {...}, "end": {...},
 "attendees": [{"email": "customer@example.com"}]}
```

Don't count on these:

- **`sendUpdates` in the JSON body.** It's documented as a query parameter.
- **`sendNotifications=true`.** Google marks it "Deprecated. Please use sendUpdates instead." I didn't test what it still does.
- **The customer's email in the description.** That's a note to yourself. Without `attendees` there's no guest, so there's nobody to invite. An agent can end up doing this when its tool has no guest field.
- **`events.import`.** It puts a copy in a calendar. Google says the attendee ["doesn't receive an invitation email"](https://developers.google.com/workspace/calendar/api/concepts/inviting-attendees-to-events).

### If you use a service account

The reference has one line on it: "Service accounts need to use domain-wide delegation of authority to populate the attendee list." So a bot account on its own can't add guests. Either a Workspace admin grants the delegation, or your agent signs in as a real user. Google's admin help says to [avoid delegation if you can](https://support.google.com/a/answer/14437356).

Watch what your agent does when adding guests fails. If it retries without `attendees`, the booking works and the customer never hears about it.

## Moved and cancelled meetings need it too

`sendUpdates` belongs to one request. [Update](https://developers.google.com/workspace/calendar/api/v3/reference/events/update), [patch](https://developers.google.com/workspace/calendar/api/v3/reference/events/patch) and [delete](https://developers.google.com/workspace/calendar/api/v3/reference/events/delete) each have their own, with the same `externalOnly` default. Fix only the booking call, and a cancelled customer on Google Calendar gets no email about it.

- **Google, patch:** array fields "overwrite the existing arrays". Patch in one new guest and the others are gone.
- **Google MCP server:** update and delete also say "Default: ALL".
- **Microsoft Graph:** deleting from the organizer's calendar [sends a cancellation](https://learn.microsoft.com/en-us/graph/api/event-delete?view=graph-rest-1.0). If an update only touches `attendees`, [only the changed ones hear about it](https://learn.microsoft.com/en-us/graph/api/event-update?view=graph-rest-1.0).
- **Power Automate, Outlook:** with Update event (V4), if you're the organizer, ["all the attendees will receive meeting updates"](https://learn.microsoft.com/en-us/connectors/office365/).
- **Flowise:** create and update default to `all`. The delete tool has no such setting in the source, so it gets Google's default.
- **Zapier:** Update Event has Notify Attendees, "Enabled by default". Delete Event has the field too, but I found no default for it.
- **Calendly:** a calendar invitation follows changes. The email version is "a static file".
- **Cal.com:** Cancel event notifies everyone. Delete booking works ["without notifying attendees"](https://cal.com/help/bookings/manage-a-booking.md).

## It arrived, but not in the calendar

Sometimes the email is there and the calendar is empty. That's the "Unknown sender" case. [Calendly describes it](https://calendly.com/help/how-to-allow-google-calendar-invitations-from-unknown-senders) for first-time bookings: a grey banner, and the person has to click "I know the sender" and then Yes.

You can't switch that off from your side, unless they give you write access to their calendar. What Google suggests:

- Tell people to look for the email and answer Yes right after booking.
- Or ask them to add your sending address to their contacts first.
- Don't invite from something generic like `invitation@`.

Setting the guest's `responseStatus` to accepted yourself doesn't help. Google says it "doesn't automatically add the event to the guests' calendars".

So the agent shouldn't say "you're all set". Better: "You're booked for Tuesday at 3. The invitation comes from ana@example.com. Please press Yes in it, otherwise it might not show up in your calendar."

## Check the request your agent really sends

[calendar_invite_check.py](/notes/calendar_invite_check.py) reads one saved Google Calendar request and tells you who gets left out. One file, standard library only, never contacts Google.

```bash one saved request, or a stand-in server
python3 calendar_invite_check.py check request.json
python3 calendar_invite_check.py serve --port 8765
```

The file needs `method`, `url` and `body`. If your client lets you change the base URL, point it at the stand-in instead. It listens on 127.0.0.1, answers with a fake event and prints what it got. It only knows requests that write an event, so an availability check gets an error.

```text demo output, made-up requests
the usual one: events.insert, guests: 2 (1 on gmail.com, 1 the address doesn't tell), flagged: 1
  NOT_SET: no sendUpdates in the URL. Documented default: externalOnly, so guests on Google Calendar get no email
in the body: events.insert, guests: 2 (1 on gmail.com, 1 the address doesn't tell), flagged: 2
  WRONG_PLACE: the notification setting is in the JSON body. It's a query parameter, so it belongs in the URL
  NOT_SET: no sendUpdates in the URL. Documented default: externalOnly, so guests on Google Calendar get no email
email in the notes: events.insert, guests: 0, flagged: 1
  NO_GUESTS: no attendees, so there is nobody to invite. There is an email address in the event text, which invites nobody
cancellation: events.delete, guests: not in this request, flagged: 1
  NOT_SET: no sendUpdates in the URL. Documented default: externalOnly, so guests on Google Calendar get no email
asks for everyone: events.insert, guests: 2 (1 on gmail.com, 1 the address doesn't tell), flagged: 0
  asks Google to email all guests
```

The [tests](/notes/calendar_invite_check_test.py) pass on Python 3.9 and 3.15. A clean result means the request asks for the emails. It can't tell you they arrived.

## The four-address test

Use four inboxes you own. Book through the agent, not by hand in the calendar.

^ What the docs lead me to expect from the Google Calendar API. Fill in what you really see.
| Test address | With no sendUpdates | With sendUpdates=all |
|---|---|---|
| Gmail that knows your sending address | No email. Event appears in the calendar | Email, and the event appears |
| Fresh Gmail, never in contact, set to "Only if the sender is known" | Unclear, Google's pages disagree | Email. In the calendar only after they respond |
| Company address on Google Workspace | Like the Gmail rows, even though it looks external | Email |
| Outlook.com or Microsoft 365 address | Email | Email |

1. Book one meeting per address through the agent.
2. Check the inbox, the spam folder and the calendar. Write down all three.
3. Have the agent move each meeting by an hour. Check again.
4. Have it cancel each one. Check again.
5. Repeat after you change the calendar tool, the connector or the sending account.

That's twelve checks. While you're there, make sure [the hour is right](/notes/ai-booking-agent-wrong-hour-timezone-clock-change) as well.

## Quick answers

### Does the Google Calendar API send invites by default?

Partly. Google's reference, updated on 4 December 2026, says the default for `sendUpdates` is `externalOnly`, so only guests who don't use Google Calendar are notified. Set `sendUpdates=all` to notify everyone.

### Why is the event in the guest's calendar but there's no email?

That fits a guest on Google Calendar who already knows the sender, or whose setting is "From everyone". Google adds the event directly, and under the default it sends that guest no email.

### Can I stop Microsoft Graph from sending invitations?

Not when the event has attendees. Microsoft says the server sends invitations to all of them and that it can't be configured. Leave the attendees out and there's nobody to invite.

### Should I use sendUpdates=none and send my own email?

You can, Cal.diy (the open source fork of Cal.com) does it. But Google warns that `none` can lead to "events not syncing to external calendars or events being lost altogether for some users". If you do it, your email has to carry the calendar file, and so does every change and cancellation.

## Sources

- [Google Calendar API: Events: insert (updated 4 December 2026)](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)
- [Google Calendar API: Events: update (updated 4 December 2026)](https://developers.google.com/workspace/calendar/api/v3/reference/events/update)
- [Google Calendar API: Events: patch (updated 4 December 2026)](https://developers.google.com/workspace/calendar/api/v3/reference/events/patch)
- [Google Calendar API: Events: delete (updated 4 December 2026)](https://developers.google.com/workspace/calendar/api/v3/reference/events/delete)
- [Google Calendar API: Reminders and notifications (updated 4 December 2026)](https://developers.google.com/workspace/calendar/api/concepts/reminders)
- [Google Calendar API: Invite users to an event (updated 3 September 2026)](https://developers.google.com/workspace/calendar/api/concepts/inviting-attendees-to-events)
- [Google Calendar MCP server: create_event](https://developers.google.com/workspace/calendar/api/v3/reference/mcp/tools_list/create_event)
- [Google Workspace: model for agent tools and APIs (updated 9 December 2026)](https://developers.google.com/workspace/tools-safety)
- [Archived insert reference, 6 November 2026](https://web.archive.org/web/20261106060617/https://developers.google.com/workspace/calendar/api/v3/reference/events/insert)
- [Archived notifications guide, 27 November 2026](https://web.archive.org/web/20261127155520/https://developers.google.com/workspace/calendar/api/concepts/reminders)
- [Google Calendar Help: Manage invitations](https://support.google.com/calendar/answer/13159188?hl=en)
- [Google Workspace Admin Help: Domain-wide delegation best practices](https://support.google.com/a/answer/14437356)
- [Google Workspace Updates, October 2018](https://workspaceupdates.googleblog.com/2018/10/non-google-calendar-users-receive-email-updates.html)
- [Microsoft Graph: Create event (updated 3 August 2026)](https://learn.microsoft.com/en-us/graph/api/user-post-events?view=graph-rest-1.0)
- [Microsoft Graph: Update event](https://learn.microsoft.com/en-us/graph/api/event-update?view=graph-rest-1.0)
- [Microsoft Graph: Delete event](https://learn.microsoft.com/en-us/graph/api/event-delete?view=graph-rest-1.0)
- [Microsoft connectors: Google Calendar](https://learn.microsoft.com/en-us/connectors/googlecalendar/)
- [Microsoft connectors: Office 365 Outlook](https://learn.microsoft.com/en-us/connectors/office365/)
- [PowerPlatformConnectors issue 3185](https://github.com/microsoft/PowerPlatformConnectors/issues/3185)
- [n8n source: Google Calendar node](https://github.com/n8n-io/n8n/blob/master/packages/nodes-base/nodes/Google/Calendar/GoogleCalendar.node.ts)
- [Make: Google Calendar app](https://apps.make.com/google-calendar)
- [Zapier: Common problems with Google Calendar](https://help.zapier.com/hc/en-us/articles/8495964746381-Common-Problems-with-Google-Calendar)
- [Zapier: Google Calendar actions and fields](https://zapier.com/apps/google-calendar/integrations)
- [Cal.com: Calendar invites](https://cal.com/help/event-types/calendar-invites.md)
- [Cal.com: Disable confirmation email](https://cal.com/help/event-types/disable-confirmation.md)
- [Cal.com: Guest notification settings](https://cal.com/help/enterprise/guest-notification-settings.md)
- [Cal.com: Manage a booking](https://cal.com/help/bookings/manage-a-booking.md)
- [Cal.diy source: CalendarService.ts](https://github.com/calcom/cal.diy/blob/main/packages/app-store/googlecalendar/lib/CalendarService.ts)
- [Cal.diy source: attendee-scheduled-email.ts](https://github.com/calcom/cal.diy/blob/main/packages/emails/templates/attendee-scheduled-email.ts)
- [Calendly: Scheduling notifications (updated 17 September 2026)](https://calendly.com/help/calendly-scheduling-notifications)
- [Calendly API: Event type notifications](https://developer.calendly.com/docs/api-guides/event-type-notifications.md)
- [Calendly: Invitations from unknown senders (updated 1 September 2026)](https://calendly.com/help/how-to-allow-google-calendar-invitations-from-unknown-senders)
- [Flowise source: Google Calendar tool](https://github.com/FlowiseAI/Flowise/blob/main/packages/components/nodes/tools/GoogleCalendar/core.ts)
- [LangChain source: Google Calendar create tool](https://github.com/langchain-ai/langchain-google/blob/main/libs/community/langchain_google_community/calendar/create_event.py)
