#!/usr/bin/env python3
"""Compare a Pydantic object with its dump and list what went missing.

    python dump_loss_check.py            demo on made-up data
    python dump_loss_check.py --test     run the built-in tests

    from dump_loss_check import check, compare
    for line in check(response): print(line)                  # dumps it for you, as a dict
    for line in check(response, json=True, exclude_unset=True): print(line)
    for line in compare(response, what_you_stored): print(line)   # a dict or a JSON string

LOST      the object holds it, the dump doesn't
CHANGED   it's in the dump with another value (a custom serializer does this on purpose)
GONE      a declared field was already deleted from the object before the dump
HIDDEN    the class leaves it out on purpose: exclude=True, or a secret type
UNSURE    this script can't tell, look yourself

It prints paths and type names, never values, but a dict's keys are part of the path.
A missing None is not reported. With exclude_unset or exclude_defaults, a skipped default is LOST.
Needs pydantic 2. Written for and tested on 2.14.4.
"""
import collections
import dataclasses
import json as jsonlib
import sys

from pydantic import BaseModel, RootModel, SecretBytes, SecretStr
from pydantic_core import to_jsonable_python

MAX_DEPTH, MAX_VALUES, MAX_LINES = 60, 200_000, 500
LISTS = (list, tuple, collections.deque)
SETS = (set, frozenset)
ABSENT = object()


class Stop(Exception):
    pass


def compare(obj, dump):
    if isinstance(dump, (str, bytes)) and not isinstance(obj, (str, bytes)):
        dump = jsonlib.loads(dump)
    lines, count = [], 0

    def add(kind, path, why):
        lines.append(f"{kind:<8} {path or '(top)'}  {why}")
        if len(lines) >= MAX_LINES:
            raise Stop(f"more than {MAX_LINES} lines")

    def walk(value, out, path, parents):
        nonlocal count
        count += 1
        if count > MAX_VALUES:
            raise Stop(f"more than {MAX_VALUES} values")
        if isinstance(value, (SecretStr, SecretBytes)):
            if type(out) is not type(value):
                add("HIDDEN", path, "secret type, dumped as stars")
            return
        nested = isinstance(value, (BaseModel, dict, *LISTS, *SETS)) or is_plain_object(value)
        if not nested:
            return leaf(value, out, path)
        if len(parents) >= MAX_DEPTH or id(value) in parents:
            return add("UNSURE", path, "too deep, or it contains itself")
        parents = parents | {id(value)}
        name = type(value).__name__

        if isinstance(value, RootModel):
            return walk(value.root, out, path, parents)
        if isinstance(value, SETS):
            if not isinstance(out, (*LISTS, *SETS)):
                return add("CHANGED", path, f"{name} became {type(out).__name__}")
            if len(out) != len(value):
                add("LOST", path, f"{len(value)} items, {len(out)} in the dump")
            elif sorted(map(canon, value)) != sorted(map(canon, out)):
                add("CHANGED", path, f"items of the {name} differ")
            return
        if isinstance(value, LISTS):
            if not isinstance(out, LISTS):
                return add("CHANGED", path, f"{name} became {type(out).__name__}")
            if len(out) != len(value):
                add("LOST", path, f"{len(value)} items, {len(out)} in the dump")
            for i, (v, o) in enumerate(zip(value, out)):
                walk(v, o, f"{path}[{i}]", parents)
            return

        # everything below has keys: models, dicts, dataclasses, plain objects
        if not isinstance(out, dict):
            return add("CHANGED", path, f"{name} became {type(out).__name__}")
        used = set()
        for key, names, v, note in children(value, add, path):
            label = str(key)[:80]
            here = f"{path}.{label}" if path else label
            hit = next((n for n in names if n in out), ABSENT)
            if hit is ABSENT:
                if v is None:
                    continue
                if note:
                    add("HIDDEN", here, note)
                else:
                    add("LOST", here, f"{type(v).__name__} in a {name}")
            elif hit in used:
                add("LOST", here, "shares its name in the dump with another key")
            else:
                used.add(hit)
                walk(v, out[hit], here, parents)

    def leaf(value, out, path):
        if out is value:
            return
        if hasattr(value, "__next__"):
            return add("UNSURE", path, "an iterator, reading it would empty it")
        if isinstance(value, bool) != isinstance(out, bool):
            return add("CHANGED", path, f"{type(value).__name__} became {type(out).__name__}")
        try:
            if value == out or to_jsonable_python(value) == to_jsonable_python(out):
                if not (is_nan(value) and out is None):
                    return
            if is_nan(value) and is_nan(out):
                return
        except Exception:
            return add("UNSURE", path, f"can't compare a {type(value).__name__}")
        add("CHANGED", path, f"{type(value).__name__} became {type(out).__name__}, or its value differs")

    try:
        walk(obj, dump, "", frozenset())
    except Stop as why:
        lines.append(f"UNSURE   (stopped)  {why}, the rest was not checked")
    return lines


def children(value, add, path):
    """Yield (key, names it may have in the dump, value, reason it may be hidden)."""
    if isinstance(value, dict):
        for k, v in value.items():
            names = [k]
            if not isinstance(k, str):
                try:
                    names += list(jsonlib.loads(jsonlib.dumps(to_jsonable_python({k: None}))))
                except Exception:
                    names.append(str(k))
            yield k, names, v, None
    elif isinstance(value, BaseModel):
        cls, data = type(value), vars(value)
        for key, field in cls.model_fields.items():
            if key not in data:
                add("GONE", f"{path}.{key}" if path else key, f"deleted from the {cls.__name__} before the dump")
                continue
            hidden = "exclude=True in the class" if field.exclude else None
            skip_if = getattr(field, "exclude_if", None)
            if not hidden and skip_if and skip_if(data[key]):
                hidden = "exclude_if in the class"
            yield key, [n for n in (key, field.serialization_alias, field.alias) if n], data[key], hidden
        for key, v in (value.__pydantic_extra__ or {}).items():
            yield key, [key], v, None
    elif dataclasses.is_dataclass(value):
        for f in dataclasses.fields(value):
            if hasattr(value, f.name):
                yield f.name, [f.name], getattr(value, f.name), None
    else:
        for key, v in vars(value).items():
            if not key.startswith("_"):
                yield key, [key], v, None


def is_plain_object(value):
    if isinstance(value, type) or callable(value) or hasattr(value, "__next__"):
        return False
    if dataclasses.is_dataclass(value):
        return True
    return type(value).__module__ != "builtins" and bool(getattr(value, "__dict__", None)) and not is_known(value)


def is_known(value):
    """Enums, dates, paths and so on: Pydantic turns these into one plain value by itself."""
    try:
        to_jsonable_python(value)
        return True
    except Exception:
        return False


def is_nan(value):
    return isinstance(value, float) and (value != value or value in (float("inf"), float("-inf")))


def canon(value):
    return jsonlib.dumps(to_jsonable_python(value), sort_keys=True, default=str)


def check(obj, json=False, **options):
    """Dump obj with your options and compare. Warnings are off here because the list replaces them."""
    dump = obj.model_dump_json if json else obj.model_dump
    return compare(obj, dump(**{"warnings": "none", **options}))


# ---- demo and tests ---------------------------------------------------------------------------

def samples():
    from typing import Optional, Union
    from pydantic import ConfigDict, Field

    class Usage(BaseModel):
        tokens: int = 0

    class DetailedUsage(Usage):
        cached: int = 0

    class Message(BaseModel):
        text: str = ""
        audio: Optional[str] = None

    class Note(BaseModel):
        body: str

    class Reply(BaseModel):
        model_config = ConfigDict(extra="allow")
        message: Message
        either: Union[Message, Usage, None] = None
        usage: Optional[Usage] = None
        raw: Optional[str] = Field(default=None, exclude=True)

    return Usage, DetailedUsage, Message, Note, Reply


def demo():
    Usage, DetailedUsage, Message, Note, Reply = samples()
    message = Message(text="hi")
    del message.audio
    reply = Reply.model_construct(
        message=Note(body="made-up text"), either=message, usage=DetailedUsage(tokens=5, cached=4), raw="..."
    )
    print("dump:", reply.model_dump(warnings="none"))
    print("\n".join(check(reply)))


def test():
    import datetime
    import enum
    import functools
    import types
    from typing import Any, Union
    from pydantic import ConfigDict, Field, field_serializer
    from typing_extensions import TypedDict

    Usage, DetailedUsage, Message, Note, Reply = samples()
    Colour = enum.Enum("Colour", {"RED": "red"})

    class Row(TypedDict):
        a: int

    @dataclasses.dataclass
    class Point:
        x: int = 1

    @dataclasses.dataclass
    class Point3(Point):
        z: int = 3

    class Any1(BaseModel):
        v: Any = None

    class Rows(BaseModel):
        v: list[Row]

    class Points(BaseModel):
        v: Point

    class Num(BaseModel):
        v: float

    class Str(BaseModel):
        v: str

    class Items(BaseModel):
        v: list[str] = Field(default_factory=list)

    class Inner(BaseModel):
        m: Message

    class Outer(BaseModel):
        v: Union[Inner, Usage]

    class Alias(BaseModel):
        model_config = ConfigDict(populate_by_name=True)
        v: int = Field(alias="V", serialization_alias="vOut")

    class Cached(BaseModel):
        v: int = 1

        @functools.cached_property
        def double(self):
            return self.v * 2

    class Shout(BaseModel):
        v: str

        @field_serializer("v")
        def up(self, v):
            return v.upper()

    class Secret(BaseModel):
        v: SecretStr

    make = lambda cls, v: cls.model_construct(v=v)
    appended = Items()
    appended.v.append("x")
    loop = []
    loop.append(loop)
    cached = Cached()
    cached.double
    wrong = Reply.model_construct(message=Note(body="b"))

    def kinds(lines):
        return [line.split()[0] for line in lines]

    hits = [
        ("wrong model, plain field", check(wrong), ["LOST"]),
        ("wrong model, plain field, JSON", check(wrong, json=True), ["LOST"]),
        ("subclass field", check(Reply(message=Message(), usage=DetailedUsage(cached=4))), ["LOST"]),
        ("wrong model inside a union member", check(make(Outer, Inner.model_construct(m=Note(body="b")))), ["LOST"]),
        ("TypedDict with a new key", check(make(Rows, [{"a": 1, "new": 2}])), ["LOST"]),
        ("dataclass subclass", check(make(Points, Point3())), ["LOST"]),
        ("plain object with an extra attribute", check(Reply.model_construct(message=types.SimpleNamespace(text="t", q=1))), ["LOST"]),
        ("append to a default list, exclude_unset", check(appended, exclude_unset=True), ["LOST"]),
        ("NaN in JSON", check(Num(v=float("nan")), json=True), ["CHANGED"]),
        ("keys 1 and '1' in JSON", check(Any1(v={1: "a", "1": "b"}), json=True), ["CHANGED", "LOST"]),
        ("shorter list in a stored dump", compare(Items(v=["a", "b"]), {"v": ["a"]}), ["LOST"]),
        ("shorter set in a stored dump", compare(Any1(v={1, 2}), {"v": [1]}), ["LOST"]),
        ("custom serializer", check(Shout(v="a")), ["CHANGED"]),
        ("exclude=True", check(Reply(message=Message(), raw="r")), ["HIDDEN"]),
        ("secret in JSON", check(Secret(v="s"), json=True), ["HIDDEN"]),
        ("iterator", check(make(Items, iter(["a"])), json=True), ["UNSURE"]),
        ("a list that contains itself", compare(Any1(v=loop), {"v": loop}), ["UNSURE"]),
        ("too many lines", compare({i: 1 for i in range(9999)}, {})[-1:], ["UNSURE"]),
    ]
    deleted = Message(text="t")
    del deleted.audio
    hits.append(("deleted field", check(deleted), ["GONE"]))

    fine = [
        ("normal object", check(Reply(message=Message(text="hi"), usage=Usage(tokens=1)))),
        ("normal object, JSON", check(Reply(message=Message(text="hi"), usage=Usage(tokens=1)), json=True)),
        ("None left out", check(Reply(message=Message()), exclude_none=True)),
        ("raw dict in a model field", check(Reply.model_construct(message={"text": "a", "new": 1}))),
        ("wrong model in a union", check(Reply.model_construct(message=Message(), either=Note(body="b")))),
        ("wrong scalar", check(make(Str, 5), json=True)),
        ("extra field", check(Reply(message=Message(), new={"a": [1]}), json=True)),
        ("alias", check(Alias(v=1), by_alias=True)),
        ("alias, field name in the dump", check(Alias(v=1))),
        ("cached property", check(cached)),
        ("date in JSON", check(Any1(v=datetime.datetime(2026, 1, 2, tzinfo=datetime.timezone.utc)), json=True)),
        ("enum in JSON", check(Any1(v=Colour.RED), json=True)),
        ("bytes in JSON", check(Any1(v=b"hi"), json=True)),
        ("tuple in JSON", check(Any1(v=(1, 2)), json=True)),
        ("set in JSON", check(Any1(v={3, 1, 2}), json=True)),
        ("int keys in JSON", check(Any1(v={1: "a"}), json=True)),
        ("int in a float field, JSON", check(make(Num, 5), json=True)),
        ("NaN in a dict", check(Num(v=float("nan")))),
        ("root model", check(RootModel[list[int]]([1, 2]))),
        ("secret as a dict", check(Secret(v="s"))),
        ("same list used twice", check(Any1(v=[[1]] * 2))),
    ]
    bad = 0
    for name, got, want in hits + [(n, g, []) for n, g in fine]:
        if kinds(got) != want:
            bad += 1
            print("FAIL", name, "wanted", want, "got", got)
    if any("made-up" in line for line in check(Reply.model_construct(message=Note(body="made-up")))):
        bad += 1
        print("FAIL a value was printed")
    print(f"{len(hits)} hits, {len(fine)} lookalikes, {bad} failed")
    return bad


if __name__ == "__main__":
    sys.exit(bool(test())) if "--test" in sys.argv else demo()
