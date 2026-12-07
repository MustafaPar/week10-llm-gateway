"""Run the 20 measurement inputs through the gateway and save every request.

Modes (one JSONL file per mode under results/):
  routed         the assignment's runs: 10 easy inputs -> route("easy"), 10 hard -> route("hard")
  always-strong  baseline: the 10 easy prompts sent to HARD_MODEL (with the hard route's
                 fallback); its hard half is identical to the routed hard requests, so
                 summarize.py reuses those instead of spending quota on duplicates
  hard-on-easy   quality check: the 10 hard prompts sent to EASY_MODEL (no fallback)

One unmeasured warm-up call loads the local model first, so the first measured request does
not include Ollama's cold start (it is reported separately in warmup.json).

Usage:  python measure.py routed always-strong hard-on-easy

MEASURE_PACE_S (env, default 0) sleeps between requests. The Gemini free tier allows
15 requests per minute per model; a pace of 5 s keeps a run under it.
"""
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

import os

import gateway_app as gw
from inputs import BUGS, SENTIMENT

OUT = Path(__file__).parent / "results"
PACE_S = float(os.environ.get("MEASURE_PACE_S", "0"))


def run(mode: str) -> None:
    jobs = []  # (task, (model, fallback) or None for routing, prompt, expected)
    if mode == "routed":
        jobs += [("easy", None, gw.SENTIMENT_PROMPT.format(review=r), label) for r, label in SENTIMENT]
        jobs += [("hard", None, gw.BUG_PROMPT.format(code=c), bug) for c, bug in BUGS]
    elif mode == "always-strong":
        strong = (gw.HARD_MODEL, gw.HARD_FALLBACK_MODEL)
        jobs += [("easy", strong, gw.SENTIMENT_PROMPT.format(review=r), label) for r, label in SENTIMENT]
    elif mode == "hard-on-easy":
        jobs += [("hard", (gw.EASY_MODEL, None), gw.BUG_PROMPT.format(code=c), bug) for c, bug in BUGS]
    else:
        raise SystemExit(f"unknown mode {mode!r}")

    OUT.mkdir(exist_ok=True)
    path = OUT / f"{mode}.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for i, (task, model, prompt, expected) in enumerate(jobs, 1):
            if i > 1 and PACE_S:
                time.sleep(PACE_S)  # outside the timed request
            try:
                out = gw.route(task, prompt) if model is None else gw.call_model(model[0], prompt, task, model[1])
                rec, err = asdict(gw.CALL_LOG[-1]), None
            except Exception as exc:  # noqa: BLE001 - a failed request is a result too
                out, rec, err = "", {"task": task, "requested_model": model and model[0]}, f"{type(exc).__name__}: {exc}"[:300]
                print(f"[{task}] FAILED: {err}")
            row = {"mode": mode, "n": i, **rec, "expected": expected, "output": out, "failed": err}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"wrote results/{path.name} ({len(jobs)} requests)")


if __name__ == "__main__":
    started = time.perf_counter()
    gw.call_model(gw.EASY_MODEL, "Reply with the word ok.", "warmup")
    OUT.mkdir(exist_ok=True)
    (OUT / "warmup.json").write_text(json.dumps(asdict(gw.CALL_LOG[-1]), indent=2), encoding="utf-8")
    print(f"warm-up of {gw.EASY_MODEL}: {gw.CALL_LOG[-1].latency_s:.2f}s (not measured)")
    for m in sys.argv[1:] or ["routed"]:
        run(m)
    print(f"total wall time {time.perf_counter() - started:.0f}s")
