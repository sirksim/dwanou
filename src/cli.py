"""Command-line entry points for `parsepdf` and `build`.

Everything else in this package is internal -- these two commands
(spec's "Two commands" section) are the only supported surface.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml
from lxml import etree

from src import akn, eids, header, ocr, validate
from src.parser.lexer import tokenize
from src.tree import build_document, total_illegible


def _normalize_path(raw: str) -> Path:
    """Accepts a path argument written with either slash style.

    The pipeline usually runs inside a Linux Docker container, where a
    backslash is just an ordinary filename character, not a separator --
    so a Windows-style path like `.\\documents\\foo\\source.pdf`, typed
    naturally in PowerShell, doesn't resolve to a real path at all; it's
    silently treated as one long literal filename instead. Normalizing
    to forward slashes fixes that, and is a no-op everywhere else: `/`
    is already a valid separator on Windows too, so this is safe
    regardless of which platform the CLI actually ends up running on.
    """
    return Path(raw.replace("\\", "/")).resolve()


# --- parsepdf ----------------------------------------------------------------

def cmd_parsepdf(args: argparse.Namespace) -> int:
    source = _normalize_path(args.pdf)
    if not source.exists():
        print(f"parsepdf: fichier introuvable : {source}", file=sys.stderr)
        return 1

    doc_dir = source.parent
    ocr_dir = doc_dir / "ocr"
    transcription_path = doc_dir / "transcription.txt"
    meta_path = doc_dir / "meta.yaml"

    if transcription_path.exists() and not args.force:
        print(
            f"parsepdf: {transcription_path} existe déjà -- une transcription humaine "
            "pourrait être en cours.\n"
            "  Utilisez --force pour régénérer le brouillon OCR (ceci écrase toute "
            "correction déjà faite).",
            file=sys.stderr,
        )
        return 1

    try:
        preprocessed = ocr.preprocess_and_ocr(source, ocr_dir, lang=args.lang)
        hocr_path = ocr.hocr_sidecar(preprocessed, ocr_dir, lang=args.lang)
    except ocr.OcrError as e:
        print(f"parsepdf: {e}", file=sys.stderr)
        return 1

    raw_text = (ocr_dir / "raw.txt").read_text(encoding="utf-8")
    transcription_path.write_text(header.HEADER_TEMPLATE + "\n" + raw_text, encoding="utf-8")

    stats = ocr.compute_confidence_stats(hocr_path)
    pages = ocr.count_pdf_pages(preprocessed)

    if not meta_path.exists() or args.force:
        _write_meta_stub(meta_path, source, pages)

    print(f"parsepdf : {source.name}")
    print(f"  pages                {pages}")
    print(f"  confiance moyenne    {stats.mean_confidence:.1f}%")
    print(f"  mots sous 70%        {stats.low_confidence_count} / {stats.word_count}")
    print(f"  → {transcription_path}")
    print(f"  → {meta_path}")
    print()
    print("Prochaine étape : corrigez transcription.txt mot à mot contre le scan,")
    print("puis lancez `build` sur ce dossier.")
    return 0


def _write_meta_stub(meta_path: Path, source: Path, pages: int) -> None:
    stub = {
        "slug": source.parent.name,
        "type": "TODO",
        "date": "TODO",
        "gazette": {
            "name": "TODO",
            "issue": "TODO",
            "year_of_publication": "TODO",
            "date": "TODO",
        },
        "source": {
            "url": "TODO",
            "sha256": ocr.sha256_of(source),
            "pages": pages,
        },
        "transcription": {
            "status": "brute",
            "by": "TODO",
            "date": "TODO",
        },
    }
    with meta_path.open("w", encoding="utf-8") as f:
        yaml.safe_dump(stub, f, allow_unicode=True, sort_keys=False)


# --- build ---------------------------------------------------------------

def cmd_build(args: argparse.Namespace) -> int:
    doc_dir = _normalize_path(args.document_dir)
    transcription_path = doc_dir / "transcription.txt"
    meta_path = doc_dir / "meta.yaml"

    if not transcription_path.exists():
        print(f"build: introuvable : {transcription_path}", file=sys.stderr)
        return 1
    if not meta_path.exists():
        print(f"build: introuvable : {meta_path}", file=sys.stderr)
        return 1

    meta = yaml.safe_load(meta_path.read_text(encoding="utf-8")) or {}
    raw_text = transcription_path.read_text(encoding="utf-8")
    lines_before = len(raw_text.splitlines())

    try:
        raw_lines = header.strip_header(raw_text)
    except header.HeaderError as e:
        print(str(e), file=sys.stderr)
        return 1
    header_lines_removed = lines_before - len(raw_lines)

    tokens = tokenize(raw_lines)

    try:
        doc = build_document(tokens)
    except Exception as e:  # AmbiguityError and friends already carry a full message
        print(str(e), file=sys.stderr)
        return 1

    (doc_dir / "tree.json").write_text(
        json.dumps(doc.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    try:
        validate.check_transcription_status(doc, meta)
    except validate.ValidationError as e:
        print(str(e), file=sys.stderr)
        return 1

    eid_map = eids.assign(doc)
    lock_path = doc_dir / "eids.lock"
    try:
        stability = eids.check_stability(eid_map, lock_path, meta)
    except (eids.StabilityError, eids.DuplicateEidError) as e:
        print(str(e), file=sys.stderr)
        return 1

    root = akn.build(doc, meta)
    xml_bytes = etree.tostring(
        root, xml_declaration=True, encoding="UTF-8", pretty_print=True
    )

    try:
        numbering_warnings = validate.run_all(xml_bytes, doc, meta)
    except validate.ValidationError as e:
        print(str(e), file=sys.stderr)
        return 1

    eids.write_lock(eid_map, lock_path)
    (doc_dir / "output.xml").write_bytes(xml_bytes)

    _print_report(doc_dir, header_lines_removed, doc, eid_map, stability, numbering_warnings)
    return 0


def _count_by_type(doc, type_name: str) -> int:
    count = 1 if doc.type == type_name else 0
    for c in doc.children:
        count += _count_by_type(c, type_name)
    return count


def _print_report(doc_dir, header_lines_removed, doc, eid_map, stability, warnings) -> None:
    eid_change = "aucun changement"
    if stability["added"] or stability["removed"]:
        eid_change = f"{len(stability['added'])} ajouté(s)"

    header_status = (
        f"supprimé ({header_lines_removed} lignes)" if header_lines_removed else "absent"
    )
    print(f"build: {doc_dir.name}")
    print(f"  en-tête ///          {header_status}")
    print(f"  articles             {_count_by_type(doc, 'article')}")
    print(f"  éléments de liste    {_count_by_type(doc, 'item')}")
    print(f"  citations            {_count_by_type(doc, 'citation')}  "
          f"· considérants  {_count_by_type(doc, 'recital')}")
    print(f"  signatures           {_count_by_type(doc, 'signature')}")
    print(f"  passages illisibles  {total_illegible(doc)}")
    print(f"  eIds                 {len(eid_map)}  ({eid_change})")
    print("  validation           OK")
    if warnings:
        print("  avertissements :")
        for w in warnings:
            print(f"    - {w}")
    print(f"  → {doc_dir / 'output.xml'}")


# --- entry point -----------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    # French text and → in report output will crash on Windows consoles
    # that default to cp1252 unless stdout/stderr are forced to UTF-8.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(prog="dwanou")
    sub = parser.add_subparsers(dest="command", required=True)

    p_parsepdf = sub.add_parser("parsepdf", help="Preprocess, OCR, emit the transcription draft.")
    p_parsepdf.add_argument("pdf")
    p_parsepdf.add_argument("--lang", default="fra")
    p_parsepdf.add_argument("--force", action="store_true")
    p_parsepdf.set_defaults(func=cmd_parsepdf)

    p_build = sub.add_parser("build", help="Strip header, parse, generate XML, validate.")
    p_build.add_argument("document_dir")
    p_build.add_argument("--strict", action="store_true")
    p_build.set_defaults(func=cmd_build)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
