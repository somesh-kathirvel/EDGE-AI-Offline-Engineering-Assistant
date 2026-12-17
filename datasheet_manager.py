
from pathlib import Path
import sqlite3
import uuid
import hashlib
import json
import shutil
import os
from datetime import datetime, timezone

import pymupdf


# ============================================================
# 1. PROJECT PATHS AND CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

LIBRARY_DIR = BASE_DIR / "data" / "library"
DATABASE_DIR = BASE_DIR / "data" / "database"
DATABASE_PATH = DATABASE_DIR / "datasheets.db"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150

LIBRARY_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. DATABASE CONNECTION
# ============================================================

def get_connection():

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30
    )

    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")

    return connection


# ============================================================
# 3. DATABASE INITIALIZATION
# ============================================================

def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                document_id TEXT PRIMARY KEY,
                file_name TEXT NOT NULL,
                file_hash TEXT NOT NULL UNIQUE,
                file_path TEXT NOT NULL,
                page_count INTEGER DEFAULT 0,
                chunk_count INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'uploaded',
                created_at TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                section TEXT,
                chunk_text TEXT NOT NULL,

                FOREIGN KEY(document_id)
                REFERENCES documents(document_id)
                ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_chunks_document
            ON chunks(document_id)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_chunks_page
            ON chunks(document_id, page_number)
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_documents_status
            ON documents(status)
        """)


# ============================================================
# 4. FILE HASH
# ============================================================

def calculate_file_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        for block in iter(
            lambda: file.read(1024 * 1024),
            b""
        ):

            sha256.update(block)

    return sha256.hexdigest()


# ============================================================
# 5. PATH VALIDATION
# ============================================================

def _is_inside_directory(path, directory):

    path = Path(path).resolve()
    directory = Path(directory).resolve()

    try:
        path.relative_to(directory)
        return True

    except ValueError:
        return False


def _get_document_folder(document_id):

    if not isinstance(document_id, str):
        raise TypeError("Document ID must be a string.")

    if not document_id.strip():
        raise ValueError("Document ID cannot be empty.")

    if Path(document_id).name != document_id:
        raise ValueError("Invalid document ID.")

    folder = (LIBRARY_DIR / document_id).resolve()

    if not _is_inside_directory(folder, LIBRARY_DIR):
        raise ValueError("Invalid document folder.")

    return folder


def _get_stored_pdf_path(document_info):

    folder = _get_document_folder(
        document_info["document_id"]
    )

    stored_path = Path(document_info["file_path"])

    if stored_path.is_absolute():
        pdf_path = stored_path.resolve()
    else:
        pdf_path = (BASE_DIR / stored_path).resolve()

    if not _is_inside_directory(pdf_path, folder):
        raise ValueError("Stored PDF path is outside its document folder.")

    return pdf_path


# ============================================================
# 6. TABLE EXTRACTION HELPERS
# ============================================================

def clean_cell(value):

    if value is None:
        return None

    return str(value).strip()


def build_normalized_table_text(rows):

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

    extracted_tables = []
    table_errors = []

    try:

        table_finder = page.find_tables()
        detected_tables = table_finder.tables

    except Exception as error:

        table_errors.append(str(error))
        return extracted_tables, table_errors

    for table_number, table in enumerate(
        detected_tables,
        start=1
    ):

        try:

            extracted_rows = table.extract() or []

            raw_rows = [
                [clean_cell(cell) for cell in row]
                for row in extracted_rows
            ]

            bbox = getattr(table, "bbox", None)

            if bbox is not None:
                bbox = [float(value) for value in bbox]

            table_data = {

                "table_id": f"P{page_number}_T{table_number}",

                "page_number": page_number,

                "table_number": table_number,

                "row_count": len(raw_rows),

                "column_count": max(
                    (len(row) for row in raw_rows),
                    default=0
                ),

                "bbox": bbox,

                "raw_rows": raw_rows,

                "normalized_text":
                    build_normalized_table_text(raw_rows)

            }

            extracted_tables.append(table_data)

        except Exception as error:

            table_errors.append(
                f"Table {table_number}: {error}"
            )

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

    return extracted_tables, table_errors


# ============================================================
# 7. TEXT CHUNKING HELPERS
# ============================================================

def split_text_into_chunks(
    text,
    chunk_size=CHUNK_SIZE,
    overlap=CHUNK_OVERLAP
):

    if not isinstance(text, str):
        return []

    text = text.strip()

    if not text:
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")

    if overlap < 0 or chunk_size <= overlap:
        raise ValueError(
            "chunk_size must be greater than overlap."
        )

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        if end < len(text):

            minimum_end = start + (chunk_size // 2)

            paragraph_position = text.rfind(
                "\n\n",
                minimum_end,
                end
            )

            line_position = text.rfind(
                "\n",
                minimum_end,
                end
            )

            if paragraph_position != -1:
                end = paragraph_position

            elif line_position != -1:
                end = line_position

        chunk_text = text[start:end].strip()

        if chunk_text:
            chunks.append(chunk_text)

        if end >= len(text):
            break

        start = max(
            start + 1,
            end - overlap
        )

    return chunks


# ============================================================
# 8. BUILD PAGE-AWARE CHUNKS
# ============================================================

def build_document_chunks(document_id, file_name, pages):

    all_chunks = []

    for page_data in pages:

        page_number = page_data["page_number"]
        page_text = page_data["text"]

        # ----------------------------------------------------
        # A. Normal page text chunks
        # ----------------------------------------------------

        text_parts = split_text_into_chunks(page_text)

        for part_number, text_part in enumerate(
            text_parts,
            start=1
        ):

            all_chunks.append({

                "chunk_id": uuid.uuid4().hex,

                "document_id": document_id,

                "document_name": file_name,

                "page_number": page_number,

                "section": f"Page text - Part {part_number}",

                "chunk_type": "page_text",

                "table_id": None,

                "text": text_part

            })

        # ----------------------------------------------------
        # B. Separate table chunks
        # ----------------------------------------------------

        for table in page_data["tables"]:

            normalized_text = table["normalized_text"]

            if not normalized_text.strip():
                continue

            table_text = (
                f"Document: {file_name}\n"
                f"Page: {page_number}\n"
                f"Table: {table['table_id']}\n"
                f"{normalized_text}"
            )

            all_chunks.append({

                "chunk_id": uuid.uuid4().hex,

                "document_id": document_id,

                "document_name": file_name,

                "page_number": page_number,

                "section": f"Table {table['table_id']}",

                "chunk_type": "table",

                "table_id": table["table_id"],

                "text": table_text

            })

    return all_chunks


# ============================================================
# 9. SAFE JSON WRITING
# ============================================================

def _write_json_temporary(data, destination):

    destination = Path(destination)

    temporary = destination.with_name(
        destination.name + f".{uuid.uuid4().hex}.tmp"
    )

    try:

        with open(
            temporary,
            "w",
            encoding="utf-8"
        ) as file:

            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False
            )

            file.flush()
            os.fsync(file.fileno())

        return temporary

    except Exception:

        temporary.unlink(missing_ok=True)
        raise


def _replace_json_files(staged_files):

    backups = {}
    replaced = []

    try:

        for temporary, destination in staged_files:

            destination = Path(destination)
            temporary = Path(temporary)

            backup = destination.with_name(
                destination.name + f".{uuid.uuid4().hex}.bak"
            )

            if destination.exists():
                shutil.copy2(destination, backup)
                backups[destination] = backup
            else:
                backups[destination] = None

            os.replace(temporary, destination)
            replaced.append(destination)

        return backups

    except Exception:

        for destination in reversed(replaced):

            backup = backups.get(destination)

            if backup and backup.exists():
                os.replace(backup, destination)

            else:
                destination.unlink(missing_ok=True)

        raise


def _restore_json_files(backups):

    for destination, backup in backups.items():

        if backup and backup.exists():
            os.replace(backup, destination)

        else:
            Path(destination).unlink(missing_ok=True)


def _cleanup_json_files(staged_files, backups=None):

    for temporary, _ in staged_files:
        Path(temporary).unlink(missing_ok=True)

    if backups:

        for backup in backups.values():

            if backup:
                Path(backup).unlink(missing_ok=True)


# ============================================================
# 10. REGISTER A PDF
# ============================================================

def register_datasheet(source_path, original_filename=None):

    source_path = Path(source_path)

    if not source_path.is_absolute():
        source_path = BASE_DIR / source_path

    source_path = source_path.resolve()

    if not source_path.is_file():
        raise FileNotFoundError(
            f"PDF not found: {source_path}"
        )

    if source_path.suffix.lower() != ".pdf":
        raise ValueError("Only PDF files are supported.")

    # Preserve the original uploaded filename when provided.
    if original_filename is not None:

        file_name = Path(str(original_filename)).name

        if not file_name.lower().endswith(".pdf"):
            raise ValueError("Original filename must end with .pdf.")

        if file_name in ("", ".", ".."):
            raise ValueError("Invalid original filename.")

    else:
        file_name = source_path.name

    # Verify the PDF can be opened.
    with pymupdf.open(str(source_path)) as pdf:

        page_count = len(pdf)

        if page_count == 0:
            raise ValueError("PDF contains no pages.")

    file_hash = calculate_file_hash(source_path)

    initialize_database()

    with get_connection() as connection:

        existing = connection.execute(
            """
            SELECT document_id, file_name
            FROM documents
            WHERE file_hash = ?
            """,
            (file_hash,)
        ).fetchone()

        if existing:

            return {

                "status": "duplicate",

                "document_id": existing["document_id"],

                "file_name": existing["file_name"]

            }

        document_id = uuid.uuid4().hex
        document_folder = _get_document_folder(document_id)

        document_folder.mkdir(
            parents=True,
            exist_ok=False
        )

        destination = document_folder / "original.pdf"

        try:

            shutil.copy2(source_path, destination)

            stored_path = destination.relative_to(
                BASE_DIR
            ).as_posix()

            connection.execute(
                """
                INSERT INTO documents (
                    document_id,
                    file_name,
                    file_hash,
                    file_path,
                    page_count,
                    chunk_count,
                    status,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    file_name,
                    file_hash,
                    stored_path,
                    page_count,
                    0,
                    "uploaded",
                    datetime.now(timezone.utc).isoformat()
                )
            )

            return {

                "status": "success",

                "document_id": document_id,

                "file_name": file_name,

                "page_count": page_count

            }

        except Exception:

            shutil.rmtree(
                document_folder,
                ignore_errors=True
            )

            raise


# ============================================================
# 11. GET DOCUMENT INFORMATION
# ============================================================

def get_datasheet(document_id):

    initialize_database()

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT *
            FROM documents
            WHERE document_id = ?
            """,
            (document_id,)
        ).fetchone()

    return dict(row) if row else None


# ============================================================
# 12. PROCESS ONE DATASHEET
# ============================================================

def process_datasheet(document_id):

    initialize_database()

    document_info = get_datasheet(document_id)

    if document_info is None:
        raise ValueError("Document does not exist.")

    if document_info["status"] == "processing":
        raise RuntimeError(
            "This document is already being processed."
        )

    document_folder = _get_document_folder(document_id)
    pdf_path = _get_stored_pdf_path(document_info)

    if not pdf_path.is_file():
        raise FileNotFoundError(
            f"Stored PDF missing: {pdf_path}"
        )

    previous_status = document_info["status"]
    previous_page_count = document_info["page_count"]
    previous_chunk_count = document_info["chunk_count"]

    # --------------------------------------------------------
    # Mark as processing
    # --------------------------------------------------------

    with get_connection() as connection:

        connection.execute(
            """
            UPDATE documents
            SET status = ?
            WHERE document_id = ?
            """,
            ("processing", document_id)
        )

    staged_files = []
    backups = None

    try:

        all_pages = []
        total_tables = 0
        pages_with_tables = 0
        extraction_errors = []

        # ----------------------------------------------------
        # Extract original page text and tables
        # ----------------------------------------------------

        with pymupdf.open(str(pdf_path)) as pdf:

            if len(pdf) == 0:
                raise ValueError("PDF contains no pages.")

            for page_number, page in enumerate(
                pdf,
                start=1
            ):

                page_text = page.get_text("text") or ""

                page_tables, table_errors = extract_page_tables(
                    page,
                    page_number
                )

                if page_tables:
                    pages_with_tables += 1

                total_tables += len(page_tables)

                for error in table_errors:

                    extraction_errors.append({

                        "page_number": page_number,

                        "error": error

                    })

                all_pages.append({

                    "page_number": page_number,

                    "text": page_text,

                    "tables": page_tables

                })

        # ----------------------------------------------------
        # Build chunks
        # ----------------------------------------------------

        document_chunks = build_document_chunks(
            document_id,
            document_info["file_name"],
            all_pages
        )

        if not document_chunks:
            raise ValueError(
                "No readable text or table content found in PDF."
            )

        # ----------------------------------------------------
        # Build structured JSON
        # ----------------------------------------------------

        structured_data = {

            "document": {

                "document_id": document_id,

                "file_name": document_info["file_name"],

                "total_pages": len(all_pages),

                "total_tables": total_tables,

                "pages_with_tables": pages_with_tables

            },

            "pages": all_pages,

            "table_extraction_errors": extraction_errors

        }

        structured_file = (
            document_folder / "structured_data.json"
        )

        chunks_file = (
            document_folder / "chunks.json"
        )

        staged_structured = _write_json_temporary(
            structured_data,
            structured_file
        )

        staged_chunks = _write_json_temporary(
            document_chunks,
            chunks_file
        )

        staged_files = [
            (staged_structured, structured_file),
            (staged_chunks, chunks_file)
        ]

        # ----------------------------------------------------
        # Replace JSON and update database transactionally
        # ----------------------------------------------------

        backups = _replace_json_files(staged_files)

        try:

            with get_connection() as connection:

                connection.execute(
                    """
                    DELETE FROM chunks
                    WHERE document_id = ?
                    """,
                    (document_id,)
                )

                connection.executemany(
                    """
                    INSERT INTO chunks (
                        chunk_id,
                        document_id,
                        page_number,
                        section,
                        chunk_text
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            chunk["chunk_id"],
                            document_id,
                            chunk["page_number"],
                            chunk["section"],
                            chunk["text"]
                        )
                        for chunk in document_chunks
                    ]
                )

                connection.execute(
                    """
                    UPDATE documents
                    SET page_count = ?,
                        chunk_count = ?,
                        status = ?
                    WHERE document_id = ?
                    """,
                    (
                        len(all_pages),
                        len(document_chunks),
                        "indexed",
                        document_id
                    )
                )

        except Exception:

            _restore_json_files(backups)
            backups = None
            raise

        _cleanup_json_files(staged_files, backups)
        backups = None

        return {

            "status": "success",

            "document_id": document_id,

            "file_name": document_info["file_name"],

            "total_pages": len(all_pages),

            "total_tables": total_tables,

            "pages_with_tables": pages_with_tables,

            "total_chunks": len(document_chunks),

            "table_extraction_errors": len(extraction_errors),

            "structured_file": str(structured_file),

            "chunks_file": str(chunks_file)

        }

    except Exception:

        if backups:
            _restore_json_files(backups)

        _cleanup_json_files(staged_files, backups)

        # Preserve the previous indexed state when reprocessing fails.
        with get_connection() as connection:

            connection.execute(
                """
                UPDATE documents
                SET status = ?,
                    page_count = ?,
                    chunk_count = ?
                WHERE document_id = ?
                """,
                (
                    previous_status,
                    previous_page_count,
                    previous_chunk_count,
                    document_id
                )
            )

        raise


# ============================================================
# 13. LIST ALL DATASHEETS
# ============================================================

def list_datasheets():

    initialize_database()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                document_id,
                file_name,
                page_count,
                chunk_count,
                status,
                created_at
            FROM documents
            ORDER BY created_at DESC
            """
        ).fetchall()

    return [dict(row) for row in rows]


# ============================================================
# 14. GET CHUNKS FOR ONE DOCUMENT
# ============================================================

def get_document_chunks(document_id):

    initialize_database()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                c.chunk_id,
                c.document_id,
                d.file_name AS document_name,
                c.page_number,
                c.section,
                c.chunk_text AS text
            FROM chunks c
            JOIN documents d
                ON c.document_id = d.document_id
            WHERE c.document_id = ?
            ORDER BY c.page_number, c.chunk_id
            """,
            (document_id,)
        ).fetchall()

    return [dict(row) for row in rows]


# ============================================================
# 15. GET CHUNKS FROM ALL INDEXED DATASHEETS
# ============================================================

def get_all_chunks():

    initialize_database()

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                c.chunk_id,
                c.document_id,
                d.file_name AS document_name,
                c.page_number,
                c.section,
                c.chunk_text AS text
            FROM chunks c
            JOIN documents d
                ON c.document_id = d.document_id
            WHERE d.status = 'indexed'
            ORDER BY d.created_at, c.page_number, c.chunk_id
            """
        ).fetchall()

    return [dict(row) for row in rows]


# ============================================================
# 16. GET ORIGINAL PAGE AND TABLE EVIDENCE
# ============================================================

def get_document_page(document_id, page_number):

    document = get_datasheet(document_id)

    if document is None:
        return None

    if not isinstance(page_number, int) or page_number < 1:
        return None

    structured_file = (
        _get_document_folder(document_id) / "structured_data.json"
    )

    if not structured_file.is_file():
        return None

    try:

        with open(
            structured_file,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)

    except (OSError, json.JSONDecodeError):
        return None

    for page in data.get("pages", []):

        if page.get("page_number") == page_number:
            return page

    return None


# ============================================================
# 17. EXACT IDENTIFIER SEARCH
# ============================================================

def search_exact_identifier(identifier, top_k=10):

    if not isinstance(identifier, str):
        raise TypeError("Identifier must be a string.")

    identifier = identifier.strip()

    if not identifier:
        raise ValueError("Identifier cannot be empty.")

    if not isinstance(top_k, int) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    initialize_database()

    escaped = (
        identifier
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )

    with get_connection() as connection:

        rows = connection.execute(
            """
            SELECT
                c.chunk_id,
                c.document_id,
                d.file_name AS document_name,
                c.page_number,
                c.section,
                c.chunk_text AS text
            FROM chunks c
            JOIN documents d
                ON c.document_id = d.document_id
            WHERE d.status = 'indexed'
              AND c.chunk_text LIKE ? ESCAPE '\\'
            ORDER BY d.file_name, c.page_number
            LIMIT ?
            """,
            (f"%{escaped}%", top_k)
        ).fetchall()

    return [dict(row) for row in rows]


# ============================================================
# 18. DELETE ONE DATASHEET
# ============================================================

def delete_datasheet(document_id):

    initialize_database()

    document = get_datasheet(document_id)

    if document is None:
        return False

    document_folder = _get_document_folder(document_id)

    # Remove the database record first.
    # SQLite cascade deletes the associated chunks.
    with get_connection() as connection:

        connection.execute(
            """
            DELETE FROM documents
            WHERE document_id = ?
            """,
            (document_id,)
        )

    # Remove only the selected document's folder.
    if document_folder.exists():

        try:
            shutil.rmtree(document_folder)

        except OSError as error:

            raise OSError(
                "Database record was deleted, but the document "
                f"folder could not be removed: {error}"
            ) from error

    return True


# ============================================================
# 19. INITIALIZE DATABASE
# ============================================================

initialize_database()
