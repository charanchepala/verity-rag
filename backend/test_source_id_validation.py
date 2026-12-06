
from app.generation.citation_validator import validate_source_ids


SOURCES = [
    {"source_id": "S1"},
    {"source_id": "S2"},
    {"source_id": "S3"}
]


TEST_CASES = [
    {
        "name": "Single valid citation",
        "answer": "Authentication verifies identity. [S1]",
        "sources": SOURCES,
        "valid": ["S1"],
        "invalid": [],
        "unused": ["S2", "S3"],
        "count": 1
    },
    {
        "name": "Multiple valid citations",
        "answer": "Claim A [S1]. Claim B [S2].",
        "sources": SOURCES,
        "valid": ["S1", "S2"],
        "invalid": [],
        "unused": ["S3"],
        "count": 2
    },
    {
        "name": "All available sources cited",
        "answer": "Supported claim [S1][S2][S3].",
        "sources": SOURCES,
        "valid": ["S1", "S2", "S3"],
        "invalid": [],
        "unused": [],
        "count": 3
    },
    {
        "name": "Single invalid citation",
        "answer": "Unsupported claim [S99].",
        "sources": SOURCES,
        "valid": [],
        "invalid": ["S99"],
        "unused": ["S1", "S2", "S3"],
        "count": 1
    },
    {
        "name": "Mixed valid and invalid citations",
        "answer": "Claim A [S1]. Claim B [S99].",
        "sources": SOURCES,
        "valid": ["S1"],
        "invalid": ["S99"],
        "unused": ["S2", "S3"],
        "count": 2
    },
    {
        "name": "Repeated valid citations",
        "answer": "Claim A [S1]. Claim B [S1].",
        "sources": SOURCES,
        "valid": ["S1"],
        "invalid": [],
        "unused": ["S2", "S3"],
        "count": 2
    },
    {
        "name": "Repeated invalid citations",
        "answer": "Claim A [S99]. Claim B [S99].",
        "sources": SOURCES,
        "valid": [],
        "invalid": ["S99"],
        "unused": ["S1", "S2", "S3"],
        "count": 2
    },
    {
        "name": "Preserve citation order",
        "answer": "Claim A [S3]. Claim B [S1]. Claim C [S2].",
        "sources": SOURCES,
        "valid": ["S3", "S1", "S2"],
        "invalid": [],
        "unused": [],
        "count": 3
    },
    {
        "name": "No citations with available sources",
        "answer": "Authentication verifies identity.",
        "sources": SOURCES,
        "valid": [],
        "invalid": [],
        "unused": ["S1", "S2", "S3"],
        "count": 0
    },
    {
        "name": "Citations without available sources",
        "answer": "Unsupported claim [S1][S2].",
        "sources": [],
        "valid": [],
        "invalid": ["S1", "S2"],
        "unused": [],
        "count": 2
    },
    {
        "name": "No citations and no sources",
        "answer": "Insufficient information.",
        "sources": [],
        "valid": [],
        "invalid": [],
        "unused": [],
        "count": 0
    },
    {
        "name": "Zero and leading-zero identifiers",
        "answer": "Invalid references [S0] [S01].",
        "sources": SOURCES,
        "valid": [],
        "invalid": ["S0", "S01"],
        "unused": ["S1", "S2", "S3"],
        "count": 2
    },
    {
        "name": "Multi-digit source identifiers",
        "answer": "Claim A [S10]. Claim B [S20].",
        "sources": [
            {"source_id": "S10"},
            {"source_id": "S20"}
        ],
        "valid": ["S10", "S20"],
        "invalid": [],
        "unused": [],
        "count": 2
    },
    {
        "name": "Non-consecutive source identifiers",
        "answer": "Claim A [S1]. Claim B [S3].",
        "sources": [
            {"source_id": "S1"},
            {"source_id": "S3"}
        ],
        "valid": ["S1", "S3"],
        "invalid": [],
        "unused": [],
        "count": 2
    },
    {
        "name": "Duplicate available source identifiers",
        "answer": "Supported claim [S1].",
        "sources": [
            {"source_id": "S1"},
            {"source_id": "S1"},
            {"source_id": "S2"}
        ],
        "valid": ["S1"],
        "invalid": [],
        "unused": ["S2"],
        "count": 1
    }
]


print("=" * 75)
print("SOURCE IDENTIFIER VALIDATION TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    print(f"\nTest {index}: {case['name']}")

    result = validate_source_ids(
        answer=case["answer"],
        sources=case["sources"]
    )

    print("Cited IDs:    ", result["cited_ids"])
    print("Unique IDs:   ", result["unique_cited_ids"])
    print("Available IDs:", result["available_ids"])
    print("Valid IDs:    ", result["valid_ids"])
    print("Invalid IDs:  ", result["invalid_ids"])
    print("Unused IDs:   ", result["unused_ids"])
    print("Total count:  ", result["citation_count"])
    print("All valid:    ", result["all_citations_valid"])

    assert result["valid_ids"] == case["valid"]

    assert result["invalid_ids"] == case["invalid"]

    assert result["unused_ids"] == case["unused"]

    assert result["citation_count"] == case["count"]

    assert result["valid_citation_count"] == len(
        case["valid"]
    )

    assert result["invalid_citation_count"] == len(
        case["invalid"]
    )

    assert result["unique_citation_count"] == (
        len(case["valid"]) + len(case["invalid"])
    )

    assert result["all_citations_valid"] == (
        len(case["invalid"]) == 0
    )

    assert result["unique_cited_ids"] == list(
        dict.fromkeys(result["cited_ids"])
    )

    assert result["available_ids"] == sorted({
        source["source_id"]
        for source in case["sources"]
    })

    passed += 1

    print("Result: PASSED")


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{len(TEST_CASES)}")
print("All source identifier validation tests passed.")
print("=" * 75)
