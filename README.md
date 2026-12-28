\# EDGE AI – Offline Engineering Datasheet Assistant



An offline AI-powered engineering assistant that helps users search, understand, and retrieve technical information from electronic component datasheets.



\## Project Overview



EDGE AI is a local AI-based datasheet assistant designed to simplify engineering document analysis. It uses Retrieval-Augmented Generation (RAG), hybrid information retrieval, and a locally running language model to provide answers supported by relevant datasheet evidence.



The application supports multiple datasheets through a Streamlit-based interface.



\## Key Features



\- Offline question answering using a locally running AI model.

\- Multiple PDF datasheet management.

\- Hybrid retrieval combining semantic search and BM25 keyword search.

\- Exact technical identifier and GPIO pin lookup.

\- Evidence-based answers with datasheet page references.

\- Local PDF text and table extraction.

\- Local storage of datasheets and generated indexes.

\- User-friendly Streamlit interface.



\## Technology Stack



\- Python

\- Streamlit

\- Ollama

\- Qwen 2.5 (1.5B)

\- Sentence Transformers

\- NumPy

\- BM25

\- PyMuPDF

\- SQLite



\## Architecture



1\. Datasheet Upload – Users upload engineering PDF datasheets.

2\. Document Processing – PDF text and tables are extracted.

3\. Chunking – Extracted content is divided into searchable sections.

4\. Embedding Generation – A local Sentence Transformer model generates embeddings.

5\. Hybrid Retrieval – Semantic search, keyword search, and exact identifier matching retrieve relevant evidence.

6\. AI Response Generation – The local Qwen model generates an answer using retrieved context.

7\. Evidence Display – Relevant datasheet references and page information are displayed.



\## Local Setup



\### Prerequisites



\- Python 3.12 or compatible version.

\- Ollama installed.

\- Qwen 2.5 (1.5B) model.

\- Local Sentence Transformer embedding model.



\### Installation



Clone the repository:



```bash

git clone https://github.com/somesh-kathirvel/EDGE-AI-Offline-Engineering-Assistant.git

cd EDGE-AI-Offline-Engineering-Assistant

```



Create a virtual environment:



```bash

python -m venv .venv

```



Activate it in PowerShell:



```powershell

.\\.venv\\Scripts\\Activate.ps1

```



Install dependencies:



```bash

pip install -r requirements.txt

```



\### AI Model Setup



Install and configure Ollama separately.



Download the language model:



```bash

ollama pull qwen2.5:1.5b

```



The embedding model used by this project is:



`all-MiniLM-L6-v2`



Place its local model files inside:



`models/embedding\_model/`



The application expects the embedding model to be available locally.



\### Run the Application



```bash

streamlit run app.py

```



\## Offline Operation



After the required Python packages, embedding model, Ollama software, and Qwen model have been installed locally, document processing, retrieval, and AI question answering run on the local machine without requiring an internet connection.



Initial installation and model downloads may require internet access.



\## Project Team



\*\*Team Name:\*\* CHIP DOC



\## Project Objective



To make engineering datasheet analysis faster, easier, and more accessible through a locally running AI assistant that provides technical answers with supporting document evidence.



\---



\*\*EDGE AI – Offline Engineering Datasheet Assistant\*\*

## Application Screenshots

### EDGE AI Dashboard

![EDGE AI Dashboard](screenshots/dashboard.png)