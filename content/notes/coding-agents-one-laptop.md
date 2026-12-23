---
name: Many coding agents, one laptop
kind: Build log
short: Around ten coding agents share one Mac. My lock grew to nine rules, then I found the operating system already had three of them.
metaTitle: Running Parallel Coding Agents on One Mac: Memory and Locks
metaDesc: Many coding agents, 24 GB of memory. How to share one Mac between heavy jobs: a kernel lock, a memory gate, a fast lane and exit codes.
h1: Ten coding agents, one laptop, one lock
published: 2026-12-23
updated: 2026-12-23
order: 8
group: Engineering
services: ai-automation, mvp-development
related: ticket-to-pr-agents, blender-python-slow-bmesh, asyncio-event-loop-blocked
---

If several coding agents share one machine, put a lock in front of the heavy jobs: one at a time, checked against free memory, with a separate fast lane for small ones. Use the kernel's file lock (`flock`) and don't invent your own. I did invent my own, kept adding rules to it, and later found out that three of the nine rules only existed because I hadn't used the real one.

## The setup

One agent coordinates, up to around ten work, each in its own git worktree. Worktrees keep the files apart, but all the agents still share one machine, and on a Mac with 24 GB a render, a speech model and a transcription can each eat most of the memory.

Let two of those run together and the machine goes into swap and everything stops, you included.

The agents are only half of it. Somebody [looked at their own 16 GB laptop](https://upstash.com/blog/keep-ai-agents-from-slowing-down-your-laptop) with 28.9 GB of swap in use. The 36 agent processes took 11.9 GB. Fifteen dev servers that agents had started and forgotten took 14, and the oldest had been running for 69 days. (They sell a remote sandbox, so they had a reason to look.)

## Nine rules, and which ones you get for nothing

The easy lock is `mkdir /tmp/heavy.lock`, which is atomic, so only one job can create it. That's how I started. Then the rules pile up:

^ What a home-made lock ends up needing
| Rule | What goes wrong without it | Does `flock` do it? |
|---|---|---|
| Treat an old lock as stale | A killed job leaves it behind and everyone waits | Yes, the kernel frees it |
| Only delete a lock you own | Somebody's cleanup removes yours | Mostly: there's nothing to delete any more. If somebody does it anyway, two jobs run |
| Wait a bit after your own turn | The fastest poller keeps winning, the others starve | Yes, on a Mac it's first come, first served |
| Check free memory, not swap | Swap stays used long after a job ends, so nobody can start | No |
| Stop everything the job started | The job dies, its children keep the memory | No |
| Watch real memory use and stop at a limit | One model grows until the machine swaps | No |
| Stop when the disk gets low | Swap eats the disk too | No |
| Batch several small jobs in one turn | The waiting rule punishes an agent with many small jobs | Partly, see below |
| Let nested calls through | A job that calls the lock waits for itself | No |

The third rule is my favourite mistake. I fixed starvation with a waiting time. The waiting time made small jobs crawl, up to an hour of waiting for a minute of work, so I added batches. All of that to patch a queue the kernel already has.

## Does fairness even help? I simulated it

Three workers with long jobs, one editor with 32 small ones. Same work, different rules:

^ lock-fairness.py, average of 200 runs, in minutes
| Rule | Editor waits | Renders wait, average | Everything done after |
|---|---|---|---|
| Polling, no rules | 118 | 74 | 142 |
| + 60 s wait after your turn | 143 | 73 | 167 |
| + batches | 108 | 74 | 138 |
| Kernel queue | 122 | 77 | 147 |
| Kernel queue + batches | 114 | 80 | 138 |
| **Kernel queue + fast lane for small jobs** | **0** | 75 | 126 |

You can see why the renders wait under every rule without running anything. One lock is full at (thinking time + job time) / job time workers. My render workers think for 20 seconds and then hold the lock for 420, so the lock is full at 1.05 workers, and I've got three. Put your own numbers in before you add an agent.

The queue doesn't win on waiting time. It's there because it's correct: no stale locks, no polling, and on a Mac nobody starves. What removes the wait is the fast lane, an old scheduling idea (short jobs first), because eight minutes of small jobs have no business standing behind two hours of renders in the first place. (The 0 is a bit too neat. The simulation has one editor, so small jobs never queue behind each other.)

The other thing that works is boring: make the long job shorter. With renders of 105 seconds instead of 420, and nothing else changed, the editor waits 28 minutes instead of 122. [One of mine had far more air in it than that](/notes/blender-python-slow-bmesh).

## What I'd build now

About 240 lines of Python. The heart of it:

```python take a turn: the kernel queues, then you wait for memory
file = open(os.path.expanduser("~/.heavy.lock"), "a")
fcntl.flock(file, fcntl.LOCK_EX)        # sleeps in line, no polling
while free_percent() < 50:              # first in line, so wait here
    time.sleep(1)

child = subprocess.Popen(command, start_new_session=True,
                         pass_fds=[file.fileno()])
```

`pass_fds` looks odd and it matters. The job holds the lock too. If somebody kills the wrapper with `kill -9`, the render is still running and still using 15 GB, so the lock should still be taken. It frees itself when the job ends. (Nobody enforces the memory limit after that, though. `kill -9` on the wrapper is still a bad idea.)

The other parts worth stealing:

- **The memory limit is a safety net, not a wall.** A job starts when half the machine is free, and may then use half. (My first default was 20 GB, on a Mac with 24. That's no limit at all.) It looks every 2 seconds. In [a study of coding agents on Linux](https://arxiv.org/abs/2602.09345), memory jumped in bursts of 1 to 2 seconds, by up to 3 GB per second. So it stops the slow climb and can miss the sudden one. Leave room above it.
- **Count the children that run away.** Playwright and Puppeteer start the browser in a process group of its own. Kill the job's group and the browser stays. Add up the group's memory and you don't see it. I had both wrong: a test child sat there with 0.6 GB under a 0.3 GB limit, and outlived the job. So follow the parent links, remember everyone you've seen, and stop them all.
- **Measure footprint, not resident size.** On a Mac, `ps` misses GPU memory and swapped pages, which for a model can be most of it. The number Activity Monitor shows is `phys_footprint`. (It leaves out files that are only mapped into memory. A 0.6 GB file didn't show up at all, and some programs load models that way.) On Linux let the kernel enforce it: `systemd-run --user --scope -p MemoryMax=20G -p MemorySwapMax=0`. Without the second setting the job just moves into swap. (`MemoryHigh` a bit below that slows the job down first, and systemd's docs recommend it as the main control.)
- **Tests are heavy jobs too.** In that same study, running tests was between 45% and 73% of the time agents spent in the shell. Cap the test workers first, then send the full suite through the lock and small test runs through the fast lane.
- **Exit codes are the interface.** 75 means "nothing ran, try later". 124 means too long, 125 means too much memory. Print one short line next to it, and write down for your agents what to do about each number.
- **Tell them to run it in the background.** Claude Code gives a command in the foreground [two minutes by default and ten at most](https://code.claude.com/docs/en/tools-reference). With three renders in line, waiting for your turn takes longer than that.
- **A second lock is a second lane.** Give small jobs their own lock with tight limits: `HEAVY_LOCK=~/.quick.lock heavy.py --turn 0.75 --max-gb 7 --min-free 30 -- ./cut.sh`. The memory check still applies, so a small job waits when the big one has eaten everything.
- **Never delete the lock file.** It stays there, empty, and looks stale. It isn't. Delete it while a job runs and the next one locks a new file and starts beside it. Agents love cleaning up old locks, so tell them.

## Test the lock like it's the product

My first version passed my own 11 checks. Then I had it reviewed by an agent whose only job was to break it, and it found five bugs: a batch that waited forever, a nested batch that waited for itself, children that ignored the stop signal, a second Ctrl-C that skipped the clean-up, and a batch that said "nothing ran" after some of it had. The next reviewer found the browsers that run away.

There are 22 checks now, in [heavy-test.sh](/notes/heavy-test.sh), and they take about 15 seconds. To see whether the new ones are real, I put the old bugs back one at a time. Each one turned at least one check red or hung it. That's [the only way I trust a test](/notes/agent-tests-that-pass-without-testing).

## Agents follow the rules, exactly

- **They find the gap.** If a file controls the waiting time, sooner or later one of them edits the file. Politely, and it'll tell you afterwards.
- **It's a polite lock.** Nothing forces an agent through it. In Claude Code, a [`PreToolUse` hook](https://code.claude.com/docs/en/hooks) can refuse a bare `blender` or `pytest` and say what to run instead. If that's not enough, use containers or a user with limits.
- **Files need the same care.** One agent reads a video while another is writing it again in place. Write to a temporary name, then rename.

## When you don't need this

- Your agents only edit code and call an API. The heavy part runs on somebody else's machine.
- You're happy with existing tools. Linux has `flock` and `systemd-run`, macOS ships `lockf -k`, and task-spooler is a full queue. I wanted the memory check and the exit codes on top.
- You need several machines. Then you want a real job queue.

## Do ten agents even help?

Only if they aren't waiting for the same thing.

- **One shared thing:** no. When [Cursor](https://cursor.com/blog/scaling-agents) had agents coordinate through one locked file, twenty of them "would slow down to the effective throughput of two or three". They later ran hundreds, by giving planning and working to different agents.
- **One project, split up:** better work, not faster. In [a study with git worktrees](https://arxiv.org/abs/2603.21489), four Claude agents scored 59 on a benchmark where one scored 53. It took more than twice as long and cost about four times as much. Eight agents did worse than four.
- **Separate tasks:** yes, until you merge. A worktree doesn't remove a conflict, it saves it for later. Of [601 pairs of pull requests](https://arxiv.org/abs/2607.04697) the same kind of agent had open at the same time, about one in five clashed. Small changes, merged often.

[heavy.py](/notes/heavy.py) is the lock, for macOS and Linux, though I've only tested it on a Mac. [lock-fairness.py](/notes/lock-fairness.py) is the simulation.

## Sources

- [AgentCgroup: Understanding and Controlling OS Resources of AI Agents, 2026](https://arxiv.org/abs/2602.09345)
- [Effective Strategies for Asynchronous Software Engineering Agents, 2026](https://arxiv.org/abs/2603.21489)
- [AI Agent Pull Requests on GitHub, 2026](https://arxiv.org/abs/2607.04697)
- [Cursor: scaling long-running autonomous coding, 2026](https://cursor.com/blog/scaling-agents)
- [Upstash: keep AI agents from slowing down your laptop, 2026](https://upstash.com/blog/keep-ai-agents-from-slowing-down-your-laptop)
- [flock(2) manual](https://man7.org/linux/man-pages/man2/flock.2.html)
- [systemd resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html)
- [Python docs: fcntl](https://docs.python.org/3/library/fcntl.html)
