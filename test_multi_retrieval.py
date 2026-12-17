
import multi_document_retrieval as retrieval


questions = [
    "GPIO25 pin functions",
    "ESP32 operating voltage",
    "SAR ADC resolution"
]


for question in questions:

    print("\n" + "=" * 70)
    print("QUESTION:", question)
    print("=" * 70)

    results = retrieval.search_datasheets(
        question,
        top_k=5
    )

    if not results:
        print("NO RESULTS FOUND")
        continue

    for number, result in enumerate(results, start=1):

        print(f"\nRESULT {number}")
        print("Document:", result["document_name"])
        print("Page:", result["page_number"])
        print("Section:", result["section"])
        print("RRF Score:", round(result["rrf_score"], 5))

        print("Evidence:")
        print(result["text"][:350])
