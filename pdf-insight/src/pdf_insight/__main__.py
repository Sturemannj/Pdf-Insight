import argparse, json, sys, os
from .core import analyze_pdf

def main():
    p = argparse.ArgumentParser(description="pdf-insight – AI-basert PDF-analyse")
    p.add_argument("--pdf", required=True, help="Sti til PDF")
    p.add_argument("--provider", default="ollama", choices=["ollama","openai","none"], help="LLM-provider")
    p.add_argument("--model", default="mistral:7b-instruct", help="Modellnavn for valgt provider")
    p.add_argument("--max_tokens", type=int, default=512, help="Maks tokens i svar")
    p.add_argument("--out", default="out.json", help="Output JSON-fil")
    p.add_argument("--section_pages", type=int, default=3, help="Antall sider per seksjon (heuristikk)")
    args = p.parse_args()

    result = analyze_pdf(
        pdf_path=args.pdf,
        provider=args.provider,
        model=args.model,
        max_tokens=args.max_tokens,
        section_pages=args.section_pages
    )
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(f"✅ Skrevet: {args.out}")

if __name__ == "__main__":
    main()
