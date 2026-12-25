# Is this error "no money", "too busy", "bad key" or something else?
# Give it an exception from an LLM SDK, or a status and body you logged, or a call-ended reason.
#   no_money  a person has to pay or raise a limit. Don't retry. Page someone, use the fallback.
#   too_busy  wait and retry.
#   bad_key   a person has to fix the key.
#   other     everything else. Not a promise that it's harmless.
# Standard library only. Codes come from the vendors' pages as read on 26 December 2026, plus a few that
# users reported or that older replies had.
#
#   from money_error import sort_error
#   try: client.responses.create(...)
#   except Exception as e:
#       if sort_error(e) == "no_money": page_someone(e); use_fallback()
#
# Or from a shell:  python3 money_error.py 429 '{"error": {"code": "credit_balance_exhausted"}}'
import json
import re

MAX_TEXT = 4000   # never scan more than this much error text
MAX_DEPTH = 6     # nested bodies and wrapped exceptions
CODE_IN_TEXT = r"""["'](?:code|type|error_code)["']\s*:\s*["']([a-z0-9_.-]{1,80})["']"""   # JSON or a Python dict in a log line

NO_MONEY = {
    # OpenAI. Its page lists these as 429, except the third, which users reported
    "credit_balance_exhausted", "insufficient_quota", "billing_hard_limit_reached",
    "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
    "api_key_spend_limit_exceeded", "organization_usage_limit_exceeded",
    # Anthropic
    "billing_error", "enforced_spend_limit_reached",
    # Gemini, ElevenLabs
    "payment_required", "insufficient_credits", "payment_issue",
    # Retell: disconnection_reason
    "credit_exhausted", "budget_reached", "no_valid_payment",
    # Vapi: endedReason
    "call.start.error-subscription-insufficient-credits", "call.start.error-subscription-frozen",
    # Make
    "operationslimitexceedederror",
}
# Plain numbers mean different things at different vendors, so these only count if you name the vendor.
# Twilio's four mean "account inactive or suspended". An empty balance does that, and so does a policy problem.
NO_MONEY_NUMBERS = {
    "twilio": {"10001", "10003", "20005", "30002"},
    "telnyx": {"20100"},
    "whatsapp": {"131042"},
}
NO_MONEY_ENDINGS = ("-out-of-credits", "-quota-exceeded", "-exceeded-quota")   # Vapi, voice and model providers
NO_MONEY_TEXT = (
    "credit balance is too low to access",          # Anthropic, a plain 400 with no code of its own
    "you have reached your specified api usage limits",             # Anthropic, a limit you set, a 400
    "you have reached your specified workspace api usage limits",   # the same for one workspace
    "your prepayment credits are depleted",         # Gemini, reported as a 429
    "credit balance exhausted",                     # Retell, 402
    "execution limit reached. consider upgrading",  # n8n Cloud
)
TOO_BUSY = {"rate_limit_exceeded", "rate_limit_error", "slow_down", "too_many_requests",
            "overloaded_error", "server_is_overloaded", "resource_exhausted"}
BAD_KEY = {"invalid_api_key", "authentication_error", "authentication", "unauthenticated"}


def _words(x, depth=0):
    """Every short code-like value under the keys that vendors use for codes."""
    if depth > MAX_DEPTH:
        return
    if isinstance(x, dict):
        for k in ("code", "type", "status", "error_code", "endedReason", "disconnection_reason"):
            v = x.get(k)
            if isinstance(v, (str, int)) and not isinstance(v, bool):
                yield str(v)[:200].lower()
        for k in ("error", "details", "detail", "body"):
            yield from _words(x.get(k), depth + 1)
    elif isinstance(x, list):
        for v in x[:10]:
            yield from _words(v, depth + 1)


def _messages(x, depth=0):
    """Only the vendor's own message fields, so a code inside your customer's text doesn't count."""
    if depth > MAX_DEPTH:
        return
    if isinstance(x, str):
        yield x[:MAX_TEXT].lower()
    elif isinstance(x, dict):
        for k in ("message", "error", "details", "detail", "body"):
            yield from _messages(x.get(k), depth + 1)
    elif isinstance(x, list):
        for v in x[:10]:
            yield from _messages(v, depth + 1)


def sort_error(error=None, status=None, body=None, vendor=None):
    words, texts, seen = set(), [], 0
    if isinstance(status, str) and re.fullmatch(r"[1-5]\d\d", status):   # logs often keep it as text
        status = int(status)
    if isinstance(error, str):                       # a call-ended reason, or a logged error text
        words.add(error[:200].strip().lower())
        texts.append(error[:MAX_TEXT].lower())
        words.update(re.findall(CODE_IN_TEXT, texts[0]))
    while isinstance(error, BaseException) and seen < MAX_DEPTH:   # SDK errors, and wrappers around them
        for name in ("status_code", "code", "type"):
            v = getattr(error, name, None)
            if isinstance(v, int) and 100 <= v <= 599:
                status = status or v
            elif isinstance(v, (str, int)):
                words.add(str(v)[:200].lower())
        for name in ("body", "details"):
            v = getattr(error, name, None)
            words.update(_words(v))
            texts.extend(_messages(v))
        if not isinstance(getattr(error, "body", None), (dict, str)):   # LiteLLM: only text, with the JSON in it
            text = str(error)[:MAX_TEXT].lower()
            texts.append(text)
            words.update(re.findall(CODE_IN_TEXT, text))
        error, seen = error.__cause__ or (None if error.__suppress_context__ else error.__context__), seen + 1
    if isinstance(body, (str, bytes)):
        body = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
        try:
            body = json.loads(body) if len(body) <= 100_000 else body[:MAX_TEXT]
        except (ValueError, RecursionError):
            pass
    words.update(_words(body))
    texts.extend(_messages(body))

    # The code beats the status. "Too many requests" is also what an empty OpenAI account says.
    if words & (NO_MONEY | NO_MONEY_NUMBERS.get((vendor or "").lower(), set())) or any(w.endswith(NO_MONEY_ENDINGS) for w in words):
        return "no_money"
    if any(t in text for text in texts for t in NO_MONEY_TEXT):
        return "no_money"
    if "quota_exceeded" in words and status != 429:  # ElevenLabs: no credits. Gemini's 429: daily quota, so wait.
        return "no_money"
    if status == 402:
        return "no_money"
    if status == 401 or words & BAD_KEY:
        return "bad_key"
    if status in (429, 503, 529) or words & TOO_BUSY or any(w.endswith("rate-limit-reached") for w in words):
        return "too_busy"
    return "other"


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    if not a:
        sys.exit("usage: python3 money_error.py STATUS 'BODY'   or   python3 money_error.py CALL_ENDED_REASON")
    print(sort_error(status=int(a[0]), body=a[1] if len(a) > 1 else None) if re.fullmatch(r"[1-5]\d\d", a[0])
          else sort_error(a[0]))
