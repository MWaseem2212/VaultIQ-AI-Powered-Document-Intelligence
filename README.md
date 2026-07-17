# 🔐 DocuMind AI — AI-Powered Document Intelligence

DocuMind AI is a production-grade **Retrieval-Augmented Generation (RAG)** system that lets you chat with your PDF documents using natural language. Built with **FastAPI**, **LangChain**, **Qdrant**, and **Streamlit**.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Docker Network                        │
│                                                              │
│  ┌──────────────┐    HTTP/SSE    ┌──────────────────────┐   │
│  │  Streamlit   │ ─────────────► │    FastAPI Backend   │   │
│  │  Frontend    │                │    (Port 8000)       │   │
│  │  (Port 8501) │                │                      │   │
│  └──────────────┘                │  ┌────────────────┐  │   │
│                                  │  │  pdf_service   │  │   │
│                                  │  │  vector_service│  │   │
│                                  │  │  rag_service   │  │   │
│                                  │  └────────────────┘  │   │
│                                  └──────────┬───────────┘   │
│                                             │               │
│                          ┌──────────────────┼────────────┐  │
│                          │                  │            │  │
│                   ┌──────▼──────┐    ┌──────▼──────┐    │  │
│                   │   Qdrant    │    │   SQLite    │    │  │
│                   │ Vector DB   │    │  (Memory)   │    │  │
│                   │ (Port 6333) │    │  /app/data/ │    │  │
│                   └─────────────┘    └─────────────┘    │  │
│                                                          │  │
└──────────────────────────────────────────────────────────┘  │
```

### Data Flow

```
User uploads PDF
       │
       ▼
FastAPI /ingest endpoint
       │
       ├── PyPDFLoader → loads pages
       ├── RecursiveCharacterTextSplitter → creates chunks
       ├── HuggingFace Embeddings → converts to vectors
       └── Qdrant → stores vectors (unique collection per session)
                              │
User asks a question          │
       │                      │
       ▼                      │
FastAPI /chat (SSE stream)    │
       │                      │
       ├── Qdrant retriever ◄─┘  (top-K similarity search)
       ├── SQLite history       (load previous messages)
       ├── Groq LLM (Llama 3)  (generate answer)
       ├── SQLite history       (save new messages)
       └── SSE stream → Streamlit (token by token)
```

---

## 📁 Project Structure

```
DocuMind-AI/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── routes/
│   │   │       │   ├── health.py     # GET  /api/v1/health
│   │   │       │   ├── ingest.py     # POST /api/v1/ingest
│   │   │       │   └── chat.py       # POST /api/v1/chat (SSE)
│   │   │       │                     # DEL  /api/v1/chat/{session_id}
│   │   │       └── router.py
│   │   ├── core/
│   │   │   ├── config.py             # Pydantic Settings (all env vars)
│   │   │   └── logging.py            # Structured logger
│   │   ├── services/
│   │   │   ├── pdf_service.py        # PDF load + chunking
│   │   │   ├── vector_service.py     # Qdrant operations
│   │   │   └── rag_service.py        # RAG chain + SQLite memory
│   │   ├── models/
│   │   │   └── schemas.py            # Pydantic request/response models
│   │   └── main.py                   # FastAPI entry point
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── app.py                        # Streamlit UI
│   ├── Dockerfile
│   └── requirements.txt
├── docker-compose.yml                # Full stack orchestration
├── .env.example                      # Environment variable template
├── .gitignore
└── README.md
```

---

## ⚙️ API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/v1/health` | Health check — app, Qdrant, LLM status |
| `POST` | `/api/v1/ingest` | Upload PDFs → chunk → embed → Qdrant |
| `POST` | `/api/v1/chat` | SSE streaming RAG chat with memory |
| `DELETE` | `/api/v1/chat/{session_id}` | Clear conversation history |

### SSE Event Format (`/api/v1/chat`)
```
data: Hello\n\n          ← token chunk
data:  world\n\n         ← next token
data: [SOURCES] ["doc.pdf (p.2)"]\n\n   ← source references
data: [DONE]\n\n          ← stream end
data: [ERROR] ...\n\n     ← only on failure
```

---

## 🚀 Local Development

### Prerequisites
- Docker & Docker Compose installed
- Groq API key → https://console.groq.com

### Steps

```bash
# 1. Clone repo
git clone https://github.com/YOUR_USERNAME/documind-ai.git
cd documind-ai

# 2. Create .env from template
cp .env.example .env
# Edit .env → add your GROQ_API_KEY

# 3. Build and start all services
docker-compose up --build

# 4. Access
#    Frontend:  http://localhost:8501
#    API Docs:  http://localhost:8000/docs
#    Qdrant UI: http://localhost:6333/dashboard
```

---


## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| **LLM** | Groq (Llama 3.3 70B) |
| **Embeddings** | HuggingFace `all-MiniLM-L6-v2` |
| **Vector DB** | Qdrant (self-hosted Docker) |
| **Memory** | SQLite via LangGraph conversation history |
| **Backend** | FastAPI + Uvicorn |
| **Frontend** | Streamlit |
| **Orchestration** | Docker Compose |
| **Cloud** | AWS EC2 + S3 |

---

## 👤 Author

**Waseem** — AI/Generative AI Engineer  
<<<<<<< HEAD
GitHub: [@waseem-dev2212](https://github.com/waseem-dev2212)  
Email: waseem.dev2212@gmail.com
=======
