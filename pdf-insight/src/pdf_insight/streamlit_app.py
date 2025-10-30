import sys, os, importlib.util
# Legg til pakkenivå `pdf-insight/src` i sys.path slik at imports fungerer
# når filen kjøres direkte (f.eks. `streamlit run ...`).
root = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
if root not in sys.path:
    sys.path.insert(0, root)

import streamlit as st
from pathlib import Path

try:
    from pdf_insight.cli import process_file, file_hash, is_processed
except Exception:
    # fallback if package import fails (shouldn't in normal usage)
    from importlib import import_module

    cli = import_module("pdf_insight.cli")
    process_file = cli.process_file
    file_hash = cli.file_hash
    is_processed = cli.is_processed

# Forsøk normal import først, men fallback til å laste modul direkte fra fil
try:
    from pdf_insight.core import analyze_pdf
except Exception:
    core_path = os.path.join(root, "pdf_insight", "core.py")
    spec = importlib.util.spec_from_file_location("pdf_insight.core", core_path)
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    analyze_pdf = core.analyze_pdf

st.set_page_config(page_title="pdf-insight", layout="wide")

st.title("📄 pdf-insight – AI-basert PDF-analyse")

# Attempt to load last-used settings from the default output manifest so we can
# autofill UI controls. This is a lightweight UX improvement: if the user has
# previously processed PDFs into `dataset_out/manifest.json` we reuse those
# values as defaults.
from pathlib import Path as _Path
import json as _json

_default_out = _Path("dataset_out")
_manifest_path = _default_out / "manifest.json"
_last_settings = {}
if _manifest_path.exists():
    try:
        _last_settings = _json.loads(_manifest_path.read_text(encoding="utf-8")).get("last_settings", {}) or {}
    except Exception:
        _last_settings = {}

_providers = ["ollama", "openai", "none"]
_default_provider = _last_settings.get("provider", "ollama")
_default_provider_index = _providers.index(_default_provider) if _default_provider in _providers else 0
provider = st.selectbox("LLM-provider", _providers, index=_default_provider_index)

# model default: prefer last used model, otherwise sensible provider-specific default
_model_default = _last_settings.get("model")
if not _model_default:
    _model_default = "mistral:7b-instruct" if provider == "ollama" else "gpt-4o-mini"
model = st.text_input("Modell", _model_default)

# numeric defaults for section pages / tokens
section_pages = st.slider("Sider per seksjon", 1, 10, int(_last_settings.get("section_pages", 3)))
max_tokens = st.slider("Maks tokens (per seksjon)", 128, 1024, int(_last_settings.get("max_tokens", 512)), step=64)
uploaded = st.file_uploader("Last opp PDF", type=["pdf"])

# Vis output-mappen øverst i UI slik brukeren ser hvor datasettene lagres.
st.markdown("---")
st.subheader("Output-katalog og innhold")
output_dir = st.text_input("Output katalog (for visning/oppretting)", str(_default_out))
try:
    outp = _Path(output_dir)
    if not outp.exists():
        st.info(f"Output-mappen '{outp}' finnes ikke — den opprettes ved behov.")
        outp.mkdir(parents=True, exist_ok=True)

    # List files in the output folder
    files = sorted(list(outp.glob("*")))
    if files:
        import os
        from datetime import datetime

        rows = []
        for f in files:
            try:
                stat = f.stat()
                rows.append({
                    "name": f.name,
                    "is_dir": f.is_dir(),
                    "size_bytes": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })
            except Exception:
                rows.append({"name": f.name, "is_dir": f.is_dir(), "size_bytes": None, "modified": "?"})

        st.write(f"Innhold i `{outp}` — {len(rows)} elementer")
        st.table(rows)
    else:
        st.info(f"Fant ingen filer i output-mappen {outp}")

    # show manifest if present
    manifest_path_ui = outp / "manifest.json"
    if manifest_path_ui.exists():
        try:
            m = _json.loads(manifest_path_ui.read_text(encoding="utf-8"))
            st.subheader("Manifest")
            st.json(m)
        except Exception:
            st.warning("Kunne ikke lese manifest.json i output-mappen")
except Exception as exc:
    st.warning(f"Kunne ikke vise output-mappen: {exc}")

st.markdown("---")
st.header("Batch / inkrementell prosessering")
pdf_dir = st.text_input("Mappe med PDF-filer (i container)", ".")
out_dir = st.text_input("Output katalog for dataset", "dataset_out")
recursive = st.checkbox("Rekursiv skanning (inkluder undermapper)", value=False)

# Batch defaults: prefer last used provider/model when available
_batch_providers = ["none", "ollama", "openai"]
_batch_default_provider = _last_settings.get("provider", "none")
_batch_index = _batch_providers.index(_batch_default_provider) if _batch_default_provider in _batch_providers else 0
process_provider = st.selectbox("LLM-provider for batch", _batch_providers, index=_batch_index)
process_model = st.text_input("Modell for batch (valgfritt)", _last_settings.get("model", ""))
process_section_pages = st.slider("Sider per seksjon (batch)", 1, 10, int(_last_settings.get("section_pages", 3)))
process_max_tokens = st.slider("Maks tokens (batch)", 128, 1024, int(_last_settings.get("max_tokens", 512)), step=64)

if st.button("Prosesser mappe"):
    p = Path(pdf_dir)
    outp = Path(out_dir)
    if not p.exists() or not p.is_dir():
        st.error("Mappe finnes ikke eller er ikke en katalog: %s" % p)
    else:
        pattern = "**/*.pdf" if recursive else "*.pdf"
        files = list(p.glob(pattern))
        total = len(files)
        if total == 0:
            st.info("Fant ingen PDF-filer i mappen")
        else:
            progress = st.progress(0)
            status_box = st.empty()
            processed = 0
            skipped = 0
            errors = 0
            for i, fpath in enumerate(files):
                try:
                    h = file_hash(fpath)
                    if is_processed(outp, h):
                        skipped += 1
                        status_box.text(f"Hoppet over allerede prosessert: {fpath}")
                    else:
                        status_box.text(f"Prosesserer: {fpath}")
                        process_file(
                            fpath,
                            outp,
                            provider=process_provider,
                            model=process_model,
                            section_pages=process_section_pages,
                            max_tokens=process_max_tokens,
                        )
                        processed += 1
                except Exception as e:
                    errors += 1
                    status_box.text(f"Feil ved {fpath}: {e}")
                progress.progress((i + 1) / total)

            st.success(f"Ferdig — prosessert={processed}, hoppet over={skipped}, errors={errors}")
            # vis manifest hvis tilgjengelig
            manifest_path = outp / "manifest.json"
            if manifest_path.exists():
                try:
                    import json

                    m = json.loads(manifest_path.read_text(encoding="utf-8"))
                    st.subheader("Manifest")
                    st.json(m)
                except Exception:
                    st.warning("Kunne ikke lese manifest.json")

if uploaded is not None and st.button("Analyser"):
    # lagre midlertidig
    import tempfile, os, json
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    tmp.write(uploaded.read())
    tmp.close()
    res = analyze_pdf(tmp.name, provider=provider, model=model, max_tokens=max_tokens, section_pages=section_pages)
    os.unlink(tmp.name)

    st.subheader("Resultat")
    st.json(res)
    # Skriv resultatet til output-katalog (autolagring). Bruk standard `dataset_out`
    # eller en app-spesifisert katalog. Dette gjør at analysen blir en del av
    # datasetet og oppdaterer manifest.json med `last_settings`.
    out_dir_single = st.text_input("Output katalog for denne analysen", "dataset_out")
    if out_dir_single:
        try:
            from pathlib import Path as _Path
            from pdf_insight.dataset_writer import write_observation

            _outp = _Path(out_dir_single)
            settings = {
                "provider": provider,
                "model": model,
                "section_pages": section_pages,
                "max_tokens": max_tokens,
            }
            write_observation(_outp, res, settings=settings)
            st.success(f"Resultatet er lagret i {_outp}")
            # Vis manifest om mulig
            manifest_path = _outp / "manifest.json"
            if manifest_path.exists():
                try:
                    m = json.loads(manifest_path.read_text(encoding="utf-8"))
                    st.subheader("Manifest")
                    st.json(m)
                except Exception:
                    st.warning("Kunne ikke lese manifest.json etter lagring")
        except Exception as exc:
            st.error(f"Kunne ikke lagre resultatet: {exc}")
    # vis per seksjon
    for sec in res["sections"]:
        with st.expander(f"Seksjon {sec['index']} (sider {sec['start_page']}–{sec['end_page']})"):
            st.write("**Oppsummering:**", sec["summary"] or "")
            st.write("**Nøkkelord:**", ", ".join(sec["keywords"] or []))
