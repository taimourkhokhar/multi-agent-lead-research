"""The real internet, through Tavily. The app itself never opens an address that an AI or a visitor has typed.

One search costs one of the 1,000 free credits in a month. It also brings the text of the pages, so most pages cost nothing more.
"""
import os
import re
import time

import httpx

from app.ai import AiError
from world.web import PageError

API = "https://api.tavily.com"
MOST_TEXT = 9000  # letters of one page
# Job boards, social media, marketplaces and news write about companies. They are not the company
NOT_A_COMPANY = """indeed.com linkedin.com glassdoor.com ziprecruiter.com monster.com simplyhired.com jooble.org talent.com jobrapido.com adzuna.com reed.co.uk totaljobs.com
seek.com.au naukri.com rozee.pk mustakbil.com weworkremotely.com remoteok.com remote.co flexjobs.com wellfound.com builtin.com greenhouse.io lever.co workable.com
ashbyhq.com smartrecruiters.com bamboohr.com breezy.hr recruitee.com myworkdayjobs.com jobvite.com teamtailor.com facebook.com instagram.com tiktok.com x.com twitter.com
youtube.com pinterest.com reddit.com quora.com threads.net wikipedia.org medium.com substack.com amazon.com amazon.co.uk ebay.com etsy.com alibaba.com aliexpress.com
walmart.com daraz.pk faire.com yelp.com trustpilot.com tripadvisor.com sitejabber.com bbb.org g2.com capterra.com crunchbase.com zoominfo.com forbes.com
businessinsider.com nytimes.com bbc.com cnn.com theguardian.com shopify.com hubspot.com zendesk.com intercom.com gorgias.com github.com stackoverflow.com upwork.com
fiverr.com freelancer.com scribd.com slideshare.net issuu.com""".split()
USEFUL = re.compile(r"job|career|hiring|work|team|about|story|contact|support|help|faq|service|return|news|press", re.I)


BOARDS = {d.split(".")[0] for d in NOT_A_COMPANY} - {"x", "remote", "seek", "medium", "forbes"}  # adzuna.co.uk is the same as adzuna.com


def is_known_board(address: str) -> bool:
    if address.split(".")[0] in ("careers", "career", "jobs", "job", "talent", "talents", "apply", "work"):
        return True  # only big companies have a website of its own for jobs. A small shop has one page
    if re.search(r"jobs?|career|recruit|hiring|vacanc", ".".join(address.split(".")[:-1])):
        return True
    return bool(BOARDS & set(address.split(".")[:-1])) or any(address == d or address.endswith("." + d) for d in NOT_A_COMPANY)


class SearchError(AiError):
    """The search did not answer. The run waits, and nothing is lost."""


def is_own_website(name: str, address: str) -> bool:
    """Is this really the website of that company? A piece of its name must stand in the address. FitFlop does not live at jobleads.com."""
    host = re.sub(r"[^a-z0-9]", "", ".".join(address.split(".")[:-1]))
    pieces = re.findall(r"[a-z0-9]+", name.lower())
    first_letters = "".join(p[0] for p in pieces)
    return not pieces or any(len(p) > 2 and p != "the" and p in host for p in pieces) or (len(first_letters) > 2 and first_letters in host) or "".join(pieces)[:4] in host


def short(url: str) -> str:
    """https://www.Shop.com/Jobs/?utm_source=x becomes shop.com/Jobs"""
    rest, _, extra = re.sub(r"^https?://", "", url.strip().split("#")[0], flags=re.I).partition("?")
    host, _, path = rest.partition("/")
    keep = "&".join(p for p in extra.split("&") if p and not re.match(r"(utm_|srsltid|gclid|fbclid|ref=)", p))
    return host.lower().removeprefix("www.") + "/" + path.rstrip("/") + (f"?{keep}" if keep else "")


def plain(markdown: str, address: str) -> tuple[str, dict[str, str]]:
    """Makes normal lines out of Markdown, and collects the useful links to the same website."""
    links = {}

    def link(found):
        words, target = found[1].strip(), found[2].strip().split(" ")[0]
        url = short(target) if target.lower().startswith("http") else short(address + target) if target.startswith("/") and not target.startswith("//") else ""
        if url.split("/")[0] == address and len(url) < 160 and not re.search(r"(tel|mailto|javascript|sms):|\.(pdf|jpe?g|png|zip)$", url, re.I) and USEFUL.search(url[len(address):] + " " + words):
            links.setdefault(url[len(address):], " ".join(words.split())[:40])
        return words
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", markdown)
    text = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", link, text)
    text = re.sub(r"<[^>]{1,200}>", " ", text)
    text = re.sub(r"\\([-_.*#+!()\[\]])", r"\1", text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\s*(#{1,6}\s+|[-*+]\s+|>\s*|\d+\.\s+)+", "", line).replace("**", "").replace("__", "").replace("|", " ")
        line = " ".join(line.split())
        if len(line) > 2 and re.search(r"\w", line) and line not in lines[-40:]:
            lines.append(line)
    return "\n".join(lines)[:MOST_TEXT], links


def post(path: str, data: dict) -> dict:
    for wait in (1, 3, None):
        try:
            answer = httpx.post(f"{API}/{path}", json=data, headers={"Authorization": f"Bearer {os.getenv('TAVILY_API_KEY', '').strip()}"}, timeout=20)
            break
        except httpx.HTTPError as error:
            if wait is None:
                raise SearchError(f"The web search does not answer ({type(error).__name__}).") from None
            time.sleep(wait)
    if answer.status_code in (432, 433):
        raise SearchError("The free web searches for this month are used up. The demo shops still work.")
    if answer.status_code == 401:
        raise SearchError("The key for the web search is not right.")
    if answer.status_code != 200:
        raise SearchError(f"The web search is busy ({answer.status_code}).")
    return answer.json()


def ask_tavily(query: str, most: int, **more) -> list[dict]:
    found = post("search", {"query": query[:380], "max_results": most, "search_depth": "basic", "include_raw_content": "markdown", "safe_search": True, **more})
    pages = []
    for page in found.get("results", []):
        url = short(page["url"])
        text, links = plain(page.get("raw_content") or "", url.split("/")[0])
        pages.append({"url": url, "name": " ".join((page.get("title") or url).split())[:90], "text": plain(page.get("content") or "", "")[0].replace("\n", " ").replace("[...]", "…")[:240], "page": text, "links": links})
    return pages


def search(query: str, most: int = 5, skip: set[str] | None = None) -> list[dict]:
    """New websites, one page each."""
    skip, found = skip or set(), {}
    for page in ask_tavily(query, 20, exclude_domains=[*NOT_A_COMPANY, *sorted(skip)][:150]):
        address = page["url"].split("/")[0]
        if address not in skip and not is_known_board(address):
            found.setdefault(address, page)
    return list(found.values())[:most]


class RealSite:
    """One real website. It remembers every page that was opened."""
    most_pages, at_once = 6, 2

    def __init__(self, shop: str, known: dict[str, dict] | None = None):
        self.shop, self.known = shop, dict(known or {})  # url -> {"page": text, "links": {path: words}}

    def begin(self, first: str, goal: str) -> list[str]:
        """The page from the search, and up to three more that a search inside this website finds."""
        for page in ask_tavily(f"{goal} jobs, customer service, contact, about us", 4, include_domains=[self.shop]):
            if page["url"].split("/")[0] == self.shop and page["page"]:
                self.known.setdefault(page["url"], {"page": page["page"], "links": page["links"]})
        return list(dict.fromkeys([first, *(url[len(self.shop):] for url in self.known)]))[:4]

    def open(self, path: str) -> str:
        url = self.shop + path
        if not self.known.get(url, {}).get("page"):
            found = post("extract", {"urls": [f"https://{url}"], "extract_depth": "basic", "format": "markdown"}).get("results", [])
            text, links = plain(found[0].get("raw_content") or "", self.shop) if found else ("", {})
            if not text:
                raise PageError(f"{url} does not answer")
            self.known[url] = {"page": text, "links": links}
        return self.known[url]["page"]

    def links(self, _: str, opened: list[str]) -> list[str]:
        paths = dict.fromkeys(path for page in self.known.values() for path in page["links"])
        return [p for p in paths if p != "/" and self.shop + p not in opened]

    def signpost(self, opened: list[str]) -> str:
        """The links stand under the pages, outside of the text, so a link is never a proof."""
        words = {path: w for page in self.known.values() for path, w in page["links"].items() if self.shop + path not in opened}
        return "\n\nLinks to pages that are not read yet: " + (", ".join(f"{p} ({w})" for p, w in list(words.items())[:25]) or "none")

    def all_pages(self) -> dict[str, str]:
        return {url: page["page"] for url, page in self.known.items() if page["page"]}


def excerpt(text: str, sentences: list[str]) -> list[str]:
    """A few short lines for the screen. The page itself stays where it is, one click away."""
    from app.facts import same
    lines = text.splitlines()
    chosen = {i: line[:200] for i, line in [(i, line) for i, line in enumerate(lines) if len(line.split()) > 4][:2]}
    for sentence in sentences:
        at = next((i for i, line in enumerate(lines) if same(sentence) in same(line)), None)
        if at is None:  # the sentence goes over two lines
            at = next((i for i, line in enumerate(lines) if len(line) > 8 and same(line) in same(sentence)), len(lines))
            chosen[at] = sentence
        else:
            chosen[at] = lines[at] if len(lines[at]) < 260 else sentence
    return [chosen[i] for i in sorted(chosen)] or lines[:2]
