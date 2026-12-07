# ThinkFit – Adaptive AI Reasoning System

**Right-sized reasoning for every question.**

ThinkFit is an adaptive AI-powered question-answering system that dynamically selects the appropriate language model based on question complexity, document relevance, confidence, and response requirements.

Instead of using an expensive, powerful model for every query, ThinkFit follows an intelligent routing strategy: simple questions are handled by smaller models, while complex, document-dependent, or high-risk questions are escalated to more capable models.

The system also integrates Retrieval-Augmented Generation (RAG), confidence estimation, model verification, and cost-aware execution to improve answer quality while managing latency and API costs.

## Key Features

- **Adaptive LLM Routing:** Automatically evaluates question complexity and selects an appropriate model tier (Easy, Medium, or Large).
- **RAG Integration:** Retrieves relevant information from a built-in knowledge base using BM25-based document retrieval.
- **Document Intelligence:** Upload and ask questions about PDF, DOCX, PPTX, Excel, CSV, text, JSON, and image files.
- **Confidence Estimation:** Evaluates answer confidence using uncertainty detection, retrieval relevance, and verification scores.
- **Automatic Model Escalation:** Escalates questions to stronger models when confidence is below the required threshold.
- **Answer Verification:** Uses a separate verification model to evaluate the reliability of generated answers.
- **Cost and Latency Tracking:** Tracks API usage, token consumption, execution time, and estimated model costs.
- **Voice Input:** Supports voice-based questions with multilingual transcription using Gemini and Groq Whisper as a fallback.
- **Conversation Management:** Stores chat history and supports multiple conversations using SQLite.
- **AI Drawing Support:** Includes a drawing-generation pipeline for supported drawing requests.

## System Architecture

ThinkFit follows an adaptive multi-stage processing pipeline.

1. **Question Input:** The user submits a question through the web interface.
2. **Complexity Estimation:** A rule-based estimator evaluates question length, numerical content, reasoning requirements, document relevance, and high-risk topics.
3. **Document Retrieval:** Relevant context is retrieved from the knowledge base or uploaded documents when required.
4. **Model Routing:** The system selects an appropriate LLM tier.
5. **Answer Generation:** The selected model generates a response using the available context.
6. **Confidence Evaluation:** The system estimates answer confidence and checks for uncertainty.
7. **Verification and Escalation:** When necessary, a verification model evaluates the answer or the request is escalated to a stronger model.
8. **Final Response:** The answer and execution details are returned to the interface.

### Architecture Flow

```text
             User Question
                   |
                   v
          Complexity Estimation
                   |
                   v
           Document Retrieval
                   |
                   v
             Model Router
                   |
          +--------+--------+
          |        |        |
          v        v        v
        Easy    Medium    Large
          |        |        |
          +--------+--------+
                   |
                   v
           Answer Generation
                   |
                   v
          Confidence Evaluation
                   |
             +-----+-----+
             |           |
          Confident    Uncertain
             |           |
             v           v
           Final     Verification /
           Answer     Escalation
                         |
                         v
                    Final Answer
```

## Technology Stack

| Category | Technologies |
|---|---|
| Backend | Python, Flask |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| Language Models | Groq, Google Gemini |
| LLM Integration | Groq SDK, Google GenAI SDK |
| RAG | BM25-based document retrieval |
| Document Processing | PyMuPDF, PyPDF, python-docx, python-pptx |
| Data Processing | Pandas, NumPy |
| Voice Processing | Gemini Audio, Groq Whisper |
| Visualization | Matplotlib |
| Environment Management | Python venv, python-dotenv |

## Project Structure

```text
ThinkFit/
│
├── server.py
├── config.py
├── requirements.txt
│
├── src/
│   ├── __init__.py
│   ├── docstore.py
│   ├── drawing.py
│   ├── llm_clients.py
│   ├── loaders.py
│   ├── pipeline.py
│   ├── readers.py
│   ├── retriever.py
│   └── tracker.py
│
├── static/
│   ├── index.html
│   ├── style.css
│   └── app.js
│
├── data/
│   ├── docs/
│   │   └── handbook.txt
│   └── cache/
│
├── results/
│   ├── accuracy_by_case.png
│   ├── cost_vs_accuracy.png
│   ├── runs.csv
│   ├── scored.csv
│   └── summary.md
│
├── evaluate.py
├── run_benchmark.py
├── latency_probe.py
├── list_models.py
└── .gitignore
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/ThinkFit.git
```

```bash
cd ThinkFit
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure API keys

Create a `.env` file in the project root directory.

```env
GROQ_API_KEY=your_groq_api_key
GOOGLE_API_KEY=your_google_api_key
```

Obtain API keys from:

- Groq: https://console.groq.com/
- Google AI Studio: https://aistudio.google.com/

**Important:** Never upload your `.env` file or expose API keys in your GitHub repository.

### 5. Run the application

```bash
python server.py
```

Open your browser and navigate to:

```text
http://127.0.0.1:5000
```

## Benchmark Evaluation

ThinkFit was evaluated against fixed-model and fixed-RAG pipelines using a test set of **46 queries and 276 scored answers**.

The evaluation covered:

- Easy factual questions and arithmetic
- Handbook-based information retrieval
- Reworded document queries
- Multi-step reasoning
- High-risk questions
- Ambiguous queries
- Typographical errors
- Unanswerable questions

### Overall Performance

| Pipeline | Accuracy | Average Latency |
|---|---:|---:|
| Always Easy | 41.3% | 957 ms |
| Always Large | 41.3% | 1180 ms |
| RAG + Easy | 78.3% | 420 ms |
| RAG + Medium | 84.8% | 655 ms |
| RAG + Large | 89.1% | 823 ms |
| **ThinkFit** | **89.1%** | **946 ms** |

### Key Observations

- ThinkFit achieved **89.1% accuracy**, matching the RAG + Large baseline.
- It achieved a 47.8 percentage-point accuracy improvement over the Always Large baseline.
- Its estimated cost was approximately 28% lower than the Always Large baseline.
- It dynamically selected different model tiers based on question requirements.
- It escalated 9 out of 46 queries and used a second-model verification step for 23 queries.

*Benchmark results are based on the project's recorded evaluation dataset and configured reference token prices. They are experimental results, not a guarantee of performance on other datasets.*

## Future Improvements

- Improve multilingual question understanding.
- Enhance retrieval accuracy for paraphrased and ambiguous queries.
- Introduce more advanced document chunking and semantic retrieval.
- Optimize model selection using historical performance data.
- Expand benchmark datasets and evaluation metrics.
- Improve confidence calibration and verification efficiency.

## Conclusion

ThinkFit demonstrates an adaptive approach to AI-powered question answering by combining intelligent model routing, RAG, confidence estimation, verification, and cost-aware execution.

The primary objective is to make AI systems more efficient by allocating computational resources according to the actual requirements of each question rather than relying on a single language model for every task.

---

**Project:** ThinkFit – Adaptive AI Reasoning System  
**Category:** Artificial Intelligence | Large Language Models | RAG | Intelligent Model Routing