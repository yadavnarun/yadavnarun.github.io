#!/usr/bin/env python3
"""Which Pydantic dumps warn, and which ones lose data? Prints a table for your installed version.

    python pydantic_warning_cases.py             the table
    python pydantic_warning_cases.py --text      also the warning text of each case

Every case hides the marker KEEPME in the part that is at risk, builds the object without
validation (the way SDKs do it), dumps it, and looks for the marker. All data is made up.
Needs only pydantic 2. No network.
"""
import dataclasses
import sys
import warnings
from types import SimpleNamespace
from typing import Annotated, Dict, List, Literal, Optional, Tuple, Union

import pydantic
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

K = "KEEPME"


class A(BaseModel):
    a: int = 0

class B(BaseModel):
    b: int = 0

class SubA(A):
    extra: str = K

class Other(BaseModel):
    text: str = K

class Holder(BaseModel):
    inner: A

class SDKMessage(BaseModel):
    text: str = K
    audio: Optional[str] = None

class One(BaseModel):
    kind: Literal["one"] = "one"

class Two(BaseModel):
    kind: Literal["two"] = "two"

class Three(BaseModel):
    kind: Literal["three"] = "three"
    text: str = K

class Row(TypedDict):
    a: int

class Row2(TypedDict):
    b: int

@dataclasses.dataclass
class Point:
    x: int = 1

@dataclasses.dataclass
class SubPoint(Point):
    extra: str = K

def built(annotation, value):
    """A model with one field f, filled without validation."""
    cls = pydantic.create_model("Case", f=(annotation, ...))
    return cls.model_construct(f=value)

def deleted():
    m = SDKMessage()
    del m.audio
    return m

class Items(BaseModel):
    f: List[str] = Field(default_factory=list)

def appended():
    m = Items()
    m.f.append(K)
    return m

CASES = [
    ("Wrong model, field is `A`", built(A, Other()), {}),
    ("Wrong model, field is `A | None`", built(Optional[A], Other()), {}),
    ("Wrong model, field is `list[A]`", built(List[A], [Other()]), {}),
    ("Wrong model, field is `dict[str, A]`", built(Dict[str, A], {"k": Other()}), {}),
    ("Wrong model, field is `A | B`", built(Union[A, B], Other()), {}),
    ("Wrong model, field is `list[A | B]`", built(List[Union[A, B]], [Other()]), {}),
    ("Wrong model one level down in `Holder | B`", built(Union[Holder, B], Holder.model_construct(inner=Other())), {}),
    ("Unknown tag in a tagged union", built(Annotated[Union[One, Two], Field(discriminator="kind")], Three()), {}),
    ("Subclass, field is `A`", built(A, SubA()), {}),
    ("Subclass, field is `A | B`", built(Union[A, B], SubA()), {}),
    ("Dataclass subclass", built(Point, SubPoint()), {}),
    ("Plain Python object, field is `A`", built(A, SimpleNamespace(a=1, extra=K)), {}),
    ("Raw dict, field is `A`", built(A, {"a": 1, "new": K}), {}),
    ("New key, field is a TypedDict", built(Row, {"a": 1, "new": K}), {}),
    ("New key, field is a union of TypedDicts", built(Union[Row, Row2], {"a": 1, "new": K}), {}),
    ("Deleted field, field is the model", built(SDKMessage, deleted()), {}),
    ("Deleted field, field is a union", built(Union[SDKMessage, B], deleted()), {}),
    ("String in an `int` field", built(int, K), {}),
    ("List in a `str` field", built(str, [K]), {}),
    ("Tuple in a `list` field", built(List[str], (K,)), {}),
    ("Third item in `tuple[int, int]`", built(Tuple[int, int], (1, 2, K)), {}),
    ("Value outside a `Literal`", built(Literal["x"], K), {}),
    ("Append to a default list, `exclude_unset=True`", appended(), {"exclude_unset": True}),
]

def dump(method, options):
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        try:
            out = str(method(**options))
        except Exception as error:
            return f"raised {type(error).__name__}", None, ""
    return ("yes" if seen else "no"), (K in out), "\n".join(str(w.message) for w in seen)

def table():
    rows = []
    for name, obj, options in CASES:
        w1, k1, text = dump(obj.model_dump, options)
        w2, k2, _ = dump(obj.model_dump_json, options)
        _, k3, _ = dump(obj.model_dump, {**options, "serialize_as_any": True})
        rows.append((name, w1, k1, w2, k2, k3, text))
    return rows

if __name__ == "__main__":
    word = {True: "kept", False: "LOST", None: "-"}
    print(f"pydantic {pydantic.VERSION}\n")
    print(f"{'case':<50} {'warns':<6} {'dict':<5} {'warns':<6} {'JSON':<5} serialize_as_any")
    rows = table()
    for name, w1, k1, w2, k2, k3, text in rows:
        print(f"{name:<50} {w1:<6} {word[k1]:<5} {w2:<6} {word[k2]:<5} {word[k3]}")
        if "--text" in sys.argv and text:
            print("    " + text.replace("\n", "\n    "))
    for warned in ("yes", "no"):
        lost = sum(1 for r in rows if r[1] == warned and r[2] is False)
        print(f"\nwarned: {warned:<4} {sum(1 for r in rows if r[1] == warned)} cases, {lost} lost data", end="")
    print()
