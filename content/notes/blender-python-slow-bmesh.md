---
name: The renderer was never slow
kind: Debugging
short: A 3D still took most of an hour. The renderer needed seconds. The rest was a Python loop that got four times slower each time the scene doubled.
metaTitle: Blender bmesh.ops Slow in a Loop? Why, and Two Fixes
metaDesc: bmesh.ops in a loop gets four times slower each time the scene doubles. Why it happens in Blender's source, and two fixes with timings.
h1: The render took most of an hour. The renderer needed seconds
published: 2026-12-23
updated: 2026-12-23
order: 9
group: Engineering
services: ai-automation, mvp-development
related: coding-agents-one-laptop, asyncio-event-loop-blocked, how-many-eval-runs
---

If your Blender script slows down as the scene grows, look for a `bmesh.ops` call inside a loop. Every call walks over the whole mesh built so far, so twice the objects take four times as long. Build one object, copy its vertices with numpy, and make the mesh once. For 1,600 small spheres that's 0.03 seconds instead of 17, with exactly the same vertices.

## The wrong suspect

I make videos with code. One still, a close-up with thousands of small spheres in it, took most of an hour in Cycles. Path tracing is slow, everybody knows that, so the script already had an "optimisation": split the image into quarters and render each in its own process, one after another.

Then I timed the two halves of the script separately.

^ Where the time went, roughly
| Step | Share of the time |
|---|---|
| Building the scene in Python, once per quarter | nearly all of it |
| Path tracing | seconds |

The renderer was fine. The split that was supposed to help ran the slow part four times.

## Double the size, see what happens

When something is slow, run it at three or more sizes before you read any code. The shape tells you a lot about the bug. Models need this as much as people do: when [researchers had an AI look for slow code](https://arxiv.org/abs/2607.05474) and took away its timings, it went from missing 29% of the real problems to missing 93%.

```bars Seconds to build N spheres in one bmesh
200 | 0.29 | 0.29 s
400 | 1.07 | 1.07 s
800 | 4.30 | 4.30 s
1,600 | 17.0 | 17.0 s
```

Twice the spheres, four times the time. That's quadratic, and it means every step is looking at everything that came before. If you want one number for it, plot both axes on a log scale and take the slope: about 1 means a straight line, 2 means quadratic. This one is 1.96. The two fixes below are 1.04 and 0.93.

The loop looked innocent:

```python the obvious way
bm = bmesh.new()
for matrix in places:
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=matrix)
```

And the reason is in Blender's source. Before an operator runs, [`BMO_op_exec`](https://github.com/blender/blender/blob/main/source/blender/bmesh/intern/bmesh_operators.cc) calls `BMO_push`, which allocates a new flag for every vertex, edge and face in the mesh and copies the old ones over. `BMO_pop` does it again on the way out, and the icosphere operator calls subdivide inside, which repeats it. Adding one tiny sphere to a mesh with a million vertices touches a million vertices. That's fine for one operation on one mesh, which is what it was made for.

## Two fixes

^ Same spheres, three ways, one run each. Blender 5.3.1, M4 Pro
| Spheres | One shared bmesh | Fresh bmesh per sphere, joined at the end | One sphere, copied with numpy |
|---|---|---|---|
| 200 | 0.29 s | 0.02 s | 0.004 s |
| 400 | 1.07 s | 0.04 s | 0.007 s |
| 800 | 4.30 s | 0.09 s | 0.014 s |
| 1,600 | 17.0 s | 0.17 s | 0.027 s |

I shipped the middle column: keep the calls, give each sphere its own small bmesh, join the arrays at the end. The build went from minutes to seconds. Only while writing this did I try the last column, which is simpler and six times faster again. If your objects are copies of one shape, don't build them. Copy them. (My cells each get a bit of random wobble, so I'd copy first and wobble after.)

```python one sphere, N places
points, corners = to_arrays(one_sphere)          # (V, 3) and the triangle corners
m = np.array(places, "f")                        # (N, 4, 4)
all_points = np.einsum("nij,vj->nvi", m[:, :3, :3], points) + m[:, None, :3, 3]
all_corners = corners + np.arange(len(m))[:, None] * len(points)
```

That's one block per sphere. Flatten both with `.ravel()` before you hand them to Blender's `foreach_set`.

If you don't need one merged mesh at all, skip this too and use instances: Geometry Nodes, or objects that share mesh data.

Then I undid the old workaround. One process, the full image, build once: done in well under a minute.

## Prove that fast is still the same

I also had to show the picture hadn't changed. Every change had to go in one of two boxes:

- **Nothing changes.** Then prove it. For the mesh, all vertices match bit for bit, and the script checks that every time. For the image, count the pixels that differ by more than a small step and look at where they are. Ours sat along a faint seam where the quarters used to meet, so the "difference" was the new one being right.
- **The look changes.** Fewer samples plus a denoiser is much faster and you can measure the difference. A person looks at both side by side and picks. No number decides that.

Mixing those two boxes is how you end up with a fast pipeline and slightly worse everything.

## What I tried and threw away

- **The hardware video encoder.** Much faster, clearly worse at the same settings, and encoding was a tiny part of the total.
- **EEVEE for the same shot.** Faster again, but the colours shifted.
- **Writing a custom renderer.** The profile said rendering was seconds. So I dropped it.

And one that surprised me: after all this, a finished video still took many times longer on the clock than it did in computing. The rest was jobs [waiting for each other](/notes/coding-agents-one-laptop). Time the whole thing, not just the part you're proud of.

## The order I'd do it in, for anything slow

1. **Clock time against compute time.** If they're far apart, the job is waiting for something: a lock, a disk, the network. Find out what before you make any code faster. (If it's a queue, start with the longest job in it. That shortens the wait for everybody.)
2. **Split compute into stages** and time each one. Two `print` calls are enough.
3. **Run the slowest stage at 1x, 2x and 4x.** Straight line, or worse?
4. **Look for an old "optimisation"** built on a wrong guess. Remove it after the real fix, or it stays expensive forever.
5. **Then fix it**, and compare the output before and after.
6. **Leave a test behind** that times N and 2N, and fails if the second takes more than about three times as long.

Step 4 is where it nearly went wrong. The first analysis blamed the quarters and treated the slow build as a fixed cost. Dropping the quarters would've made it four times faster, and it would've been easy to stop there with the real bug still in the script. Coding agents do exactly that. In [a benchmark of 498 real speed-ups](https://arxiv.org/abs/2511.06090) they tended to stop at the first one they got, and more than two thirds of what the human experts gained was in functions the agents never touched.

Coding agents did most of the timing runs and wrote the fix. I set the rules above and picked the images. If you hand this to an agent, ask for the growth curve first, have it measure again after every fix, and don't accept the first speed-up. A profile from before the change [didn't help the models in one test](https://arxiv.org/abs/2612.06881). A fresh one after each change did, when the slow part was hidden.

[icospheres.py](/notes/icospheres.py) runs all three versions: `blender -b --factory-startup -P icospheres.py -- 200 400 800`.

## Quick answers

### Is bpy.ops slow too?

In a loop, usually yes. Create the data directly and update the scene once at the end.

### Can I still use bmesh.ops?

Sure. One call on a big mesh is fine. It's thousands of calls on a growing mesh that hurt.

## Sources

- [SWE-fficiency: can language models optimize real-world repositories?, ICML 2026](https://arxiv.org/abs/2511.06090)
- [ShadowProbe, 2026](https://arxiv.org/abs/2607.05474)
- [Do Execution Profiles Help LLMs Optimize Code?, 2026](https://arxiv.org/abs/2612.06881)
- [Blender source: bmesh_operators.cc](https://github.com/blender/blender/blob/main/source/blender/bmesh/intern/bmesh_operators.cc)
- [Blender Python API: bmesh.ops](https://docs.blender.org/api/current/bmesh.ops.html)
