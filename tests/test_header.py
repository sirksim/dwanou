import pytest

from src.header import HeaderError, strip_header


def test_strips_leading_fence_and_one_blank_line():
    text = "/// line one\n/// line two\n\nRÉEL CONTENU\nsuite\n"
    lines = strip_header(text)
    assert [l.text for l in lines] == ["RÉEL CONTENU", "suite"]
    # Line numbers stay anchored to the original file, header included.
    assert [l.line_no for l in lines] == [4, 5]


def test_absent_header_is_fine():
    text = "Article 1er.- Contenu.\n"
    lines = strip_header(text)
    assert [l.text for l in lines] == ["Article 1er.- Contenu."]
    assert lines[0].line_no == 1


def test_stray_fence_after_content_aborts_with_line_number():
    text = "/// header\n\nContenu réel.\n/// oops, ceci est une erreur\nsuite\n"
    with pytest.raises(HeaderError) as exc_info:
        strip_header(text)
    assert exc_info.value.line_no == 4
    assert "ligne 4" in str(exc_info.value)
