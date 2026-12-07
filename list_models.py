from src.llm_clients import _groq, _gemini

print("GROQ MODELS:")
for m in sorted(_groq.models.list().data, key=lambda x: x.id):
    print("  ", m.id)

print("\nGEMINI MODELS:")
for m in _gemini.models.list():
    print("  ", m.name.replace("models/", ""))