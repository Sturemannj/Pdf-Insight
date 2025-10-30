"""Validate JSONL dataset files against the project's `schema.json`.

Provides a single `validate_dataset` function that reads a JSONL file and
validates each line as an observation. Returns a tuple (valid_count, errors).
"""

from __future__ import annotations

from pathlib import Path
import json
from typing import List, Tuple

from jsonschema import Draft7Validator, exceptions as jsonschema_exceptions
from loguru import logger


SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schema.json"


def _load_schema() -> dict:
    with SCHEMA_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_dataset(jsonl_path: Path) -> Tuple[int, List[str]]:
    """Validate each JSON object (line) in a JSONL file against schema.json.

    Returns a tuple (num_valid, errors) where errors is a list of human readable
    validation errors (empty if all valid).
    """
    jsonl_path = Path(jsonl_path)
    schema = _load_schema()
    validator = Draft7Validator(schema)

    errors: List[str] = []
    valid_count = 0

    with jsonl_path.open("r", encoding="utf-8") as fh:
        for idx, line in enumerate(fh):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as e:
                msg = f"Line {idx+1}: invalid JSON: {e}"
                logger.error(msg)
                errors.append(msg)
                continue

            err = sorted(validator.iter_errors(obj), key=lambda e: e.path)
            if err:
                for e in err:
                    msg = f"Line {idx+1}: {e.message} (at {list(e.path)})"
                    logger.error(msg)
                    errors.append(msg)
            else:
                valid_count += 1

    return valid_count, errors
