"""Pydantic data models for pdf-insight observations.

Defines Section and Observation models used to validate and type-check
the analysis output produced by `core.analyze_pdf` and consumed by
`dataset_writer`.
"""

from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class Section(BaseModel):
    index: int = Field(..., ge=0)
    start_page: int = Field(..., ge=0)
    end_page: int = Field(..., ge=0)
    summary: Optional[str]
    keywords: Optional[List[str]]


class Observation(BaseModel):
    file: str
    num_pages: int = Field(..., ge=0)
    sections: List[Section]
    tags: Optional[List[str]] = None
