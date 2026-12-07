import csv
import sys
import time

from src.llm_clients import call_llm
from src.retriever import Retriever
from src import tracker as tr

SYSTEM = "Answer accurately and concisely."
RAG_SYSTEM = (
    "Answer accurately and concisely. Use the context below when it is relevant "
    "to the question and ignore it otherwise. If the question is about the "
    "institution's rules and the context does not contain the answer, say you "
    "do not know instead of guessing."
)
MAX_TOKENS = 1000  # reasoning models need room to think before answering


def load_queries(path="data/test_queries.csv"):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    bad = [r.get("id") for r in rows
           if any(r.get(k) in (None, "") for k in ("id", "query", "level", "reference_answer"))]
    if bad:
        raise SystemExit(f"test_queries.csv has incomplete rows: {bad}. Fix those lines first.")
    return rows

def show(name, q, t, text):
    print(f"[{name}] {q['id']:>3} {t.total_latency_ms:6.0f} ms  "
          f"${t.total_cost:.6f}  {text.strip()[:60]!r}")


def run_fixed(name, tier, queries):
    for q in queries:
        t = tr.Tracker()
        r = call_llm(tier, q["query"], system=SYSTEM, max_tokens=MAX_TOKENS)
        t.add_llm(tier, r)
        tr.log_run(name, q["id"], q["query"], t, r["text"], level=q["level"])
        show(name, q, t, r["text"])
        if not r["cached"]:
            time.sleep(1)  # be gentle with free-tier rate limits


def run_rag(name, tier, queries, retriever, top_k=3):
    for q in queries:
        t = tr.Tracker()
        hits, ms = retriever.search(q["query"], top_k=top_k)
        t.add_step("retrieve", ms)
        context = "\n\n".join(h["text"] for h in hits) or "(no matching documents)"
        prompt = f"Context:\n{context}\n\nQuestion: {q['query']}"
        r = call_llm(tier, prompt, system=RAG_SYSTEM, max_tokens=MAX_TOKENS)
        t.add_llm(tier, r)
        tr.log_run(name, q["id"], q["query"], t, r["text"], level=q["level"])
        show(name, q, t, r["text"])
        if not r["cached"]:
            time.sleep(1)


if __name__ == "__main__":
    if "--fresh" in sys.argv and tr.LOG_PATH.exists():
        tr.LOG_PATH.unlink()  # start a clean results file

    queries = load_queries()
    retriever = Retriever()
    run_fixed("always_large", "large", queries)
    run_fixed("always_easy", "easy", queries)
    run_rag("rag_large", "large", queries, retriever)
    run_rag("rag_medium", "medium", queries, retriever)   # new
    run_rag("rag_easy", "easy", queries, retriever)       # new
    print("\nDone. Results in results/runs.csv")