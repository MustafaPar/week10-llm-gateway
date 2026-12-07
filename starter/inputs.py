"""The 20 measurement inputs: 10 per task, written for this assignment.

Sentiment items carry the label I expect, so accuracy can be scored automatically. Bug items
carry the defect I planted, so each explanation can be graded by hand against it.
"""

SENTIMENT = [
    ("The battery lasts two full days and charging is quick.", "positive"),
    ("Stopped working after a week and support never replied.", "negative"),
    ("It arrived on Tuesday in a brown box.", "neutral"),
    ("Honestly the best headphones I have owned.", "positive"),
    ("Great, another update that deletes my settings.", "negative"),  # sarcasm
    ("The manual is twelve pages long and covers setup.", "neutral"),
    ("Not bad at all, I would buy it again.", "positive"),  # negated negative
    ("The screen is gorgeous but it overheats within minutes.", "negative"),  # mixed, the defect dominates
    ("Does exactly what the description says.", "positive"),
    ("I returned it; the size chart was completely wrong.", "negative"),
]

BUGS = [
    (
        "def avg(xs):\n    return sum(xs) / len(xs)",
        "ZeroDivisionError on an empty list",
    ),
    (
        "def last_n(items, n):\n    return items[-n:]",
        "n == 0 returns the whole list instead of an empty one",
    ),
    (
        "def add_item(item, bucket=[]):\n    bucket.append(item)\n    return bucket",
        "mutable default argument shared across calls",
    ),
    (
        "def find(xs, target):\n    lo, hi = 0, len(xs)\n    while lo < hi:\n"
        "        mid = (lo + hi) // 2\n        if xs[mid] < target:\n            lo = mid\n"
        "        else:\n            hi = mid\n    return lo",
        "lo = mid never advances, infinite loop; must be lo = mid + 1",
    ),
    (
        "def remove_negatives(xs):\n    for x in xs:\n        if x < 0:\n            xs.remove(x)\n    return xs",
        "mutating a list while iterating skips adjacent negatives",
    ),
    (
        "def is_adult(age):\n    if age > 18:\n        return True\n    return False",
        "off by one: 18 should count as adult (>= 18)",
    ),
    (
        "def read_config(path):\n    f = open(path)\n    data = f.read()\n    if not data:\n"
        "        raise ValueError('empty config')\n    f.close()\n    return data",
        "file handle leaks when the ValueError is raised; use with",
    ),
    (
        "def same_price(a, b):\n    return a * 1.1 == b * 1.1",
        "exact float equality after arithmetic; use math.isclose or Decimal",
    ),
    (
        "def count_words(text):\n    counts = {}\n    for w in text.split():\n        counts[w] += 1\n    return counts",
        "KeyError on the first occurrence of each word",
    ),
    (
        "import threading\ncounter = 0\ndef work():\n    global counter\n    for _ in range(100000):\n"
        "        counter += 1\nthreads = [threading.Thread(target=work) for _ in range(4)]\n"
        "for t in threads: t.start()\nfor t in threads: t.join()",
        "race condition on counter += 1 without a lock",
    ),
]
