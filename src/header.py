"""Handling for the `///` header fence in transcription.txt.

The fence is instructional scaffolding for the human transcriber, not
document content. `build` strips it before parsing and treats any `///`
line found *after* real content as a mistake worth stopping for, rather
than silently ignoring it.
"""

from __future__ import annotations

from dataclasses import dataclass

HEADER_TEMPLATE = """\
/// ────────────────────────────────────────────────────────────────
/// DWA NOU — FICHIER DE TRANSCRIPTION
///
/// Ce fichier contient le texte brut produit par la machine.
/// Votre travail : le corriger mot à mot contre le scan original.
///
/// À FAIRE
///   • Corriger les erreurs de lecture de la machine.
///   • Marquer tout passage illisible : [[*...*]]
///
/// À NE PAS FAIRE
///   • Ne pas reformater, ne pas recouper les lignes.
///     Les numéros de ligne servent aux signalements d'erreur.
///   • Ne pas corriger les fautes du texte de loi lui-même.
///     Une coquille officielle fait partie du texte.
///   • Ne pas ajouter de commentaire. Utilisez les issues GitHub.
///
/// Supprimez ce bloc entièrement avant de soumettre.
/// ────────────────────────────────────────────────────────────────
"""


class HeaderError(Exception):
    """A `///` fence line was found where it doesn't belong."""

    def __init__(self, line_no: int, raw: str):
        self.line_no = line_no
        self.raw = raw
        super().__init__(
            f"transcription.txt, ligne {line_no} : une ligne d'en-tête "
            f"« /// » apparaît après du contenu.\n"
            f"  « {raw.strip()} »\n"
            f"  En dessous de l'en-tête, « /// » n'est pas une instruction : "
            f"c'est une erreur de transcription.\n"
            f"  Corrigez ou supprimez cette ligne dans transcription.txt."
        )


@dataclass(frozen=True)
class RawLine:
    """One physical line of transcription.txt, after header stripping.

    `line_no` is the 1-indexed line number in the *original* file on
    disk (header included), so that error messages and issue reports
    always point at what a contributor sees in their editor and in
    `git blame` -- never at a renumbered, post-strip position.
    """

    line_no: int
    text: str


def strip_header(raw_text: str) -> list[RawLine]:
    """Strip the leading `///` fence (plus one following blank line).

    The fence being entirely absent is fine -- it means the contributor
    already removed it, which is what we ask them to do before
    submitting. Only a `///` line found after real content is an error.
    """
    lines = raw_text.splitlines()
    n = len(lines)

    i = 0
    while i < n and lines[i].lstrip().startswith("///"):
        i += 1
    header_end = i
    if header_end > 0 and header_end < n and lines[header_end].strip() == "":
        header_end += 1

    for idx in range(header_end, n):
        if lines[idx].lstrip().startswith("///"):
            raise HeaderError(idx + 1, lines[idx])

    return [RawLine(idx + 1, lines[idx]) for idx in range(header_end, n)]
