"""Lesson 3: three Readers at the same time, and a check that no AI can talk its way around.

New here:  Send     = start the same node several times, each with its own small task
           reducer  = the rule for joining the results when several workers write at once
Run it:  .venv\\Scripts\\python -m learn.lesson_3
"""
import operator
import sys
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.facts import Fact, is_proven
from app.reader import read_shop
from world.web import open_page


GOAL = "Find 3 online shops that are hiring for customer support."


class Notebook(TypedDict):
    shops: list[str]  # where to start reading, like "mugwort-clay.example/jobs"
    # THE REDUCER: three Readers write at the same moment. operator.add says: put the lists together, lose nothing.
    facts: Annotated[list[Fact], operator.add]
    thrown_away: Annotated[list[Fact], operator.add]


class OneShop(TypedDict):  # the small task for one Reader. It sees only its own shop
    shop: str


def lead(book: Notebook) -> dict:
    print(f"LEAD     {len(book['shops'])} shops. One Reader for each of you, please.")
    return {}


def give_out_work(book: Notebook) -> list[Send]:
    return [Send("reader", {"shop": shop}) for shop in book["shops"]] + ([Send("liar", {"shop": book["shops"][0]})] if "--no-liar" not in sys.argv else [])


def reader(task: OneShop) -> dict:
    address, _, path = task["shop"].partition("/")
    report = read_shop(address, GOAL, "/" + path)
    print(f"READER   {address}: opened {len(report.opened)} pages, {len(report.facts)} facts")
    return {"facts": report.facts, "thrown_away": report.thrown_away}


def liar(task: OneShop) -> dict:
    """A Reader that invents a fact, on purpose. An AI can do this too, and it always sounds sure."""
    page = open_page(task["shop"])
    fact = Fact(shop=task["shop"].split("/")[0], url=task["shop"], kind="fits", claim="Hires twenty people at once",
                sentence="We are looking for twenty people to answer customer emails.")
    return {"facts": [fact]} if is_proven(fact["sentence"], page) else {"thrown_away": [fact]}


graph = StateGraph(Notebook)
graph.add_node("lead", lead)
graph.add_node("reader", reader)
graph.add_node("liar", liar)
graph.add_edge(START, "lead")
graph.add_conditional_edges("lead", give_out_work, ["reader", "liar"])
graph.add_edge("reader", END)
graph.add_edge("liar", END)
team = graph.compile()


if __name__ == "__main__":
    book = team.invoke({"shops": ["mugwort-clay.example/jobs", "fernhook.example/", "gildenrod.example/jobs"], "facts": [], "thrown_away": []},
                       {"run_name": "Lesson 3"})
    print("\nPROVEN, the sentence is on the page")
    for fact in book["facts"]:
        print(f"  [{fact['kind']}] {fact['claim']}\n      \"{fact['sentence']}\"  {fact['url']}")
    print("\nTHROWN AWAY, nobody can find the sentence")
    for fact in book["thrown_away"]:
        print(f"  {fact['claim']}\n      \"{fact['sentence']}\"")
