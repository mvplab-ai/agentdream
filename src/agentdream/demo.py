"""``agentdream demo``: a dry-run dream over a bundled example, with no model and no network.

The example (``demo_data/``) is a copy of ``examples/memory`` and ``examples/sessions``, shipped inside
the package so that ``pip install agentdream && agentdream demo`` works without cloning the repository.
It is copied into a fresh directory first, so the demo never writes inside the installed package, and
the user can go on to ``show``, ``accept`` and ``restore`` against that copy.
"""

from __future__ import annotations

import contextlib
import os
import shlex
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .jobs import DreamJob
from .models import Operation
from .text import shorten

DATA = Path(__file__).resolve().parent / "demo_data"

# what a first-time reader should see first: changes backed by transcript evidence
_ORDER = {"correct": 0, "contradiction": 1, "replace": 2, "merge": 3, "insight": 4}
_LABEL = {"correct": "corrected", "contradiction": "preference reversed", "replace": "stale value replaced",
          "merge": "duplicates merged", "insight": "new insight"}


class DemoError(ValueError):
    pass


def copy_example(dest: str | os.PathLike[str] | None = None) -> Path:
    """Copy the bundled example into ``dest`` (a new or empty directory), or a new temp directory."""
    if dest is None:
        root = Path(tempfile.mkdtemp(prefix="agentdream-demo-"))
    else:
        root = Path(dest).expanduser().absolute()
        if root.exists() and (not root.is_dir() or any(root.iterdir())):
            raise DemoError(f"{root} is not an empty directory; choose a new or empty one for the demo")
        root.mkdir(parents=True, exist_ok=True)
    for name in ("memory", "sessions"):
        shutil.copytree(DATA / name, root / name)
    return root


@contextlib.contextmanager
def _cwd(path: Path) -> Iterator[None]:
    here = os.getcwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(here)


def run_demo(dest: str | os.PathLike[str] | None = None, backend: str = "deterministic", model: str | None = None,
             **options: Any) -> tuple[DreamJob, Path]:
    """Copy the example and run a dry-run dream over it. Returns (job, example directory).

    The dream runs from inside the example directory so its citations read ``sessions/<file>:<line>``."""
    from .api import dream

    root = copy_example(dest)
    with _cwd(root):
        job = dream("memory", ["sessions"], backend, model=model,
                    jobs_dir=str(root / ".agentdream" / "jobs"), **options)
    return job, root


def _op_lines(op: Operation) -> list[str]:
    out = [f"{op.id}  {_LABEL.get(op.type, op.type)}"]
    for b in op.before[:2]:
        out.append(f"  - {shorten(b, 110)}")
    for a in op.after[:1]:
        out.append(f"  + {shorten(a, 110)}")
    if op.type in ("correct", "contradiction"):
        for ev in op.evidence[:3]:
            out.append(f"    {ev.stance:8} {ev.citation}  \"{shorten(ev.quote, 70)}\"")
    return out


def _jobs_flag(root: Path) -> str:
    """``--jobs-dir ...`` when the default jobs dir in ``root`` would not be the demo's, else ``""``."""
    from .config import resolve

    try:
        configured = resolve({}, cwd=root).dream.get("jobs_dir")
    except Exception:  # an unreadable user config must not break the demo's hints
        configured = None
    if os.environ.get("AGENTDREAM_HOME") or configured:
        return " --jobs-dir " + shlex.quote(str(root / ".agentdream" / "jobs"))
    return ""


def render(job: DreamJob, root: Path, full: bool = False) -> str:
    """The text ``agentdream demo`` prints."""
    if job.status != "completed":
        return f"The demo dream did not complete: {job.status}. {job.error or ''}".strip() + "\n"
    if full:
        return job.report_md
    ops = sorted(job.operations, key=lambda o: (_ORDER.get(o.type, 9), o.id))
    c = job.counts
    n_sessions = sum(1 for p in (root / "sessions").iterdir() if p.is_file())
    n_memory = sum(1 for p in (root / "memory").rglob("*") if p.is_file())
    parts = [f"{c.get('merged', 0)} merged", f"{c.get('replaced', 0)} replaced", f"{c.get('corrected', 0)} corrected",
             f"{c.get('insights', 0)} new insights", f"{c.get('contradictions', 0)} reversed preferences"]
    flag = _jobs_flag(root)
    first = next((o.id for o in ops if o.type == "correct"), ops[0].id if ops else "")
    lines = [
        "agentdream demo: a dry-run dream over a small example. No model, no network.",
        "",
        f"  memory    {root / 'memory'}  ({n_memory} files)",
        f"  sessions  {root / 'sessions'}  ({n_sessions} transcripts)",
        "",
        f"{len(ops)} proposed changes: {', '.join(parts)}.",
        "Nothing has been changed. Corrections cite the transcript lines that prove them.",
        "",
    ]
    for op in ops:
        lines += [*_op_lines(op), ""]
    for w in job.warnings:
        lines.append(f"warning: {w}")
    lines += [
        f"Full report: {job.out_dir / 'report.md'}",
        "",
        "Try the review in this example (it is your own copy, and every accept is reversible):",
        f"  cd {shlex.quote(str(root))}",
        f"  agentdream show {job.id}{flag}",
        f"  agentdream accept {job.id}{flag} --only {first}",
        f"  agentdream restore {job.id}{flag}",
        "",
        "Then on your own agent:",
        "  agentdream dream --memory ./memory --sessions \"./logs/*.jsonl\"",
        "  In Claude Code: agentdream install-claude-skill, then type /dream",
        "",
    ]
    return "\n".join(lines)


__all__ = ["DATA", "DemoError", "copy_example", "render", "run_demo"]
