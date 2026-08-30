from src.header import RawLine
from src.parser.lexer import tokenize
from src.parser.signatures import build_conclusions


def _conclusions(text: str):
    lines = [RawLine(i + 1, t) for i, t in enumerate(text.strip("\n").split("\n"))]
    tokens = tokenize(lines)
    return build_conclusions(tokens)


def test_full_colophon_parses_every_field():
    node = _conclusions(
        """
Donné au Palais National, à Port-au-Prince, le 2 juin 2026, An 223e de l'Indépendance.

Le Premier Ministre - Alix Didier FILS-AIMÉ

Achevé d'imprimer par Presses Nationales d'Haïti - Port-au-Prince

ISSN : 1683-2930 . Dépôt légal : 85-01-027 Bibliothèque Nationale d'Haïti

©Tous droits réservés 2026

PRESSES NATIONALES

231 - 233, rue du Centre,Port-au-Prince HT 6110 . 61, rue Goulard, Pétion-Ville HT 6141

B.P.: 1746 HT 6110, Haïti (WI) . Tél.: (509) 4051-5242 ; 4051-5244 ; 4051-5249 : 2941-7909

E-mail : lemoniteur@pressesnationalesdhaiti.ht . Site Web : www.pressesnationalesdhaiti.ht

Tirage : 850 exemplaires
"""
    )
    colophon_fields = [c for c in node.children if c.type == "colophon_field"]
    names = [c.name for c in colophon_fields]
    assert names == [
        "printer_statement",
        "issn",
        "depot_legal_number",
        "depot_legal_institution",
        "copyright_year",
        "publisher_name",
        "address_1",
        "address_2",
        "po_box",
        "phone_raw",
        "phone_1",
        "phone_2",
        "phone_3",
        "phone_4",
        "email",
        "website",
        "print_run",
    ]
    fields = {c.name: c.text for c in colophon_fields}
    assert fields["printer_statement"] == "Presses Nationales d'Haïti - Port-au-Prince"
    assert fields["issn"] == "1683-2930"
    assert fields["depot_legal_number"] == "85-01-027"
    assert fields["depot_legal_institution"] == "Bibliothèque Nationale d'Haïti"
    assert fields["copyright_year"] == "2026"
    assert fields["publisher_name"] == "PRESSES NATIONALES"
    assert fields["address_1"] == "231 - 233, rue du Centre,Port-au-Prince HT 6110"
    assert fields["address_2"] == "61, rue Goulard, Pétion-Ville HT 6141"
    assert fields["po_box"] == "1746 HT 6110, Haïti (WI)"
    assert fields["phone_1"] == "(509) 4051-5242"
    assert fields["phone_4"] == "2941-7909"
    assert fields["email"] == "lemoniteur@pressesnationalesdhaiti.ht"
    assert fields["website"] == "www.pressesnationalesdhaiti.ht"
    assert fields["print_run"] == "850 exemplaires"

    # A real signature still comes through normally alongside the colophon.
    signatures = next(c for c in node.children if c.type == "signature_container")
    assert signatures.children[0].heading == "Le Premier Ministre - Alix Didier FILS-AIMÉ"


def test_no_trailing_text_produces_no_colophon():
    node = _conclusions(
        """
Donné au Palais National, à Port-au-Prince, le 2 juin 2026, An 223e de l'Indépendance.

Le Premier Ministre - Alix Didier FILS-AIMÉ
"""
    )
    assert [c.type for c in node.children] == ["formula", "signature_container"]


def test_garbled_colophon_never_raises_and_keeps_leftover_text():
    node = _conclusions(
        """
Donné au Palais National, à Port-au-Prince, le 2 juin 2026, An 223e de l'Indépendance.

Le Premier Ministre - Alix Didier FILS-AIMÉ

PRESSES NATIONALES garbled preamble noise

Achevé d'imprimer par Presses Nationales d'Haïti - Port-au-Prince

ISSN : 1683-2930 . Dépôt légal : 85-01-027 Bibliothèque Nationale d'Haïti
"""
    )
    colophon_fields = [c for c in node.children if c.type == "colophon_field"]
    names = [c.name for c in colophon_fields]
    assert names[0] == "unrecognized"
    assert "PRESSES NATIONALES" in colophon_fields[0].text
    assert "garbled preamble noise" in colophon_fields[0].text
    assert "printer_statement" in names
    assert "issn" in names
    # The real publisher-name anchor was already behind the cursor by
    # the time it would have been searched for -- it never gets its own
    # field, but nothing raises and nothing but that anchor is lost.
    assert "publisher_name" not in names
