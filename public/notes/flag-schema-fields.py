"""Flag Pydantic fields that LLM structured output may drop, rewrite or reject.

  python flag-schema-fields.py mymodels.py:Ticket   # your own model
  python flag-schema-fields.py                      # built-in example

Reads the model's JSON schema, nothing else: no network, no key, no LLM library.
Exits with 1 if a field can only ever be {} in some libraries, so it can sit in CI.
The rules were checked against the library versions in the note, December 2026.
"""
import importlib.util, sys
from typing import Optional

from pydantic import BaseModel, Field

LIMITS = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
          "minLength", "maxLength", "pattern", "minItems", "maxItems")


class Example(BaseModel):
    scores: dict[str, int]
    history: Optional[list[dict[str, str]]] = None
    rating: int = Field(ge=1, le=5)
    share: float = Field(gt=0, lt=1)
    code: str = Field(min_length=3, max_length=8)
    priority: str = "normal"


def flag(schema):
    """Yield (level, path, message) for one JSON schema."""
    defs = schema.get("$defs", {})

    def walk(node, path, seen):
        if not isinstance(node, dict):
            return
        if ref := node.get("$ref"):
            name = ref.split("/")[-1]
            if name not in seen:
                yield from walk(defs.get(name, {}), path, seen | {name})
        if path and not any(k in node for k in ("type", "$ref", "anyOf", "oneOf", "allOf", "enum", "const")):
            yield "untyped", path, "no type (Any): Anthropic's helper raises ValueError"
        extra = node.get("additionalProperties")
        if node.get("type") == "object" and not node.get("properties"):
            if extra in (None, False) and not node.get("patternProperties"):
                yield "EMPTY", path, "object with no fields: {} is all that a closed schema allows"
            else:
                yield "DICT", path, "open-ended keys: use a key/value list, or a model if you know the keys"
        elif node.get("properties") and extra not in (None, False):
            yield "note", path, 'extra="allow": strict schemas have no room for undeclared keys'
        if found := [k for k in LIMITS if k in node]:
            hard = [k for k in found if k.startswith("exclusive")]
            yield "limit", path, ", ".join(f"{k}={node[k]}" for k in found) + (
                ": use ge/le for Gemini's response_schema" if hard else ": may be text or ignored, validate the answer")
        if node.get("default") is not None:
            yield "default", path, f"default={node['default']!r}: some send it as text, OpenAI strict requires the field"
        for name, child in node.get("properties", {}).items():
            yield from walk(child, f"{path}.{name}".lstrip("."), seen)
        for key in ("anyOf", "oneOf", "allOf", "prefixItems"):
            for child in node.get(key, []):
                yield from walk(child, path, seen)
        yield from walk(node.get("items"), path + "[]", seen)
        yield from walk(extra, path + "{}", seen)

    yield from walk(schema, "", frozenset())


def load(spec):
    path, _, name = spec.rpartition(":")
    module_spec = importlib.util.spec_from_file_location("reader_models", path)
    module = importlib.util.module_from_spec(module_spec)
    sys.modules["reader_models"] = module
    module_spec.loader.exec_module(module)
    return getattr(module, name)


if __name__ == "__main__":
    model = load(sys.argv[1]) if len(sys.argv) > 1 else Example
    found = list(dict.fromkeys(flag(model.model_json_schema())))
    for level, path, message in found:
        print(f"{level:8}{path or '(the model itself)':20}{message}")
    if not found:
        print("nothing to flag")
    sys.exit(any(level in ("DICT", "EMPTY") for level, _, _ in found))
