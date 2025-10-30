"""Simple CLI utilities for incremental PDF processing.

Features:
- Compute SHA256 for a file
- Track processed files in a JSON index (processed.json)
- process_file(...) performs a no-op if file is already processed
"""

from __future__ import annotations

from pathlib import Path
import hashlib
import json
from typing import Dict, Any

from loguru import logger

from .core import analyze_pdf
from .dataset_writer import write_observation
from tqdm.auto import tqdm
import argparse


PROC_INDEX = "processed.json"


def file_hash(path: Path) -> str:
    """Return SHA256 hex digest for file contents.
    Read in chunks to support large files.
    """
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_index(out_dir: Path) -> Dict[str, Any]:
    idx_path = out_dir / PROC_INDEX
    if not idx_path.exists():
        return {}
    try:
        return json.loads(idx_path.read_text(encoding="utf-8"))
    except Exception:
        logger.warning("Failed to read processed index, recreating")
        return {}


def _save_index(out_dir: Path, index: Dict[str, Any]) -> None:
    idx_path = out_dir / PROC_INDEX
    out_dir.mkdir(parents=True, exist_ok=True)
    idx_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")


def is_processed(out_dir: Path, hsh: str) -> bool:
    idx = _load_index(out_dir)
    return hsh in idx


def mark_processed(out_dir: Path, hsh: str, meta: Dict[str, Any]) -> None:
    idx = _load_index(out_dir)
    idx[hsh] = meta
    _save_index(out_dir, idx)


def process_file(
    pdf_path: Path,
    out_dir: Path,
    provider: str = "none",
    model: str = "",
    section_pages: int = 3,
    max_tokens: int = 512,
) -> Dict[str, Any]:
    """Process a single PDF file if it hasn't been processed yet.

    Returns the observation dict (either loaded from prior run or newly created).
    """
    pdf_path = Path(pdf_path)
    out_dir = Path(out_dir)
    h = file_hash(pdf_path)
    if is_processed(out_dir, h):
        logger.info("File %s already processed (hash=%s)", pdf_path, h)
        idx = _load_index(out_dir)
        return idx[h]["observation"]

    # run analysis
    obs = analyze_pdf(
        str(pdf_path), provider=provider, model=model, section_pages=section_pages, max_tokens=max_tokens
    )
    # write to dataset (record last-used settings for UI autofill)
    settings = {
        "provider": provider,
        "model": model,
        "section_pages": section_pages,
        "max_tokens": max_tokens,
    }
    write_observation(out_dir, obs, settings=settings)
    # mark processed
    meta = {"file": str(pdf_path), "hash": h}
    meta["observation"] = obs
    mark_processed(out_dir, h, meta)
    logger.info("Processed and recorded %s", pdf_path)
    return obs


def process_dir(
    pdf_dir: Path,
    out_dir: Path,
    recursive: bool = False,
    provider: str = "none",
    model: str = "",
    section_pages: int = 3,
    max_tokens: int = 512,
) -> Dict[str, int]:
    """Process all PDFs in a directory (optionally recursively).

    Uses `process_file` for each PDF. Returns a summary dict with counts.
    """
    pdf_dir = Path(pdf_dir)
    out_dir = Path(out_dir)
    pattern = "**/*.pdf" if recursive else "*.pdf"
    files = list(pdf_dir.glob(pattern))
    summary = {"processed": 0, "skipped": 0, "errors": 0}

    for p in tqdm(files, desc="Processing PDFs"):
        try:
            h = file_hash(p)
            if is_processed(out_dir, h):
                summary["skipped"] += 1
                logger.debug("Skipping already processed: {}", p)
                continue

            process_file(
                p,
                out_dir,
                provider=provider,
                model=model,
                section_pages=section_pages,
                max_tokens=max_tokens,
            )
            summary["processed"] += 1
        except Exception as exc:
            logger.exception("Failed processing %s: %s", p, exc)
            summary["errors"] += 1

    logger.info("process_dir summary: %s", summary)
    return summary


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="pdf-insight incremental CLI")
    p.add_argument("path", help="PDF file or directory to process")
    p.add_argument("--out", default="dataset_out", help="Output dataset directory")
    p.add_argument("--recursive", action="store_true", help="Recurse into subdirectories")
    p.add_argument("--provider", default="none", choices=["none", "ollama", "openai"], help="LLM provider")
    p.add_argument("--model", default="", help="Model identifier for provider")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    p = Path(args.path)
    out = Path(args.out)

    if p.is_file() and p.suffix.lower() == ".pdf":
        process_file(p, out, provider=args.provider, model=args.model)
    elif p.is_dir():
        process_dir(p, out, recursive=args.recursive, provider=args.provider, model=args.model)
    else:
        logger.error("Path must be a PDF file or directory: %s", p)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
