"""
MEDICARE — Authentication Module
Session management using Streamlit's st.session_state.
No hardcoded secrets. All tokens are ephemeral server-side only.
"""

import streamlit as st
from database.db_manager import (
    create_user,
    verify_user,
    get_user_by_id,
    initialize_database,
)


# ── Session Keys ──────────────────────────────────────────────────────────────
_KEY_LOGGED_IN     = "medicare_logged_in"
_KEY_USER_ID       = "medicare_user_id"
_KEY_USERNAME      = "medicare_username"
_KEY_FULL_NAME     = "medicare_full_name"
_KEY_LAST_USER_ID  = "medicare_last_user_id"
_KEY_LAST_USERNAME = "medicare_last_username"


def init_session() -> None:
    """Ensure session state keys exist (call once at app startup)."""
    initialize_database()
    st.session_state.setdefault(_KEY_LOGGED_IN, False)
    st.session_state.setdefault(_KEY_USER_ID,   None)
    st.session_state.setdefault(_KEY_USERNAME,  None)
    st.session_state.setdefault(_KEY_FULL_NAME, None)


def is_logged_in() -> bool:
    return bool(st.session_state.get(_KEY_LOGGED_IN, False))


def get_current_user() -> dict | None:
    """Return the full user row dict for the logged-in user, or None."""
    if not is_logged_in():
        return None
    uid = st.session_state.get(_KEY_USER_ID)
    return get_user_by_id(uid) if uid else None


def get_last_logged_in_user() -> dict | None:
    """Return the previously authenticated user for this browser session, if any."""
    last_uid = st.session_state.get(_KEY_LAST_USER_ID)
    if not last_uid:
        return None
    return get_user_by_id(last_uid)


def login(username: str, password: str) -> tuple[bool, str]:
    """
    Attempt login.
    Returns (True, "") on success or (False, error_message) on failure.
    """
    if not username or not password:
        return False, "Username and password are required."
    user = verify_user(username.strip(), password)
    if user is None:
        return False, "Invalid username or password."
    st.session_state[_KEY_LOGGED_IN]     = True
    st.session_state[_KEY_USER_ID]       = user["id"]
    st.session_state[_KEY_USERNAME]      = user["username"]
    st.session_state[_KEY_FULL_NAME]     = user.get("full_name", user["username"])
    st.session_state[_KEY_LAST_USER_ID]  = user["id"]
    st.session_state[_KEY_LAST_USERNAME] = user["username"]
    return True, ""


def quick_relogin() -> tuple[bool, str]:
    """Re-authenticate the user who already logged in during this session."""
    user = get_last_logged_in_user()
    if user is None:
        return False, "No previous login found in this session."
    st.session_state[_KEY_LOGGED_IN] = True
    st.session_state[_KEY_USER_ID]   = user["id"]
    st.session_state[_KEY_USERNAME]  = user["username"]
    st.session_state[_KEY_FULL_NAME] = user.get("full_name", user["username"])
    return True, ""


def register(username: str, email: str, password: str, full_name: str = "") -> tuple[bool, str]:
    """
    Register a new user.
    Returns (True, "") on success or (False, error_message) on failure.
    """
    username = username.strip()
    email    = email.strip()
    if not username or not email or not password:
        return False, "All fields are required."
    if len(password) < 4:
        return False, "Password must be at least 4 characters."
    if "@" not in email:
        return False, "Please enter a valid email address."
    success = create_user(username, email, password, full_name)
    if not success:
        return False, "Database error during registration."
    return True, ""


def logout() -> None:
    """Clear session and rerun."""
    for key in [_KEY_LOGGED_IN, _KEY_USER_ID, _KEY_USERNAME, _KEY_FULL_NAME]:
        st.session_state[key] = None
    st.session_state[_KEY_LOGGED_IN] = False
    st.rerun()
