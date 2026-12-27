"""Reads and judges all 14 shops and compares with the right answers.  python -m tools.evaluate [--fresh] [--langsmith]"""
import sys
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context

from app import ai
from app.critic import judge
from app.reader import read_shop
from app.team import KNOWN
from world.web import SHOPS

RIGHT = {True: "take", False: "drop", "ask": "ask"}


def one(shop: str) -> dict:
    report = read_shop(shop, KNOWN["goal"])
    if report.problem:
        verdict = {"verdict": "drop", "why": report.problem, "sentence": ""}
    else:
        verdict = judge(shop, SHOPS[shop]["name"], report.facts, KNOWN["goal"], KNOWN["we_sell"], KNOWN["today"], KNOWN["customers"]).model_dump()
    want = RIGHT[KNOWN["shops"][shop]["take"]]
    return {"shop": shop, "want": want, "got": verdict["verdict"], "why": verdict["why"], "sentence": verdict["sentence"], "facts": len(report.facts), "thrown_away": len(report.thrown_away)}


def evaluate(fresh: bool = False) -> tuple[list[dict], int]:
    meter = ai.Meter(fresh=fresh)
    ai.meter.set(meter)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(copy_context().run, one, shop) for shop in KNOWN["shops"]]
        return [job.result() for job in jobs], meter.requests


def to_langsmith() -> str:
    """Shows the same test in LangSmith, as a dataset with an experiment."""
    from langsmith import Client
    client, name = Client(), "Footnote, 14 shops"
    if not client.has_dataset(dataset_name=name):
        data = client.create_dataset(name, description="Invented shops with the right decision: take, drop or ask")
        client.create_examples(dataset_id=data.id, examples=[{"inputs": {"shop": shop}, "outputs": {"verdict": RIGHT[a["take"]], "why": a["why"]}} for shop, a in KNOWN["shops"].items()])

    def right(outputs: dict, reference_outputs: dict) -> bool:
        return outputs["got"] == reference_outputs["verdict"]
    return client.evaluate(lambda inputs: one(inputs["shop"]), data=name, evaluators=[right], experiment_prefix="team", max_concurrency=3).experiment_name


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    rows, requests = evaluate("--fresh" in sys.argv)
    for r in rows:
        print(f"{'ok   ' if r['want'] == r['got'] else 'WRONG'} {r['shop']:24} want {r['want']:5} got {r['got']:5} {r['why']}  {r['sentence']}")
    right = sum(r["want"] == r["got"] for r in rows)
    print(f"\n{right} of {len(rows)} right. {sum(r['facts'] for r in rows)} facts with a proof, {sum(r['thrown_away'] for r in rows)} thrown away. {requests} new AI requests.")
    if "--langsmith" in sys.argv:
        print("In LangSmith:", to_langsmith())
