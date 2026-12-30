"""Shell completions are generated from the real CLI parser and load in bash, zsh, and fish."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

import pytest

from agentdream.cli import build_parser, main

SHELLS = ("bash", "zsh", "fish")
DREAM_FLAGS = ("--memory", "--sessions", "--backend", "--model")


def _subcommand_help() -> dict[str, str | None]:
    parser = build_parser()
    sub = next(a for a in parser._actions if getattr(a, "choices", None))
    helps = {action.dest: action.help for action in sub._choices_actions}
    return {name: helps.get(name) for name in sub.choices}


def _subcommands() -> list[str]:
    return sorted(name for name, help_text in _subcommand_help().items() if help_text != "==SUPPRESS==")


def _hidden_subcommands() -> list[str]:
    return sorted(name for name, help_text in _subcommand_help().items() if help_text == "==SUPPRESS==")


def _script(shell: str, capsys) -> str:
    assert main(["completions", shell]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    return captured.out


def _which(shell: str) -> str:
    path = shutil.which(shell)
    if not path:
        pytest.skip(f"{shell} is not installed")
    return path


@pytest.mark.parametrize("shell", SHELLS)
def test_generated_script_mentions_every_subcommand_and_dream_flags(shell, capsys):
    script = _script(shell, capsys)
    assert script.strip(), f"{shell} completion script is empty"
    for cmd in _subcommands():
        assert cmd in script, f"{shell} script is missing subcommand {cmd}"
    for cmd in _hidden_subcommands():
        assert cmd not in script, f"{shell} script offers hidden subcommand {cmd}"
    for flag in DREAM_FLAGS:
        needle = f"-l {flag[2:]}" if shell == "fish" else flag
        assert needle in script, f"{shell} script is missing dream flag {flag}"


@pytest.mark.parametrize("shell", SHELLS)
def test_completions_command_prints_only_the_script(shell, capsys):
    script = _script(shell, capsys)
    assert not script.lower().startswith("usage:")
    assert "Traceback" not in script
    if shell == "bash":
        assert "complete " in script
    elif shell == "zsh":
        assert "compdef" in script or "#compdef" in script
    else:
        assert "complete " in script or "complete -c" in script


def test_unsupported_shell_and_missing_shell_fail_without_traceback(capsys):
    with pytest.raises(SystemExit) as missing:
        main(["completions"])
    missing_err = capsys.readouterr().err
    assert missing.value.code not in (0, None)
    assert "Traceback" not in missing_err
    assert missing_err.strip()

    with pytest.raises(SystemExit) as bad:
        main(["completions", "powershell"])
    bad_err = capsys.readouterr().err
    assert bad.value.code not in (0, None)
    assert "Traceback" not in bad_err
    assert bad_err.strip()


def test_completions_help_and_existing_help_still_work(capsys):
    with pytest.raises(SystemExit) as help_exc:
        main(["completions", "--help"])
    assert help_exc.value.code == 0
    assert "usage:" in capsys.readouterr().out

    with pytest.raises(SystemExit) as root_help:
        main(["--help"])
    assert root_help.value.code == 0
    root_out = capsys.readouterr().out
    assert "dream" in root_out
    assert "completions" in root_out

    with pytest.raises(SystemExit) as dream_help:
        main(["dream", "--help"])
    assert dream_help.value.code == 0
    dream_out = capsys.readouterr().out
    for flag in DREAM_FLAGS:
        assert flag in dream_out


def test_generating_completions_does_not_touch_memory_or_home(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    home.mkdir()
    store = tmp_path / "MEMORY.md"
    store.write_text("- keep me\n", encoding="utf-8")
    before = store.read_bytes()
    monkeypatch.setenv("AGENTDREAM_HOME", str(home))
    monkeypatch.setenv("HOME", str(tmp_path / "user-home"))
    (tmp_path / "user-home").mkdir()
    assert main(["completions", "bash"]) == 0
    capsys.readouterr()
    assert store.read_bytes() == before
    assert list(home.iterdir()) == []
    assert list((tmp_path / "user-home").iterdir()) == []


def _run(argv: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged = os.environ.copy()
    if env:
        merged.update(env)
    return subprocess.run(argv, check=False, capture_output=True, text=True, env=merged)


def test_bash_loads_and_completes_subcommands_and_dream_flags(tmp_path, capsys):
    bash = _which("bash")
    script_path = tmp_path / "agentdream.bash"
    script_path.write_text(_script("bash", capsys), encoding="utf-8")
    probe = tmp_path / "probe.bash"
    probe.write_text(
        r"""
set -euo pipefail
source "$1"
complete_line() {
  local line="$1"
  COMP_WORDS=()
  read -r -a COMP_WORDS <<< "$line"
  if [[ "$line" == *" " ]]; then
    COMP_WORDS+=("")
  fi
  COMP_CWORD=$((${#COMP_WORDS[@]} - 1))
  COMPREPLY=()
  _agentdream
  if [ ${#COMPREPLY[@]} -gt 0 ]; then
    printf '%s\n' "${COMPREPLY[@]}"
  fi
}
echo "=== sub ==="
complete_line "agentdream "
echo "=== prefix ==="
complete_line "agentdream dr"
echo "=== nomatch ==="
complete_line "agentdream zzzz"
echo "=== dreamflags ==="
complete_line "agentdream dream --"
echo "=== dreamprefix ==="
complete_line "agentdream dream --me"
echo "=== demoflags ==="
complete_line "agentdream demo --"
""",
        encoding="utf-8",
    )
    proc = _run([bash, str(probe), str(script_path)])
    assert proc.returncode == 0, proc.stderr
    assert "Traceback" not in proc.stderr
    sections = _sections(proc.stdout)
    assert "dream" in sections["sub"]
    assert "completions" in sections["sub"]
    assert "hook-worker" not in sections["sub"]
    assert sections["prefix"] == ["dream"]
    assert sections["nomatch"] == []
    for flag in DREAM_FLAGS:
        assert flag in sections["dreamflags"]
    assert "--memory" in sections["dreamprefix"]
    assert "--dir" in sections["demoflags"]
    assert "--memory" not in sections["demoflags"]


def test_zsh_loads_and_completes_subcommands_and_dream_flags(tmp_path, capsys):
    zsh = _which("zsh")
    script_path = tmp_path / "agentdream.zsh"
    script_path.write_text(_script("zsh", capsys), encoding="utf-8")
    syntax = _run([zsh, "-n", str(script_path)])
    assert syntax.returncode == 0, syntax.stderr
    probe = tmp_path / "probe.zsh"
    probe.write_text(
        r"""
emulate -L zsh
source "$1"
print -r -- "=== sub ==="
_agentdream_complete agentdream ''
print -r -- "=== prefix ==="
_agentdream_complete agentdream dr
print -r -- "=== nomatch ==="
_agentdream_complete agentdream zzzz
print -r -- "=== dreamflags ==="
_agentdream_complete agentdream dream --
print -r -- "=== dreamprefix ==="
_agentdream_complete agentdream dream --me
print -r -- "=== demoflags ==="
_agentdream_complete agentdream demo --
""",
        encoding="utf-8",
    )
    proc = _run([zsh, "-f", str(probe), str(script_path)])
    assert proc.returncode == 0, proc.stderr
    assert "Traceback" not in proc.stderr
    sections = _sections(proc.stdout)
    assert "dream" in sections["sub"]
    assert "hook-worker" not in sections["sub"]
    assert sections["prefix"] == ["dream"]
    assert sections["nomatch"] == []
    for flag in DREAM_FLAGS:
        assert flag in sections["dreamflags"]
    assert "--memory" in sections["dreamprefix"]
    assert "--dir" in sections["demoflags"]
    assert "--memory" not in sections["demoflags"]


def test_fish_loads_and_completes_subcommands_and_dream_flags(tmp_path, capsys):
    fish = _which("fish")
    script_path = tmp_path / "agentdream.fish"
    script_path.write_text(_script("fish", capsys), encoding="utf-8")
    loaded = _run([fish, "-c", f"source {script_path}"])
    assert loaded.returncode == 0, loaded.stderr
    assert loaded.stderr == ""

    def complete(line: str) -> list[str]:
        proc = _run([fish, "-c", f"source {script_path}; complete -C {line!r}"])
        assert proc.returncode == 0, proc.stderr
        words = []
        for row in proc.stdout.splitlines():
            words.append(row.split("\t", 1)[0])
        return words

    sub = complete("agentdream ")
    assert "dream" in sub
    assert "hook-worker" not in sub
    prefix = complete("agentdream dr")
    assert prefix == ["dream"]
    assert complete("agentdream zzzz") == []
    dream_flags = complete("agentdream dream --")
    for flag in DREAM_FLAGS:
        assert flag in dream_flags
    assert "--memory" in complete("agentdream dream --me")
    demo_flags = complete("agentdream demo --")
    assert "--dir" in demo_flags
    assert "--memory" not in demo_flags


def test_bash_completes_paths_with_spaces(tmp_path, capsys):
    bash = _which("bash")
    spaced = tmp_path / "path with spaces"
    spaced.mkdir()
    script_path = tmp_path / "agentdream.bash"
    script_path.write_text(_script("bash", capsys), encoding="utf-8")
    probe = tmp_path / "probe-paths.bash"
    probe.write_text(
        r"""
set -euo pipefail
cd "$2"
source "$1"
COMP_WORDS=(agentdream dream --memory path)
COMP_CWORD=3
COMP_LINE="agentdream dream --memory path"
COMPREPLY=()
_agentdream
if [ ${#COMPREPLY[@]} -gt 0 ]; then
  printf '%s\n' "${COMPREPLY[@]}"
fi
""",
        encoding="utf-8",
    )
    proc = _run([bash, str(probe), str(script_path), str(tmp_path)])
    assert proc.returncode == 0, proc.stderr
    candidates = [line for line in proc.stdout.splitlines() if line]
    assert candidates == ["path with spaces"]
    assert "with" not in candidates
    assert "spaces" not in candidates


def test_zsh_completes_paths_after_memory(tmp_path, capsys):
    zsh = _which("zsh")
    spaced = tmp_path / "path with spaces"
    spaced.mkdir()
    script_path = tmp_path / "agentdream.zsh"
    script_path.write_text(_script("zsh", capsys), encoding="utf-8")
    proc = _run(
        [
            zsh,
            "-f",
            "-c",
            'cd "$1"; source "$2"; _agentdream_complete agentdream dream --memory path',
            "_",
            str(tmp_path),
            str(script_path),
        ],
    )
    assert proc.returncode == 0, proc.stderr
    candidates = [line for line in proc.stdout.splitlines() if line]
    assert any(item.rstrip("/") == "path with spaces" for item in candidates)
    assert "with" not in candidates
    assert "spaces" not in candidates


def test_fish_completes_paths_after_memory(tmp_path, capsys):
    fish = _which("fish")
    spaced = tmp_path / "path with spaces"
    spaced.mkdir()
    script_path = tmp_path / "agentdream.fish"
    script_path.write_text(_script("fish", capsys), encoding="utf-8")
    proc = _run(
        [
            fish,
            "-c",
            f"cd {str(tmp_path)!r}; source {str(script_path)!r}; complete -C 'agentdream dream --memory path'",
        ]
    )
    assert proc.returncode == 0, proc.stderr
    candidates = [row.split("\t", 1)[0] for row in proc.stdout.splitlines() if row]
    assert any(item.rstrip("/") == "path with spaces" for item in candidates)


def test_completions_offers_shell_names(tmp_path, capsys):
    bash = _which("bash")
    script_path = tmp_path / "agentdream.bash"
    script_path.write_text(_script("bash", capsys), encoding="utf-8")
    probe = tmp_path / "probe-shells.bash"
    probe.write_text(
        r"""
set -euo pipefail
source "$1"
COMP_WORDS=(agentdream completions "")
COMP_CWORD=2
COMPREPLY=()
_agentdream
if [ ${#COMPREPLY[@]} -gt 0 ]; then
  printf '%s\n' "${COMPREPLY[@]}"
fi
""",
        encoding="utf-8",
    )
    proc = _run([bash, str(probe), str(script_path)])
    assert proc.returncode == 0, proc.stderr
    offered = set(proc.stdout.splitlines())
    assert {"bash", "zsh", "fish"} <= offered


def test_cli_subprocess_unsupported_shell_has_no_traceback():
    proc = _run([sys.executable, "-m", "agentdream", "completions", "powershell"])
    assert proc.returncode != 0
    assert proc.stdout == ""
    assert "Traceback" not in proc.stderr
    assert proc.stderr.strip()


def _sections(text: str) -> dict[str, list[str]]:
    current = None
    out: dict[str, list[str]] = {}
    for line in text.splitlines():
        if line.startswith("=== ") and line.endswith(" ==="):
            current = line[4:-4]
            out[current] = []
            continue
        if current is None:
            continue
        if line:
            out[current].append(line)
    return out
