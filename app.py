import streamlit as st
import json
import csv
import logging
import sqlite3
import uuid
from io import StringIO
from datetime import datetime
from html import escape
import pandas as pd
from PIL import Image, UnidentifiedImageError
from db import clear_scans, get_scans, init_db, save_scan
from pdf_report import generate_scan_pdf as build_scan_pdf
from disease_data import DISEASE_INFO
from model_utils import load_classes, predict_disease

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="PlantCare AI",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded"
)

performance_logger = logging.getLogger("plantcare.performance")
performance_logger.setLevel(logging.INFO)

try:
    init_db()
except sqlite3.Error as error:
    performance_logger.exception("Unable to initialize the scan history database")
    st.error(f"Unable to initialize scan history storage: {error}")
    st.stop()

PAGES = [
    "Dashboard",
    "Disease Scanner",
    "Disease Library",
    "Analytics",
    "History",
    "Agricultural Assistant",
    "About"
]

PAGE_ICONS = {
    "Dashboard": "🏠",
    "Disease Scanner": "🔬",
    "Disease Library": "📚",
    "Analytics": "📊",
    "History": "🕘",
    "Agricultural Assistant": "🌱",
    "About": "ℹ️"
}

# ---------------- SESSION STATE ----------------
DEFAULTS = {
    "light_mode": True,
    "history": [],
    "scan_result": None,
    "scan_image": None,
    "chat_history": [],
    "latest_scan_context": None,
    "selected_page": "Dashboard",
    "confirm_clear_history": False,
    "clear_history_origin": "",
    "history_search": ""
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ---------------- LOAD CLASS NAMES ----------------
try:
    CLASS_NAMES = load_classes()

    if len(CLASS_NAMES) != 17 or len(set(CLASS_NAMES)) != 17:
        raise ValueError("class_names.json must contain 17 unique class names.")

    if set(CLASS_NAMES) != set(DISEASE_INFO):
        raise ValueError(
            "class_names.json and the disease information database do not match."
        )

except (OSError, json.JSONDecodeError, ValueError) as error:
    st.error(f"Unable to load the disease class list: {error}")
    st.stop()


# ---------------- HELPER FUNCTIONS ----------------
def page_heading(title, subtitle):
    st.markdown(
        f"""
        <div class="pc-page-heading" style="margin-bottom:22px;">
            <div class="pc-small-label" style="margin-bottom:8px;">
                PLANTCARE AI
            </div>
            <h1 class="pc-page-title" style="margin:0;">{escape(title)}</h1>
            <p class="pc-page-subtitle" style="margin-top:8px;">
                {escape(subtitle)}
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )


def get_disease_details(class_name):
    if class_name in DISEASE_INFO:
        return DISEASE_INFO[class_name]

    readable = class_name.replace("___", " - ").replace("_", " ")
    return {
        "crop": readable.split(" - ")[0],
        "disease": readable.split(" - ")[-1],
        "symptoms": "Refer to a local agricultural expert for symptom confirmation.",
        "cause": "The model identified this disease category.",
        "treatment": "Confirm the diagnosis before selecting a treatment.",
        "prevention": "Maintain field hygiene and monitor crop health."
    }


def reset_scan():
    st.session_state.scan_result = None
    st.session_state.scan_image = None


def load_scan_history():
    try:
        return [
            dict(scan, **{"class": scan["class_name"]})
            for scan in get_scans()
        ]
    except sqlite3.Error as error:
        performance_logger.exception("Unable to load scan history")
        st.error(f"Unable to load scan history from the database: {error}")
        st.stop()


def clear_scan_history():
    try:
        clear_scans()
    except sqlite3.Error as error:
        performance_logger.exception("Unable to clear scan history")
        st.error(f"Unable to clear scan history from the database: {error}")
        return False

    st.session_state.history = []
    st.session_state.latest_scan_context = None
    st.session_state.scan_result = None
    st.session_state.scan_image = None
    st.session_state.confirm_clear_history = False
    st.session_state.clear_history_origin = ""
    return True


scan_history = load_scan_history()


# ---------------- PDF REPORT FUNCTION ----------------
def generate_scan_pdf(result, image):
    return build_scan_pdf(
        result,
        image,
        disease_details=get_disease_details(result["class"])
    )
# ---------------- CUSTOM THEME ----------------
st.markdown("""
<style>
:root {
    --pc-green: #36b875;
    --pc-light-green: #70dfa0;
    --pc-bg: #07100b;
    --pc-card: #102017;
    --pc-border: rgba(112,223,160,.20);
    --pc-muted: #a9bdad;
}

.stApp {
    background:
        radial-gradient(ellipse at 75% 0%, rgba(43,157,88,.16), transparent 40%),
        #07100b;
    color: #f2f7f1;
}

.main .block-container {
    max-width: 1480px;
    padding: 1.5rem 2.2rem 2.5rem;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #102017, #08120c);
    border-right: 1px solid rgba(112,223,160,.15);
}

[data-testid="stMetric"] {
    background: linear-gradient(145deg, #16291d, #0d1b12);
    border: 1px solid var(--pc-border);
    border-radius: 15px;
    padding: 16px;
}

[data-testid="stMetricValue"] {
    color: #70dfa0;
    font-weight: 750;
}

[data-testid="stMetricLabel"] {
    color: #a9bdad;
}

.stButton > button,
.stDownloadButton > button {
    background: linear-gradient(135deg, #229357, #197345);
    color: white;
    border: 1px solid rgba(126,224,158,.25);
    border-radius: 11px;
    min-height: 43px;
    font-weight: 650;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: #2aae67;
    color: white;
    border-color: #70dfa0;
}

[data-testid="stFileUploaderDropzone"] {
    background: #102017;
    border: 1px dashed #36b875;
    border-radius: 16px;
}

.pc-card {
    background: linear-gradient(145deg, #16291d, #0d1b12);
    border: 1px solid rgba(112,223,160,.18);
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 15px;
}

.pc-brand {
    font-size: 23px;
    font-weight: 800;
    color: #f2f7f1;
}
.pc-brand span { color: #70dfa0; }
.pc-page-title { color: #f2f7f1; }
.pc-page-subtitle { color: #9caf9f; }

.pc-small-label {
    color: #70dfa0;
    font-size: 12px;
    font-weight: 750;
    letter-spacing: 2px;
}

.pc-muted {
    color: #a9bdad;
}

.pc-success {
    color: #70dfa0;
    font-weight: 700;
}

.pc-warning {
    color: #f5c76b;
    font-weight: 700;
}

.pc-danger {
    color: #ff8585;
    font-weight: 700;
}

[data-testid="stProgressBar"] > div > div {
    background-color: #36b875;
}

hr {
    border-color: rgba(112,223,160,.15);
}

@media (max-width: 800px) {
    .main .block-container { padding: 1rem .85rem 1.8rem; }
    [data-testid="stMetric"] { min-height: 90px; padding: 12px; }
    [data-testid="stMetricValue"] { font-size: 1.35rem; }
    .pc-card { padding: 15px; }
}
</style>
""", unsafe_allow_html=True)


# ---------------- LIGHT MODE THEME ----------------
if st.session_state.light_mode:
    st.markdown("""
    <style>
    :root {
        color-scheme: light;
        --pc-green: #187342;
        --pc-light-green: #24784a;
        --pc-bg: #f3f7f2;
        --pc-card: #ffffff;
        --pc-border: rgba(34, 91, 48, .17);
        --pc-muted: #526b57;
    }

    .stApp,
    [data-testid="stAppViewContainer"] {
        background:
            radial-gradient(ellipse at 82% 0%, rgba(196, 220, 179, .28), transparent 34%),
            #f5f7f1 !important;
        color: #20372a !important;
    }

    .main .block-container {
        max-width: 1360px;
        padding: 2rem 2.4rem 3rem;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #e8f1e7, #f5f8f3) !important;
        border-right-color: rgba(34, 91, 48, .16) !important;
    }

    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span {
        color: #314b37 !important;
    }

    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
        color: #526b57 !important;
    }

    .pc-card {
        background: linear-gradient(145deg, #ffffff, #f0f5ed) !important;
        border-color: rgba(38, 89, 56, .15) !important;
        border-radius: 18px !important;
        box-shadow: 0 8px 24px rgba(35, 75, 43, .055) !important;
    }

    .pc-page-heading {
        border-left: 4px solid #6f9e66;
        padding-left: 16px;
    }

    .pc-card h2, .pc-card h3,
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4 {
        color: #20372a !important;
    }

    .pc-card h2 span { color: #187342 !important; }
    .pc-card p, .pc-muted,
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {
        color: #526b57 !important;
    }

    .pc-brand, .pc-page-title { color: #20372a !important; }
    .pc-brand span { color: #187342 !important; }
    .pc-page-subtitle { color: #526b57 !important; }
    .pc-small-label, .pc-success { color: #187342 !important; }
    .pc-small-label { letter-spacing: 1.6px !important; }

    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #ffffff, #edf5ec) !important;
        border-color: rgba(34, 91, 48, .16) !important;
    }

    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] p { color: #526b57 !important; }
    [data-testid="stMetricValue"] { color: #187342 !important; }
    [data-testid="stMetric"] {
        border-radius: 16px !important;
        box-shadow: 0 5px 16px rgba(35, 75, 43, .04);
    }

    [data-testid="stFileUploaderDropzone"] {
        background: #ffffff !important;
        color: #20372a !important;
    }

    [data-testid="stFileUploaderDropzone"] p,
    [data-testid="stFileUploaderDropzone"] small { color: #526b57 !important; }

    [data-testid="stTextInput"] label,
    [data-testid="stSelectbox"] label,
    [data-testid="stMultiSelect"] label,
    [data-testid="stRadio"] > label,
    [data-testid="stFileUploader"] label { color: #314b37 !important; }

    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    [data-testid="stChatInput"] textarea {
        background: #ffffff !important;
        color: #20372a !important;
        border-color: rgba(34, 91, 48, .24) !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"],
    [data-testid="stMultiSelect"] [data-baseweb="select"] {
        background: #ffffff !important;
        color: #20372a !important;
    }

    [data-testid="stAlert"] p { color: #20372a !important; }

    [data-testid="stExpander"] {
        background: #ffffff !important;
        border-color: rgba(34, 91, 48, .16) !important;
    }

    [data-testid="stTabs"] button[role="tab"] {
        color: #526b57 !important;
        font-weight: 650;
    }

    [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        color: #187342 !important;
    }

    [data-testid="stDataFrame"],
    [data-testid="stTable"] { color: #20372a !important; }

    [data-testid="stChatMessage"] {
        background: #ffffff !important;
        border: 1px solid rgba(34, 91, 48, .13);
    }

    [data-testid="stVegaLiteChart"],
    [data-testid="stArrowVegaLiteChart"] { background: #ffffff !important; }

    hr { border-color: rgba(34, 91, 48, .16) !important; }

    @media (max-width: 800px) {
        .main .block-container { padding: 1.2rem .9rem 2rem; }
    }
    </style>
    """, unsafe_allow_html=True)

# ---------------- POLISHED INTERFACE LAYER ----------------
if st.session_state.light_mode:
    st.markdown("""
    <style>
    :root { --ui-ink:#173b2b; --ui-muted:#657b6b; --ui-paper:#f5f7ef;
            --ui-line:rgba(28,75,49,.12); --ui-accent:#b9e769; }
    [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
        font-family: "Aptos", "Trebuchet MS", sans-serif;
    }
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4,
    [data-testid="stMetricValue"] {
        font-family: "Georgia", "Palatino Linotype", serif;
        letter-spacing: -0.035em;
    }
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stCaptionContainer"] p { line-height: 1.65; }
    .stApp, [data-testid="stAppViewContainer"] {
        background: radial-gradient(ellipse at 82% 4%,rgba(208,228,172,.34),transparent 30%),
                    radial-gradient(ellipse at 5% 55%,rgba(225,235,215,.55),transparent 32%),
                    #f5f7ef !important;
    }
    .main .block-container { max-width:1440px; padding-top:1.45rem; }
    [data-testid="stSidebar"] { background:#edf2e8 !important; }
    .pc-page-heading { border:0; padding:0 0 4px 2px; margin-bottom:26px !important; }
    .pc-page-heading:before { content:"FIELD NOTES  /  PLANT INTELLIGENCE"; display:block;
        color:#65826b; font-size:10px; letter-spacing:2.1px; font-weight:800; margin-bottom:10px; }
    .pc-page-title { font-family:Georgia,serif; letter-spacing:-1.4px; font-size:clamp(2.2rem,4vw,3.35rem); }
    .pc-page-subtitle { font-size:15px; }
    .pc-card, [data-testid="stMetric"], [data-testid="stExpander"] {
        border-radius:20px !important; border:1px solid var(--ui-line) !important;
        box-shadow:0 12px 32px rgba(36,68,43,.055) !important;
    }
    [data-testid="stMetric"] { padding:19px 20px !important; background:rgba(255,255,252,.82) !important; }
    [data-testid="stMetricLabel"] p { font-size:12px !important; letter-spacing:.4px; }
    [data-testid="stMetricValue"] { font-family:Georgia,serif; font-size:2rem !important; }
    .stButton > button, .stDownloadButton > button { border-radius:12px; min-height:46px;
        box-shadow:0 5px 13px rgba(24,110,67,.13); transition:transform .18s ease, box-shadow .18s ease; }
    .stButton > button:hover, .stDownloadButton > button:hover { transform:translateY(-2px); box-shadow:0 9px 18px rgba(24,110,67,.17); }
    [data-testid="stFileUploaderDropzone"] { border-radius:18px !important; padding:24px !important; }
    [data-testid="stRadio"] label { border-radius:11px; }
    .pc-hero { position:relative; overflow:hidden; min-height:286px; padding:32px 34px;
        border-radius:24px; color:#f4f5e9; background:linear-gradient(118deg,#163b2e 0%,#214e39 58%,#315c3b 100%);
        box-shadow:0 18px 40px rgba(30,68,44,.18); }
    .pc-hero:after { content:""; position:absolute; width:310px;height:310px;right:-32px;top:-76px;
        border-radius:50%; background:radial-gradient(circle at 42% 42%,#d3ed8c 0 2%,#86b85e 3% 17%,#477b48 18% 39%,#264f3c 40% 61%,transparent 62%);
        opacity:.95; }
    .pc-hero:before { content:""; position:absolute; width:250px;height:1px;right:0;top:50%;
        transform:rotate(-42deg); background:rgba(234,244,202,.54); z-index:1; }
    .pc-hero-copy { position:relative; z-index:2; max-width:610px; }
    .pc-hero-kicker { color:#d4ee9b; font-size:10px; font-weight:800; letter-spacing:2.4px; }
    .pc-hero h2 { color:#fffdf1 !important; font:500 clamp(2rem,3.3vw,3.05rem)/1.05 Georgia,serif; letter-spacing:-1px; margin:15px 0 13px; }
    .pc-hero p { color:#d4e2d2 !important; max-width:510px; font-size:15px; line-height:1.65; }
    .pc-hero-stats { display:flex; gap:22px; margin-top:24px; color:#e2efcf; font-size:11px; font-weight:700; letter-spacing:.35px; }
    .pc-hero-stats span:before { content:"•"; color:#c7e878; margin-right:8px; }
    .pc-section-label { color:#64806a; font-size:10px; letter-spacing:1.9px; font-weight:800; margin:23px 0 10px; }
    .pc-result-intro { margin:30px 0 16px; }
    .pc-result-intro > span, .pc-result-eyebrow { color:#60816a; font-size:10px; font-weight:800; letter-spacing:1.8px; }
    .pc-result-intro h2 { font:500 2rem Georgia,serif; color:#1d3d2b; margin:7px 0 3px; }
    .pc-result-intro p, .pc-result-subtitle { color:#657b6b; font-size:13px; margin:0; }
    .pc-diagnosis { padding:27px !important; background:linear-gradient(140deg,#fff,#f0f5e9) !important; }
    .pc-diagnosis h2 { font:500 clamp(1.7rem,3vw,2.5rem) Georgia,serif; letter-spacing:-.04em; }
    .pc-confidence { display:flex; align-items:baseline; gap:9px; margin-top:18px; }
    .pc-confidence strong { color:#1d7447; font:500 2.1rem Georgia,serif; }
    .pc-confidence span { color:#69806d; font-size:12px; }
    .pc-prediction { margin:10px 0; padding:13px 16px; background:rgba(255,255,252,.8); border:1px solid var(--ui-line); border-radius:14px; }
    .pc-prediction-head { display:flex; justify-content:space-between; gap:10px; color:#294c35; font-size:13px; }
    .pc-prediction-head span { color:#32764d; font-weight:750; }
    .pc-prediction-track { height:6px; margin-top:10px; background:#e4ecdf; border-radius:99px; overflow:hidden; }
    .pc-prediction-track i { display:block; height:100%; border-radius:99px; background:linear-gradient(90deg,#65a56d,#b8da72); }
    @media(max-width:800px) { .pc-hero {padding:26px 23px; min-height:250px;} .pc-hero:after {opacity:.3;right:-130px;} .pc-hero-stats{gap:10px;flex-wrap:wrap;} }
    </style>
    """, unsafe_allow_html=True)
else:
    st.markdown("""
    <style>
    [data-testid="stAppViewContainer"], [data-testid="stSidebar"] {
        font-family: "Aptos", "Trebuchet MS", sans-serif;
    }
    [data-testid="stMarkdownContainer"] h1,
    [data-testid="stMarkdownContainer"] h2,
    [data-testid="stMarkdownContainer"] h3,
    [data-testid="stMarkdownContainer"] h4,
    [data-testid="stMetricValue"] {
        font-family: "Georgia", "Palatino Linotype", serif;
        letter-spacing: -0.035em;
    }
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stCaptionContainer"] p { line-height: 1.65; }
    .pc-page-title { font-family:Georgia,serif; letter-spacing:-1.2px; }
    .pc-result-intro { margin:30px 0 16px; }
    .pc-result-intro > span, .pc-result-eyebrow { color:#a9d28b; font-size:10px; font-weight:800; letter-spacing:1.8px; }
    .pc-result-intro h2 { font:500 2rem Georgia,serif; color:#e2ece2; margin:7px 0 3px; }
    .pc-result-intro p, .pc-result-subtitle, .pc-confidence span { color:#b7c8b9; font-size:13px; margin:0; }
    .pc-diagnosis { padding:27px !important; background:linear-gradient(140deg,#17291e,#102017) !important; }
    .pc-diagnosis h2 { font:500 clamp(1.7rem,3vw,2.5rem) Georgia,serif; letter-spacing:-.04em; color:#f3f6ed !important; }
    .pc-confidence { display:flex; align-items:baseline; gap:9px; margin-top:18px; }
    .pc-confidence strong { color:#a9d987; font:500 2.1rem Georgia,serif; }
    .pc-prediction { margin:10px 0; padding:13px 16px; background:#13251a; border:1px solid rgba(112,223,160,.18); border-radius:14px; }
    .pc-prediction-head { display:flex; justify-content:space-between; gap:10px; color:#e2ece2; font-size:13px; }
    .pc-prediction-head span { color:#a9d987; font-weight:750; }
    .pc-prediction-track { height:6px; margin-top:10px; background:#26392b; border-radius:99px; overflow:hidden; }
    .pc-prediction-track i { display:block; height:100%; border-radius:99px; background:linear-gradient(90deg,#65a56d,#b8da72); }
    .pc-card, [data-testid="stMetric"] { border-radius:20px !important; }
    .pc-hero { position:relative; overflow:hidden; min-height:286px; padding:32px 34px; border-radius:24px;
        color:#f4f5e9; background:linear-gradient(118deg,#163b2e,#315c3b); }
    .pc-hero:after { content:""; position:absolute; width:310px;height:310px;right:-32px;top:-76px;border-radius:50%;
        background:radial-gradient(circle at 42% 42%,#d3ed8c 0 2%,#86b85e 3% 17%,#477b48 18% 39%,#264f3c 40% 61%,transparent 62%); }
    .pc-hero-copy {position:relative;z-index:2;max-width:610px}.pc-hero-kicker{color:#d4ee9b;font-size:10px;font-weight:800;letter-spacing:2.4px}
    .pc-hero h2{color:#fffdf1!important;font:500 clamp(2rem,3.3vw,3.05rem)/1.05 Georgia,serif;margin:15px 0}
    .pc-hero p{color:#d4e2d2!important;max-width:510px;line-height:1.65}.pc-hero-stats{display:flex;gap:22px;margin-top:24px;color:#e2efcf;font-size:11px;font-weight:700}
    .pc-hero-stats span:before{content:"•";color:#c7e878;margin-right:8px}
    </style>
    """, unsafe_allow_html=True)


# ---------------- SIDEBAR ----------------
with st.sidebar:

    st.markdown(
        """
        <div style="padding:10px 5px 18px;">
            <div style="font-size:38px;">🌿</div>
            <div class="pc-brand">PlantCare <span>AI</span></div>
            <div style="font-size:11px;letter-spacing:2px;color:#9caf9f;">
                INTELLIGENT PLANT HEALTH
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.divider()
    st.toggle("☀️ Light theme", key="light_mode")

    st.markdown(
        "<p style='font-size:11px;letter-spacing:2px;color:#70dfa0;font-weight:800;'>MAIN MENU</p>",
        unsafe_allow_html=True
    )

    selected_page = st.radio(
        "Navigation",
        PAGES,
        format_func=lambda page: f"{PAGE_ICONS[page]}  {page}",
        key="selected_page",
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown(
        """
        <div style="background:#16291d;border:1px solid rgba(112,223,160,.2);
        border-radius:13px;padding:14px;">
            <div style="font-size:12px;color:#70dfa0;font-weight:800;">
                🌱 PLANTCARE AI
            </div>
            <div style="font-size:12px;color:#a9bdad;margin-top:6px;">
                AI-powered plant disease detection and crop health guidance.
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.write("")

    if not st.session_state.confirm_clear_history:
        if st.button("🗑️ Clear Scan History", width="stretch"):
            st.session_state.confirm_clear_history = True
            st.session_state.clear_history_origin = "sidebar"
            st.rerun()
    elif st.session_state.clear_history_origin == "sidebar":
        st.warning("Clear all saved scan records?")
        confirm_col, cancel_col = st.columns(2)
        if confirm_col.button("Clear", type="primary", width="stretch"):
            if clear_scan_history():
                st.success("Scan history cleared.")
                st.rerun()
        if cancel_col.button("Cancel", width="stretch"):
            st.session_state.confirm_clear_history = False
            st.session_state.clear_history_origin = ""
            st.rerun()

    st.caption("PlantCare AI • Version 1.1")

# ---------------- DASHBOARD ----------------
if selected_page == "Dashboard":

    page_heading(
        "Plant Health Dashboard",
        "Monitor crop health, detect diseases and explore intelligent plant care."
    )

    total_scans = len(scan_history)

    healthy_scans = sum(
        1 for item in scan_history
        if get_disease_details(item["class"])["disease"].lower() == "healthy"
    )

    disease_scans = total_scans - healthy_scans

    average_confidence = (
        sum(item["confidence"] for item in scan_history)
        / total_scans * 100
        if total_scans else 0
    )

    # ---------------- METRICS ----------------
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "Total Scans",
            total_scans,
            help="Total plant images scanned across all sessions."
        )

    with col2:
        st.metric(
            "Healthy Plants",
            healthy_scans
        )

    with col3:
        st.metric(
            "Disease Detected",
            disease_scans
        )

    with col4:
        st.metric(
            "Average Confidence",
            f"{average_confidence:.1f}%"
        )

    st.write("")

    # ---------------- HERO SECTION ----------------
    st.markdown(
        """
        <div class="pc-hero">
            <div class="pc-hero-copy">
                <div class="pc-hero-kicker">A CLEARER VIEW OF CROP HEALTH</div>
                <h2>Every leaf has<br>a story to tell.</h2>
                <p>Turn a simple photo into a thoughtful first check. Spot likely concerns,
                understand what you’re seeing, and find a practical next step.</p>
                <div class="pc-hero-stats"><span>17 classes</span><span>3 crop families</span><span>Care guidance included</span></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )
    action_col, note_col = st.columns([1, 2], vertical_alignment="center")
    with action_col:
        st.button(
            "Open the leaf scanner  →",
            width="stretch",
            type="primary",
            on_click=lambda: st.session_state.update({"selected_page": "Disease Scanner"})
        )
    with note_col:
        st.caption("A quick screening tool for tomato, potato and corn leaves. Clear, well-lit photos work best.")

    st.write("")
    # ---------------- MODEL INFORMATION ----------------
    st.subheader("Model Overview")

    model_col1, model_col2, model_col3 = st.columns(3)

    with model_col1:
        st.markdown(
            """
            <div class="pc-card">
                <div style="font-size:30px;">🧠</div>
                <h3>MobileNetV2</h3>
                <p class="pc-muted">Transfer learning architecture</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with model_col2:
        st.markdown(
            """
            <div class="pc-card">
                <div style="font-size:30px;">🍃</div>
                <h3>17 Classes</h3>
                <p class="pc-muted">Tomato, Potato and Corn</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    with model_col3:
        st.markdown(
            """
            <div class="pc-card">
                <div style="font-size:30px;">📷</div>
                <h3>Image Analysis</h3>
                <p class="pc-muted">224 × 224 image input</p>
            </div>
            """,
            unsafe_allow_html=True
        )

    if scan_history:
        disease_counts = {}
        crop_counts = {crop: 0 for crop in ("Tomato", "Potato", "Corn")}

        for item in scan_history:
            item_details = get_disease_details(item["class"])
            crop_counts[item_details["crop"]] += 1

            if item_details["disease"].lower() != "healthy":
                disease_name = (
                    f"{item_details['crop']} — {item_details['disease']}"
                )
                disease_counts[disease_name] = (
                    disease_counts.get(disease_name, 0) + 1
                )

        disease_chart_col, crop_chart_col = st.columns(2, gap="medium")

        with disease_chart_col:
            with st.container(border=True):
                st.markdown("#### Disease distribution")
                if disease_counts:
                    st.bar_chart(disease_counts, color="#70dfa0")
                else:
                    st.caption("No disease-class scans recorded yet.")

        with crop_chart_col:
            with st.container(border=True):
                st.markdown("#### Crop-wise scans")
                st.bar_chart(crop_counts, color="#c3ee88")

    st.write("")

    # ---------------- RECENT ACTIVITY ----------------
    st.subheader("Recent Scan Activity")

    if scan_history:

        recent_items = scan_history[:5]

        for item in recent_items:

            details = get_disease_details(item["class"])

            scan_col1, scan_col2, scan_col3 = st.columns(
                [2, 2, 1]
            )

            with scan_col1:
                st.write(
                    f"🌿 **{details['crop']} — {details['disease']}**"
                )

            with scan_col2:
                st.caption(item["timestamp"])

            with scan_col3:
                st.write(
                    f"**{item['confidence'] * 100:.1f}%**"
                )

            st.divider()

    else:
        st.info(
            "No scans yet. Open Disease Scanner to analyse your first plant image."
        )

# =========================================================
# DISEASE SCANNER
# =========================================================

elif selected_page == "Disease Scanner":

    page_heading(
        "AI Disease Scanner",
        "Upload a plant leaf image to identify possible diseases."
    )

    st.markdown(
        """
        <div class="pc-card">
            <div class="pc-small-label">HOW IT WORKS</div>
            <h3>Three simple steps</h3>
            <p class="pc-muted">
                1. Upload a clear leaf image.
                &nbsp;&nbsp; 2. Run AI analysis.
                &nbsp;&nbsp; 3. View results and download your report.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    left, right = st.columns([1.1, 0.9], gap="large")

    with left:

        st.subheader("Upload Leaf Image")

        uploaded_file = st.file_uploader(
            "Choose a JPG, JPEG or PNG image",
            type=["jpg", "jpeg", "png"],
            key="plant_image_uploader"
        )

        if uploaded_file is not None:

            try:
                image = Image.open(uploaded_file).convert("RGB")

                st.image(
                    image,
                    caption="Uploaded Plant Leaf",
                    width="stretch"
                )

                if st.button(
                    "🔬 Analyse Plant Image",
                    width="stretch",
                    type="primary"
                ):
                    try:
                        with st.spinner(
                            "Loading the model if needed and analysing your image..."
                        ):
                            result = predict_disease(image, CLASS_NAMES)

                    except Exception as error:
                        performance_logger.exception(
                            "Plant image analysis failed"
                        )
                        st.error(
                            "Plant image analysis failed. Check that the trained model "
                            f"and TensorFlow are available. Details: {error}"
                        )

                    else:
                        result["image_name"] = uploaded_file.name
                        result["report_id"] = (
                            f"PC-{datetime.now():%Y%m%d}-"
                            f"{uuid.uuid4().hex[:8].upper()}"
                        )

                        try:
                            save_scan(result)
                        except sqlite3.Error as error:
                            performance_logger.exception(
                                "Unable to save successful plant scan"
                            )
                            st.error(
                                "Prediction completed, but its result could not "
                                f"be saved to scan history: {error}"
                            )

                        st.session_state.scan_result = result
                        st.session_state.scan_image = image.copy()

                        details = get_disease_details(result["class"])

                        st.session_state.latest_scan_context = {
                            "crop": details["crop"],
                            "disease": details["disease"],
                            "confidence": result["confidence"],
                            "symptoms": details["symptoms"],
                            "cause": details["cause"],
                            "treatment": details["treatment"],
                            "prevention": details["prevention"]
                        }

            except (
                UnidentifiedImageError,
                OSError,
                Image.DecompressionBombError
            ) as error:
                performance_logger.warning(
                    "Uploaded image could not be decoded: %s",
                    error
                )
                st.error(
                    "Unable to read this image. Please upload a valid image."
                )

    with right:

        st.subheader("Scanning Guidelines")

        st.markdown(
            """
            <div class="pc-card">
                <h3>📸 Image Quality</h3>
                <p class="pc-muted">
                    Use a clear, well-lit photograph of a plant leaf.
                </p>
                <hr>
                <h3>🍃 Leaf Visibility</h3>
                <p class="pc-muted">
                    Keep the leaf visible and avoid unnecessary background objects.
                </p>
                <hr>
                <h3>🔍 Focus</h3>
                <p class="pc-muted">
                    Avoid blurry or extremely distant images.
                </p>
                <hr>
                <h3>⚠️ Important</h3>
                <p class="pc-muted">
                    AI predictions are screening results and should be
                    confirmed before taking major crop treatment decisions.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

    # =====================================================
    # PREDICTION RESULT
    # =====================================================

    if st.session_state.scan_result is not None:

        result = st.session_state.scan_result
        details = get_disease_details(result["class"])

        st.markdown('<div class="pc-result-intro"><span>FIELD SCAN COMPLETE</span><h2>Analysis results</h2><p>Review the leading match, confidence and practical follow-up.</p></div>', unsafe_allow_html=True)

        result_left, result_right = st.columns([1, 1.2])

        with result_left:

            if st.session_state.scan_image is not None:
                st.image(
                    st.session_state.scan_image,
                    caption="Analysed Leaf",
                    width="stretch"
                )

        with result_right:

            confidence_percent = result["confidence"] * 100

            st.markdown(
                f"""
                <div class="pc-card pc-diagnosis">
                    <div class="pc-result-eyebrow">PRIMARY MATCH / {escape(details['crop']).upper()}</div>
                    <h2 style="margin-top:12px;">
                        {escape(details['disease'])}
                    </h2>
                    <p class="pc-result-subtitle">{escape(details['crop'])} leaf assessment</p>
                    <div class="pc-confidence"><strong>{confidence_percent:.1f}%</strong><span>model confidence</span></div>
                </div>
                """,
                unsafe_allow_html=True
            )

            st.caption(
                f"Predicted class confidence · Report {result.get('report_id', 'N/A')}"
            )

            if details["disease"].lower() == "healthy":
                st.success("No disease detected in this prediction.")
            else:
                st.warning(
                    "Possible disease detected. Review the guidance below."
                )

            st.caption(
                f"Scan time: {result['timestamp']}"
            )

        # ---------------- TOP PREDICTIONS ----------------

        st.markdown('<div class="pc-section-label">ALTERNATIVE MATCHES</div><h3>What the model considered</h3>', unsafe_allow_html=True)

        for prediction in result["top_predictions"]:

            prediction_details = get_disease_details(
                prediction["class"]
            )

            percentage = prediction["confidence"] * 100

            st.markdown(
                f"""
                <div class="pc-prediction">
                    <div class="pc-prediction-head"><strong>{escape(prediction_details['crop'])} / {escape(prediction_details['disease'])}</strong><span>{percentage:.1f}%</span></div>
                    <div class="pc-prediction-track"><i style="width:{max(0.0, min(100.0, percentage)):.2f}%"></i></div>
                </div>
                """,
                unsafe_allow_html=True
            )
        timing = result.get("performance", {})

        if timing:
            st.markdown("#### Analysis performance")

            timing_cols = st.columns(4)

            timing_cols[0].metric(
                "Model setup / cache",
                f"{timing['model_load_seconds']:.3f}s"
            )

            timing_cols[1].metric(
                "Preprocessing",
                f"{timing['preprocessing_seconds']:.3f}s"
            )

            timing_cols[2].metric(
                "Inference",
                f"{timing['inference_seconds']:.3f}s"
            )

            timing_cols[3].metric(
                "Total analysis",
                f"{timing['analysis_seconds']:.3f}s"
            )

            st.caption(
                "The model and warmed inference graph are cached for this session. "
                "After initial setup, prediction runs only when Analyse is clicked."
            )

        st.divider()
        suggestions_tab, report_tab = st.tabs([
            "🌱 Suggestions & solutions",
            "📄 Full report"
        ])

        with suggestions_tab:
            st.subheader("A practical next-step plan")

            if details["disease"].lower() == "healthy":
                st.success(
                    "No disease was detected in this scan. Continue routine "
                    "monitoring; this image-based result is not a guarantee "
                    "that the whole plant is disease-free."
                )

            action_col, prevention_col = st.columns(2)

            with action_col:
                st.markdown(
                    f"""
                    <div class="pc-card">
                        <div class="pc-small-label">FIRST RESPONSE</div>
                        <h3>What to do now</h3>
                        <p class="pc-muted">{escape(details['treatment'])}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            with prevention_col:
                st.markdown(
                    f"""
                    <div class="pc-card">
                        <div class="pc-small-label">ONGOING CARE</div>
                        <h3>Reduce future risk</h3>
                        <p class="pc-muted">{escape(details['prevention'])}</p>
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            with st.expander("Symptoms and possible cause"):
                symptom_col, cause_col = st.columns(2)
                symptom_col.write(f"**What to look for**  \n{details['symptoms']}")
                cause_col.write(f"**Possible cause**  \n{details['cause']}")

            st.caption(
                "This is preliminary image screening, not a confirmed diagnosis. "
                "Check the whole plant and follow local agricultural guidance "
                "before applying any treatment."
            )

        with report_tab:
            st.subheader("Download your scan report")
            st.write(
                "The PDF includes the scan summary, confidence, top predictions "
                "and crop-care guidance."
            )

            try:
                pdf_file = generate_scan_pdf(
                    result,
                    st.session_state.scan_image
                )

                st.download_button(
                    label="📄 Download PDF report",
                    data=pdf_file,
                    file_name="PlantCare_AI_Report.pdf",
                    mime="application/pdf",
                    width="stretch"
                )

            except ImportError:
                st.error(
                    "PDF library missing. Run: pip install reportlab"
                )

            except Exception as error:
                st.error(
                    f"Unable to generate PDF report: {error}"
                )

        st.write("")

        if st.button(
            "↻ Scan Another Leaf",
            width="stretch"
        ):
            reset_scan()
            st.rerun()

# =========================================================
# DISEASE LIBRARY
# =========================================================

elif selected_page == "Disease Library":

    page_heading(
        "Disease Library",
        "Explore the plant diseases supported by PlantCare AI."
    )

    search_query = st.text_input(
        "🔍 Search disease or crop",
        placeholder="Example: Tomato, Early Blight, Potato..."
    )

    crop_filter = st.selectbox(
        "Filter by crop",
        ["All Crops", "Tomato", "Potato", "Corn"]
    )

    filtered_diseases = []

    for class_name, details in DISEASE_INFO.items():

        if crop_filter != "All Crops" and details["crop"] != crop_filter:
            continue

        search_text = (
            details["crop"] + " " +
            details["disease"] + " " +
            details["symptoms"]
        ).lower()

        if search_query.lower() not in search_text:
            continue

        filtered_diseases.append(details)

    st.write("")

    st.metric("Available Disease Categories", len(filtered_diseases))

    if filtered_diseases:

        for index in range(0, len(filtered_diseases), 2):

            col1, col2 = st.columns(2)

            with col1:

                disease = filtered_diseases[index]

                with st.container(border=True):

                    st.markdown(
                        f"### 🌿 {disease['disease']}"
                    )

                    st.caption(f"Crop: {disease['crop']}")

                    st.write("**Symptoms**")
                    st.write(disease["symptoms"])

                    with st.expander("View treatment and prevention"):

                        st.write("**Possible Cause**")
                        st.write(disease["cause"])

                        st.write("**Treatment**")
                        st.write(disease["treatment"])

                        st.write("**Prevention**")
                        st.write(disease["prevention"])

            if index + 1 < len(filtered_diseases):

                with col2:

                    disease = filtered_diseases[index + 1]

                    with st.container(border=True):

                        st.markdown(
                            f"### 🌿 {disease['disease']}"
                        )

                        st.caption(f"Crop: {disease['crop']}")

                        st.write("**Symptoms**")
                        st.write(disease["symptoms"])

                        with st.expander("View treatment and prevention"):

                            st.write("**Possible Cause**")
                            st.write(disease["cause"])

                            st.write("**Treatment**")
                            st.write(disease["treatment"])

                            st.write("**Prevention**")
                            st.write(disease["prevention"])

    else:
        st.warning("No matching disease found.")


# =========================================================
# ANALYTICS
# =========================================================

elif selected_page == "Analytics":

    page_heading(
        "Scan Analytics",
        "Understand your plant scanning activity and prediction patterns."
    )

    history = scan_history

    if history:

        total = len(history)

        healthy = sum(
            1 for item in history
            if get_disease_details(item["class"])["disease"].lower() == "healthy"
        )

        diseased = total - healthy

        avg_confidence = (
            sum(item["confidence"] for item in history) / total
        ) * 100

        col1, col2, col3, col4 = st.columns(4)

        col1.metric("Total Scans", total)
        col2.metric("Healthy", healthy)
        col3.metric("Disease Cases", diseased)
        col4.metric("Average Confidence", f"{avg_confidence:.2f}%")

        st.divider()

        chart_data = pd.DataFrame({
            "Category": ["Healthy", "Disease Detected"],
            "Scans": [healthy, diseased]
        })

        st.bar_chart(
            chart_data,
            x="Category",
            y="Scans",
            x_label="Category",
            y_label="Number of Scans"
        )

        st.divider()

        st.subheader("Disease Distribution")

        disease_counts = {}

        for item in history:

            details = get_disease_details(item["class"])
            disease_name = f"{details['crop']} — {details['disease']}"

            if disease_name.lower() != "healthy":

                disease_counts[disease_name] = (
                    disease_counts.get(disease_name, 0) + 1
                )

        if disease_counts:

            st.bar_chart(disease_counts)

        else:
            st.success("No disease cases recorded in scan history.")

        st.divider()

        st.subheader("Crop-wise Scanning")

        crop_counts = {}

        for item in history:

            details = get_disease_details(item["class"])
            crop = details["crop"]

            crop_counts[crop] = crop_counts.get(crop, 0) + 1

        st.bar_chart(crop_counts)

        st.divider()

        st.subheader("Confidence Overview")

        for item in history:

            details = get_disease_details(item["class"])

            confidence = item["confidence"] * 100

            st.write(
                f"**{details['crop']} — {details['disease']}**"
            )

            st.progress(
                max(0.0, min(1.0, item["confidence"]))
            )

            st.caption(f"{confidence:.2f}% confidence")

    else:

        st.info(
            "Analytics will appear after you scan your first plant image."
        )

# =========================================================
# HISTORY
# =========================================================

elif selected_page == "History":

    page_heading(
        "Scan History",
        "Review your previous plant disease detection results."
    )

    history = scan_history

    if history:

        st.metric("Total Recorded Scans", len(history))

        filters = st.columns([1, 1.6, 2])

        with filters[0]:
            history_crop = st.selectbox(
                "Crop filter",
                ["All crops", "Tomato", "Potato", "Corn"],
                key="history_crop_filter"
            )

        disease_labels = sorted({
            f"{get_disease_details(item['class'])['crop']} — "
            f"{get_disease_details(item['class'])['disease']}"
            for item in history
        })

        with filters[1]:
            history_disease = st.selectbox(
                "Disease filter",
                ["All diseases", *disease_labels],
                key="history_disease_filter"
            )

        with filters[2]:
            history_query = st.text_input(
                "Search history",
                placeholder="Search a crop, disease, image name or date",
                key="history_search"
            ).strip().lower()

        visible_history = []

        for item in history:

            details = get_disease_details(item["class"])
            disease_label = f"{details['crop']} — {details['disease']}"

            searchable = " ".join((
                details["crop"],
                details["disease"],
                item.get("image_name", "Uploaded image"),
                item["timestamp"]
            )).lower()

            if history_crop != "All crops" and details["crop"] != history_crop:
                continue

            if (
                history_disease != "All diseases"
                and disease_label != history_disease
            ):
                continue

            if history_query and history_query not in searchable:
                continue

            visible_history.append((item, details))

        st.caption(
            f"Showing {len(visible_history)} of {len(history)} saved scans."
        )

        history_rows = [
            {
                "Scan date": item["timestamp"],
                "Image": item.get("image_name", "Uploaded image"),
                "Crop": details["crop"],
                "Prediction": details["disease"],
                "Confidence": f"{item['confidence'] * 100:.2f}%"
            }
            for item, details in visible_history
        ]

        if history_rows:
            st.dataframe(
                history_rows,
                hide_index=True,
                width="stretch"
            )
        else:
            st.info("No scans match these filters.")

        st.write("")

        # CSV EXPORT

        csv_buffer = StringIO()

        writer = csv.writer(csv_buffer)

        writer.writerow([
            "Scan Date",
            "Image Name",
            "Crop",
            "Detected Disease",
            "Confidence"
        ])

        for item in reversed(history):

            details = get_disease_details(item["class"])

            writer.writerow([
                item["timestamp"],
                item.get("image_name", "Uploaded image"),
                details["crop"],
                details["disease"],
                f"{item['confidence'] * 100:.2f}%"
            ])

        st.download_button(
            label="📥 Export History as CSV",
            data=csv_buffer.getvalue(),
            file_name="PlantCare_AI_Scan_History.csv",
            mime="text/csv",
            width="stretch"
        )

        if st.button("🗑️ Clear scan history", key="history_clear_button"):
            st.session_state.confirm_clear_history = True
            st.session_state.clear_history_origin = "history"
            st.rerun()

        if (
            st.session_state.confirm_clear_history
            and st.session_state.clear_history_origin == "history"
        ):
            st.warning("Are you sure you want to clear all saved scans?")

            confirm_col, cancel_col = st.columns(2)

            if confirm_col.button(
                "Yes, clear history",
                key="history_confirm_clear",
                type="primary"
            ):
                if clear_scan_history():
                    st.rerun()

            if cancel_col.button("Cancel", key="history_cancel_clear"):
                st.session_state.confirm_clear_history = False
                st.session_state.clear_history_origin = ""
                st.rerun()

    else:

        st.info(
            "Your scan history is empty. Scan a plant to see your results here."
        )


# =========================================================
# AGRICULTURAL ASSISTANT
# =========================================================

elif selected_page == "Agricultural Assistant":

    page_heading(
        "Agricultural Assistant",
        "Ask questions about plant diseases, symptoms and crop care."
    )

    st.markdown(
        """
        <div class="pc-card">
            <div style="font-size:35px;">🌱</div>
            <h3>PlantCare AI Assistant</h3>
            <p class="pc-muted">
                Your plant-care helper for basic disease information,
                prevention methods and crop management guidance.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    if st.session_state.latest_scan_context:

        context = st.session_state.latest_scan_context

        with st.expander("View your latest scan context", expanded=True):

            st.write(f"**Crop:** {context['crop']}")
            st.write(f"**Detected Disease:** {context['disease']}")
            st.write(
                f"**Confidence:** {context['confidence'] * 100:.2f}%"
            )

            st.caption(
                "The assistant can use this scan information in its responses."
            )

    else:

        st.info(
            "Scan a plant first to give the assistant additional context."
        )

    # ---------------- RULE-BASED RESPONSE ----------------

    def agricultural_response(question):

        q = question.lower()

        scan_context = st.session_state.latest_scan_context

        if any(word in q for word in [
            "hello", "hi", "hey", "namaste"
        ]):

            return (
                "Hello! 🌿 I am your PlantCare AI Agricultural Assistant. "
                "You can ask me about plant diseases, symptoms, treatment "
                "guidance and crop prevention."
            )

        if any(word in q for word in [
            "latest scan", "my scan", "detected disease",
            "scan result", "my plant"
        ]):

            if scan_context:

                return (
                    f"Your latest scan detected **{scan_context['disease']}** "
                    f"on **{scan_context['crop']}** with "
                    f"**{scan_context['confidence'] * 100:.2f}% confidence**.\n\n"
                    f"**Symptoms:** {scan_context['symptoms']}\n\n"
                    f"**Possible cause:** {scan_context['cause']}\n\n"
                    f"**Treatment:** {scan_context['treatment']}\n\n"
                    f"**Prevention:** {scan_context['prevention']}"
                )

            return "No previous scan is available. Please scan a plant first."

        if any(word in q for word in [
            "early blight", "late blight", "bacterial spot",
            "leaf mold", "septoria", "target spot",
            "common rust", "gray leaf spot", "northern leaf blight",
            "mosaic virus", "yellow leaf curl", "spider mite"
        ]):

            matches = []

            for class_name, details in DISEASE_INFO.items():

                disease_name = details["disease"].lower()
                crop_name = details["crop"].lower()

                if disease_name in q:
                    matches.append(details)

            if matches:

                crop_words = ["tomato", "potato", "corn", "maize"]

                requested_crop = next(
                    (crop for crop in crop_words if crop in q),
                    None
                )

                if requested_crop:

                    crop_matches = [
                        item for item in matches
                        if requested_crop in item["crop"].lower()
                    ]

                    if crop_matches:
                        matches = crop_matches

                details = matches[0]

                if len(matches) > 1 and not requested_crop:

                    crops = ", ".join(
                        sorted(set(item["crop"] for item in matches))
                    )

                    return (
                        f"This disease occurs in multiple crops: **{crops}**. "
                        "Please mention which crop you mean."
                    )

                return (
                    f"### {details['disease']}\n\n"
                    f"**Crop:** {details['crop']}\n\n"
                    f"**Symptoms:** {details['symptoms']}\n\n"
                    f"**Cause:** {details['cause']}\n\n"
                    f"**Treatment:** {details['treatment']}\n\n"
                    f"**Prevention:** {details['prevention']}"
                )

        if any(word in q for word in [
            "water", "watering", "irrigation"
        ]):

            return (
                "🌱 **Watering Tips**\n\n"
                "- Check soil moisture before watering.\n"
                "- Avoid overwatering and waterlogging.\n"
                "- Prefer watering near the soil instead of wetting leaves.\n"
                "- Water requirements vary by crop, weather and soil type."
            )

        if any(word in q for word in [
            "yellow leaves", "yellow leaf", "leaves turning yellow"
        ]):

            return (
                "Yellow leaves can be caused by nutrient deficiency, "
                "overwatering, underwatering, pests or disease.\n\n"
                "Check soil moisture, inspect the underside of leaves "
                "and look for spots or insects. A leaf image can help "
                "with an initial AI screening."
            )

        if any(word in q for word in [
            "fertilizer", "fertiliser", "nutrient", "npk"
        ]):

            return (
                "🌿 **Fertilizer Guidance**\n\n"
                "Use fertilizer according to crop requirements and "
                "soil-test recommendations. Avoid excessive nitrogen "
                "because it can cause excessive leafy growth and "
                "increase susceptibility to some diseases."
            )

        if any(word in q for word in [
            "prevent", "prevention", "protect", "healthy plant"
        ]):

            return (
                "🛡️ **Plant Disease Prevention**\n\n"
                "- Use healthy seeds and disease-free seedlings.\n"
                "- Maintain proper plant spacing.\n"
                "- Remove infected plant material.\n"
                "- Rotate crops where suitable.\n"
                "- Keep tools clean.\n"
                "- Monitor leaves regularly for early symptoms."
            )

        if any(word in q for word in [
            "tomato", "potato", "corn", "maize"
        ]):

            crop = (
                "Tomato" if "tomato" in q
                else "Potato" if "potato" in q
                else "Corn"
            )

            diseases = [
                details["disease"]
                for details in DISEASE_INFO.values()
                if details["crop"] == crop
            ]

            return (
                f"🌱 **{crop} Plant Information**\n\n"
                f"PlantCare AI supports these {crop} disease categories:\n\n"
                + "\n".join(f"- {disease}" for disease in sorted(set(diseases)))
                + "\n\nYou can ask about a specific disease for its symptoms "
                "and prevention guidance."
            )

        return (
            "I can help with basic plant-care questions. Try asking me about:\n\n"
            "- Plant disease symptoms\n"
            "- Early Blight or Late Blight\n"
            "- Tomato, Potato or Corn diseases\n"
            "- Watering and irrigation\n"
            "- Fertilizer and nutrients\n"
            "- Disease prevention\n"
            "- Your latest scan result\n\n"
            "I use a built-in rule-based knowledge system, not a live "
            "agricultural expert or an online AI service."
        )

    # ---------------- CHAT HISTORY ----------------

    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):

            st.markdown(message["content"])

    st.caption("Try one of these questions:")

    suggestion_cols = st.columns(3)
    suggested_question = None

    for column, question in zip(
        suggestion_cols,
        (
            "How can I prevent plant diseases?",
            "What causes yellow leaves?",
            "Explain my latest scan"
        )
    ):
        if column.button(question, width="stretch"):
            suggested_question = question

    user_question = st.chat_input(
        "Ask something about your plants..."
    )

    question_to_answer = suggested_question or user_question

    if question_to_answer:

        st.session_state.chat_history.append({
            "role": "user",
            "content": question_to_answer
        })

        with st.chat_message("user"):
            st.markdown(question_to_answer)

        answer = agricultural_response(question_to_answer)

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": answer
        })

        with st.chat_message("assistant"):
            st.markdown(answer)

    if st.session_state.chat_history:

        if st.button("🗑️ Clear Chat", width="stretch"):

            st.session_state.chat_history = []
            st.rerun()

# =========================================================
# ABOUT
# =========================================================

elif selected_page == "About":

    page_heading(
        "About PlantCare AI",
        "An AI-powered plant disease detection and crop health project."
    )

    st.markdown(
        """
        <div class="pc-card">
            <div style="font-size:45px;">🌿</div>
            <h2>PlantCare <span style="color:#70dfa0;">AI</span></h2>
            <p class="pc-muted">
                PlantCare AI is a plant disease detection system designed
                to analyse leaf images using deep learning.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.subheader("Project Objective")

    st.write(
        "The main objective of PlantCare AI is to provide an initial "
        "screening system that can identify possible plant diseases "
        "from leaf images and provide useful crop-care information."
    )

    st.subheader("Technology Stack")

    technologies = [
        ("Python", "Core programming language"),
        ("Streamlit", "Interactive web application"),
        ("SQLite", "Persistent scan-history storage"),
        ("TensorFlow", "Deep learning framework"),
        ("MobileNetV2", "Image classification architecture"),
        ("NumPy", "Numerical image processing"),
        ("Pillow", "Image loading and processing"),
        ("ReportLab", "PDF report generation")
    ]

    for technology, purpose in technologies:

        col1, col2 = st.columns([1, 2])

        with col1:
            st.write(f"**{technology}**")

        with col2:
            st.write(purpose)

    st.divider()

    st.subheader("Supported Crops")

    crop1, crop2, crop3 = st.columns(3)

    crop1.markdown(
        """
        <div class="pc-card" style="text-align:center;">
            <div style="font-size:40px;">🍅</div>
            <h3>Tomato</h3>
        </div>
        """,
        unsafe_allow_html=True
    )

    crop2.markdown(
        """
        <div class="pc-card" style="text-align:center;">
            <div style="font-size:40px;">🥔</div>
            <h3>Potato</h3>
        </div>
        """,
        unsafe_allow_html=True
    )

    crop3.markdown(
        """
        <div class="pc-card" style="text-align:center;">
            <div style="font-size:40px;">🌽</div>
            <h3>Corn</h3>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.divider()

    st.subheader("Important Disclaimer")

    st.warning(
        "PlantCare AI provides image-based screening, not a guaranteed "
        "agricultural diagnosis. Image quality, lighting and plant conditions "
        "can affect predictions. Confirm serious disease cases with a "
        "qualified agricultural expert before applying treatments."
    )

    st.caption(
        "PlantCare AI | AI-Based Plant Disease Detection System"
    )


# =========================================================
# END OF APPLICATION
# =========================================================

st.markdown(
    """
    <div style="
        text-align:center;
        padding:25px 10px 10px;
        margin-top:35px;
        border-top:1px solid rgba(112,223,160,.15);
        color:#819789;
        font-size:12px;">
        🌿 PlantCare AI • Intelligent Plant Health System
        <br><br>
        Built with Python, Streamlit and TensorFlow
    </div>
    """,
    unsafe_allow_html=True
)

# ===== END OF PART 4 =====        
