"""An input is known by its contents, not by where it lies (label/content_identity.py content): a copy of the same
prepared files in another folder has the same source proof, and a changed file does not."""
import json
import shutil

from label import content_identity
from label.evidence_access import equivalent_source_proof, same_source_proof, source_proof


def _episode(d):
    d.mkdir(parents=True)
    (d / "context.json").write_text(json.dumps({"state_kind": "none"}))
    (d / "sources.json").write_text(json.dumps({}))
    return d


def test_a_copy_in_another_folder_is_the_same_input(tmp_path):
    a = _episode(tmp_path / "one" / "episode_000000")
    b = tmp_path / "two" / "episode_000000"
    shutil.copytree(a, b)
    pa, pb = source_proof({"state_kind": "none"}, a), source_proof({"state_kind": "none"}, b)
    assert [x["location_sha256"] for x in pa] != [x["location_sha256"] for x in pb]
    assert equivalent_source_proof(pa, pb)
    assert same_source_proof(pa, {"state_kind": "none"}, b)
    (b / "context.json").write_text(json.dumps({"state_kind": "none", "x": 1}))
    assert not same_source_proof(pa, {"state_kind": "none"}, b)


def test_content_drops_location_and_times_only():
    entry = {"name": "prepared:context.json", "location_sha256": "a", "size": 3, "sha256": "s", "mtime_ns": 1}
    assert content_identity.content(entry) == {"name": "prepared:context.json", "size": 3, "sha256": "s"}
