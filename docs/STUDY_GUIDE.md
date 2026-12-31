# Satchel — Study Guide

> Status: written 2026-12-12 for v0; later versions are outlined and get expanded when they start. This is a study aid, not a source of truth: where it disagrees with the design docs, the design docs win.
> Related docs: [VISION.md](VISION.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [DECISIONS.md](DECISIONS.md), [PROJECT_LOG.md](PROJECT_LOG.md)

What to learn before writing the parts of Satchel that Nayan writes by hand (P-06). v0 is covered in depth. v1, v1.5 and v2 are short lists at the end.

## How to use this guide

Each topic has five parts:

- **Why it matters:** where it shows up in Satchel, with decision IDs.
- **Learn:** the concepts to understand.
- **Read:** official docs first. Links checked 2026-12-12.
- **Exercise:** throwaway code. Keep it **outside the repository**, so it adds no dependency and does not have to pass CI.
- **Self-check** questions, with no answers given, and a **Ready when** checklist to tick off.

Which v0 step each topic unlocks (the steps are in the "v0 progress" table in [ROADMAP.md](ROADMAP.md)):

| Topic | Needed for |
|---|---|
| 1. Pydantic v2 models | Step 3 (message format), step 6 (events) |
| 2. How the provider APIs differ | Steps 3, 4 and 7 |
| 3. Streaming on the wire | Steps 4 and 7 |
| 4. asyncio | Steps 4, 6 and 7 |
| 5. Ports and adapters with `Protocol` | Steps 4 and 6 |
| 6. Designing the core turn function | Step 6 |
| 7. The official SDKs | Step 7 |

Suggested order: 1 → 2 → 3 → 4 → 5 → 6 → 7. Topics 2 and 3 matter most; they are what v0 is meant to teach ("how provider APIs differ, how streaming works"). At about 15 hours a week, topics 1–3 take roughly a week.

**Running exercises without touching the project.** `uv run --with <package> script.py` runs a script with a package available in a temporary environment, so the SDKs can be tried before step 7 adds them. `curl -N` shows a raw stream with no SDK in between. Keep API keys in the repository's `.env` (copy `.env.example`; git ignores it). `uv run --env-file <path to .env> ...` loads them for one command, and `set -a; source <path to .env>; set +a` loads them into the current terminal for `curl`. Avoid exporting `ANTHROPIC_API_KEY` in `~/.bashrc`: other tools read it too, including Claude Code, which may then bill the key instead of a subscription.

---

## 1. Pydantic v2 models

**Why it matters.** `Message` and its blocks (step 3) and the interface events (step 6) are Pydantic models (S-01, A-02). Traces and SQLite sessions will serialise them (A-06, S-08). The format must leave room for images in tool results without being reshaped later (A-09).

**Learn**

- `BaseModel`, field types, `Literal`, defaults and `Field(...)`.
- `ConfigDict(extra="forbid", frozen=True)`. `src/satchel/config/settings.py` already uses it; read that file as a local example.
- **Discriminated unions:** each block has a `type: Literal["..."]` field, and a list of blocks is typed `list[Annotated[A | B | C, Field(discriminator="type")]]`. Why this beats a plain union, both in speed and in error messages.
- `model_dump()`, `model_dump_json()`, `model_validate()`, `model_validate_json()`, and round-tripping a model through JSON.
- Frozen models, and how to build a value up piece by piece (as a streamed reply is) when the final model is immutable.
- How the `pydantic.mypy` plugin (enabled in `pyproject.toml`) changes what mypy checks.

**Read**

- Pydantic, models: <https://pydantic.dev/docs/validation/latest/concepts/models/>
- Pydantic, unions and discriminated unions: <https://pydantic.dev/docs/validation/latest/concepts/unions/>
- Pydantic, serialisation: <https://pydantic.dev/docs/validation/latest/concepts/serialization/>

**Exercise.** Model a tiny "shape" union (`Circle`, `Square`, each with a `type` literal) inside a container model. Dump it to JSON, validate it back, and confirm the right classes come back. Then feed it a JSON object with an unknown `type` and read the error. Run `mypy --strict` on the file.

**Self-check**

1. What does `Field(discriminator="type")` give you that `A | B | C` alone does not?
2. If a tool result can hold text now and an image later, which shape makes that a non-breaking change: `content: str`, or `content: list[TextPart | ImagePart]`? Why?
3. What happens when you assign to a field of a frozen model, and why might you want that for messages?
4. How would a block written today still load from a trace file after you add a new block type?

**Ready when**

- [x] I can write a discriminated union of two models, round-trip it through JSON, and pass `mypy --strict`.
- [x] I can explain how my message format will hold an image in a tool result later without changing its shape (A-09).

---

## 2. How the provider APIs differ

**Why it matters.** This is the core of A-04: one neutral `Message` in the core, translated both ways by each adapter (S-02, S-03). Tool calling is built in v2, but the format has to allow for it now, so this topic covers tool calls even though v0 only streams text.

**Learn.** Compare the two wire formats field by field:

| Concern | Anthropic Messages API | OpenAI-compatible Chat Completions (Groq) |
|---|---|---|
| System prompt | Separate top-level `system` parameter | A message with `role: "system"` at the start of `messages` |
| Message content | A list of typed content blocks | Usually a string; tool calls in a separate `tool_calls` field |
| Tool call | A `tool_use` block with `id`, `name` and `input` (a JSON object) | `tool_calls[]` entries with `id`, `function.name` and `function.arguments` (a JSON **string**) |
| Tool result | A `tool_result` block, with `tool_use_id`, inside a **user** message | A separate message with `role: "tool"` and `tool_call_id`, one per result |
| Turn order | Built around alternating user and assistant turns | More permissive |
| Reasoning | `thinking` blocks with a `signature`, in the content list; send them back unchanged | On Groq, a separate `reasoning` field on the message, for models that reason |
| Why it stopped | `stop_reason`: `end_turn`, `tool_use`, `max_tokens`, … | `finish_reason`: `stop`, `tool_calls`, `length`, … |
| Token usage | `input_tokens`, `output_tokens` | `prompt_tokens`, `completion_tokens` |

Then work out, for each row, which side your neutral format will look like and what each adapter has to do. For example: where does the system prompt live in the core? (The port sketch in [ARCHITECTURE.md](ARCHITECTURE.md) §5 passes it separately.) How does one assistant turn with two tool calls become messages in each format?

**Read**

- Anthropic, Messages API reference: <https://platform.claude.com/docs/en/api/messages>
- Anthropic, tool use overview: <https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview>
- Anthropic, thinking with tool use (which blocks to send back, for A-11): <https://platform.claude.com/docs/en/build-with-claude/thinking/reference/tool-use>
- OpenAI, Chat Completions reference: <https://developers.openai.com/api/reference/resources/chat>
- OpenAI, function calling guide: <https://developers.openai.com/api/docs/guides/function-calling>
- Groq, OpenAI compatibility (and the fields Groq rejects): <https://console.groq.com/docs/openai>
- Groq, tool use: <https://console.groq.com/docs/tool-use>
- Groq, reasoning: <https://console.groq.com/docs/reasoning>

**Exercise.** On paper or in a scratch file, write one short conversation in **three** formats: Anthropic JSON, OpenAI JSON, and your own neutral format. The conversation: the user asks a question; the assistant answers with a little text and one tool call; the tool result comes back; the assistant gives a final answer. Then add a second tool call to the same assistant turn and see what changes in each.

**Self-check**

1. Where does a tool result go in each API, and which role does its message have?
2. Tool arguments are an object in one API and a string in the other. Where in Satchel should the parsing happen, and what happens if the string is not valid JSON?
3. How does each API link a tool result to the call it answers?
4. Which `stop_reason` and `finish_reason` values should the core treat the same way?
5. What would your neutral format have to look like for both translations to be lossless?
6. A conversation starts on Claude and continues on Groq. What happens to Claude's thinking blocks in each request, and how does each adapter know (A-11)?

**Ready when**

- [x] I have written the three-format conversation, including the turn with two tool calls.
- [ ] I can say how each adapter translates each block type in both directions.
- [ ] I can explain why A-04 (one neutral format, confirmed 2026-12-25) is worth the translation work in each adapter.

---

## 3. Streaming on the wire

**Why it matters.** `satchel chat` streams (v0 "done when"). The adapters turn each provider's stream into a neutral `ProviderEvent` stream (step 4, [ARCHITECTURE.md](ARCHITECTURE.md) §5), and the shape of `ProviderEvent` depends on what both streams can tell you.

**Learn**

- Server-Sent Events (SSE): `event:` and `data:` lines, blank-line separators, and how a stream ends.
- **Anthropic's event sequence:** `message_start`; then, for each content block, `content_block_start`, one or more `content_block_delta`, and `content_block_stop`; then one or more `message_delta`; then `message_stop`. Text arrives as `text_delta`, and tool arguments as `input_json_delta` holding partial JSON. `ping` and `error` events can arrive at any point. Usage in `message_delta` is cumulative.
- **OpenAI-style chunks:** each chunk has `choices[0].delta`. Text arrives in `delta.content`. Tool calls arrive in pieces in `delta.tool_calls`, matched by `index`: the `id` and name come first, then fragments of the `arguments` string. `finish_reason` appears at the end. Usage is only sent if asked for (`stream_options`). Groq's compatibility page does not mention `stream_options`, so check in the exercise how Groq reports usage when streaming.
- Partial JSON: why you buffer tool arguments and parse them once the block or call is complete.
- Errors in the middle of a stream, and what a half-finished reply means for the conversation.

**Read**

- MDN, using server-sent events: <https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events>
- Anthropic, streaming messages: <https://platform.claude.com/docs/en/build-with-claude/streaming>
- OpenAI, Chat Completions reference (the streaming chunk object): <https://developers.openai.com/api/reference/resources/chat>

**Exercise (the most useful one in this guide).** Get the API keys first; this is still open under "Before starting v0" in [ROADMAP.md](ROADMAP.md). Then, for each provider:

1. Stream one short reply with `curl -N` and look at the raw SSE lines.
2. Write a script (with `uv run --with anthropic` or `--with openai`) that prints **every** stream event or chunk, raw.
3. Send a request with one simple tool defined and a question that needs it, and watch the tool arguments arrive in pieces.
4. Note where token usage appears in each stream.

Keep the printed output. It is the reference for designing `ProviderEvent`.

**Self-check**

1. In each stream, how do you know a tool call's arguments are complete?
2. What is the smallest set of neutral events that covers both streams? (Think of: text arrived, a tool call started, tool-call arguments arrived, the reply finished with this stop reason and usage.)
3. Where does each provider report token usage, and is it cumulative or a delta?
4. If the connection drops halfway, what should the core put in the conversation history, if anything?

**Ready when**

- [ ] I have printed the raw stream from both providers, including a tool call.
- [ ] I have a first sketch of `ProviderEvent` that both adapters can produce.

---

## 4. asyncio

**Why it matters.** A-05 proposes an async core, and it is still Proposed. The ROADMAP says to confirm it before step 4, because it fixes the `Provider` port's signature (`stream(...) -> AsyncIterator[ProviderEvent]`). The REPL (step 9) will consume the core's events with `async for`.

**Learn**

- Coroutines, `await`, the event loop and `asyncio.run`.
- **Async generators:** an `async def` that contains `yield`, consumed with `async for`, typed `AsyncIterator[T]` or `AsyncGenerator[T, None]`.
- **The `Protocol` subtlety.** In the port, declare the method as `def stream(...) -> AsyncIterator[ProviderEvent]: ...`, without `async`. An implementation written as `async def stream(...)` that uses `yield` is an async generator function, and calling it returns an `AsyncIterator` directly, so it matches. Declaring the protocol method as `async def ... -> AsyncIterator[...]` without a `yield` means "a coroutine that *returns* an iterator", which is a different type, and mypy will reject real adapters against it.
- Cancellation: `CancelledError`, what happens to a running stream on Ctrl-C, and closing a generator early with `aclose()` so the HTTP connection is released.
- Async in tests. pytest cannot run `async def` tests on its own. Either call `asyncio.run(...)` inside an ordinary test, or add a plugin such as pytest-asyncio or anyio's pytest plugin. A plugin is a new dev dependency, so it needs a [DECISIONS.md](DECISIONS.md) entry first (A-07).

**Read**

- Python, a conceptual overview of asyncio: <https://docs.python.org/3/howto/a-conceptual-overview-of-asyncio.html>
- Python, asyncio reference: <https://docs.python.org/3/library/asyncio.html>
- PEP 525, asynchronous generators: <https://peps.python.org/pep-0525/>

**Exercise.** Write an async generator that yields three words with `await asyncio.sleep(0.2)` between them, and consume it with `async for`. Then write a `Protocol` with a `def stream(self) -> AsyncIterator[str]` method and a class that implements it as an async generator; confirm `mypy --strict` accepts it. Change the protocol method to `async def` and read the error. Finally, break out of the `async for` early and check whether code after the last `yield` (or in a `finally`) runs.

**Self-check**

1. What is the difference between calling an `async def` that uses `yield` and calling one that uses `return`?
2. Why must the port's `stream` method be declared without `async`?
3. What happens to an open provider stream when the consuming task is cancelled?
4. Which test style will Satchel use for async code, and does it need a new dependency?

**Ready when**

- [ ] I can write, consume and type-check an async generator.
- [ ] I have seen the `Protocol` mismatch error myself and understand it.
- [ ] I am ready to confirm A-05, or to argue against it.

---

## 5. Ports and adapters with `typing.Protocol`

**Why it matters.** The whole architecture is ports and adapters (A-01). `Provider`, `Tracer` and `SessionStore` are `Protocol` classes defined in `core`, and the adapter packages hold only implementations (A-08). `tests/test_architecture.py` fails if `core` imports an adapter or the interface.

**Learn**

- The idea: the core states what it needs as a port; adapters plug in from outside; dependencies point inward.
- The dependency inversion principle, and why it removes the import cycle that A-08 describes.
- `typing.Protocol` is structural typing: an adapter matches the port by having the right attributes and methods, without inheriting from it. What `@runtime_checkable` adds, and why the core probably does not need it.
- Protocol attributes such as `name: str` and `capabilities: Capabilities`, and how an implementation can satisfy them.
- Composition root: the CLI builds the adapters from the settings and passes them in. `src/satchel/interface/cli.py` already does this for config.
- `Capabilities`: which flags are needed now (streaming, tool calling, context window) and which come later (`vision`, A-09; capability differences, O-05).

**Read**

- Alistair Cockburn, "Hexagonal architecture" (the original article): <https://alistair.cockburn.us/hexagonal-architecture/>
- Typing specification, protocols: <https://typing.python.org/en/latest/spec/protocol.html>
- Python, `typing.Protocol`: <https://docs.python.org/3/library/typing.html#typing.Protocol>
- Locally: [ARCHITECTURE.md](ARCHITECTURE.md) §2 and §5, A-01 and A-08 in [DECISIONS.md](DECISIONS.md), and `tests/test_architecture.py`.

**Exercise.** Write a toy port, `Clock` with `now() -> float`, and two adapters: a real one and a fixed fake. Write a function that takes a `Clock`, and test it with the fake. Put the protocol and the function in one module and the adapters in another, and check which module imports which.

**Self-check**

1. Why do the `Protocol` classes live in `core` and not in `providers`?
2. What does a test gain from a fake adapter, compared with mocking an SDK?
3. If a provider cannot do tool calling, how should the core find out, and when?
4. Which module builds the real provider from the settings?

**Ready when**

- [ ] I can explain A-08 and the import cycle it avoids.
- [ ] I have written a port with a real and a fake adapter, and a test that uses the fake.

---

## 6. Designing the core turn function

**Why it matters.** Step 6: one turn in, events out. It must run in a test with a scripted fake provider and no network (v0 "done when"), and the REPL (step 9) is a thin consumer of its events (A-02). There is no library to learn here. The work is answering design questions before writing code.

**Learn.** Answer these in writing before step 6:

- **Conversation state.** Who owns the `list[Message]`? Is the turn function given the history, or does it keep its own? When is the assistant's message added: as it streams, or only once the stream finishes?
- **Two event sets.** `ProviderEvent` is internal to the core and its adapters. Interface events (`TextDelta`, `TurnCompleted`, `ErrorRaised`, … in [ARCHITECTURE.md](ARCHITECTURE.md) §4) are the public boundary. How does one map to the other, and why keep them separate?
- **Errors.** Which failures become an `ErrorRaised` event (bad key, rate limit, network) and which are bugs that should raise? What does the history look like after a failed turn?
- **Usage.** What does `TurnCompleted` carry, given that the two providers name and report tokens differently?
- **Tracing hooks** (A-06). Where in the turn would a `Tracer` be called? Who writes the `Tracer` and `SessionStore` port definitions is still an open question in [ROADMAP.md](ROADMAP.md).
- **Testability.** What does a scripted fake provider (step 5) need to be able to do so it can drive every path: plain text, an error mid-stream, a stop for `max_tokens`?
- **v2 ahead.** The agent loop in [ARCHITECTURE.md](ARCHITECTURE.md) §7 calls the provider repeatedly within one turn. Does your v0 design leave room for that without a rewrite?
- **v3 ahead.** A router (A-10) will choose the model for each turn. Does your turn function receive its provider per turn, or is one fixed when the engine is built?

**Read**

- Locally: [ARCHITECTURE.md](ARCHITECTURE.md) §4, §5, §7 and §8; A-02, A-05 and A-06 in [DECISIONS.md](DECISIONS.md).

**Exercise.** Without the real API, write a toy turn function that takes a fake async stream of text pieces and yields "delta" and "done" events, plus one test that runs it with `asyncio.run`. Then add a fake stream that raises halfway through, and decide what the turn function should yield and what the history should hold.

**Self-check**

1. Can the REPL be swapped for a test harness without changing the turn function? What makes that true?
2. What is in the conversation history after a turn that failed halfway?
3. Which event tells the interface that the turn is over, and what does it carry?
4. Where will the agent loop's "call the provider again" go in v2?

**Ready when**

- [ ] I have written answers to the design questions above.
- [ ] I have a toy turn function and a test that runs without the network.

---

## 7. The official SDKs

**Why it matters.** Adapters use the official `anthropic` and `openai` SDKs behind Satchel's own `Provider` port, not LiteLLM (S-02, A-03). One OpenAI-compatible adapter serves Groq, OpenAI and a local server by changing `base_url` ([ARCHITECTURE.md](ARCHITECTURE.md) §9). Both packages are added in step 7, with a [DECISIONS.md](DECISIONS.md) entry first (A-07).

**Learn**

- `anthropic`: the `AsyncAnthropic` client, and the difference between `client.messages.stream(...)` (a helper that accumulates the message and gives typed events) and `client.messages.create(..., stream=True)` (the raw events). The raw path teaches more and maps more directly to `ProviderEvent`; decide on purpose.
- `openai`: the `AsyncOpenAI(base_url=..., api_key=...)` client and `client.chat.completions.create(..., stream=True)`.
- How each SDK reads its API key, and how to pass the key explicitly instead. Satchel reads keys with `read_api_key()` in `src/satchel/config/loader.py` and never stores them.
- Each SDK's exception types (authentication, rate limit, connection, bad request), so the adapter can turn them into clear, user-facing errors.
- Timeouts and built-in retries, and whether you want them on.

**Read**

- Anthropic Python SDK: <https://github.com/anthropics/anthropic-sdk-python>
- OpenAI Python SDK: <https://github.com/openai/openai-python>
- Groq, OpenAI compatibility: <https://console.groq.com/docs/openai>

**Exercise.** Redo the topic 3 exercise with both SDKs in async mode: stream a reply, print each event's type, and print the final usage. Then trigger an authentication error on purpose (a wrong key) and a bad request (an unknown model), and note the exception class and message for each.

**Self-check**

1. Which Anthropic streaming style will the adapter use, and why?
2. What has to change to point the OpenAI-compatible adapter at Groq, and at a local server?
3. Which SDK exceptions become an `ErrorRaised`, and what does the user see?
4. Do you want the SDKs' automatic retries on? What would they hide?

**Ready when**

- [ ] I have streamed from both SDKs in async mode.
- [ ] I know the exception types I will catch in each adapter.

---

## Decisions to settle while studying

These block Nayan's steps, so settle them during the study rather than after:

- [x] Confirm or change **A-04** (one neutral message format) before step 3. Confirmed 2026-12-25.
- [ ] Confirm or change **A-05** (async core) before step 4.
- [ ] Decide who writes the **event models** in step 6 (open in [ROADMAP.md](ROADMAP.md)).
- [ ] Decide who writes the **`Tracer` and `SessionStore` port definitions** (open in [ROADMAP.md](ROADMAP.md)).
- [ ] Decide how **async tests** run: `asyncio.run` in plain tests, or a pytest plugin with a [DECISIONS.md](DECISIONS.md) entry.
- [ ] Get API keys for Claude and Groq ([ROADMAP.md](ROADMAP.md), "Before starting v0").

---

## Later versions

Outlines only. Expand each one into full topics like the ones above when that version starts.

### v1 — RAG

You write chunking, the brute-force vector search, the retrieval pipeline, and the grounding prompt with strict-mode logic.

- Embeddings: what a sentence embedding is, and why the same model must embed both the documents and the questions (`kb.toml` records it).
- Cosine similarity, and doing it with NumPy: normalise once, then one matrix–vector product, then top-k with `argpartition`.
- Chunking: fixed-size chunks with overlap, and the trade-off between chunk size and retrieval precision (O-03).
- Grounding prompts, citations, and a refusal threshold for strict mode (K-05, K-06).
- Read: Sentence Transformers documentation, <https://sbert.net/>; NumPy's broadcasting and `argpartition` docs.

### v1.5 — Evaluation for RAG

You write the metrics and the LLM-judge prompt.

- Building a small test set that includes questions the knowledge base cannot answer.
- Retrieval metrics: recall@k and mean reciprocal rank, and what each misses.
- Faithfulness and correctness judged by an LLM, and the known weaknesses of LLM-as-judge (position bias, leniency, self-preference).
- Comparing runs: why a committed results file beats impressions.

### v2 — Agent

You write the tool-calling path in the adapters, the agent loop, the tool descriptions and schemas, the permission rules and the agent metrics.

- JSON Schema from Pydantic (`model_json_schema()`), and how each API expects tool definitions: <https://pydantic.dev/docs/validation/latest/concepts/json_schema/>
- How tool names, descriptions and schemas steer tool choice; how to feed errors back so the model recovers (T-05).
- Shell quoting with `shlex.quote` for recipe parameters: <https://docs.python.org/3/library/shlex.html>
- Processes: `subprocess`, timeouts, process groups and sessions (`setsid`) for detached launches.
- Prompt injection, and why the permission rules are the defence rather than the prompt (X-04, X-05).
