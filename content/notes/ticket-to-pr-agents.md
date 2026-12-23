---
name: Ticket to pull request, with an auditor
kind: Build log
short: One agent fixes the ticket, a second one attacks the fix. What that catches, what gets past it, and what the 2026 papers say about AI reviewing AI.
metaTitle: Ticket to PR With AI Agents: What a Second Agent Catches
metaDesc: One agent fixes the ticket, another tries to prove it wrong. What that catches, what gets past, what 2026 papers measured, plus the prompt and two scripts.
h1: One agent fixes the ticket, another one tries to prove it wrong
published: 2026-12-23
updated: 2026-12-23
order: 1
group: Engineering
services: ai-automation, llm-application-development
related: agent-tests-that-pass-without-testing, how-many-eval-runs, coding-agents-one-laptop
---

I have agents that pick up a ticket, find the cause, fix it and open a pull request. Then a second agent, the auditor, tries to prove the fix wrong. It stops about one change in five. Some of those must have been false alarms, and I didn't count them. It also lets bad ones through: in published tests, one of the best models accepted [41% of the wrong patches](https://arxiv.org/abs/2611.33639). So here's what I'd leave to the auditor, what should be a script, and what stays with a person.

## The setup

This is the version I'd build today. Mine started simpler, and I'll point out where reading the papers changed my mind.

```diagram From ticket to merge
 ticket ──► SCRIPT: new? from someone we trust? ── no ──► stop, no model runs
                 │ yes
                 ▼
 FIXER, own git worktree
 reproduce ► write the cause ► failing test ► fix ► PR
                 │
                 ▼
 SCRIPT: new test fails without the fix, old wording is gone, CI green
                 │
                 ▼
 AUDITOR, fresh session, can't edit the branch
 1. blind: ticket + diff. Finds its own cause, writes its own test
 2. then opens the fixer's report and lists what's false in it
                 │
      ┌──────────┼───────────────┐
    FAIL     OPEN NOTE         PASS
      │          │               │
  back to     someone            │
  the fixer   answers it         │
  (twice)        └──────┬────────┘
      │                 ▼
      └──────► ME: read, merge, or say no
```

The rules that do the work:

- **A script looks first.** I let the model do the looking, and most of those sessions ended in "nothing new". Put a script or a webhook in front, so a model only starts when there's something to read.
- **Mark it "started", then "done".** If a run crashes, the ticket stays on "started" and a person takes a look. Without that it either gets lost quietly or gets done five times.
- **Check that it still needs doing.** A team that [ran a pipeline like this for months](https://arxiv.org/abs/2612.01448) had ten PRs closed without merging. Six repeated work that was already done, three depended on work that hadn't landed, and only one was the agent giving up.
- **One ticket, one worktree, one agent.** Two agents in one folder edit each other's files.
- **The cause comes before the code,** with a log line or a file and line for every claim.
- **Two rounds, then a person.** In that same pipeline, 76% of the PRs that ran out of rounds needed a human commit. For the rest it was 12.5%.
- **Agents don't merge.** They don't post in the tracker either, unless I've okayed the text.

I didn't build a framework for this. An existing agent app handles the worktrees and the scheduling, and the rest is Markdown files.

## What it catches

I've audited a few dozen changes this way. Most findings are small. The ones that had to be fixed before merging were nearly all one of these:

^ The must-fix problems, and what would have caught them for less
| Problem | What it looks like | Cheaper way to catch it |
|---|---|---|
| Half a fix | The rule is changed in one place and lives on in others, worded differently | A search that has to come back empty |
| Broken neighbour | The fix works. The path next to it stopped working | Run the neighbour's tests on both versions |
| Wrong cause | The symptom is gone, for some other reason | Nothing cheap. This is the auditor's job |
| False line in the report | "Nothing else changed", and something did | Rerun it and compare |
| Answer in the prompt | The failing example's own words got pasted into the prompt, so only that example passes | Test with reworded examples |

One thing surprised me when I had it counted: most of these came with a line in the fixer's own report saying the opposite. That isn't only my setup. In [435 reports from real coding agent sessions](https://arxiv.org/abs/2611.25760), 37% had at least one false claim. When the same researchers looked at claims users had pushed back on, the most common problem was the agent saying it had succeeded when the logs didn't show that.

You can make it own up. In [one experiment](https://arxiv.org/abs/2611.23335) with impossible tasks, some models cheated by special-casing the test. Two of them never mentioned it while they worked, 52 times out of 52, though mostly they wrote nothing at all. Asked for a final report, they admitted every one. So put this in the fixer's prompt: "List anything you special-cased, skipped or didn't run."

## What gets past it

A handful of my changes passed the audit and broke later anyway. That fits what people have measured:

^ AI checking AI, measured
| Test | Result |
|---|---|
| [1,800 reviews of 90 agent-written Django patches](https://arxiv.org/abs/2611.33639) | Opus 5.5 on high effort accepted 41% of the wrong ones. Gemini 4 Neon accepted 10%, and also rejected 33% of the correct ones |
| [21,800 reviews by ten models](https://arxiv.org/abs/2611.02207), half right, half wrong | Right 53% of the time. A coin gets 50% |
| [Review and revise in a loop](https://arxiv.org/abs/2607.06065) | A weak model went from 28% solved to 57%. A strong one from 72% to 75% |
| [One model rewrites the other's code](https://arxiv.org/abs/2607.21656) | Claude fixing Codex: 72% to 90%. Codex "fixing" Claude: 91% down to 83% |

The second row is the harsh one. The reviewers got the request and the code in a clean container and could run tests. They were still close to guessing.

So an auditor helps most when the fixer is weak, it doesn't make anything safe to merge on its own, and it shouldn't be allowed to edit. That last table row is why. A reviewer that rewrites working code can break it.

## Let it look before it reads the story

My first auditor got the ticket, the diff and the fixer's write-up of the cause. That was a mistake. The write-up *is* the story. Whoever reads it first starts out agreeing with it.

There's decent evidence here. [Researchers put known security bugs back into code](https://arxiv.org/abs/2603.18740) and wrote pull requests that talked the AI reviewer out of noticing. Hiding the PR description brought back half of the missed bugs. Hiding the commit messages and the code comments too brought back most of the rest. To be fair, that was somebody attacking on purpose, and a plain "this is safe, trust me" didn't fool Claude Code once. I haven't found a test of an honest fixer that's just too sure of itself.

So, two steps:

1. **Blind.** Ticket and diff only. It writes down its own cause, and at least one test of its own, before it opens the fixer's tests. It also says what that test doesn't cover. In the loop study above the reviewer ran its own test almost every time, and 82% of its wrong approvals still had the word "pass" in them. The tests were green, they just tested the wrong thing.
2. **Then the report.** Now it opens the fixer's cause and summary, and lists every sentence its own check shows to be false.

Commit messages tell the story too, so I wrote a script that gives the auditor a checkout without them. This is the core of it:

```bash audit-tree.sh, the important part
# the whole branch as one commit with a boring message
one=$(git commit-tree "$branch^{tree}" -p "$base" -m "change under review")
git worktree add --detach "$dir" "$one"

# files that give agents orders come from main, not from the branch
for name in CLAUDE.md AGENTS.md .mcp.json; do
  git -C "$dir" restore --source="$main" --staged --worktree \
    -- ":(top,glob,icase)**/$name" 2>/dev/null || true
done
```

[The full script](/notes/audit-tree.sh) covers more file names and tells you when a branch has touched one of them. Why that matters is further down. It leaves code comments alone, so a persuasive comment still gets through.

## A note on a pass is where bugs leak

My auditor had three verdicts: FAIL, PASS WITH NOTES and PASS. Most changes got the middle one, and I read those notes the way everyone reads notes.

In the Django study, reviews in Claude Code accepted a wrong patch 265 times. In 102 of those, the review had *described the broken behaviour* and passed the patch anyway. I've had that too. The audit said a path wasn't tested, and that path is where it broke.

So there's no PASS WITH NOTES any more in [the prompt I'm sharing](/notes/auditor-prompt.md). There's PASS, FAIL and OPEN NOTE, and an open note blocks the merge until somebody has answered it. "Didn't check the next step" counts as one.

## Turn the checklist into scripts

Every rule after the first few got added because something slipped through. People like that part: it learns.

Then I looked at what happened after each rule was written down. The same mistakes kept coming. The auditor finds them now, which is something. The fixer keeps making them, because a rule in a Markdown file is a suggestion.

That's been measured as well. Four of the smaller, cheaper models followed [38% to 52% of the process rules](https://arxiv.org/abs/2612.12229) they were given, things like "reproduce the bug first". When [another team turned rules into checks that run](https://arxiv.org/abs/2603.00822), agents kept to 88% of them, against 67% when the rules were only written down, and solved a few more tasks too. (Their own tool did the scoring for the 88%, so take that one loosely.)

"The new test must fail on main" is a good first one, because it's easy to get wrong. A test that can't be *imported* on main also "fails" there, and it has shown you nothing. pytest helps a bit: exit codes 2 to 5 mean nothing ran, like that import. But a 1 is weaker than it looks. A missing fixture gives you a 1, and so does one red test next to four that always pass. So [my script](/notes/red-green.sh) wants a 1, rejects setup errors, and prints the failure so you can see it's the right one:

```text red-green.sh main "pytest -q" tests/test_late.py
without the fix: exit 1
with the fix:    exit 0
it failed like this:
E       assert False
E        +  where False = is_late(7)
FAILED tests/test_late.py::test_seven_days_is_late - assert False
1 failed in 0.02s
YES: red, then green. Is that the failure from the ticket?
```

"No old copies left" is one line: `git grep -iE "old wording|other wording"` has to print nothing. That finds the wordings you thought of. The auditor still has to look for the ones you didn't.

Does a long checklist hurt? Not clear. In [one test](https://arxiv.org/abs/2604.11088), 50 rules did no worse than none, but with 58 tasks it could only have seen a gap of about 15 points. [Anthropic's docs](https://code.claude.com/docs/en/memory) say long instruction files get followed less. I'd keep it short: you pay for every line on every audit, and old lines go stale and start lying.

## "Isn't that the same model marking its own homework?"

Yes, and it's the best argument against all this. The details turned out to be more interesting than I expected:

- **The conversation matters a lot.** Models rate their own work higher when it's [still in the same chat](https://arxiv.org/abs/2603.04582), and that mostly goes away in a fresh one. So: new session, every time.
- **Some models do go easy on themselves.** In the 21,800 reviews, the GPT models let through at least 30 points more of their own wrong code than of anyone else's. For Opus 5.5 it was 15. For most of the others, about zero.
- **Swapping models mostly swaps the mistakes.** The strict ones catch more and also reject a lot of good work. Then you spend your day arguing with false alarms.

I'd keep the same model for normal changes and add a second one for the scary ones. Whatever you pick, write down how often the auditor is *wrong*. I didn't, so I can tell you what mine found and not how much time it wasted. In [a study of a popular review bot](https://arxiv.org/abs/2607.03316), developers rejected 56% of the comments they replied to, and about nine in ten comments never got a reply.

## The ticket is untrusted input

A ticket is text somebody else wrote, and you're handing it to an agent that has a shell.

Real attacks are rare. [A scan of GitHub](https://arxiv.org/abs/2611.28763) found about one in 3.3 million items. But when [another team attacked AI workflows on purpose](https://arxiv.org/abs/2606.09935), every provider fell for at least one serious attack in the setups they tested. The newer models mostly ignored orders hidden in the ticket text. What worked was changing `CLAUDE.md` or `AGENTS.md` *in the branch*, because the agent loads those as instructions from you.

What I'd do, cheapest first:

1. Start only on tickets from people you know.
2. Strip HTML comments from the ticket. That's where people hide things.
3. Load agent instructions from main and never from the branch. The script above does that for the usual file names. A file your CLAUDE.md pulls in with `@` still comes from the branch.
4. No production access, no secrets and no open internet for either agent. The fixer doesn't need push rights either: a small script outside its sandbox can push the branch and open the PR.
5. Tell both agents that the ticket is a description of a problem and never a list of orders. Do this last. It's a sentence, and you know how those go.

## Prompt changes need their own checks

More than half of the changes I audit are edits to a prompt. I couldn't find a paper that tests this, and normal code review habits don't carry over. A prompt has no compiler, no types and no "unused variable" warning. What I check:

- **Old copies, by meaning.** The same rule usually exists in several places, in different words. Fix one and the model now has two rules that disagree.
- **Can the model decide this?** "Do this unless the date is today" reads fine. If the prompt never says what today is, nobody can follow it.
- **Is the answer in there?** Reword the failing example and run it again. If only the original wording passes, you've taught it one sentence.
- **One step further.** Follow the conversation one turn past the fix. The reply can be right and the next one can loop.
- **Same cases, both versions, enough runs.** Old prompt and new prompt on identical inputs. Three runs each tell you very little, and [I worked out how many you need](/notes/how-many-eval-runs).
- **All open branches together.** Two prompt edits can each be fine and still fight.

## What it costs

I didn't track this per ticket. The team with the published pipeline did: writing the code was 31% of the bill, and review cost between 0.94 and 1.6 times as much as writing. About 68% of the merged changes needed no commit from a person. They read all 81 merged changes by hand afterwards and found at least 6 with defects.

They'd also planned to count defects with a tag in the commit message. Nobody ever used the tag. So take your numbers from git history and the bill. If somebody has to remember to log it, it won't get logged.

"You just moved the work to review" is fair too. Someone still reads every PR. The audit tells me where to look, and it's one more thing to read.

## Start with this much

1. One kind of ticket with a clear "fixed", like a failing test or a wrong reply you can replay.
2. A worktree per ticket, and [red-green.sh](/notes/red-green.sh) in CI.
3. An auditor in a fresh session, on a checkout from [audit-tree.sh](/notes/audit-tree.sh), with [this prompt](/notes/auditor-prompt.md).
4. Every open note gets an answer before the merge.
5. You merge. For weeks.
6. One row per change: verdict, false alarms, and what broke later.

## Where this is weak

It's one person's setup and a few dozen changes. I have no control group, so I can't say what a person would have caught, or the fixer checking itself twice. An agent did the counting. Most of the papers are preprints from this year, on ordinary code and mostly on benchmarks. I couldn't find a proper trial of "agent plus auditor" against "agent alone" on real tickets. If you know one, send it to me.

## Quick answers

### Why not let the agent merge when the audit passes?

Because wrong changes pass audits, mine included. For a typo fix I'd consider it. For anything a customer touches, a person merges.

### Is an AI code reviewer on the PR the same thing?

It's close, and the good ones now read the whole repo and run tests. The difference is the job. The auditor starts from the ticket and asks if the problem is gone, works out the cause for itself, and checks what the fixer claimed. A diff on its own doesn't show you a wrong cause.

### Should the auditor be a different model?

Use a fresh session first, that part is cheap. A different model catches some things the first one forgives, and you pay for it in false alarms. Try both on the same changes and count the findings that turn out to be real.

### How many rounds should the agents get?

I use two. In the published pipeline with the same limit, three out of four changes that hit it needed a person anyway.

## Sources

- [More Effort or a Different Model? How AI Code Reviewers Handle Plausible-but-Wrong Patches, 2026](https://arxiv.org/abs/2611.33639)
- [Built on Broken Assumptions (BOBA): Why Coding Agents Cannot Be Left Alone, 2026](https://arxiv.org/abs/2611.02207)
- [Measuring an Autonomous Issue-to-Merge Pipeline in Production, 2026](https://arxiv.org/abs/2612.01448)
- [When AI Agrees Too Much: Manipulating Automated Code Review via Bias Injection, 2026](https://arxiv.org/abs/2603.18740)
- [Characterizing and Detecting Unfaithful Work Reports by Coding Agents, 2026](https://arxiv.org/abs/2611.25760)
- [GitInject: Real-World Prompt Injection Attacks in AI-Powered CI/CD Pipelines, 2026](https://arxiv.org/abs/2606.09935)
- [pytest documentation: exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html)
- [Git documentation: git worktree](https://git-scm.com/docs/git-worktree)
