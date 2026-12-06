
import logging

from copy import deepcopy
from time import perf_counter

from groq import (
    APIConnectionError,
    APITimeoutError,
    APIStatusError,
    RateLimitError
)

from app.generation.claim_evidence_mapper import (
    map_claims_to_evidence
)

from app.generation.hybrid_grounding_verifier import (
    verify_hybrid_grounding
)

from app.generation.grounding_verifier import (
    DEFAULT_BATCH_SIZE,
    GroundingVerificationError
)

from app.generation.grounding_response_parser import (
    GroundingResponseError
)

from app.generation.verification_decision import (
    evaluate_verification_decision,
    build_decision
)


logger = logging.getLogger(__name__)


# ==========================================================
# FAILURE CLASSIFICATION
# ==========================================================


def classify_verification_failure(
    error: Exception
) -> str:
    """
    Convert internal exceptions into stable,
    non-sensitive verification failure codes.
    """

    if isinstance(error, APITimeoutError):

        return "verification_provider_timeout"

    if isinstance(error, RateLimitError):

        return "verification_provider_rate_limit"

    if isinstance(error, APIConnectionError):

        return "verification_provider_connection_error"

    if isinstance(error, APIStatusError):

        return "verification_provider_api_error"

    if isinstance(error, GroundingResponseError):

        return "invalid_grounding_response"

    if isinstance(error, GroundingVerificationError):

        return "grounding_verification_failed"

    if isinstance(
        error,
        (TypeError, ValueError, KeyError)
    ):

        return "invalid_verification_input"

    return "internal_verification_error"


# ==========================================================
# SERVICE RESPONSE CONSTRUCTION
# ==========================================================


def build_verification_result(
    decision_result: dict,
    execution_status: str,
    start_time: float,
    grounding_result: dict | None = None,
    grounding_attempted: bool = False,
    failure_code: str | None = None,
    failure_stage: str | None = None
) -> dict:
    """
    Construct the internal verification service report.
    """

    return {
        "execution_status": execution_status,
        "decision": decision_result["decision"],
        "verification_passed": (
            decision_result["verification_passed"]
        ),
        "answer_release_allowed": (
            decision_result["answer_release_allowed"]
        ),
        "is_abstention": (
            decision_result["is_abstention"]
        ),
        "final_answer": (
            decision_result["final_answer"]
        ),
        "reasons": decision_result["reasons"],
        "blocked_claims": (
            decision_result["blocked_claims"]
        ),
        "grounding_coverage": (
            decision_result["grounding_coverage"]
        ),
        "grounding_attempted": grounding_attempted,
        "grounding_completed": (
            grounding_result is not None
            and grounding_result.get(
                "verification_status"
            ) == "completed"
        ),
        "grounding_report": grounding_result,
        "failure_code": failure_code,
        "failure_stage": failure_stage,
        "latency_seconds": round(
            perf_counter() - start_time,
            4
        )
    }


# ==========================================================
# CENTRAL VERIFICATION SERVICE
# ==========================================================


def verify_generated_answer(
    generation_result: dict,
    batch_size: int = DEFAULT_BATCH_SIZE
) -> dict:
    """
    Verify a generated answer and apply the
    application's fail-closed release policy.

    Never release the original answer when
    verification fails.
    """

    start_time = perf_counter()

    grounding_attempted = False

    stage = "input_snapshot"

    try:

        # Preserve a request-local snapshot so that
        # verification and decision evaluation use
        # the same answer and source data.

        generation_snapshot = deepcopy(
            generation_result
        )

        # ==================================================
        # STAGE 1: PRELIMINARY DECISION
        # ==================================================

        stage = "preliminary_validation"

        preliminary_decision = (
            evaluate_verification_decision(
                generation_result=generation_snapshot,
                grounding_result=None
            )
        )

        # Canonical abstentions and structurally
        # invalid answers do not need an LLM call.
        #
        # A structurally valid generated answer
        # should reach the missing-grounding-report
        # condition.

        requires_grounding = (
            preliminary_decision["decision"]
            == "rejected"
            and preliminary_decision["reasons"]
            == ["missing_grounding_report"]
        )

        if not requires_grounding:

            # Preliminary validation must never
            # authorize an unverified factual answer.

            if (
                preliminary_decision[
                    "answer_release_allowed"
                ]
                or preliminary_decision["decision"]
                == "accepted"
            ):

                raise GroundingVerificationError(
                    "Preliminary validation attempted "
                    "to authorize answer release."
                )

            return build_verification_result(
                decision_result=preliminary_decision,
                execution_status="completed",
                start_time=start_time
            )

        # ==================================================
        # STAGE 2: CLAIM-TO-EVIDENCE MAPPING
        # ==================================================

        stage = "claim_evidence_mapping"

        mapping_result = map_claims_to_evidence(
            answer=generation_snapshot["answer"],
            sources=generation_snapshot["sources"]
        )

        claims = mapping_result["claims"]

        # ==================================================
        # STAGE 3: HYBRID GROUNDING VERIFICATION
        # ==================================================

        stage = "hybrid_grounding"

        grounding_attempted = True

        grounding_result = verify_hybrid_grounding(
            claims=claims,
            batch_size=batch_size
        )

        # ==================================================
        # STAGE 4: FINAL RELEASE DECISION
        # ==================================================

        stage = "final_decision"

        decision_result = (
            evaluate_verification_decision(
                generation_result=generation_snapshot,
                grounding_result=grounding_result
            )
        )

        return build_verification_result(
            decision_result=decision_result,
            execution_status="completed",
            start_time=start_time,
            grounding_result=grounding_result,
            grounding_attempted=grounding_attempted
        )

    # ======================================================
    # STAGE 5: FAIL-CLOSED EXCEPTION HANDLING
    # ======================================================

    except Exception as error:

        failure_code = (
            classify_verification_failure(error)
        )

        # Do not log raw prompts, document contents,
        # provider response bodies or credentials.

        logger.error(
            "Verification failed | stage=%s | "
            "code=%s | exception_type=%s",
            stage,
            failure_code,
            type(error).__name__
        )

        failure_decision = build_decision(
            decision="rejected",
            answer="",
            reasons=[failure_code]
        )

        return build_verification_result(
            decision_result=failure_decision,
            execution_status="failed",
            start_time=start_time,
            grounding_attempted=grounding_attempted,
            failure_code=failure_code,
            failure_stage=stage
        )
