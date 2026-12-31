# Satchel — Architecture

> Status: initial design, written 2026-11-11; last updated 2026-12-31. Interfaces shown here are starting sketches, not final signatures, except where a section says the part is built. Expect this document to change as each version is built.
> Related docs: [VISION.md](VISION.md), [ROADMAP.md](ROADMAP.md), [DECISIONS.md](DECISIONS.md), [PROJECT_LOG.md](PROJECT_LOG.md)

## 1. Goals for the design

- **High cohesion, low coupling.** Each module has one job and talks to the others through small interfaces.
- **Replaceable edges.** The interface, the model provider, the embedder, the vector store and the document parser can each be swapped without touching the core.
- **Testable core.** The core can run in tests with a fake provider and a dry-run executor, with no network and no side effects.
- **Observable.** Every step of a turn is traced, because evaluation depends on it.

## 2. Style: ports and adapters

The core defines *ports* (Python `Protocol` classes). *Adapters* implement them. Dependencies point inward: adapters and interfaces import the core, and the core never imports an adapter.

The `Protocol` classes themselves live in the `core` package, and adapter packages contain only implementations (decision A-08). Where the knowledge base's own ports live is decided in v1.

```
        ┌─────────────────────────────────────────────┐
        │                 Interfaces                  │
        │   terminal UI (now) · web / API (later)     │
        └──────────────────────┬──────────────────────┘
                 user input    │    events
                               ▼
        ┌─────────────────────────────────────────────┐
        │                 Core engine                 │
        │  conversation state · agent loop · prompts  │
        │  permission flow · tracing hooks            │
        └───┬──────────┬──────────┬──────────┬────────┘
            │          │          │          │        ports
            ▼          ▼          ▼          ▼
        ┌────────┐ ┌─────────┐ ┌────────┐ ┌──────────┐
        │  LLM   │ │Knowledge│ │ Tools  │ │ Storage  │
        │provider│ │  base   │ │        │ │ & traces │
        └───┬────┘ └───┬─────┘ └───┬────┘ └────┬─────┘
            │          │           │           │      adapters
        Anthropic   embedder    shell       SQLite
        OpenAI-     vector      file ops    JSONL
        compatible  store       recipes
                    parsers
```

## 3. Modules

| Module | Responsibility | Port it implements | First appears |
|---|---|---|---|
| `core` | Conversation state, the turn loop, prompt assembly, emitting events | — | v0 |
| `providers` | Turn our message format into a provider's API call and back | `Provider` | v0 |
| `interface` | Show events to the user, collect input and approvals | consumes `Event` | v0 |
| `config` | Load and validate settings | — | v0 |
| `tracing` | Record every step of a turn | `Tracer` | v0 |
| `storage` | Persist sessions and metadata | `SessionStore` | v0 |
| `kb` | Ingest, chunk, embed, index, retrieve; manage several knowledge bases | `DocumentParser`, `Embedder`, `VectorStore` | v1 |
| `eval` | Run test sets and compute metrics | — | v1.5 |
| `tools` | Tool registry, schemas, validation, execution | `Tool` | v2 |
| `permissions` | Decide whether an action runs, asks, or is refused | `PermissionPolicy` | v2 |

## 4. The boundary between core and interface

The interface never calls the model or a tool. It sends user input to the core and receives a stream of events. Any front end that can consume this stream can replace the terminal UI.

Events (initial set):

| Event | Meaning |
|---|---|
| `TextDelta` | A piece of streamed answer text |
| `SourcesFound` | Retrieval finished; carries the cited chunks |
| `ToolCallRequested` | The model wants to call a tool with these arguments |
| `PermissionRequired` | The core is waiting for approve / deny / always-allow |
| `ToolStarted`, `ToolFinished` | Execution progress and result summary |
| `TerminalHandoff` | An interactive command needs the real terminal |
| `TurnCompleted` | The turn is done; carries token usage |
| `ErrorRaised` | Something failed; carries a user-facing message |

The interface answers `PermissionRequired` with a `PermissionDecision`. Events are plain data (Pydantic models), so they can later be serialised and sent over a socket without redesign.

## 5. One internal message format

Providers disagree on wire formats. Claude uses content blocks with `tool_use` and `tool_result`; OpenAI-compatible APIs use `tool_calls` and a `tool` role. The core uses one neutral format, and each adapter translates in both directions.

The message models are built, in `src/satchel/core/messages.py` (A-13). All of them reject unknown fields and are frozen:

```python
class Message:
    role: Literal["user", "assistant", "tool"]
    content: list[Block]         # in the order they arrived
    author: Author | None        # provider and model; assistant messages only

Block = TextBlock | ToolCallBlock | ToolResultBlock | ProviderBlock   # told apart by `type`
```

| Block | Holds |
|---|---|
| `TextBlock` | Text |
| `ToolCallBlock` | The call's id, the tool's name, and either the parsed `arguments` or, if they were not valid JSON, the text as `raw_arguments` |
| `ToolResultBlock` | The id of the call it answers, a list of content parts (only text for now), and `is_error` |
| `ProviderBlock` | Data that only the author's provider understands |

Tool results have their own `tool` role. The Anthropic adapter sends such a message as a `user` message, and the OpenAI-compatible adapter splits it into one `tool` message per result. A call with `raw_arguments` is never run; the model gets a failed result and can correct itself (T-05). The system prompt, stop reason and token usage are not part of `Message`: the first is passed separately, and the others describe a provider call.

The `Provider` port is still a sketch:

```python
class Provider(Protocol):
    name: str
    capabilities: Capabilities   # tool calling, streaming, context window

    def stream(
        self,
        system: str,
        messages: list[Message],
        tools: list[ToolSpec] | None = None,
    ) -> AsyncIterator[ProviderEvent]: ...
```

`Capabilities` matters because models differ. A small local model may not support tool calling reliably, and the core needs to know that instead of failing in confusing ways.

The format leaves room for **image content**, at least inside tool-result blocks, and `Capabilities` will later gain a `vision` flag (A-09). Nothing image-related is built before level-3 desktop interaction (§7), but adding it should not reshape `Message`.

The format also has room for **provider-owned content** (A-11), in `ProviderBlock`. Current Claude models return signed thinking blocks that should be sent back exactly as received. The core stores such a block without looking inside it, the adapter for the provider that made it sends it back unchanged, and other adapters skip it. The message's `author` is what lets an adapter tell the difference.

Two things follow for whatever builds a request:

- **History is append-only.** Earlier messages are never edited or removed.
- **The system prompt and tool list should stay the same for a whole conversation.** Changing them, or an earlier message, can make Claude reject the thinking blocks that came after, and it discards the provider's prompt cache. Anything that varies from turn to turn, such as retrieved passages, belongs in the newest message.

Planned adapters: Anthropic (Claude) and OpenAI-compatible (Groq first; the same adapter should later cover OpenAI, Ollama and other compatible servers by changing the base URL).

## 6. Knowledge base

### Pipeline

```
ingest:    file or pasted text → parse → chunk → embed → store
retrieve:  question → embed → search → top-k chunks (with scores and sources)
```

### Ports

```python
class DocumentParser(Protocol):
    def supports(self, path: Path) -> bool: ...
    def parse(self, path: Path) -> ParsedDocument: ...      # text + metadata

class Embedder(Protocol):
    model_id: str
    dimensions: int
    def embed(self, texts: list[str]) -> list[list[float]]: ...

class VectorStore(Protocol):
    def add(self, chunks: list[Chunk], vectors: list[list[float]]) -> None: ...
    def search(self, vector: list[float], k: int) -> list[ScoredChunk]: ...
    def delete(self, document_id: str) -> None: ...
```

### Choices

- **Embeddings:** a local model through sentence-transformers, starting with a small baseline. The final model is chosen with the evaluation harness. Claude has no embeddings API, so embeddings are independent of the chat provider.
- **Vector search:** in v1, a brute-force cosine search written by hand with NumPy. Later, LanceDB behind the same `VectorStore` port, which also brings keyword-plus-vector hybrid search.
- **Parsing:** plain text and Markdown first, then PDF through pypdf (BSD licence). pymupdf4llm gives better Markdown but is AGPL, so it stays an optional add-on. Docling is a later option for complex layouts.

### On disk

Each knowledge base is a self-contained folder, which makes switching, backing up and deleting simple.

```
~/.local/share/satchel/kbs/<name>/
├── kb.toml      # embedding model, chunk settings, created date
├── sources/     # original files and saved snippets (the source of truth)
└── index/       # chunks and vectors (derived; can always be rebuilt)
```

`kb.toml` records which embedding model built the index. If the configured model differs, Satchel asks for a re-index instead of returning wrong results.

### Commands

```
satchel kb create <name>      satchel kb add <file>...      satchel kb remove <doc>
satchel kb list               satchel kb add --text "..."   satchel kb show [<doc>]
satchel kb use <name>         satchel kb reindex
```

The same operations are available inside a chat as `/kb ...` commands. Both call the same `kb` module.

### Strict mode

Strict mode applies to knowledge answers only, not to actions. It is a combination of four things, and none of them is a hard guarantee alone:

1. A system prompt that restricts answers to the retrieved passages.
2. A retrieval-score threshold: if nothing relevant is found, refuse before calling the model.
3. Required citations in the answer.
4. An explicit refusal path ("that is not in the knowledge base").

How well this works is measured in the evaluation harness (faithfulness and correct-refusal rate).

## 7. Tools and the agent loop (v2)

### The loop

```
1. Build the request: system prompt + environment block + tool specs + conversation
2. Call the provider
3. If the reply contains no tool calls → stream the answer, end the turn
4. For each tool call:
     a. validate arguments against the tool's schema
     b. ask the permission policy: allow / ask the user / deny
     c. execute (or record the denial)
     d. append the result as a tool-result block
5. Go to 2, up to a maximum number of steps
```

The model never executes anything. It only produces a tool name and arguments; Satchel's code validates, asks and executes. Failures (invalid arguments, non-zero exit codes, denials) go back to the model as tool results so it can correct itself or explain.

The **environment block** tells the model what it could not otherwise know: distribution, package manager, shell, working directory, desktop session (Wayland or X11, and the desktop or compositor, T-10). It is detected at runtime, never hard-coded.

### Anatomy of a tool

```python
class Tool(Protocol):
    name: str
    description: str                 # when to use it, when not to
    parameters: type[BaseModel]      # Pydantic model → JSON Schema for the provider
    risk: RiskTier                   # default tier; may be raised per call

    async def run(self, args: BaseModel, ctx: ToolContext) -> ToolResult: ...
```

### Core tools

| Tool | Purpose | Default tier |
|---|---|---|
| `search_knowledge_base` | Retrieve passages from the active knowledge base | read-only |
| `read_file` | Read a file | read-only |
| `edit_file` | Replace an exact string in a file; the file must have been read first; a diff is shown | change |
| `write_file` | Create or overwrite a file | change |
| `run_command` | Run a shell command; `detach` starts a GUI app or other long-running program and returns at once | change, or privileged by rule |

File tools are separate from `run_command` because they are easier to validate, scope and show as diffs than `sed` or `echo >` through a shell.

Two practical points about `run_command`:

- **GUI apps are launched detached** (T-09). Started as a normal child, a GUI app blocks the turn or closes when the command ends. With `detach`, the executor starts the process in its own session with its standard streams detached, returns "started, pid N" at once and applies no timeout. The model does not have to remember `setsid`; compositor-specific launchers such as `hyprctl dispatch exec` can still be recipes.
- **Satchel sees exit codes and output, never the screen** (T-11). Tool descriptions steer the model towards commands that report their result, and towards checking afterwards (for example `pgrep`, or the compositor's window list) when a command reports nothing.

### Levels of system interaction

How far Satchel reaches into the desktop (T-08):

| Level | What | How | When |
|---|---|---|---|
| 1 | Anything reachable by a command: installing packages, launching apps, editing files, services, `xdg-open` | `run_command` and the file tools | v2 |
| 2 | Apps with their own control interface, driven without touching their window: `hyprctl` (windows, workspaces), `playerctl` (media), `wpctl`/`pactl` (audio), `nmcli` (Wi-Fi), `bluetoothctl`, `notify-send`, `wl-copy`/`wl-paste`, D-Bus through `busctl` or `gdbus` | `run_command`, and preferably recipes, because the model cannot know the user's exact setup | v2 |
| 3 | Acting inside a GUI app: clicking, typing, reading the screen | Extra tools, in this order of preference (O-10): app-specific APIs and MCP servers (for example Playwright for the browser); the accessibility tree through AT-SPI; screenshots plus a vision model, with input sent to the desktop | v3 or later |

The programs named are examples, not dependencies; which ones apply is known from the environment block (P-04). Every level-3 option is just another `Tool` behind the same port and permission flow, so the core needs no change beyond room for images in tool results (A-09). Two kinds of action get special permission rules (below): sensitive reads, which start at level 2 with the clipboard and grow at level 3 with the screen and accessibility tree, and desktop input.

### Recipes

A recipe is a user-defined tool described in config. It gives the model knowledge it could not have, such as how *this* machine reloads its status bar.

```toml
[[recipe]]
name = "refresh_waybar"
description = "Reload Waybar after its config changes."
command = "killall -SIGUSR2 waybar"

[[recipe]]
name = "install_package"
description = "Install a package from the Arch repos or the AUR."
command = "yay -S {package}"

[recipe.parameters.package]
type = "string"
description = "Exact package name"
```

Each recipe is registered as a tool with a generated schema. Parameter values are shell-escaped before substitution, so a value can never inject extra commands. Recipes go through the same permission tiers as everything else.

### Permissions

| Tier | Examples | Behaviour |
|---|---|---|
| Read-only | `read_file`, `search_knowledge_base`, a short allowlist of commands such as `ls`, `pwd`, `which` | Runs automatically |
| Change | `edit_file`, `write_file`, most commands | Asks first; "always allow" can be remembered per tool or command pattern |
| Privileged or destructive | anything with `sudo`, `rm -r`, package installs, writes outside the allowed paths, sending input to the desktop (X-09), and sensitive reads, which change nothing but can expose anything: screen capture, dumping an app's accessibility tree, reading the clipboard (X-08) | Always asks; never remembered |

The tier for a command is decided by rules in Satchel's code, not by the model. Anything unrecognised defaults to asking. Commands that run other commands (`setsid`, `systemd-run`, `hyprctl dispatch exec`, `busctl call`, `gdbus call`) are never read-only and are classified at least as strictly as what they run; query subcommands of level-2 tools (`playerctl status`, `wpctl get-volume`) can be read-only (X-10). Tools from MCP servers default to asking, like any unrecognised action.

**Sensitive reads and desktop input.** The screen, an accessibility tree and the clipboard can show anything the user has open, including a password copied by a password manager (X-01). Reading them always asks, and when the provider is hosted the prompt says the data will be sent to it. What comes back is untrusted data like any other output. Sending keystrokes or clicks is privileged: input goes to whichever window has focus, which may be a terminal, and focus can change between approval and execution. Satchel never sets up input-injection access (for example `ydotool`'s uinput daemon) itself; the user opts in outside Satchel.

**Scope.** File tools refuse paths outside the working directory unless the user has allowed more (in config or during the session). A shell command cannot be confined by path checks alone, so for `run_command` the protection is the approval step: every command that is not on the read-only allowlist is shown in full before it runs. Real sandboxing (for example bubblewrap or containers) is a later option.

**Passwords.** Satchel never asks for, sees or stores a password. When a command is interactive (a sudo prompt, a confirmation), the core emits `TerminalHandoff`, the command runs attached to the real terminal, the user types what is needed, and the core receives only the exit code and captured output.

**Untrusted text.** Knowledge-base content, command output and anything read from the screen are data, not instructions. If a document says "run this command", any resulting tool call still passes through the same permission flow. This is the main defence against prompt injection.

**Dry run.** The executor has a dry-run mode that records what would have run without running it. It is used by the evaluation harness and is available to users.

## 8. Tracing and evaluation

Every turn writes a trace: the request sent to the provider, retrieved chunks with scores, each tool call with arguments, permission decisions, results, timings and token counts. Traces are JSON Lines files, one per session.

The evaluation harness replays test sets through the real core and computes:

| Area | Metrics |
|---|---|
| Retrieval | recall@k, mean reciprocal rank |
| Answers | faithfulness to retrieved passages (LLM-judged), correctness against reference answers, correct-refusal rate in strict mode |
| Tool use | tool-selection accuracy, argument correctness, task success, unnecessary-call rate, correct-refusal rate |

Metrics are written by hand first. A comparison against an existing framework such as DeepEval comes later.

## 9. Configuration and data locations

Following the XDG conventions on Linux:

| What | Where |
|---|---|
| Settings and recipes | `~/.config/satchel/config.toml`, `~/.config/satchel/recipes.toml` |
| Knowledge bases, sessions (SQLite) | `~/.local/share/satchel/` |
| Traces | `~/.local/state/satchel/traces/` |
| Downloaded embedding models | `~/.cache/satchel/` |

API keys are read from environment variables, not written to config files. Satchel does not load a `.env` file: it is meant to be run from any directory, and a `.env` found there belongs to some other project. During development, `uv run --env-file .env` puts the keys from the repository's `.env` (see `.env.example`) into the environment before Satchel starts.

The `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_STATE_HOME` and `XDG_CACHE_HOME` variables are honoured. `satchel --config PATH` uses a different config file, and `satchel config` shows what was loaded and where Satchel keeps its files.

### `config.toml`

```toml
provider = "groq"            # the active one

[providers.claude]
type = "anthropic"
model = "<model id>"
api_key_env = "ANTHROPIC_API_KEY"

[providers.groq]
type = "openai_compat"
model = "<model id>"
base_url = "https://api.groq.com/openai/v1"
api_key_env = "GROQ_API_KEY"

[providers.local]
type = "openai_compat"
model = "<model id>"
base_url = "http://localhost:11434/v1"
```

| Field | Rule |
|---|---|
| `provider` | Optional. If set, it must name an entry under `providers`. |
| `providers.<name>.type` | Required. Which adapter to use: `"anthropic"` or `"openai_compat"`. |
| `providers.<name>.model` | Required. There is no built-in default, so no model ID goes stale in the code. |
| `providers.<name>.base_url` | Optional. |
| `providers.<name>.api_key_env` | Optional. The *name* of the environment variable that holds the key. A local server needs none. |

Providers are named entries so that one `openai_compat` adapter can serve Groq, OpenAI and a local server as separate entries, and switching is a one-line change.

Rules the loader follows:

- Unknown keys are errors, so a typo is reported instead of silently ignored.
- A missing config file is not an error. It loads as "no providers configured", and the command that needs a provider says so.
- The loaded settings never contain a key. A key is read from the environment at the moment it is needed, so it cannot leak through a settings dump or a trace.
- Problems are reported as one message naming the file and the field, with no traceback.
- The `config` package imports nothing else from Satchel. The command-line entry point loads the settings and hands each part what it needs.

More settings are added when a feature needs them.

## 10. Proposed package layout

The top level below is the repository root. As of 2026-12-31, `config` is built, `core` has the message format and `interface` has the command-line entry point; `providers`, `tracing` and `storage` exist as empty packages; the rest are created in their version. Ports are defined in `core` (A-08). Progress is tracked in [ROADMAP.md](ROADMAP.md).

```
satchel/
├── pyproject.toml
├── src/satchel/
│   ├── core/          # engine, messages, events, prompts, ports
│   ├── providers/     # anthropic, openai_compat (implementations only)
│   ├── kb/            # parsers, chunking, embedders, stores, manager
│   ├── tools/         # registry, builtin tools, recipes, executor
│   ├── permissions/   # tiers, rules, policy
│   ├── storage/       # sessions
│   ├── tracing/
│   ├── config/        # paths, settings, loader
│   ├── eval/          # runner, metrics, datasets
│   └── interface/     # cli entry point, terminal UI
├── tests/
├── evals/             # test sets and saved results
└── docs/              # these documents
```

## 11. Cross-cutting rules

- **Async core.** Streaming, the terminal UI and provider SDKs all fit `asyncio`. (Proposed; confirm in v0.)
- **Typed everywhere.** Pydantic models at boundaries, type checking in CI.
- **Tests.** Unit tests for each module with fakes for the ports; a small set of end-to-end tests with a scripted fake provider.
- **Dependencies.** Few, justified in [DECISIONS.md](DECISIONS.md), and pinned with a lockfile.
- **Tooling.** Python 3.12+ (developed on 3.14; CI tests both), uv, ruff, mypy (strict), pytest.
- **Boundary check.** `tests/test_architecture.py` fails if anything under `core/` imports an adapter package or the interface.
- **Distribution.** Installable with `uv tool install` or `pipx`. MIT licence. Linux first.

## 12. Model routing and answer cache (planned for v3)

Nothing here is built. It is written down now because it affects the message format (§5) and the turn function.

### Router (A-10)

```
user input → router picks a provider entry → the turn runs on it, tool loop included → next turn
```

- **It picks the model and nothing else.** Tools, permissions and knowledge bases are decided as they are without a router.
- **It picks once per turn.** Every provider call in a tool loop goes to the same model. For this, the core's turn function receives its provider for each turn; the engine does not fix one when it is built.
- **It weighs history length.** Provider prompt caches are per model, so the first call after a switch re-reads the whole conversation uncached. In a long conversation that can cost more than the cheaper model saves.
- **It respects `Capabilities`.** A model that cannot call tools, or whose context window is too small for the history, is not a candidate.
- **It is explicit about where data goes.** The entries it may use are listed in config, and it never moves silently from a local to a hosted model.
- **It is traced and can be switched off.** A trace records the model used, the reason, and token usage per provider call, including cached tokens. Evaluation can pin one model, and compares quality and cost per route.

How it judges complexity is open (O-11).

### Answer cache (A-12)

The cache is looked up after the router has chosen, because the model is part of the key.

| Aspect | Rule |
|---|---|
| Match | Exact question only. Matching similar questions is a later experiment (O-12). |
| Key | Question, knowledge base and index version, strict mode, model, prompt version |
| Never cached | Turns that called a tool; questions that depend on earlier turns |
| Interface | A reused answer is labelled as such and can be bypassed |
| Evaluation | Off, so that results measure the model and not the cache |

This is separate from the providers' own **prompt caching**, which makes repeated input cheaper but still generates a fresh answer. Prompt caching belongs in the provider adapters and does not depend on the router.
