"""safe_update: turn an AI agent's tool arguments into a patch that can't blank a field by accident.

    patch = safe_update({"email": email, "phone": phone}, clear=clear_fields, clearable={"phone"})
    db.update(customer_id, **patch)      # patch holds only what should change

- None, "" and empty lists or dicts mean "nobody mentioned it" and are left out of the patch.
- A field is only emptied when its name is in `clear`, and only if you put it in `clearable`.
- 0 and False are real values and stay in.
- Anything contradictory raises ValueError. Catch it and return the text to the model yourself,
  some frameworks end the run or hide it.

Run `python safe_update.py` for the tests. Python 3.10+, standard library only. MIT licence.
"""


def _is_blank(value):
    if isinstance(value, str):
        return not value.strip()
    return value is None or (isinstance(value, (list, tuple, set, dict)) and not value)


def safe_update(changes, clear=None, *, clearable=(), empty=None):
    """changes: every optional argument the tool received. Returns the fields to write.

    `empty` is what a cleared field becomes: None, or "" if your API clears with an empty string.
    """
    if isinstance(clear, str):
        clear = [clear]
    clear, clearable = list(dict.fromkeys(clear or [])), set(clearable)
    patch = {name: value for name, value in changes.items() if not _is_blank(value)}
    refused = [name for name in clear if name not in clearable]
    if refused:
        raise ValueError(f"Can't clear {', '.join(refused)}. Fields you can clear: {', '.join(sorted(clearable)) or 'none'}.")
    both = [name for name in clear if name in patch]
    if both:
        raise ValueError(f"{', '.join(both)}: got a new value and a request to clear it. Send only one of them.")
    return {**patch, **{name: empty for name in clear}}


def _test():
    can = {"clearable": {"email", "phone"}}
    ok = [
        ("one field named, nulls for the rest", ({"email": "a@b.c", "phone": None}, None), {"email": "a@b.c"}),
        ("empty strings for the rest", ({"email": "a@b.c", "phone": "", "note": "  "}, []), {"email": "a@b.c"}),
        ("empty list and dict", ({"tags": [], "extra": {}, "email": "a@b.c"}, None), {"email": "a@b.c"}),
        ("clear on purpose", ({"email": None, "phone": None}, ["phone"]), {"phone": None}),
        ("clear, with an empty string sent too", ({"phone": ""}, ["phone"]), {"phone": None}),
        ("clear one, set another", ({"email": "a@b.c", "phone": None}, ["phone"]), {"email": "a@b.c", "phone": None}),
        ("same name twice", ({}, ["phone", "phone"]), {"phone": None}),
        ("a bare string instead of a list", ({}, "phone"), {"phone": None}),
        ("0 and False are values", ({"credit": 0, "vip": False}, None), {"credit": 0, "vip": False}),
        ("nothing to do", ({"email": None}, None), {}),
    ]
    for name, (changes, clear), want in ok:
        before = dict(changes)
        got = safe_update(changes, clear, **can)
        assert got == want and changes == before, f"{name}: {got}"
    assert safe_update({}, ["phone"], empty="", **can) == {"phone": ""}
    for name, changes, clear in [("not clearable", {}, ["customer_id"]), ("nothing is clearable by default", {}, ["phone"]),
                                 ("set and cleared", {"phone": "1"}, ["phone"])]:
        try:
            safe_update(changes, clear, clearable=() if "default" in name else can["clearable"])
        except ValueError:
            continue
        raise AssertionError(name + ": should have been refused")
    print(f"{len(ok) + 4} tests passed")


if __name__ == "__main__":
    _test()
