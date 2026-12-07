"""Exercise the fallback with REAL calls by breaking the primary on purpose.

Each scenario runs in a fresh process because the gateway reads its model ids and timeouts
from environment variables at import. Every litellm.completion attempt is counted, so the
output shows that a failing fallback is tried exactly once (no loop).

Usage:  python fallback_demo.py      (writes results/fallback-demo.txt)
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SCENARIOS = [
    ("hard primary: unknown model id (provider error) -> local fallback",
     {"HARD_MODEL": "gemini/gemini-model-that-does-not-exist"}, "hard"),
    ("hard primary: retired model (Google 404, seen for real on gemini-2.5-flash) -> local fallback",
     {"HARD_MODEL": "gemini/gemini-2.5-flash"}, "hard"),
    ("hard primary: timeout (0.5 s limit on the primary, 120 s on the fallback) -> local fallback",
     {"LLM_TIMEOUT_S": "0.5", "FALLBACK_TIMEOUT_S": "120"}, "hard"),
    ("easy primary: local model missing (Ollama error) -> hosted fallback",
     {"EASY_MODEL": "ollama/no-such-model:1b"}, "easy"),
    ("primary AND fallback broken: must raise after 2 attempts, not loop",
     {"HARD_MODEL": "gemini/gemini-model-that-does-not-exist",
      "HARD_FALLBACK_MODEL": "ollama/another-missing-model:1b"}, "hard"),
]

CHILD = r"""
import json, sys, litellm
attempts = []
real = litellm.completion
def counting(model, **kw):
    attempts.append(model)
    return real(model=model, **kw)
litellm.completion = counting
import gateway_app as gw
task = sys.argv[1]
try:
    out = gw.classify_sentiment("Not bad at all, I would buy it again.") if task == "easy" \
        else gw.explain_bug("def avg(xs):\n    return sum(xs) / len(xs)")
    r = gw.CALL_LOG[-1]
    res = {"result": "answered", "used_model": r.used_model, "fell_back": r.fell_back,
           "latency_s": round(r.latency_s, 2), "primary_error": r.error, "answer_start": out[:80]}
except Exception as exc:
    res = {"result": "raised", "error": f"{type(exc).__name__}: {str(exc)[:160]}"}
res["attempts"] = attempts
print("RESULT " + json.dumps(res))
"""


def main():
    here = Path(__file__).parent
    report = []
    for title, env, task in SCENARIOS:
        proc = subprocess.run(
            [sys.executable, "-c", CHILD, task],
            cwd=here, env={**os.environ, **env, "PYTHONUTF8": "1"},
            capture_output=True, text=True, timeout=300,
        )
        line = next((ln for ln in proc.stdout.splitlines() if ln.startswith("RESULT ")), None)
        res = json.loads(line[7:]) if line else {"result": "no output", "stderr": proc.stderr[-300:]}
        block = [f"## {title}", f"overrides: {json.dumps(env)}"] + [f"  {k}: {v}" for k, v in res.items()]
        print("\n".join(block) + "\n")
        report += block + [""]
    out = here / "results" / "fallback-demo.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(report), encoding="utf-8")
    print("wrote results/fallback-demo.txt")


if __name__ == "__main__":
    main()
