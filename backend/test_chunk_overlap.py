from app.ingestion.chunker import (
    chunk_text,
    count_tokens,
    encoding
)

paragraph = " ".join(
    f"term{i}" for i in range(100)
)

chunks = chunk_text(
    paragraph,
    chunk_size=30,
    overlap=5
)

print("Oversized paragraph overlap test")
print("=" * 45)
print("Total chunks:", len(chunks))

for index, chunk in enumerate(chunks):
    print(f"\nChunk {index}")
    print("Tokens:", count_tokens(chunk))
    print("Content:", chunk)

# Verify that the chunks respect the token limit.
assert len(chunks) > 1
assert all(count_tokens(chunk) <= 30 for chunk in chunks)

# Verify that adjacent chunks share words at their boundaries.
for i in range(len(chunks) - 1):
    current_words = chunks[i].split()
    next_words = chunks[i + 1].split()

    shared_words = 0

    for size in range(1, min(len(current_words), len(next_words)) + 1):
        if current_words[-size:] == next_words[:size]:
            shared_words = size

    print(
        f"\nOverlap between Chunk {i} and Chunk {i + 1}:",
        current_words[-shared_words:] if shared_words else "None"
    )

    assert shared_words >= 1, (
        f"Insufficient overlap between chunks {i} and {i + 1}"
    )

print("\nOverlap verification passed.")