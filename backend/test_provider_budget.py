from collections import deque

import pytest

from app.generation import llm_client


def test_provider_request_budget_recovers_after_window(monkeypatch):
    now = 100.0
    monkeypatch.setattr(llm_client, "monotonic", lambda: now)
    monkeypatch.setattr(llm_client, "_request_times", deque())
    monkeypatch.setattr(llm_client.settings, "GROQ_REQUESTS_PER_MINUTE", 2)

    llm_client._reserve_provider_request()
    llm_client._reserve_provider_request()
    with pytest.raises(RuntimeError, match="budget exhausted"):
        llm_client._reserve_provider_request()

    now += 60
    llm_client._reserve_provider_request()
    assert list(llm_client._request_times) == [now]
