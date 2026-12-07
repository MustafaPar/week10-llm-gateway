"""AI-Native Teams — gateway + routing for Week 10.

Two LLM tasks of different difficulty, both routed through ONE gateway function so models
can be swapped and routed in one place.

Uses LiteLLM (https://docs.litellm.ai) as an OpenAI-compatible gateway across providers.

Routing table (task -> primary model, fallback model):
- easy (sentiment)        -> EASY_MODEL  = local Ollama llama3.1:8b ($0),
                             falls back to EASY_FALLBACK_MODEL = hosted Gemini 3.5 Flash-Lite
- hard (bug explanation)  -> HARD_MODEL  = hosted Gemini 3.5 Flash-Lite,
                             falls back to HARD_FALLBACK_MODEL = local Ollama llama3.1:8b
Each route falls back to the OTHER provider, so one provider being down, overloaded or out of
quota never takes a task down with it. The fallback is tried once; it never loops.

Setup:
    pip install -r requirements.txt
    ollama pull llama3.1:8b          # local model; Ollama must be running
    GEMINI_API_KEY must be set in the environment (never commit it)
Run:
    python gateway_app.py

Every model id and timeout can be overridden by an environment variable of the same name
(EASY_MODEL, EASY_FALLBACK_MODEL, HARD_MODEL, HARD_FALLBACK_MODEL, LLM_TIMEOUT_S,
FALLBACK_TIMEOUT_S), so a routing change needs no code change.
"""
import os
import time
from dataclasses import dataclass

import litellm

LOCAL_SMALL = "ollama/llama3.1:8b"
HOSTED = "gemini/gemini-3.5-flash-lite"

EASY_MODEL = os.environ.get("EASY_MODEL", LOCAL_SMALL)            # cheap/fast, local, $0
EASY_FALLBACK_MODEL = os.environ.get("EASY_FALLBACK_MODEL", HOSTED)
HARD_MODEL = os.environ.get("HARD_MODEL", HOSTED)                 # stronger, hosted
HARD_FALLBACK_MODEL = os.environ.get("HARD_FALLBACK_MODEL", LOCAL_SMALL)
TIMEOUT_S = float(os.environ.get("LLM_TIMEOUT_S", "60"))
FALLBACK_TIMEOUT_S = float(os.environ.get("FALLBACK_TIMEOUT_S", str(TIMEOUT_S)))

SENTIMENT_PROMPT = "Reply with one word (positive/negative/neutral): {review}"
BUG_PROMPT = "Explain the bug in this code and suggest a fix:\n{code}"

ROUTES = {  # task -> (primary, fallback)
    "easy": (EASY_MODEL, EASY_FALLBACK_MODEL),
    "hard": (HARD_MODEL, HARD_FALLBACK_MODEL),
}


@dataclass
class CallRecord:
    """One request through the gateway, as seen by the caller."""

    task: str
    requested_model: str
    used_model: str
    fell_back: bool
    latency_s: float           # wall time for the whole request, fallback included
    prompt_tokens: int
    completion_tokens: int     # includes any hidden reasoning ("thinking") tokens
    reasoning_tokens: int
    cost_usd: float            # provider list price via LiteLLM's price map; local = 0
    error: str | None = None   # the primary's error when it fell back


CALL_LOG: list[CallRecord] = []


def _completion(model: str, prompt: str, timeout: float):
    return litellm.completion(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        timeout=timeout,
        num_retries=0,  # retries would hide failures from the fallback logic and the latency numbers
    )


def _cost(resp) -> float:
    try:
        return float(litellm.completion_cost(completion_response=resp))
    except Exception:  # noqa: BLE001 - unknown price: report 0 rather than crash the request
        return 0.0


def call_model(model: str, prompt: str, task: str = "-", fallback: str | None = None) -> str:
    """Single choke point for all model calls — route, log, and fall back here.

    On any error or timeout of `model`, `fallback` is tried exactly once. There is no
    fallback when it is None or the same model, and a failing fallback raises, so the
    gateway can never loop.
    """
    started = time.perf_counter()
    used, error = model, None
    try:
        resp = _completion(model, prompt, TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 - any provider error or timeout triggers the fallback
        if fallback is None or fallback == model:
            raise  # loop guard: nothing different to fall back to
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
        print(f"[{task}] primary {model} failed ({type(exc).__name__}); falling back to {fallback}")
        used = fallback
        resp = _completion(fallback, prompt, FALLBACK_TIMEOUT_S)  # one attempt; if it raises, the caller sees it

    usage = getattr(resp, "usage", None)
    CALL_LOG.append(
        CallRecord(
            task=task,
            requested_model=model,
            used_model=used,
            fell_back=used != model,
            latency_s=time.perf_counter() - started,
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            reasoning_tokens=getattr(getattr(usage, "completion_tokens_details", None), "reasoning_tokens", 0) or 0,
            cost_usd=_cost(resp),
            error=error,
        )
    )
    return (resp["choices"][0]["message"]["content"] or "").strip()


def route(task: str, prompt: str) -> str:
    """Task-aware routing: the easy task to EASY_MODEL, the hard task to HARD_MODEL."""
    if task not in ROUTES:
        raise ValueError(f"unknown task {task!r}; expected one of {sorted(ROUTES)}")
    primary, fallback = ROUTES[task]
    out = call_model(primary, prompt, task, fallback)
    rec = CALL_LOG[-1]
    print(
        f"[{task}] model={rec.used_model}{' (fallback)' if rec.fell_back else ''} "
        f"latency={rec.latency_s:.2f}s cost=${rec.cost_usd:.6f}"
    )
    return out


# --- The two tasks -----------------------------------------------------------------
def classify_sentiment(review: str) -> str:  # EASY
    return route("easy", SENTIMENT_PROMPT.format(review=review))


def explain_bug(code: str) -> str:  # HARD
    return route("hard", BUG_PROMPT.format(code=code))


if __name__ == "__main__":
    print(classify_sentiment("This product totally changed my morning routine!"))
    print(explain_bug("def avg(xs): return sum(xs) / len(xs)  # crashes on []"))
