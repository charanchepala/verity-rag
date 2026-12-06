
from copy import deepcopy

from app.database import SessionLocal
from app.models import DocumentChunk

from app.retrieval.benchmark import (
    UPGRADED_BENCHMARK_DOCUMENT_ID,
)

from app.retrieval.search import search_similar_chunks
from app.retrieval.sparse_search import search_keyword_chunks

from app.retrieval.hybrid_search import (
    hybrid_search,
    reciprocal_rank_fusion,
)


DOCUMENT_ID = UPGRADED_BENCHMARK_DOCUMENT_ID

TOP_K = 3

EXPECTED_CHUNK_COUNT = 13

EXPECTED_PAGE_COUNT = 6


EXPECTED_CROSS_PAGE_CHUNKS = {
    7: {
        "page_number": 4,
        "page_end": 5,
        "content": (
            "Authorization determines what an "
            "authenticated identity is allowed to do."
        ),
    },
    10: {
        "page_number": 5,
        "page_end": 6,
        "content": (
            "The training set is used to fit model parameters."
        ),
    },
}


SCENARIOS = [
    {
        "name": "Single-page password recovery",
        "question": "password recovery",
        "required_hybrid_indices": {1, 2},
        "required_cross_page_index": None,
        "allow_empty_keyword": False,
    },
    {
        "name": "Cross-page authorization",
        "question": "What does authorization determine?",
        "required_hybrid_indices": {7},
        "required_cross_page_index": 7,
        "allow_empty_keyword": True,
    },
    {
        "name": "Cross-page training set",
        "question": "What is the training set used for?",
        "required_hybrid_indices": {10},
        "required_cross_page_index": 10,
        "allow_empty_keyword": True,
    },
]


def normalize_text(text: str) -> str:
    return " ".join(text.split())


def validate_stored_chunks(rows):

    print("\nSTORED BENCHMARK VALIDATION")
    print("-" * 75)

    assert len(rows) == EXPECTED_CHUNK_COUNT, (
        f"Expected {EXPECTED_CHUNK_COUNT} chunks, "
        f"received {len(rows)}."
    )

    stored_chunks = {
        str(chunk.id): chunk
        for chunk in rows
    }

    assert len(stored_chunks) == len(rows)

    stored_by_index = {
        chunk.chunk_index: chunk
        for chunk in rows
    }

    assert len(stored_by_index) == len(rows)

    assert set(stored_by_index) == set(
        range(EXPECTED_CHUNK_COUNT)
    )

    actual_cross_page_indices = set()

    for chunk in rows:

        assert str(chunk.document_id) == DOCUMENT_ID

        assert type(chunk.chunk_index) is int
        assert type(chunk.page_number) is int
        assert type(chunk.page_end) is int

        assert (
            1
            <= chunk.page_number
            <= chunk.page_end
            <= EXPECTED_PAGE_COUNT
        )

        assert isinstance(chunk.content, str)
        assert chunk.content.strip()

        if chunk.page_end > chunk.page_number:

            actual_cross_page_indices.add(
                chunk.chunk_index
            )

    assert actual_cross_page_indices == set(
        EXPECTED_CROSS_PAGE_CHUNKS
    )

    for index, expected in EXPECTED_CROSS_PAGE_CHUNKS.items():

        stored = stored_by_index[index]

        assert (
            stored.page_number
            == expected["page_number"]
        )

        assert stored.page_end == expected["page_end"]

        assert normalize_text(stored.content) == (
            normalize_text(expected["content"])
        )

        print(
            f"Chunk {index} | "
            f"Pages {stored.page_number}-{stored.page_end} | "
            "Reconstructed sentence: PASSED"
        )

    print("Stored chunk count: PASSED")
    print("Unique chunk identifiers: PASSED")
    print("Complete chunk index inventory: PASSED")
    print("Stored document scope: PASSED")
    print("Stored page ranges: PASSED")
    print("Cross-page chunk inventory: PASSED")

    return stored_chunks


def validate_results(
    method: str,
    results: list[dict],
    stored_chunks: dict,
    allow_empty: bool = False,
):

    print("\n" + method.upper())
    print("-" * 75)

    assert isinstance(results, list)

    assert len(results) <= TOP_K

    if not results:

        assert allow_empty, (
            f"{method} returned no results."
        )

        print(
            "Empty result set permitted "
            "for this keyword query."
        )

        return

    seen_ids = set()
    seen_indices = set()

    for result in results:

        assert isinstance(result, dict)

        required_fields = {
            "document_id",
            "chunk_id",
            "chunk_index",
            "page_number",
            "page_end",
            "content",
        }

        assert required_fields.issubset(result)

        chunk_id = result["chunk_id"]
        chunk_index = result["chunk_index"]

        assert isinstance(chunk_id, str)
        assert chunk_id

        assert type(chunk_index) is int

        assert chunk_id not in seen_ids
        assert chunk_index not in seen_indices

        seen_ids.add(chunk_id)
        seen_indices.add(chunk_index)

        assert result["document_id"] == DOCUMENT_ID

        assert type(result["page_number"]) is int
        assert type(result["page_end"]) is int

        assert (
            1
            <= result["page_number"]
            <= result["page_end"]
            <= EXPECTED_PAGE_COUNT
        )

        assert isinstance(result["content"], str)
        assert result["content"].strip()

        assert chunk_id in stored_chunks

        stored = stored_chunks[chunk_id]

        assert (
            result["document_id"]
            == str(stored.document_id)
        )

        assert result["chunk_id"] == str(stored.id)

        assert (
            result["page_number"]
            == stored.page_number
        )

        assert result["page_end"] == stored.page_end

        assert result["chunk_index"] == stored.chunk_index

        assert result["content"] == stored.content

        print(
            f"Chunk {chunk_index} | "
            f"Pages {result['page_number']}"
            f"-{result['page_end']} | "
            "Metadata: PASSED"
        )

    print(f"{method}: PASSED")


def validate_required_hybrid_evidence(
    hybrid_results,
    scenario,
):

    print("\nREQUIRED HYBRID EVIDENCE")
    print("-" * 75)

    results_by_index = {
        result["chunk_index"]: result
        for result in hybrid_results
    }

    required_indices = scenario[
        "required_hybrid_indices"
    ]

    missing_indices = (
        required_indices - set(results_by_index)
    )

    assert not missing_indices, (
        f"Missing required hybrid chunks: "
        f"{sorted(missing_indices)}"
    )

    print(
        "Required chunk indices:",
        sorted(required_indices),
        "| PASSED",
    )

    cross_page_index = scenario[
        "required_cross_page_index"
    ]

    if cross_page_index is None:

        for index in required_indices:

            result = results_by_index[index]

            assert (
                result["page_number"]
                == result["page_end"]
            )

        print("Required single-page evidence: PASSED")

        return False

    result = results_by_index[cross_page_index]

    expected = EXPECTED_CROSS_PAGE_CHUNKS[
        cross_page_index
    ]

    assert (
        result["page_number"]
        == expected["page_number"]
    )

    assert result["page_end"] == expected["page_end"]

    assert result["page_end"] > result["page_number"]

    assert normalize_text(result["content"]) == (
        normalize_text(expected["content"])
    )

    print(
        f"Actual cross-page chunk {cross_page_index} | "
        f"Pages {result['page_number']}"
        f"-{result['page_end']} | PASSED"
    )

    print("Exact reconstructed sentence: PASSED")

    return True


def validate_cross_page_fusion():

    source = {
        "document_id": "synthetic-document",
        "chunk_id": "synthetic-cross-page-chunk",
        "chunk_index": 7,
        "page_number": 4,
        "page_end": 5,
        "content": (
            "Authorization determines what an "
            "authenticated identity is allowed to do."
        ),
    }

    semantic = [
        {
            **source,
            "similarity": 0.85,
        }
    ]

    keyword = [
        {
            **source,
            "keyword_score": 0.12,
        }
    ]

    original_semantic = deepcopy(semantic)
    original_keyword = deepcopy(keyword)

    cases = [
        ("Semantic only", semantic, []),
        ("Keyword only", [], keyword),
        ("Combined rankings", semantic, keyword),
    ]

    passed_cases = 0

    print("\nSYNTHETIC CROSS-PAGE FUSION")
    print("-" * 75)

    for name, semantic_input, keyword_input in cases:

        fused = reciprocal_rank_fusion(
            semantic_results=semantic_input,
            keyword_results=keyword_input,
            top_k=TOP_K,
        )

        assert len(fused) == 1

        result = fused[0]

        for field, value in source.items():

            assert result[field] == value

        assert result["rrf_score"] > 0

        passed_cases += 1

        print(
            f"{name} | "
            f"Pages {result['page_number']}"
            f"-{result['page_end']} | PASSED"
        )

    assert semantic == original_semantic
    assert keyword == original_keyword

    print("Fusion input immutability: PASSED")

    return passed_cases


def main():

    print("=" * 75)
    print("UPGRADED RETRIEVAL PAGE PROVENANCE INTEGRATION")
    print("=" * 75)

    print("Document:", DOCUMENT_ID)
    print("Requested top_k:", TOP_K)

    db = SessionLocal()

    retrieval_operations = 0
    nonempty_operations = 0
    permitted_empty_operations = 0
    passed_scenarios = 0
    cross_page_hits = 0

    try:

        rows = (
            db.query(DocumentChunk)
            .filter(
                DocumentChunk.document_id
                == DOCUMENT_ID
            )
            .all()
        )

        stored_chunks = validate_stored_chunks(rows)

        retrieval_methods = [
            ("Semantic retrieval", search_similar_chunks),
            ("Keyword retrieval", search_keyword_chunks),
            ("Hybrid retrieval", hybrid_search),
        ]

        for scenario in SCENARIOS:

            print("\n" + "=" * 75)
            print("SCENARIO:", scenario["name"])
            print("QUESTION:", scenario["question"])
            print("=" * 75)

            scenario_results = {}

            for method_name, search_function in retrieval_methods:

                results = search_function(
                    db=db,
                    question=scenario["question"],
                    document_id=DOCUMENT_ID,
                    top_k=TOP_K,
                )

                allow_empty = (
                    method_name == "Keyword retrieval"
                    and scenario["allow_empty_keyword"]
                )

                validate_results(
                    method=method_name,
                    results=results,
                    stored_chunks=stored_chunks,
                    allow_empty=allow_empty,
                )

                scenario_results[method_name] = results

                retrieval_operations += 1

                if results:

                    nonempty_operations += 1

                else:

                    permitted_empty_operations += 1

            cross_page_hit = (
                validate_required_hybrid_evidence(
                    hybrid_results=scenario_results[
                        "Hybrid retrieval"
                    ],
                    scenario=scenario,
                )
            )

            if cross_page_hit:

                cross_page_hits += 1

            passed_scenarios += 1

        fusion_cases = validate_cross_page_fusion()

        assert retrieval_operations == 9
        assert passed_scenarios == 3
        assert cross_page_hits == 2
        assert fusion_cases == 3

        assert (
            nonempty_operations
            + permitted_empty_operations
            == retrieval_operations
        )

        print("\n" + "=" * 75)
        print("VALIDATION SUMMARY")
        print("=" * 75)

        print(
            f"Stored benchmark chunks: "
            f"{len(rows)}/{EXPECTED_CHUNK_COUNT}"
        )

        print(
            f"Database-backed retrieval operations: "
            f"{retrieval_operations}/9"
        )

        print(
            "Nonempty retrieval operations:",
            nonempty_operations,
        )

        print(
            "Permitted empty keyword operations:",
            permitted_empty_operations,
        )

        print(
            f"Retrieval scenarios: "
            f"{passed_scenarios}/3"
        )

        print(
            f"Actual cross-page hybrid retrieval: "
            f"{cross_page_hits}/2"
        )

        print(
            f"Synthetic cross-page fusion cases: "
            f"{fusion_cases}/3"
        )

        print("Required metadata fields: PASSED")
        print("Database metadata consistency: PASSED")
        print("Page-range validation: PASSED")
        print("Document filtering: PASSED")
        print("Content preservation: PASSED")
        print("Required hybrid evidence: PASSED")
        print("Reconstructed sentence preservation: PASSED")
        print("Fusion input immutability: PASSED")
        print("LLM API requests: 0")
        print("Database modifications: 0")
        print("Overall result: PASSED")

    finally:

        db.close()


if __name__ == "__main__":

    main()
