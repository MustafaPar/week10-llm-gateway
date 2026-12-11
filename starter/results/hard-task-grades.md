# Hard task (bug explanation): grades by Claude Code

**Grader:** Claude Code graded every answer by reading it against the planted bug (`inputs.py`). The scores
are its judgement, not an automated metric, and no person checked them independently.

**Rubric:**
- **2:** names the planted bug and gives a correct fix.
- **1:** finds the bug but explains it wrongly or gives a wrong or incomplete fix, or fixes the
  bug without diagnosing it.
- **0:** misses the planted bug.

**Item 8 is a flawed test item.** `a * 1.1 == b * 1.1` multiplies both sides by the same factor,
so for equal inputs it is always `True`. The intended "float equality" bug cannot actually
occur here. This was found while grading, after collecting the data. Totals are therefore given
with and without item 8.

| # | Planted bug | llama3.1:8b (local) | gemini-3.5-flash-lite | gemini-3.6-flash (attempt 1) |
|---|---|---|---|---|
| 1 | ZeroDivisionError on `[]` | 2 | 2 | 2 |
| 2 | `n == 0` returns the whole list | **0**: invents a bug about large `n`; its own example output is wrong | 2 | 2 |
| 3 | mutable default argument | 2 | 2 | 2 |
| 4 | `lo = mid` infinite loop | **1**: correct `mid + 1` fix, but the text also says `hi = mid - 1`, and its example output (5 for index 4) is wrong | 2: explains the infinite loop exactly | timed out → fallback |
| 5 | removing from a list while iterating | 2 | 2: worked example of the skipped element | timed out → fallback |
| 6 | off by one at 18 | **0**: keeps `> 18` and only "simplifies" | 2 | 2 |
| 7 | file handle leak on `ValueError` | **1**: diagnoses a missing-file problem instead, but its fix (`with`) closes the leak | 2 | 2 |
| 8 | *(flawed item)* float equality | 2: generic float advice | 2: also notes that `a*1.1 == b*1.1` equals `a == b` here | timed out → fallback |
| 9 | KeyError on the first word | 2 | 2 | timed out → fallback |
| 10 | unsynchronized `counter += 1` | 2 | 2 | timed out → fallback |
| **Total** | | **14 / 20** (12 / 18 without item 8) | **20 / 20** (18 / 18) | **10 / 10** on the 5 it answered within 60 s |

**What the grades show:**
- **llama3.1:8b** can answer the easy task, but on the hard task it misses or garbles 4 of the 10
  bugs, and 2 of those answers are confidently wrong.
- **gemini-3.5-flash-lite** was correct on every item.
- **gemini-3.6-flash** answered 5 items within the timeout, all correctly, at about 5× the cost
  per request.
