"""Which of your classes change type when LangGraph blocks unregistered types?

Puts one object of each class through LangGraph's checkpoint serializer:
  today    the default: unknown types are rebuilt and logged
  blocked  strict, nothing registered
  graph    strict, plus what compile() registers from your state (--state) and your serializer (--serde)

Run it from your project folder, with your project's Python:
  python langgraph-strict-type-check.py                          (demo with made-up classes)
  python langgraph-strict-type-check.py --state app.state:State
  python langgraph-strict-type-check.py --state app.state:State --serde app.db:serde app.models:Order app.models:SAMPLE

A name is a class (tested with an empty object) or an object you built (every field is compared).
Classes named in the state are found on their own, and so are their subclasses, if they are imported.
It imports your modules, so their top-level code runs. It opens no database and sends nothing.
Exit code: 0 fine, 1 a class needs registering, 2 something couldn't be tested.
Tested with langgraph 1.3.6, langgraph-checkpoint 4.4.2, Python 3.12.
"""
import argparse, dataclasses, enum, importlib, logging, os, sys, typing, warnings

os.environ["LANGGRAPH_STRICT_MSGPACK"] = "true"     # read once, when langgraph is imported
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde._msgpack import SAFE_MSGPACK_TYPES
from langgraph.checkpoint.serde.event_hooks import register_serde_event_listener
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import START, StateGraph
from pydantic import BaseModel
from typing_extensions import TypedDict, get_type_hints, is_typeddict

MAX = 500                                           # stop after this many classes or differences
CUT = []                                            # why something was only partly tested


class Payment(enum.Enum):                           # the demo classes
    PAID = "paid"
class Order(BaseModel):
    id: str
@dataclasses.dataclass
class Line:
    sku: str
    qty: int
class Point(typing.NamedTuple):
    x: int
    y: int
State = TypedDict("State", {"order": Order, "lines": typing.Sequence[Line], "at": Point, "info": dict})
SAMPLE = {"payment": Payment.PAID, "sizes": (1, 2)}


class raw_data:                                     # printed for a RootModel, which comes back as its content
    pass


def key(cls):
    return cls.__module__, cls.__name__             # how LangGraph stores and looks up a class


def fields(cls):
    try:
        return list(get_type_hints(cls).values())
    except Exception:
        return [f.annotation for f in getattr(cls, "model_fields", {}).values()]


def strict(model):
    """strict=True on the model or a field: a raw value doesn't validate back into its class."""
    marks = [m for f in model.model_fields.values() for m in f.metadata]
    return model.model_config.get("strict") or any(getattr(m, "strict", False) for m in marks)


def collect(t, found, seen):
    """Find the classes named in an annotation, and their loaded subclasses."""
    if id(t) in seen:
        return
    if len(found) >= MAX:
        CUT.append(f"stopped after {MAX} classes")
        return
    seen[id(t)] = t
    if hasattr(t, "__value__"):                     # type Alias = ...
        collect(t.__value__, found, seen)
    for arg in typing.get_args(t):
        collect(arg, found, seen)
    if not isinstance(t, type) or typing.get_origin(t) or t in (BaseModel, typing.Any):
        return
    if not is_typeddict(t):
        if t.__module__.split(".")[0] in sys.stdlib_module_names and t.__module__ != "__main__":
            return
        found[t] = None
        for sub in type.__subclasses__(t):
            collect(sub, found, seen)
        if issubclass(t, BaseModel) and not strict(t):      # a rebuilt model validates its own fields again
            return
    for h in fields(t):
        collect(h, found, seen)


def empty(cls):
    if issubclass(cls, enum.Enum):
        return next(iter(cls))
    if hasattr(cls, "model_construct"):
        return cls.model_construct(**{k: None for k, f in cls.model_fields.items() if f.is_required()})
    if hasattr(cls, "construct") and hasattr(cls, "__fields__"):        # pydantic v1
        return cls.construct(**{k: None for k in cls.__fields__})
    if dataclasses.is_dataclass(cls):
        obj = object.__new__(cls)
        for f in dataclasses.fields(cls):
            object.__setattr__(obj, f.name, None)
        return obj
    if hasattr(cls, "_make"):
        return cls._make([None] * len(cls._fields))
    return cls("x") if hasattr(cls, "get_secret_value") else cls()


def check_class(cls, serializers):
    """An empty object may fail to rebuild, so ask LangGraph's event hook what it blocked."""
    data, cells, events = serializers[0].dumps_typed(empty(cls)), [], []
    stop = register_serde_event_listener(events.append)
    try:
        for s in serializers:
            events.clear()
            value = s.loads_typed(data)
            kinds = {e["kind"] for e in events if (e["module"], e["name"]) == key(cls)}
            by_name = getattr(sys.modules.get(cls.__module__), cls.__name__, None) is cls
            root = getattr(cls, "__pydantic_root_model__", False)
            if s is serializers[0]:                 # no event: it was stored without its class name
                never = root or not by_name or not (kinds or key(cls) in SAFE_MSGPACK_TYPES)
            lost = never or "msgpack_blocked" in kinds
            cells.append(cls if not lost else raw_data if root else type(value))
    finally:
        stop()
    return [("", cls, cells)]


def check_object(obj, serializers):
    data = serializers[0].dumps_typed(obj)
    rows = {}
    for i, s in enumerate(serializers):
        for path, old, new in changes(obj, s.loads_typed(data)):
            rows.setdefault(path, (path, old, [old] * len(serializers)))[2][i] = new
    return list(rows.values())


def changes(a, b, path="", depth=0):
    """[(path, old type, new type)] wherever the type is different."""
    if type(a) is not type(b):
        return [(path, type(a), type(b))]
    if isinstance(a, dict):
        pairs = [(f"{path}[{k!r:.20}]", x, y) for (k, x), y in zip(a.items(), b.values())]
        pairs += [(f"{path} key {k!r:.20}", k, j) for k, j in zip(a, b)]
    elif isinstance(a, (list, tuple)):
        pairs = [(f"{path}[{i}]", x, y) for i, (x, y) in enumerate(zip(a, b))]
    elif isinstance(a, (set, frozenset)):
        lost = {type(x) for x in a} - {type(x) for x in b}
        return [(f"{path} item", t, type(next(iter(b)))) for t in lost]
    elif isinstance(a, BaseModel) or dataclasses.is_dataclass(a):
        names = type(a).model_fields if isinstance(a, BaseModel) else [f.name for f in dataclasses.fields(a)]
        pairs = [(f"{path}.{n}", getattr(a, n, None), getattr(b, n, None)) for n in names]
    else:
        return []
    out = []
    for p, x, y in pairs:
        if depth >= 20 or len(out) >= MAX:
            CUT.append("nested more than 20 deep" if depth >= 20 else f"stopped after {MAX} differences")
            break
        out += changes(x, y, p, depth + 1)
    return out


def load(spec):
    module, _, names = spec.partition(":")
    obj = importlib.import_module(module)
    for part in names.split("."):
        obj = getattr(obj, part)
    return obj


def main():
    ap = argparse.ArgumentParser(description="Which classes change type when LangGraph blocks unregistered types?")
    ap.add_argument("--state", help="module:StateClass")
    ap.add_argument("--serde", help="module:serializer, the JsonPlusSerializer your checkpointer uses")
    ap.add_argument("names", nargs="*", help="module:Class or module:object")
    args = ap.parse_args()
    sys.path.insert(0, os.getcwd())
    logging.disable(logging.WARNING)
    warnings.simplefilter("ignore")

    state = load(args.state) if args.state else None if args.names else State
    targets = {n: load(n) for n in args.names} if args.state or args.names else {"SAMPLE": SAMPLE}
    serde = load(args.serde) if args.serde else JsonPlusSerializer()
    if state is not None:                           # LangGraph builds its own list from the schema
        graph = StateGraph(state).add_node("n", lambda s: {}).add_edge(START, "n")
        serde = graph.compile(checkpointer=InMemorySaver(serde=serde)).checkpointer.serde
    serializers = [JsonPlusSerializer(allowed_msgpack_modules=True),
                   JsonPlusSerializer(allowed_msgpack_modules=None), serde]

    found, seen, failed = {}, {}, []
    for h in fields(state) if state is not None else []:
        collect(h, found, seen)
    for obj in targets.values():
        if isinstance(obj, type):
            found[obj] = None
            collect(obj, found, seen)
    if CUT:
        failed.append(f"not every class: {CUT[0]}")
    jobs = [(f"{c.__module__}:{c.__qualname__}", c, check_class) for c in found if not is_typeddict(c)]
    jobs += [(n, o, check_object) for n, o in targets.items() if not isinstance(o, type)]

    print(f"{'':36}{'today':12}{'blocked':12}graph")
    register, broken, same = {}, [], 0
    for name, obj, check in jobs:
        CUT.clear()
        try:
            rows = check(obj, serializers)
        except Exception as exc:
            failed.append(f"{name}: {type(exc).__name__}: {' '.join(str(exc).split())[:80]}")
            continue
        if CUT:
            failed.append(f"{name}: only partly, {CUT[0]}")
        rows = [r for r in rows if any(new is not r[1] for new in r[2])]
        same += not rows and not CUT
        if len(rows) > 20:
            print(f"{name}: {len(rows)}{'+' * (len(rows) >= MAX)} differences, the first 20:")
        for n, (path, old, new) in enumerate(rows):
            cells = ["same" if t is old else f"-> {t.__name__}" for t in new]
            if n < 20:
                print(f"{(name + path)[-35:]:36}{cells[0]:12}{cells[1]:12}{cells[2]}")
            if new[0] is not old:
                broken += [f"{name}{path}"] if n < 20 else []
            elif new[2] is not old:
                register[key(old)] = None

    print(f"\n{same} more came back the same in all three.")
    for title, items in (("Add to allowed_msgpack_modules:", register), ("Couldn't be saved or tested:", failed),
                         ("Changes type today already, and registering doesn't help:", broken)):
        if items:
            print(title, *items, sep="\n  ")
    sys.exit(1 if register else 2 if failed else 0)


if __name__ == "__main__":
    main()
