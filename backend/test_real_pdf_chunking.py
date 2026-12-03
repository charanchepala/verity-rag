from app.ingestion.pdf_extractor import extract_pdf_pages
from app.ingestion.chunker import chunk_pages, count_tokens

PDF_PATH = "uploads/d7aa745f-1d7c-47c3-87a0-0c6c47e240bb.pdf"

# Step 1: Extract PDF pages
pages = extract_pdf_pages(PDF_PATH)

# Step 2: Generate chunks
chunks = chunk_pages(
    pages,
    chunk_size=500,
    overlap=100
)

# Step 3: Display results
print(f"Total PDF pages: {len(pages)}")
print(f"Total chunks: {len(chunks)}")

print("\nCHUNK DETAILS")
print("=" * 70)

for chunk in chunks:
    actual_tokens = count_tokens(chunk["content"])

    print(
        f"\nChunk: {chunk['chunk_index']}"
        f"\nPage: {chunk['page_number']}"
        f"\nStored tokens: {chunk['token_count']}"
        f"\nActual tokens: {actual_tokens}"
        f"\nContent preview: {chunk['content'][:180]}"
    )

    assert actual_tokens <= 500
    assert actual_tokens == chunk["token_count"]

print("\nAll chunk validation checks passed.")