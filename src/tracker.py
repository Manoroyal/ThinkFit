import csv
import time
from pathlib import Path

LOG_PATH = Path("results/runs.csv")
LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

FIELDS = [
    "timestamp", "pipeline", "query_id", "query", "level", "path",
    "confidence", "escalated", "total_latency_ms", "total_cost",
    "input_tokens", "output_tokens", "llm_calls", "answer",
]


class Tracker:
    """Collects every step (LLM call, retrieval, verification...) for ONE query."""

    def __init__(self):
        self.steps = []

    def add_llm(self, label, result):
        """Record a result dict returned by call_llm()."""
        self.steps.append({
            "label": label,
            "model": result["model"],
            "latency_ms": result["latency_ms"],  # original latency, even if cached
            "cost": result["cost"],
            "input_tokens": result["input_tokens"],
            "output_tokens": result["output_tokens"],
            "is_llm": True,
        })

    def add_step(self, label, latency_ms, cost=0.0):
        """Record a non-LLM step such as retrieval or the estimator."""
        self.steps.append({
            "label": label, "model": "", "latency_ms": latency_ms, "cost": cost,
            "input_tokens": 0, "output_tokens": 0, "is_llm": False,
        })

    @property
    def total_latency_ms(self):
        return sum(s["latency_ms"] for s in self.steps)

    @property
    def total_cost(self):
        return sum(s["cost"] for s in self.steps)

    @property
    def path(self):
        return " > ".join(s["label"] for s in self.steps)

    def summary(self):
        return {
            "path": self.path,
            "total_latency_ms": round(self.total_latency_ms),
            "total_cost": round(self.total_cost, 8),
            "input_tokens": sum(s["input_tokens"] for s in self.steps),
            "output_tokens": sum(s["output_tokens"] for s in self.steps),
            "llm_calls": sum(1 for s in self.steps if s["is_llm"]),
        }


def log_run(pipeline, query_id, query, tracker, answer,
            level="", confidence="", escalated=False):
    """Append one finished query to results/runs.csv."""
    row = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "pipeline": pipeline,
        "query_id": query_id,
        "query": query,
        "level": level,
        "confidence": confidence,
        "escalated": escalated,
        "answer": answer.replace("\n", " ")[:3000],
        **tracker.summary(),
    }
    new_file = not LOG_PATH.exists()
    with open(LOG_PATH, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in FIELDS})