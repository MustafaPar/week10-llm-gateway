# Starter — LLM Gateway & Routing

Two LLM tasks of different difficulty (easy: sentiment, hard: bug explanation) go through
one `call_model` choke point via **LiteLLM**. The routing and fallback are now implemented.

| Task | Primary | Fallback (tried once) |
|---|---|---|
| `easy` (sentiment) | `ollama/llama3.1:8b`, local, $0 | `gemini/gemini-3.5-flash-lite` |
| `hard` (bug explanation) | `gemini/gemini-3.5-flash-lite`, hosted | `ollama/llama3.1:8b` |

- **Routing:** `route()` looks up `(primary, fallback)` for the task in `ROUTES`. Any other task
  is rejected.
- **Fallback:** if the primary raises (any provider error or a timeout), `call_model()` tries the
  route's fallback **once**. Each route falls back to the other provider. A failing fallback
  raises, and nothing is retried when there is no fallback or it is the same model, so the code
  cannot loop.
- **Logging:** every request is appended to `CALL_LOG` with the model used, whether it fell
  back, latency, tokens and cost.
- **Configuration:** every model id and timeout can be overridden with an environment variable
  of the same name: `EASY_MODEL`, `EASY_FALLBACK_MODEL`, `HARD_MODEL`, `HARD_FALLBACK_MODEL`,
  `LLM_TIMEOUT_S` (default 60) and `FALLBACK_TIMEOUT_S`.

## Setup

```bash
pip install -r requirements.txt        # pytest is in requirements-dev.txt
ollama pull llama3.1:8b                # the local easy model; Ollama must be running
```

Set `GEMINI_API_KEY` in your environment. Create the key at https://aistudio.google.com.
**Keys come from the environment only. Never commit them**; `.env` is git-ignored.

## Run

```bash
python gateway_app.py                  # the two sample calls
python -m pytest -q                    # offline routing/fallback tests (litellm is faked)
python measure.py routed hard-on-easy                  # measurement runs -> results/*.jsonl
MEASURE_PACE_S=5 python measure.py always-strong       # paced: Gemini free tier = 15 requests/min
python summarize.py                    # -> results/summary.md
python fallback_demo.py                # real-call fallback scenarios -> results/fallback-demo.txt
```

## Files

- `gateway_app.py` — gateway: routing, fallback, per-request logging
- `inputs.py` — the 10 + 10 measurement inputs, with expected labels and planted bugs
- `measure.py`, `summarize.py` — measurement runner and summary table
- `fallback_demo.py` — breaks the primary on purpose and records what the gateway did
- `test_gateway.py` — offline unit tests
- `results/` — raw request logs, summary and Claude Code's grades used in `../writeup.md`
