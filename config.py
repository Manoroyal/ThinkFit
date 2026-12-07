import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")

# One tier = one provider + one model. Change names here only.
# Free model names change often: check each console's model list.
MODELS = {

    "easy": {"provider": "groq", "name": "qwen/qwen3.8-27b"},
    "medium": {"provider": "groq",   "name": "openai/gpt-oss-20b"},
    "large":  {"provider": "groq",   "name": "openai/gpt-oss-120b"},
    "judge":  {"provider": "groq", "name": "openai/gpt-oss-20b"},
    "verifier": {"provider": "groq", "name": "qwen/qwen3.8-27b"},
    "vision": {"provider": "gemini", "name": "gemini-3.5-flash-lite"},
    "transcribe": {"provider": "gemini", "name": "gemini-3.8-flash"},
}

# Reference prices in USD per 1M tokens (input, output).
# You use free tiers, so these are *equivalent paid prices* used only to
# compare cost between pipelines. Edit them to match any price list you like.
PRICE_PER_M = {
    "easy":   {"in": 0.10,  "out": 0.40},
    "medium": {"in": 0.075, "out": 0.30},
    "large":  {"in": 0.15,  "out": 0.60},
    "judge":  {"in": 0.30,  "out": 2.50},
    "verifier": {"in": 0.10, "out": 0.40},
    "vision": {"in": 0.10, "out": 0.40},
}

MAX_RETRIES = 6
# ThinkFit routing settings
DOC_THRESHOLD = 4.0    # retriever score needed to treat a query as "about the documents"
CONF_THRESHOLD = 0.70  # stop when confidence reaches this
MAX_ATTEMPTS = 3       # budget: maximum tries per query
DOC_STRONG = 8.0  # retrieval score at which a document match is trusted without verification
ATTACH_THRESHOLD = 1.5  # retrieval score needed to use a chat's attached files
UPLOAD_THRESHOLD = 1.0       # search score at which a question counts as being about an uploaded file
UPLOAD_FULL_CHARS = 16000    # uploads up to this size are sent whole instead of in chunks
TIME_BUDGET_MS = 8000   # stop escalating once a query has used this much time
COST_BUDGET = 0.002     # ...or this much cost (USD at the reference prices)