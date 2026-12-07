"""Offline tests for routing and fallback: litellm.completion is replaced by a fake."""
import litellm
import pytest

import gateway_app as gw


class FakeResponse(dict):
    def __init__(self, text: str):
        super().__init__(choices=[{"message": {"content": text}}])
        self.usage = type("U", (), {"prompt_tokens": 3, "completion_tokens": 1})()


@pytest.fixture
def calls(monkeypatch):
    """Record every model the gateway asks for; fail the models listed in `failing`."""
    seen: list[str] = []
    failing: dict[str, Exception] = {}

    def fake_completion(model, messages, timeout, num_retries):
        seen.append(model)
        if model in failing:
            raise failing[model]
        return FakeResponse(f"answer from {model}")

    monkeypatch.setattr(litellm, "completion", fake_completion)
    monkeypatch.setattr(gw, "_cost", lambda resp: 0.0)
    gw.CALL_LOG.clear()
    return seen, failing


def test_easy_task_uses_easy_model(calls):
    seen, _ = calls
    assert gw.classify_sentiment("great") == f"answer from {gw.EASY_MODEL}"
    assert seen == [gw.EASY_MODEL]


def test_hard_task_uses_hard_model(calls):
    seen, _ = calls
    assert gw.explain_bug("x = 1/0") == f"answer from {gw.HARD_MODEL}"
    assert seen == [gw.HARD_MODEL]


def test_unknown_task_is_rejected(calls):
    with pytest.raises(ValueError):
        gw.route("medium", "hi")


@pytest.mark.parametrize(
    "exc",
    [
        litellm.Timeout(message="timed out", model="m", llm_provider="p"),
        litellm.APIConnectionError(message="connection refused", model="m", llm_provider="p"),
        litellm.RateLimitError(message="429", model="m", llm_provider="p"),
    ],
    ids=["timeout", "connection-error", "rate-limit"],
)
def test_primary_failure_falls_back_once(calls, exc):
    seen, failing = calls
    failing[gw.HARD_MODEL] = exc
    assert gw.explain_bug("x = 1/0") == f"answer from {gw.HARD_FALLBACK_MODEL}"
    assert seen == [gw.HARD_MODEL, gw.HARD_FALLBACK_MODEL]
    rec = gw.CALL_LOG[-1]
    assert rec.fell_back and rec.used_model == gw.HARD_FALLBACK_MODEL and rec.error


def test_easy_route_falls_back_to_the_other_provider(calls):
    seen, failing = calls
    failing[gw.EASY_MODEL] = litellm.APIConnectionError(message="ollama down", model="m", llm_provider="p")
    assert gw.classify_sentiment("great") == f"answer from {gw.EASY_FALLBACK_MODEL}"
    assert seen == [gw.EASY_MODEL, gw.EASY_FALLBACK_MODEL]
    assert gw.EASY_FALLBACK_MODEL != gw.EASY_MODEL and gw.HARD_FALLBACK_MODEL != gw.HARD_MODEL


def test_failing_fallback_raises_instead_of_looping(calls):
    seen, failing = calls
    failing[gw.HARD_MODEL] = RuntimeError("primary down")
    failing[gw.HARD_FALLBACK_MODEL] = RuntimeError("fallback down")
    with pytest.raises(RuntimeError, match="fallback down"):
        gw.explain_bug("x = 1/0")
    assert seen == [gw.HARD_MODEL, gw.HARD_FALLBACK_MODEL]  # exactly two attempts


@pytest.mark.parametrize("fallback", [None, "same"], ids=["no-fallback", "fallback-is-primary"])
def test_no_retry_when_nothing_different_to_fall_back_to(calls, fallback):
    seen, failing = calls
    failing[gw.HARD_MODEL] = RuntimeError("down")
    with pytest.raises(RuntimeError):
        gw.call_model(gw.HARD_MODEL, "hi", "hard", gw.HARD_MODEL if fallback == "same" else None)
    assert seen == [gw.HARD_MODEL]  # one attempt only
