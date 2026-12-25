---
name: Rolling back a voice agent mid-call
kind: Checklist
short: A rollback protects the next caller. The ones already on the line are a separate job. What eight platforms document, and a one-page runbook.
metaTitle: Voice Agent Rollback: What Happens to Calls in Progress
metaDesc: What eight voice AI platforms document about live calls during a rollback, what a rollback leaves behind, a drain simulation and a one-page runbook.
h1: You rolled back the voice agent. Who is still talking to the bad one?
published: 2026-12-26
updated: 2026-12-26
order: 25
group: Engineering
services: voice-ai-agents, architecture-review, ai-automation
related: voice-agent-call-drops-after-exact-seconds, ai-agent-handover-what-can-be-transferred, ai-voice-agent-card-payments, ai-voice-agent-uptime-sla-what-vendors-commit-to, ai-agent-rollout-how-long-at-5-percent, ai-phone-agent-how-many-simultaneous-calls-buffer
---

Plan for calls already in progress to stay on the bad version until they end. Cartesia, Lyzr and Salesforce say so outright, Retell and Vapi say it about a closely related change, and LiveKit Cloud gives old instances up to an hour to finish. For Bland and ElevenLabs I found no statement either way. A rollback protects the next caller. People already on the line need a second move: transfer them, end the call, or block the harmful tool.

## What the docs say about live calls

I read these on 24 December 2026. I have no test account on any of them and ran none of this, so it's what they document, plus one vendor's own published test.

^ Live calls during a rollback, as documented. Alphabetical, checked 24 December 2026
| Platform | How you go back | Calls already in progress |
|---|---|---|
| Bland | [Rollback](https://docs.bland.ai/api-v2/post/agents-id-rollback) points production at an earlier deployed version | Not documented on the rollback or environments pages. Numbers "begin answering with the restored version" |
| Cartesia | [Send the old config again](https://docs.cartesia.ai/agents/configuration#versions), which makes a new version | "A call already in progress stays on the version selected when it started" |
| ElevenLabs | [Move traffic](https://elevenlabs.io/docs/eleven-agents/operate/versioning) to another branch. That page describes no restore button | Not documented there. The guardrails guide says saved changes apply ["immediately for new conversations"](https://elevenlabs.io/docs/eleven-agents/best-practices/guardrails) |
| LiveKit Cloud | [`lk agent rollback`](https://docs.livekit.io/deploy/agents/managing-deployments/), on paid plans | Same rolling process as a deploy: old instances get up to 1 hour to complete active sessions |
| Lyzr | [Activate](https://docs.lyzr.ai/enterprise/api/voice/activate-version) an older version | Activating a version "will not disrupt or alter any ongoing voice calls" |
| Retell | [Move the environment tag](https://docs.retellai.com/agent/version) back | Not on the versions page. The [Update Voice Agent](https://docs.retellai.com/api-references/update-agent) reference says "calls in progress keep the old settings" |
| Salesforce Agentforce | Activate the previous version | [Their own test](https://www.salesforce.com/blog/live-voice-agent-deploy-tips/): the call stayed on the version it started with |
| Vapi | [Restore](https://docs.vapi.ai/assistants/versioning/versioning-assistants) an old version as a new one, or change the traffic split | Not on the restore page. The [traffic splitting](https://docs.vapi.ai/assistants/versioning/traffic-splitting) page says "calls already in progress never switch versions" |

"Not documented" means I didn't find it. The platform may well do something sensible and never have written it down.

Look at Retell and Vapi. The answer exists, one page over from where you'd look during an incident, and it's written about a neighbouring feature. Retell's sentence is about editing an agent's own settings, like voice and language. It says nothing about moving a tag, and the pages for updating the [prompt](https://docs.retellai.com/api-references/update-retell-llm) or [flow](https://docs.retellai.com/api-references/update-conversation-flow) don't say what happens to calls in progress. Vapi's is about splits, while its [versioning overview](https://docs.vapi.ai/assistants/versioning) says the current version is "the configuration used by live calls", which you could read the other way. I'd expect a rollback to work the same way, but that's my inference, so make one test call and find out.

The Salesforce post from 9 December is the only real test I found. They also timed it: after activating the old version, new sessions started on it after about 30 seconds. So even new callers can get the bad version for a moment.

## What a rollback leaves behind

A version is a snapshot of some things. The rest stays as you left it, and that's how you get a rollback that worked on screen and changed nothing for the caller.

^ Things the docs say don't follow the version. Checked 24 December 2026
| Platform | Still in its current state after you go back |
|---|---|
| Bland | [Environment variables](https://docs.bland.ai/agents/environments). A rollback isn't checked for missing ones, and a missing value fails the call before it starts |
| Cartesia | Tools and voices, stored by ID. Also an active [traffic allocation](https://docs.cartesia.ai/line/evaluations/ab-testing): a newly created version gets no calls until you update it |
| ElevenLabs | [Tool definitions](https://elevenlabs.io/docs/eleven-agents/operate/versioning), stored by ID. Editing one changes every version that uses it. Per-agent settings like call limits are shared too |
| LiveKit Cloud | [Secrets](https://docs.livekit.io/deploy/agents/secrets/) are updated with their own command. I found nothing on whether a rollback restores old ones |
| Retell | Numbers [assigned directly to a version](https://docs.retellai.com/agent/version) ignore tag moves. [Shared subflows](https://docs.retellai.com/api-references/update-conversation-flow-component) have no versions, so an edit reaches published agents at once |
| Salesforce Agentforce | [Apex classes and flows](https://www.salesforce.com/blog/live-voice-agent-deploy-tips/). They go live at once for every version, including calls in progress |
| Vapi | Tools set to [Latest](https://docs.vapi.ai/assistants/versioning/versioning-with-assistants-and-tools) stay on the newest version. Under an explicit split, a newly published fix gets no calls until you change the split |

For Lyzr I only read the activation page, and it doesn't list exceptions.

The phone number is the one I'd check first. In [a Retell community thread](https://community.retellai.com/t/outbound-api-calls-not-using-updated-prompt/3185) from June 2026, someone kept republishing and every outbound call kept using the old prompt. Staff found the number pinned to version 81 while the agent was on 99. That was a release that never arrived. Pin a number to the bad version and you get the same thing in reverse. ElevenLabs numbers can [name a branch](https://elevenlabs.io/docs/eleven-agents/api-reference/phone-numbers/update) too, so check those as well.

## Drain or hard stop, with numbers

Letting live calls finish is called draining. The opposite is cutting everybody off. I simulated both: 100 calls an hour arriving at random, uneven call lengths, 4,000 rollbacks. The traffic is made up.

^ rollback-drain-sim.py: every live call is allowed to finish
| Average call | Live at rollback | Minutes left, per call | Total minutes with the bad agent | Last one ends, median | Last one ends, p95 |
|---|---|---|---|---|---|
| 2 min | 3.3 | 1.9 | 6 | 3 min | 9 min |
| 5 min | 8.3 | 4.8 | 40 | 12 min | 33 min |
| 15 min | 25.0 | 14.1 | 353 | 58 min | 134 min |

You can do the live calls in your head: **live calls = calls per minute × average length.** 100 an hour is 1.67 a minute, times 5 is 8.3.

The minutes left surprised me. You'd guess a live 5-minute call is about halfway done, so 2.5 minutes left. It's 4.8, because a long call is more likely to be the one you catch. If the bug makes the agent go in circles, those calls get even longer.

The middle road is a limit. New calls go to the good version, live ones get a few minutes, then you cut or transfer the rest:

^ Same rollback, 5-minute calls, 8.3 live on average
| Limit | Calls cut off | Total minutes with the bad agent |
|---|---|---|
| Hard stop | 8.35 | 0 |
| 2 min | 5.28 | 13.5 |
| 5 min | 2.63 | 24.8 |
| 10 min | 0.99 | 33.1 |
| 60 min | 0.01 | 40.0 |

With 5-minute calls, a one-hour limit is the same as no limit. The bad agent gets its 40 minutes either way. With 15-minute calls the hour starts to matter: 46% of my simulated rollbacks still had somebody on the line after 60 minutes. LiveKit says its cloud [terminates old instances](https://livekit.com/blog/deployment-reliability-cloud) at that point, whatever they're doing.

How I'd choose:

- **Annoying bug** (odd tone, slow, asks twice): let them finish. Hanging up on eight people is worse.
- **Task fails** (can't book, loops): short limit, then transfer.
- **Harm** (wrong charge, someone else's data, dangerous advice): block the tool and transfer or end every live call now.

And find the missed phone number before you argue about limits. While new calls still reach the bad version, 100 an hour means 25 more callers in 15 minutes, three times what was live.

## How to reach the calls that are still live

^ Documented controls for a call in progress. Checked 24 December 2026
| Platform | End it | Move it | Stop new ones |
|---|---|---|---|
| Bland | [Stop one](https://docs.bland.ai/api-v1/post/calls-id-stop), or [stop all](https://docs.bland.ai/api-v1/post/calls-active-stop) on the whole account | [Transfer](https://docs.bland.ai/api-v1/post/calls-active-transfer), with no announcement to the caller | [Detach numbers](https://docs.bland.ai/api-v2/post/agents-id-inbound-detach) |
| Cartesia | [Cancel call](https://docs.cartesia.ai/api-reference/agents/calls/cancel-call) | Didn't find one for operators | [Cancel batch](https://docs.cartesia.ai/api-reference/agents/call-batches/cancel-call-batch). Calls in flight finish |
| ElevenLabs | [`end_call`](https://elevenlabs.io/docs/eleven-agents/guides/realtime-monitoring) over the monitoring socket. Enterprise only, and switched on beforehand | `transfer_to_number`, same socket. The agent must already have that tool set up | [Cancel batch](https://elevenlabs.io/docs/eleven-agents/api-reference/batch-calling/cancel) |
| LiveKit | [Delete the room](https://docs.livekit.io/intro/basics/rooms-participants-tracks/rooms/), which disconnects everyone in it | [SIP transfer](https://docs.livekit.io/telephony/features/transfers/cold/) | Didn't look |
| Retell | [Stop Call](https://docs.retellai.com/api-references/stop-call) or the dashboard | [Take over](https://docs.retellai.com/features/live-monitoring) in the browser. The agent is out for good | [Backup mode](https://docs.retellai.com/deploy/inbound-call) sends new inbound calls to a fallback number. [Pausing a campaign](https://docs.retellai.com/api-references/pause-campaign) lets calls in flight finish |
| Vapi | [`end-call`](https://docs.vapi.ai/calls/call-features) to the call's `controlUrl` | `transfer`, same URL, with a sentence first if you want | [Cancel campaign](https://docs.vapi.ai/outbound-campaigns/scheduling-and-lifecycle). Calls in progress continue |

On Cartesia, Retell and Vapi, stopping a campaign or batch doesn't touch the people already talking. Their docs say so. The ElevenLabs cancel page doesn't mention them. And except for Bland's stop-all, ending or moving works one call at a time. So the thing to have ready is a list of live call IDs with the version next to each. On Vapi, each call's record has the `controlUrl` you need, unless `controlEnabled` was off when the call started.

Check where new callers land, too. On Vapi, a number with no assistant asks your server what to do, and if that fails and there's [no fallback destination](https://docs.vapi.ai/api-reference/phone-numbers/update), the caller is hung up on with an error message.

**Your own server is the fastest lever.** If the dangerous part is a tool that calls your endpoint, refuse it there. That should reach every call on every version, because the request has to pass through you. (My reasoning, no platform doc says it.) Return a clear failure, and test what the agent says after it. A bad agent can still tell the caller "all done".

If you host LiveKit agents yourself, the time limit is yours too. In the livekit-agents 1.9.7 source the default `drain_timeout` is 3,600 seconds, and when it runs out it logs "drain timed out, forcing shutdown". Your container platform also needs [a grace period long enough for your calls](https://docs.livekit.io/deploy/custom/deployments/), or it kills the process first. On LiveKit Cloud the shorter of the two limits wins, and LiveKit says the SDK default was [30 minutes before Agents 1.6.5](https://livekit.com/blog/deployment-reliability-cloud).

## The one-page runbook

Fill it in before launch. If a line stays empty, that's the thing you'll be looking for at the worst time.

```text voice agent launch and rollback, one page
BEFORE LAUNCH
  Bad version if it goes wrong: ______   Going back to: ______
  Can roll back without asking: ______   and when they sleep: ______
  Numbers and campaigns -> version, tag or split:
    ______ -> ______        ______ -> ______
  Shared, won't roll back (tools, subflows, variables, prompts in code):
    ______   old value saved at: ______
  Human line for callers: ______         open hours: ______
  Roll back when: ______ failed calls in ______ minutes,
    or ONE wrong charge / leaked detail / missed disclosure
  Rehearsed on: ______   seconds until a new call got the old version: ______

ROLLBACK
  1. Write down the time.
  2. Harm? Refuse the tool on our server first.
  3. Move new calls: tag / restore / split / rollback command.
  4. Pause campaigns and batches.
  5. Check every number and campaign in the list above.
  6. List live calls that started on the bad version. Count: ______
       annoying    -> let them finish
       task fails  -> ______ minute limit, then transfer
       harm        -> transfer or end now
  7. Put back the shared things from the list.

PROVE IT
  [ ] New test call to EACH number. The call record shows the old version.
  [ ] Outbound test call too.
  [ ] No live call left on the bad version. Time: ______
  [ ] The tool works again on the old version.
  [ ] Bad calls saved: IDs, audio, transcripts, config.
  [ ] Callers to call back: everyone from launch to the last bad call.
```

Do the rehearsal on a test number, with a phone in your hand. Start a call, roll back while it's running, and ask the agent something only the new version knows. That one call tells you more about your setup than any "not documented" in my table. Then hang up, call again, and check the call record.

Step 7 has an order problem. Live calls on the bad version still use the shared tool, so a change that suits the old version can break them. Salesforce saw this in their test: a session on the older version failed once the action needed a new input. Either wait for the last call, or keep the tool working for both.

AssemblyAI has [a good launch runbook](https://www.assemblyai.com/blog/voice-agent-launch-runbook) from 3 December with canary steps and rollback thresholds. It keeps each call on one version for its whole life. What to do with the calls still on the bad one is the part I was missing, so that's what this page is about.

## What I didn't check

- Whether any platform does what its docs say. That needs accounts and real calls.
- I searched the public docs of Bland, ElevenLabs, Retell and Vapi for wording about calls in progress. For ElevenLabs and Vapi that was a keyword search over every page in their docs index, about 1,200. A sentence phrased in a way I didn't think of would slip through.
- The simulation has steady traffic, an instant rollback and log-normal call lengths. Real traffic has rush hours. Put your busiest hour into the script, not the daily average.
- Whether you may cut or transfer a call without an explanation depends on what it's about and where. Ask someone who knows the rules there.

[rollback-drain-sim.py](/notes/rollback-drain-sim.py) prints the numbers for your own traffic: `python3 rollback-drain-sim.py --per-hour 300 --mean 6`. Standard library only. The defaults take a few seconds, and that busier example took me about 20.

## Quick answers

### Does publishing a new voice agent version change a call that's already running?

On the platforms that document it, no: the call keeps the version or settings it started with. Shared pieces are the exception. Salesforce says changes to Apex classes and flows reach calls in progress immediately.

### How long until nobody is talking to the old version?

As long as the longest live call, unless something cuts it off. In my simulation with 5-minute calls that was 12 minutes at the median and 33 at p95. LiveKit Cloud stops waiting [after an hour](https://livekit.com/blog/deployment-reliability-cloud).

### Is there one kill switch for all live calls?

Of the six platforms whose call controls I read, only Bland documents a stop-all endpoint, and it covers the whole account. For the others I found controls for one call at a time, so you'd loop over your list of live calls.

## Sources

- [Bland: Roll Back Agent](https://docs.bland.ai/api-v2/post/agents-id-rollback)
- [Bland: Environments](https://docs.bland.ai/agents/environments)
- [Cartesia: Agent configuration, Versions](https://docs.cartesia.ai/agents/configuration#versions)
- [Cartesia: A/B testing](https://docs.cartesia.ai/line/evaluations/ab-testing)
- [ElevenLabs: Agent versioning](https://elevenlabs.io/docs/eleven-agents/operate/versioning)
- [ElevenLabs: Real-time monitoring](https://elevenlabs.io/docs/eleven-agents/guides/realtime-monitoring)
- [LiveKit: Deployment management](https://docs.livekit.io/deploy/agents/managing-deployments/)
- [LiveKit: Deployment reliability on LiveKit Cloud](https://livekit.com/blog/deployment-reliability-cloud)
- [LiveKit: Self-hosted deployments](https://docs.livekit.io/deploy/custom/deployments/)
- [Lyzr: Activate Agent Version](https://docs.lyzr.ai/enterprise/api/voice/activate-version)
- [Retell: Agent versions and tags](https://docs.retellai.com/agent/version)
- [Retell: Update Voice Agent](https://docs.retellai.com/api-references/update-agent)
- [Retell community: outbound calls not using the updated prompt](https://community.retellai.com/t/outbound-api-calls-not-using-updated-prompt/3185)
- [Salesforce: live voice agent deploy tips, 9 December 2026](https://www.salesforce.com/blog/live-voice-agent-deploy-tips/)
- [Vapi: Versioning with assistants](https://docs.vapi.ai/assistants/versioning/versioning-assistants)
- [Vapi: Traffic splitting](https://docs.vapi.ai/assistants/versioning/traffic-splitting)
- [AssemblyAI: voice agent launch runbook, 3 December 2026](https://www.assemblyai.com/blog/voice-agent-launch-runbook)
