import streamlit as st
from .core import analyze_pdf

st.set_page_config(page_title="pdf-insight", layout="wide")

st.title("📄 pdf-insight – AI-basert PDF-analyse")
provider = st.selectbox("LLM-provider", ["ollama","openai","none"], index=0)
model = st.text_input("Modell", "mistral:7b-instruct" if provider=="ollama" else "gpt-4o-mini")
section_pages = st.slider("Sider per seksjon", 1, 10, 3)
max_tokens = st.slider("Maks tokens (per seksjon)", 128, 1024, 512, step=64)
uploaded = st.file_uploader("Last opp PDF", type=["pdf"])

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
    # vis per seksjon
    for sec in res["sections"]:
        with st.expander(f"Seksjon {sec['index']} (sider {sec['start_page']}–{sec['end_page']})"):
            st.write("**Oppsummering:**", sec["summary"] or "")
            st.write("**Nøkkelord:**", ", ".join(sec["keywords"] or []))
