"""ocrmypdf + Tesseract invocation.

Two passes over the source, deliberately:

1. `ocrmypdf`, once, does cleanup (deskew/clean/rotate) *and* produces the
   OCR text sidecar. Tesseract is not invoked separately for text --
   ocrmypdf already wraps it correctly with the cleanup applied first.
2. `tesseract`, directly, against the cleaned-up pages, to get an hOCR
   sidecar with per-word bounding boxes and confidence scores. This is
   not something ocrmypdf's text sidecar carries, and it cannot be
   reconstructed later without re-running the whole pipeline against
   the original scan -- so this pass is never skipped.
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from lxml import etree


class OcrError(RuntimeError):
    pass


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise OcrError(
            f"la commande a échoué : {' '.join(cmd)}\n"
            f"--- stderr ---\n{result.stderr}"
        )
    return result


def preprocess_and_ocr(source_pdf: Path, ocr_dir: Path, lang: str = "fra") -> Path:
    """Step 1.1. Cleans up the scan and OCRs it in one ocrmypdf pass."""
    ocr_dir.mkdir(parents=True, exist_ok=True)
    preprocessed = ocr_dir / "preprocessed.pdf"
    raw_txt = ocr_dir / "raw.txt"
    _run([
        "ocrmypdf",
        "--language", lang,
        "--deskew", "--clean", "--rotate-pages",
        "--sidecar", str(raw_txt),
        "--output-type", "pdfa",
        str(source_pdf), str(preprocessed),
    ])
    return preprocessed


def _rasterize_pages(pdf_path: Path, out_dir: Path, dpi: int = 300) -> list[Path]:
    """Renders each page to a PNG via Ghostscript, so Tesseract can be run
    per-page for hOCR (Tesseract itself doesn't read multi-page PDFs)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = str(out_dir / "page-%04d.png")
    _run([
        "gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER",
        "-sDEVICE=png16m", f"-r{dpi}",
        f"-sOutputFile={pattern}", str(pdf_path),
    ])
    return sorted(out_dir.glob("page-*.png"))


_HOCR_PAGE_XPATH = etree.XPath(
    "//*[contains(concat(' ', normalize-space(@class), ' '), ' ocr_page ')]"
)


def _merge_hocr_pages(page_hocr_paths: list[Path]) -> str:
    """Combines one hOCR document per page into a single multi-page hOCR
    file, renumbering `id` attributes so they stay unique across pages."""
    parser = etree.HTMLParser()
    merged_body_children: list[etree._Element] = []
    seen_ids: set[str] = set()

    for page_no, path in enumerate(page_hocr_paths, start=1):
        doc = etree.parse(str(path), parser)
        pages = _HOCR_PAGE_XPATH(doc)
        for page_div in pages:
            for el in page_div.iter():
                el_id = el.get("id")
                if el_id and el_id in seen_ids:
                    el.set("id", f"p{page_no}_{el_id}")
                elif el_id:
                    seen_ids.add(el_id)
            merged_body_children.append(page_div)

    html = etree.Element("html")
    head = etree.SubElement(html, "head")
    meta = etree.SubElement(head, "meta")
    meta.set("name", "ocr-system")
    meta.set("content", "tesseract (merged per page by dwanou/src/ocr.py)")
    body = etree.SubElement(html, "body")
    for page_div in merged_body_children:
        body.append(page_div)

    return etree.tostring(html, pretty_print=True, encoding="unicode")


def hocr_sidecar(preprocessed_pdf: Path, ocr_dir: Path, lang: str = "fra") -> Path:
    """Step 1.2. Runs Tesseract directly against the cleaned-up pages to
    get `ocr/ocr.hocr`, carrying per-word bounding boxes and confidence."""
    pages_dir = ocr_dir / "_pages"
    pages = _rasterize_pages(preprocessed_pdf, pages_dir)

    page_hocrs = []
    for page_png in pages:
        out_base = pages_dir / page_png.stem
        _run(["tesseract", str(page_png), str(out_base), "-l", lang, "hocr"])
        page_hocrs.append(out_base.with_suffix(".hocr"))

    hocr_path = ocr_dir / "ocr.hocr"
    hocr_path.write_text(_merge_hocr_pages(page_hocrs), encoding="utf-8")

    shutil.rmtree(pages_dir, ignore_errors=True)
    return hocr_path


_WCONF_RE = re.compile(r"x_wconf (\d+)")


@dataclass
class ConfidenceStats:
    word_count: int
    mean_confidence: float
    low_confidence_count: int  # words below 70%


def compute_confidence_stats(hocr_path: Path, threshold: float = 70.0) -> ConfidenceStats:
    """Step 1.5 input: mean confidence and count of low-confidence words,
    read from the hOCR word-level `title="... x_wconf NN"` attributes."""
    parser = etree.HTMLParser()
    doc = etree.parse(str(hocr_path), parser)
    confidences: list[int] = []
    for span in doc.xpath("//*[contains(@class, 'ocrx_word')]"):
        title = span.get("title") or ""
        m = _WCONF_RE.search(title)
        if m:
            confidences.append(int(m.group(1)))

    if not confidences:
        return ConfidenceStats(0, 0.0, 0)

    low = sum(1 for c in confidences if c < threshold)
    return ConfidenceStats(
        word_count=len(confidences),
        mean_confidence=sum(confidences) / len(confidences),
        low_confidence_count=low,
    )


def count_pdf_pages(pdf_path: Path) -> int:
    """Page count via Ghostscript, to avoid pulling in a PDF library
    just for this -- Ghostscript is already a hard dependency.

    Since Ghostscript 9.50, `-c` scripts run under its SAFER sandbox by
    default, which blocks the `file` operator from reading *any* path --
    including the very PDF we're about to open -- unless it's explicitly
    granted via `--permit-file-read`. Without it this fails with a bare
    "Unrecoverable error, exit code 1" and no further explanation, even
    though Ghostscript can rasterize the same file just fine elsewhere
    in this module (rasterizing doesn't go through a `-c` script, so it
    isn't sandboxed the same way).
    """
    ps = f"({pdf_path.as_posix()}) (r) file runpdfbegin pdfpagecount = quit"
    result = _run([
        "gs", "-q", "-dNODISPLAY", f"--permit-file-read={pdf_path.as_posix()}", "-c", ps,
    ])
    match = re.search(r"\d+", result.stdout)
    if not match:
        raise OcrError(f"impossible de compter les pages de {pdf_path}")
    return int(match.group(0))


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
