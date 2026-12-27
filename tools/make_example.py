"""Saves one run as web/example.json. The open demo plays it, so visitors cost no AI requests.  python -m tools.make_example"""
import json
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from app import ai
from app.team import build, new_run

meter = ai.Meter()
ai.meter.set(meter)
run, log = new_run(), []
config = {"configurable": {"thread_id": "example"}, "run_name": "The example run"}
for step in build(InMemorySaver()).stream(run, config, stream_mode="updates"):
    for name, change in step.items():
        if name != "__interrupt__":
            log += change["log"]
log.sort(key=lambda e: 0)  # keep the order in which the work was finished
Path(__file__).parent.parent.joinpath("web", "example.json").write_text(json.dumps({"goal": run["goal"], "want": run["want"], "today": run["today"], "log": log}, ensure_ascii=False, indent=1), encoding="utf-8")
print(len(log), "steps saved,", meter.requests, "new requests")
