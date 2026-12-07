import json
import os
import sqlite3
import sys
import time
from pathlib import Path

# ---- make the script work wherever it lives (project root or static/) ----
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent if HERE.name == "static" else HERE
sys.path.insert(0, str(ROOT))   # so "import config" and "from src..." work
os.chdir(ROOT)                  # so data/, .env etc. resolve from the project root

from flask import Flask, jsonify, request, send_file, send_from_directory

import config
from src.docstore import DocStore
from src.drawing import draw, is_draw_request
from src.pipeline import answer_with, ask
from src.readers import read_file
from src.retriever import Retriever
from src.tracker import Tracker

app = Flask(__name__, static_folder=str(ROOT / "static"), static_url_path="/static")
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0   # always load the latest CSS/JS while developing
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024  # 25 MB uploads
DB_PATH = str(ROOT / "data" / "chats.db")
retriever = Retriever()   # the built-in handbook
docstore = DocStore()     # files the user uploads

MODE_LABELS = {
    "auto": "ThinkFit (auto)",
    "large": "Always large model",
    "rag_large": "Always RAG + large model",
}


# ---------- database ----------

def db():
    con = sqlite3.connect(DB_PATH, timeout=10.0)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    (ROOT / "data").mkdir(exist_ok=True)
    with db() as con:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                created_at REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversation_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                details TEXT,
                created_at REAL NOT NULL);
        """)


# ---------- answering ----------

def summarize(t, mode, extra):
    s = t.summary()
    return {
        "mode": MODE_LABELS[mode],
        "path": s["path"],
        "latency_ms": s["total_latency_ms"],
        "cost": s["total_cost"],
        "calls": s["llm_calls"],
        "tokens": s["input_tokens"] + s["output_tokens"],
        **extra,
    }


def sources_of(hits):
    return [{"source": h["source"], "text": h["text"][:160]} for h in hits]


def recent_history(cid):
    with db() as con:
        rows = con.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? "
            "ORDER BY id DESC LIMIT 4", (cid,)).fetchall()
    return [dict(r) for r in reversed(rows)]


def run(query, mode, history=None):
    if mode == "auto" and is_draw_request(query):
        answer, t = draw(query)
        if answer is None:
            answer = "Sorry, I could not produce a valid drawing this time. Please try rewording the request."
        return answer, summarize(t, mode, {"used_upload": False, "sources": []})
    if mode == "auto":
        out = ask(query, retriever, docstore, history)
        est = out["est"]
        extra = {
            "score": est["score"],
            "high_risk": bool(est["high_risk"]),
            "doc_score": round(est["doc_score"], 1),
            "used_docs": bool(est["needs_docs"]),
            "used_upload": bool(est["from_upload"]),
            "confidence": out["confidence"],
            "escalated": bool(out["escalated"]),
            "budget_hit": bool(out.get("budget_hit")),
            "sources": sources_of(est["hits"]) if est["needs_docs"] else [],
        }
        return out["answer"], summarize(out["tracker"], mode, extra)

    # "large" and "rag_large" modes: uploaded files are always used when present
    t = Tracker()
    hits, ms = [], 0.0
    if mode == "rag_large":
        hits, ms = retriever.search(query, top_k=3)
    use_upload = bool(docstore.texts)
    if use_upload:
        if docstore.chars() <= config.UPLOAD_FULL_CHARS:
            hits = [docstore.full_hit(config.UPLOAD_FULL_CHARS)] + hits
        else:
            u_hits, u_ms = docstore.search(query, top_k=6)
            hits = u_hits + hits
            ms += u_ms
    if hits:
        t.add_step("retrieve", ms)
    answer = answer_with(t, "large", query, hits, upload=use_upload, history=history)
    return answer, summarize(t, mode, {
        "used_upload": use_upload,
        "sources": sources_of(hits),
    })


# ---------- routes ----------

@app.get("/")
def index():
    static_index = ROOT / "static" / "index.html"
    root_index = ROOT / "index.html"
    if static_index.exists():
        return send_from_directory(str(ROOT / "static"), "index.html")
    if root_index.exists():
        return send_file(str(root_index))
    return "index.html not found. Place it in the root or static directory.", 404


@app.get("/api/chats")
def list_chats():
    with db() as con:
        rows = con.execute(
            "SELECT id, title FROM conversations ORDER BY id DESC LIMIT 30"
        ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.post("/api/chats")
def new_chat():
    with db() as con:
        cur = con.execute(
            "INSERT INTO conversations (title, created_at) VALUES (?, ?)",
            ("New chat", time.time())
        )
        cid = cur.lastrowid
    return jsonify({"id": cid})


@app.get("/api/chats/<int:cid>")
def get_chat(cid):
    with db() as con:
        rows = con.execute(
            "SELECT role, content, details FROM messages "
            "WHERE conversation_id=? ORDER BY id", (cid,)
        ).fetchall()
    return jsonify([
        {
            "role": r["role"],
            "content": r["content"],
            "details": json.loads(r["details"]) if r["details"] else None,
        }
        for r in rows
    ])


@app.delete("/api/chats/<int:cid>")
def delete_chat(cid):
    with db() as con:
        con.execute("DELETE FROM messages WHERE conversation_id=?", (cid,))
        con.execute("DELETE FROM conversations WHERE id=?", (cid,))
    return jsonify({"ok": True})


@app.post("/api/chats/<int:cid>/ask")
def ask_route(cid):
    data = request.get_json(silent=True) or {}
    query = (data.get("query") or "").strip()
    mode = data.get("mode", "auto")
    if mode not in MODE_LABELS:
        mode = "auto"
    if not query:
        return jsonify({"error": "Please type a question."}), 400
    try:
            answer, details = run(query, mode, recent_history(cid))
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Something went wrong: {type(e).__name__}: {e}"}), 500
    with db() as con:
        con.execute(
            "INSERT INTO messages (conversation_id, role, content, details, created_at) "
            "VALUES (?, 'user', ?, NULL, ?)", (cid, query, time.time())
        )
        con.execute(
            "INSERT INTO messages (conversation_id, role, content, details, created_at) "
            "VALUES (?, 'assistant', ?, ?, ?)",
            (cid, answer, json.dumps(details), time.time())
        )
        count = con.execute(
            "SELECT COUNT(*) FROM messages WHERE conversation_id=?", (cid,)
        ).fetchone()[0]
        if count <= 2:
            con.execute("UPDATE conversations SET title=? WHERE id=?", (query[:40], cid))

    return jsonify({"answer": answer, "details": details})


@app.post("/api/upload")
def upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "No file received."}), 400
    name = f.filename
    try:
        text = read_file(name, f.read())
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": f"Could not read {name}: {type(e).__name__}: {e}"}), 400
    if not text or not text.strip():
        hint = " Scanned PDF? Upload its pages as images instead." \
            if name.lower().endswith(".pdf") else ""
        return jsonify({"error": f"No readable content in {name}.{hint}"}), 400
    docstore.add(name, text)
    return jsonify({"files": docstore.names()})


@app.errorhandler(413)
def too_large(_e):
    return jsonify({"error": "File is too large (limit 25 MB)."}), 413


@app.get("/api/files")
def files():
    return jsonify(docstore.names())


@app.delete("/api/files")
def clear_files():
    name = request.args.get("name")
    if name:
        docstore.remove(name)
    else:
        docstore.clear()
    return jsonify({"files": docstore.names()})

TRANSCRIBE_PROMPT = (
    "The speaker is using one of these languages: Kannada, Telugu, Tamil, Malayalam, Hindi, "
    "Marathi, Bengali, Gujarati, Punjabi, Odia, Urdu or English (English words may be mixed in). "
    "Step 1: decide which language it is, listening carefully. Kannada, Telugu and Tamil are "
    "easily confused, so pay attention to distinctive words and endings. "
    "Step 2: transcribe exactly what was said, in that language's own script (Kannada script "
    "for Kannada, Telugu script for Telugu, and so on), keeping English words in English "
    "letters. If there is no clear speech, reply with exactly NO_SPEECH. "
    "Otherwise reply in exactly this format:\nLANGUAGE: <language name>\nTRANSCRIPT: <text>"
)


@app.post("/api/transcribe")
def transcribe():
    import re as _re
    f = request.files.get("audio")
    if not f:
        return jsonify({"error": "No audio received."}), 400
    data = f.read()
    if len(data) < 1000:
        return jsonify({"error": "The recording was too short."}), 400
    name = f.filename or "voice.wav"
    errors = []

    # 1) Gemini: tries the newer model first, then the one used for images
    try:
        from google.genai import types
        from src.llm_clients import _gemini
        if _gemini is None:
            raise RuntimeError("GOOGLE_API_KEY is missing.")
        mime = "audio/wav" if name.endswith(".wav") else (f.mimetype or "audio/webm")
        models = [config.MODELS.get("transcribe", {}).get("name"), config.MODELS["vision"]["name"]]
        for model in dict.fromkeys(m for m in models if m):
            try:
                resp = _gemini.models.generate_content(
                    model=model,
                    contents=[types.Part.from_bytes(data=data, mime_type=mime), TRANSCRIBE_PROMPT],
                    config=types.GenerateContentConfig(temperature=0),
                )
            except Exception as e:
                print("gemini transcribe error:", model, e)
                errors.append(f"{model}: {type(e).__name__}: {e}")
                continue
            raw = (resp.text or "").strip()
            if not raw or "NO_SPEECH" in raw.upper()[:20]:
                return jsonify({"error": "No clear speech was detected. Speak a full sentence close to the microphone."}), 400
            m = _re.search(r"LANGUAGE:\s*(.+?)\s*\n+\s*TRANSCRIPT:\s*(.*)", raw, _re.S | _re.I)
            language, text = (m.group(1).strip(), m.group(2).strip()) if m else (None, raw)
            if text:
                return jsonify({"text": text, "language": language, "engine": "gemini"})
    except Exception as e:
        errors.append(f"gemini: {type(e).__name__}: {e}")

    # 2) backup: Whisper large-v3 on Groq
    try:
        from src.llm_clients import _groq
        if _groq is None:
            raise RuntimeError("GROQ_API_KEY is missing.")
        resp = _groq.audio.transcriptions.create(
            file=(name, data), model="whisper-large-v3", response_format="verbose_json")
        text = (resp.text or "").strip()
        if text:
            return jsonify({"text": text, "engine": "whisper",
                            "language": getattr(resp, "language", None)})
    except Exception as e:
        errors.append(f"whisper: {type(e).__name__}: {e}")

    print("transcribe failed:", errors)
    if errors:
        return jsonify({"error": "Could not transcribe: " + " | ".join(errors)}), 500
    return jsonify({"error": "No speech was detected."}), 400

if __name__ == "__main__":
    app.run(port=5000, debug=False)