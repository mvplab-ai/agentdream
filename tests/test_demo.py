"""`agentdream demo`: the bundled example, the dry run over a copy of it, and the hints it prints."""

import pytest

from agentdream import demo
from agentdream.cli import main

from conftest import EXAMPLES, hash_tree


def _files(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_bundled_example_matches_examples_folder():
    """demo_data/ is a copy of examples/memory and examples/sessions; regenerate it if those change."""
    for name in ("memory", "sessions"):
        assert _files(demo.DATA / name) == _files(EXAMPLES / name), (
            f"src/agentdream/demo_data/{name} differs from examples/{name}: copy examples/{name} over it")


def test_demo_runs_on_a_copy_and_changes_nothing(tmp_path):
    before = hash_tree(demo.DATA, EXAMPLES)
    job, root = demo.run_demo(tmp_path / "d")
    assert job.status == "completed" and root == (tmp_path / "d").absolute()
    by_type = {}
    for op in job.operations:
        by_type.setdefault(op.type, []).append(op)
    assert set(by_type) == {"correct", "contradiction", "replace", "merge", "insight"}
    (fix,) = by_type["correct"]
    assert "south of the gym" in fix.after[0]
    assert all(ev.citation.startswith("sessions/") for ev in fix.evidence)  # short, relative citations
    assert hash_tree(demo.DATA, EXAMPLES) == before          # the package and the examples are untouched
    assert "north of the gym" in (root / "memory" / "MEMORY.md").read_text(encoding="utf-8")  # dry run


def test_demo_refuses_a_non_empty_directory(tmp_path, capsys):
    target = tmp_path / "busy"
    target.mkdir()
    (target / "keep.txt").write_text("mine", encoding="utf-8")
    assert main(["demo", "--dir", str(target)]) != 0
    assert "not an empty directory" in capsys.readouterr().err
    assert sorted(p.name for p in target.iterdir()) == ["keep.txt"]


def test_demo_output_and_hints_work(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("AGENTDREAM_HOME", raising=False)
    assert main(["demo", "--dir", str(tmp_path / "d")]) == 0
    out = capsys.readouterr().out
    assert "8 proposed changes: 1 merged, 1 replaced, 1 corrected" in out
    assert out.index("correct-2ec6281c") < out.index("merge-a91fbf3a")   # evidence-backed changes come first
    assert "sessions/session-01.jsonl:3" in out and "--jobs-dir" not in out
    job_id = next(line.split()[2] for line in out.splitlines() if line.strip().startswith("agentdream show"))
    # the printed hints work as written: cd into the copy, then plain commands
    monkeypatch.chdir(tmp_path / "d")
    assert main(["accept", job_id, "--only", "correct-2ec6281c"]) == 0
    assert "south of the gym" in (tmp_path / "d" / "memory" / "MEMORY.md").read_text(encoding="utf-8")
    assert main(["restore", job_id]) == 0
    assert "north of the gym" in (tmp_path / "d" / "memory" / "MEMORY.md").read_text(encoding="utf-8")


def test_demo_hints_name_the_jobs_dir_when_the_default_would_be_elsewhere(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AGENTDREAM_HOME", str(tmp_path / "home"))
    assert main(["demo", "--dir", str(tmp_path / "d")]) == 0
    out = capsys.readouterr().out
    assert f"--jobs-dir {tmp_path / 'd' / '.agentdream' / 'jobs'}" in out


def test_demo_full_report_and_default_temp_dir(capsys):
    assert main(["demo", "--full"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("# Dream report") and "## Corrected (1)" in out


@pytest.mark.parametrize("bad", ["nonsense-backend"])
def test_demo_unknown_backend_fails_cleanly(tmp_path, capsys, bad):
    assert main(["demo", "--dir", str(tmp_path / "d"), "--backend", bad]) != 0
    assert "unknown backend" in capsys.readouterr().err
