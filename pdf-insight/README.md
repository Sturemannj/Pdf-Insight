# pdf-insight

AI-basert dokumentanalyse (PDF → seksjoner → oppsummering + nøkkelord) med støtte for lokale og eksterne LLM-er.
Bygget for å være *enkel å kjøre* (CLI + Streamlit) og *lett å utvide* (pluggbar LLM-provider).

## Hovedfunksjoner
- Ekstraherer tekst fra PDF (per side) og grupperer i seksjoner.
- Kjører oppsummering og nøkkelord per seksjon via LLM (Ollama lokalt, eller OpenAI‑kompatibelt API).
- CLI for batchkjøring + Streamlit-app for visuell bruk.
- Fallback: innebygd, enkel frekvens-basert summariser hvis LLM ikke er tilgjengelig.

## Rask start

### 1) Installer avhengigheter
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2) Kjør CLI
```bash
python -m pdf_insight --pdf examples/sample.pdf --provider ollama --model mistral:7b-instruct --out out.json
```

### 3) Kjør Streamlit-app
```bash
streamlit run streamlit_app.py
```

## LLM-providers
- **Ollama** (default lokalt): `--provider ollama` (krever Ollama kjørende på `http://localhost:11434`)
- **OpenAI-kompatibel**: `--provider openai` + miljøvariabler:
  - `OPENAI_API_KEY`
  - (valgfritt) `OPENAI_BASE_URL` hvis du bruker en lokal OpenAI-kompatibel server (f.eks. vLLM)

## Eksempler
```bash
python -m pdf_insight --pdf examples/sample.pdf --provider ollama --model llama3:8b-instruct
```

Output skrives som JSON med seksjoner:
```json
{
  "file": "sample.pdf",
  "sections": [{"index":0, "start_page":1, "end_page":3, "summary":"...", "keywords":["..."]}]
}
```

## Struktur
```
pdf-insight/
├─ src/pdf_insight/
│  ├─ __init__.py
│  ├─ __main__.py
│  ├─ core.py
│  ├─ streamlit_app.py
│  ├─ llm_providers/
│  │  ├─ base.py
│  │  ├─ ollama.py
│  │  └─ openai_compat.py
│  └─ utils/
│     ├─ pdf_extract.py
│     └─ summarize_fallback.py
├─ requirements.txt
├─ README.md
├─ LICENSE
└─ examples/
   └─ sample.pdf (legg inn egen pdf)
```

## Lisens
MIT
