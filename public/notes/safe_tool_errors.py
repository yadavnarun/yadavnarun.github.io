"""safe_tool_errors.py: one error format for agent tools. The model gets a useful message, your log gets
the real exception. Standard library only. Works with `def` and `async def` tools.
Not with generators, or a plain `def` that returns a coroutine: those fail after the wrapper is done.

    from safe_tool_errors import ToolProblem, safe_tool

    @safe_tool(error=ToolError)          # your framework's "show this text to the model" exception
    def get_order(order_id: int) -> str:
        '''Look up one order.'''
        order = db.find(order_id)        # a crash in here: generic text for the model, traceback in the log
        if order is None:                # something the model can act on: you write the text
            raise ToolProblem("order_not_found", f"There is no order {order_id}.",
                              "Ask the customer to read the number again.", retry="after_fix")
        return order.status

error=      Anthropic  anthropic.lib.tools.ToolError
            LangChain  langchain_core.tools.ToolException, and handle_tool_error=True on the tool
            LiveKit    livekit.agents.ToolError
            MCP        mcp.server.mcpserver.exceptions.ToolError
            Pydantic   pydantic_ai.ToolFailed
            leave it out for Google Gen AI and the OpenAI Agents SDK
writes=True for tools that change something: the message then says it may have gone through.
"""
import functools, inspect, json, logging, uuid

log = logging.getLogger("tool_errors")
RETRY = ("after_fix", "later", "no")

# Exceptions that frameworks use as signals (pause for approval, stay silent, try again). Never swallow these.
SIGNALS = {"GraphBubbleUp",                                                   # LangGraph interrupts
           "ApprovalRequired", "CallDeferred", "ModelRetry", "ToolFailed",    # Pydantic AI
           "StopResponse",                                                    # LiveKit
           "MCPError"}                                                        # MCP


def error_text(code, message, fix, retry, **extra):
    if retry not in RETRY:
        raise ValueError(f"retry must be one of {RETRY}")
    return json.dumps({"error": {"code": code, "message": message, "fix": fix, "retry": retry, **extra}}, ensure_ascii=False)


class ToolProblem(Exception):
    """A failure you saw coming. The model reads every word, so never put str(some_exception) in here."""

    def __init__(self, code, message, fix, retry="no"):
        super().__init__(error_text(code, message, fix, retry))


def _signal(exc, error):
    return (error is not None and isinstance(exc, error)) or any(c.__name__ in SIGNALS for c in type(exc).__mro__)


def _for_model(exc, name, error, writes):
    if isinstance(exc, ToolProblem):
        text = str(exc)
    else:
        ref = uuid.uuid4().hex[:8]
        log.error("tool %s failed, ref %s", name, ref, exc_info=exc)
        if writes:
            text = error_text("internal", f"{name} failed on our side. It may have gone through before it failed.",
                              "Don't call it again. Check whether it worked, or tell the user you can't confirm it.", "no", ref=ref)
        else:
            text = error_text("internal", f"{name} failed on our side.",
                              "Don't call it again with the same arguments. Tell the user it isn't working right now.", "no", ref=ref)
    if error is not None:
        return error(text)
    problem = ToolProblem.__new__(ToolProblem)
    Exception.__init__(problem, text)
    return problem


def safe_tool(error=None, writes=False):
    def wrap(fn):
        name = fn.__name__
        # The new exception is raised after the except block, so it doesn't carry the old one in __context__.
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def run(*args, **kwargs):
                try:
                    return await fn(*args, **kwargs)
                except Exception as exc:
                    if _signal(exc, error):
                        raise
                    problem = _for_model(exc, name, error, writes)
                raise problem
        else:
            @functools.wraps(fn)
            def run(*args, **kwargs):
                try:
                    return fn(*args, **kwargs)
                except Exception as exc:
                    if _signal(exc, error):
                        raise
                    problem = _for_model(exc, name, error, writes)
                raise problem
        return run
    return wrap


def openai_errors(tools):
    """For the OpenAI Agents SDK, which hides wrong arguments and stops on unknown tools:

        RunConfig(tool_not_found_behavior="return_error_to_model", tool_error_formatter=openai_errors(tools))
    """
    schemas = {t.name: t.params_json_schema for t in tools}

    def format_error(args):
        if args.kind == "tool_not_found":
            return error_text("unknown_tool", f"There is no tool called {args.tool_name}.",
                              f"Use one of: {', '.join(sorted(schemas))}.", "after_fix")
        if args.kind != "tool_exception":
            return None                                # the SDK's own text
        if isinstance(args.error, ToolProblem):
            return str(args.error)
        if type(args.error).__name__ == "ModelBehaviorError" and args.tool_name in schemas:
            schema = schemas[args.tool_name]
            wanted = ", ".join(f"{k} ({v.get('type', 'see the schema')}{', required' if k in schema.get('required', []) else ''})"
                               for k, v in schema.get("properties", {}).items())
            return error_text("bad_arguments", f"The arguments for {args.tool_name} were not valid.",
                              f"Send a JSON object with: {wanted or 'no arguments'}.", "after_fix")
        return None
    return format_error
