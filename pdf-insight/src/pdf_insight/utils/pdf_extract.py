from pypdf import PdfReader

def extract_pages_text(pdf_path:str):
    reader = PdfReader(pdf_path)
    pages = []
    for idx, page in enumerate(reader.pages):
        try:
            txt = page.extract_text() or ""
        except Exception:
            txt = ""
        pages.append({"page_number": idx+1, "text": txt})
    return pages
