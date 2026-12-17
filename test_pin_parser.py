
import json
import re

# Load datasheet chunks
with open(
    "data/embeddings/chunk_metadata.json",
    "r",
    encoding="utf-8"
) as file:
    chunks = json.load(file)

# Target pin
target_pin = "GPIO25"

# Find the Pin Overview chunk
chunk = next(
    item for item in chunks
    if item["chunk_id"] == 23
)

lines = chunk["text"].splitlines()

# Locate the target pin
start = None

for index, line in enumerate(lines):

    if line.strip().upper() == target_pin:
        start = index
        break

if start is None:
    print("Pin not found!")
    raise SystemExit

# Find where the next GPIO pin begins
end = len(lines)

for index in range(start + 1, len(lines)):

    if re.fullmatch(
        r"GPIO\d+",
        lines[index].strip(),
        re.IGNORECASE
    ):
        end = index
        break

# Extract functions
functions = []

for line in lines[start + 1:end]:

    value = line.strip().rstrip(",")

    if value and value not in ["14", "I/O"]:
        functions.append(value)

# Display results
print("\n========== PIN FUNCTION EXTRACTION ==========")

print("Target Pin:", target_pin)

for function in functions:
    print("-", function)

print("\nTotal functions found:", len(functions))
