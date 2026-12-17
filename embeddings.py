

from pathlib import Path
import json
import numpy as np
from sentence_transformers import SentenceTransformer

# Project folder
BASE_DIR = Path(__file__).resolve().parent

# Input file
input_file = BASE_DIR / "data" / "page_chunks" / "page_chunks.json"

# Model storage folder
model_folder = BASE_DIR / "models" / "embedding_model"
model_folder.parent.mkdir(parents=True, exist_ok=True)

# Output folder
output_folder = BASE_DIR / "data" / "embeddings"
output_folder.mkdir(parents=True, exist_ok=True)

# Check input file
if not input_file.exists():
    raise FileNotFoundError(f"Chunks file not found: {input_file}")

# Load chunks
with open(input_file, "r", encoding="utf-8") as file:
    chunks = json.load(file)

print("Total chunks loaded:", len(chunks))

# Disable optional kernels for Windows compatibility
model_kwargs = {"use_kernels": False}

# Load an existing local model or download it once
if model_folder.exists() and any(model_folder.iterdir()):
    print("Loading locally saved embedding model...")
    model = SentenceTransformer(
        str(model_folder),
        device="cpu",
        model_kwargs=model_kwargs
    )
else:
    print("Downloading embedding model for first-time use...")
    model = SentenceTransformer(
        "sentence-transformers/all-MiniLM-L6-v2",
        device="cpu",
        model_kwargs=model_kwargs
    )

    model.save(str(model_folder))
    print("Embedding model saved locally!")

# Extract chunk text
texts = [chunk["text"] for chunk in chunks]

# Generate embeddings
print("Generating embeddings. Please wait...")

embeddings = model.encode(
    texts,
    batch_size=4,
    show_progress_bar=True,
    convert_to_numpy=True,
    normalize_embeddings=True
)

# Save numerical vectors
embedding_file = output_folder / "embeddings.npy"
np.save(embedding_file, embeddings)

# Save corresponding chunk information
metadata_file = output_folder / "chunk_metadata.json"

with open(metadata_file, "w", encoding="utf-8") as file:
    json.dump(chunks, file, indent=4, ensure_ascii=False)

print("\nEmbedding generation completed successfully!")
print("Total embeddings:", len(embeddings))
print("Vector dimensions:", embeddings.shape[1])
print("Embeddings saved at:", embedding_file)
print("Metadata saved at:", metadata_file)
