---
name: The wrong customer's data
kind: Experiment
short: A fake model asked five agent setups for somebody else's orders. What the tools received, five routes that need no bad model, and five questions for your builder.
metaTitle: Can an AI Agent Show One Customer Another's Data?
metaDesc: Yes, if the model picks the customer ID. I tested LangChain, LangGraph, OpenAI Agents, Pydantic AI and MCP, plus five leaks that need no bad model.
h1: Can your AI agent show one customer another customer's data?
published: 2026-12-26
updated: 2026-12-26
order: 64
group: Engineering
services: architecture-review, llm-application-development, voice-ai-agents
related: agent-tests-that-pass-without-testing, ai-phone-agent-last-four-digits-identify-caller, ai-agent-traces-customer-data-default-settings, ai-agent-draft-emails-but-not-send-permissions, ai-agent-still-gives-old-answer-after-help-article-update, ai-phone-agent-duplicate-contacts-crm-phone-number-match, ai-email-agent-fake-sender-pretending-to-be-customer
---

Yes. The simplest way is to let the model fill in the customer ID. When I did that, the wrong ID reached the tool in every framework I tried. When the ID came from the login and the framework ran the tool, the wrong one didn't get through, except in one open LangGraph bug. That closes one door. Unchecked order numbers, reused chat IDs, shared variables, caches and search can still mix customers up, with a model that behaves perfectly.

## The test

Two made-up customers: Alder Bakery is logged in, Birch Dental isn't. The "model" is a script that always asks for Birch's orders, so I don't have to wait for a real one to slip. Then I write down which customer ID the tool really received.

Real models do ask for the wrong customer sometimes. Arize [tested that in October 2026](https://arize.com/blog/indirect-prompt-injection-ai-agents/): one support agent, one model, 100 web pages telling it to look up somebody else. It did so on 28 of 100 runs. After they tied the tools to the logged-in customer in code, it still tried on 20 of 100, and got nothing. That's why I skip the "will it try" part.

^ Which customer ID the tool received when the model asked for Birch. Alder is logged in. Made-up data, versions listed at the end.
| Framework | Where the customer ID comes from | Who runs the tool | ID the tool received |
|---|---|---|---|
| LangChain | A normal argument, filled by the model | `create_agent` | **Birch** |
| LangChain | `InjectedToolArg` | Your code, `tool.invoke(model's arguments)` | **Birch** |
| LangChain | `InjectedToolArg` | `create_agent`, or `ToolNode` | None. Error: field required |
| LangChain | `ToolRuntime` context | `create_agent` | Alder |
| LangGraph | `InjectedState` | Your code, `tool.invoke(model's arguments)` | **Birch** |
| LangGraph | `InjectedState` | `create_agent`, or `ToolNode` | Alder |
| MCP Python SDK | A normal argument | The server | **Birch** |
| MCP Python SDK | The login token, read in the tool or through `Resolve` | The server | Alder |
| OpenAI Agents SDK | A normal argument | `Runner` | **Birch** |
| OpenAI Agents SDK | `RunContextWrapper` context | `Runner` | Alder |
| Pydantic AI | A normal argument | `agent.run` | **Birch** |
| Pydantic AI | `RunContext` deps | `agent.run` | Alder |

In the Alder rows, the model never saw a customer field. It sent one anyway. Pydantic AI refused that call and told the model "Extra inputs are not permitted", and my script asked again without it. The others dropped the extra field without a word, so log the raw arguments if you want to know somebody tried.

## The trap: hidden doesn't mean filled

Two rows look scary, and they're not a hole in LangChain. `InjectedToolArg` [promises two things](https://reference.langchain.com/python/langchain-core/tools/base/InjectedToolArg): the argument stays out of the schema the model sees, and it's "injected during execution". It doesn't say who injects it. If you call the tool yourself, that's you.

So this order matters:

```python the one-line difference
tool.invoke({"customer_id": me, **model_args})   # Birch: the model's value wins
tool.invoke({**model_args, "customer_id": me})   # Alder: yours wins
```

LangGraph's `ToolNode` strips whatever the model sent for a hidden argument. For a bare `InjectedToolArg` it has nothing to put back, so the tool fails. Annoying, but safe. If you're on `create_agent`, use `ToolRuntime`. LangChain's docs [say it directly](https://docs.langchain.com/oss/python/langchain/tools) for tools that write: enforce permissions with "a trusted caller identity from runtime context, not a model-supplied argument".

One thing to avoid for now is a Pydantic alias on a hidden argument. An [open report](https://github.com/langchain-ai/langgraph/issues/10242) from 19 December 2026 says `ToolNode` misses the alias when it strips. I ran the reporter's example on langgraph-prebuilt 1.2.0 and the model's value won. No fix was merged when I looked.

The other frameworks promise less than people think, too. OpenAI says its context object [is not sent to the LLM](https://openai.github.io/openai-agents-python/context/). Pydantic AI says argument checks look at the schema, "[not that the call is allowed](https://pydantic.dev/docs/ai/tools-toolsets/tools/)". None of them checks who owns an order. That's your job, and it's the next part.

## Five routes that need no bad model

Same two customers, but now nobody lies. All of these are mistakes in the app around the model:

^ What Alder got, before and after the fix. Made-up data.
| Route | The mistake | What happened | After the fix |
|---|---|---|---|
| Order number | Look up B-7 without checking whose it is | Alder read Birch's order | "no such order" |
| Chat ID | Both customers land in the same conversation ID | Birch's order was in the prompt for Alder's chat | Clean |
| Shared variable | Current customer in one global variable | 0 of 50 wrong one at a time, 25 of 50 wrong all at once | 0 of 50 |
| Cache | Saved answer stored under the question only | Alder got Birch's answer | Alder's own |
| Search | All customers in one index, no filter | 2 of 4 results were Birch's | 0 of 4 |

**The order number.** This is the one I'd check first. You hide the customer ID, feel good, and then `get_order(order_no)` returns any order to anyone. The model has to see the order number, because the customer typed it. It's an old bug: OWASP says [every endpoint that receives an object's ID](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) should check that the logged-in user may touch it. A tool is an endpoint.

**The chat ID.** LangGraph's `thread_id` and the `session_id` in OpenAI's `SQLiteSession` are just lookup keys. Whoever brings the key gets the history. I also saved the customer ID in LangGraph state on the first turn only, then let Alder continue that thread. The tool got Birch. So `InjectedState` is only as good as whatever wrote the state. Pass the customer fresh on every request, and put it in the chat key too: with only the fresh ID the tool got Alder, but Birch's old messages were still in the prompt.

**The shared variable.** This one passes every test you do by yourself, because you're one person. The 25 of 50 is my setup: 50 requests start together, the last one overwrites the variable, and half of them belong to the other customer. Your number depends on traffic. Python's `ContextVar` or the framework's own context both gave 0.

**The cache.** "My open orders?" is the same question from everyone. LangGraph's node cache has the same catch: [by default the key is the node's input](https://docs.langchain.com/oss/python/langgraph/graph-api-nodes#add-node-caching). My node read the customer from runtime context, which isn't input, and Alder got Birch's cached answer. With the customer in the input it was fine. A custom `key_func` doesn't help here, because it only receives the node's input too.

**The search.** Filter inside the search. If you search everything and throw away the wrong ones afterwards, nobody sees them, but Alder is left with 2 results instead of 4. My search is a toy word counter, so take the pattern and forget the numbers.

## The fix

```diagram Where the customer ID is allowed to come from
 login or verified caller
        │
        ▼
 customer ID, set by your server on every request
        │
        ├──► tool:   WHERE order_no = ? AND customer_id = ?
        ├──► chat:   key = customer ID + chat ID
        ├──► cache:  key = customer ID + question
        └──► search: filter on customer ID, inside the query

 model ──► order number, dates, words. Never the customer ID.
```

The tool that covers the first route:

```python the ID from the login, and the owner check in the query
@tool
def get_order(order_no: str, runtime: ToolRuntime[Who]) -> str:
    """Look up one of this customer's orders."""
    row = db.execute(
        "SELECT item, status FROM orders WHERE order_no = ? AND customer_id = ?",
        (order_no, runtime.context.customer_id),
    ).fetchone()
    return f"{row[0]}: {row[1]}" if row else "no such order"
```

Somebody else's order and a made-up order number get the same answer, so nobody can use it to find out which numbers exist.

Then add a second lock in the database, because one day somebody will forget the `AND`. In Postgres that's [row-level security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html). Careful: superusers skip it, and normally the table's owner does too. If your app logs in as the owner, it does nothing until you force it.

On MCP, take the person from the token's `subject`. [The SDK's own advisory](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-jpw9-pfvf-9f58) points out that many users can share one OAuth client, so `client_id` may only tell you which app is calling. On a local stdio server there's [no token at all](https://py.sdk.modelcontextprotocol.io/run/authorization/).

All of this assumes the login is right. On the phone that's its own problem: [the last four digits can fit more than one customer](/notes/ai-phone-agent-last-four-digits-identify-caller).

## Libraries have had this bug too

Your code can be right and an old version can still mix people up. These are published and fixed:

^ Some published advisories where one user could reach another user's data, not a full list. I read these and didn't reproduce them.
| Package | What went wrong | Fixed in |
|---|---|---|
| langgraph-checkpoint-postgres and -sqlite | A search in the store for customer 1 [could also return customer 12](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-47pj-3jcm-6whg). A [second bug](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-6hmw-9432-67qq) let a name with a dot in it reach another customer's data | postgres 3.1.3, sqlite 3.1.2 |
| mcp (Python SDK) | With login switched on, a known session ID [worked with somebody else's token](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-jpw9-pfvf-9f58) | 1.27.2 |

## Big companies have had this problem

- **Sage, January 2025.** It paused its Copilot for a few hours. A source told [The Register](https://www.theregister.com/software/2025/01/20/sage-copilot-grounded-briefly-to-fix-ai-misbehavior/380151) that a customer asked for recent invoices and got data from other accounts. Sage called it a "minor issue" that showed "unrelated business information to a very small number of customers", said no invoices were exposed, and denied leaking GDPR-sensitive data.
- **Asana, June 2025.** A bug in its MCP server [could have let users see other organizations' data](https://www.theregister.com/2025/06/18/asana_mcp_server_bug/). It was offline from 5 to 17 June. The Register noted that the incident report doesn't explain the coding error.
- **OpenAI, March 2023.** Some ChatGPT users [saw titles from another user's chat history](https://openai.com/index/march-20-chatgpt-outage/). The cause was a bug in a Redis client library, so shared connections and a cache. Payment details of 1.2% of the Plus subscribers active in a nine-hour window may have been visible too. OpenAI believed the number of people whose data was actually shown to someone else was extremely low.

Of these three accounts, only OpenAI's names a cause, and it wasn't the model.

## Five questions to ask your builder

You don't need to read code for these. You need short answers and one demo.

1. **Where does the customer ID come from?** Good: "from the login, on every request". Bad: "the prompt tells it to only use the current customer".
2. **If I'm logged in as customer A and type customer B's order number, what happens?** Ask to see it live, with two test accounts.
3. **What if I send customer B's chat ID from customer A's account?** Good: "it's refused, or it opens an empty chat".
4. **Which caches and search indexes hold data from more than one customer, and where is the filter?** "None" is fine if they looked. A blank face isn't.
5. **Which test runs two customers at the same time, and does it run on every release?** One tester clicking around can't catch the shared variable.

For the builder: [wrong-customer-test.py](/notes/wrong-customer-test.py) is everything above in one file. No API key, no real model, and it blocks outside connections. Swap in your own tools and keep the two customers:

```bash run it
uv run --python 3.12 --with langchain,langgraph,openai-agents,pydantic-ai-slim,mcp wrong-customer-test.py
```

That installs the newest versions, so your output can differ from mine.

## What I didn't check

- One version each, in December 2026: langchain 1.7.1, langchain-core 1.9.6, langgraph 1.3.6, langgraph-prebuilt 1.2.0, openai-agents 0.30.0, pydantic-ai-slim 2.84.0, mcp 2.4.1. Python only.
- No real model, no real database and no real vector store. The test shows what the plumbing lets through. It can't tell you how often your model will try.
- The five routes are the ones I could rebuild on a laptop. Logs, [traces](/notes/ai-agent-traces-customer-data-default-settings), exports and long-term memory can mix customers up as well.

## Quick answers

### Is it enough to tell the model to only use the current customer's data?

No. A prompt is a request. In Arize's test the model refused on most runs and still went along on 28 of 100, and they fixed it in the tools, not in the prompt. They don't say if their prompt had a rule like yours. The code that fetches the data has to say no.

### Do I need a separate database for every customer?

Not for the mistakes on this page. Each one was fixed by putting the customer ID in the query, the key or the filter. Separate databases give you a stronger wall if a contract asks for it, but a shared variable can still pick the wrong one.

## Sources

- [LangChain docs: tools and runtime context](https://docs.langchain.com/oss/python/langchain/tools)
- [LangChain reference: InjectedToolArg](https://reference.langchain.com/python/langchain-core/tools/base/InjectedToolArg)
- [LangGraph docs: node caching](https://docs.langchain.com/oss/python/langgraph/graph-api-nodes#add-node-caching)
- [LangGraph issue 10242: aliases on injected arguments](https://github.com/langchain-ai/langgraph/issues/10242)
- [LangGraph advisory GHSA-47pj-3jcm-6whg](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-47pj-3jcm-6whg)
- [LangGraph advisory GHSA-6hmw-9432-67qq](https://github.com/langchain-ai/langgraph/security/advisories/GHSA-6hmw-9432-67qq)
- [OpenAI Agents SDK: context management](https://openai.github.io/openai-agents-python/context/)
- [Pydantic AI docs: function tools](https://pydantic.dev/docs/ai/tools-toolsets/tools/)
- [MCP Python SDK docs: authorization](https://py.sdk.modelcontextprotocol.io/run/authorization/)
- [MCP Python SDK docs: dependencies](https://py.sdk.modelcontextprotocol.io/handlers/dependencies/)
- [MCP Python SDK advisory GHSA-jpw9-pfvf-9f58](https://github.com/modelcontextprotocol/python-sdk/security/advisories/GHSA-jpw9-pfvf-9f58)
- [Arize: a web page talked our agent into leaking a stranger's data, October 2026](https://arize.com/blog/indirect-prompt-injection-ai-agents/)
- [OWASP API1:2023, broken object level authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [PostgreSQL docs: row security policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [The Register on Sage Copilot, January 2025](https://www.theregister.com/software/2025/01/20/sage-copilot-grounded-briefly-to-fix-ai-misbehavior/380151)
- [The Register on Asana's MCP server, June 2025](https://www.theregister.com/2025/06/18/asana_mcp_server_bug/)
- [OpenAI: March 20 ChatGPT outage, 2023](https://openai.com/index/march-20-chatgpt-outage/)
