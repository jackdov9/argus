"""A check run of its own (python -m checks --into RUN): the prepared episodes are copied and checked there, the
originals are never written, and RUN/run.json says whether the run is complete."""
import hashlib
import json
import subprocess
import sys

from tests.test_checks import REPO, levels_for, two_grippers, write_episode


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _checks(*args):
    return subprocess.run([sys.executable, "-m", "checks", "--jobs", "1", *map(str, args)], cwd=REPO,
                          capture_output=True, text=True, timeout=300)


def test_a_check_run_writes_a_copy_and_leaves_the_prepared_episodes(tmp_path):
    s, vL, vR = two_grippers()
    src = write_episode(tmp_path / "prepared" / "episode_000000", s, {"left": levels_for(vL), "right": levels_for(vR)})
    before = {p.name: _sha(p) for p in src.iterdir()}
    run = tmp_path / "checks" / "run1"
    r = _checks(tmp_path / "prepared", "--into", run)
    assert r.returncode == 0, r.stderr
    assert {p.name: _sha(p) for p in src.iterdir()} == before
    ctx = json.loads((run / "episodes" / "episode_000000" / "context.json").read_text())
    assert {"stream_pairing", "recorded_jumps", "gripper_channels", "capture_qc"} <= set(ctx)
    info = json.loads((run / "run.json").read_text())
    assert info["kind"] == "checks" and info["status"] == "complete" and info["episodes"] == 1
    assert info["source"] == str((tmp_path / "prepared").resolve())
    again = _checks(tmp_path / "prepared", "--into", run)
    assert again.returncode != 0 and "complete" in again.stderr


def test_an_unfinished_check_run_is_finished_in_its_own_folder(tmp_path):
    s, vL, vR = two_grippers()
    write_episode(tmp_path / "prepared" / "episode_000000", s, {"left": levels_for(vL), "right": levels_for(vR)})
    run = tmp_path / "run"
    assert _checks(tmp_path / "prepared", "--into", run).returncode == 0
    info = json.loads((run / "run.json").read_text())
    info["status"] = "running"
    (run / "run.json").write_text(json.dumps(info))
    write_episode(tmp_path / "prepared" / "episode_000001", s, {"left": levels_for(vL), "right": levels_for(vR)})
    r = _checks(tmp_path / "prepared", "--into", run)
    assert r.returncode == 0, r.stderr
    info = json.loads((run / "run.json").read_text())
    assert info["status"] == "complete" and info["episodes"] == 2 and len(info["resumes"]) == 1
    assert "capture_qc" in json.loads((run / "episodes" / "episode_000001" / "context.json").read_text())


def test_a_check_run_folder_must_be_its_own(tmp_path):
    (tmp_path / "prepared").mkdir()
    r = _checks(tmp_path / "prepared", "--into", tmp_path / "prepared" / "run")
    assert r.returncode != 0 and "folder of its own" in r.stderr
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "x").write_text("x")
    r = _checks(tmp_path / "prepared", "--into", tmp_path / "other")
    assert r.returncode != 0 and "not a check run" in r.stderr
