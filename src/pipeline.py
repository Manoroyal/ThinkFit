import re

import config
from src.llm_clients import call_llm
from src.tracker import Tracker

SYSTEM = "Answer accurately and concisely."
RAG_SYSTEM = (
    "Answer accurately and concisely. Use the context below when it is relevant "
    "to the question and ignore it otherwise. If the question is about the "
    "institution's rules and the context does not contain the answer, say you "
    "do not know instead of guessing."
)
DOC_SYSTEM = (
    "The user has provided one or more documents. Base your answer on them. "
    "You may add general knowledge or advice when the user asks for suggestions, "
    "but do not invent facts about the documents. If something is not in the "
    "documents, say so."
)
LADDER = ["easy", "medium", "large"]

HIGH_RISK = re.compile(
    r"\b(antibiotic\w*|prescri\w*|dose|dosage|medic\w*|symptom\w*|diagnos\w*|"
    r"legal|lawsuit|tax|loan|invest\w*|insurance|surgery|poison\w*|"
    r"ibuprofen|paracetamol|aspirin|tablet\w*|pills?|painkiller\w*|overdose|allerg\w*|"
    r"pregnan\w*|doctor|hospital|vaccin\w*|infection|diabet\w*|"
    r"landlord|evict\w*|lawyer|attorney|court|custody|divorce|police|arrest\w*|"
    r"mortgage|crypto\w*|bankrupt\w*|debt)\b", re.I)
REASONING = re.compile(
    r"\b(calculate|compute|how many|how much|sum|total|average|percent\w*|"
    r"compound\w*|interest|ratio|probability|refund|waiver)\b", re.I)
HEDGE = re.compile(
    r"(i do not know|i don't know|not sure|cannot determine|can't determine|"
    r"unable to|need more information|additional information|please provide|"
    r"please specify|varies by|information needed|not enough information|"
    r"i'm sorry|i am sorry|i'm afraid|i am afraid|"
    r"don't have access|do not have access|no single universal|no universal|"
    r"varies significantly|varies widely|"
    r"which (institute|institution|university|hostel|college|school)|"
    r"referring to|could you let me know|could you tell me|could you clarify|"
    r"please clarify|more context)", re.I)

def with_history(query, history):
    """Prefix the last few messages so follow-up questions make sense."""
    if not history:
        return query
    lines = []
    for m in history[-4:]:
        who = "User" if m["role"] == "user" else "Assistant"
        lines.append(f"{who}: {m['content'][:600]}")
    return "Conversation so far:\n" + "\n".join(lines) + f"\n\nCurrent question: {query}"


# ---------- 1. Complexity estimator (rules, no model call) ----------

def estimate(query, retriever, docstore=None, search_query=None):
    sq = search_query or query
    hits, ms = retriever.search(sq, top_k=3)
    doc_score = hits[0]["score"] if hits else 0.0
    needs_docs = doc_score >= config.DOC_THRESHOLD
    from_upload = False

    # files the user attached stay in context for every question
    if docstore is not None and docstore.texts:
        handbook_hits = ([dict(h, text="[handbook] " + h["text"]) for h in hits]
                         if needs_docs else [])
        up_hits, up_ms = docstore.search(sq, top_k=6)
        ms += up_ms
        from_upload = True
        needs_docs = True
        if docstore.chars() <= config.UPLOAD_FULL_CHARS or not up_hits:
            hits = [docstore.full_hit(config.UPLOAD_FULL_CHARS)] + handbook_hits
            doc_score = 10.0
        else:
            hits = up_hits + handbook_hits
            doc_score = up_hits[0]["score"]

    numbers = len(re.findall(r"\d+(?:\.\d+)?", query))
    high_risk = bool(HIGH_RISK.search(query))

    score = 1
    if len(query.split()) > 25:
        score += 1
    if numbers >= 3:
        score += 1
    if REASONING.search(query):
        score += 1
    if needs_docs and numbers >= 1:
        score += 1  # rules plus a calculation
    if high_risk:
        score = max(score, 4)
    return {"score": min(score, 5), "needs_docs": needs_docs, "high_risk": high_risk,
            "doc_score": doc_score, "hits": hits, "ms": ms, "from_upload": from_upload}


# ---------- 2. Router (decides the starting path) ----------

def route(est):
    if est["high_risk"] or est["score"] >= 4:
        return "large"
    if est["needs_docs"] or est["score"] == 3:
        return "medium"
    return "easy"


# ---------- 3. Execution ----------

def answer_with(t, tier, query, hits, upload=False, history=None):
    question = with_history(query, history)
    if hits and upload:
        context = "\n\n".join(h["text"] for h in hits)
        prompt = f"Documents provided by the user:\n{context}\n\nUser request: {question}"
        system = DOC_SYSTEM
    elif hits:
        context = "\n\n".join(h["text"] for h in hits)
        prompt, system = f"Context:\n{context}\n\nQuestion: {question}", RAG_SYSTEM
    else:
        prompt, system = question, SYSTEM
    r = call_llm(tier, prompt, system=system, max_tokens=2000 if upload else 1000)
    t.add_llm(tier, r)
    return r["text"]


def verify(t, query, answer, hits):
    context = "\n\n".join(h["text"] for h in hits) if hits else "(none)"
    prompt = (
        "You are a strict fact checker.\n"
        f"Context:\n{context}\n\nQuestion: {query}\n\nProposed answer: {answer}\n\n"
        "Score from 0 to 10 how likely the proposed answer is correct and, where "
        "context is given, supported by it. Reply with only the number."
    )
    r = call_llm("verifier", prompt, max_tokens=1000)
    t.add_llm("verify", r)
    m = re.search(r"\b(10|\d)\b", r["text"])
    return int(m.group(1)) / 10 if m else 0.5


# ---------- 4. Confidence ----------

def confidence(answer, hits, verifier, upload=False):
    if HEDGE.search(answer.replace("\u2019", "'")):
        return 0.15  # the model itself is unsure
    conf = 0.85
    if hits and not upload:  # how strongly the documents match the question
        conf = 0.5 + 0.5 * min(hits[0]["score"] / 10.0, 1.0)
    if verifier is not None:
        conf = 0.5 * conf + 0.5 * verifier
    return round(conf, 3)


# ---------- 5. Escalation / termination ----------

def needs_verification(est, attempt):
    if attempt > 0 or est["high_risk"] or est["score"] >= 4:
        return True
    return est["needs_docs"] and est["doc_score"] < config.DOC_STRONG


def ask(query, retriever, docstore=None, history=None):
    t = Tracker()

    # short follow-ups ("what about second year?") search with the previous question too
    search_q = None
    if history and len(query.split()) < 8:
        prev = [m["content"] for m in history if m["role"] == "user"]
        if prev:
            search_q = prev[-1] + " " + query

    est = estimate(query, retriever, docstore, search_q)
    t.add_step("estimate", est["ms"])
    upload = est["from_upload"]

    tier = route(est)
    if history and tier == "easy" and len(query.split()) < 8:
        tier = "medium"  # short follow-ups need the conversation, so use a stronger model
    top_k = 3
    hits = est["hits"] if est["needs_docs"] else []
    best, escalated, budget_hit, forced_docs = None, False, False, False

    for attempt in range(config.MAX_ATTEMPTS):
        text = answer_with(t, tier, query, hits, upload, history)
        v = None
        if tier != "easy" and needs_verification(est, attempt):
            v = verify(t, query, text, hits)
        conf = confidence(text, hits, v, upload)
        if forced_docs and conf > 0.2:
            conf = max(conf, config.CONF_THRESHOLD)  # grounded retry: accept a non-hedging answer
        if forced_docs:
            # the grounded retry replaces the ungrounded first guess, even when it
            # honestly says the documents do not cover the question
            best = {"answer": text, "confidence": conf, "tier": tier}
        elif best is None or conf > best["confidence"]:
            best = {"answer": text, "confidence": conf, "tier": tier}
        if conf >= config.CONF_THRESHOLD:
            break  # good enough: stop
        if forced_docs:
            break  # even with the documents it still hedges: stop
        if t.total_latency_ms >= config.TIME_BUDGET_MS or t.total_cost >= config.COST_BUDGET:
            budget_hit = True
            break  # budget used up: stop with the best answer so far

        # doubt without documents: look in the documents before escalating further
        if not hits and est["hits"]:
            forced_docs = True
            escalated = True
            hits = est["hits"]
            t.add_step("retrieve_on_doubt", 0)
            if tier == "easy":
                tier = "medium"
            continue

        next_tier = LADDER[min(LADDER.index(tier) + 1, len(LADDER) - 1)]
        can_widen = est["needs_docs"] and top_k < 6 and not upload
        if next_tier == tier and not can_widen:
            break  # nothing left to try: stop with the best answer
        escalated = True
        t.add_step("escalate", 0)
        tier = next_tier
        if can_widen:
            top_k = 6
            hits, ms = retriever.search(query, top_k=top_k)
            t.add_step("retrieve_more", ms)

    return {"answer": best["answer"], "confidence": best["confidence"],
            "tier": best["tier"], "escalated": escalated, "budget_hit": budget_hit,
            "tracker": t, "est": est}