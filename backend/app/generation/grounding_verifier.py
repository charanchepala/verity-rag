
from time import perf_counter

from app.generation.grounding_prompt_builder import (
    build_grounding_prompt
)

from app.generation.grounding_response_parser import (
    GROUNDING_STATUSES,
    parse_grounding_response
)

from app.generation.llm_client import (
    generate_llm_response
)


DEFAULT_BATCH_SIZE = 4

MAX_BATCH_SIZE = 4

MAX_CLAIMS = 20

MAX_PROMPT_CHARACTERS = 30000


class GroundingVerificationError(RuntimeError):
    """
    Raised when semantic grounding verification
    cannot be completed successfully.
    """
    pass


def prepare_grounding_batches(
    claims: list[dict],
    batch_size: int = DEFAULT_BATCH_SIZE
) -> list[dict]:
    """
    Prepare bounded verification batches before
    making any external API requests.
    """

    if not isinstance(claims, list):

        raise TypeError("Claims must be a list.")

    if type(batch_size) is not int:

        raise TypeError("Batch size must be an integer.")

    if not 1 <= batch_size <= MAX_BATCH_SIZE:

        raise ValueError(
            f"Batch size must be between "
            f"1 and {MAX_BATCH_SIZE}."
        )

    if len(claims) > MAX_CLAIMS:

        raise ValueError(
            f"Claim count exceeds the maximum "
            f"of {MAX_CLAIMS}."
        )

    seen_claim_ids = set()

    for claim in claims:

        claim_id = claim["claim_id"]

        if not isinstance(claim_id, str):

            raise TypeError(
                "Claim identifier must be a string."
            )

        if not claim_id.strip():

            raise ValueError(
                "Claim identifier cannot be empty."
            )

        if claim_id in seen_claim_ids:

            raise ValueError(
                f"Duplicate claim identifier: {claim_id}"
            )

        seen_claim_ids.add(claim_id)

    batches = []

    for start in range(0, len(claims), batch_size):

        batch_claims = claims[
            start:start + batch_size
        ]

        prompt_result = build_grounding_prompt(
            batch_claims
        )

        prompt_characters = (
            len(prompt_result["system_prompt"])
            + len(prompt_result["user_prompt"])
        )

        if prompt_characters > MAX_PROMPT_CHARACTERS:

            raise GroundingVerificationError(
                f"Grounding batch exceeds the maximum "
                f"prompt size of "
                f"{MAX_PROMPT_CHARACTERS} characters."
            )

        batches.append({
            "batch_number": len(batches) + 1,
            "claims": batch_claims,
            "prompt": prompt_result,
            "prompt_characters": prompt_characters
        })

    return batches


def calculate_grounding_metrics(
    status_counts: dict
) -> dict:
    """
    Calculate claim-level semantic grounding metrics.

    Non-applicable candidates are excluded from
    the grounding coverage denominator.

    Unverifiable candidates remain included.
    """

    assessment_count = sum(
        status_counts.values()
    )

    applicable_claim_count = (
        assessment_count
        - status_counts["not_applicable"]
    )

    supported_claim_count = (
        status_counts["supported"]
    )

    if applicable_claim_count > 0:

        grounding_coverage = round(
            supported_claim_count
            / applicable_claim_count,
            4
        )

    else:

        grounding_coverage = None

    all_applicable_claims_supported = (
        applicable_claim_count > 0
        and supported_claim_count
        == applicable_claim_count
    )

    return {
        "assessment_count": assessment_count,
        "applicable_claim_count": applicable_claim_count,
        "supported_claim_count": supported_claim_count,
        "not_applicable_claim_count": (
            status_counts["not_applicable"]
        ),
        "grounding_coverage": grounding_coverage,
        "all_applicable_claims_supported": (
            all_applicable_claims_supported
        )
    }


def verify_claim_grounding(
    claims: list[dict],
    batch_size: int = DEFAULT_BATCH_SIZE
) -> dict:
    """
    Perform batched semantic grounding verification.

    Each batch is independently assessed and
    validated before its results are accepted.

    An incomplete or invalid batch prevents
    successful verification of the entire answer.
    """

    start_time = perf_counter()

    batches = prepare_grounding_batches(
        claims=claims,
        batch_size=batch_size
    )

    assessments = []

    batch_reports = []

    status_counts = {
        status: 0
        for status in sorted(GROUNDING_STATUSES)
    }

    total_usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0
    }

    usage_complete = True

    for batch in batches:

        batch_start_time = perf_counter()

        prompt_result = batch["prompt"]

        llm_result = generate_llm_response(
            system_prompt=prompt_result["system_prompt"],
            user_prompt=prompt_result["user_prompt"]
        )

        finish_reason = llm_result["finish_reason"]

        # Never accept truncated or interrupted output.

        if finish_reason != "stop":

            raise GroundingVerificationError(
                f"Grounding batch "
                f"{batch['batch_number']} "
                f"did not finish successfully. "
                f"Finish reason: {finish_reason}"
            )

        parsed_result = parse_grounding_response(
            response_text=llm_result["answer"],
            claims=batch["claims"]
        )

        assessments.extend(
            parsed_result["assessments"]
        )

        for status, count in (
            parsed_result["status_counts"].items()
        ):

            status_counts[status] += count

        # Aggregate provider-reported token usage.

        batch_usage = llm_result.get("usage")

        if not isinstance(batch_usage, dict):

            usage_complete = False

        else:

            for key in total_usage:

                value = batch_usage.get(key)

                if type(value) is int and value >= 0:

                    total_usage[key] += value

                else:

                    usage_complete = False

        batch_latency = round(
            perf_counter() - batch_start_time,
            4
        )

        batch_reports.append({
            "batch_number": batch["batch_number"],
            "claim_ids": prompt_result["claim_ids"],
            "claim_count": prompt_result["claim_count"],
            "prompt_characters": (
                batch["prompt_characters"]
            ),
            "provider": llm_result["provider"],
            "model": llm_result["model"],
            "finish_reason": finish_reason,
            "response_validation_passed": (
                parsed_result["response_validation_passed"]
            ),
            "usage": batch_usage,
            "latency_seconds": batch_latency
        })

    # Verify complete assessment coverage.

    expected_claim_ids = [
        claim["claim_id"]
        for claim in claims
    ]

    actual_claim_ids = [
        assessment["claim_id"]
        for assessment in assessments
    ]

    if actual_claim_ids != expected_claim_ids:

        raise GroundingVerificationError(
            "Grounding assessment coverage mismatch."
        )

    metrics = calculate_grounding_metrics(
        status_counts
    )

    if not usage_complete:

        # Avoid presenting incomplete token totals
        # as exact usage measurements.

        total_usage = {
            "prompt_tokens": None,
            "completion_tokens": None,
            "total_tokens": None
        }

    total_latency = round(
        perf_counter() - start_time,
        4
    )

    return {
        "verification_status": (
            "completed" if batches else "skipped"
        ),
        "semantic_verification_performed": bool(batches),
        "response_validation_passed": (
            True if batches else None
        ),
        "assessments": assessments,
        "status_counts": status_counts,
        "claim_count": len(claims),
        **metrics,
        "batch_size": batch_size,
        "batch_count": len(batches),
        "llm_request_count": len(batch_reports),
        "batches": batch_reports,
        "usage": total_usage,
        "usage_complete": usage_complete,
        "latency_seconds": total_latency
    }
