from pathlib import Path
import fitz  # PyMuPDF

PDF_DIR = Path("data/pdfs")
OUT_DIR = Path("data/text")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def extract_pdf_text(pdf_path: Path) -> str:
    doc = fitz.open(pdf_path)
    chunks = []
    for page in doc:
        chunks.append(page.get_text("text"))
    return "\n".join(chunks)

def main() -> None:
    pdfs = sorted(PDF_DIR.glob("*.pdf"))
    if not pdfs:
        raise SystemExit("No PDFs found in data/pdfs")

    for pdf in pdfs:
        txt = extract_pdf_text(pdf)
        (OUT_DIR / f"{pdf.stem}.txt").write_text(txt, encoding="utf-8")
        print(f"Extracted: {pdf.name}")

if __name__ == "__main__":
    main()
