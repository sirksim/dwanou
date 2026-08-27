from src.header import RawLine
from src.parser.articles import consume_article, normalize_article_num
from src.parser.lexer import tokenize


def _article(text: str):
    lines = [RawLine(i + 1, t) for i, t in enumerate(text.strip("\n").split("\n"))]
    tokens = tokenize(lines)
    node, _ = consume_article(tokens, 0)
    return node


def test_normalize_article_num_plain():
    assert normalize_article_num("3", None, None) == "3"


def test_normalize_article_num_ordinal():
    assert normalize_article_num("1er", None, None) == "1"


def test_normalize_article_num_bis():
    assert normalize_article_num("4", None, "bis") == "4_bis"


def test_normalize_article_num_subarticle():
    """Haitian decrees number a deliberately inserted sub-article like
    'Article 3.1.-' -- a second, distinct article, not a continuation
    of Article 3, so it needs its own num_norm."""
    assert normalize_article_num("3", "1", None) == "3_1"


def test_subarticle_gets_distinct_num_from_parent():
    art3 = _article("Article 3.- Le seuil est fixe.")
    art3_1 = _article("Article 3.1.- Les seuils de passation sont fixes.")
    assert art3.num_norm == "3"
    assert art3_1.num_norm == "3_1"


def test_subarticle_heading_remainder_is_clean():
    """The '.1' must be consumed as part of the label, not left dangling
    at the front of the article's body text."""
    node = _article("Article 7.4.- Les autorités contractantes passent des Marchés.")
    assert node.children[0].text == "Les autorités contractantes passent des Marchés."
