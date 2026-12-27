import json
from pathlib import Path

import pytest

from world.web import SHOPS, PageError, open_page, search

ANSWERS = json.loads((Path(__file__).parent.parent / "world" / "answers.json").read_text(encoding="utf-8"))


def test_every_shop_has_a_right_answer():
    assert set(SHOPS) == set(ANSWERS["shops"]) and len(SHOPS) == 14


def test_every_link_on_a_page_leads_somewhere():
    for address, shop in SHOPS.items():
        for lines in shop["pages"].values():
            for line in lines:
                for path in (w.strip(",.") for w in line.split() if w.startswith("/")):
                    assert path in shop["pages"], address + path


def test_search_finds_shops_that_hire():
    names = [page["name"] for page in search("online shop hiring customer support")]
    assert len(names) == 5 and "Lampwick Home" in names


def test_a_page_can_be_opened_or_fails_clearly():
    assert "answer customer emails" in open_page("mugwort-clay.example/jobs")
    for url in ("slowbell.example/", "nobody.example/", "tinleaf.example/shop"):
        with pytest.raises(PageError):
            open_page(url)
