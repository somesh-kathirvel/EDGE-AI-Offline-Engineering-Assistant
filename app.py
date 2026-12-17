
import streamlit as st
import requests
import html
import re
import tempfile
from pathlib import Path

import fitz

from datasheet_manager import (
    register_datasheet,
    process_datasheet,
    list_datasheets,
    delete_datasheet,
    get_datasheet,
)

from multi_document_retrieval import reset_index


# ============================================================
# 1. CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="EDGE AI | Offline Engineering Assistant",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent
OLLAMA_URL = "http://127.0.0.1:11434"
MODEL_NAME = "qwen2.5:1.5b"


# ============================================================
# 2. DESIGN
# ============================================================

st.markdown("""
<style>

.stApp,
[data-testid="stAppViewContainer"] {
    background-color: #0B1220 !important;
    color: #F1F5F9 !important;
}

[data-testid="stHeader"] {
    background-color: #0B1220 !important;
}

.block-container {
    padding-top: 2rem;
    max-width: 1450px;
}

h1, h2, h3, h4 {
    color: #F8FAFC !important;
}

p, li, label {
    color: #CBD5E1 !important;
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: linear-gradient(
        180deg,
        #101B2D 0%,
        #0B1526 55%,
        #101F33 100%
    ) !important;
    border-right: 1px solid #00C9A7 !important;
}

[data-testid="stSidebar"] > div:first-child {
    background: transparent !important;
}

[data-testid="stSidebar"],
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] li,
[data-testid="stSidebar"] small {
    color: #E2EAF5 !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {
    color: #E2EAF5 !important;
}

[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] strong {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    color: #A8B8CC !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,
[data-testid="stSidebar"] h4 {
    color: #00E6C0 !important;
    font-weight: 750 !important;
    letter-spacing: 0.3px;
}

/* BRAND */

.sidebar-brand {
    text-align: center;
    padding: 18px 8px 16px;
    background: linear-gradient(
        135deg,
        #172A40,
        #102D3C
    );
    border: 1px solid #087F70;
    border-radius: 14px;
    margin-bottom: 12px;
}

.sidebar-brand h1 {
    color: #00E6C0 !important;
    margin: 0 !important;
    font-size: 30px !important;
    font-weight: 800 !important;
    letter-spacing: 1px;
}

.sidebar-brand p {
    color: #C5D5E5 !important;
    font-size: 10px !important;
    font-weight: 700 !important;
    letter-spacing: 1.4px;
    margin-top: 5px !important;
}

/* DIVIDERS */

[data-testid="stSidebar"] hr {
    border-color: #30445B !important;
    margin-top: 15px;
    margin-bottom: 15px;
}

/* METRICS */

[data-testid="stSidebar"] [data-testid="stMetric"] {
    background: #182A40 !important;
    border: 1px solid #29445B !important;
    border-radius: 10px !important;
    padding: 10px 12px !important;
}

[data-testid="stSidebar"] [data-testid="stMetricLabel"] {
    color: #B9C9DA !important;
}

[data-testid="stSidebar"] [data-testid="stMetricValue"] {
    color: #00E6C0 !important;
    font-weight: 800 !important;
}

/* EXPANDERS */

[data-testid="stSidebar"] [data-testid="stExpander"] {
    background: #17273B !important;
    border: 1px solid #30465D !important;
    border-radius: 11px !important;
    margin-bottom: 8px !important;
}

[data-testid="stSidebar"] [data-testid="stExpander"] summary {
    background: #17273B !important;
    border-radius: 11px !important;
}

[data-testid="stSidebar"] [data-testid="stExpander"] summary p,
[data-testid="stSidebar"] [data-testid="stExpander"] summary span {
    color: #F1F5F9 !important;
    font-weight: 650 !important;
}

/* INPUTS */

[data-testid="stSidebar"] input,
[data-testid="stSidebar"] textarea {
    background: #1B2B40 !important;
    color: #FFFFFF !important;
    border: 1px solid #49627C !important;
    border-radius: 8px !important;
}

[data-testid="stSidebar"] input::placeholder {
    color: #A8B8CC !important;
}

[data-testid="stSidebar"] [data-baseweb="select"] > div {
    background: #1B2B40 !important;
    border-color: #49627C !important;
    color: #FFFFFF !important;
}

[data-testid="stSidebar"] [data-baseweb="select"] span {
    color: #FFFFFF !important;
}

/* DROPDOWN */

[data-baseweb="popover"],
[data-baseweb="menu"] {
    background: #17273B !important;
}

[data-baseweb="menu"] li {
    color: #FFFFFF !important;
}

/* PDF UPLOADER */

[data-testid="stSidebar"] [data-testid="stFileUploader"] {
    background: #17273B !important;
    border: 1px dashed #00C9A7 !important;
    border-radius: 12px !important;
    padding: 10px !important;
}

[data-testid="stSidebar"] [data-testid="stFileUploader"] section {
    background: #17273B !important;
    border-color: #00C9A7 !important;
}

[data-testid="stSidebar"] [data-testid="stFileUploader"] button {
    background: #00C9A7 !important;
    color: #071522 !important;
    border-radius: 7px !important;
    font-weight: 700 !important;
}

/* SIDEBAR BUTTONS */

[data-testid="stSidebar"] .stButton button {
    background: linear-gradient(
        90deg,
        #00C9A7,
        #00E6C0
    ) !important;
    color: #071522 !important;
    border: none !important;
    border-radius: 9px !important;
    font-weight: 750 !important;
    min-height: 42px;
    transition: 0.2s ease;
}

[data-testid="stSidebar"] .stButton button:hover {
    background: #00A98D !important;
    color: #FFFFFF !important;
    border: 1px solid #FFFFFF !important;
}

/* STATUS CARDS */

.status-card {
    display: flex;s
    align-items: center;
    gap: 11px;
    background: #172A40;
    border: 1px solid #30465D;
    border-radius: 11px;
    padding: 12px;
    margin: 8px 0;
}

.status-card.success {
    background: #12372F;
    border-color: #00C9A7;
}

.status-card.warning {
    background: #3B3020;
    border-color: #D6A84B;
}

.status-card.error {
    background: #3A2028;
    border-color: #E36B79;
}

.status-card.info {
    background: #192D46;
    border-color: #4B9BD5;
}

.status-icon {
    font-size: 20px;
    min-width: 25px;
}

.status-content {
    display: flex;
    flex-direction: column;
    gap: 3px;
}

.status-title {
    color: #FFFFFF !important;
    font-size: 13px;
    font-weight: 750;
}

.status-description {
    color: #CBD5E1 !important;
    font-size: 11px;
    line-height: 1.4;
}

/* MAIN INPUTS */

.stTextArea textarea,
.stTextInput input {
    background-color: #FFFFFF !important;
    color: #172033 !important;
    border: 2px solid #00C9A7 !important;
    border-radius: 9px !important;
}

/* MAIN BUTTONS */

div.stButton > button,
div.stFormSubmitButton > button {
    background-color: #00C9A7 !important;
    color: #07111F !important;
    border: none !important;
    border-radius: 9px !important;
    font-weight: 700 !important;
    min-height: 42px;
}

div.stButton > button:hover,
div.stFormSubmitButton > button:hover {
    background-color: #00A98D !important;
    color: white !important;
}

/* ANSWER CARD */

.answer-card {
    background-color: #142238 !important;
    color: #F1F5F9 !important;
    border: 1px solid #00C9A7 !important;
    padding: 22px;
    border-radius: 12px;
    line-height: 1.8;
    overflow-wrap: anywhere;
    white-space: pre-wrap;
}

/* MAIN EXPANDERS */

[data-testid="stExpander"] {
    background-color: #142238 !important;
    border: 1px solid #334155 !important;
    border-radius: 9px !important;
}

[data-testid="stExpander"] summary,
[data-testid="stExpander"] summary p {
    color: #F1F5F9 !important;
}

/* FORMS */

[data-testid="stForm"] {
    border: 1px solid #475569 !important;
    border-radius: 12px !important;
    padding: 16px !important;
}

/* RETRIEVED EVIDENCE */

.evidence-card {
    background: linear-gradient(145deg, #172A40, #122238);
    border: 1px solid #36516B;
    border-left: 4px solid #00C9A7;
    border-radius: 12px;
    padding: 20px 22px;
    margin: 12px 0 18px 0;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}

.evidence-heading {
    color: #00E6C0 !important;
    font-size: 14px;
    font-weight: 750;
    margin-bottom: 14px;
    letter-spacing: 0.3px;
}

.evidence-text {
    color: #F1F5F9 !important;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 14px;
    font-weight: 400;
    line-height: 1.85;
    letter-spacing: 0.15px;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    word-break: normal;
    text-align: left;
    padding: 2px 0;
}

.evidence-metadata {
    display: flex;
    flex-wrap: wrap;
    gap: 9px;
    margin-top: 16px;
    padding-top: 12px;
    border-top: 1px solid #344B63;
}

.evidence-tag {
    background: #203950;
    color: #BCEFE5 !important;
    border: 1px solid #3A6473;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 11px;
    font-weight: 650;
}

.evidence-empty {
    background: #172A40;
    border: 1px solid #36516B;
    border-radius: 10px;
    padding: 16px;
    color: #CBD5E1 !important;
    line-height: 1.7;
}

/* GENERAL */

.status-text {
    color: #00E6C0 !important;
    font-weight: bold;
    letter-spacing: 1px;
}

hr {
    border-color: #334155 !important;
}

footer {
    visibility: hidden;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# 3. HELPER FUNCTIONS
# ============================================================

@st.cache_resource
def load_assistant():
    from llm_answer import ask_datasheet
    return ask_datasheet


def refresh_retrieval_index():
    reset_index()


def show_status(icon, title, description, status="info"):

    st.markdown(
        f"""
        <div class="status-card {status}">
            <div class="status-icon">{icon}</div>
            <div class="status-content">
                <div class="status-title">{html.escape(title)}</div>
                <div class="status-description">
                    {html.escape(description)}
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ============================================================
# 3A. CLEAN RETRIEVED EVIDENCE
# ============================================================

def clean_evidence_text(text):

    if not text:
        return ""

    text = html.unescape(str(text))

    # Remove script and style blocks
    text = re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>",
        " ",
        text,
        flags=re.IGNORECASE | re.DOTALL
    )

    # Remove HTML comments
    text = re.sub(
        r"<!--.*?-->",
        " ",
        text,
        flags=re.DOTALL
    )

    # Remove complete Markdown code blocks
    text = re.sub(
        r"```.*?```",
        " ",
        text,
        flags=re.DOTALL
    )

    # Remove HTML tags
    text = re.sub(
        r"<[^>]*>",
        " ",
        text
    )

    # Remove Markdown code fence markers
    text = re.sub(
        r"```",
        "",
        text
    )

    # Remove HTML heading labels accidentally included in source
    text = re.sub(
        r"\bSOURCE CONTENT\b",
        " ",
        text,
        flags=re.IGNORECASE
    )

    cleaned_lines = []

    for line in text.splitlines():

        line = line.strip()

        if not line:
            continue

        # Skip obvious standalone programming statements
        if re.match(
            r"^(import\s+\w+|from\s+[\w.]+\s+import|"
            r"def\s+\w+\s*\(|class\s+\w+|"
            r"return\s+|const\s+\w+|let\s+\w+|"
            r"var\s+\w+|function\s+\w+)",
            line
        ):
            continue

        # Skip standalone HTML/CSS braces
        if re.match(r"^[{}]\s*;?$", line):
            continue

        cleaned_lines.append(line)

    text = "\n".join(cleaned_lines)

    # Normalize spaces and line breaks
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# ============================================================
# 4. LOCAL AI STATUS
# ============================================================

def check_ollama():

    try:

        response = requests.get(
            f"{OLLAMA_URL}/api/tags",
            timeout=3
        )

        response.raise_for_status()

        models = response.json().get("models", [])

        available = any(
            model.get("name", "").strip() == MODEL_NAME
            for model in models
        )

        return True, available

    except (requests.RequestException, ValueError, TypeError):

        return False, False


# ============================================================
# 5. PDF RENDERING
# ============================================================

def render_pdf_page(pdf_path, page_number, evidence_texts):

    try:

        pdf_path = Path(pdf_path)

        if not pdf_path.is_file():
            return None, 0, "Stored PDF file was not found."

        with fitz.open(str(pdf_path)) as pdf:

            page_index = int(page_number) - 1

            if page_index < 0 or page_index >= len(pdf):
                return None, 0, "Requested page does not exist."

            page = pdf[page_index]
            highlighted = 0
            used_rectangles = []

            for evidence_text in evidence_texts:

                if not evidence_text:
                    continue

                lines = re.split(
                    r"[\n\r]+|(?<=[.!?;])\s+",
                    str(evidence_text)
                )

                for line in lines:

                    words = line.split()

                    if len(words) < 3:
                        continue

                    phrases = [line.strip()]

                    for start in range(0, len(words), 7):

                        phrase = " ".join(words[start:start + 12])

                        if len(phrase) >= 20:
                            phrases.append(phrase)

                    for phrase in phrases:

                        if len(phrase) > 250:
                            continue

                        try:
                            rectangles = page.search_for(phrase)
                        except Exception:
                            continue

                        for rect in rectangles:

                            if any(
                                rect.intersects(existing)
                                for existing in used_rectangles
                            ):
                                continue

                            annotation = page.add_highlight_annot(rect)

                            annotation.set_colors(
                                stroke=(0.10, 0.72, 0.64)
                            )

                            annotation.set_opacity(0.30)
                            annotation.update()

                            used_rectangles.append(rect)
                            highlighted += 1

                            if highlighted >= 50:
                                break

                        if highlighted >= 50:
                            break

                    if highlighted >= 50:
                        break

                if highlighted >= 50:
                    break

            pixmap = page.get_pixmap(
                matrix=fitz.Matrix(1.8, 1.8),
                alpha=False,
                annots=True
            )

            return pixmap.tobytes("png"), highlighted, None

    except Exception as error:

        return None, 0, str(error)


# ============================================================
# 6. PDF UPLOAD AND PROCESSING
# ============================================================

def upload_and_process(uploaded_files):

    for uploaded_file in uploaded_files:

        if not uploaded_file.name.lower().endswith(".pdf"):

            st.error(
                f"{uploaded_file.name}: Only PDF files are supported."
            )

            continue

        temporary_path = None

        try:

            with tempfile.NamedTemporaryFile(
                suffix=".pdf",
                delete=False
            ) as temporary_file:

                temporary_file.write(uploaded_file.getvalue())
                temporary_path = Path(temporary_file.name)

            registration = register_datasheet(temporary_path)

            if registration["status"] == "duplicate":

                st.warning(
                    f"{uploaded_file.name}: "
                    "This PDF is already in your library."
                )

                continue

            document_id = registration["document_id"]

            with st.spinner(f"Processing {uploaded_file.name}..."):

                result = process_datasheet(document_id)

            if result["status"] == "success":

                st.success(
                    f"{uploaded_file.name} indexed successfully. "
                    f"{result['total_pages']} pages, "
                    f"{result['total_chunks']} chunks, "
                    f"{result['total_tables']} detected tables."
                )

        except Exception as error:

            st.error(f"{uploaded_file.name}: {error}")

        finally:

            if temporary_path and temporary_path.exists():
                temporary_path.unlink(missing_ok=True)

    refresh_retrieval_index()


# ============================================================
# 7. HEADER
# ============================================================

st.markdown(
    "<h1>⚡ EDGE AI</h1>",
    unsafe_allow_html=True
)

st.markdown(
    "<p class='status-text'>OFFLINE ENGINEERING DATASHEET ASSISTANT</p>",
    unsafe_allow_html=True
)

st.caption(
    "Local intelligence • Hybrid RAG • Datasheet-grounded answers"
)

st.divider()


# ============================================================
# 8. SIDEBAR
# ============================================================

with st.sidebar:
    st.title("SIDEBAR TEST")
    st.success("Sidebar is rendering correctly!")

    st.markdown("""
    <div class="sidebar-brand">
        <h1>⚡ EDGE AI</h1>
        <p>OFFLINE ENGINEERING ASSISTANT</p>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    documents = list_datasheets()

    indexed_documents = [
        document for document in documents
        if document["status"] == "indexed"
    ]

    st.markdown("### 📌 Project Overview")

    st.markdown("""
    **Project Name**

    EDGE AI – Offline Engineering Datasheet Assistant

    **Domain**

    Artificial Intelligence • Embedded Systems

    **Purpose**

    A locally running engineering assistant that searches
    uploaded technical datasheets.
    """)

    st.divider()

    st.markdown("### 📤 Upload Datasheets")

    st.caption(
        "Upload one or multiple engineering PDF datasheets."
    )

    uploaded_files = st.file_uploader(
        "Select PDF datasheets",
        type=["pdf"],
        accept_multiple_files=True,
        help="Upload one or more PDF datasheets.",
        key="datasheet_uploader"
    )

    if st.button(
        "➕ Upload and Process PDFs",
        use_container_width=True
    ):

        if not uploaded_files:

            st.warning("Select at least one PDF.")

        else:

            upload_and_process(uploaded_files)
            st.rerun()

    st.caption(
        "Your PDFs are stored locally in data/library."
    )

    st.divider()

    st.markdown("### 📚 Datasheet Library")

    documents = list_datasheets()

    indexed_documents = [
        document for document in documents
        if document["status"] == "indexed"
    ]

    metric_col1, metric_col2 = st.columns(2)

    with metric_col1:
        st.metric("Total PDFs", len(documents))

    with metric_col2:
        st.metric("Indexed PDFs", len(indexed_documents))

    if documents:

        for document in documents:

            with st.expander(
                f"📄 {document['file_name']}",
                expanded=False
            ):

                st.markdown(
                    f"**Status:** {document['status']}"
                )

                st.markdown(
                    f"**Pages:** {document['page_count']}"
                )

                st.markdown(
                    f"**Chunks:** {document['chunk_count']}"
                )

        delete_options = {
            (
                f"{document['file_name']} "
                f"({document['document_id'][:8]})"
            ): document["document_id"]
            for document in documents
        }

        selected_delete = st.selectbox(
            "Select PDF to delete",
            options=[
                "Select a datasheet"
            ] + list(delete_options.keys()),
            key="delete_datasheet_select"
        )

        if st.button(
            "🗑️ Delete Selected PDF",
            use_container_width=True
        ):

            if selected_delete == "Select a datasheet":

                st.warning("Select a datasheet first.")

            else:

                document_id = delete_options[selected_delete]

                try:

                    if delete_datasheet(document_id):

                        refresh_retrieval_index()

                        st.success(
                            "Datasheet deleted successfully."
                        )

                        st.rerun()

                    else:

                        st.error(
                            "Datasheet could not be deleted."
                        )

                except Exception as error:

                    st.error(f"Deletion error: {error}")

    else:

        st.info("No datasheets uploaded yet.")

    st.divider()

    st.markdown("### 📄 Datasheet Information")

    total_pages = sum(
        document["page_count"]
        for document in indexed_documents
    )

    total_chunks = sum(
        document["chunk_count"]
        for document in indexed_documents
    )

    col1, col2 = st.columns(2)

    with col1:
        st.metric("PDF Pages", total_pages)

    with col2:
        st.metric("Text Chunks", total_chunks)

    st.divider()

    st.markdown("### ⚡ AI System Status")

    ollama_running, model_available = check_ollama()

    if ollama_running:

        show_status(
            "●",
            "Local AI Engine",
            "Running successfully",
            "success"
        )

    else:

        show_status(
            "●",
            "Local AI Engine",
            "Not running. Start Ollama.",
            "error"
        )

    if model_available:

        show_status(
            "✓",
            "Qwen 2.5 (1.5B)",
            "Local language model available",
            "success"
        )

    elif ollama_running:

        show_status(
            "!",
            "Qwen 2.5 (1.5B)",
            "Model not found in Ollama",
            "warning"
        )

    else:

        show_status(
            "!",
            "Qwen 2.5 (1.5B)",
            "Currently unavailable",
            "error"
        )

    show_status(
        "◆",
        "Embedding Pipeline",
        "Local SentenceTransformer",
        "info"
    )

    st.caption(
        "AI processing and document retrieval use local resources."
    )

    st.divider()

    st.markdown("### 🌐 Internet Connectivity")

    show_status(
        "✓",
        "Internet Connection",
        "Not required during normal operation",
        "success"
    )

    st.caption(
        "Models must be installed beforehand. "
        "After installation, normal operation is local."
    )

    st.divider()

    st.markdown("### 🧩 RAG Architecture")

    with st.expander("View complete architecture"):

        st.markdown("""
        **A. Document Processing**

        - PDF Text Extraction
        - Page-aware Chunking
        - Table Extraction

        **B. Knowledge Retrieval**

        - Local Embeddings
        - Semantic Search
        - BM25 Keyword Search
        - Exact Identifier Search
        - Reciprocal Rank Fusion

        **C. Answer Generation**

        - Retrieved Context
        - Local Qwen 2.5 LLM
        - Page and Table References
        """)

    st.divider()

    st.markdown("### ✨ Key Features")

    st.markdown("""
    - Multiple PDF Upload
    - Local Datasheet Library
    - Automatic PDF Indexing
    - Multi-document Search
    - GPIO Pin Identification
    - Technical Specification Search
    - Page Number References
    - Original PDF Display
    - Highlighted Evidence
    - Local AI Processing
    """)

    st.divider()

    st.markdown("### 💻 Technology Stack")

    with st.expander("View technologies"):

        st.markdown("""
        | Technology | Purpose |
        |---|---|
        | Python | Core programming |
        | Streamlit | User interface |
        | SQLite | Document database |
        | PyMuPDF | PDF extraction |
        | Sentence Transformers | Embeddings |
        | NumPy | Dense vector search |
        | BM25 | Keyword retrieval |
        | RRF | Hybrid ranking |
        | Ollama | Local AI |
        | Qwen 2.5 | Answer generation |
        """)


# ============================================================
# 9. MAIN QUESTION INTERFACE
# ============================================================

left, right = st.columns([1.6, 1])

with left:

    st.markdown("## 💬 Engineering Assistant")

    st.write(
        "Ask questions about any indexed datasheet, "
        "including pins, registers and electrical specifications."
    )

    with st.form("question_form"):

        question = st.text_area(
            "Enter your engineering question",
            placeholder="Example: What are the functions of GPIO27?",
            height=110
        )

        submitted = st.form_submit_button(
            "🔍 Analyze Datasheets",
            use_container_width=True
        )

with right:

    st.markdown("## 📌 Quick Queries")

    examples = [
        "What are the functions of GPIO27?",
        "What is the ADC resolution of ESP32?",
        "What is the operating voltage of ESP32?",
        "Which GPIO pins support DAC?"
    ]

    for index, example in enumerate(examples):

        if st.button(
            example,
            key=f"quick_query_{index}",
            use_container_width=True
        ):

            st.session_state["selected_question"] = example


# ============================================================
# 10. PROCESS QUESTION
# ============================================================

if "selected_question" in st.session_state:

    question = st.session_state.pop("selected_question")
    submitted = True

if submitted:

    if not question or not question.strip():

        st.warning("Please enter a question first.")

    elif not indexed_documents:

        st.warning(
            "Upload and index at least one PDF before asking questions."
        )

    else:

        st.divider()

        st.markdown("## 🧠 Analysis")

        st.markdown(
            f"**Your question:** {html.escape(question.strip())}"
        )

        try:

            with st.spinner(
                "Searching all uploaded datasheets..."
            ):

                ask_datasheet = load_assistant()

                answer, pages, evidence = ask_datasheet(
                    question.strip()
                )

            st.markdown("## ✅ Engineering Answer")

            safe_answer = html.escape(str(answer)).replace(
                "\n",
                "<br>"
            )

            st.markdown(
                f"<div class='answer-card'>{safe_answer}</div>",
                unsafe_allow_html=True
            )

            # ====================================================
            # SOURCE REFERENCES
            # ====================================================

            st.markdown("### 📚 Source References")

            if pages:

                page_numbers = "  |  ".join(
                    f"Page {html.escape(str(page))}"
                    for page in pages
                )

                st.markdown(f"**{page_numbers}**")

            else:

                st.info(
                    "No source pages were identified for this answer."
                )

            # ====================================================
            # ORIGINAL PDF DISPLAY
            # ====================================================

            st.markdown("## 📄 Original PDF References")

            grouped_evidence = {}

            for item in evidence:

                document_id = item.get("document_id")
                page_number = item.get("page")

                if not document_id or not page_number:
                    continue

                grouped_evidence.setdefault(
                    (document_id, int(page_number)),
                    []
                ).append(item)

            if grouped_evidence:

                for (document_id, page_number), items in sorted(
                    grouped_evidence.items(),
                    key=lambda entry: (
                        entry[0][0],
                        entry[0][1]
                    )
                ):

                    document = get_datasheet(document_id)

                    if not document:
                        continue

                    pdf_path = (
                        BASE_DIR / document["file_path"]
                    ).resolve()

                    evidence_texts = [
                        item.get("text", "")
                        for item in items
                    ]

                    with st.expander(
                        f"📄 {document['file_name']} | Page {page_number}",
                        expanded=False
                    ):

                        image_bytes, count, error = render_pdf_page(
                            pdf_path,
                            page_number,
                            evidence_texts
                        )

                        if image_bytes:

                            st.image(
                                image_bytes,
                                caption=(
                                    f"{document['file_name']} "
                                    f"– Page {page_number}"
                                ),
                                use_container_width=True
                            )

                            if count:

                                st.success(
                                    f"{count} matching text area(s) highlighted."
                                )

                            else:

                                st.info(
                                    "Page displayed; exact text highlighting "
                                    "was not available."
                                )

                        else:

                            st.error(
                                error or "PDF rendering failed."
                            )

            else:

                st.info(
                    "No original PDF page references available."
                )

            # ====================================================
            # CLEAN RETRIEVED EVIDENCE
            # ====================================================

            st.divider()

            st.markdown("## 🔎 Retrieved Evidence")

            if evidence:

                displayed_evidence = 0

                for index, item in enumerate(evidence, start=1):

                    document_name = html.escape(
                        str(item.get("document_name", "Document"))
                    )

                    page_number = html.escape(
                        str(item.get("page", "Unknown"))
                    )

                    section_name = html.escape(
                        str(item.get("section", "Section"))
                    )

                    evidence_text = clean_evidence_text(
                        item.get("text", "")
                    )

                    if not evidence_text:
                        continue

                    displayed_evidence += 1

                    safe_evidence_text = html.escape(
                        evidence_text
                    )

                    title = (
                        f"Evidence {displayed_evidence} | "
                        f"Page {page_number} | {document_name}"
                    )

                    with st.expander(
                        title,
                        expanded=(displayed_evidence == 1)
                    ):

                        st.markdown(
                            f"""
                            <div class="evidence-card">

                                <div class="evidence-heading">
                                    📄 SOURCE CONTENT
                                </div>

                                <div class="evidence-text">
                                    {safe_evidence_text}
                                </div>

                                <div class="evidence-metadata">

                                    <span class="evidence-tag">
                                        📚 {document_name}
                                    </span>

                                    <span class="evidence-tag">
                                        📖 Page {page_number}
                                    </span>

                                    <span class="evidence-tag">
                                        🧩 {section_name}
                                    </span>

                                </div>

                            </div>
                            """,
                            unsafe_allow_html=True
                        )

                if displayed_evidence == 0:

                    st.info(
                        "No readable datasheet evidence was available."
                    )

            else:

                st.markdown(
                    """
                    <div class="evidence-empty">
                        No detailed source evidence was returned.
                    </div>
                    """,
                    unsafe_allow_html=True
                )

            st.caption(
                "Citation matching confirms that the cited source exists "
                "in retrieved evidence; it does not independently verify "
                "every factual claim."
            )

        except requests.exceptions.ConnectionError:

            st.error(
                "Cannot connect to local Ollama. "
                "Check that the local Ollama service is running."
            )

        except requests.exceptions.Timeout:

            st.error(
                "The local AI model took too long to respond."
            )

        except Exception as error:

            st.error(f"Application error: {error}")


# ============================================================
# 11. FOOTER
# ============================================================

st.divider()

st.caption(
    "EDGE AI | Offline Engineering Datasheet Assistant | "
    "Powered by local RAG and Ollama"
)
