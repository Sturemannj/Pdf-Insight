"""Utilities to write analysis results to JSONL datasets and manifests.

This module provides small, well-typed helpers to persist the output of
`analyze_pdf` into a JSONL dataset together with a manifest and a last-run
`out.json`. It aims to be robust for incremental updates.
"""

from __future__ import annotations

from pathlib import Path
import json
from typing import Any, Dict, Iterable, List, Union
from pathlib import Path as _PathType

from loguru import logger


def _ensure_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _normalize_tags(keywords: Iterable[str]) -> List[str]:
    """Create normalized tags from keywords.

    Simple deterministic normalization: lower-case and strip whitespace.
    """
    return [k.lower().strip() for k in keywords if isinstance(k, str) and k.strip()]


def write_observation(
    out_dir: Path,
    observation: Union[Dict[str, Any], Any],
    settings: Dict[str, Any] | None = None,
) -> Path:
    """Append an observation (analysis result) to data.jsonl and update manifest/out.json.

    Parameters
    ----------
    out_dir:
        Directory where dataset files will be written.
    observation:
        The dict returned by `analyze_pdf`.

    Returns
    -------
    Path to the appended JSONL file.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    data_path = out_dir / "data.jsonl"
    manifest_path = out_dir / "manifest.json"
    last_out = out_dir / "out.json"

    # Accept either a dict or a Pydantic Observation model
    try:
        from .models import Observation

        if isinstance(observation, dict):
            # Pydantic v2: model_validate
            obs = Observation.model_validate({**observation, "tags": []})
        elif isinstance(observation, Observation):
            obs = observation
        else:
            # fallback: coerce via dict()
            obs = Observation.model_validate(dict(observation))
    except Exception:
        # if pydantic not available or parsing failed, fallback to the raw dict
        obs = None

    if obs is not None:
        # derive tags from normalized keywords
        tags = set()
        for sec in obs.sections:
            kws = sec.keywords or []
            tags.update(_normalize_tags(kws))

        record = {
            "file": obs.file,
            "num_pages": obs.num_pages,
            # model_dump for v2
            "sections": [s.model_dump() for s in obs.sections],
            "tags": sorted(tags),
        }
    else:
        tags = set()
        for sec in observation.get("sections", []):
            kws = sec.get("keywords") or []
            tags.update(_normalize_tags(kws))

        record = {
            "file": observation.get("file"),
            "num_pages": observation.get("num_pages"),
            "sections": observation.get("sections"),
            "tags": sorted(tags),
        }

    # append to JSONL
    with data_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    logger.info("Appended observation for file {} to {}", record.get("file"), data_path)

    # update last out
    with last_out.open("w", encoding="utf-8") as fh:
        json.dump(record, fh, ensure_ascii=False, indent=2)

    # update manifest (simple counts) and record last used settings
    manifest = {"num_observations": 0, "tags": {}}
    if manifest_path.exists():
        try:
            with manifest_path.open("r", encoding="utf-8") as fh:
                manifest = json.load(fh)
        except Exception:
            logger.warning("Failed to read existing manifest, recreating")

    manifest.setdefault("num_observations", 0)
    manifest["num_observations"] = manifest["num_observations"] + 1
    manifest.setdefault("tags", {})
    for t in record["tags"]:
        manifest["tags"][t] = manifest["tags"].get(t, 0) + 1

    # persist last-used settings if provided (useful for UI autofill)
    if settings:
        try:
            manifest["last_settings"] = settings
        except Exception:
            logger.debug("Could not write last_settings to manifest")

    with manifest_path.open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    return data_path
