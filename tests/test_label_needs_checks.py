"""Labels are made on checked episodes only (label/run.py checks_run): a slice outside a complete check run is
refused before any run folder is made."""
import json
import sys

import pytest

from label import run as lrun


def _check_run(root, status="complete", n=2):
    for i in range(n):
        (root / "episodes" / f"episode_{i:06d}").mkdir(parents=True)
    (root / "run.json").write_text(json.dumps({"kind": "checks", "run_id": root.name, "status": status}))
    return root


def test_an_unchecked_slice_is_refused(tmp_path, monkeypatch):
    monkeypatch.delenv("ARGUS_ALLOW_UNCHECKED")
    (tmp_path / "eps" / "episode_000000").mkdir(parents=True)
    with pytest.raises(SystemExit, match="not from a check run"):
        lrun.checks_run(tmp_path / "eps")
    with pytest.raises(SystemExit, match="not from a check run"):
        lrun.checks_run(tmp_path / "empty")
    run = _check_run(tmp_path / "checks" / "run1", status="running")
    with pytest.raises(SystemExit, match="not complete"):
        lrun.checks_run(run / "episodes")


def test_a_complete_check_run_and_a_slice_of_links_into_it(tmp_path, monkeypatch):
    monkeypatch.delenv("ARGUS_ALLOW_UNCHECKED")
    run = _check_run(tmp_path / "checks" / "run1")
    got = lrun.checks_run(run / "episodes")
    assert got["run_id"] == "run1" and len(got["run_json_sha256"]) == 64
    part = tmp_path / "labels" / "slices" / "two"          # a slice of links, outside the check run
    part.mkdir(parents=True)
    (part / "episode_000001").symlink_to(run / "episodes" / "episode_000001")
    assert lrun.checks_run(part)["run_id"] == "run1"
    other = _check_run(tmp_path / "checks" / "run2", n=1)
    (part / "episode_000000").symlink_to(other / "episodes" / "episode_000000")
    with pytest.raises(SystemExit, match="2 check runs"):
        lrun.checks_run(part)
    (part / "episode_000000").unlink()
    (tmp_path / "elsewhere" / "episode_000009").mkdir(parents=True)
    (part / "episode_000009").symlink_to(tmp_path / "elsewhere" / "episode_000009")
    with pytest.raises(SystemExit, match="not from a check run"):
        lrun.checks_run(part)


def test_the_run_command_refuses_before_making_a_run_folder(tmp_path, monkeypatch):
    monkeypatch.delenv("ARGUS_ALLOW_UNCHECKED")
    (tmp_path / "eps" / "episode_000000").mkdir(parents=True)
    monkeypatch.setattr(sys, "argv", ["label.run", "--dataset", "d", "--episodes", str(tmp_path / "eps"), "--kind", "dry",
                                      "--runs", str(tmp_path / "runs")])
    monkeypatch.setattr(lrun.subprocess, "run", lambda *a, **k: pytest.fail("the harness was started"))
    with pytest.raises(SystemExit, match="not from a check run"):
        lrun.main()
    assert not (tmp_path / "runs").exists()
