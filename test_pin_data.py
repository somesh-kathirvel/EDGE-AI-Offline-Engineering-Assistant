import re
from datasheet_manager import get_document_chunks

document_id = "2ecdc4800d2247ae9cca66e8f0c695e8"
chunks = get_document_chunks(document_id)

page_text = " ".join(
    c["text"] for c in chunks
    if c["page_number"] == 14
)

page_text = re.sub(r"\s+", " ", page_text)

expected = {
    "GPIO32": "GPIO32, ADC1_CH4, RTC_GPIO9, TOUCH9",
    "GPIO33": "GPIO33, ADC1_CH5, RTC_GPIO8, TOUCH8",
    "GPIO25": "GPIO25, ADC2_CH8, RTC_GPIO6, DAC_1",
    "GPIO26": "GPIO26, ADC2_CH9, RTC_GPIO7, DAC_2",
    "GPIO27": "GPIO27, ADC2_CH7, RTC_GPIO17, TOUCH7",
}

print("\n========== PIN MAPPING VALIDATION ==========")

for pin, mapping in expected.items():
    found = mapping in page_text
    print(f"{pin}: {'PASS' if found else 'FAIL'}")
    if not found:
        print("Expected:", mapping)

print("\n========== END OF TEST ==========")
