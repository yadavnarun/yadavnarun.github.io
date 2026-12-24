"""A Pydantic field that is a dict in your code and a key/value list in the schema.

  python pairs-to-dict.py      # prints both sides and runs the checks

The model is asked for [{"key": "math", "value": 3}], which has fixed
field names, so a closed schema can describe it. Your code gets {"math": 3}. Needs pydantic 2.9 or newer.
"""
import json
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ValidationError


def pairs_to_dict(value: Any) -> Any:
    if isinstance(value, dict):          # your own code and tests can still pass a dict
        return value
    out = {}
    for pair in value if isinstance(value, list) else [value]:
        if not isinstance(pair, dict) or pair.keys() != {"key", "value"} or not isinstance(pair["key"], str):
            raise ValueError('expected a list of {"key": ..., "value": ...}')
        if pair["key"] in out:           # a dict would silently keep only the last one
            raise ValueError(f"key {pair['key']!r} appears twice")
        out[pair["key"]] = pair["value"]
    return out


class IntPair(BaseModel):
    key: str
    value: int


class Report(BaseModel):
    scores: Annotated[dict[str, int], BeforeValidator(pairs_to_dict, json_schema_input_type=list[IntPair])]


if __name__ == "__main__":
    print("schema:", json.dumps(Report.model_json_schema()["properties"]["scores"]))
    answer = '{"scores": [{"key": "math", "value": 3}, {"key": "art", "value": 5}]}'
    report = Report.model_validate_json(answer)
    print("parsed:", report.scores)
    assert report.scores == {"math": 3, "art": 5}
    assert Report(scores={"math": 3}).scores == {"math": 3}
    assert Report.model_validate_json('{"scores": []}').scores == {}
    assert Report.model_validate_json(report.model_dump_json()) == report
    for bad in ('[{"key": "a", "value": 1}, {"key": "a", "value": 2}]', '[{"key": "a"}]', '[{"key": [], "value": 1}]', '["a"]', '"a"', "null",
                '[{"key": "a", "value": "x"}]'):
        try:
            Report.model_validate_json('{"scores": %s}' % bad)
        except ValidationError as e:
            print("rejected:", bad, "->", e.errors()[0]["msg"])
        else:
            raise SystemExit(f"accepted {bad}")
