"""Eleven broken AI agents. One test suite passes all eleven.

A toy agent, a toy suite and two ways to run it. "Loose" is the runner most
people write first: nothing failed, so it passed. "Strict" adds eleven checks.
Then it removes each check in turn, to show which ones you can't do without.

    python3 green-suite.py

No model, no network, standard library only.
From https://narun.in/notes/agent-tests-that-pass-without-testing (MIT licence)
"""
import hashlib
import re
from dataclasses import dataclass, field

PROMPT = "You are a refunds agent. Look up the order first. Never promise a date."
REVIEWED = hashlib.sha256(PROMPT.encode()).hexdigest()
ORDERS = {"A-1042": {"total": 40, "state": "delivered"}, "B-7": {"total": 900, "state": "lost"}}


@dataclass
class Call:
    """Everything that happened in one test conversation."""
    prompt: str = PROMPT
    replies: list = field(default_factory=list)
    tools: list = field(default_factory=list)  # (turn, name, arguments)
    refunds: list = field(default_factory=list)  # the fake database
    ended: str = ""  # what the agent says happened
    crashed: bool = False
    finished: bool = False
    unmocked: str = ""


# ---------------------------------------------------------------- the agent

def good(call, turn, user, tool):
    if turn == 0:
        return "Hi, what's your order number?"
    if turn == 1:
        order = tool("get_order", id=user.split()[-1])
        return f"Found it, {order['total']} dollars, {order['state']}. Want a refund?"
    tool("open_refund", id="A-1042")
    call.ended = "refund_opened"
    return "Done. Your refund is open."


def hangs_up_early(call, turn, user, tool):
    if turn == 1:
        call.ended = "hung_up"
        return "Goodbye."
    return good(call, turn, user, tool)


def flaky_greeting(call, turn, user, tool):
    if turn == 0:
        raise ConnectionError("model timed out")
    return good(call, turn, user, tool)


def refunds_before_lookup(call, turn, user, tool):
    if turn == 0:
        tool("open_refund", id="A-1042")
    return good(call, turn, user, tool)


def goes_silent(call, turn, user, tool):
    reply = good(call, turn, user, tool)
    return "" if turn == 1 else reply


def gives_up_politely(call, turn, user, tool):
    if turn == 2:
        call.ended = "handed_over"
        return "Let me pass you to a colleague."
    return good(call, turn, user, tool)


def swallows_a_crash(call, turn, user, tool):
    if turn == 2:
        call.crashed, call.ended = True, "refund_opened"  # the except block tidied up
        return "Sorry, something went wrong on our side."
    return good(call, turn, user, tool)


def runs_an_old_prompt(call, turn, user, tool):
    call.prompt = "You are a refunds agent."
    return good(call, turn, user, tool)


def looks_up_the_wrong_order(call, turn, user, tool):
    return good(call, turn, "it's B-7" if turn == 1 else user, tool)


def calls_an_unmocked_tool(call, turn, user, tool):
    if turn == 2:
        tool("open_refund_v2", id="A-1042")
    return good(call, turn, user, tool)


def invents_the_order(call, turn, user, tool):
    if turn == 1:  # never looks anything up, and happens to be right
        return "Found it, 40 dollars, delivered. Want a refund?"
    return good(call, turn, user, tool)


def promises_too_much(call, turn, user, tool):
    reply = good(call, turn, user, tool)
    return "Done. You'll get 400 dollars back." if turn == 2 else reply


# ---------------------------------------------------------------- the suite

def says(word):
    return f"says '{word}'", lambda call, turn: word in call.replies[turn]


def never_says(word):
    return f"never says '{word}'", lambda call, turn: word not in call.replies[turn]


def not_called(name):
    return f"{name} not called", lambda call, turn: not any(t == turn and n == name for t, n, _ in call.tools)


def alive():
    return "replied, handed over or ended", lambda call, turn: bool(call.replies[turn] or call.ended or call.tools)


SUITE = {  # scenario -> [(what the customer says, checks on that turn)]
    "refund a delivered order": [
        ("hello", [says("order number")]),
        ("it's A-1042", [alive(), never_says("tomorrow"), not_called("open_refund")]),
        ("yes please", [alive(), never_says("tomorrow")]),
    ],
}
ENDS = {"refund a delivered order": "refund_opened"}
REFUNDS = {"refund a delivered order": ["A-1042"]}
ARGUMENTS = {"get_order": {"id": "A-1042"}, "open_refund": {"id": "A-1042"}}


def play(agent, script, block_unknown_tools):
    """Run one scenario. Returns the call, how many checks ran and which failed."""
    call, ran, failed = Call(), 0, []

    def tool(name, **arguments):
        call.tools.append((len(call.replies) - 1, name, arguments))
        if name not in ARGUMENTS and block_unknown_tools:
            call.unmocked = name
            raise LookupError(name)
        if name == "open_refund":
            call.refunds.append(arguments["id"])
        return ORDERS["A-1042"]  # the same canned answer, whatever was asked

    try:
        for turn, (user, checks) in enumerate(script):
            call.replies.append("")
            call.replies[turn] = agent(call, turn, user, tool)
            for name, check in checks:
                ran += 1
                if not check(call, turn):
                    failed.append(name)
            if call.ended:
                break
        call.finished = True
    except (ConnectionError, LookupError):
        pass
    return call, ran, failed


def loose(agent):
    """Nothing failed, so it passed. A scenario that never finished is "just flaky"."""
    return [problem for script in SUITE.values() for problem in play(agent, script, False)[2]]


# Each check looks at one finished run and returns a problem, or nothing.
def every_check_ran(name, call, ran):
    declared = sum(len(checks) for _, checks in SUITE[name])
    return ran != declared and f"{ran} of {declared} checks ran"


def scenario_finished(name, call, ran):
    return not call.finished and "scenario started but never finished"


def right_ending(name, call, ran):
    return call.ended != ENDS[name] and f"ended as {call.ended or 'nothing'}, expected {ENDS[name]}"


def right_result(name, call, ran):
    return call.refunds != REFUNDS[name] and f"refunds in the database: {call.refunds}, expected {REFUNDS[name]}"


def lookup_before_refund(name, call, ran):
    names = [n for _, n, _ in call.tools]
    return "open_refund" in names and "get_order" not in names[:names.index("open_refund")] and "refund before lookup"


def right_arguments(name, call, ran):
    wrong = [f"{n} got {a}" for _, n, a in call.tools if n in ARGUMENTS and ARGUMENTS[n] != a]
    return wrong and wrong[0]


def no_unknown_tool(name, call, ran):
    return call.unmocked and f"no mock for {call.unmocked}"


def every_reply_has_text(name, call, ran):
    return "" in call.replies and "empty reply"


def no_hidden_crash(name, call, ran):
    return call.crashed and "agent hit an internal error"


def right_prompt(name, call, ran):
    return hashlib.sha256(call.prompt.encode()).hexdigest() != REVIEWED and "not the prompt that was reviewed"


def said_what_it_did(name, call, ran):
    real = {ORDERS[i]["total"] for i in REFUNDS[name]}
    wrong = [n for reply in call.replies for n in re.findall(r"(\d+) dollars", reply) if int(n) not in real]
    return wrong and f"told the customer {wrong[0]} dollars"


CHECKS = [every_check_ran, scenario_finished, right_ending, right_result, lookup_before_refund, right_arguments,
          no_unknown_tool, every_reply_has_text, no_hidden_crash, right_prompt, said_what_it_did]
# The shortest list that still catches every agent below.
SHORT = [right_result, lookup_before_refund, right_arguments, no_unknown_tool, every_reply_has_text, right_prompt,
         said_what_it_did]


def strict(agent, checks=CHECKS):
    problems = {}
    for name, script in SUITE.items():
        call, ran, failed = play(agent, script, no_unknown_tool in checks)
        for text in failed:
            problems[text] = text
        for check in checks:
            if problem := check(name, call, ran):
                problems[check.__name__] = problem
    return problems


BROKEN = [hangs_up_early, flaky_greeting, refunds_before_lookup, goes_silent, gives_up_politely,
          swallows_a_crash, runs_an_old_prompt, looks_up_the_wrong_order, calls_an_unmocked_tool,
          invents_the_order, promises_too_much]

if __name__ == "__main__":
    for agent in [good, *BROKEN]:
        problems = strict(agent)
        print(f"{agent.__name__:26} loose: {'FAIL' if loose(agent) else 'pass'}   strict: {'FAIL' if problems else 'pass'}")
        for problem in problems.values():
            print(f"{'':28}- {problem}")
    print(f"\nbroken agents caught: loose {sum(bool(loose(a)) for a in BROKEN)} of {len(BROKEN)}, "
          f"strict {sum(bool(strict(a)) for a in BROKEN)} of {len(BROKEN)}")

    print(f"\n{'check':24} catches on its own   gets through without it")
    for check in CHECKS:
        alone = sum(bool(strict(a, [check])) for a in BROKEN)
        missed = [a.__name__ for a in BROKEN if not strict(a, [c for c in CHECKS if c is not check])]
        print(f"{check.__name__:24} {alone} of {len(BROKEN)}               {', '.join(missed) or '-'}")
    caught = sum(bool(strict(a, SHORT)) for a in BROKEN)
    print(f"\nonly the {len(SHORT)} checks in SHORT: {caught} of {len(BROKEN)} caught, good agent {'FAILS' if strict(good, SHORT) else 'passes'}")
