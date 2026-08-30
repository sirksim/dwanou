from src.header import RawLine
from src.parser.lexer import tokenize
from src.parser.preamble import build_preface


def _preface(text: str):
    lines = [RawLine(i + 1, t) for i, t in enumerate(text.strip("\n").split("\n"))]
    tokens = tokenize(lines)
    return build_preface(tokens)


def test_full_masthead_parses_every_field_in_order():
    node = _preface(
        """
Le Moniteur

Paraissant du Lundi au Vendredi JOURNAL OFFICIEL DE LA RÉPUBLIQUE D'HAÏTI Directeur Général Ronald Saint Jean

181e Année - Spécial N° 27-A PORT-AU-PRINCE Mardi 2 Juin 2026

SOMMAIRE

DÉCRET

DÉCRET INSTAURANT L'ÉTAT D'URGENCE SUR LES DÉPARTEMENTS DE L'OUEST

NUMÉRO SPÉCIAL

LIBERTÉ ÉGALITÉ FRATERNITÉ

RÉPUBLIQUE D'HAÏTI

DÉCRET

DÉCRET INSTAURANT L'ÉTAT D'URGENCE SUR LES DÉPARTEMENTS DE L'OUEST
"""
    )
    names = [c.name for c in node.children]
    assert names == [
        "gazette_masthead_name",
        "tagline",
        "journal_officiel",
        "director_general",
        "annee_raw",
        "issue_raw",
        "place",
        "weekday",
        "date_raw",
        "sommaire_marker",
        "doc_type_label",
        "title",
        "numero_special_marker",
        "motto",
        "republique",
        "doc_type_label_repeat",
        "title_repeat",
    ]
    fields = {c.name: c.text for c in node.children}
    assert fields["director_general"] == "Ronald Saint Jean"
    assert fields["annee_raw"] == "181"
    assert fields["issue_raw"] == "Spécial N° 27-A"
    assert fields["place"] == "PORT-AU-PRINCE"
    assert fields["weekday"] == "Mardi"
    assert fields["date_raw"] == "2 Juin 2026"
    assert fields["title"] == "DÉCRET INSTAURANT L'ÉTAT D'URGENCE SUR LES DÉPARTEMENTS DE L'OUEST"
    assert fields["title_repeat"] == fields["title"]
    # `node.heading` keeps flattening everything, unchanged, regardless
    # of structured parsing -- nothing reading it today should break.
    assert "Le Moniteur" in node.heading
    assert "NUMÉRO SPÉCIAL" in node.heading


def test_masthead_missing_optional_markers_with_wrapped_title_and_apostrophe_glitch():
    node = _preface(
        """
JOURNAL OFFICIEL DE LA RÉPUBLIQUE D'HAÏTI Directeur Général Ronald Saint Jean

181e Année - Spécial N° 14 PORT-AU-PRINCE Mardi 24 Mars 2026

ARRÊTÉ

ARRÊTÉ FIXANT LES SEUILS DE PASSATION DES MARCHÉS PUBLICS
ET LES SEUILS D'INTERVENTION DE LA COMMISSION NATIONALE DES MARCHÉS PUBLICS (CNMP)

NUMÉRO SPÉCIAL

LIBERTÉ ÉGALITÉ FRATERNITÉ

RÉPUBLIQUE D’'HAÏTI

ARRÊTÉ

ARRÊTÉ FIXANT LES SEUILS DE PASSATION DES MARCHÉS PUBLICS ET LES SEUILS D'INTERVENTION DE LA COMMISSION NATIONALE DES MARCHÉS PUBLICS (CNMP)
"""
    )
    names = [c.name for c in node.children]
    assert names == [
        "journal_officiel",
        "director_general",
        "annee_raw",
        "issue_raw",
        "place",
        "weekday",
        "date_raw",
        "doc_type_label",
        "title",
        "numero_special_marker",
        "motto",
        "republique",
        "doc_type_label_repeat",
        "title_repeat",
    ]
    fields = {c.name: c.text for c in node.children}
    assert fields["title"] == (
        "ARRÊTÉ FIXANT LES SEUILS DE PASSATION DES MARCHÉS PUBLICS "
        "ET LES SEUILS D'INTERVENTION DE LA COMMISSION NATIONALE DES MARCHÉS PUBLICS (CNMP)"
    )
    assert "HAÏTI" in fields["republique"]


def test_minimal_preface_without_a_masthead_has_no_children():
    """Shaped like documents/exemple-decret/transcription.txt -- a
    front-page block with no gazette masthead at all must not trigger
    structured parsing."""
    node = _preface(
        """
RÉPUBLIQUE D'HAÏTI

DÉCRET EXEMPLE PORTANT ILLUSTRATION DU FORMAT DE TRANSCRIPTION
"""
    )
    assert node.children == []
    assert node.heading == "RÉPUBLIQUE D'HAÏTI DÉCRET EXEMPLE PORTANT ILLUSTRATION DU FORMAT DE TRANSCRIPTION"


def test_garbled_masthead_never_raises_and_keeps_leftover_text():
    node = _preface(
        """
NUMÉRO SPÉCIAL

LIBERTÉ ÉGALITÉ FRATERNITÉ garbled nonsense here

181e Année - Spécial N° 99 PORT-AU-PRINCE Lundi 1 Janvier 2026

RÉPUBLIQUE D'HAÏTI
"""
    )
    names = [c.name for c in node.children]
    assert names == ["unrecognized", "annee_raw", "issue_raw", "place", "weekday", "date_raw", "republique"]
    assert "NUMÉRO SPÉCIAL" in node.children[0].text
    assert "garbled nonsense" in node.children[0].text
