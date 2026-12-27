"""The real internet, played by a pretend search. No request leaves the computer."""
import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app import ai
from app.critic import Proof, RealDoubts
from app.reader import Found, RealNotes
from app.team import Decision, build, new_run
from app.writer import Email
from world import real

JOBS = "# Join us\n![photo](x.png)\n[Home](/) [Jobs](https://www.oakshoes.com/pages/jobs) [Shop](/shop)\n\nWe are looking for two people for our **customer service**.\nWe are 12 people in Leeds."
SITE = {"https://www.oakshoes.com/pages/jobs?utm_source=x": ("Jobs at Oak", JOBS), "https://topshoeblog.com/list": ("20 shoe brands that hire", "Oak Shoes is looking for two people for customer service.\nRead more here on our blog."),
        "https://www.linkedin.com/jobs/1": ("Oak jobs", "We are looking for two people."), "https://oakshoes.com/about": ("About", "We make shoes by hand since 1990.\nAnswers can take five days at the moment.")}


@pytest.fixture
def web(monkeypatch):
    asked = []

    def post(path, data):
        asked.append((path, data))
        if path == "extract":
            return {"results": []}
        inside = data.get("include_domains")
        return {"results": [{"url": u, "title": t, "content": page[:80], "raw_content": page} for u, (t, page) in SITE.items() if (inside[0] in u if inside else True)]}
    monkeypatch.setattr(real, "post", post)
    return asked


def test_an_address_is_always_written_the_same_way():
    assert real.short("https://www.Oak.com/Jobs/?utm_source=x&page=2#top") == "oak.com/Jobs?page=2" and real.short("https://oak.com") == "oak.com/" and real.short("https://oak.com?p=503") == "oak.com/?p=503"


def test_a_page_becomes_plain_lines_and_useful_links():
    text, links = real.plain(JOBS, "oakshoes.com")
    assert "We are looking for two people for our customer service." in text.splitlines() and "photo" not in text and links == {"/pages/jobs": "Jobs"}


def test_job_boards_are_not_companies(web):
    assert [p["url"] for p in real.search("shoes customer service")] == ["oakshoes.com/pages/jobs", "topshoeblog.com/list"]
    assert [p["url"] for p in real.search("shoes", skip={"oakshoes.com"})] == ["topshoeblog.com/list"]


def test_a_whole_run_on_the_real_internet(web, monkeypatch):
    def play(rules, question, form, *_):
        if issubclass(form, Decision):
            unread = "found, not read yet" in question
            return form(**({"sign": "looks for people"} if "sign" in form.model_fields else {}), say="Go.", next="readers" if unread else "scout", search_for="shoes customer service", shops=["www.oakshoes.com", "topshoeblog.com"])
        if form is RealNotes:
            own = "PAGE oakshoes.com" in question
            return RealNotes(company="Oak Shoes" if own else "", open_next="", facts=[Found(kind="fits", claim="Looks for help", sentence="We are looking for two people for our customer service."), Found(kind="other", claim="Rich", sentence="They are very rich and famous.")])
        if form is RealDoubts:
            return RealDoubts(main_business="Shoe shop", right_kind=True, notes="", people=[], reasons=[], proofs=[Proof(number=1, shows="Looks for people", is_the_sign=True), Proof(number=2, shows="Nothing", is_the_sign=False)])
        return Email(subject="A question", body="Hello,\n\nI read that you look for help [1]. I build assistants.\n\nMay I show you one?")
    for name in ("read_shop", "judge", "write_email"):
        import app.team
        target = getattr(app.team, name)
        monkeypatch.setattr(target, "__defaults__", tuple(play if callable(d) else d for d in target.__defaults__))
    monkeypatch.setattr(ai, "ask", play)
    book = build(InMemorySaver()).invoke(new_run("Find 1 shoe shop that hires for customer service.", 1, "real", "chat assistants"), {"configurable": {"thread_id": "r"}, "recursion_limit": 60})
    assert list(book["emails"]) == ["oakshoes.com"] and book["reports"]["oakshoes.com"]["name"] == "Oak Shoes" and book["we_sell"] == "chat assistants"
    assert book["verdicts"]["topshoeblog.com"]["kind"] == "no_company" and book["reports"]["oakshoes.com"]["thrown_away"]
    read = next(e for e in book["log"] if e["who"] == "reader" and e["shop"] == "oakshoes.com")
    assert "We are looking for two people for our customer service." in read["views"]["oakshoes.com/pages/jobs"] and "page" not in str(book["log"][1]["found"][0].keys())


def test_a_company_must_live_at_its_own_address():
    good = {"The Right Shoe": "therightshoe.ca", "Footshop": "about.footshop.com", "Office": "office.co.uk", "Charleston Shoe Co.": "charlestonshoeco.com", "P448": "us.p448.com", "British Airways London": "bal.com"}
    assert all(real.is_own_website(n, a) for n, a in good.items())
    assert not real.is_own_website("FitFlop", "jobleads.com") and real.is_known_board("jobtoday.com") and not real.is_known_board("footshop.com")


def test_the_search_is_used_up(monkeypatch):
    import httpx
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(432, json={}))
    with pytest.raises(real.SearchError, match="used up"):
        real.search("shoes")


def test_a_true_sentence_that_shows_nothing_is_not_enough():
    from app.critic import judge
    site = real.RealSite("oak.com", {"oak.com/": {"page": "We make shoes from real leather.", "links": {}}})
    fact = {"shop": "oak.com", "url": "oak.com/", "kind": "fits", "claim": "Sells shoes", "sentence": "We make shoes from real leather."}
    answer = judge("oak.com", "Oak", [fact], "g", "s", "2026-12-27", [], ask=lambda *_: RealDoubts(main_business="Shoe shop", right_kind=True, notes="", people=[], reasons=[], proofs=[Proof(number=1, shows="Sells shoes", is_the_sign=False)]), site=site)
    assert answer.verdict == "drop" and answer.kind == "weak"


def test_the_wrong_kind_of_company_is_a_question_for_the_person():
    from app.critic import judge
    line = "We are looking for a person for our customer service."
    site = real.RealSite("fix.com", {"fix.com/": {"page": line, "links": {}}})
    fact = {"shop": "fix.com", "url": "fix.com/", "kind": "fits", "claim": "Hiring", "sentence": line}
    doubts = RealDoubts(main_business="Repairs shoes", right_kind=False, notes="", people=[], reasons=[], proofs=[Proof(number=1, shows="Hiring", is_the_sign=True)])
    answer = judge("fix.com", "Fix", [fact], "Find 1 online shoe shop", "s", "2026-12-27", [], ask=lambda *_: doubts, site=site)
    assert answer.verdict == "ask" and "Repairs shoes" in answer.why
