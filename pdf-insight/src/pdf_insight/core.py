import math, json
from .utils.pdf_extract import extract_pages_text
from .utils.summarize_fallback import fallback_summarize, extract_keywords
from .llm_providers.ollama import OllamaProvider
from .llm_providers.openai_compat import OpenAICompatProvider

PROMPT_TEMPLATE = """Du er en norsk fagassistent. Oppsummer teksten kort og presist.
Gi:
1) 3–5 setninger med kjernepoeng
2) 5–10 nøkkelord (komma-separert)
Tekst:
{chunk}
Svar i JSON med feltene "summary" og "keywords" (liste).
"""

def choose_provider(name:str):
    if name == "ollama":
        return OllamaProvider()
    if name == "openai":
        return OpenAICompatProvider()
    return None  # no LLM

def analyze_pdf(pdf_path:str, provider:str="ollama", model:str="mistral:7b-instruct", max_tokens:int=512, section_pages:int=3):
    pages = extract_pages_text(pdf_path)
    sections = []
    # naive seksjonering: grupper hver N sider
    for i in range(0, len(pages), section_pages):
        section_pages_text = pages[i:i+section_pages]
        text = "\n\n".join([p["text"] for p in section_pages_text if p["text"].strip()])
        if not text.strip():
            continue
        chunk = text[:6000]  # hard cutoff for prompt size
        prov = choose_provider(provider)
        summary, keywords = None, None
        if prov is not None:
            prompt = PROMPT_TEMPLATE.format(chunk=chunk)
            try:
                resp = prov.generate(prompt=prompt, model=model, max_tokens=max_tokens)
                # prøv å parse JSON
                data = None
                try:
                    data = json.loads(resp)
                except Exception:
                    # best effort – forsøk å finne JSON-blokk
                    import re
                    m = re.search(r"\{.*\}", resp, re.S)
                    if m:
                        data = json.loads(m.group(0))
                if data and isinstance(data, dict):
                    summary = data.get("summary")
                    keywords = data.get("keywords")
            except Exception as e:
                # fall back
                summary, keywords = None, None

        if summary is None:
            summary = fallback_summarize(chunk, max_sentences=4)
        if keywords is None:
            keywords = extract_keywords(chunk, top_k=8)

        sections.append({
            "index": len(sections),
            "start_page": section_pages_text[0]["page_number"],
            "end_page": section_pages_text[-1]["page_number"],
            "summary": summary,
            "keywords": keywords
        })
    return {
        "file": pdf_path,
        "num_pages": len(pages),
        "sections": sections
    }
