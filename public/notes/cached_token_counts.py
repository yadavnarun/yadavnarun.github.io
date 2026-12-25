"""Split any LLM usage object into new, cache-read and cache-written input tokens.

    from cached_token_counts import split_input
    counts = split_input(response.usage)      # or usage_metadata, or a plain dict
    counts.total, counts.new, counts.read, counts.write

total = new + read + write, whatever the library calls its fields. Add the counts of several
requests with `+`. One file, standard library only. It counts tokens and knows nothing about prices.

Knows the usage objects of: the Anthropic, OpenAI (Chat and Responses) and Google Gen AI SDKs,
LangChain, LiteLLM, OpenAI Agents, Pydantic AI and LiveKit Agents. Checked on 25 December 2026.
LangChain with Claude needs langchain-anthropic 1.3.5 or newer: 1.3.4 lists the cache writes twice.
Doesn't know: Anthropic's `iterations` (compaction, advisor), Bedrock, OpenTelemetry attributes.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class InputTokens:
    total: int
    read: "int | None"                 # None means the library didn't report it, which isn't the same as 0
    write: "int | None"

    @property
    def new(self) -> int:
        return self.total - (self.read or 0) - (self.write or 0)

    def __add__(self, other: "InputTokens") -> "InputTokens":
        def add(a, b):
            return None if a is None and b is None else (a or 0) + (b or 0)
        return InputTokens(self.total + other.total, add(self.read, other.read), add(self.write, other.write))


def _get(obj, *names):
    """The first of these fields that has a value, from an object or a dict."""
    for name in names:
        value = obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)
        if value is not None:
            return value
    return None


def split_input(usage) -> InputTokens:
    if usage is None:
        raise ValueError("no usage at all. When streaming, ask for it (stream_options, stream_usage, include_usage)")

    # Google. Tool-use prompt tokens are part of the request but not of prompt_token_count.
    total = _get(usage, "prompt_token_count", "promptTokenCount")
    if total is not None:
        read = _get(usage, "cached_content_token_count", "cachedContentTokenCount")
        if read is not None and read > total:
            read = None                # LangChain's source says this happens with Google Search and can't be trusted
        total += _get(usage, "tool_use_prompt_token_count", "toolUsePromptTokenCount") or 0
        return InputTokens(total, read, None)

    # OpenAI Chat, LiteLLM, LiveKit. This has to come before Anthropic: LiteLLM also has a field
    # called cache_read_input_tokens, but its prompt_tokens already includes those.
    total = _get(usage, "prompt_tokens")
    if total is not None:
        details = _get(usage, "prompt_tokens_details") or {}
        return _checked(total,
                        _first(_get(details, "cached_tokens"), _get(usage, "prompt_cached_tokens", "cache_read_input_tokens")),
                        _first(_get(details, "cache_write_tokens", "cache_creation_tokens"),
                               _get(usage, "cache_creation_tokens", "cache_creation_input_tokens")))

    total = _get(usage, "input_tokens")
    if total is None:
        raise ValueError(f"I don't know this usage object: {type(usage).__name__}")

    # LangChain (input_token_details, singular). Keys can start with a service tier, like priority_cache_read.
    details = _get(usage, "input_token_details")
    if details is not None:
        # One answer fills only some of these keys. A sum over several requests can have them all, so add them up.
        tiers = ("", "priority_", "flex_")
        ttl = ("ephemeral_5m_input_tokens", "ephemeral_1h_input_tokens")
        return _checked(total, _sum(details, *(tier + "cache_read" for tier in tiers)),
                        _sum(details, *(tier + "cache_creation" for tier in tiers), *ttl))

    # OpenAI Responses and OpenAI Agents (input_tokens_details, plural).
    details = _get(usage, "input_tokens_details")
    if details is not None:
        return _checked(total, _get(details, "cached_tokens"), _get(details, "cache_write_tokens"))

    # Pydantic AI, then LiveKit's session usage.
    for read, write in (("cache_read_tokens", "cache_write_tokens"), ("input_cached_tokens", "input_cache_creation_tokens")):
        if _get(usage, read, write) is not None:
            return _checked(total, _get(usage, read), _get(usage, write))

    # Anthropic itself: the only one where input_tokens leaves the cached tokens out.
    read, write = _get(usage, "cache_read_input_tokens"), _get(usage, "cache_creation_input_tokens")
    return InputTokens(total + (read or 0) + (write or 0), read, write)


def _sum(obj, *names):
    values = [v for v in (_get(obj, name) for name in names) if v is not None]
    return sum(values) if values else None


def _first(*values):
    return next((v for v in values if v is not None), None)


def _checked(total, read, write) -> InputTokens:
    counts = InputTokens(total, read, write)
    if counts.new < 0:
        raise ValueError(f"cached tokens ({read} read, {write} written) are more than the input ({total}), "
                         "so this total doesn't include them, or it's Gemini with Google Search and the count is wrong")
    return counts
