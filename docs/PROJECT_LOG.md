# Satchel — Project Log

> Started 2026-11-16. A dated record of work done, newest entry first. Add an entry when a piece of work is finished.
> Related docs: [VISION.md](VISION.md), [ARCHITECTURE.md](ARCHITECTURE.md), [ROADMAP.md](ROADMAP.md), [DECISIONS.md](DECISIONS.md)

This log records **what was done**. The reasons behind choices belong in [DECISIONS.md](DECISIONS.md), and what comes next belongs in [ROADMAP.md](ROADMAP.md).

Entry format:

```
## YYYY-MM-DD — short title

**Version:** v0 | v1 | …        **By:** Nayan | Claude Code | both

- What was done, one line per item.

**Decisions:** IDs added or changed, or "none".
**Docs updated:** files touched, or "none".
**Follow-ups:** anything left open, or "none".
```

---

## 2026-12-31 — `.env` for development keys; docs prepared for step 4

**Version:** v0        **By:** Nayan (request), Claude Code

- Added `.env.example` with the two API key variables. `uv run --env-file .env` loads the real `.env`, so Satchel needs no code change and no new dependency; it still reads keys only from the environment.
- Marked the study guide items finished with step 3 and noted where to continue: topic 3, or topic 4 without the keys.
- Deleted the merged branches `v0/docs-sync` and `v3/model-router-plan`.

**Decisions:** none.
**Docs updated:** `README.md`, `ARCHITECTURE.md` (§9), `CLAUDE.md`, `STUDY_GUIDE.md`, `ROADMAP.md`, this file.
**Follow-ups:** get the API keys; study topics 3–5; confirm A-05; then write the `Provider` port (step 4).

## 2026-12-31 — Neutral message format written

**Version:** v0        **By:** both (Nayan: design and models; Claude Code: tests and docs)

- Nayan worked through study guide topics 1 and 2, drafted one conversation in the Anthropic, OpenAI-compatible and neutral formats, and wrote the models in `src/satchel/core/messages.py`: `Message`, `Author` and the text, tool-call, tool-result and provider-owned blocks.
- Validators make sure a tool call has either parsed arguments or the unparsed text, and that assistant messages, and only those, have an author.
- Added `tests/test_messages.py`. 76 tests in total.

**Decisions:** A-13 added.
**Docs updated:** `DECISIONS.md`, `ARCHITECTURE.md` (§5, §10), `ROADMAP.md` (v0 progress), `CLAUDE.md`, `README.md`, this file.
**Follow-ups:** confirm A-05 and study topics 3–5 before step 4; get the API keys; decide what an author's `provider` holds. `Message` does not check which blocks each role may hold.

## 2026-12-30 — Model router and answer cache added to the plan

**Version:** v3 (planning), with effects on v0        **By:** Nayan (idea and decisions), Claude Code (design check, recording it)

- Checked a model router and an answer cache against the design. Neither conflicts with it; both are planned for v3, after the agent and its evaluation.
- Found a gap that exists without the router too: the planned `Message` had nowhere to keep Claude's signed thinking blocks, which should be sent back unchanged. v0 step 3 now allows for them.
- Noted what v0 steps 4 and 6 need so the router can be added without a rewrite: token usage per provider call, and a provider passed in for each turn.
- Documentation only; no code changed.

**Decisions:** A-10, A-11 and A-12 added; O-11 and O-12 opened.
**Docs updated:** `DECISIONS.md`, `ARCHITECTURE.md` (§5, new §12), `ROADMAP.md`, `STUDY_GUIDE.md`, `CLAUDE.md`, this file.
**Follow-ups:** merge this before starting step 3, so that A-11 is in place. In v1, decide how `/strict` can be toggled in the middle of a chat, since strict mode is partly a system prompt and that should not change during a conversation (`ARCHITECTURE.md` §5).

## 2026-12-25 — Neutral message format confirmed

**Version:** v0        **By:** Nayan (decision), Claude Code (recording it)

- Confirmed that the core uses one provider-neutral message format and that each adapter translates to and from it. This unblocks v0 step 3.
- Replaced the outdated roadmap note about the first CI run: CI passes on `main`.

**Decisions:** A-04 moved from Proposed to Decided.
**Docs updated:** `DECISIONS.md`, `ROADMAP.md` (v0 progress), `STUDY_GUIDE.md`, this file.
**Follow-ups:** write the message format (step 3); protect `main` on GitHub; confirm A-05 before step 4.

## 2026-12-12 — Merging pull requests on request

**Version:** v0        **By:** Nayan (rule), Claude Code (recording it)

- Logged the GitHub CLI in on the development machine, so Claude Code can open and merge pull requests.
- Set the rule that Claude Code does so only when asked, one pull request at a time, after CI passes, with rebase as the default method.
- First merges done this way, on request: the desktop interaction plan (#1), the study guide (#2) and this rule (#3).

**Decisions:** P-09 added; P-08 refined by it.
**Docs updated:** `DECISIONS.md`, `CLAUDE.md` (rule 7), this file.
**Follow-ups:** protect `main` on GitHub (require a pull request and passing CI); it has no protection yet.

## 2026-12-12 — Study guide for v0

**Version:** v0        **By:** Claude Code

- Wrote `docs/STUDY_GUIDE.md`: seven v0 topics (Pydantic models, provider API differences, streaming, asyncio, ports with `Protocol`, the turn function, the SDKs), each with links, an exercise, self-check questions and a checklist, plus short outlines for v1, v1.5 and v2.
- Checked every external link on 2026-12-12; the Anthropic, OpenAI and Pydantic docs have moved to new hosts, and the guide uses the new addresses.
- Linked the guide from `README.md`, `CLAUDE.md` and the "Before starting v0" list in `ROADMAP.md`.

**Decisions:** none.
**Docs updated:** `STUDY_GUIDE.md` (new), `README.md`, `CLAUDE.md`, `ROADMAP.md`, this file.
**Follow-ups:** Expand the v1 outline into full topics when v1 starts.

## 2026-11-24 — Desktop interaction levels added to the plan

**Version:** v2, v3 (planning)        **By:** Nayan (scope and choices), Claude Code (recording it)

- Recorded three levels of system interaction: commands, apps with their own control interface, and acting inside GUI apps. Levels 1 and 2 are v2 through `run_command` and recipes; level 3 is v3 or later.
- Planned a `detach` option on `run_command` so GUI apps are launched by the executor without blocking the turn.
- Set the rules for level 3 ahead of time: screen, accessibility-tree and clipboard reads always ask and are never remembered; desktop input is privileged; commands that run other commands are never read-only.
- Noted that the v0 message format should leave room for image content in tool results.

**Decisions:** A-09, T-08, T-09, X-08, X-09 added as Decided; T-10, T-11, X-10 added as Proposed; O-10 opened.
**Docs updated:** `DECISIONS.md`, `ARCHITECTURE.md` (§5, §7), `ROADMAP.md` (v2 steps 6–7 and done-when, v3 list), `VISION.md`, `CLAUDE.md` (safety invariants), this file.
**Follow-ups:** keep A-09 in mind when writing the message format (v0 step 3).

## 2026-11-16 — Docs brought up to date; README written

**Version:** v0        **By:** Claude Code

- Went through every doc against the state of the repository and corrected what had fallen behind.
- Added a "v0 progress" table to the roadmap: ten steps with owner, status and what each one needs first, plus the questions still to settle in v0.
- Wrote `README.md`, which had been empty: what Satchel is, its current state, how to set up for development, and where the docs are.
- First piece of work done on a branch (`v0/docs-sync`) under P-08.

**Decisions:** none.
**Docs updated:** `README.md`, `ROADMAP.md` (v0 progress), `ARCHITECTURE.md` (status line, §10), `CLAUDE.md` (pointer to the progress table), this file.
**Follow-ups:** the questions listed under "v0 progress" in the roadmap.

## 2026-11-16 — Branch workflow adopted

**Version:** v0        **By:** Nayan (decision), Claude Code (recording it)

- From here on, each piece of work is done on its own branch and reaches `main` through a pull request once CI passes. Everything up to and including config loading was committed directly to `main`.

**Decisions:** P-08 added.
**Docs updated:** `DECISIONS.md`, `CLAUDE.md` (standing rule 7), this file.
**Follow-ups:** optionally protect `main` on GitHub so the rule is enforced there too.

## 2026-11-16 — Config loading

**Version:** v0        **By:** Claude Code

- Added the `config` package: `Paths` (XDG locations, computed without creating anything on disk), `Settings` and `ProviderSettings` (Pydantic models), `load_settings()` and `read_api_key()`.
- Providers are named entries in `config.toml`, each with a `type`, a `model`, and optionally `base_url` and `api_key_env`; top-level `provider` selects the active one.
- API keys are never stored in the settings. Only the name of the environment variable is, and the key is read when needed.
- Config problems are reported as a single message naming the file and the field.
- Added `satchel config`, which shows the loaded settings and file locations and reports each key variable only as set or not set, and a global `--config PATH` option.
- Added pydantic as the first runtime dependency and enabled its mypy plugin.
- Added tests for paths, loading, key lookup and the new command, plus a test that `config` imports nothing else from Satchel. 57 tests in total.

**Decisions:** none new. pydantic is covered by S-01, TOML by S-09. XDG lookup is written by hand instead of adding `platformdirs` (A-07, P-04).
**Docs updated:** `ARCHITECTURE.md` (§9: config schema and loader rules), `CLAUDE.md` (state, commands, config notes, commit rule), this file.
**Follow-ups:**
- Building a provider object from the settings comes with `satchel chat`, once the `Provider` port and adapters exist.
- `recipes.toml` loading is v2.
- Everything up to this entry has been pushed to `main`. The result of the CI runs has not been checked from the development machine.

## 2026-11-16 — Ports live in the core

**Version:** v0        **By:** Nayan (decision), Claude Code (recording it)

- Settled where the port `Protocol` classes live: in `core`, with adapter packages holding only implementations.
- Extended the boundary test so `core` may not import `satchel.storage` or `satchel.tracing` either, in addition to `satchel.providers` and `satchel.interface`.
- Confirmed TOML as the format for config and recipes.

**Decisions:** A-08 added; O-09 resolved by A-08; S-09 moved from Proposed to Decided.
**Docs updated:** `DECISIONS.md`, `ARCHITECTURE.md` (§2, §3, §10), this file.
**Follow-ups:** where the knowledge base's own ports live is decided when v1 starts.

## 2026-11-16 — Project scaffolding for v0

**Version:** v0 (setup)        **By:** Claude Code

- Moved the uv project from `satchel/` to the repository root, so the layout matches ARCHITECTURE.md §10 and the root `.venv`.
- Added `.gitignore` and removed a committed `.pyc` file from version control.
- Set `requires-python` to `>=3.12`, filled in the project description and licence metadata.
- Added ruff, pytest and mypy as dev dependencies, with configuration in `pyproject.toml`, and created `uv.lock`.
- Created empty packages for the v0 modules: `core`, `providers`, `interface`, `config`, `tracing`, `storage`.
- Replaced the `uv init` stub with a thin `argparse` CLI (`satchel --version`, and a `satchel chat` stub that reports it is not implemented).
- Added `tests/test_cli.py` and `tests/test_architecture.py`. The second one fails if anything under `core/` imports `satchel.providers` or `satchel.interface`.
- Added a GitHub Actions workflow that runs ruff, mypy and pytest on Python 3.12 and 3.14.
- Checked name availability: the PyPI name `satchel` is taken by an unrelated placeholder project.
- Added a "Standing rules" section to `CLAUDE.md` and rewrote its layout and commands sections.

**Decisions:** S-11 (mypy), S-12 (argparse, proposed), S-13 (Python 3.12 floor) added; O-01 updated with the name-check result; O-09 (where ports live) opened; P-01 status updated.
**Docs updated:** `CLAUDE.md`, `DECISIONS.md`, `ARCHITECTURE.md` (§10, §11), `ROADMAP.md` (pre-v0 checklist), this file.
**Follow-ups:**
- The CI workflow has not run yet; it runs on the first push.
- Python 3.12 is not installed locally, so 3.12 compatibility is checked only in CI.
- O-09 needs a decision before the `Provider` port is written.
- A fallback PyPI distribution name is needed before publishing (O-01).
- `README.md` is still empty.

## 2026-11-16 — uv project created; CLAUDE.md written

**Version:** pre-v0        **By:** both

- Nayan created the Python project with `uv init` (commit `a913627`).
- Claude Code wrote the first `CLAUDE.md` from the design docs.

**Decisions:** none.
**Docs updated:** `CLAUDE.md`.
**Follow-ups:** none.

## 2026-11-12 — Repository created; design docs committed

**Version:** pre-v0        **By:** Nayan

- Created the GitHub repository with the MIT licence (commit `c320448`).
- Committed the four design documents written on 2026-11-11: `VISION.md`, `ARCHITECTURE.md`, `DECISIONS.md`, `ROADMAP.md` (commit `a3d2da6`).

**Decisions:** the initial decision log (P, A, S, K, T, X and O series).
**Docs updated:** all four created.
**Follow-ups:** none.
