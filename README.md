# MEDICARE — AI-Powered Personal Health Assistant

> **Phase 1 Foundation** — Streamlit · Groq · LangChain · SQLite · ChromaDB

---

## 🩺 Overview

MEDICARE is an AI-powered personal health assistant that provides:

| Feature | Status |
|---|---|
| 🔐 User Authentication | Phase 1 |
| 👤 Health Profile Management | Phase 1 |
| 🤒 Symptom Assessment (AI) | Phase 2 |
| 🌿 Home Remedies Advisor | Phase 2 |
| 📄 PDF RAG (Medical Documents) | Phase 2 |
| 💬 AI Chatbot | Phase 2 |
| 📋 Health Records | Phase 2 |

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| AI / LLM | Groq API + LangChain ChatGroq |
| LLM Model | `llama-3.3-70b-versatile` |
| Vector Store | ChromaDB (local persistence) |
| Embeddings | Sentence-Transformers (local, no API key) |
| PDF Parsing | pypdf |
| Database | SQLite (accounts + health records) |
| Config | python-dotenv |
| Python | 3.11 |

---

## 🚀 Quick Start

### 1. Clone & enter project
```bash
cd path/to/project
```

### 2. Create your `.env` file
```bash
copy .env.example .env
```
Edit `.env` and set your `GROQ_API_KEY`.

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the application
```bash
streamlit run app.py
```
The app will open at **h
ttp://localhost:8501**.

---

## 📁 Project Structure

```
project/
├── app.py                      # Main Streamlit entry point
├── requirements.txt            # Pinned dependencies
├── .env.example                # Environment variable template
├── .gitignore
├── README.md
│
├── auth/
│   ├── __init__.py
│   └── authentication.py       # Login, register, session management
│
├── database/
│   ├── __init__.py
│   └── db_manager.py           # SQLite schema + CRUD
│
├── services/
│   ├── __init__.py
│   ├── groq_service.py         # Groq / LangChain ChatGroq wrapper
│   ├── symptom_service.py      # Symptom assessment logic
│   ├── remedy_service.py       # Home remedies advisor
│   ├── rag_service.py          # PDF ingestion + ChromaDB RAG
│   └── chat_service.py         # Chatbot conversation management
│
├── ui/
│   ├── __init__.py
│   ├── pages/
│   │   ├── login_page.py
│   │   ├── register_page.py
│   │   ├── dashboard_page.py
│   │   ├── symptom_page.py
│   │   ├── remedy_page.py
│   │   ├── rag_page.py
│   │   ├── chat_page.py
│   │   └── profile_page.py
│   └── components/
│       ├── sidebar.py
│       └── cards.py
│
├── data/                       # Gitignored runtime data
│   ├── medicare.db             # SQLite database
│   ├── chroma_db/              # ChromaDB vector store
│   └── uploaded_pdfs/          # User-uploaded medical PDFs
│
└── tests/
    ├── __init__.py
    ├── test_auth.py
    ├── test_database.py
    └── test_services.py
```

---

## 🔒 Security Notes

- API keys are loaded from `.env` — **never hardcoded**
- `.env` is `.gitignore`d — never committed
- Passwords are hashed with `bcrypt` (via `passlib`)
- No external security controls are bypassed

---

## ⚙️ Environment Variables

| Variable | Required | Description |
|---|---|---|
| `GROQ_API_KEY` | ✅ | Your Groq API key |
| `GROQ_MODEL` | optional | LLM model name (default: `llama-3.3-70b-versatile`) |
| `DB_PATH` | optional | SQLite path (default: `data/medicare.db`) |
| `CHROMA_DB_PATH` | optional | ChromaDB path (default: `data/chroma_db`) |
| `PDF_UPLOAD_DIR` | optional | Upload dir (default: `data/uploaded_pdfs`) |
| `SECRET_KEY` | optional | Session secret key |
