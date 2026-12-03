
from unittest.mock import patch

from app.generation.answer_generator import (
    generate_answer,
    INSUFFICIENT_CONTEXT_RESPONSE
)


QUESTION = "What is multifactor authentication?"


MOCK_CHUNKS = [
    {
        "document_id": "test-document",
        "chunk_id": "test-chunk",
        "chunk_index": 0,
        "page_number": 1,
        "content": (
            "Multifactor authentication combines "
            "multiple independent authentication factors."
        )
    }
]


def create_mock_response(
    answer: str,
    finish_reason: str = "stop"
) -> dict:

    return {
        "answer": answer,
        "provider": "groq",
        "model": "openai/gpt-oss-120b",
        "finish_reason": finish_reason,
        "usage": {
            "prompt_tokens": 100,
            "completion_tokens": 30,
            "total_tokens": 130
        }
    }


TEST_CASES = [
    {
        "name": "Successful grounded answer",
        "answer": (
            "MFA combines multiple independent "
            "authentication factors. [S1]"
        ),
        "finish_reason": "stop",
        "expected_status": "generated"
    },
    {
        "name": "Exact insufficient context response",
        "answer": INSUFFICIENT_CONTEXT_RESPONSE,
        "finish_reason": "stop",
        "expected_status": "insufficient_context"
    },
    {
        "name": "Fallback with extra whitespace",
        "answer": (
            "The provided documents do not contain\n"
            "sufficient information to answer this question."
        ),
        "finish_reason": "stop",
        "expected_status": "insufficient_context"
    },
    {
        "name": "Incomplete generated answer",
        "answer": "Multifactor authentication combines",
        "finish_reason": "length",
        "expected_status": "incomplete"
    },
    {
        "name": "Incomplete fallback response",
        "answer": INSUFFICIENT_CONTEXT_RESPONSE,
        "finish_reason": "length",
        "expected_status": "incomplete"
    },
    {
        "name": "Partial evidence response",
        "answer": (
            "MFA combines independent authentication "
            "factors. [S1]\n\n"
            "The provided documents do not contain "
            "sufficient information to answer this question."
        ),
        "finish_reason": "stop",
        "expected_status": "generated"
    }
]


print("=" * 75)
print("ANSWER STATUS CLASSIFICATION TEST")
print("=" * 75)


passed = 0


for index, case in enumerate(TEST_CASES, start=1):

    print(f"\nTest {index}: {case['name']}")

    mock_response = create_mock_response(
        answer=case["answer"],
        finish_reason=case["finish_reason"]
    )

    with patch(
        "app.generation.answer_generator.generate_llm_response",
        return_value=mock_response
    ) as mocked_llm:

        result = generate_answer(
            question=QUESTION,
            retrieved_chunks=MOCK_CHUNKS
        )

        print("Expected:", case["expected_status"])
        print("Actual:  ", result["status"])

        assert result["status"] == case["expected_status"]

        assert result["source_count"] == 1
        assert result["provider"] == "groq"

        mocked_llm.assert_called_once()

        passed += 1

        print("Result: PASSED")


print("\n" + "=" * 75)
print(f"Tests passed: {passed}/{len(TEST_CASES)}")
print("All answer status classification tests passed.")
print("=" * 75)
