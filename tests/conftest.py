import os

os.environ["LANGSMITH_TRACING"] = "false"

import re
import uuid

import pytest

from app import ai
from app.critic import Doubts, People, Reason
from app.reader import Found, PageNotes
from app.team import Decision
from app.writer import Email


class PretendAi:
    """Plays all agents without Google. It knows the shops, so a whole run can be tested in a second."""

    def __init__(self):
        self.asked, self.fail, self.decisions = [], 0, None

    def __call__(self, rules, question, form, *_):
        ai.meter.get().requests += 1
        self.asked.append(form.__name__)
        if self.fail:
            self.fail -= 1
            raise ai.AiError("busy")
        if form is Decision:
            if self.decisions:
                return self.decisions.pop(0)
            if "found, not read yet" in question:
                good = [a for a in ("mugwort-clay.example", "tinleaf.example", "pebble-foam.example", "lampwick.example") if f"({a}): found" in question]
                if good:
                    return Decision(say="Readers, please.", next="readers", search_for="", shops=good[:3])
            tries = ["shop hiring customer support", "help answering customers", "role orders returns every day", "emails two people"]
            return Decision(say="Scout, please.", next="scout", search_for=next((t for t in tries if t not in question), "tea"), shops=[])
        if form is PageNotes:
            for sentence in ("We are looking for two people to answer customer emails.", "Please help us answer our customers, 20 hours a week.", "You answer questions about orders and returns, every day.", "We need help in customer support, evenings and weekends."):
                if sentence in question:
                    return PageNotes(facts=[Found(kind="fits", claim="Looks for support", sentence=sentence), Found(kind="other", claim="Invented", sentence="They are very rich and famous.")], open_next="")
            return PageNotes(facts=[], open_next="")
        if form is Doubts:
            chat = "Chat: I am Lumi, your AI assistant, here day and night."
            return Doubts(notes="", people=[], reasons=[Reason(kind="has_it", why="Has a chat", sentence=chat, second_sentence="")] if chat in question else [])
        return Email(subject="A question", body="Hello,\n\nI read that you look for help with customers [1]. I build AI assistants.\n\nMay I show you one?")


@pytest.fixture
def pretend(monkeypatch):
    play = PretendAi()
    for name in ("app.reader", "app.critic", "app.writer"):
        module = __import__(name, fromlist=["x"])
        for function in ("read_shop", "judge", "write_email"):
            if hasattr(module, function):
                target = getattr(module, function)
                target.__defaults__ = tuple(play if callable(d) else d for d in target.__defaults__)
    monkeypatch.setattr(ai, "ask", play)
    yield play
    import app.critic, app.reader, app.writer
    for target in (app.reader.read_shop, app.critic.judge, app.writer.write_email):
        target.__defaults__ = tuple(REAL if d is play else d for d in target.__defaults__)


REAL = ai.ask


@pytest.fixture
def place(tmp_path):
    """The address of an empty database. SQLite, or a real Postgres if TEST_DATABASE_URL is set."""
    server, made = os.getenv("TEST_DATABASE_URL"), {}

    def address(name: str) -> str:
        if not server:
            return f"sqlite:///{tmp_path}/{name}.db"
        if name not in made:
            import psycopg
            made[name] = f"test_{name}_{uuid.uuid4().hex[:10]}"
            with psycopg.connect(server, autocommit=True) as db:
                db.execute(f"CREATE DATABASE {made[name]}")
        return re.sub(r"/[^/]*$", "/" + made[name], server)
    return address
