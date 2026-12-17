
from pathlib import Path
import json
import pymupdf


# ============================================================
# 1. PROJECT PATHS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

EXTRACTED_TEXT_FOLDER = BASE_DIR / "data" / "extracted_text"
EXTRACTED_TEXT_FOLDER.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def clean_cell(value):
    """
    Preserve the original cell value.
    None remains None; strings are stripped only at the edges.
    """
    if value is None:
        return None

    return str(value).strip()


def build_normalized_table_text(rows):
    """
    Build searchable text from table rows without changing
    the original raw_rows stored in JSON.
    """
    lines = []

    for row in rows:
        values = []

        for cell in row:
            if cell is not None:
                value = str(cell).strip()

                if value:
                    values.append(value)

        if values:
            lines.append(" | ".join(values))

    return "\n".join(lines)


def extract_page_tables(page, page_number):
    """
    Extract tables from one PDF page using PyMuPDF.

    Original extracted cells are preserved in raw_rows.
    Table extraction errors are recorded instead of stopping
    the complete PDF extraction.
    """
    extracted_tables = []

    try:
        table_finder = page.find_tables()
        detected_tables = table_finder.tables

    except Exception as error:
        return [], f"Table detection failed: {error}"

    for table_number, table in enumerate(
        detected_tables,
        start=1
    ):
        try:
            extracted_rows = table.extract()

            if extracted_rows is None:
                extracted_rows = []

            raw_rows = [
                [clean_cell(cell) for cell in row]
                for row in extracted_rows
            ]

            row_count = len(raw_rows)

            column_count = max(
                (len(row) for row in raw_rows),
                default=0
            )

            bbox = getattr(table, "bbox", None)

            if bbox is not None:
                bbox = [float(value) for value in bbox]

            table_data = {
                "table_id": f"P{page_number}_T{table_number}",
                "page_number": page_number,
                "table_number": table_number,
                "row_count": row_count,
                "column_count": column_count,
                "bbox": bbox,
                "raw_rows": raw_rows,
                "normalized_text": build_normalized_table_text(
                    raw_rows
                )
            }

            extracted_tables.append(table_data)

        except Exception as error:
            extracted_tables.append({
                "table_id": f"P{page_number}_T{table_number}",
                "page_number": page_number,
                "table_number": table_number,
                "row_count": 0,
                "column_count": 0,
                "bbox": None,
                "raw_rows": [],
                "normalized_text": "",
                "extraction_error": str(error)
            })

    return extracted_tables, None


def format_table_for_text_file(table):
    """
    Convert a structured table into a readable text section.
    The JSON file remains the authoritative structured output.
    """
    lines = []

    lines.append(
        f"--- TABLE {table['table_number']} "
        f"(Page {table['page_number']}) ---"
    )

    for row in table["raw_rows"]:
        formatted_cells = []

        for cell in row:
            if cell is None:
                formatted_cells.append("")
            else:
                formatted_cells.append(str(cell).strip())

        lines.append(" | ".join(formatted_cells))

    return "\n".join(lines)


# ============================================================
# 3. MAIN PDF READER
# ============================================================

def read_pdf(pdf_path):
    """
    Extract a selectable-text PDF page by page.

    Outputs:
      1. Original page text in a TXT file.
      2. Detected table cells and page metadata in JSON.
      3. Table text sections appended to the TXT file.

    Existing page markers are preserved for compatibility
    with data/page_chunking.py.
    """

    pdf_file = Path(pdf_path)

    if not pdf_file.is_absolute():
        pdf_file = BASE_DIR / pdf_file

    if not pdf_file.is_file():
        raise FileNotFoundError(
            f"PDF file not found: {pdf_file}"
        )

    if pdf_file.suffix.lower() != ".pdf":
        raise ValueError(
            f"Expected a PDF file, received: {pdf_file.name}"
        )

    text_output_file = (
        EXTRACTED_TEXT_FOLDER / f"{pdf_file.stem}.txt"
    )

    structured_output_file = (
        EXTRACTED_TEXT_FOLDER
        / f"{pdf_file.stem}_structured.json"
    )

    all_pages = []
    total_tables = 0
    pages_with_tables = 0
    table_errors = []

    print("\nEDGE AI | PDF Extraction")
    print("=" * 55)
    print("PDF:", pdf_file.name)

    # --------------------------------------------------------
    # Open PDF and extract page text + tables
    # --------------------------------------------------------

    try:
        with pymupdf.open(str(pdf_file)) as document:

            total_pages = len(document)

            if total_pages == 0:
                raise ValueError("The PDF contains no pages.")

            pdf_metadata = document.metadata or {}

            for page_number, page in enumerate(
                document,
                start=1
            ):

                print(
                    f"Processing page {page_number}/{total_pages}..."
                )

                # Original selectable page text
                page_text = page.get_text("text") or ""

                # Table extraction
                page_tables, table_error = extract_page_tables(
                    page,
                    page_number
                )

                if table_error:
                    table_errors.append({
                        "page_number": page_number,
                        "error": table_error
                    })

                if page_tables:
                    pages_with_tables += 1

                total_tables += len(page_tables)

                page_data = {
                    "page_number": page_number,
                    "text": page_text,
                    "tables": page_tables
                }

                all_pages.append(page_data)

    except Exception as error:
        raise RuntimeError(
            f"PDF extraction failed: {error}"
        ) from error

    # --------------------------------------------------------
    # Save backward-compatible TXT output
    # --------------------------------------------------------

    with open(
        text_output_file,
        "w",
        encoding="utf-8"
    ) as file:

        file.write("PDF INFORMATION\n")
        file.write("==============================\n")
        file.write(f"File name: {pdf_file.name}\n")
        file.write(f"Total pages: {total_pages}\n")
        file.write(f"Detected tables: {total_tables}\n")

        for page_data in all_pages:

            page_number = page_data["page_number"]
            page_text = page_data["text"]
            page_tables = page_data["tables"]

            file.write("\n\n")
            file.write(
                f"========== PAGE NUMBER: {page_number} ==========\n"
            )

            if page_text.strip():
                file.write(page_text)
            else:
                file.write(
                    "No readable text found on this page."
                )

            # Append table text separately.
            # The original page text above remains unchanged.
            if page_tables:

                file.write("\n\n")
                file.write(
                    "========== EXTRACTED TABLES ==========\n"
                )

                for table in page_tables:
                    file.write("\n")
                    file.write(
                        format_table_for_text_file(table)
                    )
                    file.write("\n")

    # --------------------------------------------------------
    # Save structured JSON output
    # --------------------------------------------------------

    structured_data = {
        "document": {
            "file_name": pdf_file.name,
            "file_path": str(pdf_file),
            "total_pages": total_pages,
            "total_tables": total_tables,
            "pages_with_tables": pages_with_tables,
            "metadata": pdf_metadata
        },
        "pages": all_pages,
        "table_extraction_errors": table_errors
    }

    with open(
        structured_output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            structured_data,
            file,
            indent=4,
            ensure_ascii=False
        )

    # --------------------------------------------------------
    # Final report
    # --------------------------------------------------------

    result = {
        "pdf_name": pdf_file.name,
        "total_pages": total_pages,
        "total_tables": total_tables,
        "pages_with_tables": pages_with_tables,
        "table_extraction_errors": len(table_errors),
        "text_output": str(text_output_file),
        "structured_output": str(structured_output_file)
    }

    print("\nPDF extraction completed!")
    print("=" * 55)
    print("Total pages:", total_pages)
    print("Total detected tables:", total_tables)
    print("Pages containing tables:", pages_with_tables)
    print("Table extraction errors:", len(table_errors))
    print("\nText output:", text_output_file)
    print("Structured JSON:", structured_output_file)

    return result


# ============================================================
# 4. RUN INDEPENDENTLY
# ============================================================

if __name__ == "__main__":

    pdf_path = input(
        "\nEnter the PDF file path: "
    ).strip().strip('"')

    if not pdf_path:
        print("\nERROR: Please enter a PDF file path.")

    else:
        try:
            result = read_pdf(pdf_path)

            print("\nFINAL RESULT")
            print(json.dumps(
                result,
                indent=4,
                ensure_ascii=False
            ))

        except Exception as error:
            print("\nPDF READER ERROR:")
            print(error)
