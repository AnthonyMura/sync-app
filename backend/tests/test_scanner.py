from threading import Event

import pytest
from blake3 import blake3

from sync_app.hashing import FileChangedError, hash_file
from sync_app.models import EntryKind
from sync_app.scanner import scan_directory


def test_scan_binary_empty_and_nested_files(tmp_path):
    (tmp_path / "empty").mkdir()
    (tmp_path / "nested").mkdir()
    (tmp_path / "nested" / "binary.bin").write_bytes(b"\x00\xff\x01")
    (tmp_path / "zero.txt").touch()
    (tmp_path / "excluded").mkdir()
    (tmp_path / "excluded" / "ignored.txt").write_text("ignored")
    progress = []

    result = scan_directory(tmp_path, workers=2, excluded_paths=frozenset({"excluded"}),
                            progress=progress.append)
    assert result.complete
    assert result.issues == ()
    items = {entry.path: entry for entry in result.entries}
    assert list(items) == ["empty", "nested", "nested/binary.bin", "zero.txt"]
    assert items["empty"].kind == EntryKind.DIRECTORY
    assert items["nested/binary.bin"].size == 3
    assert items["nested/binary.bin"].content_hash == blake3(b"\x00\xff\x01").hexdigest()
    assert items["zero.txt"].content_hash == blake3(b"").hexdigest()
    assert progress == [1, 2, 3, 4]


def test_scan_excludes_exchange_and_transfer_temporary_files(tmp_path):
    (tmp_path / "keep.txt").write_text("keep")
    (tmp_path / ".sync-snapshot-abc.tmp").write_text("temporary")
    (tmp_path / ".sync-app-transfer-xyz.tmp").write_text("temporary")
    result = scan_directory(tmp_path)
    assert result.complete
    assert result.issues == ()
    assert [entry.path for entry in result.entries] == ["keep.txt"]


def test_missing_root_and_cancellation_are_incomplete(tmp_path):
    missing = scan_directory(tmp_path / "missing")
    assert not missing.complete
    assert missing.issues
    cancel = Event()
    cancel.set()
    result = scan_directory(tmp_path, cancel=cancel)
    assert not result.complete
    assert result.issues[0].message == "Scan cancelled"


def test_hash_rejects_file_modified_after_observation(tmp_path):
    path = tmp_path / "file.bin"
    path.write_bytes(b"old")
    observed = path.stat()
    path.write_bytes(b"changed")
    with pytest.raises(FileChangedError):
        hash_file(path, observed)


def test_scans_capture_content_changes_without_modifying_files(tmp_path):
    file = tmp_path / "document.bin"
    file.write_bytes(b"first")
    first = scan_directory(tmp_path)
    repeat = scan_directory(tmp_path)
    assert first.complete and repeat.complete
    assert first.entries == repeat.entries
    assert file.read_bytes() == b"first"

    file.write_bytes(b"other")
    changed = scan_directory(tmp_path)
    assert changed.complete
    assert first.entries[0].size == changed.entries[0].size
    assert first.entries[0].content_hash != changed.entries[0].content_hash
    assert file.read_bytes() == b"other"
