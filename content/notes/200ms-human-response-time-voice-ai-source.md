---
name: Where the 200 ms number comes from
kind: Method
short: The 200, 300, 500 and 800 ms claims in voice AI, traced to the paper, the sample and the statistic. Plus one sentence you can safely copy.
metaTitle: The 200 ms Response Time in Voice AI: Where It Comes From
metaDesc: The 200 ms human response time is a mean of 208 ms for yes/no questions. The median was 100. Sources for the 200, 300, 500 and 800 ms claims.
h1: Do people really reply within 200 milliseconds? Where voice AI's latency numbers come from
published: 2026-12-25
updated: 2026-12-25
order: 24
group: Reference
services: voice-ai-agents
related: voice-agent-latency-wrong-span, phone-audio-sounds-wrong-voice-agent, voice-agent-call-drops-after-exact-seconds, voice-agent-end-of-turn-defaults, customer-service-ai-statistics-checked
---

The 200 ms figure comes from Stivers et al., PNAS 2009. It's a mean of 208 ms for how fast people responded to yes/no questions in informal chat, across ten languages. The median was 100 ms. Nobody in it talked to a machine. Nothing I could read backs 300 or 500 ms as a limit for voice agents. 800 ms has a real experiment near it, about people judging people.

## The four numbers, traced

^ Checked on 24 December 2026. "No source found" means I didn't find one. It doesn't prove there isn't one.
| Claim as repeated | What the closest source measured | Verdict |
|---|---|---|
| "The median is around 200ms" ([dev.to](https://dev.to/kenimo49/your-voice-agent-has-300ms-before-users-bail-the-three-latency-cliffs-that-kill-voice-ux-416c), and similar at [Picovoice](https://picovoice.ai/guide/voice-agents/voice-ux-latency-turn-taking/)) | [Stivers et al. 2009](https://pure.mpg.de/rest/items/item_66202_24/component/file_68328/content): mean 208 ms, median 100 ms, mode 0 ms. Yes/no questions only | Right number, wrong statistic |
| Under about 300 ms, "nobody notices it" ([AssemblyAI](https://www.assemblyai.com/blog/low-latency-voice-ai)). "The 300ms rule is hardwired into human conversation" ([Hamming](https://hamming.ai/blog/voice-ai-latency-whats-fast-whats-slow-how-to-fix-it)) | [Kendrick and Torreira 2015](https://eprints.whiterose.ac.uk/116177/1/Kendrick_and_Torreira_2015_.pdf): after about 300 ms, hedged replies ("yes, but", or a no with a reason) outnumber plain ones. 195 replies on phone calls | No source found for it as a limit on voice AI |
| "When silence hits 500ms in a conversation, humans interpret it as a turn signal" ([dev.to](https://dev.to/kenimo49/your-voice-agent-has-300ms-before-users-bail-the-three-latency-cliffs-that-kill-voice-ux-416c)) | [Heldner and Edlund 2010](https://staff.fnwi.uva.nl/r.fernandezrovira/teaching/cosp/cosp2016/docs/HeldnerEdlund2010.pdf): 70 to 82% of speaker changes happen in under 500 ms, overlaps included | Common value between people. No source found for it as a cliff |
| "A caller starts noticing lag around 800ms of total round-trip time" ([Deepgram](https://deepgram.com/learn/introducing-flux-tts-conversation-native-text-to-speech-for-real-time-voice-agents)) | [Roberts and Francis 2013](https://doi.org/10.1121/1.4802900): the same "yes" is rated less willing once the pause goes from 700 to 800 ms. 380 listeners | Real threshold, different question |

The pages in the first column are just where I found the wording. Plenty of others say the same.

## A sentence you can copy

```text copy this one
In a study of yes/no questions in informal conversation across ten languages, people started to respond 208 ms after the question on average (median 100 ms), and language averages ran from 7 ms in Japanese to 469 ms in Danish (Stivers et al., 2009, PNAS, doi:10.1073/pnas.0903616106).
```

If you need a line for the latency target itself, say it's yours: "We aim for X ms from the caller's last word to our first sound." That's honest, and nobody can catch you with a paper you didn't read.

## 200 ms: what the paper really has

The per-language table is in the supporting information, and none of the posts I linked above shows it. The response times were rounded to 100 ms, which is why the medians look so tidy.

^ Stivers et al. 2009, tables S3 and S4, in ms. Sorted by name.
| Language | Yes/no questions | Mean | Median | Mode |
|---|---|---|---|---|
| ǂĀkhoe Haiǁom | 95 | 423 | 300 | 200 |
| Danish | 196 | 469 | 300 | 100 |
| Dutch | 224 | 109 | 100 | 100 |
| English | 219 | 236 | 0 | 0 |
| Italian | 181 | 310 | 200 | 100 |
| Japanese | 247 | 7 | 0 | 100 |
| Korean | 195 | 183 | 100 | 0 |
| Lao | 163 | 420 | 300 | 200 |
| Tzeltal | 216 | 67 | 0 | 0 |
| Yélî-Dnye | 174 | 71 | 0 | 0 |

That's 1,910 questions. I weighted the means by the counts and got 207.9, so the paper's 208 is the average over all questions. [stivers-2009-turn-gaps.py](/notes/stivers-2009-turn-gaps.py) does the sum.

Four things get lost on the way to a blog post:

- **Mean and median are far apart.** Slow answers drag the mean up. In English the mean is 236 and the median is 0, so about half the replies had started by the time the question ended, give or take the rounding.
- **It's yes/no questions only.** The authors checked a Dutch corpus and found no difference between questions and other turns. They don't report that check for the other nine languages.
- **A nod counts.** The clock stopped at the first vocal or gestural response, and replies with a nod or similar came faster. For English, I work out the voice-only mean as about 354 ms from the published tables. The paper's figure 5 shows a bar at about the same place. On a phone call, that's the more useful number.
- **What the reply says matters.** English "no" type answers came 323 ms later on average than "yes" type ones.

People can do this because they start before you finish. The [Levinson and Torreira review](https://doi.org/10.3389/fpsyg.2015.00731) puts gaps at around 200 ms on average and preparing even one word at 600 ms or more, so the planning has to overlap with listening. An agent that waits for silence is playing a different game.

There's a second honest 200 in the literature. Heldner and Edlund measured conversations in Dutch, Scottish English and Swedish, and in all three the most common interval between speakers was a gap of about 200 ms. The medians were 111, 110 and 130 ms, with overlaps counted as negative. So "the most common gap is about 200 ms" has a source too, and it's that paper.

## 300 ms: a rule without a paper

AssemblyAI published a post called "The 300ms rule" in December 2025. That address now shows a newer post, so I could only read [a third-party summary](https://www.plushcap.com/content/assemblyai/blog/assemblyai-the-300ms-rule-why-latency-makes-or-breaks-voice-ai-applications) of the old one. The current version gives the 300 ms line with no source next to it.

Hamming's page does list one: [a 2024 arXiv paper](https://arxiv.org/html/2404.16053v1), described as the "psychological basis for 200-300ms response window". For human timing, that paper cites Stivers. It writes 239 ms for English where the table says 236. Its own work is about getting an avatar to answer faster.

The closest real finding is Kendrick and Torreira. In 195 replies to invitations, offers, requests and the like on the phone, plain replies were the majority up to 300 ms, and hedged ones took over after that. Those are the "yes, but" answers plus most of the refusals. A short extra pause hints at a "but". It says nothing about people hanging up.

## 500 ms: three different things

1. **Between people:** 70 to 82% of speaker changes were quicker than 500 ms in Heldner and Edlund's data. That counts overlaps, so it isn't "82% of pauses".
2. **In software:** the same paper calls 500 and 1,000 ms common silence thresholds for deciding that someone has finished. Your agent may be waiting 500 ms before it even starts.
3. **In telephony:** the delay chart in [ITU-T G.114](https://www.itu.int/dms_pubrec/itu-t/rec/g/T-REC-G.114-200305-I!!SUM-HTM-E.htm) turns into a dashed line past 500 ms, because the standard says those values are "not fully validated".

G.114 deserves its own warning, because its 150 and 400 ms get mixed into this. They're **one-way transmission delay**. Below 150 ms from mouth to ear most applications are fine, and 400 ms is the ceiling for planning the network part. Neither is about how long someone takes to answer. They add up, though: if a person replies after 208 ms on a line with 150 ms each way, the other side hears 508 ms of silence.

## 800 ms: the best one, and still not about bots

Roberts and Francis played 380 people dialogues where someone says yes to a request. The words stayed the same and the gap went from 200 to 1,200 ms in steps of 100. Ratings of how willing the person sounded dropped noticeably at 600 ms, and the difference between 700 and 800 was statistically significant. [A German replication](https://www.isca-archive.org/interspeech_2017/kohtz17_interspeech.html) with 28 listeners put the threshold at 600.

Kendrick and Torreira land in the same place from real calls: after about 700 ms, refusals and other unwelcome replies outnumber the welcome ones.

So a long pause makes a *person* sound reluctant. Whether a caller judges a bot the same way is a guess, a fair one, and I'd still call it a guess. You'll also see the 700 ms finding [credited to Stivers](https://liveinthefuture.org/stories/ai-latency-200ms-conversational-threshold.html). I searched the 2009 paper for 700 and it isn't there.

## What's been tested with machines

^ Studies I read where the delay came from a machine. None of them compares 200, 300, 500 and 800 ms.
| Study | Delays | Result |
|---|---|---|
| [Robot, 2009](https://www.jstage.jst.go.jp/article/jrsj/27/1/27_1_87/_article/-char/en) | Not listed in the abstract | People liked 1 second best, and ratings levelled off at 2 |
| [Robot with set delays, master's project, 2025](https://ir.library.oregonstate.edu/downloads/h415pk244) | 0 to 5 s in 0.5 s steps, 30 people | Average rating fell from 4.27 out of 5 at 0 s to 2.59 at 5 s. The sharp drop was between 2 and 3 s |
| [Talking avatar, 2025](https://doi.org/10.3390/app15084256) | 0.5, 1, 1.5 and 2 s, 25 people | Delay changed how responsive it felt. It didn't significantly change satisfaction |
| [VR agents with an LLM, 2025](https://arxiv.org/html/2507.22352v1) | 1.5, 4 and 6.5 s | Worse with delay, harder to bear beyond 4 s. Natural fillers helped |
| [Voice answers, master's thesis, 2026](https://hci.rwth-aachen.de/publications/lavnikevich2026a.pdf) | 0.4 and 6 s, 34 people | They expected delay to change belief differently for easy and hard questions. That wasn't significant |

The dev.to post above does describe a test at 300, 500 and 800 ms with 30 users. It's one person's write-up, and I didn't see any data or method published with it.

If you run voice agents, you can do better than all of this. Vary the delay on your own calls, then count repeats, talk-overs and hang-ups. Just [time it from the caller's side](/notes/voice-agent-latency-wrong-span), or you'll be testing the wrong number.

## What I couldn't read

- **Roberts and Francis 2013** and **the German replication:** abstracts only. Kendrick and Torreira describe the first one in detail and it matches.
- **The 2009 robot study:** English abstract only.
- **[Funk et al. 2020](https://doi.org/10.1145/3409120.3410651)**, on voice agents in cars. This one could matter most, and it's paywalled. The abstract says a long delay makes people think something broke, and answering before they finish seems rude. The avatar paper above says Funk found 0 to 250 ms best. I couldn't check that.
- **Stivers and Enfield 2010**, the paper on how the questions were coded: no open copy found, so nothing here rests on it.
- **Three older studies of English without eye contact,** which is closer to a phone call: Norwine and Murphy 1938, Brady 1968, Beattie and Barnard 1979. Heldner and Edlund's table lists their medians as 264 to 400 ms. I only read that table.
- **G.114:** ITU's site gave me the summary but refused the PDF, so I read the 2003 text from [a university copy](https://www.cs.columbia.edu/%7Eandreaf/new/documents/other/T-REC-G.114-200305.pdf). ITU lists that version as in force.
- **Kendrick and Torreira:** I read the submitted manuscript, which can differ from the printed one.

## Quick answers

### What is the average human response time in conversation?

About 200 ms between turns. The usual source is Stivers et al. 2009: a mean of 208 ms for responses to yes/no questions in ten languages, with a median of 100 ms. For English the mean was 236 ms and the median 0.

### Does a voice agent have to answer in 200 ms?

No study I read says so, though there's a 2020 in-car one I couldn't open. The number describes people who start planning their reply while the other person is still talking. It's a nice thing to aim towards, and a bad thing to call a requirement.

### Is 800 ms too slow for a voice agent?

There's evidence that people sound less willing when they pause for 700 to 800 ms before saying yes. I found no controlled study showing that callers leave a voice agent at 800 ms.

## Sources

- [Stivers et al., Universals and cultural variation in turn-taking in conversation, PNAS, 2009](https://pure.mpg.de/rest/items/item_66202_24/component/file_68328/content)
- [Stivers et al. 2009, supporting information with tables S3, S4 and S6](https://pure.mpg.de/rest/items/item_66202_24/component/file_68329/content)
- [Levinson and Torreira, Timing in turn-taking, Frontiers in Psychology, 2015](https://doi.org/10.3389/fpsyg.2015.00731)
- [Heldner and Edlund, Pauses, gaps and overlaps in conversations, Journal of Phonetics, 2010](https://staff.fnwi.uva.nl/r.fernandezrovira/teaching/cosp/cosp2016/docs/HeldnerEdlund2010.pdf)
- [Kendrick and Torreira, The timing and construction of preference, 2015, submitted version](https://eprints.whiterose.ac.uk/116177/1/Kendrick_and_Torreira_2015_.pdf)
- [Roberts and Francis, Identifying a temporal threshold of tolerance for silent gaps after requests, 2013, abstract](https://doi.org/10.1121/1.4802900)
- [Kohtz and Niebuhr, How long is too long?, Interspeech 2017, abstract](https://www.isca-archive.org/interspeech_2017/kohtz17_interspeech.html)
- [ITU-T G.114, One-way transmission time, May 2003, summary](https://www.itu.int/dms_pubrec/itu-t/rec/g/T-REC-G.114-200305-I!!SUM-HTM-E.htm)
- [Human Latency Conversational Turns for Spoken Avatar Systems, 2024](https://arxiv.org/html/2404.16053v1)
- [Mitigating Response Delays in Free-Form Conversations with LLM-powered Intelligent Virtual Agents, 2025](https://arxiv.org/html/2507.22352v1)
- [Lavnikevich, Effects of Response Times in Human-AI Communication, master's thesis, 2026](https://hci.rwth-aachen.de/publications/lavnikevich2026a.pdf)
- [Miller, Meyer and Smart, Timing Matters: Effects of Response Delay on Perceived Naturalness in Robot Conversations, 2025](https://ir.library.oregonstate.edu/downloads/h415pk244)
- [The Development of an Emotional Embodied Conversational Agent and the Evaluation of the Effect of Response Delay on User Impression, Applied Sciences, 2025](https://doi.org/10.3390/app15084256)
- [Funk et al., Usable and Acceptable Response Delays of Conversational Agents in Automotive User Interfaces, 2020, abstract](https://doi.org/10.1145/3409120.3410651)
- [Shiwa et al., system response time in communication robots, 2009, abstract](https://www.jstage.jst.go.jp/article/jrsj/27/1/27_1_87/_article/-char/en)
