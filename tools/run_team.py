"""Shows a whole run in the terminal.  python -m tools.run_team ["another goal"] [--real] [--fresh]"""
import sys
import time

from langgraph.checkpoint.memory import InMemorySaver

from app import ai
from app.team import KNOWN, build, new_run

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
goal = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
meter = ai.Meter(fresh="--fresh" in sys.argv)
ai.meter.set(meter)
begin = time.time()
team, config = build(InMemorySaver()), {"configurable": {"thread_id": "terminal"}, "run_name": "The whole team"}
for step in team.stream(new_run(goal or KNOWN["goal"], 2 if "--real" in sys.argv else 3, "real" if "--real" in sys.argv else "demo"), config, stream_mode="updates"):
    for name, change in step.items():
        for e in change["log"] if name != "__interrupt__" else []:
            head = f"{time.time() - begin:5.1f} s  {e['who'].upper():7}"
            if e["who"] == "lead":
                print(f"\n{head} {e['say']}\n                 -> {e['next']} {e.get('search_for', '')} {', '.join(e['shops'])}{'  (corrected by code)' if e.get('corrected') else ''}")
            elif e["who"] == "scout":
                print(f"{head} '{e['searched']}' brings {', '.join(e['new']) or 'nothing new'}")
            elif e["who"] == "reader":
                print(f"{head} {e['shop']}: {e['problem'] or str(len(e['opened'])) + ' pages'}")
                for f in e["facts"]:
                    print(f"                 [{f['kind']}] {f['sentence']}")
                for f in e["thrown_away"]:
                    print(f"                 THROWN AWAY {f['sentence']}")
            elif e["who"] == "critic":
                print(f"{head} {e['shop']}: {e['verdict'].upper()}, {e['why']}  {e['sentence']} {e['second_sentence']}")
            elif e["who"] == "writer":
                print(f"{head} {e['shop']} ({e['by']})\n                 {e['subject']}\n                 " + e["body"].replace("\n", "\n                 "))
print(f"\nStopped after {time.time() - begin:.0f} s and {meter.requests} new AI requests. Now it waits for you.")
