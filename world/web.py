"""Our small invented internet: 14 shops. The agents may do only two things here, search and open a page.

world/real.py has the same doors for the real internet.
"""
import json
import re
from pathlib import Path

SHOPS = json.loads((Path(__file__).parent / "shops.json").read_text(encoding="utf-8"))
SMALL_WORDS = {"a", "an", "and", "are", "for", "in", "is", "of", "on", "our", "that", "the", "to", "we", "with", "you"}


class PageError(Exception):
    """The page is missing, or the website does not answer."""


# A real search engine knows that these words are close to each other
CLOSE = [{"hire", "hir", "job", "work", "role", "career", "position", "vacanci", "vacancy", "colleague", "look", "wanted", "want", "opening", "need", "team", "recruit"},
         {"support", "service", "question", "email", "answer", "help", "care", "inbox", "repli", "reply", "return", "message", "chat", "helpdesk"},
         {"shop", "store", "online", "ecommerce", "website", "web"}]


def words(text: str) -> set[str]:
    plain = {re.sub(r"(ing|ers|er|es|s)$", "", w) for w in re.findall(r"[a-z]+", text.lower().replace("-", ""))} - SMALL_WORDS
    return plain | {f"group {i}" for i, group in enumerate(CLOSE) if plain & group}


def search(query: str, most: int = 5, skip: set[str] | None = None) -> list[dict]:
    """Returns the pages that share the most words with the question, but not from the shops in `skip`."""
    found = []
    for address, shop in SHOPS.items():
        if address in (skip or ()):
            continue
        for path, lines in shop["pages"].items():
            ask = words(query)
            same = len(ask & words(" ".join([shop["name"], shop["sells"], *lines])))
            if same:  # like a real search, it shows the line that fits best
                best = max(lines, key=lambda line: len(ask & words(line)))
                found.append({"url": address + path, "name": shop["name"], "text": best, "same": same})
    found.sort(key=lambda page: -page["same"])
    return [{k: page[k] for k in ("url", "name", "text")} for page in found[:most]]


def open_page(url: str) -> str:
    """Returns the text of one page, one sentence group for each line."""
    address, _, path = url.removeprefix("https://").partition("/")
    shop = SHOPS.get(address)
    if not shop or "/" + path not in shop["pages"]:
        raise PageError(f"There is no page at {url}")
    if shop.get("broken"):
        raise PageError(f"{address} does not answer")
    return "\n".join([shop["name"], *shop["pages"]["/" + path]])


class InventedSite:
    """One invented shop, the way a Reader and a Critic see it."""
    most_pages, at_once = 4, 1

    def __init__(self, shop: str):
        self.shop = shop

    def begin(self, first: str, _: str) -> list[str]:
        """The page from the search and the home page."""
        return list(dict.fromkeys([first, "/"]))

    def open(self, path: str) -> str:
        return open_page(self.shop + path)

    def links(self, seen: str, opened: list[str]) -> list[str]:
        return [p for p in SHOPS[self.shop]["pages"] if p != "/" and re.search(re.escape(p) + r"(?![\w/])", seen) and self.shop + p not in opened]

    def signpost(self, _: list[str]) -> str:
        return ""  # the invented pages show their links in the text

    def all_pages(self) -> dict[str, str]:
        return all_pages(self.shop)


def all_pages(address: str) -> dict[str, str]:
    """Every page of one shop. The Critic reads them all."""
    return {address + path: open_page(address + path) for path in SHOPS[address]["pages"]}
