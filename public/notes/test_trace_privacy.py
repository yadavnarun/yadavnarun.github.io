"""No customer text in our traces. An example for the OpenAI Agents SDK (openai-agents 0.30.0).

Put it next to trace_canary.py and run it with the same settings as production:

    OPENAI_AGENTS_TRACE_INCLUDE_SENSITIVE_DATA=false python test_trace_privacy.py

or with pytest. Without that setting it fails. Swap in your own agent. For another library,
change the two lines marked EXPORTER and FLUSH.
"""
import json

from agents import Agent, OpenAIChatCompletionsModel, Runner, flush_traces, function_tool
from agents import set_tracing_export_api_key
from agents.tracing.processors import default_exporter
from openai import AsyncOpenAI

from trace_canary import Collector


def answer(message):
    return {"id": "1", "object": "chat.completion", "created": 1, "model": "fake",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": None, **message}}]}


def test_no_customer_text_in_traces():
    with Collector(replies={"/v1/chat/completions": []}) as c:
        # Fake the model over HTTP. A stubbed model class can skip the very spans you test.
        call = {"id": "call_1", "type": "function", "function": {
            "name": "find_order", "arguments": json.dumps({"order_id": c.marker("tool args")})}}
        c.replies["/v1/chat/completions"] += [
            answer({"tool_calls": [call]}), answer({"content": c.marker("reply")})]
        set_tracing_export_api_key("dummy")
        default_exporter().endpoint = c.url + "/traces"                     # EXPORTER

        @function_tool
        def find_order(order_id: str) -> str:
            return c.marker("tool result")

        client = AsyncOpenAI(base_url=c.url + "/v1", api_key="dummy")
        agent = Agent(name="Support", instructions=c.marker("system"), tools=[find_order],
                      model=OpenAIChatCompletionsModel("fake", client))
        result = Runner.run_sync(agent, c.marker("user"))
        flush_traces()                                                      # FLUSH
    assert result.final_output == c.marker("reply")
    assert len(c.markers) == 5
    c.check()


if __name__ == "__main__":
    test_no_customer_text_in_traces()
    print("no customer text in the traces")
