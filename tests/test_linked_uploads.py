"""Files an upload links to (prepare/formats.py inside): a symbolic link inside the upload may point elsewhere,
a path that climbs out of it may not."""
import os
from pathlib import Path

import pytest

from prepare import formats as f


def test_a_link_inside_the_upload_to_a_file_elsewhere_is_inside(tmp_path):
    upload, shared = tmp_path / "upload", tmp_path / "shared"
    (upload / "videos").mkdir(parents=True)
    shared.mkdir()
    (shared / "a.mp4").write_bytes(b"x")
    os.symlink(shared / "a.mp4", upload / "videos" / "a.mp4")
    assert f.inside(upload, upload / "videos" / "a.mp4") == (shared / "a.mp4").resolve()
    os.symlink(shared, upload / "linked_dir")
    assert f.inside(upload, upload / "linked_dir" / "a.mp4") == (shared / "a.mp4").resolve()


def test_paths_that_leave_the_upload_are_still_refused(tmp_path):
    upload = tmp_path / "upload"
    upload.mkdir()
    (tmp_path / "x.mp4").write_bytes(b"x")
    for p in (upload / ".." / "x.mp4", tmp_path / "x.mp4", Path("/etc/passwd")):
        with pytest.raises(ValueError):
            f.inside(upload, p)
