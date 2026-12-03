
from app.generation.citation_normalizer import normalize_citations


test_cases = [
    ("Authentication requires multiple factors【S1】.",
     "Authentication requires multiple factors[S1]."),

    ("Database transactions［S2］.",
     "Database transactions[S2]."),

    ("Cloud computing [s3].",
     "Cloud computing [S3]."),

    ("Machine learning [ S4 ].",
     "Machine learning [S4]."),

    ("Account recovery【 S5 】.",
     "Account recovery[S5]."),

    ("Existing citation [S6].",
     "Existing citation [S6]."),

    ("Multiple sources【S1】 and ［S2］.",
     "Multiple sources[S1] and [S2]."),

    ("Ordinary text without citations.",
     "Ordinary text without citations."),

    ("Ordinary brackets 【Example】 and [Note].",
     "Ordinary brackets 【Example】 and [Note]."),

    ("", "")
]


print("=" * 70)
print("CITATION NORMALIZATION TEST")
print("=" * 70)


for index, (original, expected) in enumerate(
    test_cases, start=1
):
    result = normalize_citations(original)

    print(f"\nTest {index}")
    print("Original:  ", original)
    print("Normalized:", result)

    assert result == expected, (
        f"Test {index} failed. Expected: {expected}"
    )

    print("Status: PASSED")


print("\n" + "=" * 70)
print(f"All {len(test_cases)} citation normalization tests passed.")
print("=" * 70)
