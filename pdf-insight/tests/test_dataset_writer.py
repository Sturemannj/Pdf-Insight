import json
from pathlib import Path

from pdf_insight.dataset_writer import write_observation
from pdf_insight.utils.validate_dataset import validate_dataset


def make_dummy_observation() -> dict:
    return {
        "file": "example.pdf",
        "num_pages": 2,
        "sections": [
            {
                "index": 0,
                "start_page": 1,
                "end_page": 1,
                "summary": "Kort oppsummering.",
                "keywords": ["test", "eksempel"],
            },
            {
                "index": 1,
                "start_page": 2,
                "end_page": 2,
                "summary": "Andre seksjon.",
                "keywords": ["mer", "data"],
            },
        ],
    }


def test_write_and_validate(tmp_path: Path):
    out_dir = tmp_path / "out"
    obs = make_dummy_observation()
    data_path = write_observation(out_dir, obs)

    assert data_path.exists()

    valid_count, errors = validate_dataset(data_path)
    assert valid_count == 1
    assert errors == []
