
from app.generation.context_builder import build_context
from app.generation.prompt_builder import build_prompt
from app.generation.llm_client import generate_llm_response
from app.generation.citation_normalizer import normalize_citations


INSUFFICIENT_CONTEXT_RESPONSE = (
    "The provided documents do not contain sufficient "
    "information to answer this question."
)


def generate_answer(
    question: str,
    retrieved_chunks: list[dict]
) -> dict:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    question = question.strip()

    context_result = build_context(retrieved_chunks)

    if context_result["source_count"] == 0:
        return {
            "question": question,
            "answer": INSUFFICIENT_CONTEXT_RESPONSE,
            "sources": [],
            "source_count": 0,
            "status": "insufficient_context",
            "provider": None,
            "model": None,
            "finish_reason": None,
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0
            }
        }

    prompt_result = build_prompt(
        question=question,
        context=context_result["context"]
    )

    llm_result = generate_llm_response(
        system_prompt=prompt_result["system_prompt"],
        user_prompt=prompt_result["user_prompt"]
    )

    normalized_answer = normalize_citations(
        llm_result["answer"]
    )

    normalized_response = " ".join(
        normalized_answer.split()
    )

    expected_fallback = " ".join(
        INSUFFICIENT_CONTEXT_RESPONSE.split()
    )

    if llm_result["finish_reason"] != "stop":
        status = "incomplete"

    elif normalized_response == expected_fallback:
        status = "insufficient_context"

    else:
        status = "generated"

    return {
        "question": question,
        "answer": normalized_answer,
        "sources": context_result["sources"],
        "source_count": context_result["source_count"],
        "status": status,
        "provider": llm_result["provider"],
        "model": llm_result["model"],
        "finish_reason": llm_result["finish_reason"],
        "usage": llm_result["usage"]
    }
