from app.ingestion.chunker import chunk_text, count_tokens
from app.ingestion.chunker import (
    chunk_text,
    chunk_pages,
    count_tokens
)


# Test 1: Basic chunking
text = " ".join(["VerityRAG"] * 1200)

chunks = chunk_text(text)

print("Test 1: Basic chunking")
print("Total chunks:", len(chunks))

for index, chunk in enumerate(chunks):
    print(
        f"Chunk {index}: "
        f"{count_tokens(chunk)} tokens"
    )


# Test 2: Page preservation
pages = [
    {
        "page_number": 1,
        "text": " ".join(["PageOne"] * 600)
    },
    {
        "page_number": 2,
        "text": " ".join(["PageTwo"] * 600)
    }
]

results = chunk_pages(pages)

print("\nTest 2: Page preservation")

for chunk in results:
    print(
        "Index:", chunk["chunk_index"],
        "| Page:", chunk["page_number"],
        "| Tokens:", chunk["token_count"]
    )


# Test 3: Empty page handling
empty_results = chunk_pages([
    {"page_number": 1, "text": "   "},
    {"page_number": 2, "text": "Some actual content"}
])

print("\nTest 3: Empty page handling")
print("Chunks generated:", len(empty_results))

print("\nAll chunker tests completed.")

print("\nTest 4: Paragraph boundary preservation")

text = """
Password management protects user credentials.

Account recovery verifies ownership when users lose access.

PostgreSQL manages relational data using tables and transactions.
"""

chunks = chunk_text(text, chunk_size=30, overlap=5)

for index, chunk in enumerate(chunks):
    print(f"\nChunk {index}:")
    print(chunk)
    print("Tokens:", count_tokens(chunk))

assert len(chunks) == 1
assert "Password management" in chunks[0]
assert "PostgreSQL" in chunks[0]

print("\nParagraph boundary test completed.")