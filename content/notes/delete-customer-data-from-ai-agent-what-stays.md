---
name: Deleted, but still there
kind: Experiment
short: I hid a marker word in a chat, deleted the chat with each library's own method, and searched for the word again. It survived most of them.
metaTitle: Delete Customer Data From an AI Agent: What Stays Behind
metaDesc: What LangGraph, OpenAI Agents SDK and Pydantic AI still keep after a delete, tested with a marker word. Plus a script and an erasure checklist.
h1: A customer asks you to delete their data. What does your AI agent still keep?
published: 2026-12-25
updated: 2026-12-25
order: 63
group: Engineering
services: llm-application-development, architecture-review
related: ai-agent-traces-customer-data-default-settings, zero-data-retention-features-that-still-store-data, mask-customer-data-before-llm-what-gets-through, how-long-to-keep-ai-agent-call-recordings-transcripts-logs, ai-agent-still-gives-old-answer-after-help-article-update, undo-ai-agent-changes-crm-records-restore-window
---

Usually more than you'd think. Deleting the chat removes the chat. It can leave old snapshots of the conversation, summaries, long-term memory, the customer's other chats, logs, traces, backups and the model provider's copy. In my tests, removing messages in LangGraph left them in five older checkpoints, and clearing an OpenAI Agents SDK SQLite session left the text readable inside the database file. Each has a fix, below.

## What survived each delete

I planted a random marker word in a made-up chat ("My door code is ..."), deleted it with each library's own method, and searched again. The model replies were fakes, and nothing could reach the internet.

^ Run on 25 December 2026: LangGraph 1.3.6, OpenAI Agents SDK 0.30.0, Pydantic AI 2.84.0. Only the OpenAI-hosted row is from the docs.
| What you call | What its docs promise | Where the marker still was |
|---|---|---|
| LangGraph `RemoveMessage` | Removes it from the current state. ["Messages can still appear in earlier checkpoints."](https://docs.langchain.com/oss/python/langgraph/add-memory) | 5 old checkpoints, the summary, long-term memory, the customer's second chat |
| LangGraph `delete_thread()` | "Delete all checkpoints and writes associated with a thread ID" | Gone from that chat. Still in long-term memory and the second chat |
| LangGraph `store.delete()` | "Delete an item." | Nowhere, once both chats were deleted too (in-memory store) |
| OpenAI Agents SDK `SQLiteSession.clear_session()` | ["Clear all items for this session."](https://openai.github.io/openai-agents-python/ref/memory/sqlite_session/) | The library returns 0 messages. The text is still in the database file |
| OpenAI Agents SDK `SQLiteSession.pop_item()` | "Remove and return the most recent item" | Same as above |
| OpenAI Agents SDK `OpenAIConversationsSession.clear_session()` | It deletes the conversation, and for that OpenAI says ["Items in the conversation will not be deleted."](https://developers.openai.com/api/reference/resources/conversations/methods/delete) | On OpenAI's side, going by that sentence |
| Pydantic AI history processor | ["The stored conversation only ever grows"](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/conversation_store.py) | The model no longer got it. The store still had it |
| Pydantic AI `ConversationStore.delete()` | "Don't rely on `delete` alone to erase a conversation's messages unless your backend says it does." | Nowhere in the in-memory store, unless someone had forked the chat |

None of this is a secret. The LangGraph and Pydantic AI docs say it outright. The trouble is that "delete" in your admin panel sounds like all of it.

## LangGraph: the old versions are the point

LangGraph saves a checkpoint at every step so you can go back in time. `RemoveMessage` makes a new version without the message, and the old versions stay. I could still read the door code with `get_state_history()`, which is a normal documented call:

```text agent-erasure-probe.py, shortened
LangGraph, after RemoveMessage(REMOVE_ALL_MESSAGES)
  marker in the current messages                            False
  marker in the current summary                             True
  old checkpoints that still show it                        5
  same customer's other chat (chat-2) still has it          True
  long-term store still has it                              True
```

So use `delete_thread()` for an erasure request, and know its limits:

- **It works per chat, not per customer.** You need a list of every thread ID that belongs to the person. If you don't store that mapping today, start there.
- **It doesn't touch the long-term store.** Whatever your agent "remembered" needs its own `store.delete()`.
- **A summary is a copy.** Mine sat in the same thread, so `delete_thread()` got it. If yours is in a CRM field or your own table, it won't.

I ran the in-memory saver. The database ones weren't installed here, so I read their source instead. In [SQLite 3.2.0](https://github.com/langchain-ai/langgraph/blob/checkpointsqlite%3D%3D3.2.0/libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/__init__.py), `delete_thread()` deletes from two tables. In [Postgres 3.3.0](https://github.com/langchain-ai/langgraph/blob/checkpointpostgres%3D%3D3.3.0/libs/checkpoint-postgres/langgraph/checkpoint/postgres/__init__.py) it deletes from three. Neither touches the long-term store.

**The SQLite version of that store leaves the embeddings.** Its [vector table](https://github.com/langchain-ai/langgraph/blob/checkpointsqlite%3D%3D3.2.0/libs/checkpoint-sqlite/langgraph/store/sqlite/base.py) counts on SQLite to delete them along with the item, and SQLite only does that when `PRAGMA foreign_keys` is on. I found nothing in the store that turns it on. I ran its table definition and its DELETE on plain SQLite: the item was gone, the vector row stayed, with the customer's namespace in it. It's a [known open issue](https://github.com/langchain-ai/langgraph/issues/8757). Search hides it, so you'd only see it by counting rows.

## The deleted row that's still in the file

When SQLite deletes a row, it normally marks the space as free and leaves the bytes. Its docs say deleted content can [be recovered "by a hacker or by forensic analysis"](https://www.sqlite.org/lang_vacuum.html) until you run `VACUUM`. There's also a second file, ending in `-wal`, with recent writes. `SQLiteSession` turns that mode on.

After `clear_session()` the library returned nothing, and the marker was in the `-wal` file 5 times. When I stopped the app, that file went away and the marker was in the main database. In another run, with the app left open, it took somewhere between 300 and 1,000 new messages before the `-wal` file no longer had it. A quiet app can keep it a lot longer.

Whether you see this depends on how your SQLite was built. A setting called [`secure_delete`](https://www.sqlite.org/pragma.html#pragma_secure_delete) overwrites deleted bytes with zeros. I switched it in the same Python for this table:

^ Times the marker was found after clearing the session, by SQLite setting
| secure_delete | In the -wal file, app running | In the database, app stopped, short message | Same, 20 KB message |
|---|---|---|---|
| Off, like the Python I tested (installed by uv) | 5 | 1 | 1 |
| Fast, like the Python that comes with my Mac | 4 | 0 | **1** |
| On, like [Debian's build](https://sources.debian.org/src/sqlite3/3.46.1-7%2Bdeb13u2/debian/rules/) | 4 | 0 | 0 |

The -wal column is for the short message. The same code can be clean on a Debian server and not on your laptop. And with every setting, the `-wal` file still had it while the app was running.

The fix that worked for me, after the delete:

```python run it in a quiet moment, on every SQLite file the agent uses
import sqlite3

db = sqlite3.connect("file:chats.db?mode=rw", uri=True)  # fails on a wrong path
db.execute("VACUUM")
busy, _, _ = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
db.close()
if busy:
    raise SystemExit("another connection is busy, try again later")
```

After that: 0 in the database, and no `-wal` file. It also worked while the app was connected but idle. With another connection in the middle of a read, it said busy and the text stayed, so don't skip that check. `VACUUM` rewrites the whole file and needs free disk space, up to twice the size of the database.

LangGraph's SQLite saver uses the same `-wal` mode, and someone [measured the same leftovers there](https://github.com/langchain-ai/langgraph/issues/9362) in October, and the same difference between SQLite builds. Postgres has its own version: a DELETE ["does not immediately remove the old version of the row"](https://www.postgresql.org/docs/current/routine-vacuuming.html). A later vacuum frees the space.

I don't know if a regulator would care about free pages on your server. But that file gets copied into backups and onto laptops, so I'd clean it.

One more: don't use a phone number or email as the session ID. With `AdvancedSQLiteSession`, the ID was still in two bookkeeping tables after `clear_session()`.

## When OpenAI holds the chat

`OpenAIConversationsSession` keeps the history on OpenAI's servers. I pointed it at a fake server, and `clear_session()` sent exactly one request: `DELETE /v1/conversations/conv_1`. That's the call whose docs say the items will not be deleted. The [data controls page](https://developers.openai.com/api/docs/guides/your-data) lists conversation items as kept "until deleted", and [another page](https://developers.openai.com/api/docs/guides/conversation-state) says they don't get the usual 30 day expiry.

So I'd list the items, [delete each one](https://developers.openai.com/api/reference/resources/conversations/subresources/items/methods/delete), and only then delete the conversation. I haven't tried this on a real account, so check that the items are gone, or ask OpenAI.

## Pydantic AI: ask your backend

A history processor changes what the model sees. The stored message stays. `delete()` removed it from the in-memory store, but a fork of the chat kept it until I deleted the fork as well.

For databases it depends. The [2.84.0 docs](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/src/pydantic_ai_harness/pydantic_ai_harness/conversation_store/README.md) say the SQLite and Postgres stores also delete messages nobody else uses. For MongoDB: "Its entries and messages stay." I read that and didn't run it.

If you save `all_messages()` to your own file or table instead, there's no delete method. It's your row to find.

## Now the rest of the app

I built a tiny app with a chat database, a log line, a local trace file and one backup. I cleared the session and ran `VACUUM`:

```text four files, one clean
app.log          marker 1x
backup.db        marker 2x
chats.db         clean
traces.jsonl     marker 1x
```

^ The one-page map. Provider rows are from official docs, read on 25 December 2026.
| Place | What to do |
|---|---|
| Chat history | Delete every thread or session of that customer, forks and copies too. Then clean the file |
| Long-term memory, summaries, CRM notes | Delete by customer ID. Search for text the agent wrote about them |
| Vector rows | Delete by ID, then count rows. A text search can't find a name inside an embedding |
| Logs | Delete, or keep them short. Better: never write message text there |
| Traces | [Find out which tools get them](/notes/ai-agent-traces-customer-data-default-settings). LangSmith [deletes by trace ID](https://docs.langchain.com/langsmith/data-purging-compliance), and it's "not instant" |
| Test sets, exports, tickets, laptops | Search them for real chats |
| Anthropic API | [Deleted within 30 days](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), with exceptions like the Files API and policy violations (page dated 1 July 2026) |
| Gemini API | Prompts are [kept 55 days](https://ai.google.dev/gemini-api/docs/usage-policies) for abuse monitoring. Stored interactions: [55 days paid, 1 day free](https://ai.google.dev/gemini-api/docs/interactions-overview), or delete them by ID |
| OpenAI API | [Abuse logs up to 30 days](https://developers.openai.com/api/docs/guides/your-data), longer if the law requires it or to protect against harm. Stored responses at least 30 days by default. Files, vector stores and conversations until deleted |
| Backups | Write down when each one expires. Redo the deletion after every restore |

Backups hide in managed services too. A Pinecone backup is ["a static copy"](https://docs.pinecone.io/guides/manage-data/backups-overview) of an index, so deleting a vector today doesn't change yesterday's. With Postgres archiving you can [go back to any moment since the base backup](https://www.postgresql.org/docs/current/continuous-archiving.html), including the one before you deleted.

Zero data retention helps with some provider copies, not all. Which features still store data is in [this note](/notes/zero-data-retention-features-that-still-store-data).

## What the rules say about backups and vendors

I'm an engineer and this isn't legal advice. These are the sentences I'd show your lawyer:

- **Time.** You have to tell the person what you did ["without undue delay and in any event within one month"](https://gdpr-info.eu/art-12-gdpr/) (GDPR Article 12(3)). Complex cases can get two more months.
- **Not always.** [Article 17](https://gdpr-info.eu/art-17-gdpr/) has exceptions, like a legal duty to keep something, or legal claims.
- **Tell the others.** You must communicate the erasure ["to each recipient to whom the personal data have been disclosed, unless this proves impossible or involves disproportionate effort"](https://gdpr-info.eu/art-19-gdpr/) (Article 19). The UK regulator, the ICO, [says](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure/) recipients include processors, so that's your hosting, tracing and model vendors.
- **Vendors have to help.** A processor's contract must say it ["assists the controller"](https://gdpr-info.eu/art-28-gdpr/) with these requests (Article 28(3)(e)).
- **Backups count.** The ICO says you take steps "to ensure erasure from backup systems as well as live systems". If a backup can't be overwritten right away, "the key issue is to put the backup data 'beyond use'", and you must be "absolutely clear with individuals" about it.

I read the ICO page in an archived copy from 17 December 2026. It says the guidance is under review because of a new UK law.

764 organisations answered European regulators' questions about how they handle erasure. [The report](https://www.edpb.europa.eu/system/files/2026-02/edpb_cef-report_2025_right-to-erasure_en.pdf), adopted in February 2026, says many had no specific procedure for backups. It recommends that you "verify that erasure has been carried out and be able to demonstrate such erasure". That's what the marker is for.

## Test your own agent

[agent-erasure-probe.py](/notes/agent-erasure-probe.py) reruns the library tests above with whatever you have installed. The vector table, the overwriting run and the busy-connection check were separate. It also searches your own folders:

```text two ways to use it
python agent-erasure-probe.py
python agent-erasure-probe.py scan ./staging-data ZQDOORCODE7731
```

For the second one, tell your staging agent the marker, let it use its tools, delete that test customer the way you would for a real one, then scan the data, log and backup folders. It reads `.gz` files, and it fails if a file or folder can't be read. It can't see encrypted text, other compression or embeddings, and it doesn't log in to your vendors. Search those by hand. It can also miss a word that SQLite split across two pages (21 of 5,000 long test messages), so put the marker in several messages.

```text erasure checklist, copy it
BEFORE A REQUEST COMES
[ ] One table maps each customer to all thread, session, response,
    conversation, file, vector and trace IDs
[ ] Session IDs are random, not phone numbers or emails
[ ] A list of every vendor that receives chat text, and how each deletes
[ ] Backup expiry is written down, in days

FOR EACH REQUEST
[ ] Identity checked, date received noted, legal exceptions checked
[ ] All threads and sessions deleted, including forks and copies
[ ] Long-term memory, summaries and CRM notes deleted
[ ] Vector rows deleted and counted
[ ] Logs, traces, test sets and exports searched
[ ] Provider files, responses and conversation items deleted by ID
[ ] Vendors told
[ ] SQLite: VACUUM and WAL checkpoint done
[ ] Customer ID added to the "delete again after a restore" list
[ ] Customer told what was deleted, what stays, and until when

EVERY RELEASE
[ ] Marker planted, test customer deleted, all stores searched
```

The "delete again" list has to keep an ID, so keep only that.

## What I didn't test

- One version of each library, Python only, on one Mac.
- No real provider, vector database or tracing vendor. Those rows are what their docs say.
- The database savers of LangGraph and the database stores of Pydantic AI are read, not run.
- I looked for one exact word. A summary that rephrases your customer won't match a search, so check summaries by ID.

## Quick answers

### Does deleting a LangGraph thread delete everything about a user?

No. It deletes the checkpoints and writes of one thread. Other threads and the long-term store stay, and you delete those separately.

### Do I have to delete a customer from backups?

The ICO says steps have to cover backups too. If they can't be overwritten yet, the data has to be put beyond use until they are, and you tell the customer. Ask your lawyer about your country.

### Are embeddings personal data?

Ask your lawyer that one too. I'd treat them like the text they came from: delete them with it, and count the rows afterwards.

## Sources

- [LangGraph docs: add and manage memory](https://docs.langchain.com/oss/python/langgraph/add-memory)
- [LangGraph SQLite saver 3.2.0, source](https://github.com/langchain-ai/langgraph/blob/checkpointsqlite%3D%3D3.2.0/libs/checkpoint-sqlite/langgraph/checkpoint/sqlite/__init__.py)
- [LangGraph SQLite store 3.2.0, source](https://github.com/langchain-ai/langgraph/blob/checkpointsqlite%3D%3D3.2.0/libs/checkpoint-sqlite/langgraph/store/sqlite/base.py)
- [LangGraph Postgres saver 3.3.0, source](https://github.com/langchain-ai/langgraph/blob/checkpointpostgres%3D%3D3.3.0/libs/checkpoint-postgres/langgraph/checkpoint/postgres/__init__.py)
- [LangGraph issue 8757: deleted items leave their embeddings](https://github.com/langchain-ai/langgraph/issues/8757)
- [LangGraph issue 9362: deleted text stays in the SQLite files](https://github.com/langchain-ai/langgraph/issues/9362)
- [OpenAI Agents SDK 0.30.0: SQLiteSession source](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/memory/sqlite_session.py)
- [OpenAI Agents SDK 0.30.0: OpenAIConversationsSession source](https://github.com/openai/openai-agents-python/blob/v0.30.0/src/agents/memory/openai_conversations_session.py)
- [OpenAI API reference: delete a conversation](https://developers.openai.com/api/reference/resources/conversations/methods/delete)
- [OpenAI: data controls and retention](https://developers.openai.com/api/docs/guides/your-data)
- [OpenAI: conversation state](https://developers.openai.com/api/docs/guides/conversation-state)
- [Pydantic AI 2.84.0: conversation store source](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/pydantic_ai_slim/pydantic_ai/conversation_store.py)
- [Pydantic AI 2.84.0: SQLite, Postgres and MongoDB stores](https://github.com/pydantic/pydantic-ai/blob/v2.84.0/src/pydantic_ai_harness/pydantic_ai_harness/conversation_store/README.md)
- [SQLite: VACUUM](https://www.sqlite.org/lang_vacuum.html)
- [SQLite: PRAGMA secure_delete](https://www.sqlite.org/pragma.html#pragma_secure_delete)
- [SQLite: write-ahead logging](https://sqlite.org/wal.html)
- [PostgreSQL: routine vacuuming](https://www.postgresql.org/docs/current/routine-vacuuming.html)
- [PostgreSQL: continuous archiving](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [LangSmith: data purging](https://docs.langchain.com/langsmith/data-purging-compliance)
- [Anthropic: how long data is stored](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)
- [Google: Gemini API usage policies](https://ai.google.dev/gemini-api/docs/usage-policies)
- [Google: stored interactions](https://ai.google.dev/gemini-api/docs/interactions-overview)
- [Pinecone: backups](https://docs.pinecone.io/guides/manage-data/backups-overview)
- [ICO: right to erasure](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure/)
- [EDPB: report on the right to erasure, February 2026](https://www.edpb.europa.eu/system/files/2026-02/edpb_cef-report_2025_right-to-erasure_en.pdf)
- [GDPR Article 17](https://gdpr-info.eu/art-17-gdpr/)
- [GDPR Article 19](https://gdpr-info.eu/art-19-gdpr/)
