# Tests for money_error.py. All replies are made up in the vendors' documented or reported shapes.
# Run from the folder that has both files:  python3 money_error_test.py
import time

from money_error import sort_error

LOW = "Your credit balance is too low to access the Anthropic API. Please go to Plans & Billing to upgrade or purchase credits."
QUOTA = "You exceeded your current quota, please check your plan and billing details."


def openai(code, type_="insufficient_quota", message="x"):
    return {"error": {"message": message, "type": type_, "param": None, "code": code}}


def claude(type_, message, **more):
    return {"type": "error", "error": {"type": type_, "message": message, **more}}


def google(status, message):
    return {"error": {"code": 429, "status": status, "message": message}}


CASES = [
    # name, arguments, wanted
    ("OpenAI, old code", dict(status=429, body=openai("insufficient_quota")), "no_money"),
    ("OpenAI, new code", dict(status=429, body=openai("credit_balance_exhausted")), "no_money"),
    ("OpenAI, new code, other type", dict(status=429, body=openai("credit_balance_exhausted", "billing")), "no_money"),
    ("OpenAI, key limit you set", dict(status=429, body=openai("api_key_spend_limit_exceeded", "x")), "no_money"),
    ("OpenAI, busy", dict(status=429, body=openai("rate_limit_exceeded", "rate_limit_error")), "too_busy"),
    ("OpenAI, slow down", dict(status=429, body=openai("slow_down", "rate_limit_error")), "too_busy"),
    ("OpenAI, bad key", dict(status=401, body=openai("invalid_api_key", "invalid_request_error")), "bad_key"),
    ("Claude, low credit as 400", dict(status=400, body=claude("invalid_request_error", LOW)), "no_money"),
    ("Claude, 402", dict(status=402, body=claude("billing_error", "x")), "no_money"),
    ("Claude, limit you set", dict(status=400, body=claude(
        "invalid_request_error", "You have reached your specified API usage limits. You will regain access on x.")), "no_money"),
    ("Claude, monthly cap", dict(status=429, body=claude(
        "rate_limit_error", "x", details={"error_code": "enforced_spend_limit_reached"})), "no_money"),
    ("Claude, busy", dict(status=429, body=claude("rate_limit_error", "x")), "too_busy"),
    ("Claude, overloaded", dict(status=529, body=claude("overloaded_error", "x")), "too_busy"),
    ("Claude, broken request", dict(status=400, body=claude("invalid_request_error", "max_tokens: Field required")), "other"),
    ("Gemini, 402", dict(status=402, body={"error": {"code": "payment_required", "message": "x"}}), "no_money"),
    ("Gemini, reported 429", dict(status=429, body=google("RESOURCE_EXHAUSTED", "Your prepayment credits are depleted.")), "no_money"),
    ("Gemini, busy, but the text says billing", dict(status=429, body=google("RESOURCE_EXHAUSTED", QUOTA)), "too_busy"),
    ("Gemini, daily quota", dict(status=429, body={"error": {"code": "quota_exceeded", "message": "x"}}), "too_busy"),
    ("ElevenLabs, no credits", dict(status=400, body={"detail": {"status": "quota_exceeded", "message": "x"}}), "no_money"),
    ("ElevenLabs, no credits as 401", dict(status=401, body={"detail": {"status": "quota_exceeded"}}), "no_money"),
    ("Retell API", dict(status=402, body={"status": "error", "message": "Credit balance exhausted, please top up to continue."}), "no_money"),
    ("Retell call", dict(error="credit_exhausted"), "no_money"),
    ("Retell spending limit", dict(error="budget_reached"), "no_money"),
    ("Retell normal hangup", dict(error="user_hangup"), "other"),
    ("Vapi call", dict(error="call.start.error-subscription-insufficient-credits"), "no_money"),
    ("Vapi, voice provider empty", dict(error="pipeline-error-eleven-labs-quota-exceeded"), "no_money"),
    ("Vapi, busy", dict(error="pipeline-error-openai-429-rate-limit-reached"), "too_busy"),
    ("n8n run", dict(error="Execution limit reached. Consider upgrading your plan."), "no_money"),
    ("Make run", dict(error="OperationsLimitExceededError"), "no_money"),
    ("Twilio number, vendor named", dict(status=403, body={"code": 20005, "message": "x"}, vendor="twilio"), "no_money"),
    ("same number, no vendor", dict(status=403, body={"code": 20005, "message": "x"}), "other"),
    ("WhatsApp", dict(status=400, body={"error": {"code": 131042, "message": "x"}}, vendor="whatsapp"), "no_money"),
    ("bare 402", dict(status=402), "no_money"),
    ("bare 429", dict(status=429), "too_busy"),
    ("bare 500", dict(status=500, body="<html>oops</html>"), "other"),
    ("JSON as text", dict(status=429, body='{"error": {"code": "credit_balance_exhausted"}}'), "no_money"),
    ("status logged as text", dict(status="402"), "no_money"),
    ("whole error logged as text", dict(error="Error code: 429 - {'error': {'message': 'x', 'code': 'credit_balance_exhausted'}}"), "no_money"),
    ("nothing at all", dict(), "other"),
    # Your customer can type anything. A vendor that repeats it in some other field must not page you.
    ("customer text in another field", dict(status=400, body={"error": {"message": "bad input", "code": "bad_input"},
                                                              "input": "insufficient_quota " + LOW}), "other"),
]


class SDKError(Exception):
    def __init__(self, status_code, body):
        super().__init__("wrapped")
        self.status_code, self.body = status_code, body


def wrapped():
    try:
        try:
            raise SDKError(429, openai("credit_balance_exhausted")["error"])
        except SDKError as e:
            raise RuntimeError("agent step failed") from e
    except RuntimeError as e:
        return e


CASES.append(("SDK error inside another error", dict(error=wrapped()), "no_money"))

deep = {"error": {}}
x = deep["error"]
for _ in range(5000):
    x["error"] = {}
    x = x["error"]
loop = SDKError(500, None)
loop.__cause__ = loop
CASES += [("5,000 levels deep", dict(status=500, body=deep), "other"),
          ("50 MB of text", dict(status=500, body="a" * 50_000_000), "other"),
          ("50,000 open brackets", dict(status=500, body="[" * 50_000), "other"),
          ("error that causes itself", dict(error=loop), "other")]

failed = 0
for name, args, want in CASES:
    start = time.monotonic()
    got = sort_error(**args)
    slow = time.monotonic() - start > 2
    if got != want or slow:
        failed += 1
        print(f"FAIL {name}: got {got}, wanted {want}{', slow' if slow else ''}")
print(f"{len(CASES) - failed} of {len(CASES)} passed")
raise SystemExit(bool(failed))
