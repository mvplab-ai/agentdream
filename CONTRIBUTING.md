# Contributing to agentdream

Thanks for helping! agentdream aims to stay small, dependable and dependency-free.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Security reports belong in
[SECURITY.md](SECURITY.md), not in a public issue.

## Where to start

What is planned and why is in [docs/ROADMAP.md](docs/ROADMAP.md), with an issue for each item and a short
list of good first ones. Comment on an issue before you start so two people do not do the same work. For
anything not on the roadmap, open an issue first and describe the problem before the solution.

Ways to help that are not code:

- **Run a dream on your own notes and report what it got wrong.** A false merge or a bad correction, with
  the two notes involved, is the most useful bug report this project can get.
- **Contribute a labelled case** for the real-transcript evaluation
  ([#20](https://github.com/mvplab-ai/agentdream/issues/20)). Never post raw session files: redact first.
- **Run the Claude Code evaluation on a model or harness version that has not been tested**
  (`python evals/claude_code/run.py`) and share `results.json`.

## Ground rules

- **The core stays stdlib-only.** No required runtime dependencies. HTTP goes through `urllib`, MCP is
  hand-rolled JSON-RPC. Optional integrations must import lazily and degrade gracefully.
- **Never mutate input.** Every adapter writes a *new* store. If you add an adapter, add it to the
  parametrized hash-before/after test in `tests/test_safety.py`.
- **Heuristics must be general.** Deterministic rules should be phrased in terms of language patterns
  (polarity, value slots, confirmation/failure cues), never in terms of specific test strings. New rules
  need a test with *different* wording than the motivating example (see `test_correction_is_general_not_hardcoded`).
- **Every change must be explainable.** Operations carry a reason, and corrections and insights carry
  transcript evidence (`file:line` + quote).

## Setup

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"                 # pytest, pytest-cov, hypothesis, ruff, mypy
.venv/bin/pip install "git+https://github.com/systemagents-ai/stancelog"   # optional: run the stancelog adapter tests too
.venv/bin/python -m pytest -q                      # ~25 s
# optional: eval "$(agentdream completions bash)"  # or zsh; fish: agentdream completions fish | source
.venv/bin/python -m pytest -q -m edge              # only the edge-case suite (tests/edge)
.venv/bin/python scripts/edge_case_table.py --write docs/EDGE_CASES.md   # refresh EDGE_CASES.md + the table in docs/TESTING.md
.venv/bin/python -m pytest -q --cov=agentdream --cov-report=term-missing   # CI enforces fail_under
.venv/bin/ruff check src tests examples
.venv/bin/mypy                                     # config in pyproject.toml
```

Docs are tested too: `tests/test_docs.py` runs every Python block marked `<!-- test: run -->` in the
README and `docs/`, parses every `agentdream ...` command line against the real CLI, and lints the Mermaid
diagrams. If you change `examples/memory` or `examples/sessions`, copy them over `src/agentdream/demo_data/` too
(`tests/test_demo.py` fails until you do). Regenerate the README's before/after sample with
`python examples/run_example.py` if you change
the heuristics.

Edge cases go in `tests/edge/test_<area>.py` (one file per area) with a one-line docstring per test; the
first docstring line becomes the case text in [docs/EDGE_CASES.md](docs/EDGE_CASES.md) and
[docs/TESTING.md](docs/TESTING.md). Fix the code to make a case pass, never the assertion.

Live tests (`tests/test_live.py` and `tests/live/`) run only when you opt in:
`AGENTDREAM_LIVE=1` (logged-in `claude` CLI), `AGENTDREAM_OLLAMA_MODEL=...`, and/or `ANTHROPIC_API_KEY`.
They are never part of CI. What has actually been run live vs mocked is recorded in
[docs/TESTING.md](docs/TESTING.md).

## Layout

See the module map in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#module-map). In short:

```
src/agentdream/
  models.py          MemoryEntry, Message, Transcript, Evidence, Operation, apply_operations
  text.py            normalisation, stemming, claim extraction, value slots (memoised)
  blocking.py        exact candidate generation (prefix filtering, inverted indexes)
  chunking.py        token-budgeted chunks for LLM map-reduce
  adapters/          markdown, json/jsonl, sqlite, stancelog (lazy) + registry
  loaders.py         transcript formats + auto-detection
  redact.py          secret redaction (patterns + entropy)
  context.py         DreamConfig, DreamContext
  engine/            deterministic heuristics; LLM prompts, planning, validation, reduce, fallback
  backends/          deterministic, anthropic, openai(-compatible), claude-cli + registry
  pipeline.py        phases (load, redact, limits, consolidate, verify, insights, write)
  report.py          report.md / report.json / diff
  jobs.py            DreamJob (status, persistence, cancel)
  review.py          accept (partial, by type / confidence), discard, restore
  check.py           read-only report: duplicates, conflicts, missing paths, dead commands (`agentdream check`)
  mentions.py        notes no session has mentioned for a while (the report's "Not mentioned recently")
  waiting.py         staged changes nobody reviewed yet (`agentdream pending`, the session-start notice)
  scheduler.py       idle / interval / every-N-sessions triggers
  claude_hook.py     Claude Code hook + settings.json installer; installer for the /dream skill
  skill/SKILL.md     the bundled Claude Code skill (instructions, not code)
  bench.py           labelled synthetic store, before / after scoring, model reader (`agentdream benchmark`)
  config.py          config files, env vars, precedence (_toml.py: TOML loading)
  mcp_server.py      stdio MCP server
  api.py             dream(), dream_async()
  demo.py            `agentdream demo`: a dry run over demo_data/ copied to a new folder
  demo_data/         copy of examples/memory and examples/sessions shipped in the wheel (a test keeps them equal)
  util.py            atomic writes, hashing, timestamps, token estimate
  cli.py             `agentdream` command
  completions.py     bash / zsh / fish completion scripts generated from the CLI parser
evals/claude_code/   the evaluation on Claude Code itself: run.py and its results.json
plugin/              the Claude Code plugin; its skill is built from src/agentdream/skill/SKILL.md
                     by scripts/build_plugin.py (a test fails if it drifts)
.claude-plugin/      marketplace.json, so `/plugin marketplace add mvplab-ai/agentdream` works
site/                agentdream.dev: page.html is the source, index.html is built from it
```

## The benchmark and the evaluation

- `agentdream benchmark` must keep passing its own tests after an engine change. If a change moves the
  numbers in [docs/BENCHMARK.md](docs/BENCHMARK.md), update the tables in the same pull request.
- **Do not tune the engine to the evaluation.** `evals/claude_code/` is there to find out what a dream
  does, so a miss it shows is reported in the docs, not patched with a rule that only fits that case.
- The Claude Code evaluation spends real usage on the runner's own login (the published run of 270
  sessions cost $15.95). It is never part of CI. Re-run it only when the engine's corrections change, and
  commit the new `results.json` with the docs.
- Every evaluation needs controls: cases where the right answer is to change nothing.

## The site

Edit `site/page.html`, then run `python scripts/build_site.py` to rebuild `site/index.html`. A test fails
if the two drift. Numbers on the site must match [docs/BENCHMARK.md](docs/BENCHMARK.md). A push to `main`
that touches `site/` deploys to https://agentdream.dev.

## Releases

Maintainers only. Bump the version in `pyproject.toml`, `src/agentdream/__init__.py`, `SECURITY.md` and
`plugin/.claude-plugin/plugin.json` in the pull request (a test checks the last one). If the skill uses
a new command, publish the package first, then raise `MIN_VERSION` in `scripts/build_plugin.py`.
After it merges and CI passes on `main`: `uv build`, `uvx twine check --strict dist/*`, install the wheel into a clean environment and run it, publish, then create the GitHub release
on the same commit with the two built files attached. A PyPI version can never be replaced.

## Extending

- **Adapter:** subclass `agentdream.adapters.MemoryAdapter` (`detect`, `load`, `write(entries, dest)`) and
  `register_adapter("name", Cls)`, or expose it via the `agentdream.adapters` entry-point group.
- **Backend:** subclass `agentdream.LLMBackend` (`complete(system, prompt, json_schema=None) -> str`) and
  `register_backend`, or use the `agentdream.backends` entry-point group.
- **Transcript format:** `agentdream.register_loader("name", parse_fn)`. `parse_fn(path, text)` returns
  `list[Message]` with `line_no` set.
- **Phase:** `Pipeline.default().replace("insights", my_fn)` / `.insert_after("verify", "lint", fn)`.

## Pull requests

- Keep PRs focused; include tests; run `python -m pytest -q`, `ruff check` and `mypy` locally (CI runs
  Python 3.10–3.13 on Linux, plus a best-effort macOS job, and the lint job).
- Describe behaviour changes in the README if they are user-visible.
- If a change finishes or reorders a roadmap item, update [docs/ROADMAP.md](docs/ROADMAP.md) and its
  "Last reviewed" line.
- Be kind in reviews.

## Supporting the project

agentdream is maintained in spare time. There is no sponsorship page yet; if one is set up it will be
linked here and from the repository's Sponsor button. Until then the most useful support is a star on the
repository, a bug report from a dream over real notes, and a labelled case for
[#20](https://github.com/mvplab-ai/agentdream/issues/20).
