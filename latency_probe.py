import statistics
import sys

from src.llm_clients import call_llm

PROMPT = "Explain in one short paragraph why the sky is blue."
RUNS = 5
tiers = sys.argv[1:] or ["easy", "medium", "large"]

for tier in tiers:
    times, costs = [], []
    for i in range(RUNS):
        r = call_llm(tier, PROMPT + f" (run {i})", max_tokens=1000, use_cache=False)
        times.append(r["latency_ms"])
        costs.append(r["cost"])
    print(f"{tier:7s} {r['model']:26s} median {statistics.median(times):6.0f} ms | "
          f"min {min(times)} | max {max(times)} | avg cost ${statistics.mean(costs):.6f}")
    print("   sample:", r["text"].strip()[:80].replace("\n", " "))