from learn import lesson_2
from learn.lesson_2 import Decision

START = {"goal": "g", "pages": [], "searched": [], "next": "", "search_for": ""}


def test_the_lead_decides_and_the_scout_searches_its_words(monkeypatch):
    answers = [Decision(why="empty", next="scout", search_for="help answering customers"), Decision(why="enough", next="finish", search_for="")]
    monkeypatch.setattr(lesson_2, "ask", lambda *_: answers.pop(0))
    book = lesson_2.team.invoke(START)
    assert book["searched"] == ["help answering customers"] and "Tinleaf Tea" in [p["name"] for p in book["pages"]]


def test_a_lead_that_never_stops_is_stopped(monkeypatch):
    monkeypatch.setattr(lesson_2, "ask", lambda *_: Decision(why="more", next="scout", search_for="shop"))
    assert len(lesson_2.team.invoke(START)["searched"]) == lesson_2.MOST_SEARCHES
