from src.retriever import Retriever


class DocStore:
    """Holds the text of files the user has uploaded."""

    def __init__(self):
        self.texts = {}
        self._rebuild()

    def _rebuild(self):
        self.retriever = Retriever(docs_dir=None)
        for name, text in self.texts.items():
            self.retriever.add_text(text, source=name)

    def add(self, name, text):
        self.texts[name] = text
        self._rebuild()

    def clear(self):
        self.texts = {}
        self._rebuild()
    def remove(self, name):
        self.texts.pop(name, None)
        self._rebuild()

    def names(self):
        return list(self.texts)

    def chars(self):
        return sum(len(t) for t in self.texts.values())

    def search(self, query, top_k=6):
        return self.retriever.search(query, top_k=top_k)

    def full_hit(self, max_chars):
        text = "\n\n".join(f"[{n}]\n{t}" for n, t in self.texts.items())
        return {"source": ", ".join(self.texts), "text": text[:max_chars], "score": 10.0}