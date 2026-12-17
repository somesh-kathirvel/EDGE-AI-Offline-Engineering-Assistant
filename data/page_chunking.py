

from pathlib import Path
import re
import json

# Input file
input_file = Path("data/extracted_text/esp32_datasheet.pdf..txt")

# Output folder
output_folder = Path("data/page_chunks")
output_folder.mkdir(parents=True, exist_ok=True)

if not input_file.exists():
    print("Error: Extracted text file not found!")

else:
    text = input_file.read_text(encoding="utf-8")

    # Separate text using PDF page markers
    pages = re.split(
        r"========== PAGE NUMBER: (\d+) ==========",
        text
    )

    chunk_size = 1000
    overlap = 150

    all_chunks = []
    chunk_number = 1

    # Process each page separately
    for i in range(1, len(pages), 2):

        page_number = int(pages[i])
        page_text = pages[i + 1].strip()

        start = 0

        while start < len(page_text):

            end = start + chunk_size
            chunk_text = page_text[start:end]

            all_chunks.append({
                "chunk_id": chunk_number,
                "page_number": page_number,
                "text": chunk_text
            })

            chunk_number += 1
            start += chunk_size - overlap

    # Save TXT file
    txt_file = output_folder / "page_chunks.txt"

    with open(txt_file, "w", encoding="utf-8") as file:

        for chunk in all_chunks:

            file.write(
                f"\n========== CHUNK {chunk['chunk_id']} ==========\n"
            )

            file.write(
                f"PAGE NUMBER: {chunk['page_number']}\n"
            )

            file.write(chunk["text"])
            file.write("\n")

    # Save JSON file
    json_file = output_folder / "page_chunks.json"

    with open(json_file, "w", encoding="utf-8") as file:
        json.dump(
            all_chunks,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("Page-aware chunking completed successfully!")
    print("Total chunks:", len(all_chunks))
    print("TXT saved at:", txt_file)
    print("JSON saved at:", json_file)
