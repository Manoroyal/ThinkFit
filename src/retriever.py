import math
import re
import time
from collections import Counter
from pathlib import Path

DOCS_DIR = Path("data/docs")
K1, B = 1.5, 0.75

STOP = set(
    "a an the of to in is are was were be been for on at by with and or as it its "
    "this that these those from what how when which who do does did can may must "
    "should will would about after before if then than so such".split()
)


def stem(w):
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def tokenize(text):
    return [stem(w) for w in re.findall(r"\w+", text.lower()) if w not in STOP]


def split_chunks(text, source, max_words=120, overlap=20):
    chunks = []
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block:
            continue
        words = block.split()
        if len(words) <= max_words:
            chunks.append({"source": source, "text": block})
        else:
            step = max_words - overlap
            for i in range(0, len(words), step):
                chunks.append({"source": source, "text": " ".join(words[i:i + max_words])})
                if i + max_words >= len(words):
                    break
    return chunks


class Retriever:
    """Keyword (BM25) search over text files in data/docs."""

    def __init__(self, docs_dir=DOCS_DIR):
        self.chunks = []
        if docs_dir is not None:
            for p in sorted(Path(docs_dir).glob("*.txt")):
                self.chunks += split_chunks(p.read_text(encoding="utf-8"), p.name)
        self._build()

    def add_text(self, text, source="upload"):
        """Add extra text (for example an uploaded file) and rebuild the index."""
        self.chunks += split_chunks(text, source)
        self._build()

    def _build(self):
        self.tokens = [tokenize(c["text"]) for c in self.chunks]
        self.df = Counter()
        for toks in self.tokens:
            self.df.update(set(toks))
        self.avgdl = sum(len(t) for t in self.tokens) / max(len(self.tokens), 1)

    def search(self, query, top_k=3):
        """Return (hits, latency_ms). Each hit has score, source, text."""
        start = time.perf_counter()
        n = len(self.chunks)
        q_terms = set(tokenize(query))
        scores = []
        for toks in self.tokens:
            tf = Counter(toks)
            dl = len(toks)
            s = 0.0
            for term in q_terms:
                if term not in tf:
                    continue
                df = self.df[term]
                idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
                s += idf * tf[term] * (K1 + 1) / (tf[term] + K1 * (1 - B + B * dl / self.avgdl))
            scores.append(s)
        order = sorted(range(n), key=lambda i: scores[i], reverse=True)[:top_k]
        hits = [{"score": round(scores[i], 3), **self.chunks[i]} for i in order if scores[i] > 0]
        return hits, (time.perf_counter() - start) * 1000