from pathlib import Path

from pdf_insight.cli import process_dir


def test_process_dir_monkeypatch(tmp_path: Path, monkeypatch):
    # Create fake PDF files (empty files with .pdf extension)
    d = tmp_path / "pdfs"
    d.mkdir()
    f1 = d / "a.pdf"
    f2 = d / "b.pdf"
    f1.write_bytes(b"%PDF-1.4\n%fakepdf")
    f2.write_bytes(b"%PDF-1.4\n%fakepdf")

    # Monkeypatch analyze_pdf to avoid real parsing
    def fake_analyze(path, provider="none", model="", section_pages=3, max_tokens=512, **kwargs):
        return {"file": str(path), "num_pages": 1, "sections": []}

    monkeypatch.setattr("pdf_insight.cli.analyze_pdf", fake_analyze)

    out = tmp_path / "out"
    summary = process_dir(d, out, recursive=False, provider="none")
    # files have identical content in this test, so second will be skipped by hash
    assert summary["processed"] == 1
    assert summary["skipped"] == 1
    assert summary["errors"] == 0
    # processed.json should exist
    assert (out / "processed.json").exists()
