
from pathlib import Path
import hashlib
import json
import re

import numpy as np
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

from datasheet_manager import get_all_chunks


# ============================================================
# 1. CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

MODEL_FOLDER = BASE_DIR / "models" / "embedding_model"

INDEX_FOLDER = BASE_DIR / "data" / "embeddings"

VECTOR_FILE = INDEX_FOLDER / "multi_document_vectors.npy"
METADATA_FILE = INDEX_FOLDER / "multi_document_metadata.json"

DEFAULT_TOP_K = 8
DEFAULT_CANDIDATE_K = 100

RRF_CONSTANT = 60

MODEL_NAME = "all-MiniLM-L6-v2"
VECTOR_DIMENSION = 384

TOKEN_PATTERN = re.compile(
    r"0x[0-9a-fA-F]+|[a-zA-Z0-9_]+"
)

# Engineering identifiers that may not contain underscores.
# These must be recognized in addition to GPIO and hex values.

ENGINEERING_IDENTIFIER_PATTERNS = [
    re.compile(r"TOUCH\d+", re.IGNORECASE),
    re.compile(r"HSPI[A-Z0-9_]*", re.IGNORECASE),
    re.compile(r"HS\d+_[A-Z0-9_]+", re.IGNORECASE),
    re.compile(r"ADC\d+_CH\d+", re.IGNORECASE),
    re.compile(r"RTC_GPIO\d+", re.IGNORECASE),
    re.compile(r"GPIO\d+", re.IGNORECASE),
    re.compile(r"DAC_\d+", re.IGNORECASE),
    re.compile(r"EMAC_[A-Z0-9_]+", re.IGNORECASE),
    re.compile(r"SD_[A-Z0-9_]+", re.IGNORECASE),
    re.compile(r"SENSOR_CAP[PN]", re.IGNORECASE),
    re.compile(r"VDET_[A-Z0-9_]+", re.IGNORECASE),
    re.compile(r"CHIP_PU", re.IGNORECASE),
    re.compile(r"IO_MUX", re.IGNORECASE),
    re.compile(r"MT(?:MS|DI|CK|DO)", re.IGNORECASE),
    re.compile(r"32K_[A-Z0-9_]+", re.IGNORECASE),
    re.compile(r"VDD[A-Z0-9_]+", re.IGNORECASE),
]

# Identifiers that indicate an actual GPIO function mapping.

GPIO_FUNCTION_PATTERN = re.compile(
    r"\b(?:"
    r"ADC\d+_CH\d+|"
    r"RTC_GPIO\d+|"
    r"TOUCH\d+|"
    r"DAC_\d+|"
    r"EMAC_[A-Z0-9_]+"
    r")\b",
    re.IGNORECASE
)

_model = None
_chunks = None
_embeddings = None
_bm25 = None
_bm25_tokens = None


# ============================================================
# 2. TOKENIZATION
# ============================================================

def tokenize(text):

    if not isinstance(text, str):
        return []

    return TOKEN_PATTERN.findall(text.lower())


# ============================================================
# 3. LOAD LOCAL EMBEDDING MODEL
# ============================================================

def load_model():

    global _model

    if _model is not None:
        return _model

    if not MODEL_FOLDER.is_dir():
        raise FileNotFoundError(
            f"Local embedding model not found: {MODEL_FOLDER}"
        )

    if not any(MODEL_FOLDER.iterdir()):
        raise FileNotFoundError(
            "Local embedding model folder is empty."
        )

    _model = SentenceTransformer(
        str(MODEL_FOLDER),
        device="cpu",
        model_kwargs={"use_kernels": False},
        local_files_only=True
    )

    return _model


# ============================================================
# 4. LOAD INDEXED DOCUMENT CHUNKS
# ============================================================

def load_chunks():

    global _chunks

    chunks = get_all_chunks()

    if not chunks:
        raise ValueError(
            "No indexed datasheet chunks found."
        )

    required_fields = {
        "chunk_id",
        "document_id",
        "document_name",
        "page_number",
        "section",
        "text"
    }

    seen_ids = set()

    for index, chunk in enumerate(chunks):

        missing = required_fields - set(chunk.keys())

        if missing:
            raise ValueError(
                f"Chunk {index} is missing fields: {missing}"
            )

        if not isinstance(chunk["text"], str):
            raise ValueError(
                f"Chunk {index} contains invalid text."
            )

        if not chunk["text"].strip():
            raise ValueError(
                f"Chunk {index} contains empty text."
            )

        chunk_id = str(chunk["chunk_id"])

        if chunk_id in seen_ids:
            raise ValueError(
                f"Duplicate chunk ID found: {chunk_id}"
            )

        seen_ids.add(chunk_id)

        chunk["chunk_id"] = chunk_id

        chunk["page_number"] = int(
            chunk["page_number"]
        )

    _chunks = chunks

    return _chunks


# ============================================================
# 5. CREATE CHUNK INDEX FINGERPRINT
# ============================================================

def create_index_fingerprint():

    if _chunks is None:
        load_chunks()

    digest = hashlib.sha256()

    for chunk in _chunks:

        digest.update(
            str(chunk["chunk_id"]).encode("utf-8")
        )

        digest.update(
            str(chunk["document_id"]).encode("utf-8")
        )

        digest.update(
            chunk["text"].encode("utf-8")
        )

        digest.update(b"\n")

    return digest.hexdigest()


# ============================================================
# 6. BUILD BM25 INDEX
# ============================================================

def build_bm25():

    global _bm25
    global _bm25_tokens

    if _chunks is None:
        load_chunks()

    _bm25_tokens = [
        tokenize(chunk["text"])
        for chunk in _chunks
    ]

    _bm25 = BM25Okapi(_bm25_tokens)

    return _bm25


# ============================================================
# 7. BUILD OR LOAD DENSE VECTOR INDEX
# ============================================================

def build_dense_index(force_rebuild=False):

    global _embeddings

    INDEX_FOLDER.mkdir(
        parents=True,
        exist_ok=True
    )

    if _chunks is None:
        load_chunks()

    current_ids = [
        str(chunk["chunk_id"])
        for chunk in _chunks
    ]

    current_fingerprint = create_index_fingerprint()

    # --------------------------------------------------------
    # LOAD EXISTING INDEX
    # --------------------------------------------------------

    if (
        not force_rebuild
        and VECTOR_FILE.is_file()
        and METADATA_FILE.is_file()
    ):

        try:

            with open(
                METADATA_FILE,
                "r",
                encoding="utf-8"
            ) as file:

                metadata = json.load(file)

            metadata_valid = (
                metadata.get("chunk_ids") == current_ids
                and metadata.get("model") == MODEL_NAME
                and metadata.get("vector_dimensions")
                    == VECTOR_DIMENSION
                and metadata.get("chunk_count")
                    == len(current_ids)
                and metadata.get("fingerprint")
                    == current_fingerprint
            )

            if metadata_valid:

                vectors = np.load(
                    VECTOR_FILE,
                    allow_pickle=False
                )

                vector_valid = (
                    vectors.ndim == 2
                    and vectors.shape == (
                        len(_chunks),
                        VECTOR_DIMENSION
                    )
                    and np.isfinite(vectors).all()
                )

                if vector_valid:

                    _embeddings = vectors.astype(
                        np.float32,
                        copy=False
                    )

                    return {
                        "status": "loaded",
                        "chunks": len(_chunks),
                        "shape": list(_embeddings.shape)
                    }

        except Exception:
            pass

    # --------------------------------------------------------
    # GENERATE LOCAL EMBEDDINGS
    # --------------------------------------------------------

    model = load_model()

    texts = [
        chunk["text"]
        for chunk in _chunks
    ]

    vectors = model.encode(
        texts,
        batch_size=4,
        show_progress_bar=True,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    vectors = np.asarray(
        vectors,
        dtype=np.float32
    )

    if vectors.ndim != 2:
        raise ValueError(
            "Embedding output must be a 2D matrix."
        )

    if vectors.shape != (
        len(_chunks),
        VECTOR_DIMENSION
    ):
        raise ValueError(
            f"Unexpected embedding shape: {vectors.shape}"
        )

    if not np.isfinite(vectors).all():
        raise ValueError(
            "Embedding output contains invalid values."
        )

    # --------------------------------------------------------
    # SAVE VECTOR INDEX
    # --------------------------------------------------------

    temporary_vector = (
        INDEX_FOLDER / "multi_document_vectors.tmp.npy"
    )

    temporary_metadata = (
        INDEX_FOLDER / "multi_document_metadata.tmp"
    )

    np.save(
        temporary_vector,
        vectors
    )

    with open(
        temporary_metadata,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            {
                "model": MODEL_NAME,
                "chunk_ids": current_ids,
                "vector_dimensions": int(vectors.shape[1]),
                "chunk_count": len(current_ids),
                "fingerprint": current_fingerprint
            },
            file,
            indent=4
        )

    temporary_vector.replace(VECTOR_FILE)
    temporary_metadata.replace(METADATA_FILE)

    _embeddings = vectors

    return {
        "status": "built",
        "chunks": len(_chunks),
        "shape": list(vectors.shape)
    }


# ============================================================
# 8. EXACT IDENTIFIER EXTRACTION
# ============================================================

def extract_identifiers(query):

    """
    Extract engineering identifiers from a question.

    Supported examples:
        GPIO27
        ADC2_CH7
        RTC_GPIO17
        TOUCH7
        DAC_1
        EMAC_RX_DV
        HSPICLK
        HS2_CLK
        SD_CLK
        CHIP_PU
        VDD3P3_RTC
        0x40012C00
        TIM1_CR1
    """

    if not isinstance(query, str):
        return []

    tokens = TOKEN_PATTERN.findall(query)

    identifiers = []

    for token in tokens:

        lower_token = token.lower()

        is_hex = bool(
            re.fullmatch(
                r"0x[0-9a-f]+",
                lower_token
            )
        )

        is_gpio = bool(
            re.fullmatch(
                r"gpio\d+",
                lower_token
            )
        )

        has_underscore = "_" in token

        is_engineering_identifier = any(
            pattern.fullmatch(token)
            for pattern in ENGINEERING_IDENTIFIER_PATTERNS
        )

        if (
            is_hex
            or is_gpio
            or has_underscore
            or is_engineering_identifier
        ):

            identifiers.append(token)

    return list(dict.fromkeys(identifiers))


# ============================================================
# 9. GPIO FUNCTION EVIDENCE VALIDATION
# ============================================================

def has_gpio_function_mapping(text, identifiers):

    """
    Checks whether a requested GPIO identifier is followed
    by actual function information.

    A simple mention in revision history is not sufficient.
    """

    if not isinstance(text, str):
        return False

    gpio_identifiers = [
        item
        for item in identifiers
        if re.fullmatch(
            r"gpio\d+",
            item,
            re.IGNORECASE
        )
    ]

    if not gpio_identifiers:
        return False

    for identifier in gpio_identifiers:

        pattern = (
            r"(?<![A-Za-z0-9_])"
            + re.escape(identifier)
            + r"(?![A-Za-z0-9_])"
        )

        for match in re.finditer(
            pattern,
            text,
            flags=re.IGNORECASE
        ):

            evidence_window = text[
                match.start():
                match.start() + 350
            ]

            if GPIO_FUNCTION_PATTERN.search(
                evidence_window
            ):
                return True

    return False


# ============================================================
# 10. EXACT IDENTIFIER SEARCH
# ============================================================

def exact_identifier_search(query):

    if _chunks is None:
        load_chunks()

    identifiers = extract_identifiers(query)

    if not identifiers:
        return []

    matches = []

    is_gpio_query = any(
        re.fullmatch(
            r"gpio\d+",
            item,
            re.IGNORECASE
        )
        for item in identifiers
    )

    for chunk in _chunks:

        text = chunk["text"]
        lower_text = text.lower()

        matched_identifiers = []

        for identifier in identifiers:

            pattern = (
                r"(?<![A-Za-z0-9_])"
                + re.escape(identifier)
                + r"(?![A-Za-z0-9_])"
            )

            if re.search(
                pattern,
                text,
                flags=re.IGNORECASE
            ):

                matched_identifiers.append(identifier)

        if not matched_identifiers:
            continue

        quality_score = 0

        # ----------------------------------------------------
        # GPIO PIN FUNCTION PRIORITY
        # ----------------------------------------------------

        if is_gpio_query:

            has_real_mapping = has_gpio_function_mapping(
                text,
                identifiers
            )

            if has_real_mapping:

                quality_score += 200

                if "pin overview" in lower_text:
                    quality_score += 100

                if chunk["section"].lower().startswith("table"):
                    quality_score += 20

            else:

                quality_score -= 100

                if "revision history" in lower_text:
                    quality_score -= 50

                if "pin layout" in lower_text:
                    quality_score -= 30

        # ----------------------------------------------------
        # REGISTER AND HEXADECIMAL ADDRESS PRIORITY
        # ----------------------------------------------------

        if any(
            re.fullmatch(
                r"0x[0-9a-f]+",
                identifier,
                re.IGNORECASE
            )
            for identifier in identifiers
        ):

            if "register" in lower_text:
                quality_score += 40

            if "address" in lower_text:
                quality_score += 30

        if any(
            "_" in identifier
            for identifier in identifiers
        ):

            if "register" in lower_text:
                quality_score += 30

        quality_score += min(
            len(text) // 100,
            10
        )

        matches.append({

            **chunk,

            "matched_identifiers": matched_identifiers,

            "exact_quality_score": quality_score

        })

    matches.sort(
        key=lambda item: (
            item["exact_quality_score"],
            item["page_number"]
        ),
        reverse=True
    )

    return matches


# ============================================================
# 11. DENSE SEMANTIC SEARCH
# ============================================================

def dense_search(query, candidate_k):

    global _embeddings

    if _chunks is None:
        load_chunks()

    if _embeddings is None:
        build_dense_index()

    model = load_model()

    query_vector = model.encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    query_vector = np.asarray(
        query_vector[0],
        dtype=np.float32
    )

    if not np.isfinite(query_vector).all():
        raise ValueError(
            "Query embedding contains invalid values."
        )

    scores = _embeddings @ query_vector

    candidate_k = min(
        candidate_k,
        len(_chunks)
    )

    indices = np.argsort(scores)[::-1][:candidate_k]

    return [
        {
            "chunk": _chunks[int(index)],
            "score": float(scores[index])
        }
        for index in indices
    ]


# ============================================================
# 12. BM25 KEYWORD SEARCH
# ============================================================

def bm25_search(query, candidate_k):

    if _chunks is None:
        load_chunks()

    if _bm25 is None:
        build_bm25()

    query_tokens = tokenize(query)

    if not query_tokens:
        return []

    scores = _bm25.get_scores(query_tokens)

    candidate_k = min(
        candidate_k,
        len(_chunks)
    )

    indices = np.argsort(scores)[::-1][:candidate_k]

    return [
        {
            "chunk": _chunks[int(index)],
            "score": float(scores[index])
        }
        for index in indices
        if scores[index] > 0
    ]


# ============================================================
# 13. GPIO INTENT DETECTION
# ============================================================

def is_gpio_query(query):

    identifiers = extract_identifiers(query)

    return any(
        re.fullmatch(
            r"gpio\d+",
            identifier,
            re.IGNORECASE
        )
        for identifier in identifiers
    )


# ============================================================
# 14. FINAL RESULT RELEVANCE BOOST
# ============================================================

def calculate_intent_boost(query, chunk):

    if not is_gpio_query(query):
        return 0.0

    text = chunk["text"]
    lower_text = text.lower()

    identifiers = extract_identifiers(query)

    has_real_mapping = has_gpio_function_mapping(
        text,
        identifiers
    )

    if not has_real_mapping:
        return -0.060

    boost = 0.0

    if "pin overview" in lower_text:
        boost += 0.120

    normalized_text = re.sub(
        r"\s+",
        " ",
        lower_text
    )

    if re.search(
        r"name\s*\|\s*no\.\s*\|\s*type\s*\|\s*function",
        normalized_text
    ):
        boost += 0.030

    if chunk["section"].lower().startswith("table"):
        boost += 0.010

    return boost


# ============================================================
# 15. HYBRID SEARCH USING RRF
# ============================================================

def search_datasheets(
    query,
    top_k=DEFAULT_TOP_K,
    candidate_k=DEFAULT_CANDIDATE_K
):

    if not isinstance(query, str) or not query.strip():
        raise ValueError(
            "Enter a valid search question."
        )

    if (
        not isinstance(top_k, int)
        or not isinstance(candidate_k, int)
        or isinstance(top_k, bool)
        or isinstance(candidate_k, bool)
        or top_k <= 0
        or candidate_k <= 0
    ):
        raise ValueError(
            "top_k and candidate_k must be positive integers."
        )

    if _chunks is None:
        load_chunks()

    if _bm25 is None:
        build_bm25()

    if _embeddings is None:
        build_dense_index()

    # --------------------------------------------------------
    # RUN ALL THREE RETRIEVAL METHODS
    # --------------------------------------------------------

    exact_results = exact_identifier_search(query)

    keyword_results = bm25_search(
        query,
        candidate_k
    )

    semantic_results = dense_search(
        query,
        candidate_k
    )

    # --------------------------------------------------------
    # RECIPROCAL RANK FUSION
    # --------------------------------------------------------

    fused_scores = {}
    result_lookup = {}

    def add_ranked_results(results, source):

        for rank, item in enumerate(
            results,
            start=1
        ):

            if source == "exact":
                chunk = item
            else:
                chunk = item["chunk"]

            chunk_id = chunk["chunk_id"]

            if chunk_id not in fused_scores:

                fused_scores[chunk_id] = {
                    "exact": 0.0,
                    "bm25": 0.0,
                    "dense": 0.0
                }

            fused_scores[chunk_id][source] += (
                1.0 / (RRF_CONSTANT + rank)
            )

            result_lookup[chunk_id] = chunk

    add_ranked_results(
        exact_results,
        "exact"
    )

    add_ranked_results(
        keyword_results,
        "bm25"
    )

    add_ranked_results(
        semantic_results,
        "dense"
    )

    # --------------------------------------------------------
    # CALCULATE FINAL SCORES
    # --------------------------------------------------------

    ranked = []

    for chunk_id, source_scores in fused_scores.items():

        base_score = sum(
            source_scores.values()
        )

        chunk = result_lookup[chunk_id]

        intent_boost = calculate_intent_boost(
            query,
            chunk
        )

        final_score = base_score + intent_boost

        ranked.append({

            **chunk,

            "rrf_score": final_score,

            "base_rrf_score": base_score,

            "intent_boost": intent_boost,

            "source_scores": source_scores

        })

    # --------------------------------------------------------
    # SORT BY FINAL RELEVANCE
    # --------------------------------------------------------

    ranked.sort(
        key=lambda item: (
            item["rrf_score"],
            item["base_rrf_score"]
        ),
        reverse=True
    )

    return ranked[:top_k]


# ============================================================
# 16. RESET IN-MEMORY INDEX
# ============================================================

def reset_index():

    global _chunks
    global _embeddings
    global _bm25
    global _bm25_tokens

    _chunks = None
    _embeddings = None
    _bm25 = None
    _bm25_tokens = None
