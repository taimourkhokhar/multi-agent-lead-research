import os

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app import main
from app.main import create_app


@pytest.fixture
def server(place, pretend):
    return create_app(place("t"), has_ai=True)


@pytest.fixture
def web(server):
    web = TestClient(server)
    web.get("/api/start")
    return web


def begin(web):
    return web.post("/api/runs", json={"goal": "Find 3 online shops that are hiring for customer support.", "want": 3}).json()["id"]


def finish(web, run):
    seen = 0
    for _ in range(40):
        answer = web.post(f"/api/runs/{run}/next?seen={seen}").json()
        seen = answer["steps"]
        if answer["waiting"] or answer["done"]:
            return answer
    raise AssertionError("it never stops")


def test_step_by_step_until_it_waits(web):
    run = begin(web)
    first = web.post(f"/api/runs/{run}/next").json()
    assert [e["who"] for e in first["log"]] == ["lead"] and not first["waiting"]
    assert finish(web, run)["waiting"]
    whole = web.get(f"/api/runs/{run}").json()
    assert len(whole["log"]) == whole["steps"] and whole["requests"] > 5 and whole["saved"] == []


def test_twenty_presses_save_each_company_once(web):
    run = begin(web)
    finish(web, run)
    shops = ["mugwort-clay.example", "tinleaf.example"]
    with ThreadPoolExecutor(20) as pool:
        codes = {r.status_code for r in pool.map(lambda _: web.post(f"/api/runs/{run}/approve", json={"shops": shops}), range(20))}
    assert codes <= {200, 409}
    assert sorted(c["shop"] for c in web.post(f"/api/runs/{run}/approve", json={"shops": shops}).json()["saved"]) == shops


def test_nothing_is_saved_before_the_end_and_a_later_answer_changes_nothing(web):
    run = begin(web)
    assert web.post(f"/api/runs/{run}/approve", json={"shops": ["tinleaf.example"]}).status_code == 409
    finish(web, run)
    web.post(f"/api/runs/{run}/approve", json={"shops": []})
    assert web.post(f"/api/runs/{run}/approve", json={"shops": ["tinleaf.example"]}).json()["saved"] == []


def test_a_busy_ai_loses_nothing(web, pretend):
    run = begin(web)
    web.post(f"/api/runs/{run}/next")
    pretend.fail = 3
    seen, codes = 1, []
    for _ in range(4):  # the scout needs no AI, then three times busy
        r = web.post(f"/api/runs/{run}/next?seen={seen}")
        codes.append(r.status_code)
    assert codes == [200, 503, 503, 503] and finish(web, run)["waiting"]


def test_a_run_goes_on_after_the_server_was_restarted(web, place):
    run = begin(web)
    for _ in range(3):
        web.post(f"/api/runs/{run}/next")
    second = TestClient(create_app(place("t"), has_ai=True), cookies=web.cookies)
    assert finish(second, run)["waiting"]


def test_a_run_belongs_to_one_visitor(web, server):
    run, other = begin(web), TestClient(server)
    other.get("/api/start")
    assert other.get(f"/api/runs/{run}").status_code == 404 and other.post(f"/api/runs/{run}/next").status_code == 404


def test_limits(web, server, monkeypatch, place):
    monkeypatch.setattr(main, "FOR_ONE", 1)
    begin(web)
    assert web.post("/api/runs", json={"goal": "Find 3 shops please"}).status_code == 429
    for wrong in ({"goal": "x"}, {"goal": "y" * 200}, {"goal": "Find many shops", "want": 50}):
        assert web.post("/api/runs", json=wrong).status_code == 422
    quiet = TestClient(create_app(place("q"), has_ai=False))
    assert quiet.get("/api/start").json()["live"] is False and quiet.post("/api/runs", json={"goal": "Find 3 shops please"}).status_code == 403


def test_the_free_ai_is_only_for_allowed_countries(place, pretend):
    web = TestClient(create_app(place("r"), has_ai=True, check_address=True))
    assert web.get("/api/start", headers={"cloudfront-viewer-country": "PK"}).json()["live"] is True
    assert web.get("/api/start", headers={"cloudfront-viewer-country": "DE"}).json()["live"] is False


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="only online, with Postgres")
def test_two_copies_of_the_app_can_start_at_the_same_time(place):
    from concurrent.futures import ThreadPoolExecutor
    from app.store import Store
    place("both")
    with ThreadPoolExecutor(3) as several:
        assert len(list(several.map(lambda _: Store(place("both")), range(3)))) == 3


def test_the_real_internet_has_its_own_smaller_limit(place, pretend, monkeypatch):
    monkeypatch.setattr(main, "REAL_FOR_ONE", 1)
    web = TestClient(create_app(place("s"), has_ai=True, has_search=True))
    goal = {"goal": "Find 1 shoe shop that is hiring.", "want": 1, "web": "real", "sells": "chat assistants"}
    assert web.get("/api/start").json()["real_left"] == 1
    assert web.post("/api/runs", json=goal).status_code == 200 and web.post("/api/runs", json=goal).status_code == 429
    assert web.get("/api/start").json()["real_left"] == 0 and web.post("/api/runs", json=goal | {"web": "demo"}).status_code == 200


def test_without_a_search_key_there_is_no_real_internet(web):
    assert web.get("/api/start").json()["has_search"] is False
    assert web.post("/api/runs", json={"goal": "Find 1 shoe shop.", "web": "real"}).status_code == 429


def test_hubspot_gets_each_company_once_even_if_its_search_is_slow(place, pretend, monkeypatch):
    sent, broken = [], ["tinleaf.example"]

    def save(shop, content, token):
        if shop in broken:
            broken.remove(shop)
            raise TimeoutError
        sent.append(shop)
    monkeypatch.setattr(main, "save_to_hubspot", save)
    web = TestClient(create_app(place("h"), has_ai=True, hubspot="pretend"))
    web.get("/api/start")
    run = begin(web)
    finish(web, run)
    shops = {"shops": ["mugwort-clay.example", "tinleaf.example"], "emails": {}}
    first = web.post(f"/api/runs/{run}/approve", json=shops).json()
    assert "press again" in first["trouble"] and [c["shop"] for c in first["saved"]] == ["mugwort-clay.example"]
    with ThreadPoolExecutor(8) as many:
        answers = list(many.map(lambda _: web.post(f"/api/runs/{run}/approve", json=shops).status_code, range(8)))
    assert set(answers) == {200} and sorted(sent) == ["mugwort-clay.example", "tinleaf.example"]
