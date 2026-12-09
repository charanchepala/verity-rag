
from collections import deque
from threading import Lock
from time import monotonic

from groq import Groq

from app.core.config import settings

_request_times: deque[float] = deque()
_request_lock = Lock()


def _reserve_provider_request() -> None:
    with _request_lock:
        now = monotonic()
        while _request_times and _request_times[0] <= now - 60:
            _request_times.popleft()
        if len(_request_times) >= settings.GROQ_REQUESTS_PER_MINUTE:
            raise RuntimeError("Local Groq request budget exhausted.")
        _request_times.append(now)


def get_groq_client() -> Groq:
    if settings.GROQ_API_KEY is None:
        raise ValueError("Groq API key is not configured.")

    api_key = settings.GROQ_API_KEY.get_secret_value().strip()

    if not api_key or api_key in {
        "your_groq_api_key",
        "your_actual_groq_api_key"
    }:
        raise ValueError("Groq API key is missing or invalid.")

    return Groq(
        api_key=api_key,
        timeout=settings.LLM_TIMEOUT,
        max_retries=0
    )


def generate_llm_response(
    system_prompt: str,
    user_prompt: str
) -> dict:

    if not system_prompt or not system_prompt.strip():
        raise ValueError("System prompt cannot be empty.")

    if not user_prompt or not user_prompt.strip():
        raise ValueError("User prompt cannot be empty.")

    if settings.LLM_PROVIDER != "groq":
        raise ValueError("Unsupported LLM provider.")

    with get_groq_client() as client:
        _reserve_provider_request()
        response = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt.strip()
                },
                {
                    "role": "user",
                    "content": user_prompt.strip()
                }
            ],
            max_completion_tokens=settings.LLM_MAX_TOKENS
        )

    choice = response.choices[0]
    answer = choice.message.content

    if not answer or not answer.strip():
        raise RuntimeError("LLM returned an empty response.")

    usage = response.usage

    return {
        "answer": answer.strip(),
        "provider": settings.LLM_PROVIDER,
        "model": response.model,
        "finish_reason": choice.finish_reason,
        "usage": {
            "prompt_tokens": usage.prompt_tokens if usage else None,
            "completion_tokens": usage.completion_tokens if usage else None,
            "total_tokens": usage.total_tokens if usage else None
        }
    }
