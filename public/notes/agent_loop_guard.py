"""agent_loop_guard.py: a repeat detector, a call budget and a way out for any Python agent.

    from agent_loop_guard import guarded, run_guarded

    @guarded                                   # above your function, below the framework's decorator
    def check_order(order_id: int) -> str: ...

    @guarded(search=True)                      # stop after 4 equal results in a row, whatever the arguments
    def search_help(query: str) -> str: ...

    text, guard = await run_guarded(lambda: my_agent_run(message), way_out="I couldn't finish this. ...",
                                    limit_errors=(MaxTurnsExceeded,), max_calls=12)

What it does with a tool call:
  - the same tool with the same arguments gave the same result twice: the third call isn't run
  - a search tool gave the same result four times in a row: the fifth isn't run
  - max_calls tool calls are used up, sub-agents included: nothing runs any more
  - two calls were refused already: nothing runs any more
Instead of the result, the model gets a sentence that tells it to stop and answer.

It can't stop the model from asking. Keep a step limit in your framework as well, and pass the
exception it raises as limit_errors. guard.log holds every finished call, whatever the framework keeps.

For a voice agent, make one guard per call, use @guarded(guard=guard) on the tools and call guard.reset()
for every new user message.

Standard library only, Python 3.9+.
"""
import contextvars, functools, inspect, itertools, json, threading

_current = contextvars.ContextVar("loop_guard")


_CONTEXT = {"Context", "RunContext", "RunContextWrapper", "ToolContext", "ToolRuntime"}     # what frameworks pass in
_unique = itertools.count()


def _plain(value):
    """A comparable text. Case and extra spaces don't count, and neither does the framework's context object."""
    def tidy(v):
        if isinstance(v, str):
            return " ".join(v.casefold().split())
        if isinstance(v, dict):
            return {str(k): tidy(x) for k, x in v.items()}
        return [tidy(x) for x in v] if isinstance(v, (list, tuple)) else v

    def other(o):                                        # dates, enums, dataclasses, pydantic models, ...
        kind = type(o).__name__.split("[")[0]
        if kind in _CONTEXT:
            return f"<{kind}>"
        if hasattr(o, "model_dump"):
            return tidy(o.model_dump())
        text = repr(o)
        return f"<{kind}>" if " at 0x" in text else text  # no readable form: only the type counts, use compare=
    try:
        return json.dumps(tidy(value), sort_keys=True, ensure_ascii=False, default=other)
    except Exception:                                    # data that contains itself: never counts as a repeat
        return f"<{type(value).__name__} {next(_unique)}>"


class LoopGuard:
    def __init__(self, max_calls=12, same_call=2, same_result=4, max_refusals=2):
        self.max_calls, self.same_call, self.same_result, self.max_refusals = max_calls, same_call, same_result, max_refusals
        self._lock = threading.Lock()
        self.reset()

    def reset(self):
        """Call this for every new user message if one guard lives as long as the conversation."""
        with self._lock:
            self.stopped = None    # why nothing runs any more
            self.refused = 0
            self.log = []          # finished calls: {"tool", "args", "result"}
            self._started = 0
            self._seen = {}        # tool + arguments -> [last result, how often in a row, running right now]
            self._streak = {}      # tool -> [last result, how often in a row]

    def __enter__(self):
        self._token = _current.set(self)
        return self

    def __exit__(self, *exc):
        _current.reset(self._token)

    def _refusal(self, tool, args, search):
        """None if the call may run, otherwise the text for the model."""
        with self._lock:
            seen = self._seen.setdefault((tool, args), [None, 0, 0])
            why = None
            if self.stopped:
                why = "The limit for this request is reached."
            elif self._started >= self.max_calls:
                why = self.stopped = f"All {self.max_calls} tool calls for this request are used."
            elif seen[1] + seen[2] >= self.same_call:
                why = f"{tool} was already called {seen[1] + seen[2]} times with these arguments and nothing changed."
            elif search and self._streak.get(tool, [None, 0])[1] >= self.same_result:
                why = f"The last {self.same_result} calls of {tool} all gave the same result. Other wording won't help."
            if why is None:
                self._started += 1
                seen[2] += 1
                return None
            self.refused += 1
            if self.refused >= self.max_refusals:
                self.stopped = self.stopped or why
            end = "Don't call any more tools." if self.stopped else "Don't repeat this call."
            return f"NOT RUN: {why} {end} Tell the user what you found and what is still open."

    def _finished(self, tool, args, result, compared, log):
        with self._lock:
            if log is not self.log:
                return             # reset() was called while this one was still running
            seen, streak = self._seen[(tool, args)], self._streak.setdefault(tool, [None, 0])
            seen[2] -= 1
            for entry in (seen, streak):
                entry[1] = entry[1] + 1 if entry[0] == compared else 1
                entry[0] = compared
            self.log.append({"tool": tool, "args": args, "result": result})


def guarded(fn=None, *, search=False, compare=None, guard=None):
    """search=True: also count equal results with different arguments. Not for tools that answer "ok" to everything.
    compare: takes the result, returns the part to compare. For results with a timestamp or a request id in them.
    guard: use this guard instead of the active one. For voice, where one guard lives as long as the call."""
    if fn is None:
        return functools.partial(guarded, search=search, compare=compare, guard=guard)
    signature, name = inspect.signature(fn), fn.__name__

    def before(a, kw):
        active = guard or _current.get(None)
        if active is None:
            raise RuntimeError(f"{name} is guarded, but no LoopGuard is active. Use run_guarded() or 'with LoopGuard():'")
        bound = signature.bind(*a, **kw)
        bound.apply_defaults()
        args = _plain(bound.arguments)
        return (active, args, active.log), active._refusal(name, args, search)

    def after(call, result, error=None):
        active, args, log = call
        compared = f"{type(error).__name__}: {error}" if error else _plain(compare(result) if compare else result)
        active._finished(name, args, compared if error else result, compared, log)

    if inspect.iscoroutinefunction(fn):
        @functools.wraps(fn)
        async def wrapper(*a, **kw):
            call, no = before(a, kw)
            if no:
                return no
            try:
                result = await fn(*a, **kw)
            except BaseException as e:
                after(call, None, e)
                raise
            after(call, result)
            return result
    else:
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            call, no = before(a, kw)
            if no:
                return no
            try:
                result = fn(*a, **kw)
            except BaseException as e:
                after(call, None, e)
                raise
            after(call, result)
            return result
    return wrapper


async def run_guarded(start, *, way_out, limit_errors=(), **limits):
    """Run one user message. Returns (text for the user, guard). The text is never empty.

    start: a function without arguments that starts your agent and returns the final text (or a coroutine for it)
    way_out: what the user gets if the agent hits a limit or ends without an answer. A string, or a function of the guard
    limit_errors: the exceptions your framework raises at its own step limit. Everything else still raises."""
    text = None
    with LoopGuard(**limits) as guard:
        try:
            text = start()
            if inspect.isawaitable(text):
                text = await text
        except tuple(limit_errors) as e:
            text = None
            guard.stopped = guard.stopped or f"{type(e).__name__}: {e}"
    if text is None or (isinstance(text, str) and not text.strip()):
        guard.stopped = guard.stopped or "The run ended without an answer."
        text = way_out(guard) if callable(way_out) else way_out
    return text, guard
