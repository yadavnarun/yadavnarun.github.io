"""Run each SDK's streaming calls against cut-stream-server.py and print what comes back.

    python cut-stream-server.py &                                   # terminal 1
    python cut-stream-matrix.py                                     # terminal 2, all endings
    python cut-stream-matrix.py clean drop                          # only these endings

Install what you want to test: openai anthropic google-genai litellm openai-agents
langchain langchain-openai langchain-anthropic "pydantic-ai-slim[openai,anthropic]".
Rows whose package is missing are skipped. Only talks to 127.0.0.1.
"""
import asyncio, json, logging, os, sys, warnings

os.environ.update(LITELLM_LOCAL_MODEL_COST_MAP="True", LANGSMITH_TRACING="false", OPENAI_AGENTS_DISABLE_TRACING="1",
                  PYDANTIC_AI_NO_BANNER="1")
warnings.filterwarnings("ignore")
logging.disable(logging.CRITICAL)
HOST = os.environ.get("CUT_SERVER", "http://127.0.0.1:8399")
KEY = "not-a-key"
ASK = [{"role": "user", "content": "refund order A1"}]
PROPS = {"type": "object", "properties": {"order_id": {"type": "string"}, "amount": {"type": "integer"}},
         "required": ["order_id", "amount"]}
ran = []                                     # what the tool was really called with


def refund(order_id: str, amount: int) -> str:
    """Refund an order.

    Args:
        order_id: the order
        amount: how much
    """
    ran.append(amount)
    return "refunded"


# --- the SDK calls: each returns what you would be holding afterwards ---

def openai_client(cls="OpenAI"):
    import openai
    return getattr(openai, cls)(api_key=KEY, base_url=HOST + "/v1", max_retries=0)

CHAT_TOOLS = [{"type": "function", "function": {"name": "refund", "parameters": PROPS}}]
RESP_TOOLS = [{"type": "function", "name": "refund", "parameters": PROPS, "strict": False}]
ANT_TOOLS = [{"name": "refund", "input_schema": PROPS}]

def openai_chat_raw(m):
    args, finish = "", None
    for c in openai_client().chat.completions.create(model=m, messages=ASK, tools=CHAT_TOOLS, stream=True):
        finish = c.choices[0].finish_reason or finish
        for t in c.choices[0].delta.tool_calls or []:
            args += t.function.arguments or ""
    return f"args {args!r}, finish_reason {finish}"

def openai_chat_helper(m):
    with openai_client().chat.completions.stream(model=m, messages=ASK, tools=CHAT_TOOLS) as s:
        c = s.get_final_completion().choices[0]
    return f"args {c.message.tool_calls[0].function.arguments!r}, finish_reason {c.finish_reason}"

def openai_responses_raw(m):
    args, last = "", None
    for e in openai_client().responses.create(model=m, input="hi", tools=RESP_TOOLS, stream=True):
        last = e.type
        if e.type == "response.function_call_arguments.delta":
            args += e.delta
    return f"args {args!r}, last event {last}"

def openai_responses_helper(m):
    with openai_client().responses.stream(model=m, input="hi", tools=RESP_TOOLS) as s:
        r = s.get_final_response()
    return f"args {r.output[0].arguments!r}, status {r.status}"

def anthropic_client():
    import anthropic
    return anthropic.Anthropic(api_key=KEY, base_url=HOST, max_retries=0)

def anthropic_raw(m):
    args, stop = "", None
    for e in anthropic_client().messages.create(model=m, max_tokens=99, messages=ASK, tools=ANT_TOOLS, stream=True):
        if e.type == "content_block_delta":
            args += e.delta.partial_json
        if e.type == "message_delta":
            stop = e.delta.stop_reason
    return f"args {args!r}, stop_reason {stop}"

def anthropic_helper(m):
    with anthropic_client().messages.stream(model=m, max_tokens=99, messages=ASK, tools=ANT_TOOLS) as s:
        r = s.get_final_message()
    return f"input {r.content[0].input}, stop_reason {r.stop_reason}"

def gemini_raw(m):
    from google import genai
    c = genai.Client(api_key=KEY, http_options={"base_url": HOST})
    text, call, finish = "", None, None
    for r in c.models.generate_content_stream(model=m, contents="hi"):
        finish = r.candidates[0].finish_reason or finish
        for p in r.candidates[0].content.parts:
            text += p.text or ""
            call = p.function_call.args if p.function_call else call
    return f"text {text!r}, call {call}, finish_reason {finish and finish.value}"

def litellm_chat(m):
    import litellm
    litellm.suppress_debug_info = True
    args, finish = "", None
    for c in litellm.completion(model="openai/" + m, api_base=HOST + "/v1", api_key=KEY, messages=ASK, tools=CHAT_TOOLS,
                                stream=True, num_retries=0, max_retries=0):
        finish = c.choices[0].finish_reason or finish
        for t in c.choices[0].delta.tool_calls or []:
            args += t.function.arguments or ""
    return f"args {args!r}, finish_reason {finish}"

def litellm_anthropic(m):
    import litellm
    litellm.suppress_debug_info = True
    args, finish = "", None
    for c in litellm.completion(model="anthropic/" + m, api_base=HOST, api_key=KEY, messages=ASK, tools=CHAT_TOOLS,
                                stream=True, num_retries=0, max_retries=0):
        finish = c.choices[0].finish_reason or finish
        for t in c.choices[0].delta.tool_calls or []:
            args += t.function.arguments or ""
    return f"args {args!r}, finish_reason {finish}"

def lc_model(kind, m):
    if kind == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=m, api_key=KEY, base_url=HOST + "/v1", max_retries=0)
    from langchain_anthropic import ChatAnthropic
    return ChatAnthropic(model=m, api_key=KEY, base_url=HOST, max_retries=0)

def lc_stream(kind):
    def run(m):
        total = None
        for c in lc_model(kind, m).bind_tools([refund]).stream("hi"):
            total = c if total is None else total + c
        meta = total.response_metadata
        return f"tool_calls {[t['args'] for t in total.tool_calls]}, reason {meta.get('finish_reason') or meta.get('stop_reason')}"
    return run


# --- the agent loops: these run the tool for you ---

def lc_agent(kind):
    def run(m):
        from langchain.agents import create_agent
        text = ""
        for msg, _ in create_agent(lc_model(kind, m), tools=[refund]).stream({"messages": ASK}, stream_mode="messages"):
            text += msg.text if msg.type.startswith("AI") or msg.type == "ai" else ""
        return f"answer {text!r}"
    return run

def anthropic_runner(m):
    from anthropic import beta_tool
    r = anthropic_client().beta.messages.tool_runner(model=m, max_tokens=99, messages=ASK, tools=[beta_tool(refund)], stream=True)
    for stream in r:
        for _ in stream:
            pass
    last = stream.get_final_message()
    return f"last message {[b.type for b in last.content]}, stop_reason {last.stop_reason}"

def openai_agents(api):
    def run(m):
        import agents
        agents.set_tracing_disabled(True)
        cls = agents.OpenAIChatCompletionsModel if api == "chat" else agents.OpenAIResponsesModel
        model = cls(model=m, openai_client=openai_client("AsyncOpenAI"))
        async def go():
            r = agents.Runner.run_streamed(agents.Agent(name="a", tools=[agents.function_tool(refund)], model=model), "hi")
            async for _ in r.stream_events():
                pass
            return r.final_output
        return f"answer {asyncio.run(go())!r}"
    return run

def pydantic_agent(kind):
    def run(m):
        from pydantic_ai import Agent
        if kind == "anthropic":
            from pydantic_ai.models.anthropic import AnthropicModel as M
            from pydantic_ai.providers.anthropic import AnthropicProvider
            import anthropic
            p = AnthropicProvider(anthropic_client=anthropic.AsyncAnthropic(api_key=KEY, base_url=HOST, max_retries=0))
        else:
            from pydantic_ai.providers.openai import OpenAIProvider
            if kind == "chat":
                from pydantic_ai.models.openai import OpenAIChatModel as M
            else:
                from pydantic_ai.models.openai import OpenAIResponsesModel as M
            p = OpenAIProvider(openai_client=openai_client("AsyncOpenAI"))
        async def go():
            async with Agent(M(m, provider=p), tools=[refund]).run_stream("hi") as r:
                return await r.get_output()
        return f"answer {asyncio.run(go())!r}"
    return run


CASES = {
    "Anthropic, stream=True": anthropic_raw,
    "Anthropic, get_final_message()": anthropic_helper,
    "Gemini, generate_content_stream": gemini_raw,
    "LangChain ChatAnthropic.stream": lc_stream("anthropic"),
    "LangChain ChatOpenAI.stream": lc_stream("openai"),
    "LiteLLM, Anthropic behind it": litellm_anthropic,
    "LiteLLM, OpenAI chat behind it": litellm_chat,
    "OpenAI chat, stream=True": openai_chat_raw,
    "OpenAI chat, get_final_completion()": openai_chat_helper,
    "OpenAI Responses, stream=True": openai_responses_raw,
    "OpenAI Responses, get_final_response()": openai_responses_helper,
    "AGENT Anthropic tool_runner(stream=True)": anthropic_runner,
    "AGENT LangChain create_agent, Anthropic": lc_agent("anthropic"),
    "AGENT LangChain create_agent, OpenAI chat": lc_agent("openai"),
    "AGENT OpenAI Agents SDK, chat": openai_agents("chat"),
    "AGENT OpenAI Agents SDK, Responses": openai_agents("responses"),
    "AGENT Pydantic AI, Anthropic": pydantic_agent("anthropic"),
    "AGENT Pydantic AI, OpenAI chat": pydantic_agent("chat"),
    "AGENT Pydantic AI, OpenAI Responses": pydantic_agent("responses"),
}


def attempt(fn, model):
    """-> (error name or None, what came back, amounts the tool was called with)"""
    ran.clear()
    try:
        out, err = fn(model), None
    except ModuleNotFoundError as e:
        return "SKIPPED", str(e), []
    except Exception as e:
        out, err = str(e).replace("\n", " ")[:110], type(e).__name__
    return err, out, list(ran)


if __name__ == "__main__":
    for ending in sys.argv[1:] or ["full", "clean", "close", "drop", "lie"]:
        print(f"\n== {ending} ==")
        for name, fn in CASES.items():
            err, out, tool = attempt(fn, ending)
            if err == "SKIPPED":
                print(f"{name:42} skipped: {out}")
                continue
            print(f"{name:42} {'RAISED ' + err + ': ' if err else ''}{out}" + (f"  | TOOL RAN WITH {tool}" if tool else ""))
