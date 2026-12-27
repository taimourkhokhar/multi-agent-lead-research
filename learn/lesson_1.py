"""Lesson 1: State, Node and Edge, with only the Lead and the Scout.

No AI yet. The Lead follows a simple rule, so you can see the parts of LangGraph alone.
Run it:  .venv\\Scripts\\python -m learn.lesson_1
"""
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from world.web import search


# 1. STATE: the notebook of the team. Every agent can read it. This is all they know.
class Notebook(TypedDict):
    want: int            # how many shops we want
    questions: list[str]  # search words that are not used yet
    shops: list[str]     # names we have found
    next: str            # what the Lead has decided


# 2. NODES: one node is one job. It reads the notebook and returns only what it wants to change.
def lead(book: Notebook) -> dict:
    have, want = len(book["shops"]), book["want"]
    if have >= want:
        decision, why = "finish", "that is enough"
    elif not book["questions"]:
        decision, why = "finish", "there is nothing left to search for"
    else:
        decision, why = "scout", f"{want - have} are still missing"
    print(f"LEAD   {have} of {want} shops, {why}. Next: {decision}")
    return {"next": decision}


def scout(book: Notebook) -> dict:
    question, *rest = book["questions"]
    new = [page["name"] for page in search(question, most=3) if page["name"] not in book["shops"]]
    print(f"SCOUT  searched '{question}' and found {', '.join(new) or 'nothing new'}")
    return {"shops": book["shops"] + new, "questions": rest}


# 3. The DECISION: a conditional edge reads the notebook and says which way to go.
def which_way(book: Notebook) -> Literal["scout", "finish"]:
    return book["next"]


# 4. EDGES: the ways between the nodes. After the Scout we always go back to the Lead. That is the loop.
graph = StateGraph(Notebook)
graph.add_node("lead", lead)
graph.add_node("scout", scout)
graph.add_edge(START, "lead")
graph.add_conditional_edges("lead", which_way, {"scout": "scout", "finish": END})
graph.add_edge("scout", "lead")
team = graph.compile()


if __name__ == "__main__":
    start = {"want": 5, "shops": [], "next": "", "questions": ["shop hiring customer support", "help answering customers", "role orders returns"]}
    result = team.invoke(start)
    print("\nThe notebook at the end:")
    for name in result["shops"]:
        print("  -", name)
