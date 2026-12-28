"""Run the per-episode deterministic checks on prepared episodes, before labelling.

    python -m checks EPISODES [EPISODES ...] [--jobs 8] [--force]

EPISODES are folders of prepared episode_* folders. Each check writes its result into the episode's context.json
under its own key, and `python -m board build` copies each result into the episode's dataset_checks on the board.
None of it goes into the prompt. This runs, in order:

  stream_pairing     do the mounted camera streams follow their own arm's or gripper's recorded motion
                     (python -m checks.stream_pairing)
  recorded_jumps     single-frame jumps in the recorded pose that the actor's own camera does not show
                     (python -m checks.stream_pairing --jumps)
  gripper_channels   recorded gripper openings that never change over the episode
                     (python -m checks.stream_pairing --grippers)
  capture_qc         the capture checks of public-dataset-adapter (clocks, exposure, frozen or duplicated
                     frames, motion the video does not show), with the per-rig calibration in capture_qc.py
                     (python -m checks.capture_qc)
  sensor_checks      the other signals (a glove's pressure, a fingertip's force, hand poses) and the depth streams:
                     no reading, dead or pinned values, a sensor slower than the camera, depth with no readings,
                     frozen depth, depth far in time from colour (python -m checks.sensors)

With --into RUN, the checks never write the prepared episodes: EPISODES (one folder) is copied to RUN/episodes and
checked there. RUN/run.json records the run (kind "checks", the source folder, the commit, the command) and ends with
status "complete" (or "failed"); a labelling run takes only a complete check run's episodes (label/run.py). Started
again on a RUN that did not complete, it finishes the run: episodes already copied and checked are kept.

Two checks do not run here:

  timebase           sped-up recordings (MolmoAct2). Its rule compares neighbouring episodes, so it scans the
                     whole dataset on its own (python -m checks.timebase scan, then apply); labelling reports it.
  label_consistency  annotations that contradict themselves. It reads stored labels, so it runs inside
                     `python -m board build` on every episode.
"""
import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

from checks import EXIT_PARTIAL

ap = argparse.ArgumentParser(prog="python -m checks", description=__doc__,
                             formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("roots", nargs="+", metavar="EPISODES", help="folders of prepared episode_* folders")
ap.add_argument("--jobs", type=int, default=8, help="episodes checked in parallel")
ap.add_argument("--force", action="store_true", help="recompute episodes that already have a result")
ap.add_argument("--into", type=Path, default=None,
                help="a check-run folder: copy EPISODES to RUN/episodes and check the copy (see above)")
a = ap.parse_args()
extra = ["--jobs", str(a.jobs)] + (["--force"] if a.force else [])
run_info = None
if a.into:
    from label.atomic import write_atomic
    from label.checkout import commit
    if len(a.roots) != 1:
        raise SystemExit("--into checks one EPISODES folder")
    source, run = Path(a.roots[0]).resolve(), a.into.resolve()
    if source == run or run in source.parents or source in run.parents:
        raise SystemExit("--into must be a folder of its own, neither inside EPISODES nor holding it")
    sha, dirty = commit()
    if (run / "run.json").is_file():
        run_info = json.loads((run / "run.json").read_text())
        if run_info.get("kind") != "checks" or run_info.get("source") != str(source):
            raise SystemExit(f"--into {run}: an existing run of another kind or source")
        if run_info.get("status") == "complete":
            raise SystemExit(f"--into {run}: that check run is complete; a new run needs a new folder")
        if run_info.get("code") != sha:
            raise SystemExit(f"--into {run}: it was started at commit {run_info.get('code')}, not {sha}")
        run_info.setdefault("resumes", []).append(dt.datetime.now().isoformat(timespec="seconds"))
    else:
        if run.exists() and any(run.iterdir()):
            raise SystemExit(f"--into {run}: the folder exists and is not a check run")
        run_info = {"kind": "checks", "run_id": run.name, "source": str(source), "code": sha, "code_dirty": dirty,
                    "started_at": dt.datetime.now().isoformat(timespec="seconds"), "command": sys.argv,
                    "status": "running"}
    (run / "episodes").mkdir(parents=True, exist_ok=True)
    write_atomic(run / "run.json", run_info, indent=1)
    copied = 0
    for ep in sorted(source.glob("episode_*")):
        dest = run / "episodes" / ep.name
        if ep.is_dir() and not dest.exists():
            part = dest.with_name(f".{ep.name}.copying")
            shutil.rmtree(part, ignore_errors=True)
            shutil.copytree(ep, part, symlinks=True)
            part.rename(dest)
            copied += 1
    run_info["episodes"] = sum(1 for d in (run / "episodes").glob("episode_*") if d.is_dir())
    print(f"check run {run}: {copied} episodes copied, {run_info['episodes']} in all", flush=True)
    a.roots = [str(run / "episodes")]
steps = [["checks.stream_pairing"], ["checks.stream_pairing", "--jumps"], ["checks.stream_pairing", "--grippers"],
         ["checks.capture_qc"], ["checks.sensors"]]
status = 0
for step in steps:
    print(f"== {' '.join(step)}", flush=True)
    rc = subprocess.run([sys.executable, "-m", *step, *extra, *a.roots]).returncode
    if rc == EXIT_PARTIAL:
        status = EXIT_PARTIAL
    elif rc:
        status = rc
        break
if run_info is not None:
    run_info.update({"status": "complete" if status in (0, EXIT_PARTIAL) else "failed", "exit": status,
                     "finished_at": dt.datetime.now().isoformat(timespec="seconds")})
    write_atomic(Path(a.into).resolve() / "run.json", run_info, indent=1)
raise SystemExit(status)
