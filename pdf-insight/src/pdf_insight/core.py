"""Core processing functions for pdf-insight.

This module orchestrates PDF page extraction, sectioning and summarization.
We intentionally keep the original high-level behaviour while adding types,
docstrings and structured logging.
"""

from __future__ import annotations

from pathlib import Path
import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

from loguru import logger
from .models import Observation
from pydantic import ValidationError

from .utils.pdf_extract import extract_pages_text
from .utils.summarize_fallback import fallback_summarize, extract_keywords
from .llm_providers.ollama import OllamaProvider
from .llm_providers.openai_compat import OpenAICompatProvider


PROMPT_TEMPLATE = (
    """Du er en norsk fagassistent. Oppsummer teksten kort og presist.
Gi:
1) 3–5 setninger med kjernepoeng
2) 5–10 nøkkelord (komma-separert)
Tekst:
{chunk}
Svar i JSON med feltene "summary" og "keywords" (liste).
"""
)


# Small lists of stopwords (Norwegian + English) to filter noisy keywords like
# pronouns and common function words that aren't useful as tags. Kept internal
# to avoid adding a heavy NLP dependency.
_STOPWORDS = {
    # Norwegian common words
    "og",
    "i",
    "jeg",
    "det",
    "på",
    "er",
    "som",
    "en",
    "til",
    "for",
    "med",
    "at",
    "av",
    "den",
    "har",
    "ikke",
    "om",
    "et",
    "var",
    "fra",
    "ved",
    "alle",
    "hvor",
    "hver",
    # English common words
    "the",
    "and",
    "is",
    "in",
    "to",
    "of",
    "a",
    "for",
    "on",
    "with",
    "that",
    "this",
    "it",
    "as",
    "are",
}


def _clean_keywords(raw: Optional[Sequence[str]], max_k: int = 8) -> List[str]:
    """Normalize and filter a list of keywords.

    - lower-case and strip
    - remove stopwords and one-letter tokens
    - remove numeric-only tokens
    - deduplicate while preserving order
    - limit to max_k results
    """
    if not raw:
        return []

    seen = set()
    out: List[str] = []
    for k in raw:
        if not isinstance(k, str):
            continue
        kk = k.strip().lower()
        # strip punctuation edges
        kk = re.sub(r"^[\W_]+|[\W_]+$", "", kk)
        if not kk:
            continue
        if len(kk) <= 1:
            continue
        if kk.isnumeric():
            continue
        if kk in _STOPWORDS:
            continue
        if kk in seen:
            continue
        seen.add(kk)
        out.append(kk)
        if len(out) >= max_k:
            break
    return out


def choose_provider(name: Optional[str]) -> Optional[object]:
    """Return an LLM provider instance by name.

    Parameters
    ----------
    name:
        One of "ollama", "openai" or None. Case-sensitive to keep backwards compatibility.

    Returns
    -------
    LLM provider instance or None when no provider requested/available.
    """
    if name == "ollama":
        return OllamaProvider()
    if name == "openai":
        return OpenAICompatProvider()
    return None


def _parse_llm_response(resp: str) -> Optional[Dict[str, Any]]:
    """Try to parse a JSON object from an LLM response string.

    Attempts a direct json.loads, then falls back to a best-effort regex extraction
    of the first JSON object found.
    """
    try:
        return json.loads(resp)
    except Exception:
        m = re.search(r"\{.*\}", resp, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                logger.debug("LLM response contained a JSON-like block but parsing failed")
    return None


def analyze_pdf(
    pdf_path: Union[str, Path],
    provider: str = "ollama",
    model: str = "mistral:7b-instruct",
    max_tokens: int = 512,
    section_pages: int = 3,
) -> Dict[str, Any]:
    """Analyze a PDF and produce structured summaries per section.

    Behaviour is preserved from the original implementation: the PDF is split
    into consecutive groups of `section_pages` pages, each group is summarized
    either by an LLM provider (if configured) or by a fallback heuristic.

    Parameters
    ----------
    pdf_path:
        Path or string to the PDF file.
    provider:
        Name of the LLM provider to use ("ollama","openai","none").
    model:
        Model identifier passed to the provider.
    max_tokens:
        Maximum tokens to request from the provider.
    section_pages:
        Number of PDF pages per section.

    Returns
    -------
    A dictionary with keys: file, num_pages, sections.
    """
    pdf_path = Path(pdf_path)
    logger.debug("Starting analysis for PDF: {}", pdf_path)

    pages = extract_pages_text(str(pdf_path))
    sections: List[Dict[str, Any]] = []

    prov = choose_provider(provider)
    if prov is None:
        logger.info("No LLM provider configured - running fallback summarization only")
    else:
        logger.info("Using LLM provider: {} (model={})", provider, model)

    # naive sectioning: group each N pages
    for i in range(0, len(pages), section_pages):
        section_pages_text = pages[i : i + section_pages]
        text = "\n\n".join([p["text"] for p in section_pages_text if p.get("text", "").strip()])
        if not text.strip():
            logger.debug("Skipping empty section at index {}", i)
            continue

        chunk = text[:6000]  # hard cutoff for prompt size - preserve original behaviour

        summary: Optional[str] = None
        keywords: Optional[List[str]] = None

        if prov is not None:
            prompt = PROMPT_TEMPLATE.format(chunk=chunk)
            try:
                resp = prov.generate(prompt=prompt, model=model, max_tokens=max_tokens)
                data = _parse_llm_response(resp)
                if data and isinstance(data, dict):
                    summary = data.get("summary")
                    keywords = data.get("keywords")
                    # clean LLM-provided keywords to remove pronouns/stopwords
                    try:
                        keywords = _clean_keywords(keywords, max_k=8)
                    except Exception:
                        # defensive: if cleaning fails, keep raw keywords
                        pass
            except Exception as exc:  # keep broad catch but log it for debugging
                logger.warning("LLM provider failed for section %s: %s", i, exc)

        if summary is None:
            summary = fallback_summarize(chunk, max_sentences=4)
            logger.debug("Used fallback summarizer for section %s", i)
        if keywords is None:
            keywords = extract_keywords(chunk, top_k=8)
        # ensure keywords from fallback are also cleaned
        try:
            keywords = _clean_keywords(keywords, max_k=8)
        except Exception:
            pass

        sections.append(
            {
                "index": len(sections),
                "start_page": section_pages_text[0]["page_number"],
                "end_page": section_pages_text[-1]["page_number"],
                "summary": summary,
                "keywords": keywords,
            }
        )

    result = {"file": str(pdf_path), "num_pages": len(pages), "sections": sections}

    # Validate via Pydantic model for stronger guarantees; if validation fails
    # we log the problem and still return the raw dict to preserve behaviour.
    try:
        # Pydantic v2: use model_validate for runtime validation
        obs = Observation.model_validate({**result, "tags": []})
        logger.debug("Observation validated by Pydantic: {} sections", len(obs.sections))
        # model_dump returns a serializable dict in v2
        out = obs.model_dump()
    except ValidationError as err:
        logger.warning("Observation failed pydantic validation: {}", err)
        out = result

    logger.info("Completed analysis for PDF {}: {} sections", pdf_path, len(sections))
    return out

