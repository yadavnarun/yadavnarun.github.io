"""Did Claude stop because it ran out of max_tokens? One check for several libraries.

    from claude_cut_off import cut_off, CutOff
    reply = llm.invoke("...")
    if cut_off(reply):
        raise CutOff("raise max_tokens or lower the effort")

Works on: Anthropic SDK messages, LangChain messages and agent results, LiteLLM and
OpenAI-style chat responses, Pydantic AI run results. For openai-agents use
cut_off_by_count(), because the reason doesn't reach you there.

Standard library only. It imports none of those libraries.
"""

BAD = {"max_tokens", "length", "model_context_window_exceeded"}


class CutOff(Exception):
    """The reply is unfinished. Don't show it as final and don't run its tool calls."""


def _get(obj, name):
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def stop_reasons(reply):
    """Every stop reason found on a reply. Raises TypeError if there is none to read."""
    found = []
    messages = _get(reply, "messages") if isinstance(reply, dict) else None
    if messages:                                                  # LangChain agent result
        for msg in reversed(messages):                            # this turn only, not old ones
            if _get(msg, "type") == "human":
                break
            meta = _get(msg, "response_metadata") or {}
            found.append(meta.get("stop_reason") or meta.get("finish_reason"))
    elif isinstance(_get(reply, "response_metadata"), dict):      # LangChain message
        meta = _get(reply, "response_metadata")
        found.append(meta.get("stop_reason") or meta.get("finish_reason"))
    elif _get(reply, "choices"):                                  # LiteLLM, OpenAI chat
        found += [_get(choice, "finish_reason") for choice in _get(reply, "choices")]
    elif _get(_get(reply, "response"), "finish_reason"):          # Pydantic AI run result
        found.append(_get(_get(reply, "response"), "finish_reason"))
    else:                                                         # Anthropic SDK message
        found.append(_get(reply, "stop_reason"))
    found = [str(reason) for reason in found if reason]
    if not found:
        raise TypeError(f"no stop reason on {type(reply).__name__}, so I can't tell")
    return found


def cut_off(reply):
    return any(reason in BAD for reason in stop_reasons(reply))


def cut_off_by_count(output_tokens, max_tokens):
    """Second best: the reply used the whole limit. You must know the limit you sent.

    Streamed openai-agents runs report 0 tokens unless ModelSettings has include_usage=True.
    """
    if not max_tokens:
        raise ValueError("set max_tokens yourself, then this check has something to compare with")
    if not output_tokens:
        raise ValueError("no token count on this reply, set include_usage=True")
    return output_tokens >= max_tokens
