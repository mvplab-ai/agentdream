# agentdream verification map

This directory is the maintained source for verifying user-facing behavior of agentdream. Read this index, then use the matching feature file.

## Baseline preconditions

- Launch with `.cursor/skills/verify-agentdream/scripts/launch.sh`.
- Source `factory-evidence/verify-latest.env` so child processes inherit `VERIFY_WORK`.
- Put `.venv/bin` on `PATH`.
- Run `.cursor/skills/verify-agentdream/scripts/doctor.sh` and require `doctor: ok`.
- Never drive a store or jobs directory that this run did not create.
- Keep `AGENTDREAM_HOME` inside `VERIFY_WORK`.

## Driving conventions

- Start every recipe from the baseline unless its preconditions say otherwise.
- Run CLI commands through `drive.sh -- agentdream ...`.
- Treat flags as literal. `demo --dir` needs a new or empty directory.
- After a mutation, read the store back. Do not trust the success line alone.
- Restore seeded data after a mutation when a later recipe needs the original bytes.
- Do not remove proof artifacts during cleanup.

## Proof and skip reporting

- CLI proof includes the command, stdout, stderr, and exit code.
- Mutation proof includes a second read of the stored files.
- Record the feature id with every artifact.
- Report an unreachable path with the attempted command and the unmet precondition.
- Do not report a skipped entry point as verified through a different path.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph. It then uses exactly four H2 sections in this order: `Sub-features`, `How to get to it (user POV)`, `Driving it with agentdream CLI`, and `Gotchas`.

## Features

- [demo](./demo.md) copies the bundled example and runs a dry-run dream.
- [dream](./dream.md) stages a new store and report without changing the input.
- [check](./check.md) reports duplicates, conflicts, missing paths, and dead commands.
- [status](./status.md) shows one job.
- [list](./list.md) lists jobs.
- [show](./show.md) prints a job report or diff.
- [accept](./accept.md) applies a dream, with `--only`, `--types`, and `--include-insights`.
- [pending](./pending.md) lists staged changes that still wait for review.
- [discard](./discard.md) throws away staged output.
- [restore](./restore.md) puts back the backup an accept made.
- [cancel](./cancel.md) requests cancellation of a job.
- [schedule](./schedule.md) dreams on idle, interval, or session triggers.
- [serve-mcp](./serve-mcp.md) runs the MCP stdio server.
- [config](./config.md) prints the effective configuration.
- [hook](./hook.md) is the Claude Code hook entry point.
- [install-claude-hook](./install-claude-hook.md) writes the hook into Claude Code settings.
- [uninstall-claude-hook](./uninstall-claude-hook.md) removes that hook.
- [install-claude-skill](./install-claude-skill.md) adds the `/dream` skill.
- [uninstall-claude-skill](./uninstall-claude-skill.md) removes the `/dream` skill.
- [benchmark](./benchmark.md) scores a dream on a labelled synthetic store.
- [python-api](./python-api.md) covers `dream()` and `dream_async()`.
- [site](./site.md) covers the static site in `site/`.
- [completions](./completions.md) prints bash, zsh, and fish completion scripts and loads them for Tab completion.
