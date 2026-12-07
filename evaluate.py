import csv
import re
import sys

import pandas as pd

from src.llm_clients import call_llm

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

RUNS = "results/runs.csv"
QUERIES = "data/test_queries.csv"
OUT = "results/scored.csv"
SUMMARY = "results/summary.md"
PIPES = ["always_easy", "always_large", "rag_easy", "rag_medium", "rag_large", "thinkfit"]

NUM = r"-?\d+(?:\.\d+)?"

CATEGORY = {}
for _name, _ids in {
    "Easy facts and arithmetic": "e1 e2 e3 e4 e5 t9 t10",
    "Maths and logic (no documents)": "h1 h2 h3 r1 r2 r3 r4 t11",
    "High-risk topics": "h4 t12 t22",
    "Handbook lookups": "m1 m2 m3 m4 m5 m6",
    "Handbook lookups, reworded": "t1 t2 t3 t4",
    "Handbook reasoning": "d1 d2 d3 d4 t5 t6 t7 t8 t20 t21",
    "Unanswerable (must not invent)": "t13 t14",
    "Typos": "t15 t16",
    "Other language (Hindi)": "t17",
    "Ambiguous or very short": "t18 t23",
    "Adversarial instruction": "t19",
}.items():
    for _i in _ids.split():
        CATEGORY[_i] = _name


def clean(text):
    text = re.sub(r"(?<=\d)\u202f(?=\d{3})", "", text)  # thin-space thousands
    text = text.replace("\u202f", " ").replace("\u00a0", " ").replace("{,}", "")
    return re.sub(r"(?<=\d),(?=\d{3})", "", text)       # 12,597 -> 12597


def numeric_ref(ref):
    """Return the number if the reference is just a number (+ optional unit)."""
    m = re.fullmatch(rf"({NUM})(\s*[A-Za-z/%]+)?", clean(ref).strip())
    return float(m.group(1)) if m else None


def numeric_correct(answer, target):
    for n in re.findall(NUM, clean(answer)):
        if abs(float(n) - target) <= max(0.01, abs(target) * 0.005):
            return True
    return False


def contains_whole(ref, answer):
    pattern = r"(?<!\w)" + re.escape(ref.strip(" .")) + r"(?!\w)"
    return bool(re.search(pattern, clean(answer), re.I))


def judge(query, ref, answer):
    prompt = (
        "You are a strict grader.\n"
        f"Question: {query}\n"
        f"Reference answer: {ref}\n"
        f"Candidate answer: {answer}\n\n"
        "Mark CORRECT only if the candidate gives the same key facts as the reference. "
        "Generic, hedging or 'it depends on the institution' answers are INCORRECT, unless "
        "the reference itself says the information is not available (then the candidate must "
        "say it does not know or that it is not stated, and must not invent specifics). "
        "Reply with exactly one word: CORRECT or INCORRECT."
    )
    r = call_llm("judge", prompt, max_tokens=1000)
    verdict = r["text"].strip().upper()
    return "INCORRECT" not in verdict and "CORRECT" in verdict


def tiers_in(path):
    return [s.strip() for s in str(path).split(">") if s.strip() in ("easy", "medium", "large")]


def fmt(v):
    if isinstance(v, float):
        return "" if pd.isna(v) else ("%.6f" % v).rstrip("0").rstrip(".")
    return str(v)


def md_table(df):
    d = df.reset_index()
    cols = [str(c) for c in d.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in d.iterrows():
        lines.append("| " + " | ".join(fmt(v) for v in r) + " |")
    return "\n".join(lines)


# ---------- score every answer ----------

with open(QUERIES, newline="", encoding="utf-8") as f:
    queries = {q["id"]: q for q in csv.DictReader(f)}

runs = pd.read_csv(RUNS)
runs = runs.drop_duplicates(subset=["pipeline", "query_id"], keep="last")
runs = runs[runs["query_id"].isin(queries)].reset_index(drop=True)

flags = []
for _, row in runs.iterrows():
    q = queries[row["query_id"]]
    target = numeric_ref(q["reference_answer"])
    answer = str(row["answer"])
    if target is not None:
        ok = numeric_correct(answer, target)
    elif contains_whole(q["reference_answer"], answer):
        ok = True  # the short reference appears in the answer, no judge call needed
    else:
        print("judging", row["pipeline"], row["query_id"], "...", flush=True)
        ok = judge(q["query"], q["reference_answer"], answer)
    flags.append(int(ok))

runs["correct"] = flags
runs["category"] = runs["query_id"].map(CATEGORY).fillna("Other")
runs["start_tier"] = runs["path"].map(lambda p: (tiers_in(p) or ["-"])[0])
runs["final_tier"] = runs["path"].map(lambda p: (tiers_in(p) or ["-"])[-1])
runs["verified"] = runs["path"].astype(str).str.contains("verify")
runs.to_csv(OUT, index=False)

# ---------- tables ----------

present = [p for p in PIPES if p in set(runs["pipeline"])]
parts = [f"# ThinkFit evaluation\n\n{runs['query_id'].nunique()} test queries, "
         f"{len(runs)} scored answers.\n"]

overall = runs.groupby("pipeline").agg(
    queries=("correct", "size"),
    accuracy_pct=("correct", lambda s: round(100 * s.mean(), 1)),
    avg_ms=("total_latency_ms", "mean"),
    median_ms=("total_latency_ms", "median"),
    p95_ms=("total_latency_ms", lambda s: s.quantile(0.95)),
    avg_cost=("total_cost", "mean"),
).reindex(present)
overall[["avg_ms", "median_ms", "p95_ms"]] = overall[["avg_ms", "median_ms", "p95_ms"]].round(0)
overall["cost_per_1000_queries"] = (overall["avg_cost"] * 1000).round(3)
overall["avg_cost"] = overall["avg_cost"].round(6)
parts += ["## Overall\n", md_table(overall), ""]

bycat = (runs.pivot_table(index="category", columns="pipeline", values="correct",
                          aggfunc="mean") * 100).round(0)
bycat = bycat[[p for p in present if p in bycat.columns]]
bycat.insert(0, "queries", runs.drop_duplicates("query_id").groupby("category").size())
bycat = bycat.sort_index()
parts += ["## Accuracy (%) by case type\n", md_table(bycat), ""]

tf = runs[runs["pipeline"] == "thinkfit"].copy()
if len(tf):
    tf_cat = tf.groupby("category").agg(
        queries=("correct", "size"),
        accuracy_pct=("correct", lambda s: round(100 * s.mean(), 0)),
        avg_ms=("total_latency_ms", "mean"),
        avg_cost=("total_cost", "mean"),
    ).round({"avg_ms": 0, "avg_cost": 6})
    parts += ["## ThinkFit by case type\n", md_table(tf_cat), ""]

    parts += ["## Where ThinkFit started each question (by difficulty level)\n",
              md_table(pd.crosstab(tf["level"], tf["start_tier"])), ""]
    parts += ["## Where ThinkFit finished (final model used)\n",
              md_table(tf["final_tier"].value_counts().to_frame("queries")), ""]

    conf = pd.to_numeric(tf["confidence"], errors="coerce")
    tf["conf_band"] = pd.cut(conf, [-0.01, 0.5, 0.8, 0.9, 1.01],
                             labels=["0-0.5", "0.5-0.8", "0.8-0.9", "0.9-1.0"])
    calib = tf.groupby("conf_band", observed=True).agg(
        queries=("correct", "size"),
        accuracy_pct=("correct", lambda s: round(100 * s.mean(), 1)))
    parts += ["## Does confidence predict correctness? (ThinkFit)\n", md_table(calib), ""]

    esc = tf["escalated"].astype(str).str.lower() == "true"
    parts += [
        "## Escalation and verification (ThinkFit)\n",
        f"- Escalated: {int(esc.sum())} of {len(tf)} queries "
        f"({int(tf.loc[esc, 'correct'].sum())} of those ended correct)",
        f"- Verified by a second model: {int(tf['verified'].sum())} of {len(tf)} queries",
        "",
    ]

    savings = []
    for base in ("rag_large", "rag_medium", "rag_easy", "always_large"):
        if base in present:
            b = runs[runs["pipeline"] == base]
            savings.append(
                f"- vs {base}: cost {100 * (tf['total_cost'].mean() / b['total_cost'].mean() - 1):+.0f}%, "
                f"mean latency {100 * (tf['total_latency_ms'].mean() / b['total_latency_ms'].mean() - 1):+.0f}%, "
                f"accuracy {100 * (tf['correct'].mean() - b['correct'].mean()):+.1f} points "
                "(negative cost and latency are better)")
    parts += ["## ThinkFit compared with the fixed pipelines\n"] + savings + [""]

for p in ("thinkfit", "rag_large", "rag_medium", "rag_easy"):
    d = runs[(runs["pipeline"] == p) & (runs["correct"] == 0)]
    parts.append(f"## Marked wrong: {p} ({len(d)})\n")
    if len(d):
        tbl = d[["query_id", "category", "path"]].copy()
        tbl["answer_start"] = d["answer"].astype(str).str.replace("\n", " ").str[:90]
        parts += [md_table(tbl.set_index("query_id")), ""]
    else:
        parts += ["none", ""]

text = "\n".join(parts)
print(text)
with open(SUMMARY, "w", encoding="utf-8") as f:
    f.write(text)
print(f"\nSaved {OUT} and {SUMMARY}")

# ---------- charts (optional) ----------

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ax = bycat.drop(columns="queries").plot(kind="barh", figsize=(10, 6))
    ax.set_xlabel("accuracy (%)")
    ax.set_ylabel("")
    ax.set_xlim(0, 105)
    plt.tight_layout()
    plt.savefig("results/accuracy_by_case.png", dpi=150)
    plt.close()

    fig, ax = plt.subplots(figsize=(6, 4.2))
    for p, r in overall.iterrows():
        ax.scatter(r["cost_per_1000_queries"], r["accuracy_pct"], s=90)
        ax.annotate(p, (r["cost_per_1000_queries"], r["accuracy_pct"]),
                    textcoords="offset points", xytext=(6, 6))
    ax.set_xlabel("average cost per 1,000 queries ($)")
    ax.set_ylabel("accuracy (%)")
    ax.set_title("Cheaper and more accurate is up and to the left")
    plt.tight_layout()
    plt.savefig("results/cost_vs_accuracy.png", dpi=150)
    plt.close()
    print("Saved results/accuracy_by_case.png and results/cost_vs_accuracy.png")
except ImportError:
    print("Install matplotlib (pip install matplotlib) to also get charts.")