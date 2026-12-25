"""Five ways to write the same update tool, tested through three real frameworks.

Needs strict-required-fields.py and safe_update.py in the same folder, plus pydantic 2.14+ and
openai-agents, langchain + langchain-openai and pydantic-ai. No API key, no real model:
the fake LLM sends the shortest call the schema allows. MIT licence.

    python null-fixes.py
"""
import contextlib
import importlib.util
import io
import os
import sys
import threading
from http.server import ThreadingHTTPServer
from typing import Literal

HERE = os.path.dirname(os.path.abspath(__file__))


def load(file, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


base = load("strict-required-fields.py", "base")
safe_update = load("safe_update.py", "safe_update").safe_update
from pydantic import MISSING, BaseModel  # noqa: E402

START = {"email": "old@example.com", "phone": "+1 202-555-0143", "language": "de"}      # made up
record = {}
Text = str | None


def write_all(customer_id: str, email: Text = None, phone: Text = None, language: Text = None) -> str:
    record.update(email=email, phone=phone, language=language)
    return "saved"


def ignore_none(customer_id: str, email: Text = None, phone: Text = None, language: Text = None) -> str:
    new = {"email": email, "phone": phone, "language": language}
    record.update({k: v for k, v in new.items() if v is not None})
    return "saved"


def sentinel(customer_id: str, email: Text | MISSING = MISSING, phone: Text | MISSING = MISSING,
             language: Text | MISSING = MISSING) -> str:
    new = {"email": email, "phone": phone, "language": language}
    record.update({k: v for k, v in new.items() if v is not MISSING})
    return "saved"


class Changes(BaseModel):
    email: Text = None
    phone: Text = None
    language: Text = None


def fields_set(customer_id: str, changes: Changes) -> str:
    record.update(changes.model_dump(exclude_unset=True))      # same as looking at model_fields_set
    return "saved"


def clear_list(customer_id: str, email: Text = None, phone: Text = None, language: Text = None,
               clear_fields: list[Literal["email", "phone"]] | None = None) -> str:
    record.update(safe_update({"email": email, "phone": phone, "language": language}, clear_fields,
                              clearable={"email", "phone"}))
    return "saved"


FRAMEWORKS = {
    "LangChain": lambda strict: base.langchain_run(True, strict),
    "OpenAI Agents": lambda strict: base.agents_run("responses", strict_mode=strict),
    "Pydantic AI": lambda strict: base.pydantic_ai_run(True, strict),
}
shortest = base.shortest_call


def with_empty_strings(schema, root=None):
    """Some models fill a field nobody mentioned with "" instead of null. Both fit the schema."""
    return {k: "" if v is None and k in START and k not in base.SAID else v
            for k, v in shortest(schema, root).items()}


def outcome(tool, run, strict, case):
    record.clear()
    record.update(START)
    want = dict(START)
    base.SAID = {"customer_id": "c_1"}
    base.shortest_call = shortest
    if case == "remove phone":
        base.SAID.update({"clear_fields": ["phone"]} if tool is clear_list else {"phone": None})
        want["phone"] = None
    else:
        base.SAID["email"] = want["email"] = "new@example.com"
        if case == "change email, filler is empty text":
            base.shortest_call = with_empty_strings
    tool.__name__, tool.__doc__ = base.NAME, "Update a customer."
    base.update_customer = tool
    with contextlib.redirect_stderr(io.StringIO()):
        run(strict)
    if record == want:
        return "right"
    wrong = [k for k in START if record[k] != want[k]]
    return ", ".join(("wiped " if not record[k] else "kept ") + k for k in wrong)


if __name__ == "__main__":
    http = ThreadingHTTPServer(("127.0.0.1", 0), base.FakeLLM)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    base.URL = f"http://127.0.0.1:{http.server_port}"
    tools = [("write everything", write_all), ("ignore None", ignore_none), ("MISSING sentinel", sentinel),
             ("model_fields_set", fields_set), ("clear_fields list", clear_list)]
    for label, tool in tools:
        for strict in (True, False):
            for case in ("change email", "change email, filler is empty text", "remove phone"):
                results = {}
                for name, run in FRAMEWORKS.items():
                    try:
                        results[name] = outcome(tool, run, strict, case)
                    except Exception as e:
                        results[name] = f"{type(e).__name__}: {e}"[:160]
                same = len(set(results.values())) == 1
                shown = next(iter(results.values())) if same else str(results)
                print(f"{label:<19}strict {'on ' if strict else 'off'}  {case:<37}{shown}")
