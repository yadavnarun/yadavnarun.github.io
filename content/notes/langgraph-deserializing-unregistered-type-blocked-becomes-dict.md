---
name: LangGraph's unregistered type warning
kind: Experiment
short: When LangGraph blocks an unregistered type, nothing raises. Your model comes back as a dict and your enum as a string. I tested which types, and which ones compile() saves for you.
metaTitle: LangGraph "Deserializing Unregistered Type": What Breaks
metaDesc: Blocked types don't raise. Models come back as dicts, enums as strings, and a comparison turns false. Tables, the fix, and a script for your own classes.
h1: LangGraph's "Deserializing unregistered type" warning: what breaks when it's blocked
published: 2026-12-26
updated: 2026-12-26
order: 90
group: Engineering
services: llm-application-development
related: langgraph-retry-policy-default-errors-tool-runs-twice, pydantic-serializer-warnings-unexpected-value-data-lost, user-closes-chat-does-ai-agent-keep-running
---

Nothing raises when LangGraph blocks an unregistered type. A Pydantic model, dataclass or NamedTuple comes back from the checkpoint as a dict, and an enum as its raw value. You get one log line, then a crash somewhere later, or an enum check that quietly turns false. To fix it, set `LANGGRAPH_STRICT_MSGPACK=true` now, which registers most classes named in your state, and list the rest in `allowed_msgpack_modules`.

I ran all of this on langgraph 1.3.6 with langgraph-checkpoint 4.4.2 and Python 3.12. Both were the newest on PyPI on 26 December 2026. All the orders and payments are made up.

## What comes back

I saved one value of each kind and loaded it with three serializers: the default, one with `LANGGRAPH_STRICT_MSGPACK=true` and nothing registered, and one with the class in `allowed_msgpack_modules`.

^ What the serializer gives back. langgraph-checkpoint 4.4.2, 26 December 2026.
| You saved | Default | Blocked | Class in the list |
|---|---|---|---|
| Custom message class (subclass of `HumanMessage`) | same | **dict** | same |
| Dataclass | same | **dict** | same |
| Enum with string values, StrEnum | same | **str** | same |
| IntEnum, Flag | same | **int** | same |
| NamedTuple | same | **dict** | same |
| Pydantic model (v1, v2, generic) | same | **dict** | same |
| `SecretStr` | same | **plain str** | same |
| Set of enums | same | **set of str** | same |
| date, datetime, Decimal, IP address, path, regex, set, timedelta, UUID | same | same | same |
| `HumanMessage`, `Document` | same | same | same |

The default logs `Deserializing unregistered type ...` for the bold rows. Strict logs `Blocked deserialization of ...`. Both appear once per class and process, so don't count on seeing them again. The last two rows log nothing, they're on a [built-in safe list](https://github.com/langchain-ai/langgraph/blob/checkpoint%3D%3D4.4.2/libs/checkpoint/langgraph/checkpoint/serde/_msgpack.py#L21-L85).

Look at `SecretStr`. Once it's blocked you hold the secret as a normal string, so printing the state prints the secret.

Nesting depends on the outer class:

- **Pydantic outside:** registering the outer model was enough. It validates its fields again, so nested models and enums come back if the field names their class. In an `Any` field they don't, and a model or dataclass in there is a dict even today. With `strict=True` on the model the check fails and the enum stays a string, so register the enum too.
- **Dataclass outside:** register every class. With only `Cart` in the list I got a real `Cart` holding a dict and a string.

Some things already change today, whatever you register: a tuple becomes a list, an exception becomes a string, a `RootModel` becomes its content, a datetime with a `ZoneInfo` keeps only the offset, UUIDs and string enums used as dict keys become plain strings, and a model or dataclass defined inside another class becomes a dict. So does a generic model like `Box[str]` if you first write it inside a function. A plain Python class can't be saved with the default settings, that's a `TypeError`.

## Where it hurts

This is a whole graph that stops for approval and then decides whether to charge a card:

```python paid_or_not.py
import enum
from typing_extensions import TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, StateGraph
from langgraph.types import Command, interrupt

class Payment(enum.Enum):
    OPEN = "open"
    PAID = "paid"

class State(TypedDict, total=False):
    info: dict

def load(state):
    return {"info": {"payment": Payment.PAID}}

def approve(state):
    interrupt("Ship it?")
    return {}

def settle(state):
    payment = state["info"]["payment"]
    print(repr(payment), "->", "nothing to charge" if payment == Payment.PAID else "charge the card")
    return {}

graph = StateGraph(State).add_node(load).add_node(approve).add_node(settle)
graph.add_edge(START, "load").add_edge("load", "approve").add_edge("approve", "settle")
app = graph.compile(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "1"}}
app.invoke({}, config)
app.invoke(Command(resume=True), config)
```

```text the last line, without and with LANGGRAPH_STRICT_MSGPACK=true
<Payment.PAID: 'paid'> -> nothing to charge
'paid' -> charge the card
```

The order was paid, and the second run charges it again. No exception, and the graph finishes. A `StrEnum` would survive the `==`, because it's a string anyway, but not `is` or `.value`.

The loud version is nicer. In a longer version of this graph, with a `Sequence` of `Line` dataclasses in the state, a node died with `AttributeError: 'dict' object has no attribute 'qty'`. That was three nodes after the one that saved it.

Without the interrupt, the same graph passed in strict mode. The values never left memory. So a test only counts if it reads the checkpoint back: stop and resume, or call the graph again on the same thread.

## The two switches aren't the same

The warning offers you two ways out, and they do different things:

^ Same graph, saved, interrupted and resumed. State has order: Order and payment: Payment.
| Setup | `order` | `payment` |
|---|---|---|
| Default | Order | Payment |
| `allowed_msgpack_modules=[Order]` | Order | **str** |
| Environment variable | Order | Payment |
| Both | Order | Payment |

**The list alone switches on blocking for everything else.** Register the one class you got a warning for, and all your others turn into dicts. A [forum post](https://forum.langchain.com/t/feature-request-wire-allowed-msgpack-modules-in-langgraph-json/3624) and [issue 7695](https://github.com/langchain-ai/langgraph/issues/7695) both complain about that. An empty list blocks everything too.

**The environment variable does more than block.** With it on, `compile()` [walks your state schema](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/graph/state.py#L1246-L1267) and registers the classes it finds. So you can get the warning today for a class that strict mode would handle fine.

But it doesn't find all of them:

^ Does compile() register a class for you in strict mode? Each one run through interrupt and resume.
| Where the class shows up | Comes back the same? |
|---|---|
| `Line`, `Optional[Line]`, `list[Line]`, `dict[str, Line]` | yes |
| `Annotated[list[Line], operator.add]` | yes |
| A field inside another TypedDict | yes |
| `Any`, plain `dict`, plain `list` | **no** |
| `Sequence[Line]`, `Mapping[str, Line]`, `Iterable[Line]` | **no** |
| `type Alias = Line` | **no** |
| A NamedTuple or `SecretStr`, even as the field's own type | **no** |
| A subclass, when the field names the base class | **no** |
| A custom message class in `MessagesState` | **no** |
| The value you pass to `interrupt()`, read with `get_state()` | **no** |
| What a `@task` returned, after a resume | **no** |
| `structured_response` from `create_agent`, read with `get_state()` | **no** |

One mention is enough: if `Payment` is a field somewhere in the state, it also comes back inside a plain dict.

`Sequence` is in [issue 7601](https://github.com/langchain-ai/langgraph/issues/7601) (there as a crash on Python 3.10, on 3.12 it was silent for me) and subclasses are in [issue 10204](https://github.com/langchain-ai/langgraph/issues/10204). Both were open on 26 December.

A Pydantic model as the state schema helps, since it validates the dict back into your class on the way into a node. That fixed `Sequence`, NamedTuple and `SecretStr` in my run. It didn't fix `Any`, and a `Dog` in an `Animal` field came back as an `Animal` with its extra field gone.

## The code path

```diagram loading one value, langgraph-checkpoint 4.4.2, serde/jsonplus.py
 on the safe list?               line 623  ──► build it
 list is True (the default)?     line 626  ──► log a warning, build it
 (module, name) in your list?    line 649  ──► build it
 anything else                   line 652  ──► log "Blocked", return the raw data
```

[The raw data](https://github.com/langchain-ai/langgraph/blob/checkpoint%3D%3D4.4.2/libs/checkpoint/langgraph/checkpoint/serde/jsonplus.py#L708-L712) is whatever was stored next to the class name. The comment there says a Pydantic state would validate it again. A TypedDict state doesn't, and that's where you get hurt.

## Why it's coming

A checkpoint stores class names, and loading it builds those classes. If someone else can write to your checkpoint database, that's a problem. The March and May advisories call it defence in depth: it takes write access to your checkpoints first, and the maintainers say they have no evidence of it being used.

^ LangGraph's own advisories on loading checkpoints, read on 26 December 2026.
| Advisory | Published | Fixed in |
|---|---|---|
| [GHSA-wwqv-p2pp-99h5](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-wwqv-p2pp-99h5), CVE-2025-64439 | 5 November 2025 | langgraph-checkpoint 3.0.0 |
| [GHSA-g48c-2wqr-h844](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-g48c-2wqr-h844), CVE-2026-28277 | 5 March 2026 | langgraph 1.0.10 |
| [GHSA-fjqc-hq36-qh5p](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-fjqc-hq36-qh5p), CVE-2026-48775 | 22 May 2026 | langgraph-checkpoint 4.1.1 |
| [GHSA-p437-qqcj-92cc](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-p437-qqcj-92cc) | 17 December 2026 | langgraph-checkpoint 4.4.1 |

The March one is about this warning. Its fix added strict mode and left it off, so being on a fixed version doesn't mean blocking is on. The December one closes a gap in strict mode for old JSON checkpoints, so be on 4.4.1 or later before you rely on it.

I found no date for the switch. The [pull request that proposed the list](https://github.com/langchain-ai/langgraph/pull/6612) says the default "will switch to None later" (it was closed without a merge, the list itself shipped), and `main` was still permissive on 26 December. I also can't tell you whether the `compile()` step will come with the new default. Today it only runs with the environment variable.

## Register your types

```python
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

serde = JsonPlusSerializer(allowed_msgpack_modules=[Line, Point, ("app.models", "Dog")])
checkpointer = InMemorySaver(serde=serde)      # PostgresSaver and SqliteSaver take serde= too
```

Pass classes or `(module, name)` pairs. A module on its own doesn't match, and neither does `"app.models.Dog"` as one string. Both are ignored without an error. I ran the in-memory saver and only read the source of the other two.

Then set `LANGGRAPH_STRICT_MSGPACK=true` in the shell or container. It's read once, at import, so `os.environ` after the import does nothing ([issue 7847](https://github.com/langchain-ai/langgraph/issues/7847)). `1`, `true` and `yes` work, `on` doesn't.

If you've seen `LANGCHAIN_ALLOWED_MSGPACK_MODULES` somewhere: it doesn't exist. Somebody tried it in [this forum thread](https://forum.langchain.com/t/how-to-register-type-in-langgraph/3456), and the reply from pawel-twardziak has the right variable and the serializer fix. That thread got me started.

## Check your own classes

[langgraph-strict-type-check.py](/notes/langgraph-strict-type-check.py) puts your classes through all of this and prints what to register. Run it from your project folder:

```bash
python langgraph-strict-type-check.py --state app.state:State
python langgraph-strict-type-check.py --state app.state:State --serde app.db:serde app.models:Order
```

Without arguments it runs a demo:

```text python langgraph-strict-type-check.py
                                    today       blocked     graph
__main__:Order                      same        -> dict     same
__main__:Line                       same        -> dict     -> dict
__main__:Point                      same        -> dict     -> dict
SAMPLE['sizes']                     -> list     -> list     -> list
SAMPLE['payment']                   same        -> str      -> str

0 more came back the same in all three.
Add to allowed_msgpack_modules:
  ('__main__', 'Line')
  ('__main__', 'Point')
  ('__main__', 'Payment')
Changes type today already, and registering doesn't help:
  SAMPLE['sizes']
```

The `graph` column is the one that counts: strict mode, plus what `compile()` finds, plus your own serializer. It exits with 1 while a class still needs registering and with 2 if it couldn't test everything, so it works in CI. It can't see what you hide in `Any` or pass to `interrupt()`. Name those classes yourself. It stops at 500 classes, 500 differences or 20 levels of nesting, and says so.

For the ones you forgot, load a copy of your real checkpoints with the variable on and let LangGraph tell you:

```python with LANGGRAPH_STRICT_MSGPACK=true, on a copy
from langgraph.checkpoint.serde.event_hooks import register_serde_event_listener

blocked = set()

def note(event):
    if event["kind"] == "msgpack_blocked":
        blocked.add((event["module"], event["name"]))

stop = register_serde_event_listener(note)
for saved in app.checkpointer.list(None, limit=500):
    pass
stop()
print(sorted(blocked))
```

The hook fires every time, unlike the log line. On my test thread it printed `[('paid', 'Line')]`, the one class I'd left out. Use `app.checkpointer`, not your original one, because `compile()` puts its list on a copy.

## Checkpoints you already have

The stored bytes are the same in every mode. Blocking happens when you load, so old checkpoints aren't safe from it, and they aren't damaged by it either. I saved a thread with the default, read it in strict mode (dicts), registered the class, and got the objects back.

It sticks once a node writes. I resumed that thread in strict mode with an unregistered `Line` in an `operator.add` list. The graph added one item and saved the whole list again. After I registered `Line`, the old item was still a dict and the new one was a `Line`. So register first, then switch on strict.

Moved or renamed a class? Old checkpoints have the old path. Keep an alias at the old place and register the old pair, like `("app.old", "Order")`. Passing the class registers only its new path, and that stayed blocked for me. Without an alias you get a dict today already.

## What I didn't check

- One version, one Mac, the in-memory saver. No Postgres, SQLite or LangGraph server.
- The future default doesn't exist yet. I tested strict mode as it works now.
- The script tests classes with empty objects. If yours do odd things when they're built, pass a real object.
- LangGraph for JavaScript.

## Quick answers

### Is it safe to ignore the warning?

For now your objects come back fine. After an update that blocks by default, unregistered ones would come back as dicts and strings. Pin your version until the script exits with 0.

### How do I just silence it?

`allowed_msgpack_modules=[...]` with every class you store, or the environment variable plus the ones `compile()` misses. Don't register only the class from the log line.

### Does strict mode raise an error for blocked types?

No. In my runs it logged one line per class and returned the raw data. The error comes later, from your own code, if it comes at all.

## Sources

- [LangGraph checkpoint 4.4.2 source: jsonplus.py](https://github.com/langchain-ai/langgraph/blob/checkpoint%3D%3D4.4.2/libs/checkpoint/langgraph/checkpoint/serde/jsonplus.py)
- [LangGraph checkpoint 4.4.2 source: the safe list and the environment variable](https://github.com/langchain-ai/langgraph/blob/checkpoint%3D%3D4.4.2/libs/checkpoint/langgraph/checkpoint/serde/_msgpack.py)
- [LangGraph 1.3.6 source: how compile() collects your classes](https://github.com/langchain-ai/langgraph/blob/1.3.6/libs/langgraph/langgraph/_internal/_serde.py)
- [Advisory GHSA-g48c-2wqr-h844: msgpack checkpoints](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-g48c-2wqr-h844)
- [Advisory GHSA-p437-qqcj-92cc: old JSON checkpoints in strict mode](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-p437-qqcj-92cc)
- [LangChain forum: How to register type in langgraph](https://forum.langchain.com/t/how-to-register-type-in-langgraph/3456)
- [LangChain forum: allowed_msgpack_modules in langgraph.json](https://forum.langchain.com/t/feature-request-wire-allowed-msgpack-modules-in-langgraph-json/3624)
- [LangGraph issue 10204: subclasses in strict mode](https://github.com/langchain-ai/langgraph/issues/10204)
- [LangGraph issue 7601: Sequence, Mapping and Iterable](https://github.com/langchain-ai/langgraph/issues/7601)
- [LangGraph issue 7847: the variable is read at import](https://github.com/langchain-ai/langgraph/issues/7847)
