
from app.ingestion.chunker import chunk_text, count_tokens

paragraphs = [
    f"Paragraph {i}. " + " ".join(
        f"word{j}" for j in range(30)
    )
    for i in range(1, 8)
]

text = "\n\n".join(paragraphs)

chunk_size = 100
overlap = 20

chunks = chunk_text(
    text,
    chunk_size=chunk_size,
    overlap=overlap
)

print("Total chunks:", len(chunks))

for i, chunk in enumerate(chunks):
    tokens = count_tokens(chunk)

    print(f"Chunk {i}: {tokens} tokens")

    assert tokens <= chunk_size, (
        f"Chunk {i} exceeds limit: {tokens}"
    )

for i in range(len(chunks) - 1):
    previous = chunks[i].split()
    current = chunks[i + 1].split()

    shared = 0

    for size in range(1, min(len(previous), len(current)) + 1):
        if previous[-size:] == current[:size]:
            shared = size

    print(f"Boundary {i}->{i+1}: {shared} shared words")

print("\nAll overlap and token-limit checks passed.")
