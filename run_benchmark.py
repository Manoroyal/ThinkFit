import time
from collections import Counter

import pandas as pd

from baselines import load_queries
from src import tracker as tr
from src.pipeline import ask
from src.retriever import Retriever

# remove old thinkfit rows so reruns replace them instead of duplicating
if tr.LOG_PATH.exists():
    df = pd.read_csv(tr.LOG_PATH)
    df[df["pipeline"] != "thinkfit"].to_csv(tr.LOG_PATH, index=False)

retriever = Retriever()
tiers, escalations = Counter(), 0

for q in load_queries():
    out = ask(q["query"], retriever)
    t = out["tracker"]
    tr.log_run("thinkfit", q["id"], q["query"], t, out["answer"], level=q["level"],
               confidence=out["confidence"], escalated=out["escalated"])
    tiers[out["tier"]] += 1
    escalations += out["escalated"]
    est = out["est"]
    print(f"{q['id']:>3} lvl={q['level']:<8} doc={est['doc_score']:5.1f} score={est['score']} "
          f"final={out['tier']:<6} conf={out['confidence']:.2f} esc={str(out['escalated']):<5} "
          f"{t.total_latency_ms:6.0f} ms ${t.total_cost:.6f}")
    time.sleep(1)
    

print("\nFinal tier used:", dict(tiers), "| escalated:", escalations, "of", sum(tiers.values()))
print("Now run: python evaluate.py")