# completions

`agentdream completions bash|zsh|fish` prints a completion script generated from the real CLI parser. Loading that script lets Tab complete visible subcommands, `dream` flags, and filesystem paths.

## Sub-features

- `completions-bash` prints a bash script that sources cleanly.
- `completions-zsh` prints a zsh script that sources cleanly.
- `completions-fish` prints a fish script that sources cleanly.
- `completions-tab` offers visible subcommands after `agentdream ` and `--memory` after `agentdream dream --`.
- `completions-paths` completes a path with spaces after `--memory`.
- `completions-hidden` does not offer `hook-worker`.
- `completions-invalid` rejects a missing or unsupported shell with no traceback.

## How to get to it (user POV)

- Run `agentdream completions bash` and load the script in bash.
- Run `agentdream completions zsh` and load the script in zsh.
- Run `agentdream completions fish | source` in fish.
- Type `agentdream ` or `agentdream dream --` and press Tab.
- Type `agentdream dream --memory path` and press Tab when `path with spaces` exists.

## Driving it with agentdream CLI

Preconditions:

- `bash`, `zsh`, and `fish` are on `PATH`. If zsh or fish is missing, report that path as unreachable.
- Write generated scripts under `$VERIFY_WORK/completions/`.
- Create `$VERIFY_WORK/completions/path with spaces/`.

- **Bash script.** Run `drive.sh -- agentdream completions bash`. Exit code `0`. Stdout contains `complete -o filenames -F _agentdream agentdream` and every visible subcommand, including `dream` and `completions`. Stdout does not contain `hook-worker`. Stderr is empty.
- **Zsh script.** Run `drive.sh -- agentdream completions zsh`. Exit code `0`. Stdout contains `#compdef agentdream` and `compdef`. Stdout does not contain `hook-worker`. Stderr is empty.
- **Fish script.** Run `drive.sh -- agentdream completions fish`. Exit code `0`. Stdout contains `complete -c agentdream`. Stdout does not contain `hook-worker`. Stderr is empty.
- **Bash load and Tab candidates.** Save the bash script to `$VERIFY_WORK/completions/agentdream.bash`, source it, and complete `agentdream dr` and `agentdream dream --me`. The first list is `dream`. The second list contains `--memory`. Completing `agentdream ` does not offer `hook-worker`.
- **Bash path with spaces.** In `$VERIFY_WORK/completions`, source the bash script and complete `agentdream dream --memory path`. The candidate list is `path with spaces`.
- **Zsh load.** Save the zsh script to `$VERIFY_WORK/completions/agentdream.zsh` and run `zsh -n` on it, then source it and call `_agentdream_complete agentdream dream --`. The output contains `--memory`, `--sessions`, `--backend`, and `--model`.
- **Zsh path with spaces.** In `$VERIFY_WORK/completions`, source the zsh script and call `_agentdream_complete agentdream dream --memory path`. The output contains `path with spaces`.
- **Fish load.** Save the fish script to `$VERIFY_WORK/completions/agentdream.fish`, `source` it in fish, and run `complete -C 'agentdream dream --'`. The output contains `--memory`, `--sessions`, `--backend`, and `--model`.
- **Fish path with spaces.** In `$VERIFY_WORK/completions`, source the fish script and run `complete -C 'agentdream dream --memory path'`. The output contains `path with spaces`.
- **Invalid shell.** Run `drive.sh -- agentdream completions powershell`. Exit code `2`. Stderr contains an error and does not contain `Traceback`.
- **Existing help.** Run `drive.sh -- agentdream dream --help`. Exit code `0`. Stdout still lists `--memory`, `--sessions`, `--backend`, and `--model`.
- **Proof.** Keep the three scripts, the candidate lists, the path candidates, and the invalid-shell stderr.

## Gotchas

- The command prints only the script. Extra banners on stdout would break `eval "$(agentdream completions bash)"`.
- Fish names long flags as `-l memory`, not `--memory`, inside the script. `complete -C` still offers `--memory`.
- Completions must come from `agentdream.cli.build_parser()`. A hand-written command list drifts when a subcommand is added.
- Hidden commands such as `hook-worker` stay out of the candidate lists.
- Generating a script must not write to `AGENTDREAM_HOME` or the user's shell startup files.
- bash 3.2 treats `"${COMPREPLY[@]}"` as unbound when the array is empty. Completion helpers must tolerate a nomatch.
