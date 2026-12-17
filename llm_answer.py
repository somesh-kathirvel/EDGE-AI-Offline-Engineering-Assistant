
import re
import requests
from decimal import Decimal

from multi_document_retrieval import (
    extract_identifiers,
    exact_identifier_search,
    search_datasheets,
)


# ============================================================
# 1. LOCAL OLLAMA CONFIGURATION
# ============================================================

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL_NAME = "qwen2.5:1.5b"

NOT_FOUND_MESSAGE = "NOT FOUND IN PROVIDED DATASHEET"

INSUFFICIENT_EVIDENCE_MESSAGE = (
    "The available datasheet evidence is insufficient "
    "to answer this question."
)

REQUEST_TIMEOUT = 180
DEFAULT_TOP_K = 8
MAX_EVIDENCE = 10


# ============================================================
# 2. IDENTIFIER DETECTION
# ============================================================

def get_question_identifiers(question):

    if not isinstance(question, str):
        return []

    return extract_identifiers(question)


# ============================================================
# 3. EXACT IDENTIFIER VALIDATION
# ============================================================

def validate_requested_identifiers(question):

    identifiers = get_question_identifiers(question)

    if not identifiers:
        return {
            "has_identifiers": False,
            "valid": True,
            "identifiers": [],
            "missing_identifiers": [],
            "matches": {}
        }

    matches = {}
    missing_identifiers = []

    for identifier in identifiers:

        try:
            results = exact_identifier_search(identifier)

        except Exception as error:
            raise RuntimeError(
                f"Exact identifier search failed for "
                f"{identifier}: {error}"
            ) from error

        matches[identifier] = results

        if not results:
            missing_identifiers.append(identifier)

    return {
        "has_identifiers": True,
        "valid": len(missing_identifiers) == 0,
        "identifiers": identifiers,
        "missing_identifiers": missing_identifiers,
        "matches": matches
    }


# ============================================================
# 4. BUILD EVIDENCE FROM RETRIEVAL RESULTS
# ============================================================

def build_source_evidence(results):

    evidence = []
    seen_chunks = set()

    for rank, item in enumerate(results, start=1):

        chunk_id = item.get("chunk_id")

        if chunk_id is None:
            continue

        if chunk_id in seen_chunks:
            continue

        seen_chunks.add(chunk_id)

        evidence.append({
            "source_rank": rank,
            "chunk_id": chunk_id,
            "document_id": item.get("document_id"),
            "document_name": item.get(
                "document_name",
                "Unknown document"
            ),
            "page": item.get("page_number"),
            "section": item.get(
                "section",
                "Unspecified section"
            ),
            "text": item.get("text", ""),
            "rrf_score": item.get("rrf_score"),
            "base_rrf_score": item.get("base_rrf_score"),
            "intent_boost": item.get("intent_boost"),
            "source_scores": item.get("source_scores", {})
        })

    return evidence


# ============================================================
# 5. COMBINE EXACT AND HYBRID SEARCH RESULTS
# ============================================================

def retrieve_question_evidence(question, top_k=DEFAULT_TOP_K):

    identifier_report = validate_requested_identifiers(question)

    if not identifier_report["valid"]:

        return {
            "status": "not_found",
            "identifier_report": identifier_report,
            "evidence": []
        }

    exact_results = []

    for identifier in identifier_report["identifiers"]:

        matches = identifier_report["matches"].get(
            identifier,
            []
        )

        exact_results.extend(matches)

    exact_results.sort(
        key=lambda item: item.get(
            "exact_quality_score",
            0
        ),
        reverse=True
    )

    hybrid_results = search_datasheets(
        question,
        top_k=top_k
    )

    combined_results = []
    seen_chunks = set()

    for item in exact_results + hybrid_results:

        chunk_id = item.get("chunk_id")

        if chunk_id is None:
            continue

        if chunk_id in seen_chunks:
            continue

        seen_chunks.add(chunk_id)
        combined_results.append(item)

        if len(combined_results) >= MAX_EVIDENCE:
            break

    evidence = build_source_evidence(combined_results)

    if not evidence:

        return {
            "status": "no_evidence",
            "identifier_report": identifier_report,
            "evidence": []
        }

    return {
        "status": "success",
        "identifier_report": identifier_report,
        "evidence": evidence
    }


# ============================================================
# 6. FORMAT EVIDENCE FOR THE LANGUAGE MODEL
# ============================================================

def format_evidence_context(source_evidence):

    context_parts = []

    for item in source_evidence:

        document_name = item.get(
            "document_name",
            "Unknown document"
        )

        page = item.get("page")

        section = item.get(
            "section",
            "Unspecified section"
        )

        context_parts.append(
            f"""
[Evidence {item['source_rank']}]
Document: {document_name}
Page: {page}
Section/Table: {section}
Chunk ID: {item['chunk_id']}

Original datasheet text:
{item['text']}
"""
        )

    return "\n".join(context_parts)


# ============================================================
# 7. SOURCE PAGE EXTRACTION
# ============================================================

def extract_source_pages(source_evidence):

    pages = []

    for item in source_evidence:

        page = item.get("page")

        if page is None:
            continue

        page = str(page)

        if page not in pages:
            pages.append(page)

    return pages


# ============================================================
# 8. EXACT GPIO TABLE-ROW EXTRACTION
# ============================================================

def extract_gpio_row(gpio_identifier, source_evidence):
    """
    Extract the GPIO row from the main pin overview table.

    A valid row must contain the requested GPIO identifier
    inside its function column.
    """

    requested_gpio = gpio_identifier.upper()

    candidates = []

    for item in source_evidence:

        text = item.get("text", "")

        if not text:
            continue

        for line in text.splitlines():

            line = line.strip()

            if "|" not in line:
                continue

            columns = [
                column.strip()
                for column in line.split("|")
            ]

            if len(columns) < 4:
                continue

            if columns[0].upper() != requested_gpio:
                continue

            function_column = columns[-1]

            function_tokens = [
                token.strip().upper()
                for token in function_column.split(",")
            ]

            if requested_gpio not in function_tokens:
                continue

            functions = []

            for function in function_column.split(","):

                function = function.strip()

                if not function:
                    continue

                if function.upper() == requested_gpio:
                    continue

                if function not in functions:
                    functions.append(function)

            if not functions:
                continue

            section = item.get("section", "")

            score = 0

            if "P14_T1" in section:
                score += 100

            if "pin overview" in text.lower():
                score += 50

            if len(functions) > 1:
                score += 10

            candidates.append({
                "score": score,
                "gpio": requested_gpio,
                "functions": functions,
                "document_name": item.get(
                    "document_name",
                    "Unknown document"
                ),
                "page": item.get("page"),
                "section": section or "Unspecified section",
                "chunk_id": item.get("chunk_id"),
                "text": line
            })

    if not candidates:
        return None

    candidates.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    best = candidates[0]
    best.pop("score")

    return best


# ============================================================
# 9. BUILD GPIO ANSWERS DIRECTLY FROM DATASHEET TABLES
# ============================================================

def build_gpio_answer(question, identifier_report, source_evidence):
    """
    Generate GPIO pin-function answers using exact table rows.

    This avoids depending on the language model for GPIO
    pin-function extraction.
    """

    identifiers = identifier_report.get("identifiers", [])

    gpio_identifiers = [
        identifier.upper()
        for identifier in identifiers
        if re.fullmatch(
            r"GPIO\d+",
            identifier,
            re.IGNORECASE
        )
    ]

    # Not a GPIO question: continue with normal RAG and Qwen.
    if not gpio_identifiers:
        return None

    answer_parts = []

    for gpio in gpio_identifiers:

        row = extract_gpio_row(
            gpio,
            source_evidence
        )

        if row is None:

            return {
                "status": "insufficient",
                "answer": (
                    f"{INSUFFICIENT_EVIDENCE_MESSAGE}\n\n"
                    f"No exact pin overview table row was found "
                    f"for {gpio}."
                )
            }

        functions = row["functions"]

        function_list = "\n".join(
            f"- {function}"
            for function in functions
        )

        document_name = row["document_name"]
        page = row["page"]
        section = row["section"]

        citation = (
            f"[{document_name} | Page {page} | {section}]"
        )

        answer_parts.append(
            f"{gpio} Functions:\n"
            f"{function_list}\n\n"
            f"Source: {citation}"
        )

    return {
        "status": "success",
        "answer": "\n\n".join(answer_parts)
    }


# ============================================================
# 10. CITATION VALIDATION
# ============================================================

def validate_answer_citations(answer, source_evidence):

    citation_pattern = re.compile(
        r"\[([^\[\]|]+)\s*\|\s*Page\s+(\d+)"
        r"\s*\|\s*([^\]]+)\]",
        re.IGNORECASE
    )

    citations = citation_pattern.findall(answer)

    available_sources = {
        (
            str(item.get("document_name", "")).strip().lower(),
            str(item.get("page", "")).strip(),
            str(item.get("section", "")).strip().lower()
        )
        for item in source_evidence
    }

    matched = []
    missing = []

    for document_name, page, section in citations:

        citation = (
            document_name.strip().lower(),
            page.strip(),
            section.strip().lower()
        )

        if citation in available_sources:
            matched.append(citation)
        else:
            missing.append(citation)

    if not citations:
        status = "NO DOCUMENT-PAGE-SECTION CITATIONS FOUND"

    elif missing:
        status = "CITATION MISMATCH"

    else:
        status = "CITATIONS MATCH RETRIEVED EVIDENCE"

    return {
        "status": status,
        "citation_count": len(citations),
        "matched_citations": matched,
        "missing_citations": missing
    }


# ============================================================
# 11. ADD A SUPPORTED CITATION IF NECESSARY
# ============================================================

def ensure_supported_citations(answer, source_evidence):

    if not answer or not source_evidence:
        return answer.strip()

    if answer.strip() == NOT_FOUND_MESSAGE:
        return answer.strip()

    pattern = re.compile(
        r"\[([^\[\]|]+)\s*\|\s*Page\s+(\d+)"
        r"\s*\|\s*([^\]]+)\]",
        re.IGNORECASE
    )

    available_sources = {
        (
            str(item.get("document_name", "")).strip().lower(),
            str(item.get("page", "")).strip(),
            str(item.get("section", "")).strip().lower()
        )
        for item in source_evidence
    }

    def replace_invalid_citation(match):

        citation = (
            match.group(1).strip().lower(),
            match.group(2).strip(),
            match.group(3).strip().lower()
        )

        if citation in available_sources:
            return match.group(0)

        return ""

    answer = pattern.sub(
        replace_invalid_citation,
        answer
    ).strip()

    valid_citations = pattern.findall(answer)

    if not valid_citations:

        best_source = source_evidence[0]

        document_name = best_source.get(
            "document_name",
            "Unknown document"
        )

        page = best_source.get("page")

        section = best_source.get(
            "section",
            "Unspecified section"
        )

        citation = (
            f"[{document_name} | Page {page} | {section}]"
        )

        answer += f"\n\nSource: {citation}"

    return answer.strip()


# ============================================================
# 12. TECHNICAL UNIT EXPANSION
# ============================================================

def expand_sampling_units(answer):

    def replace_unit(match):

        value = Decimal(match.group(1))
        unit = match.group(2)

        if unit.lower() == "ksps":
            samples = value * Decimal("1000")

        elif unit.lower() == "msps":
            samples = value * Decimal("1000000")

        else:
            return match.group(0)

        formatted = (
            f"{samples:,.10f}"
            .rstrip("0")
            .rstrip(".")
        )

        return (
            f"{match.group(1)} {unit} "
            f"({formatted} samples per second)"
        )

    pattern = (
        r"(?<![\w.])"
        r"(\d+(?:\.\d+)?)\s*"
        r"(ksps|msps)\b"
        r"(?!\s*(?:\([^)]*\)|=\s*[\d,.]+\s+samples per second))"
    )

    return re.sub(
        pattern,
        replace_unit,
        answer,
        flags=re.IGNORECASE
    )


# ============================================================
# 13. ENGINEERING ANSWER PROMPT
# ============================================================

def build_engineering_prompt(question, context):

    return f"""
You are an engineering datasheet analysis assistant.

Answer using ONLY the original datasheet evidence below.

STRICT RULES:

1. Never invent technical specifications, register names,
   addresses, pin functions, values, units or explanations.

2. Never use outside knowledge to fill gaps.

3. Read tables carefully and preserve row/column relationships.

4. Never combine values from different rows or conditions.

5. For GPIO questions, identify the exact requested GPIO.

6. Never assign a neighbouring pin's function to the
   requested GPIO.

7. For register and address questions, require an exact
   matching identifier in the evidence.

8. Similar-looking identifiers are not equivalent.

9. Do not infer that a register or address exists merely
   because another register or address is mentioned.

10. Distinguish ADC resolution, sampling rate, effective
    voltage range, attenuation and measurement accuracy.

11. Distinguish absolute maximum ratings from
    recommended operating conditions.

12. Preserve numerical values and units exactly.

13. If evidence does not support an answer, say:
    "{INSUFFICIENT_EVIDENCE_MESSAGE}"

CITATION REQUIREMENTS:

14. Every important technical statement must have a citation.

15. Use this exact format:

    [Document Name | Page X | Table/Section]

16. Use the exact document name, page and section shown
    in the evidence.

17. Never invent a citation.

18. Do not cite evidence that does not support the statement.

ANSWER FORMAT:

- Start with a direct answer.
- Use clear technical language.
- Use bullet points when appropriate.
- Include relevant conditions and units.
- Avoid unsupported explanations.

DATASHEET EVIDENCE:

{context}

USER QUESTION:

{question}

TECHNICAL ANSWER:
"""


# ============================================================
# 14. GENERATE ANSWER USING LOCAL OLLAMA
# ============================================================

def generate_local_answer(question, context):

    prompt = build_engineering_prompt(
        question,
        context
    )

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0,
                "top_p": 0.8,
                "num_predict": 400
            }
        },
        timeout=REQUEST_TIMEOUT
    )

    response.raise_for_status()

    result = response.json()

    return result.get(
        "response",
        ""
    ).strip()


# ============================================================
# 15. DISPLAY RETRIEVED EVIDENCE
# ============================================================

def display_source_evidence(evidence):

    print("\n========== RETRIEVED EVIDENCE ==========")

    if not evidence:
        print("No supporting evidence available.")
        return

    for item in evidence:

        print("\nSource Rank:", item["source_rank"])
        print("Document:", item["document_name"])
        print("Chunk ID:", item["chunk_id"])
        print("Page:", item["page"])
        print("Section/Table:", item["section"])

        if item.get("rrf_score") is not None:
            print(
                "RRF Score:",
                f"{item['rrf_score']:.6f}"
            )

        print("\nOriginal Datasheet Text:")
        print("-" * 60)
        print(item["text"])
        print("-" * 60)


# ============================================================
# 16. DISPLAY CITATION VALIDATION
# ============================================================

def display_citation_validation(report):

    print("\n========== CITATION VALIDATION ==========")

    print("Status:", report["status"])
    print("Citation Count:", report["citation_count"])
    print("Matched Citations:", report["matched_citations"])
    print("Missing Citations:", report["missing_citations"])

    print("=========================================")


# ============================================================
# 17. MAIN DATASHEET QUESTION FUNCTION
# ============================================================

def ask_datasheet(question, top_k=DEFAULT_TOP_K):

    print("\nSearching all uploaded datasheets...")

    if not isinstance(question, str) or not question.strip():

        return (
            "Please enter a valid technical question.",
            [],
            []
        )

    question = question.strip()

    # --------------------------------------------------------
    # STEP 1: Exact identifier validation and retrieval
    # --------------------------------------------------------

    print("\nChecking requested engineering identifiers...")

    retrieval_result = retrieve_question_evidence(
        question,
        top_k=top_k
    )

    identifier_report = retrieval_result["identifier_report"]

    if identifier_report["has_identifiers"]:

        print(
            "Detected identifiers:",
            identifier_report["identifiers"]
        )

        if not identifier_report["valid"]:

            print(
                "Unsupported identifiers:",
                identifier_report["missing_identifiers"]
            )

            return (
                NOT_FOUND_MESSAGE,
                [],
                []
            )

        print("All requested identifiers have exact matches.")

    # --------------------------------------------------------
    # STEP 2: Handle missing evidence
    # --------------------------------------------------------

    if retrieval_result["status"] == "not_found":

        return (
            NOT_FOUND_MESSAGE,
            [],
            []
        )

    if retrieval_result["status"] == "no_evidence":

        return (
            INSUFFICIENT_EVIDENCE_MESSAGE,
            [],
            []
        )

    source_evidence = retrieval_result["evidence"]

    source_pages = extract_source_pages(
        source_evidence
    )

    # --------------------------------------------------------
    # STEP 3: Deterministic GPIO pin-function answer
    # --------------------------------------------------------

    gpio_result = build_gpio_answer(
        question,
        identifier_report,
        source_evidence
    )

    if gpio_result is not None:

        print("\nGPIO pin-function question detected.")

        if gpio_result["status"] == "insufficient":

            print("Exact GPIO table row was not found.")

            return (
                gpio_result["answer"],
                source_pages,
                source_evidence
            )

        print("GPIO functions extracted directly from table rows.")

        return (
            gpio_result["answer"],
            source_pages,
            source_evidence
        )

    # --------------------------------------------------------
    # STEP 4: Prepare source context for other questions
    # --------------------------------------------------------

    context = format_evidence_context(
        source_evidence
    )

    if not context.strip():

        return (
            INSUFFICIENT_EVIDENCE_MESSAGE,
            [],
            []
        )

    # --------------------------------------------------------
    # STEP 5: Generate answer using local Qwen
    # --------------------------------------------------------

    print("\nRetrieved evidence successfully.")

    print("Evidence count:", len(source_evidence))

    print("\nGenerating answer using local Qwen model...")

    answer = generate_local_answer(
        question,
        context
    )

    if not answer:

        answer = INSUFFICIENT_EVIDENCE_MESSAGE

    # --------------------------------------------------------
    # STEP 6: Expand technical sampling units
    # --------------------------------------------------------

    answer = expand_sampling_units(answer)

    # --------------------------------------------------------
    # STEP 7: Ensure supported document citations
    # --------------------------------------------------------

    answer = ensure_supported_citations(
        answer,
        source_evidence
    )

    return (
        answer,
        source_pages,
        source_evidence
    )


# ============================================================
# 18. MAIN PROGRAM
# ============================================================

if __name__ == "__main__":

    print("\n==============================================")
    print(" EDGE AI - OFFLINE ENGINEERING ASSISTANT")
    print("==============================================")

    question = input(
        "\nAsk your datasheet question: "
    )

    try:

        answer, pages, evidence = ask_datasheet(question)

        print("\n========== AI ANSWER ==========")
        print(answer)

        print("\n========== SOURCE PAGES ==========")

        if pages:
            print(", ".join(pages))
        else:
            print("No source pages identified.")

        display_source_evidence(evidence)

        citation_report = validate_answer_citations(
            answer,
            evidence
        )

        display_citation_validation(
            citation_report
        )

        print("\n==============================================")

    except requests.exceptions.ConnectionError:

        print("\nOllama connection error!")
        print("Check whether the local Ollama service is running.")

    except requests.exceptions.Timeout:

        print("\nOllama request timed out.")
        print("Please try again.")

    except requests.exceptions.RequestException as error:

        print("\nOllama API error:", error)

    except Exception as error:

        print("\nApplication error:", error)
