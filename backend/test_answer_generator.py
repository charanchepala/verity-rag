
from app.generation.answer_generator import generate_answer


print("=" * 70)
print("DOCUMENT-GROUNDED ANSWER GENERATION TEST")
print("=" * 70)


retrieved_chunks = [
    {
        "document_id": "test-document-1",
        "chunk_id": "test-chunk-1",
        "chunk_index": 0,
        "page_number": 2,
        "content": (
            "Multifactor authentication (MFA) is a security "
            "mechanism that requires users to provide two or "
            "more independent authentication factors before "
            "accessing an account. These factors may include "
            "something the user knows, something the user "
            "possesses, or something the user is."
        )
    },
    {
        "document_id": "test-document-1",
        "chunk_id": "test-chunk-2",
        "chunk_index": 1,
        "page_number": 3,
        "content": (
            "Multifactor authentication reduces the risk of "
            "unauthorized access when a password is compromised. "
            "Common authentication methods include authenticator "
            "applications, hardware security keys, and biometric "
            "verification."
        )
    }
]


question = "What is multifactor authentication and why is it important?"

result = generate_answer(
    question=question,
    retrieved_chunks=retrieved_chunks
)


print("\nQUESTION:")
print(result["question"])

print("\nGENERATED ANSWER:")
print(result["answer"])

print("\nAVAILABLE SOURCES:")

for source in result["sources"]:
    print(
        f"{source['source_id']} | "
        f"Page: {source['page_number']} | "
        f"Chunk: {source['chunk_index']}"
    )

print("\nMETADATA:")
print("Status:", result["status"])
print("Provider:", result["provider"])
print("Model:", result["model"])
print("Source count:", result["source_count"])
print("Finish reason:", result["finish_reason"])

print("\nTOKEN USAGE:")

for key, value in result["usage"].items():
    print(f"{key}: {value}")


assert result["answer"]
assert result["status"] == "generated"
assert result["source_count"] == 2
assert result["provider"] == "groq"
assert "[S1]" in result["answer"]
assert "[S2]" in result["answer"]


print("\n" + "=" * 70)
print("Document-grounded generation test passed.")
print("=" * 70)
