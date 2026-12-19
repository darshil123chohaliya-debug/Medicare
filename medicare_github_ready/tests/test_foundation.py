"""
MEDICARE — Foundation Tests (Phase 1)
Verifies: imports, DB creation, user auth, environment loading.
Run with: python -m pytest tests/ -v
"""

import os
import sys
import tempfile
import importlib
import pytest


# ── 1. Import Tests ───────────────────────────────────────────────────────────

REQUIRED_PACKAGES = [
    ("pydantic_core",  "pydantic_core"),
    ("pydantic",       "pydantic"),
    ("streamlit",      "streamlit"),
    ("groq",           "groq"),
    ("langchain_groq", "langchain_groq"),
    ("chromadb",       "chromadb"),
    ("pypdf",          "pypdf"),
    ("dotenv",         "python-dotenv"),
    ("sqlite3",        "sqlite3 (stdlib)"),
]


@pytest.mark.parametrize("mod,label", REQUIRED_PACKAGES)
def test_import(mod, label):
    """Every required package must be importable."""
    m = importlib.import_module(mod)
    assert m is not None, f"Could not import {label}"


# ── 2. Environment Tests ──────────────────────────────────────────────────────

def test_env_file_exists():
    """The .env file should exist in the project root."""
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    assert os.path.exists(env_path), ".env file not found — copy .env.example"


def test_groq_api_key_loaded():
    """After loading .env, GROQ_API_KEY should be non-empty."""
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    load_dotenv(env_path, override=False)
    key = os.getenv("GROQ_API_KEY", "")
    assert key, "GROQ_API_KEY is empty — check .env"
    assert len(key) > 10, "GROQ_API_KEY looks too short"


# ── 3. Database Tests ─────────────────────────────────────────────────────────

@pytest.fixture()
def temp_db(monkeypatch, tmp_path):
    """Redirect DB to a temp file so tests don't touch real data."""
    db_file = str(tmp_path / "test_medicare.db")
    monkeypatch.setenv("DB_PATH", db_file)
    # Re-import so the module picks up the patched env var
    import importlib, database.db_manager as dm
    importlib.reload(dm)
    dm.initialize_database()
    return dm


def test_database_initializes(temp_db):
    """initialize_database() should create tables without error."""
    conn = temp_db.get_connection()
    tables = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()
    table_names = {r["name"] for r in tables}
    assert "users"          in table_names
    assert "health_records" in table_names
    assert "chat_history"   in table_names


def test_create_user(temp_db):
    """create_user() should return True for a new user."""
    ok = temp_db.create_user("alice", "alice@test.com", "password123", "Alice Test")
    assert ok is True


def test_duplicate_user(temp_db):
    """create_user() should now return True even for a duplicate email (per user request)."""
    temp_db.create_user("bob", "bob@test.com", "pass")
    dup = temp_db.create_user("bob", "bob@test.com", "pass2")
    assert dup is True


def test_verify_user_correct_password(temp_db):
    """verify_user() should return a dict on correct credentials using username."""
    temp_db.create_user("carol", "carol@test.com", "securepass!")
    user = temp_db.verify_user("carol", "securepass!")
    assert user is not None
    assert user["username"] == "carol"


def test_verify_user_wrong_password(temp_db):
    """verify_user() should return None on wrong password using username."""
    temp_db.create_user("dave", "dave@test.com", "rightpass")
    result = temp_db.verify_user("dave", "wrongpass")
    assert result is None


def test_save_and_get_health_record(temp_db):
    """Health records should persist and be retrievable."""
    temp_db.create_user("eve", "eve@test.com", "password123")
    user = temp_db.verify_user("eve", "password123")
    uid = user["id"]

    rid = temp_db.save_health_record(uid, "symptom_check", "Headache check", "I have a headache", "Take rest.")
    assert rid > 0

    records = temp_db.get_health_records(uid)
    assert len(records) == 1
    assert records[0]["title"] == "Headache check"


def test_save_and_get_chat_history(temp_db):
    """Chat messages should be stored and retrieved in order."""
    temp_db.create_user("frank", "frank@test.com", "password456")
    user = temp_db.verify_user("frank", "password456")
    uid = user["id"]
    sid = "session-001"

    temp_db.save_chat_message(uid, sid, "user",      "Hello doctor")
    temp_db.save_chat_message(uid, sid, "assistant", "Hello! How can I help?")

    history = temp_db.get_chat_history(uid, sid)
    assert len(history) == 2
    assert history[0]["role"] == "user"
    assert history[1]["role"] == "assistant"


# ── 4. Groq Service Tests ─────────────────────────────────────────────────────

def test_groq_service_import():
    """groq_service module must be importable."""
    import services.groq_service as gs
    assert hasattr(gs, "get_llm")
    assert hasattr(gs, "chat_completion")
    assert hasattr(gs, "is_api_key_configured")


def test_groq_api_key_is_configured():
    """is_api_key_configured() should return True when .env is loaded."""
    from dotenv import load_dotenv
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    load_dotenv(env_path, override=True)
    from services.groq_service import is_api_key_configured
    assert is_api_key_configured(), "GROQ_API_KEY not detected by groq_service"


# ── 5. ChromaDB Smoke Test ────────────────────────────────────────────────────

def test_chromadb_client_creates(tmp_path):
    """ChromaDB client should initialise with a local path."""
    import chromadb
    client = chromadb.PersistentClient(path=str(tmp_path / "chroma_test"))
    collection = client.get_or_create_collection("smoke_test")
    assert collection is not None


# ── 6. pypdf Smoke Test ───────────────────────────────────────────────────────

def test_pypdf_import():
    """pypdf PdfReader class should be importable."""
    from pypdf import PdfReader
    assert PdfReader is not None
