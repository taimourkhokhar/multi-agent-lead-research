from learn.lesson_1 import team

START = {"want": 5, "shops": [], "next": "", "questions": ["shop hiring customer support", "help answering customers", "role orders returns"]}


def test_the_lead_sends_the_scout_again_until_it_is_enough():
    way = [next(iter(step)) for step in team.stream(START, stream_mode="updates")]
    assert way[0] == way[-1] == "lead" and way.count("scout") >= 2


def test_it_stops_when_there_is_nothing_left_to_search():
    book = team.invoke(START | {"want": 99})
    assert book["next"] == "finish" and book["questions"] == [] and len(book["shops"]) == len(set(book["shops"])) < 99


def test_it_does_not_search_when_it_has_enough():
    assert [next(iter(s)) for s in team.stream(START | {"want": 0}, stream_mode="updates")] == ["lead"]
