from src.header import RawLine
from src.parser.lexer import tokenize
from src.parser.lists import consume_content


def _content(text: str):
    lines = [RawLine(i + 1, t) for i, t in enumerate(text.strip("\n").split("\n"))]
    tokens = tokenize(lines)
    children, _ = consume_content(tokens, 0)
    return children


def test_flat_list():
    children = _content("1° premier ;\n2° second ;\n3° troisieme ;")
    assert len(children) == 1
    items = children[0].children
    assert [i.text for i in items] == ["premier ;", "second ;", "troisieme ;"]


def test_nested_then_dedent_back_to_outer_family():
    """Regression test: '1 -> a),b) -> 3' must dedent back to the
    outer numbered list for '3', not keep nesting under 'b)'."""
    children = _content(
        "1° un ;\n"
        "2° a savoir :\n"
        "a) premier sous-point ;\n"
        "b) second sous-point ;\n"
        "3° trois ;"
    )
    assert len(children) == 1
    top_list = children[0]
    assert len(top_list.children) == 3
    item1, item2, item3 = top_list.children
    assert item1.text == "un ;"
    assert item3.text == "trois ;"
    assert item3.children == []  # sibling of item1/item2, not nested under item2

    assert len(item2.children) == 1
    nested_list = item2.children[0]
    assert [i.text for i in nested_list.children] == ["premier sous-point ;", "second sous-point ;"]


def test_paragraph_before_list_marked_as_intro():
    children = _content("Ceci introduit la liste :\n1° un ;\n2° deux ;")
    assert children[0].type == "paragraph"
    assert children[0].role == "intro"
    assert children[1].type == "list"


def test_illegible_marker_counted():
    children = _content("Un texte avec [[*peut-être « x »*]] un passage illisible.")
    assert children[0].illegible == 1
