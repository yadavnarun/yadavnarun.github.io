---
name: Which second did the call die?
kind: Debugging
short: A lookup table from the second a voice call dropped to the timer that probably did it, each row read in a spec, a docs page or source code.
metaTitle: Voice Agent Call Drops After 30, 32 or 60 Seconds: Why
metaDesc: Look up the second your voice agent's call died: 15, 30, 32, 60, 300, 600, 932 and more. Each timer has a primary source, plus a script to rank them.
h1: Voice agent call drops after exactly 15, 30, 32 or 60 seconds: find the timer
published: 2026-12-25
updated: 2026-12-25
order: 20
group: Engineering
services: voice-ai-agents, architecture-review
related: phone-audio-sounds-wrong-voice-agent, voice-agent-rollback-calls-in-progress, voice-agent-latency-wrong-span, voice-agent-stops-hearing-caller-silent-websocket
---

A call that dies 32 seconds after the answer usually means the side that picked up never got the SIP ACK. 30 seconds with no audio is LiveKit's media timeout, or 15 once audio has flowed. 60 seconds without audio matches the timeout at Plivo or Twilio. Exactly 10 minutes is the default maximum on Vapi and ElevenLabs. Some clocks start at the answer and others at the last packet, so check that first.

I read every row below in a spec, a docs page or source code on 24 December 2026. I haven't tested any of them on a live phone line. They're defaults, so yours may be set differently.

## Timers that end the call

^ Sorted by seconds. "Answer" means the 200 OK, when the call was picked up.
| Seconds | Clock starts at | Timer | Who ends it, or what it leaves behind |
|---|---|---|---|
| 15 | Last audio packet | [LiveKit SIP media timeout](https://docs.livekit.io/reference/telephony/troubleshooting/), same value [in v1.30.0](https://github.com/livekit/sip/blob/v1.30.0/pkg/sip/media_port.go#L47-L48) | LiveKit, with a `media timeout` error |
| 30 | Answer, if no audio ever came | [LiveKit SIP media timeout](https://docs.livekit.io/reference/telephony/troubleshooting/), the longer first wait | LiveKit, same error |
| 32 | Answer | No ACK for the 200 OK, [RFC 3261, 13.3.1.4](https://www.rfc-editor.org/rfc/rfc3261#section-13.3.1.4): 64 × T1, and T1 is 500 ms | The side that answered sends a BYE |
| 60 | Audio stops | [Plivo media timeout](https://docs.plivo.com/docs/voice/troubleshooting/hangup-causes) | Plivo, cause `Media Timeout` |
| 60 | Audio stops (my reading) | [Twilio RTP timeout](https://www.twilio.com/docs/voice/limitations-and-edge-cases) (page dated 1 October 2026). 62 on SIP public edges | Page doesn't say what it logs. Media Streams has [warning 31953](https://www.twilio.com/docs/api/errors/31953) for an RTP timeout, with no seconds given |
| 300 | Audio stops | [FreeSWITCH sample profile](https://github.com/signalwire/freeswitch/blob/v1.11.5/conf/vanilla/sip_profiles/internal.xml#L307-L308), v1.11.5. 1800 on hold | FreeSWITCH |
| 300 | Nobody speaking | [Pipecat idle timeout](https://github.com/pipecat-ai/pipecat/blob/v1.19.0/src/pipecat/pipeline/worker.py#L105), v1.19.0 | Your bot cancels its own pipeline |
| 600 | Start of conversation | [ElevenLabs `max_duration_seconds`](https://elevenlabs.io/docs/api-reference/agents/create) | ElevenLabs |
| 600 | User goes silent | [Retell `end_call_after_silence_ms`](https://docs.retellai.com/api-references/create-agent) | Retell, reason [`inactivity`](https://docs.retellai.com/reliability/debug-call-disconnect) |
| 600 | Start of call | [Vapi `maxDurationSeconds`](https://docs.vapi.ai/documentation/assistants/conversation-behavior/call-timeout-settings). [Workflows](https://docs.vapi.ai/api-reference/assistants/create) get 1800 | Vapi, reason `exceeded-max-duration` |
| 900 | Answer | SIP session refresh refused, [RFC 4028](https://www.rfc-editor.org/rfc/rfc4028#section-10) with 1800 | The side that sent the refresh |
| 932 | Answer | Same refresh, never answered | The side that sent the refresh |
| 1768 | Answer | Same timer, no refresh ever arrived | The side that was waiting for it |
| 3600 | Start of call | [Retell `max_call_duration_ms`](https://docs.retellai.com/api-references/create-agent) | Retell, reason [`max_duration_reached`](https://docs.retellai.com/reliability/debug-call-disconnect) |
| 7200 | Connected | [OpenAI GPT-Live over SIP](https://developers.openai.com/api/docs/guides/voice-sip) | OpenAI. The limit can't be set when you create the session |
| 7200 | Answer | [Vonage `length_timer`](https://developer.vonage.com/en/api/voice) | Vonage |
| 14400 | Answer | [Plivo call duration](https://docs.plivo.com/docs/voice/concepts/account-limits) | Plivo |
| 14400 | Answer | [Telnyx `time_limit_secs`](https://developers.telnyx.com/api-reference/call-commands/dial) | Telnyx, cause `time_limit` |
| 14400 | Not stated | [Twilio call duration](https://www.twilio.com/docs/voice/limitations-and-edge-cases) | Twilio |
| 86400 | Start of call | [LiveKit SIP cap](https://github.com/livekit/sip/blob/v1.30.0/pkg/sip/participant.go#L81), v1.30.0 | LiveKit |

## Timers that cut something under the call

These close a WebSocket or a stream, and the phone leg may outlive it. On Twilio, when your server closes a two-way stream, Twilio [carries on with the TwiML after `<Connect>`](https://www.twilio.com/docs/voice/media-streams/websocket-messages), or calls your `action` URL if you set one. With nothing left to run, I'd expect the call to end. Look for [error 31921](https://www.twilio.com/docs/api/errors/31921) around that time.

^ Sorted by seconds.
| Seconds | Clock starts at | What closes |
|---|---|---|
| About 12 | Last frame you sent | [Deepgram `/v1/listen`](https://developers.deepgram.com/docs/audio-keep-alive), error `NET-0001`. About 30 without audio if you only send pings. The agent goes deaf |
| 60 | Last data either way | [AWS load balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html) (ALB) in front of your WebSocket |
| 60 | Last data from your server | [nginx](https://nginx.org/en/docs/http/websocket.html) in front of your WebSocket |
| 120 | Last client message | [Gemini Live](https://ai.google.dev/gemini-api/docs/live-api/session-management), close code `1008`, no warning first |
| 300 | Request start | [Cloud Run](https://docs.cloud.google.com/run/docs/triggering/websockets) default request timeout, which covers WebSockets |
| 300 | Stream start | [Google Speech-to-Text](https://docs.cloud.google.com/speech-to-text/docs/quotas) streaming limit |
| 480 | Stream start | [Amazon Nova 2 Sonic](https://docs.aws.amazon.com/nova/latest/nova2-userguide/sonic-getting-started.html) connection limit |
| 600 | Last data | [API Gateway WebSocket](https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-execution-service-websocket-limits-table.html) idle timeout. 7200 in total |
| About 600 | Connection start | [Gemini Live](https://ai.google.dev/gemini-api/docs/live-api/session-management) on earlier conversational models. About 3600 on `gemini-live-1` and `gemini-4-live` |
| 900 | Session start | [Gemini Live](https://ai.google.dev/gemini-api/docs/live-api/session-management) audio-only, if context compression is off |
| 3600 | Session start | [Azure](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/realtime-audio) and [OpenAI](https://developers.openai.com/api/docs/guides/realtime-conversations) Realtime |
| 3600 | Stream start | [Exotel AgentStream](https://docs.exotel.com/exotel-agentstream/advanced), "check limits based on plan" |

The two 60-second proxies behave differently. The load balancer counts data in both directions, so the caller's audio keeps it happy. nginx only counts what your server sends. If your bot listens quietly to a caller for a full minute and sends nothing, nginx can close a perfectly healthy call. That's my reading of the docs. Send WebSocket pings from your server, or raise `proxy_read_timeout`.

## Work out when the clock started

A timer that starts at the answer kills every call at the same second. A timer that starts at silence kills them all over the place, so the total call length looks random and nobody suspects a timer.

```diagram Same 15 second timer, two very different call lengths
answer        last audio packet       drop
|--- 7 s -----|------- 15 s ---------|           call lasted 22 s
|------------ 83 s -------|-- 15 s --|           call lasted 98 s
```

So take three times from your logs or packet capture: the 200 OK, the last audio packet you received, and the BYE. Write down who sent the BYE too.

## The script

[call-drop-timers.py](/notes/call-drop-timers.py) does the subtraction and ranks the rows. Standard library, no network. It skips Deepgram's 12 seconds, which cuts the transcription and not the call, FreeSWITCH's 1800 on hold, and FreePBX's 30 (see the end). The times below are made up.

```bash one call, 32.4 seconds long
$ python3 call-drop-timers.py 2026-12-24T10:00:00Z 2026-12-24T10:00:32.4Z
1 call(s), lasted 32.4 to 32.4 s after the answer
  1/1 calls     32 s from answer    +0.4 s  SIP: the answering side never got the ACK (RFC 3261, 64*T1)
  1/1 calls     30 s from answer    +2.4 s  LiveKit SIP media timeout: no RTP since the call connected
```

Give it a CSV and it looks for one timer that explains all the calls. These four lasted between 22 and 98 seconds:

```bash calls.csv has connect,end,last_audio
$ python3 call-drop-timers.py calls.csv
4 call(s), lasted 22.4 to 97.9 s after the answer
  4/4 calls     15 s from silence   +0.2 s  LiveKit SIP media_timeout: no RTP since the last packet
```

Don't trust a match on a single short call. I had the script count how much of the clock sits within 3 seconds of some row, as if every timer started at the answer:

```bars Share of random hangup times within 3 seconds of a row
5 to 60 s | 31 | 31%
60 to 300 s | 5 | 5%
300 to 900 s | 3 | 3%
900 to 3600 s | 1 | 1%
```

About a third of random hangups in the first minute would "match" something. Past five minutes a match means a lot more. For short calls, bring several.

## The SIP numbers people find confusing

**32 seconds.** The side that answered sends a 200 OK and repeats it until an ACK comes back. After 64 × T1 it [should end the session with a BYE](https://www.rfc-editor.org/rfc/rfc3261#section-13.3.1.4). Audio can work fine the whole time, which is why it feels so weird. In [one LiveKit thread](https://community.livekit.io/t/call-ending-after-33-seconds-automatically-urgent/483), outbound calls died at 33 seconds and the diagnosis was a private IP in the telco's Contact header. The ACK went to an address nobody could reach. Check the Contact header in the 200 OK first.

**900, 932 and 1768 seconds.** These come from the SIP session timer. RFC 4028 recommends an interval of 1800 seconds, and that's also the maximum in [Asterisk's default config](https://github.com/asterisk/asterisk/blob/23.2.0/configs/samples/pjsip.conf.sample#L735) (23.2.0). The arithmetic is mine:

- The refresh is recommended at half time, so 900. A 408 or 481 reply means a BYE right away.
- If nobody replies, the request times out after another 32 seconds. That's 932.
- The other side is told to hang up a bit early: 32 seconds or a third of the interval before the end, whichever is less. That's 1768, and [pjproject 2.16](https://github.com/pjsip/pjproject/blob/2.16/pjsip/src/pjsip-ua/sip_timer.c#L519-L525) does exactly this sum.

Each refresh that works restarts the count, so 1800 or 1832 can be the second refresh failing. With the smallest allowed interval, 90 seconds, the numbers become 45, 77 and 60. Yes, another 60. Read `Session-Expires` in your trace and pass it as `--session-expires`.

Twilio's SIP trunking page says it [doesn't support session timers](https://www.twilio.com/docs/sip-trunking/troubleshooting) and removes the `Supported: Timer` header.

## If nobody picked up

Then it's a ringing timer, and you count from the INVITE:

- **30 seconds:** default for [Telnyx `timeout_secs`](https://developers.telnyx.com/api-reference/call-commands/dial) and [Twilio `<Dial>`](https://www.twilio.com/docs/voice/twiml/dial).
- **32 seconds:** the other side sent [no response at all](https://www.rfc-editor.org/rfc/rfc3261#section-17.1.1.2) to your INVITE.
- **180 seconds:** ringing limit for [OpenAI GPT-Live over SIP](https://developers.openai.com/api/docs/guides/voice-sip), and the default in [LiveKit SIP v1.30.0](https://github.com/livekit/sip/blob/v1.30.0/pkg/sip/participant.go#L87). For calls you place, LiveKit's API docs give `ringing_timeout` [an upper limit of 80](https://docs.livekit.io/reference/telephony/sip-api/).

## Prove it before you fix it

1. Pick the top suspect and set it to an odd number, like 47 seconds.
2. Call again and do the same thing as before.
3. If the drop moves to 47, that's your timer. If it stays, go to the next row.

For LiveKit's 15-second row that's `media_timeout: "47s"` on the trunk, the dispatch rule or the single call. In the code it doesn't touch the 30-second first wait. That one is `media_timeout_initial` in the config of a self-hosted server. If the timer belongs to a carrier and you can't change it, a packet capture showing who sent the BYE is the next best thing.

Raising the number is only a fix when the timer is wrong. If audio really stopped, or the ACK really got lost, a longer timeout just gives the caller more silence. LiveKit's docs say some trunks [send no RTP while the caller is quiet](https://docs.livekit.io/reference/telephony/troubleshooting/). There, ask the provider for comfort noise or raise the timeout.

## What I left out

- **LiveKit without an ACK.** It doesn't wait 32 seconds on calls it answers. Reading v1.30.0, I get 6 to 8 seconds if no audio comes either, and no hangup for that reason if audio does. But [issue 988](https://github.com/livekit/sip/issues/988) reports about 30 seconds on v1.23.0, where the code I read looks the same. I can't explain that, so it isn't a row.
- **OpenAI SIP at 30.16 seconds.** There's [one detailed report](https://community.openai.com/t/realtime-api-over-sip-calls-always-terminated-at-30-16s-sideband-websocket-never-receives-a-single-event/1393596) and I saw no cause given.
- **RTP timeouts at Exotel and Telnyx.** I didn't find a stated default. Exotel's [TLS guide](https://docs.exotel.com/dynamic-sip-trunking/exotel-sip-trunking-tls-india) does list "Call drops in 30s" with "RTP timeout or NAT" as the cause, but doesn't say whose timeout.
- **Vapi silence timeout.** The setting exists, but the docs say the schema gives no default. Look at your own assistant, and for `silence-timed-out` as the end reason.
- **Asterisk `rtp_timeout`.** Off by default in plain Asterisk. FreePBX 17 is different: it [defaults to 30](https://github.com/FreePBX/sipsettings/blob/release/17.0/Sipsettings.class.php#L636), 300 on hold, and [writes that into PJSIP endpoints](https://github.com/FreePBX/core/blob/release/17.0/functions.inc/drivers/PJSip.class.php#L1350) that don't set their own. The log says "lack of audio RTP activity".
- **WebRTC's 30 seconds.** [RFC 7675](https://www.rfc-editor.org/rfc/rfc7675#section-5.1) makes a browser leg stop sending media 30 seconds after the last valid check. It doesn't say the call ends.

Load balancers, firewalls and carriers in the middle have their own timers, and I can't see yours. If nothing here fits, the call probably wasn't killed by a default. Look for a crash, a deploy, or the model calling your hangup tool.

## Sources

- [RFC 3261: SIP](https://www.rfc-editor.org/rfc/rfc3261)
- [RFC 4028: SIP session timers](https://www.rfc-editor.org/rfc/rfc4028)
- [RFC 7675: WebRTC consent freshness](https://www.rfc-editor.org/rfc/rfc7675)
- [LiveKit: telephony troubleshooting](https://docs.livekit.io/reference/telephony/troubleshooting/)
- [livekit/sip v1.30.0 source](https://github.com/livekit/sip/tree/v1.30.0/pkg/sip)
- [Twilio: voice limitations and edge cases](https://www.twilio.com/docs/voice/limitations-and-edge-cases)
- [Twilio: Media Streams WebSocket messages](https://www.twilio.com/docs/voice/media-streams/websocket-messages)
- [Twilio: SIP trunking troubleshooting](https://www.twilio.com/docs/sip-trunking/troubleshooting)
- [Vapi: call timeout settings](https://docs.vapi.ai/documentation/assistants/conversation-behavior/call-timeout-settings)
- [Plivo: hangup causes](https://docs.plivo.com/docs/voice/troubleshooting/hangup-causes)
- [Retell: create agent](https://docs.retellai.com/api-references/create-agent)
- [Telnyx: dial](https://developers.telnyx.com/api-reference/call-commands/dial)
- [Gemini Live: session management](https://ai.google.dev/gemini-api/docs/live-api/session-management)
- [OpenAI: telephony and SIP](https://developers.openai.com/api/docs/guides/voice-sip)
- [pjproject 2.16: sip_timer.c](https://github.com/pjsip/pjproject/blob/2.16/pjsip/src/pjsip-ua/sip_timer.c)
