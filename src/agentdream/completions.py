"""Generate bash, zsh, and fish completion scripts from the real argparse CLI."""

from __future__ import annotations

import argparse
from dataclasses import dataclass

SHELLS = ("bash", "zsh", "fish")


@dataclass(frozen=True)
class Flag:
    names: tuple[str, ...]
    takes_value: bool
    choices: tuple[str, ...]


@dataclass(frozen=True)
class Command:
    name: str
    flags: tuple[Flag, ...]


@dataclass(frozen=True)
class Surface:
    commands: tuple[Command, ...]
    top_flags: tuple[Flag, ...]


def inspect_parser(parser: argparse.ArgumentParser) -> Surface:
    commands: list[Command] = []
    top_flags: list[Flag] = []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, sub in action.choices.items():
                commands.append(Command(name, _flags(sub)))
        elif action.option_strings:
            top_flags.append(_flag(action))
    commands.sort(key=lambda c: c.name)
    return Surface(tuple(commands), tuple(top_flags))


def render(shell: str, parser: argparse.ArgumentParser | None = None) -> str:
    if shell not in SHELLS:
        raise ValueError(f"unsupported shell: {shell}")
    if parser is None:
        from .cli import build_parser

        parser = build_parser()
    surface = inspect_parser(parser)
    if shell == "bash":
        return _bash(surface)
    if shell == "zsh":
        return _zsh(surface)
    return _fish(surface)


def _flags(parser: argparse.ArgumentParser) -> tuple[Flag, ...]:
    flags: list[Flag] = []
    for action in parser._actions:
        if action.option_strings:
            flags.append(_flag(action))
    return tuple(flags)


def _flag(action: argparse.Action) -> Flag:
    choices: tuple[str, ...] = ()
    if action.choices is not None:
        choices = tuple(str(c) for c in action.choices)
    takes_value = action.nargs != 0
    return Flag(tuple(action.option_strings), takes_value, choices)


def _words(flags: tuple[Flag, ...]) -> list[str]:
    names: list[str] = []
    for flag in flags:
        names.extend(flag.names)
    return names


def _bash(surface: Surface) -> str:
    commands = " ".join(c.name for c in surface.commands)
    top = " ".join(_words(surface.top_flags))
    flag_cases = []
    value_cases = []
    choice_cases = []
    for cmd in surface.commands:
        flag_cases.append(f"    {cmd.name}) flags={_bash_quote(' '.join(_words(cmd.flags)))} ;;")
        value_names = [n for f in cmd.flags if f.takes_value for n in f.names]
        if value_names:
            value_cases.append(f"    {cmd.name}) value_flags={_bash_quote(' '.join(value_names))} ;;")
        for flag in cmd.flags:
            if flag.choices:
                for name in flag.names:
                    choice_cases.append(
                        f"    {cmd.name}:{name}) choices={_bash_quote(' '.join(flag.choices))} ;;"
                    )
    top_value = [n for f in surface.top_flags if f.takes_value for n in f.names]
    return f"""# bash completion for agentdream, generated from agentdream.cli.build_parser()
_agentdream() {{
  local cur prev cmd flags value_flags choices i
  COMPREPLY=()
  cur="${{COMP_WORDS[COMP_CWORD]}}"
  prev="${{COMP_WORDS[COMP_CWORD-1]}}"
  cmd=""
  for ((i = 1; i < COMP_CWORD; i++)); do
    case "${{COMP_WORDS[i]}}" in
      -*) ;;
      *) cmd="${{COMP_WORDS[i]}}"; break ;;
    esac
  done
  flags=""
  value_flags={_bash_quote(" ".join(top_value))}
  choices=""
  if [[ -z "$cmd" ]]; then
    COMPREPLY=( $(compgen -W {_bash_quote(commands + " " + top)} -- "$cur" || true) )
    return 0
  fi
  case "$cmd" in
{chr(10).join(flag_cases)}
  esac
  case "$cmd" in
{chr(10).join(value_cases)}
  esac
  case "$cmd:$prev" in
{chr(10).join(choice_cases)}
  esac
  if [[ -n "$choices" ]]; then
    COMPREPLY=( $(compgen -W "$choices" -- "$cur" || true) )
    return 0
  fi
  case " $value_flags " in
    *" $prev "*)
      COMPREPLY=( $(compgen -f -- "$cur" || true) )
      return 0
      ;;
  esac
  COMPREPLY=( $(compgen -W "$flags" -- "$cur" || true) )
  return 0
}}
complete -F _agentdream agentdream
"""


def _zsh(surface: Surface) -> str:
    commands = " ".join(c.name for c in surface.commands)
    top = " ".join(_words(surface.top_flags))
    flag_assigns = []
    value_assigns = []
    choice_assigns = []
    for cmd in surface.commands:
        key = cmd.name.replace("-", "_")
        flag_assigns.append(f"_agentdream_flags_{key}={_zsh_quote(' '.join(_words(cmd.flags)))}")
        value_names = [n for f in cmd.flags if f.takes_value for n in f.names]
        value_assigns.append(f"_agentdream_values_{key}={_zsh_quote(' '.join(value_names))}")
        for flag in cmd.flags:
            if flag.choices:
                for name in flag.names:
                    ckey = name.lstrip("-").replace("-", "_")
                    choice_assigns.append(
                        f"_agentdream_choices_{key}_{ckey}={_zsh_quote(' '.join(flag.choices))}"
                    )
    return f"""#compdef agentdream
# zsh completion for agentdream, generated from agentdream.cli.build_parser()
{_zsh_join(flag_assigns)}
{_zsh_join(value_assigns)}
{_zsh_join(choice_assigns)}
_agentdream_commands={_zsh_quote(commands)}
_agentdream_top_flags={_zsh_quote(top)}

_agentdream_complete() {{
  local cur cmd prev flags values choices key ckey i
  local -a words_in
  words_in=("$@")
  if (( $#words_in == 0 )); then
    return 0
  fi
  cur="${{words_in[-1]}}"
  cmd=""
  prev=""
  if (( $#words_in >= 2 )); then
    prev="${{words_in[-2]}}"
  fi
  for ((i = 2; i < $#words_in; i++)); do
    case "${{words_in[i]}}" in
      -*) ;;
      *) cmd="${{words_in[i]}}"; break ;;
    esac
  done
  if [[ -z "$cmd" ]]; then
    _agentdream_emit "$cur" ${{(z)_agentdream_commands}} ${{(z)_agentdream_top_flags}}
    return 0
  fi
  key="${{cmd//-/_}}"
  flags="${{(P)${{:-_agentdream_flags_$key}}}}"
  values="${{(P)${{:-_agentdream_values_$key}}}}"
  ckey="${{prev#--}}"
  ckey="${{ckey#-}}"
  ckey="${{ckey//-/_}}"
  choices="${{(P)${{:-_agentdream_choices_${{key}}_${{ckey}}}}}}"
  if [[ -n "$choices" ]]; then
    _agentdream_emit "$cur" ${{(z)choices}}
    return 0
  fi
  if [[ " $values " == *" $prev "* ]]; then
    return 0
  fi
  _agentdream_emit "$cur" ${{(z)flags}}
}}

_agentdream_emit() {{
  local prefix="$1"
  shift
  local cand
  for cand in "$@"; do
    if [[ "$cand" == "$prefix"* ]]; then
      print -r -- "$cand"
    fi
  done
}}

_agentdream() {{
  local -a cands
  cands=("${{(@f)$(_agentdream_complete "${{words[@]}}")}}")
  compadd -a cands
}}

if (( $+functions[compdef] )); then
  compdef _agentdream agentdream
fi
"""


def _fish(surface: Surface) -> str:
    lines = [
        "# fish completion for agentdream, generated from agentdream.cli.build_parser()",
        "complete -c agentdream -f",
    ]
    for flag in surface.top_flags:
        lines.append(_fish_flag("agentdream", None, flag))
    for cmd in surface.commands:
        lines.append(f"complete -c agentdream -n '__fish_use_subcommand' -a {_fish_quote(cmd.name)}")
        for flag in cmd.flags:
            lines.append(_fish_flag("agentdream", cmd.name, flag))
    return "\n".join(lines) + "\n"


def _fish_flag(prog: str, cmd: str | None, flag: Flag) -> str:
    parts = [f"complete -c {prog}"]
    if cmd is None:
        parts.append("-n '__fish_use_subcommand'")
    else:
        parts.append(f"-n '__fish_seen_subcommand_from {cmd}'")
    longs = [n[2:] for n in flag.names if n.startswith("--")]
    shorts = [n[1:] for n in flag.names if n.startswith("-") and not n.startswith("--")]
    if longs:
        parts.append(f"-l {longs[0]}")
    if shorts:
        parts.append(f"-s {shorts[0]}")
    if flag.takes_value:
        parts.append("-r")
    if flag.choices:
        parts.append("-a " + _fish_quote(" ".join(flag.choices)))
    return " ".join(parts)


def _bash_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


def _zsh_quote(value: str) -> str:
    return "'" + value.replace("'", "'\\''") + "'"


def _fish_quote(value: str) -> str:
    return "'" + value.replace("'", "\\'") + "'"


def _zsh_join(lines: list[str]) -> str:
    return "\n".join(lines)
