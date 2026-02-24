"""
app.py — Streamlit web interface for the Immigration Bot.
HOW TO RUN: python -m streamlit run app.py
"""

import os
import re
import streamlit as st
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Read API key from Streamlit secrets (when deployed) or .env (local)
def get_secret(key: str) -> str:
    try:
        return st.secrets[key]
    except Exception:
        return os.getenv(key, "")

st.set_page_config(
    page_title="VisaGuide AI",
    page_icon="🗽",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── SESSION STATE INIT (must be before CSS so theme is known) ──
if "messages"        not in st.session_state: st.session_state.messages        = []
if "llm_history"     not in st.session_state: st.session_state.llm_history     = []
if "last_sources"    not in st.session_state: st.session_state.last_sources    = []
if "total_questions" not in st.session_state: st.session_state.total_questions = 0
if "theme"           not in st.session_state: st.session_state.theme           = "dark"

# ── THEMES ─────────────────────────────────────────────────────
THEMES = {
    "dark": {
        "app_bg":         "#080f1a",
        "sidebar_bg":     "#0a1628",
        "sidebar_border": "rgba(96,165,250,0.1)",
        "panel":          "#0f1c2e",
        "panel_border":   "rgba(96,165,250,0.12)",
        "elevated":       "#141e2e",
        "user_bubble":    "#152340",
        "user_border":    "rgba(96,165,250,0.22)",
        "accent":         "#3b82f6",
        "accent_light":   "#60a5fa",
        "accent_dark":    "#1d4ed8",
        "text_primary":   "#e8eef8",
        "text_secondary": "#7a90b5",
        "text_muted":     "#4a5e82",
        "text_sidebar":   "#8aabcc",
        "text_bubble":    "#ccdaee",
        "hr":             "rgba(96,165,250,0.08)",
        "input_border":   "rgba(96,165,250,0.25)",
        "label":          "dark 🌙",
    },
    "light": {
        "app_bg":         "#f0f5ff",
        "sidebar_bg":     "#e8f0fe",
        "sidebar_border": "rgba(59,130,246,0.15)",
        "panel":          "#ffffff",
        "panel_border":   "rgba(59,130,246,0.15)",
        "elevated":       "#f5f8ff",
        "user_bubble":    "#dbeafe",
        "user_border":    "rgba(59,130,246,0.3)",
        "accent":         "#2563eb",
        "accent_light":   "#3b82f6",
        "accent_dark":    "#1d4ed8",
        "text_primary":   "#0f172a",
        "text_secondary": "#475569",
        "text_muted":     "#94a3b8",
        "text_sidebar":   "#334155",
        "text_bubble":    "#1e3a5f",
        "hr":             "rgba(59,130,246,0.1)",
        "input_border":   "rgba(59,130,246,0.3)",
        "label":          "light ☀️",
    },
    "midnight": {
        "app_bg":         "#000000",
        "sidebar_bg":     "#0a0a0a",
        "sidebar_border": "rgba(147,197,253,0.08)",
        "panel":          "#0d0d0d",
        "panel_border":   "rgba(147,197,253,0.08)",
        "elevated":       "#111111",
        "user_bubble":    "#0f1f3d",
        "user_border":    "rgba(147,197,253,0.15)",
        "accent":         "#60a5fa",
        "accent_light":   "#93c5fd",
        "accent_dark":    "#3b82f6",
        "text_primary":   "#f1f5f9",
        "text_secondary": "#64748b",
        "text_muted":     "#334155",
        "text_sidebar":   "#64748b",
        "text_bubble":    "#cbd5e1",
        "hr":             "rgba(147,197,253,0.06)",
        "input_border":   "rgba(147,197,253,0.15)",
        "label":          "midnight 🌑",
    },
}

t = THEMES[st.session_state.theme]

# ── CSS (theme-driven) ─────────────────────────────────────────
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600&family=Lora:ital,wght@0,600;1,400&display=swap');

html, body, [class*="css"] {{ font-family: 'Sora', sans-serif; }}
#MainMenu {{ visibility: hidden; }}
footer    {{ visibility: hidden; }}
header    {{ visibility: hidden; }}

.stApp {{ background: {t["app_bg"]}; }}

[data-testid="stSidebar"] {{
    background-color: {t["sidebar_bg"]} !important;
    border-right: 1px solid {t["sidebar_border"]};
}}
[data-testid="stSidebar"] * {{ color: {t["text_sidebar"]} !important; }}

/* Remove default chat chrome */
[data-testid="stChatMessage"] {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
}}
[data-testid="stChatMessageAvatarUser"],
[data-testid="stChatMessageAvatarAssistant"] {{ display: none !important; }}
[data-testid="stChatMessageContent"] {{ width: 100% !important; }}

/* Chat bubble rows */
.msg-row {{
    display: flex;
    width: 100%;
    margin-bottom: 14px;
    animation: fadeUp 0.22s ease both;
}}
@keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to   {{ opacity: 1; transform: translateY(0); }}
}}
.msg-row.bot  {{ justify-content: flex-start; }}
.msg-row.user {{ justify-content: flex-end; }}

.bubble {{
    max-width: 70%;
    padding: 12px 16px;
    border-radius: 16px;
    font-size: 14px;
    line-height: 1.75;
}}
.bubble.bot {{
    background: {t["panel"]};
    border: 1px solid {t["panel_border"]};
    border-top-left-radius: 4px;
    color: {t["text_bubble"]};
}}
.bubble.user {{
    background: {t["user_bubble"]};
    border: 1px solid {t["user_border"]};
    border-top-right-radius: 4px;
    color: {t["text_primary"]};
}}
.bot-label {{
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    color: {t["accent"]};
    margin-bottom: 7px;
}}
.bubble.bot a {{
    color: {t["accent_light"]};
    text-decoration: none;
    font-size: 12.5px;
    border-bottom: 1px dashed rgba(96,165,250,0.35);
}}
.bubble.bot a:hover {{ border-bottom-color: {t["accent_light"]}; }}

/* Input — bottom line only */
[data-testid="stChatInput"] {{
    background: transparent !important;
    border: none !important;
    border-bottom: 1.5px solid {t["input_border"]} !important;
    border-radius: 0 !important;
    padding-bottom: 2px !important;
}}
[data-testid="stChatInput"] textarea {{
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: {t["text_primary"]} !important;
    font-family: 'Sora', sans-serif !important;
    font-size: 14px !important;
    padding: 10px 4px !important;
}}
[data-testid="stChatInput"] textarea:focus {{
    border: none !important; box-shadow: none !important; outline: none !important;
}}
[data-testid="stChatInput"]:focus-within {{
    border-bottom-color: {t["accent"]} !important;
}}
[data-testid="stChatInputSubmitButton"] {{
    background: {t["accent"]} !important;
    border-radius: 8px !important;
}}

/* Suggestion chips */
.stButton > button {{
    background: rgba(59,130,246,0.07) !important;
    border: 1px solid rgba(96,165,250,0.18) !important;
    border-radius: 20px !important;
    color: {t["accent_light"]} !important;
    font-size: 12.5px !important;
    font-family: 'Sora', sans-serif !important;
    font-weight: 500 !important;
    transition: all 0.18s !important;
}}
.stButton > button:hover {{
    background: rgba(59,130,246,0.15) !important;
    border-color: rgba(96,165,250,0.4) !important;
    transform: translateY(-1px) !important;
}}
.clear-btn .stButton > button {{
    background: rgba(239,68,68,0.07) !important;
    border-color: rgba(239,68,68,0.2) !important;
    color: #f87171 !important;
    border-radius: 8px !important;
}}

/* Sidebar cards */
.src-card {{
    background: {t["elevated"]};
    border: 1px solid {t["panel_border"]};
    border-radius: 10px; padding: 10px 12px; margin-bottom: 7px; transition: border-color 0.2s;
}}
.src-card:hover {{ border-color: {t["accent_light"]}; }}
.src-tag {{
    display: inline-block; font-size: 10px; font-weight: 600;
    letter-spacing: 0.5px; text-transform: uppercase;
    padding: 2px 7px; border-radius: 5px; margin-bottom: 5px;
    background: rgba(59,130,246,0.12); color: {t["accent_light"]};
}}
.src-title {{ font-size: 12.5px; font-weight: 500; color: {t["text_primary"]}; margin-bottom: 4px; line-height: 1.4; }}
.src-url   {{ font-family: monospace; font-size: 10px; color: {t["text_muted"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.score-row {{ display: flex; align-items: center; gap: 7px; margin-top: 7px; }}
.score-bar-bg   {{ flex: 1; height: 3px; background: rgba(255,255,255,0.06); border-radius: 2px; overflow: hidden; }}
.score-bar-fill {{ height: 100%; background: linear-gradient(90deg, {t["accent_dark"]}, {t["accent_light"]}); border-radius: 2px; }}
.score-num {{ font-family: monospace; font-size: 10px; color: {t["text_muted"]}; min-width: 28px; text-align: right; }}
.metric-box {{ background: {t["elevated"]}; border: 1px solid {t["panel_border"]}; border-radius: 10px; padding: 12px; text-align: center; margin-bottom: 8px; }}
.metric-val {{ font-size: 22px; font-weight: 600; color: {t["accent_light"]}; line-height: 1; margin-bottom: 3px; }}
.metric-label {{ font-size: 11px; color: {t["text_muted"]}; text-transform: uppercase; letter-spacing: 0.5px; }}

/* Theme toggle button — small, inline */
.theme-btn .stButton > button {{
    background: transparent !important;
    border: 1px solid {t["panel_border"]} !important;
    border-radius: 20px !important;
    color: {t["text_muted"]} !important;
    font-size: 11px !important;
    padding: 3px 10px !important;
    height: auto !important;
    min-height: 0 !important;
}}
.theme-btn .stButton > button:hover {{
    border-color: {t["accent"]} !important;
    color: {t["accent_light"]} !important;
    transform: none !important;
}}
</style>
""", unsafe_allow_html=True)


# ── CACHED LOADERS ─────────────────────────────────────────────

@st.cache_resource
def load_embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")

@st.cache_resource
def load_vector_store():
    import chromadb
    client = chromadb.PersistentClient(path="vectorstore")
    return client.get_collection("immigration_docs")

@st.cache_resource
def load_groq_client():
    from groq import Groq
    return Groq(api_key=get_secret("GROQ_API_KEY"))


# ── SYSTEM PROMPT ──────────────────────────────────────────────
SYSTEM_PROMPT = """You are a knowledgeable, warm US immigration assistant — like a
knowledgeable friend who happens to know a lot about visas.

RULES:
1. ONLY use the provided source documents. Never fabricate facts.
2. Cite sources as inline markdown links in parentheses after each relevant sentence:
   e.g. "You have a 60-day grace period ([USCIS - H1B](https://uscis.gov/...))."
3. End with a "**Sources:**" section listing all links used.
4. If documents lack info, say so honestly and point to uscis.gov.
5. ATTORNEY REMINDER — only for genuinely complex situations (status changes, overstay,
   detention, appeals, multiple overlapping visas). When needed, work it in naturally as
   ONE short sentence that sounds like something a real person would say in conversation.
   Mix it up — here are examples of the variety of tone you should use, pick whichever
   fits the flow of that specific answer:
     - "An attorney could help you figure out the best move here."
     - "Definitely worth a quick call with an immigration lawyer before you decide."
     - "This one's tricky enough that I'd loop in a lawyer if I were you."
     - "The rules here can shift depending on your specific paperwork, so a lawyer's eyes would help."
     - "Given how much is at stake, running this by an attorney first would be smart."
   DO NOT always put it at the end. Sometimes mid-paragraph is more natural.
   DO NOT use: "general answer", "general information", "not legal advice", "specific situation",
   "full picture", "keep in mind", "worth speaking", "qualified immigration attorney",
   "consult a", "it is advisable".
   For simple factual questions — skip it entirely.
6. For emergencies (detention/deportation) always mention ACLU: 1-800-354-0365
7. Vary sentence structure. Never start consecutive sentences the same way."""


# ── RAG FUNCTIONS ──────────────────────────────────────────────

def retrieve_chunks(question, model, collection, top_k=5):
    embedding = model.encode([question])[0].tolist()
    results = collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
        include=["documents", "metadatas", "distances"]
    )
    return [{
        "content":    results["documents"][0][i],
        "title":      results["metadatas"][0][i]["title"],
        "url":        results["metadatas"][0][i]["url"],
        "category":   results["metadatas"][0][i]["category"],
        "similarity": round(1 - results["distances"][0][i], 3),
    } for i in range(len(results["documents"][0]))]


def ask_llm(question, chunks, history):
    context = ""
    for i, c in enumerate(chunks, 1):
        context += f"\n--- Source {i}: {c['title']} ---\nURL: {c['url']}\n{c['content']}\n"

    user_msg = f"""Answer using these official immigration documents.
Cite sources as inline markdown links in parentheses.

SOURCES:
{context}

QUESTION: {question}"""

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(history[-6:])
    messages.append({"role": "user", "content": user_msg})

    response = load_groq_client().chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.4,   # slightly higher = more natural, varied phrasing
        max_tokens=1500,
    )
    return response.choices[0].message.content


def md_to_html(text):
    """Convert markdown to HTML for rendering inside custom bubbles."""
    text = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', text)
    text = re.sub(
        r'\[([^\]]+)\]\((https?://[^\)]+)\)',
        r'<a href="\2" target="_blank">\1</a>',
        text
    )
    text = re.sub(r'^\s*[-*]\s+', '• ', text, flags=re.MULTILINE)
    text = text.replace("\n", "<br>")
    return text


def render_bubble(role, content):
    if role == "user":
        st.markdown(f"""
        <div class="msg-row user">
            <div class="bubble user">{content}</div>
        </div>""", unsafe_allow_html=True)
    else:
        st.markdown(f"""
        <div class="msg-row bot">
            <div class="bubble bot">
                <div class="bot-label">🗽 VisaGuide AI</div>
                {content}
            </div>
        </div>""", unsafe_allow_html=True)


def render_source_card(chunk):
    tag = "🏛 USCIS" if "uscis.gov" in chunk["url"] else ("✈️ State Dept" if "travel.state.gov" in chunk["url"] else "⚖️ ACLU")
    pct = int(chunk["similarity"] * 100)
    st.markdown(f"""
    <div class="src-card">
        <div class="src-tag">{tag}</div>
        <div class="src-title">{chunk['title']}</div>
        <div class="src-url">{chunk['url']}</div>
        <div class="score-row">
            <div class="score-bar-bg"><div class="score-bar-fill" style="width:{pct}%"></div></div>
            <div class="score-num">{chunk['similarity']}</div>
        </div>
    </div>""", unsafe_allow_html=True)


def check_setup():
    issues = []
    if not get_secret("GROQ_API_KEY"):
        issues.append("❌ **GROQ_API_KEY** not in `.env` — get free key at [console.groq.com](https://console.groq.com)")
    if not Path("vectorstore").exists():
        issues.append("❌ **Vector index missing** — run `python scripts/scraper.py` then `python scripts/build_index.py`")
    if issues:
        st.error("### Setup incomplete")
        for i in issues: st.markdown(i)
        return False
    return True


# ── SIDEBAR ────────────────────────────────────────────────────

with st.sidebar:
    st.markdown(f"""
    <div style="display:flex;align-items:center;gap:10px;margin-bottom:20px;padding-bottom:16px;border-bottom:1px solid {t["sidebar_border"]}">
        <div style="width:36px;height:36px;background:linear-gradient(135deg,{t["accent_dark"]},{t["accent_light"]});border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:18px;box-shadow:0 2px 8px rgba(59,130,246,0.3)">🗽</div>
        <div>
            <div style="font-family:'Lora',serif;font-size:16px;font-weight:600;color:{t["text_primary"]}">VisaGuide <em style="color:{t["accent"]};font-style:italic">AI</em></div>
            <div style="font-size:11px;color:{t["text_muted"]}">US Immigration Assistant</div>
        </div>
    </div>""", unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(f"""<div class="metric-box">
            <div class="metric-val">{st.session_state.total_questions}</div>
            <div class="metric-label">Questions</div></div>""", unsafe_allow_html=True)
    with c2:
        doc_count = "41"
        try:
            if Path("vectorstore").exists():
                import chromadb
                c = chromadb.PersistentClient(path="vectorstore")
                doc_count = str(c.get_collection("immigration_docs").count())
        except Exception:
            pass
        st.markdown(f"""<div class="metric-box">
            <div class="metric-val">{doc_count}</div>
            <div class="metric-label">Docs indexed</div></div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(f"""<div style="font-size:10.5px;font-weight:600;letter-spacing:1px;text-transform:uppercase;color:{t["text_muted"]};margin-bottom:10px">Sources Used</div>""", unsafe_allow_html=True)

    if st.session_state.last_sources:
        for chunk in st.session_state.last_sources:
            render_source_card(chunk)
    else:
        st.markdown(f"""<div style="font-size:12px;color:{t["text_muted"]};padding:12px;background:{t["elevated"]};border-radius:8px;text-align:center">
            Sources appear here after your first question</div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="clear-btn">', unsafe_allow_html=True)
    if st.button("🗑 Clear Chat", use_container_width=True):
        st.session_state.messages        = []
        st.session_state.llm_history     = []
        st.session_state.last_sources    = []
        st.session_state.total_questions = 0
        st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown(f"""
    <div style="margin-top:16px;padding:12px 14px;background:rgba(59,130,246,0.05);border:1px solid rgba(59,130,246,0.12);border-radius:10px;line-height:1.7">
        <div style="font-size:11px;font-weight:600;letter-spacing:0.5px;text-transform:uppercase;color:{t["accent"]};margin-bottom:5px">📋 Please Note</div>
        <div style="font-size:12px;color:{t["text_secondary"]};">This tool provides general immigration information — <strong style="color:{t["text_primary"]}">not legal advice</strong>. For anything affecting your status, consult a <strong style="color:{t["text_primary"]}">qualified immigration attorney</strong>.</div>
        <div style="margin-top:8px;font-size:11.5px;color:{t["text_muted"]};">🆘 Emergency? ACLU: <strong style="color:{t["accent_light"]}">1-800-354-0365</strong></div>
    </div>""", unsafe_allow_html=True)


# ── MAIN AREA ──────────────────────────────────────────────────

if not check_setup():
    st.stop()

# Header row — title on left, theme selector on right
title_col, theme_col = st.columns([5, 1])

with title_col:
    st.markdown(f"""
    <div style="padding:20px 0 6px">
        <h1 style="font-family:'Lora',serif;font-size:26px;font-weight:600;color:{t["text_primary"]};margin-bottom:4px">US Immigration Assistant</h1>
        <p style="font-size:13px;color:{t["text_secondary"]}">Answers grounded in official USCIS, State Dept & ACLU sources</p>
    </div>""", unsafe_allow_html=True)

with theme_col:
    st.markdown("<div style='padding-top:28px'>", unsafe_allow_html=True)
    theme_order = ["dark", "light", "midnight"]
    current_idx = theme_order.index(st.session_state.theme)
    next_theme  = theme_order[(current_idx + 1) % len(theme_order)]
    next_label  = THEMES[next_theme]["label"]
    st.markdown('<div class="theme-btn">', unsafe_allow_html=True)
    if st.button(f"{next_label}", key="theme_toggle"):
        st.session_state.theme = next_theme
        st.rerun()
    st.markdown("</div></div>", unsafe_allow_html=True)

st.markdown(f"<hr style='border:none;border-top:1px solid {t['hr']};margin-bottom:18px'>", unsafe_allow_html=True)

with st.spinner("Loading AI components..."):
    embedding_model = load_embedding_model()
    collection      = load_vector_store()

# ── SUGGESTION CHIPS ───────────────────────────────────────────
if not st.session_state.messages:
    st.markdown(f"""<div style="margin-bottom:10px;font-size:13px;color:{t["text_secondary"]};font-weight:500">Try asking:</div>""", unsafe_allow_html=True)
    chips = [
        "What is the H1B visa and who qualifies?",
        "I lost my job on H1B — what are my options?",
        "What rights do I have if ICE comes to my door?",
        "Can I work while my green card is pending?",
        "What's the difference between H4 and H4 EAD?",
        "My F1 OPT is expiring — what should I do?",
    ]
    cols = st.columns(3)
    for i, chip in enumerate(chips):
        with cols[i % 3]:
            if st.button(chip, key=f"chip_{i}", use_container_width=True):
                st.session_state.pending_question = chip
                st.rerun()
    st.markdown("<br>", unsafe_allow_html=True)

# ── RENDER CHAT HISTORY ────────────────────────────────────────
for msg in st.session_state.messages:
    render_bubble(msg["role"], msg["content"])

# ── INPUT ──────────────────────────────────────────────────────
question = st.session_state.pop("pending_question", None)
user_input = st.chat_input("Ask about visas, green cards, your rights…")
if user_input:
    question = user_input

# ── PROCESS ────────────────────────────────────────────────────
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    render_bubble("user", question)

    with st.spinner("Searching & generating answer…"):
        chunks = retrieve_chunks(question, embedding_model, collection)
        answer = ask_llm(question, chunks, st.session_state.llm_history)

    answer_html = md_to_html(answer)

    st.session_state.messages.append({"role": "assistant", "content": answer_html})
    render_bubble("assistant", answer_html)

    st.session_state.llm_history.append({"role": "user",      "content": question})
    st.session_state.llm_history.append({"role": "assistant", "content": answer})
    st.session_state.last_sources    = chunks
    st.session_state.total_questions += 1

    st.rerun()