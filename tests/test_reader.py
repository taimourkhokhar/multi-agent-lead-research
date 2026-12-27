from app.reader import Found, PageNotes, read_shop
from world.web import InventedSite


def notes(*facts, next=""):
    return PageNotes(facts=[Found(kind="fits", claim="c", sentence=s) for s in facts], open_next=next)


def test_it_follows_links_and_keeps_only_proven_facts():
    answers = [notes(next="/about"), notes(next="/about/2027"), notes("First we need a person for customer questions, because we answer too slowly.", "We need forty people.")]
    report = read_shop("fernhook.example", "g", ask=lambda *_: answers.pop(0))
    assert [f["url"] for f in report.facts] == ["fernhook.example/about/2027"] and len(report.thrown_away) == 1


def test_it_never_opens_a_page_that_is_not_linked():
    report = read_shop("fernhook.example", "g", ask=lambda *_: notes(next="/secret"))
    assert "fernhook.example/secret" not in report.opened


def test_it_may_not_give_up_without_a_proof():
    report = read_shop("fernhook.example", "g", ask=lambda *_: notes())
    assert report.opened == ["fernhook.example/", "fernhook.example/about", "fernhook.example/about/2027"]
    enough = read_shop("mugwort-clay.example", "g", "/jobs", ask=lambda *_: notes("We are looking for two people to answer customer emails."))
    assert len(enough.opened) == 2


def test_it_stops_when_it_goes_in_circles_and_when_the_site_is_down():
    asked = []
    read_shop("tinleaf.example", "g", ask=lambda *_: asked.append(1) or notes(next="/about"))
    assert len(asked) == 3 <= InventedSite.most_pages
    down = read_shop("slowbell.example", "g", ask=None)
    assert down.facts == [] and "does not answer" in down.problem


def test_the_found_page_and_the_home_page_cost_one_request():
    asked = []
    sentences = ("We are looking for two people to answer customer emails.", "We are a team of four.")
    report = read_shop("mugwort-clay.example", "g", "/jobs", ask=lambda *_: asked.append(1) or notes(*sentences))
    assert len(asked) == 1 and [f["url"] for f in report.facts] == ["mugwort-clay.example/jobs", "mugwort-clay.example/"]
