
<p align="center">
  <img src="assets/edge-ai-banner.png" alt="EDGE AI Banner" width="100%">
</p>

# EDGE AI – Offline Engineering Datasheet Assistant

An offline AI-powered engineering assistant that helps users search, understand, and retrieve technical information from electronic component datasheets.

## 📌 Project Overview

EDGE AI is a local AI-based datasheet assistant designed to simplify engineering document analysis. It uses Retrieval-Augmented Generation (RAG), hybrid information retrieval, and a locally running language model to provide answers supported by relevant datasheet evidence.

The application supports multiple datasheets through a Streamlit-based interface.

## ✨ Key Features

- Offline question answering using a locally running AI model.
- Multiple PDF datasheet management.
- Hybrid retrieval combining semantic search and BM25 keyword search.
- Exact technical identifier and GPIO pin lookup.
- Evidence-based answers with datasheet page references.
- Local PDF text and table extraction.
- Local storage of datasheets and generated indexes.
- User-friendly Streamlit interface.

## 🛠️ Technology Stack

- Python
- Streamlit
- Ollama
- Qwen 2.5 (1.5B)
- Sentence Transformers
- NumPy
- BM25
- PyMuPDF
- SQLite

## 🏗️ Architecture

1. **Datasheet Upload** – Users upload engineering PDF datasheets.
2. **Document Processing** – PDF text and tables are extracted.
3. **Chunking** – Extracted content is divided into searchable sections.
4. **Embedding Generation** – A local Sentence Transformer model generates embeddings.
5. **Hybrid Retrieval** – Semantic search, keyword search, and exact identifier matching retrieve relevant evidence.
6. **AI Response Generation** – The local Qwen model generates an answer using retrieved context.
7. **Evidence Display** – Relevant datasheet references and page information are displayed.

## 📸 Application Screenshots

### 1. EDGE AI Dashboard

![EDGE AI Dashboard](screenshots/Dash-board.png)

### 2. PDF Upload and Answer Page

![PDF Upload and Answer Page](screenshots/PDF-upload%20and%20answer%20page.png)

### 3. Datasheet Information and Evidence

![Datasheet Information and Evidence](screenshots/Data%20sheet%20information%20and%20evidence%20page.png)

### 4. RAG Architecture

![RAG Architecture](screenshots/RAG%20architecture.png)

### 5. Technology Stack

![Technology Stack](screenshots/Technology%20stack.png)

## 💻 Local Setup

### Prerequisites

- Python 3.12 or compatible version.
- Ollama installed.
- Qwen 2.5 (1.5B) model.
- Local Sentence Transformer embedding model.

### Installation

**1. Clone the repository**

```bash
git clone https://github.com/somesh-kathirvel/EDGE-AI-Offline-Engineering-Assistant.git

cd EDGE-AI-Offline-Engineering-Assistant
```

**2. Create a virtual environment**

```bash
python -m venv .venv
```

**3. Activate the virtual environment (Windows)**

```powershell
.\.venv\Scripts\activate
```

**4. Install the required packages**

```bash
pip install -r requirements.txt
```

**5. Install and download the local language model**

```bash
ollama pull qwen2.5:1.5b
```

**6. Configure the embedding model**

Place the required Sentence Transformer model files in:

```text
models/embedding_model/
```

**7. Run the application**

```bash
streamlit run app.py
```

Open the application in your browser:

```text
http://localhost:8501
```

## 🌐 Offline Operation

After the required Python packages, embedding model, Ollama software, and Qwen model have been installed locally, document processing, retrieval, and AI question answering run on the local machine without requiring an internet connection.

Initial installation and model downloads may require internet access.

## 🎯 Project Objective

To make engineering datasheet analysis faster, easier, and more accessible through a locally running AI assistant that provides technical answers with supporting document evidence.

---

**Project Team:** CHIP DOC

**Project Title:** EDGE AI – Offline Engineering Datasheet Assistant
