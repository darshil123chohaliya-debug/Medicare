"""
MEDICARE — UI Styles & Design System (Phase 3)
Consistent healthcare SaaS theme tokens and Streamlit CSS overrides.
Palette:
  Deep Navy:       #101827
  Card Background: #192538
  Deep Teal:       #123B3A
  Primary Teal:    #168C83
  Soft Cyan:       #55D6C2
  Light Background:#F5F7F6
  White:           #FFFFFF
  Main Text:       #263746 (light surfaces) / #F5F7F6 (dark body)
  Muted Text:      #94A3B8
  Subtle Borders:  rgba(85, 214, 194, 0.18)
"""

GLOBAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Inter:wght@400;500;600&display=swap');

:root {
    --deep-navy:        #101827;
    --card-bg:          #192538;
    --card-hover:       #1e2f47;
    --deep-teal:        #123B3A;
    --primary-teal:     #168C83;
    --primary-teal-hover:#1aa69b;
    --soft-cyan:        #55D6C2;
    --light-bg:         #F5F7F6;
    --white:            #FFFFFF;
    --main-text:        #263746;
    --text-primary:     #F5F7F6;
    --text-muted:       #94A3B8;
    --border-subtle:    rgba(85, 214, 194, 0.18);
    --border-card:      rgba(148, 163, 184, 0.14);
    --radius-sm:        8px;
    --radius-md:        12px;
    --radius-lg:        16px;
    --shadow-card:      0 4px 20px -2px rgba(16, 24, 39, 0.5), 0 2px 6px -1px rgba(0, 0, 0, 0.3);
}

html, body, [class*="css"] {
    font-family: 'Outfit', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif !important;
    color: var(--text-primary);
}

/* Base app container (ensures dark theme even when deployed from a subfolder) */
.stApp,
[data-testid="stAppViewContainer"],
[data-testid="stAppViewContainer"] > .main {
    background-color: var(--deep-navy) !important;
    color: var(--text-primary) !important;
}

.stApp p,
.stApp li,
.stApp label,
.stApp h1,
.stApp h2,
.stApp h3,
.stApp h4,
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] span,
[data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4 {
    color: var(--text-primary) !important;
}

.stApp [data-testid="stCaptionContainer"] p,
.stApp small {
    color: var(--text-muted) !important;
}

.main .block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 3rem !important;
    max-width: 1200px;
}

/* Sidebar styling */
[data-testid="stSidebar"] {
    background-color: #0d1420 !important;
    border-right: 1px solid var(--border-subtle) !important;
}

[data-testid="stSidebar"] .block-container {
    padding-top: 2rem !important;
    padding-left: 1.25rem !important;
    padding-right: 1.25rem !important;
}

/* Brand badge in sidebar */
.sidebar-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.5rem 0.25rem 1rem 0.25rem;
    border-bottom: 1px solid var(--border-subtle);
    margin-bottom: 1.25rem;
}

.brand-icon {
    font-size: 2rem;
    line-height: 1;
}

.brand-text-title {
    font-size: 1.35rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    color: var(--white) !important;
    margin: 0;
}

.brand-text-tagline {
    font-size: 0.8rem;
    color: var(--soft-cyan) !important;
    font-weight: 400;
    margin: 0;
}

/* Sidebar User Info Card */
.sidebar-user-card {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    padding: 0.75rem 1rem;
    margin-bottom: 1.25rem;
    display: flex;
    align-items: center;
    gap: 0.75rem;
}

.sidebar-user-avatar {
    width: 36px;
    height: 36px;
    border-radius: 50%;
    background: var(--deep-teal);
    color: var(--soft-cyan);
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 600;
    font-size: 0.95rem;
    border: 1px solid var(--primary-teal);
}

.sidebar-user-details {
    overflow: hidden;
}

.sidebar-user-name {
    font-size: 0.92rem;
    font-weight: 600;
    color: var(--white);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    margin: 0;
}

.sidebar-user-role {
    font-size: 0.75rem;
    color: var(--text-muted);
    margin: 0;
}

/* Top Header Bar */
.medicare-top-header {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 1.25rem 1.75rem;
    margin-bottom: 1.75rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    box-shadow: var(--shadow-card);
}

.header-left {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
}

.header-title {
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--white);
    letter-spacing: -0.01em;
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}

.header-description {
    font-size: 0.92rem;
    color: var(--text-muted);
    margin: 0;
    font-weight: 400;
}

.header-right {
    display: flex;
    align-items: center;
    gap: 1rem;
}

.header-user-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.45rem 0.95rem;
    background: rgba(18, 59, 58, 0.6);
    border: 1px solid var(--primary-teal);
    border-radius: 9999px;
    font-size: 0.85rem;
    font-weight: 500;
    color: var(--soft-cyan);
}

/* Welcome Hero Banner */
.welcome-hero {
    background: linear-gradient(135deg, rgba(18, 59, 58, 0.45) 0%, rgba(25, 37, 56, 0.95) 100%);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 2rem 2.25rem;
    margin-bottom: 1.75rem;
    box-shadow: var(--shadow-card);
    position: relative;
    overflow: hidden;
}

.welcome-hero::after {
    content: '';
    position: absolute;
    top: -40px;
    right: -40px;
    width: 180px;
    height: 180px;
    background: radial-gradient(circle, rgba(85, 214, 194, 0.12) 0%, transparent 70%);
    border-radius: 50%;
    pointer-events: none;
}

.welcome-hero-greeting {
    font-size: 1.85rem;
    font-weight: 700;
    color: var(--white);
    letter-spacing: -0.02em;
    margin: 0 0 0.4rem 0;
}

.welcome-hero-greeting span {
    color: var(--soft-cyan);
}

.welcome-hero-subtitle {
    font-size: 1.05rem;
    color: var(--text-muted);
    margin: 0;
    font-weight: 400;
}

/* Dashboard Summary / Stats Container */
.status-summary-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.85rem;
}

.status-summary-title {
    font-size: 1.15rem;
    font-weight: 600;
    color: var(--white);
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.medicare-stat-card {
    background: var(--card-bg);
    border: 1px solid var(--border-card);
    border-radius: var(--radius-md);
    padding: 1.25rem;
    height: 100%;
    box-shadow: var(--shadow-card);
    transition: transform 0.2s ease, border-color 0.2s ease;
}

.medicare-stat-card:hover {
    border-color: var(--primary-teal);
    transform: translateY(-2px);
}

.stat-card-top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.5rem;
}

.stat-card-label {
    font-size: 0.85rem;
    color: var(--text-muted);
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    margin: 0;
}

.stat-card-icon {
    font-size: 1.35rem;
    color: var(--soft-cyan);
}

.stat-card-value {
    font-size: 1.85rem;
    font-weight: 700;
    color: var(--white);
    margin: 0 0 0.25rem 0;
    line-height: 1.1;
}

.stat-card-subtext {
    font-size: 0.78rem;
    color: var(--text-muted);
    margin: 0;
}

/* Feature Cards Grid */
.feature-card-wrapper {
    background: var(--card-bg);
    border: 1px solid var(--border-card);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    height: 100%;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    box-shadow: var(--shadow-card);
    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
    position: relative;
    margin-bottom: 0.75rem;
}

.feature-card-wrapper:hover {
    border-color: var(--primary-teal);
    transform: translateY(-4px);
    box-shadow: 0 12px 28px -4px rgba(16, 24, 39, 0.6), 0 0 15px rgba(22, 140, 131, 0.15);
}

.feature-card-header {
    display: flex;
    align-items: flex-start;
    gap: 0.85rem;
    margin-bottom: 0.75rem;
}

.feature-card-icon-box {
    width: 44px;
    height: 44px;
    border-radius: var(--radius-md);
    background: rgba(18, 59, 58, 0.6);
    border: 1px solid var(--border-subtle);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.45rem;
    flex-shrink: 0;
}

.feature-card-title {
    font-size: 1.12rem;
    font-weight: 600;
    color: var(--white);
    margin: 0;
    line-height: 1.3;
}

.feature-card-desc {
    font-size: 0.88rem;
    color: var(--text-muted);
    line-height: 1.5;
    margin: 0 0 1.25rem 0;
    min-height: 2.7rem;
}

/* Empty States */
.medicare-empty-state {
    background: var(--card-bg);
    border: 1px dashed var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 2.5rem 1.5rem;
    text-align: center;
    margin-top: 0.5rem;
    margin-bottom: 1.5rem;
}

.empty-state-icon {
    font-size: 2.5rem;
    color: var(--soft-cyan);
    margin-bottom: 0.75rem;
    opacity: 0.85;
}

.empty-state-title {
    font-size: 1.15rem;
    font-weight: 600;
    color: var(--white);
    margin: 0 0 0.4rem 0;
}

.empty-state-text {
    font-size: 0.9rem;
    color: var(--text-muted);
    max-width: 480px;
    margin: 0 auto;
    line-height: 1.5;
}

/* Placeholder Page Container */
.medicare-placeholder-card {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 2.5rem;
    box-shadow: var(--shadow-card);
    margin-bottom: 1.5rem;
}

.placeholder-phase-tag {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.85rem;
    background: rgba(18, 59, 58, 0.65);
    border: 1px solid var(--primary-teal);
    border-radius: 9999px;
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--soft-cyan);
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin-bottom: 1rem;
}

.placeholder-heading {
    font-size: 1.6rem;
    font-weight: 700;
    color: var(--white);
    margin: 0 0 0.85rem 0;
}

.placeholder-body {
    font-size: 0.98rem;
    color: var(--text-muted);
    line-height: 1.6;
    margin-bottom: 1.5rem;
    max-width: 700px;
}

.placeholder-features-list {
    background: rgba(16, 24, 39, 0.45);
    border: 1px solid var(--border-card);
    border-radius: var(--radius-md);
    padding: 1.25rem 1.5rem;
    margin-bottom: 1.75rem;
    max-width: 700px;
}

.placeholder-features-list ul {
    margin: 0.5rem 0 0 1.25rem;
    padding: 0;
    color: var(--text-muted);
    font-size: 0.92rem;
    line-height: 1.7;
}

.placeholder-features-list li::marker {
    color: var(--soft-cyan);
}

/* Streamlit Button Styling (high specificity for Cloud Light/Dark theme compatibility) */
.stApp [data-testid="stButton"] button,
.stApp [data-testid="stFormSubmitButton"] button,
.stApp [data-testid="stForm"] [data-testid="stFormSubmitButton"] button,
.stApp button[kind="primary"],
.stApp button[kind="secondary"],
.stApp button[kind="primaryFormSubmit"],
.stApp button[kind="secondaryFormSubmit"],
section[data-testid="stSidebar"] [data-testid="stButton"] button,
section[data-testid="stSidebar"] button[kind="secondary"],
section[data-testid="stSidebar"] button[kind="primary"],
.stButton button,
.stFormSubmitButton button {
    background: linear-gradient(135deg, var(--deep-teal) 0%, var(--primary-teal) 100%) !important;
    background-color: var(--primary-teal) !important;
    color: var(--white) !important;
    border: 1px solid rgba(85, 214, 194, 0.35) !important;
    border-radius: var(--radius-md) !important;
    font-weight: 600 !important;
    font-size: 0.92rem !important;
    letter-spacing: 0.02em !important;
    padding: 0.55rem 1.25rem !important;
    transition: all 0.25s ease !important;
    box-shadow: 0 2px 8px rgba(18, 59, 58, 0.4) !important;
    min-height: 2.5rem !important;
    opacity: 1 !important;
    visibility: visible !important;
}

.stApp [data-testid="stButton"] button:hover,
.stApp [data-testid="stFormSubmitButton"] button:hover,
.stApp [data-testid="stForm"] [data-testid="stFormSubmitButton"] button:hover,
.stApp button[kind="primary"]:hover,
.stApp button[kind="secondary"]:hover,
.stApp button[kind="primaryFormSubmit"]:hover,
.stApp button[kind="secondaryFormSubmit"]:hover,
section[data-testid="stSidebar"] [data-testid="stButton"] button:hover,
.stButton button:hover,
.stFormSubmitButton button:hover {
    background: linear-gradient(135deg, var(--primary-teal) 0%, var(--primary-teal-hover) 100%) !important;
    background-color: var(--primary-teal-hover) !important;
    border-color: var(--soft-cyan) !important;
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 16px rgba(22, 140, 131, 0.35) !important;
    color: var(--white) !important;
}

.stApp [data-testid="stButton"] button:active,
.stApp [data-testid="stFormSubmitButton"] button:active,
section[data-testid="stSidebar"] [data-testid="stButton"] button:active,
.stButton button:active,
.stFormSubmitButton button:active {
    transform: translateY(0) !important;
}

.stApp [data-testid="stButton"] button p,
.stApp [data-testid="stButton"] button span,
.stApp [data-testid="stFormSubmitButton"] button p,
.stApp [data-testid="stFormSubmitButton"] button span,
section[data-testid="stSidebar"] [data-testid="stButton"] button p,
section[data-testid="stSidebar"] [data-testid="stButton"] button span,
.stButton button p,
.stFormSubmitButton button p {
    color: var(--white) !important;
}

/* Secondary Button or Card Action */
.action-btn-row {
    margin-top: auto;
    padding-top: 0.5rem;
}

/* Form Styling */
[data-testid="stForm"] {
    background: var(--card-bg) !important;
    border: 1px solid var(--border-subtle) !important;
    border-radius: var(--radius-lg) !important;
    padding: 2.25rem !important;
    box-shadow: var(--shadow-card) !important;
}

/* Text Input, Password Input, Textarea & Selectbox */
[data-baseweb="input"],
[data-baseweb="base-input"],
[data-baseweb="textarea"],
.stTextInput > div > div,
.stTextInput > div > div > input,
.stTextArea > div > div > textarea,
.stSelectbox > div > div,
.stNumberInput > div > div > input {
    background-color: #121c2d !important;
    color: var(--white) !important;
    -webkit-text-fill-color: var(--white) !important;
    border-color: rgba(148, 163, 184, 0.25) !important;
    border-radius: var(--radius-md) !important;
    font-size: 0.92rem !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}

.stTextInput > div > div > input,
.stTextArea > div > div > textarea {
    padding: 0.65rem 0.95rem !important;
}

.stTextInput input::placeholder,
.stTextArea textarea::placeholder,
input::placeholder,
textarea::placeholder {
    color: #94A3B8 !important;
    -webkit-text-fill-color: #94A3B8 !important;
    opacity: 1 !important;
}

/* Password visibility eye button */
[data-testid="stTextInput"] button {
    background-color: #121c2d !important;
    color: #94A3B8 !important;
    border: none !important;
}
[data-testid="stTextInput"] button svg {
    fill: #94A3B8 !important;
    color: #94A3B8 !important;
}
[data-testid="stTextInput"] button:hover svg {
    fill: var(--soft-cyan) !important;
    color: var(--soft-cyan) !important;
}

.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus,
[data-baseweb="input"]:focus-within {
    border-color: var(--soft-cyan) !important;
    box-shadow: 0 0 0 2px rgba(85, 214, 194, 0.2) !important;
}

/* Status Badges */
.medicare-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.35rem 0.85rem;
    border-radius: 9999px;
    font-size: 0.82rem;
    font-weight: 600;
    letter-spacing: 0.02em;
}

.badge-connected {
    background: rgba(22, 140, 131, 0.18);
    color: var(--soft-cyan);
    border: 1px solid rgba(85, 214, 194, 0.35);
}

.badge-disconnected {
    background: rgba(239, 68, 68, 0.15);
    color: #F87171;
    border: 1px solid rgba(248, 113, 113, 0.3);
}

.badge-neutral {
    background: rgba(148, 163, 184, 0.12);
    color: var(--text-muted);
    border: 1px solid var(--border-card);
}

/* Info and Alert Boxes */
[data-testid="stAlert"] {
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--border-subtle) !important;
    background-color: rgba(25, 37, 56, 0.85) !important;
}

/* Radio Navigation Styling in Sidebar */
[data-testid="stSidebar"] [data-testid="stRadio"] > div {
    gap: 0.35rem !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    background: transparent;
    padding: 0.55rem 0.85rem !important;
    border-radius: var(--radius-md) !important;
    border: 1px solid transparent;
    transition: all 0.2s ease !important;
    cursor: pointer !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: rgba(25, 37, 56, 0.65) !important;
    border-color: var(--border-card) !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label[data-checked="true"],
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
    background: linear-gradient(90deg, rgba(18, 59, 58, 0.6) 0%, rgba(25, 37, 56, 0.9) 100%) !important;
    border-color: var(--primary-teal) !important;
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25) !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label span,
[data-testid="stSidebar"] [data-testid="stRadio"] label p {
    color: #CBD5E1 !important;
    font-weight: 500 !important;
    font-size: 0.92rem !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) span,
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p,
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-checked="true"] span,
[data-testid="stSidebar"] [data-testid="stRadio"] label[data-checked="true"] p {
    color: var(--white) !important;
    font-weight: 600 !important;
}

/* Hide default radio circle for cleaner navigation look */
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label > div:first-of-type {
    display: none !important;
}

/* Tables / Data display */
[data-testid="stDataFrame"], table {
    border-radius: var(--radius-md) !important;
    border: 1px solid var(--border-card) !important;
    overflow: hidden;
}

/* Responsive adjustments */
@media (max-width: 768px) {
    .main .block-container {
        padding-top: 1rem !important;
        padding-left: 0.75rem !important;
        padding-right: 0.75rem !important;
    }

    .medicare-top-header {
        flex-direction: column;
        align-items: flex-start;
        gap: 0.75rem;
        padding: 1rem 1.25rem;
    }

    .header-right {
        width: 100%;
        justify-content: flex-start;
    }

    .welcome-hero {
        padding: 1.5rem;
    }

    .welcome-hero-greeting {
        font-size: 1.45rem;
    }

    .feature-card-desc {
        min-height: auto;
    }
}

/* Hide Streamlit default decor but KEEP the sidebar collapse/expand control fully functional and visible */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
header {
    visibility: visible !important;
    background: transparent !important;
}
[data-testid="stHeader"] {
    background: transparent !important;
}
[data-testid="collapsedControl"] {
    visibility: visible !important;
    display: flex !important;
    position: fixed !important;
    top: 0.75rem !important;
    left: 0.75rem !important;
    z-index: 999999 !important;
    background: var(--card-bg) !important;
    border: 1px solid var(--soft-cyan) !important;
    border-radius: var(--radius-sm) !important;
    color: var(--soft-cyan) !important;
    padding: 0.2rem 0.4rem !important;
    box-shadow: var(--shadow-card) !important;
    cursor: pointer !important;
}
[data-testid="collapsedControl"]:hover {
    background: var(--deep-teal) !important;
    border-color: var(--soft-cyan) !important;
}
[data-testid="collapsedControl"] svg {
    fill: var(--soft-cyan) !important;
}

/* ─── Phase 4 Consultation Workspace ────────────────────────────────────── */

/* Consultation header bar */
.consult-header {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 1.1rem 1.5rem;
    margin-bottom: 1.25rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
}

.consult-header-left { flex: 1; min-width: 0; }

.consult-title {
    font-size: 1.25rem;
    font-weight: 700;
    color: var(--white);
    margin: 0 0 0.15rem 0;
    line-height: 1.2;
}

.consult-subtitle {
    font-size: 0.82rem;
    color: var(--text-muted);
    margin: 0;
}

.consult-header-right {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    flex-shrink: 0;
}

.consult-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.3rem 0.75rem;
    border-radius: 99px;
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.02em;
}

.badge-ai-connected {
    background: rgba(22, 140, 131, 0.18);
    color: var(--soft-cyan);
    border: 1px solid rgba(85, 214, 194, 0.3);
}

.badge-ai-checking {
    background: rgba(234, 179, 8, 0.15);
    color: #FDE68A;
    border: 1px solid rgba(234, 179, 8, 0.3);
}

.badge-ai-disconnected {
    background: rgba(239, 68, 68, 0.15);
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.3);
}

.badge-session-active {
    background: rgba(59, 130, 246, 0.15);
    color: #93C5FD;
    border: 1px solid rgba(59, 130, 246, 0.3);
}

/* Progress bar */
.consult-progress-wrap {
    margin-bottom: 1.25rem;
    background: var(--card-bg);
    border: 1px solid var(--border-card);
    border-radius: var(--radius-md);
    padding: 1rem 1.25rem;
}

.progress-label {
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-muted);
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 0.6rem;
}

.progress-stages {
    display: flex;
    align-items: center;
    gap: 0;
    width: 100%;
}

.progress-stage {
    flex: 1;
    text-align: center;
    font-size: 0.68rem;
    font-weight: 500;
    color: var(--text-muted);
    padding: 0.35rem 0.25rem;
    border-radius: 4px;
    transition: all 0.25s ease;
    position: relative;
}

.progress-stage::after {
    content: '';
    position: absolute;
    right: 0;
    top: 50%;
    transform: translateY(-50%);
    width: 1px;
    height: 60%;
    background: var(--border-card);
}

.progress-stage:last-child::after { display: none; }

.progress-stage.stage-done {
    color: var(--soft-cyan);
    background: rgba(85, 214, 194, 0.1);
    font-weight: 600;
}

.progress-stage.stage-active {
    color: var(--white);
    background: rgba(22, 140, 131, 0.25);
    font-weight: 700;
    border: 1px solid rgba(22, 140, 131, 0.4);
}

/* Chat area */
.chat-workspace {
    display: flex;
    flex-direction: column;
    gap: 0;
}

.chat-bubble-wrap {
    display: flex;
    margin-bottom: 1rem;
    gap: 0.65rem;
    align-items: flex-start;
}

.chat-bubble-wrap.user-wrap { flex-direction: row-reverse; }

.chat-avatar {
    width: 34px;
    height: 34px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 0.9rem;
    font-weight: 700;
    flex-shrink: 0;
    line-height: 1;
}

.avatar-ai {
    background: linear-gradient(135deg, var(--primary-teal), var(--deep-teal));
    color: var(--soft-cyan);
    border: 1px solid rgba(85, 214, 194, 0.35);
}

.avatar-user {
    background: rgba(59, 130, 246, 0.2);
    color: #93C5FD;
    border: 1px solid rgba(59, 130, 246, 0.3);
}

.chat-bubble {
    max-width: 82%;
    padding: 0.75rem 1rem;
    border-radius: var(--radius-md);
    font-size: 0.9rem;
    line-height: 1.65;
}

.bubble-ai {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    color: var(--text-primary);
    border-top-left-radius: 4px;
}

.bubble-user {
    background: rgba(22, 140, 131, 0.18);
    border: 1px solid rgba(22, 140, 131, 0.3);
    color: var(--text-primary);
    border-top-right-radius: 4px;
}

.bubble-meta {
    font-size: 0.68rem;
    color: var(--text-muted);
    margin-top: 0.3rem;
    padding: 0 0.25rem;
}

.user-wrap .bubble-meta { text-align: right; }

/* Starter prompts */
.starter-prompts {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin: 0.5rem 0 1rem 0;
}

.starter-prompt-btn {
    background: rgba(22, 140, 131, 0.1);
    border: 1px solid rgba(85, 214, 194, 0.25);
    border-radius: 99px;
    padding: 0.35rem 0.9rem;
    font-size: 0.8rem;
    color: var(--soft-cyan);
    cursor: pointer;
    transition: all 0.2s ease;
    font-family: inherit;
}

.starter-prompt-btn:hover {
    background: rgba(22, 140, 131, 0.22);
    border-color: var(--soft-cyan);
    color: var(--white);
}

/* Live summary panel */
.summary-panel {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 1.1rem 1.1rem;
    position: sticky;
    top: 1rem;
}

.summary-panel-title {
    font-size: 0.8rem;
    font-weight: 700;
    color: var(--text-muted);
    letter-spacing: 0.07em;
    text-transform: uppercase;
    margin: 0 0 1rem 0;
    padding-bottom: 0.6rem;
    border-bottom: 1px solid var(--border-card);
}

.summary-field {
    margin-bottom: 0.85rem;
}

.summary-field-label {
    font-size: 0.68rem;
    font-weight: 700;
    color: var(--text-muted);
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 0.2rem;
}

.summary-field-value {
    font-size: 0.82rem;
    color: var(--text-primary);
    line-height: 1.5;
}

.summary-tag {
    display: inline-block;
    background: rgba(22, 140, 131, 0.12);
    border: 1px solid rgba(85, 214, 194, 0.2);
    border-radius: 4px;
    padding: 0.15rem 0.5rem;
    font-size: 0.75rem;
    color: var(--soft-cyan);
    margin: 0.15rem 0.15rem 0.15rem 0;
}

.summary-empty-state {
    text-align: center;
    padding: 2rem 1rem;
    color: var(--text-muted);
    font-size: 0.82rem;
    line-height: 1.7;
}

.summary-empty-icon {
    font-size: 2rem;
    margin-bottom: 0.5rem;
    opacity: 0.4;
    display: block;
}

/* Emergency banner */
.emergency-banner {
    background: rgba(239, 68, 68, 0.12);
    border: 2px solid rgba(239, 68, 68, 0.55);
    border-radius: var(--radius-md);
    padding: 1rem 1.25rem;
    margin-bottom: 1rem;
}

.emergency-banner-title {
    font-size: 1rem;
    font-weight: 700;
    color: #FCA5A5;
    margin-bottom: 0.5rem;
}

.emergency-banner-body {
    font-size: 0.85rem;
    color: #FECACA;
    line-height: 1.65;
    white-space: pre-line;
}

.emergency-number {
    display: inline-block;
    background: rgba(239, 68, 68, 0.25);
    border: 1px solid rgba(239, 68, 68, 0.5);
    border-radius: 6px;
    padding: 0.3rem 0.8rem;
    font-size: 1rem;
    font-weight: 700;
    color: #FCA5A5;
    margin-top: 0.5rem;
}

/* Assessment report */
.assessment-report {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    margin-top: 1rem;
}

.assessment-report-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--white);
    margin-bottom: 1rem;
    padding-bottom: 0.75rem;
    border-bottom: 1px solid var(--border-card);
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

/* Final Health Assessment & Advice Highlighted Card */
.final-assessment-card {
    background: linear-gradient(145deg, #192538 0%, #111f30 100%);
    border: 2px solid var(--primary-teal);
    box-shadow: 0 0 25px rgba(22, 140, 131, 0.25), var(--shadow-card);
    border-radius: var(--radius-lg);
    padding: 1.75rem;
    margin-top: 1.25rem;
    position: relative;
    overflow: hidden;
}

.final-assessment-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: linear-gradient(90deg, var(--primary-teal), var(--soft-cyan));
}

.final-assessment-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-bottom: 1rem;
    margin-bottom: 1.25rem;
    border-bottom: 1px solid rgba(85, 214, 194, 0.2);
}

.final-assessment-title {
    font-size: 1.25rem;
    font-weight: 700;
    color: var(--white);
    display: flex;
    align-items: center;
    gap: 0.6rem;
}

.final-assessment-badge {
    background: rgba(22, 140, 131, 0.2);
    border: 1px solid var(--primary-teal);
    color: var(--soft-cyan);
    padding: 0.25rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}

.final-assessment-body {
    color: var(--text-primary);
    line-height: 1.7;
    font-size: 0.92rem;
}

.final-assessment-body h2 {
    color: var(--soft-cyan) !important;
    font-size: 1.15rem !important;
    font-weight: 600 !important;
    margin-top: 1.25rem !important;
    margin-bottom: 0.5rem !important;
    border-bottom: 1px solid rgba(85, 214, 194, 0.15) !important;
    padding-bottom: 0.35rem !important;
}

.final-assessment-body ul, .final-assessment-body ol {
    padding-left: 1.25rem;
    margin-bottom: 0.75rem;
}

.final-assessment-body li {
    margin-bottom: 0.35rem;
}

.assessment-disclaimer {
    background: rgba(22, 140, 131, 0.08);
    border: 1px solid rgba(85, 214, 194, 0.2);
    border-radius: var(--radius-sm);
    padding: 0.75rem 1rem;
    font-size: 0.78rem;
    color: var(--text-muted);
    line-height: 1.6;
    margin-top: 1.25rem;
}

/* Typing indicator */
.typing-indicator {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    color: var(--text-muted);
    font-size: 0.82rem;
    padding: 0.4rem 0 0.4rem 0;
}

.typing-dot {
    width: 6px;
    height: 6px;
    background: var(--primary-teal);
    border-radius: 50%;
    animation: typingPulse 1.2s infinite;
}

.typing-dot:nth-child(2) { animation-delay: 0.2s; }
.typing-dot:nth-child(3) { animation-delay: 0.4s; }

@keyframes typingPulse {
    0%, 60%, 100% { opacity: 0.3; transform: scale(0.85); }
    30%            { opacity: 1;   transform: scale(1);    }
}

/* Input composer area */
.composer-area {
    background: var(--card-bg);
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    padding: 0.75rem 1rem 0.5rem 1rem;
    margin-top: 0.5rem;
}

/* Responsive: stack on mobile */
@media (max-width: 900px) {
    .chat-bubble { max-width: 94%; }
    .consult-header { flex-direction: column; align-items: flex-start; }
    .consult-header-right { flex-wrap: wrap; }
}

/* ── Phase 5: Medical Document Analyzer & Action Plan ─────────────────────── */
.doc-section-card {
    background: var(--card-bg);
    border: 1px solid var(--border-card);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    margin-bottom: 1.5rem;
    box-shadow: var(--shadow-card);
}

.doc-section-title {
    font-size: 1.18rem;
    font-weight: 700;
    color: var(--white);
    margin: 0 0 0.5rem 0;
    display: flex;
    align-items: center;
    gap: 0.6rem;
}

.doc-section-subtitle {
    font-size: 0.88rem;
    color: var(--text-muted);
    margin: 0 0 1.25rem 0;
    line-height: 1.5;
}

/* Safety disclaimer alert */
.doc-safety-alert {
    background: rgba(18, 59, 58, 0.4);
    border: 1px solid var(--primary-teal);
    border-radius: var(--radius-md);
    padding: 0.9rem 1.2rem;
    margin-bottom: 1.5rem;
    display: flex;
    align-items: flex-start;
    gap: 0.85rem;
}

.doc-safety-icon {
    font-size: 1.35rem;
    color: var(--soft-cyan);
    flex-shrink: 0;
    line-height: 1.2;
}

.doc-safety-text {
    font-size: 0.83rem;
    color: #D1E7E4;
    line-height: 1.55;
    margin: 0;
}

/* Source facts vs AI distinction badge */
.source-facts-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: rgba(59, 130, 246, 0.15);
    border: 1px solid rgba(59, 130, 246, 0.35);
    color: #93C5FD;
    padding: 0.3rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-bottom: 0.85rem;
}

.ai-plan-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: rgba(22, 140, 131, 0.2);
    border: 1px solid var(--primary-teal);
    color: var(--soft-cyan);
    padding: 0.3rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-bottom: 0.85rem;
}

/* Extracted Results Table */
.medicare-table-container {
    width: 100%;
    overflow-x: auto;
    border: 1px solid var(--border-subtle);
    border-radius: var(--radius-md);
    background: #111a28;
    margin: 1rem 0 1.5rem 0;
}

.medicare-lab-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
    text-align: left;
}

.medicare-lab-table th {
    background: #162234;
    color: var(--text-muted);
    font-weight: 600;
    padding: 0.85rem 1rem;
    border-bottom: 1px solid var(--border-card);
    text-transform: uppercase;
    font-size: 0.75rem;
    letter-spacing: 0.05em;
}

.medicare-lab-table td {
    padding: 0.8rem 1rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.08);
    color: var(--text-primary);
    vertical-align: middle;
}

.medicare-lab-table tr:hover {
    background: rgba(25, 37, 56, 0.6);
}

.medicare-lab-table tr.highlight-abnormal {
    background: rgba(239, 68, 68, 0.06);
}

/* Status / Flag Pills */
.flag-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.2rem 0.65rem;
    border-radius: 9999px;
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}

.flag-pill-normal {
    background: rgba(16, 185, 129, 0.15);
    color: #34D399;
    border: 1px solid rgba(16, 185, 129, 0.35);
}

.flag-pill-high {
    background: rgba(245, 158, 11, 0.15);
    color: #FBBF24;
    border: 1px solid rgba(245, 158, 11, 0.4);
}

.flag-pill-low {
    background: rgba(59, 130, 246, 0.15);
    color: #93C5FD;
    border: 1px solid rgba(59, 130, 246, 0.4);
}

.flag-pill-abnormal {
    background: rgba(249, 115, 22, 0.15);
    color: #FB923C;
    border: 1px solid rgba(249, 115, 22, 0.4);
}

.flag-pill-critical {
    background: rgba(239, 68, 68, 0.2);
    color: #F87171;
    border: 1px solid rgba(239, 68, 68, 0.5);
    animation: criticalPulse 1.8s infinite;
}

@keyframes criticalPulse {
    0%, 100% { opacity: 1; }
    50%      { opacity: 0.7; }
}

.flag-pill-unspecified {
    background: rgba(148, 163, 184, 0.12);
    color: var(--text-muted);
    border: 1px solid rgba(148, 163, 184, 0.2);
}

/* Priority Assessment Cards */
.priority-tier-card {
    background: #141f30;
    border-radius: var(--radius-md);
    padding: 1.15rem;
    height: 100%;
    border-top: 3px solid transparent;
}

.tier-normal {
    border-top-color: #10B981;
    border: 1px solid rgba(16, 185, 129, 0.25);
}

.tier-followup {
    border-top-color: #F59E0B;
    border: 1px solid rgba(245, 158, 11, 0.25);
}

.tier-prompt {
    border-top-color: #EF4444;
    border: 1px solid rgba(239, 68, 68, 0.3);
}

.priority-tier-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.85rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid rgba(148, 163, 184, 0.1);
}

.priority-tier-title {
    font-size: 0.92rem;
    font-weight: 700;
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.4rem;
}

.priority-tier-count {
    background: rgba(255, 255, 255, 0.08);
    padding: 0.15rem 0.5rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    color: var(--text-muted);
    font-weight: 600;
}

.priority-item-box {
    background: rgba(25, 37, 56, 0.7);
    border-radius: var(--radius-sm);
    padding: 0.65rem 0.85rem;
    margin-bottom: 0.6rem;
    border: 1px solid rgba(148, 163, 184, 0.09);
}

.priority-item-name {
    font-size: 0.84rem;
    font-weight: 600;
    color: var(--white);
    margin: 0 0 0.2rem 0;
}

.priority-item-desc {
    font-size: 0.77rem;
    color: var(--text-muted);
    margin: 0;
    line-height: 1.45;
}

/* Question to ask doctor */
.doctor-question-card {
    background: rgba(22, 140, 131, 0.08);
    border: 1px solid rgba(85, 214, 194, 0.2);
    border-radius: var(--radius-md);
    padding: 0.85rem 1.15rem;
    margin-bottom: 0.75rem;
    display: flex;
    align-items: flex-start;
    gap: 0.75rem;
}

.doctor-question-icon {
    color: var(--soft-cyan);
    font-size: 1.15rem;
    flex-shrink: 0;
    margin-top: 0.1rem;
}

.doctor-question-text {
    font-size: 0.87rem;
    color: var(--text-primary);
    margin: 0;
    line-height: 1.5;
}

/* Saved Reports Cards */
.saved-report-row {
    background: #152033;
    border: 1px solid var(--border-card);
    border-radius: var(--radius-md);
    padding: 1.1rem 1.35rem;
    margin-bottom: 0.85rem;
    display: flex;
    align-items: center;
    justify-content: space-between;
    box-shadow: var(--shadow-card);
    transition: border-color 0.2s ease;
}

.saved-report-row:hover {
    border-color: var(--primary-teal);
}

.saved-report-info {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
}

.saved-report-title {
    font-size: 1rem;
    font-weight: 600;
    color: var(--white);
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.saved-report-meta {
    font-size: 0.78rem;
    color: var(--text-muted);
    display: flex;
    align-items: center;
    gap: 0.85rem;
}
</style>
"""


def inject_global_css() -> None:
    """Inject the global MEDICARE design system stylesheet into the Streamlit app."""
    import streamlit as st
    st.markdown(GLOBAL_CSS, unsafe_allow_html=True)
