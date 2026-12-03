
from app.ingestion.chunker import chunk_text, count_tokens

paragraphs = [
    f"Paragraph {i}. " + " ".join(
        f"word{j}" for j in range(30)
    )
    for i in range(1, 8)
]

text = "\n\n".join(paragraphs)

chunks = chunk_text(
    text,
    chunk_size=100,
    overlap=20
)

print("Total chunks:", len(chunks))

for i, chunk in enumerate(chunks):
    print(f"\nChunk {i} | Tokens: {count_tokens(chunk)}")
    print(chunk[:150])

    assert count_tokens(chunk) <= 100

print("\nOVERLAP CHECK")

for i in range(len(chunks) - 1):
    previous_words = chunks[i].split()
    next_words = chunks[i + 1].split()

    max_overlap = min(len(previous_words), len(next_words))

    shared_count = 0

    for size in range(1, max_overlap + 1):
        if previous_words[-size:] == next_words[:size]:
            shared_count = size

    print(f"\nChunks {i} -> {i + 1}")
    print("Consecutive shared words:", shared_count)
    print("Overlap text:", " ".join(next_words[:shared_count]))