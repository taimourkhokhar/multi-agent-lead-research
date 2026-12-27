from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from app.team import MOST_DECISIONS, MOST_SEARCHES, Decision, build, find_shop, new_run

CONFIG = {"configurable": {"thread_id": "t"}}


def go(**more):
    team = build(InMemorySaver())
    return team, team.invoke({**new_run(), **more}, CONFIG)


def test_a_whole_run_finds_three_and_then_waits(pretend):
    team, book = go()
    good = [s for s, v in book["verdicts"].items() if v["verdict"] == "take"]
    assert sorted(good) == ["mugwort-clay.example", "pebble-foam.example", "tinleaf.example"] == sorted(book["emails"])
    assert team.get_state(CONFIG).next == ("you",) and "approved" not in book


def test_invented_facts_never_reach_an_email(pretend):
    _, book = go()
    assert all("rich and famous" not in str(e) for e in book["emails"].values())
    assert any(r["thrown_away"] for r in book["reports"].values())


def test_every_good_shop_was_seen_by_the_critic(pretend):
    _, book = go()
    critics = [e["shop"] for e in book["log"] if e["who"] == "critic"]
    assert set(book["emails"]) <= set(critics) and set(book["reports"]) == set(critics)


def test_only_what_the_person_approves_goes_on(pretend):
    team, _ = go()
    book = team.invoke(Command(resume={"shops": ["tinleaf.example", "bigbox.example"], "emails": {"tinleaf.example": {"subject": "New", "body": "My words"}}}), CONFIG)
    assert book["approved"] == ["tinleaf.example"] and book["emails"]["tinleaf.example"]["body"] == "My words" and not team.get_state(CONFIG).next


def test_a_lead_that_wants_the_impossible_is_corrected(pretend):
    pretend.decisions = [Decision(say="Writer!", next="writer", search_for="", shops=[])]
    _, book = go()
    assert book["log"][0]["next"] == "scout" and book["log"][0]["corrected"]


def test_a_lead_that_never_stops_is_stopped(pretend):
    pretend.decisions = [Decision(say="More!", next="scout", search_for="zebra", shops=[]) for _ in range(99)]
    _, book = go()
    assert len(book["searched"]) == MOST_SEARCHES and book["decisions"] <= MOST_DECISIONS and book["log"][-1]["next"] == "finish"


KNOWN = {"tinleaf-metal.example": "Tinleaf Metalworks", "tinleaf.example": "Tinleaf Tea", "fernhook.example": "Fernhook Yarn"}


def test_a_shop_is_found_even_if_the_ai_writes_it_a_little_wrong():
    for text in ("fernhook.example", "Fernhook Yarn", "fernhook-yarn.example", "https://fernhook.example/about"):
        assert find_shop(text, KNOWN) == "fernhook.example"
    assert find_shop("tinleaf.example", KNOWN) == "tinleaf.example" and find_shop("nobody.example", KNOWN) == ""
