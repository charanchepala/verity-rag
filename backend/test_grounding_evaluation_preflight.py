
from copy import deepcopy

from grounding_evaluation_cases import EVALUATION_CASES

from app.generation.grounding_verifier import (
    prepare_grounding_batches,
    MAX_PROMPT_CHARACTERS,
)

from app.generation.grounding_response_parser import (
    GROUNDING_STATUSES,
)


def main():

    print("=" * 75)
    print("INDEPENDENT GROUNDING EVALUATION PREFLIGHT")
    print("=" * 75)

    original = deepcopy(EVALUATION_CASES)

    assert len(EVALUATION_CASES) == 20

    case_ids = set()
    claims = []

    for item in EVALUATION_CASES:

        case_id = item["case_id"]
        claim = item["claim"]

        assert case_id not in case_ids
        case_ids.add(case_id)

        assert claim["claim_id"] == case_id
        assert claim["claim_text"].strip()
        assert claim["is_heading"] is False
        assert claim["evidence"]

        statuses = item["expected_statuses"]

        assert statuses
        assert set(statuses).issubset(GROUNDING_STATUSES)

        assert type(item["expected_release"]) is bool

        evidence_ids = [
            evidence["source_id"]
            for evidence in claim["evidence"]
        ]

        assert len(evidence_ids) == len(set(evidence_ids))

        for key in (
            "expected_supporting_ids",
            "expected_contradicting_ids",
        ):

            expected_ids = item[key]

            if expected_ids is not None:

                assert len(expected_ids) == len(
                    set(expected_ids)
                )

                assert set(expected_ids).issubset(
                    evidence_ids
                )

        if item["expected_release"]:

            assert statuses == ["supported"]

            assert set(
                item["expected_supporting_ids"]
            ) == set(evidence_ids)

        claims.append(claim)

        for evidence in claim["evidence"]:

            page_number = evidence.get("page_number")
            page_end = evidence.get("page_end")

            assert type(page_number) is int
            assert page_number >= 1

            if page_end is not None:

                assert type(page_end) is int
                assert page_end >= page_number

        print()
        print(f"Case: {case_id}")
        print(f"Description: {item['description']}")
        print(f"Evidence IDs: {evidence_ids}")
        print(f"Expected statuses: {statuses}")
        print(
            "Expected release:",
            item["expected_release"],
        )
        print("Result: PASSED")

    print()
    print("=" * 75)
    print("BATCH PREPARATION")
    print("=" * 75)

    batches = prepare_grounding_batches(
        claims=claims,
        batch_size=4,
    )

    assert len(batches) == 5

    actual_ids = []

    for batch in batches:

        assert len(batch["claims"]) == 4

        assert (
            batch["prompt_characters"]
            <= MAX_PROMPT_CHARACTERS
        )

        actual_ids.extend(
            batch["prompt"]["claim_ids"]
        )

        print()
        print(f"Batch: {batch['batch_number']}")
        print(
            f"Claim IDs: "
            f"{batch['prompt']['claim_ids']}"
        )
        print(
            f"Prompt characters: "
            f"{batch['prompt_characters']}"
        )
        print("Result: PASSED")

    assert actual_ids == [
        item["case_id"]
        for item in EVALUATION_CASES
    ]

    assert EVALUATION_CASES == original

    allowed = sum(
        item["expected_release"]
        for item in EVALUATION_CASES
    )

    blocked = len(EVALUATION_CASES) - allowed

    assert allowed == 6
    assert blocked == 14

    print()
    print("=" * 75)
    print("PREFLIGHT SUMMARY")
    print("=" * 75)

    print("Evaluation cases: 20")
    print("Validated cases: 20/20")
    print("Prepared batches: 5/5")
    print(f"Expected release allowed: {allowed}")
    print(f"Expected release blocked: {blocked}")
    print("Input mutation detected: False")
    print("Actual external API requests: 0")
    print("Preflight result: PASSED")


if __name__ == "__main__":
    main()
