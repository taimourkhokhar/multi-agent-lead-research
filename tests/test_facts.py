from app.facts import is_proven

PAGE = "Mugwort & Clay\nCome and work with us\nWe are looking for two people to answer customer emails.\nIt’s a small team."


def test_only_the_exact_sentence_is_a_proof():
    assert is_proven("We are looking for two people to answer customer emails.", PAGE)
    assert is_proven("we are looking for two  people to answer customer emails", PAGE)
    assert is_proven("It's a small team.", PAGE)


def test_changed_invented_or_joined_sentences_are_not():
    assert not is_proven("We are looking for ten people to answer customer emails.", PAGE)
    assert not is_proven("We are looking for people to answer customer emails.", PAGE)
    assert not is_proven("Come and work with us. It's a small team.", PAGE)


def test_a_few_words_are_not_enough():
    assert not is_proven("two people", PAGE) and not is_proven("", PAGE)
