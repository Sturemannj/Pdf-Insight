from pathlib import Path
import json

from pdf_insight.cli import file_hash, is_processed, mark_processed, _load_index, _save_index


def test_file_hash_and_index(tmp_path: Path):
    f = tmp_path / "a.txt"
    f.write_text("hello world", encoding="utf-8")
    h = file_hash(f)
    assert len(h) == 64

    out_dir = tmp_path / "out"
    # ensure fresh index
    idx = _load_index(out_dir)
    assert idx == {}

    meta = {"file": str(f), "hash": h, "observation": {"file": str(f)}}
    mark_processed(out_dir, h, meta)
    idx2 = _load_index(out_dir)
    assert h in idx2
    assert idx2[h]["file"] == str(f)
