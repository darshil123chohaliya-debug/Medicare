"""
MEDICARE — Groq / LangChain ChatGroq Service
All configuration from environment variables. No hardcoded credentials.
"""

import os
from functools import lru_cache
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

FALLBACK_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "llama-3.3-70b-versatile",
    "qwen/qwen3.8-27b",
]


def _get_config(key: str, default: str = "") -> str:
    """Read configuration from environment variables or Streamlit secrets."""
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st
        if key in st.secrets:
            secret_val = str(st.secrets[key]).strip()
            if secret_val:
                return secret_val
    except Exception:
        pass
    return default


def _create_llm_instance(model_name: str, api_key: str, max_tokens: int = 4096) -> ChatGroq:
    """Helper to instantiate ChatGroq with safety parameters."""
    return ChatGroq(
        api_key=api_key,
        model=model_name,
        temperature=0.3,
        max_tokens=max_tokens,
        request_timeout=35.0,
    )


@lru_cache(maxsize=4)
def _get_llm(model_override: str | None = None, max_tokens: int = 4096) -> ChatGroq:
    """
    Lazy-initialise ChatGroq. Cached so we reuse instances per process.
    Raises RuntimeError if GROQ_API_KEY is missing.
    """
    api_key = _get_config("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. "
            "Add it to your .env file or Streamlit Secrets and restart the app."
        )
    model = model_override or _get_config("GROQ_MODEL", "openai/gpt-oss-120b")
    return _create_llm_instance(model, api_key, max_tokens=max_tokens)


def get_llm(model_override: str | None = None, max_tokens: int = 4096) -> ChatGroq:
    """Public accessor for the shared LLM instance."""
    api_key = _get_config("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set.")
    model = model_override or _get_config("GROQ_MODEL", "openai/gpt-oss-120b")
    return _get_llm(model, max_tokens=max_tokens)


def chat_completion(
    messages: list[dict],
    model_override: str | None = None,
    max_tokens: int = 4096,
) -> str:
    """
    Send a list of {role, content} dicts to Groq and return the response text.
    Includes model fallback handling if a specific model returns 404, rate limits (429),
    or token ceiling errors.

    Parameters
    ----------
    messages : list[dict]
        e.g. [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
    model_override : str, optional
    max_tokens : int, default 4096

    Returns
    -------
    str  — The assistant's reply text.
    """
    from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

    lc_messages = []
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if role == "system":
            lc_messages.append(SystemMessage(content=content))
        elif role == "assistant":
            lc_messages.append(AIMessage(content=content))
        else:
            lc_messages.append(HumanMessage(content=content))

    models_to_try = []
    primary_model = model_override or _get_config("GROQ_MODEL", "openai/gpt-oss-120b")
    models_to_try.append(primary_model)
    for fb in FALLBACK_MODELS:
        if fb not in models_to_try:
            models_to_try.append(fb)

    last_error: Exception | None = None
    for model_name in models_to_try:
        try:
            llm = get_llm(model_override=model_name, max_tokens=max_tokens)
            response = llm.invoke(lc_messages)
            return response.content
        except Exception as exc:
            last_error = exc
            err_msg = str(exc).lower()
            # If 404 (not found), 429 (rate limit / OTPM), or token limit error, fallback to next model
            if any(k in err_msg for k in ["not found", "does not exist", "404", "429", "rate_limit", "rate limit", "tokens per minute", "request too large"]):
                continue
            # For other fatal errors (e.g. invalid api key format), re-try or raise
            if "invalid_api_key" in err_msg or "unauthorized" in err_msg:
                raise exc
            continue

    if last_error:
        raise last_error
    raise RuntimeError("Chat completion failed with all available models.")


def is_api_key_configured() -> bool:
    """Return True if GROQ_API_KEY is present in environment or Streamlit secrets."""
    load_dotenv()
    return bool(_get_config("GROQ_API_KEY"))


# Cached connection check state
_VERIFIED_CONNECTION_STATUS: dict = {"verified": False, "ok": False, "message": ""}


def verify_groq_connection(force_refresh: bool = False) -> tuple[bool, str]:
    """
    Genuine health check for Groq API connectivity.
    Performs a real lightweight check and caches the result.
    Returns (is_connected: bool, message: str).
    """
    global _VERIFIED_CONNECTION_STATUS
    if not force_refresh and _VERIFIED_CONNECTION_STATUS["verified"]:
        return _VERIFIED_CONNECTION_STATUS["ok"], _VERIFIED_CONNECTION_STATUS["message"]

    if not is_api_key_configured():
        _VERIFIED_CONNECTION_STATUS = {
            "verified": True,
            "ok": False,
            "message": "Groq API key is not configured.",
        }
        return False, "Groq API key is not configured."

    try:
        # Perform a genuine minimal request
        res = chat_completion([{"role": "user", "content": "ping"}])
        if res:
            _VERIFIED_CONNECTION_STATUS = {
                "verified": True,
                "ok": True,
                "message": "Connected to Groq AI service.",
            }
            return True, "Connected to Groq AI service."
        else:
            _VERIFIED_CONNECTION_STATUS = {
                "verified": True,
                "ok": False,
                "message": "Received empty response from Groq AI service.",
            }
            return False, "Received empty response from Groq AI service."
    except Exception as exc:
        err_text = str(exc)
        # Avoid exposing raw api key in errors if present
        clean_err = err_text.split("?")[0][:100]
        _VERIFIED_CONNECTION_STATUS = {
            "verified": True,
            "ok": False,
            "message": f"Connection check failed: {clean_err}",
        }
        return False, f"Connection check failed: {clean_err}"

