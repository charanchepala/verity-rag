from app.generation.context_builder import build_context


retrieved_chunks = [
    {
        "document_id": "test-document-001",
        "chunk_id": "test-chunk-001",
        "chunk_index": 6,
        "page_number": 4,
        "content": (
            "Multifactor authentication combines "
            "independent authentication factors."
        ),
    },
    {
        "document_id": "test-document-001",
        "chunk_id": "test-chunk-002",
        "chunk_index": 2,
        "page_number": 2,
        "content": (
            "Users should enable multifactor "
            "authentication where available."
        ),
    },
]


result = build_context(retrieved_chunks)

print("=" * 70)
print("GENERATED CONTEXT")
print("=" * 70)

print(result["context"])

print("\n" + "=" * 70)
print("SOURCE METADATA")
print("=" * 70)

for source in result["sources"]:
    print(source)

print("\nSource count:", result["source_count"])

assert result["source_count"] == 2
assert result["sources"][0]["source_id"] == "S1"
assert result["sources"][1]["source_id"] == "S2"
assert "[Source: S1]" in result["context"]
assert "[Source: S2]" in result["context"]

print("\nAll context builder assertions passed.")