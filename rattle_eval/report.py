"""Turns a run into a CSV file and a short summary."""
import csv
from collections import Counter
from math import sqrt

from .runner import RUNS, read_run
from .tasks import LEVELS

COLUMNS = ["model", "track", "docs", "task", "difficulty", "sample", "attempt", "passed", "category", "tests", "model_seconds", "grade_seconds", "input", "got", "want"]


def interval(hits, n, z=1.96):
    """The Wilson 95% interval, which stays sensible for small samples."""
    if not n:
        return 0.0, 1.0
    p, d = hits / n, 1 + z * z / n
    middle, half = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, middle - half), min(1.0, middle + half)


def summarize(rows):
    tries = {}
    for row in rows:
        tries.setdefault((row["task"], row["sample"]), []).append(row)
    first = [t[0] for t in tries.values()]
    last = [t[-1] for t in tries.values()]
    levels = {level: (sum(r["passed"] for r in first if r["difficulty"] == level), sum(r["passed"] for r in last if r["difficulty"] == level),
                      sum(r["difficulty"] == level for r in last)) for level in LEVELS}
    return {"n": len(last), "first": sum(r["passed"] for r in first), "final": sum(r["passed"] for r in last), "attempts": len(rows),
            "levels": levels, "failures": dict(Counter(r["category"] for r in rows if not r["passed"]).most_common()),
            # What testing alone would have let through: answers that pass the tests but can't be proved.
            "tested_first": sum(r.get("tests") in ("same", "differs") for r in first), "tested_final": sum(r.get("tests") in ("same", "differs") for r in last),
            "minutes": round(sum(r["model_seconds"] for r in rows) / 60, 1)}


def rate(hits, n):
    low, high = interval(hits, n)
    return f"{hits}/{n} ({hits / n:.0%}, 95% interval {low:.0%} to {high:.0%})" if n else "none"


def write(name):
    rows = read_run(name)
    if not rows:
        raise SystemExit(f"There is no run called {name}.")
    with (RUNS / name / "results.csv").open("w", encoding="utf-8", newline="") as file:
        out = csv.DictWriter(file, COLUMNS, extrasaction="ignore", lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    s, r = summarize(rows), rows[0]
    graded = "Tests graded this run. **Nothing in it was proved.**" if r["track"] == "code" else "Rattle graded this run."
    text = [f"# {name}", "", f"Model `{r['model']}`, track `{r['track']}`, documents `{r['docs']}`. {graded}", "",
            f"- First try: {rate(s['first'], s['n'])}", f"- After retries: {rate(s['final'], s['n'])}"]
    if r["track"] == "proof":
        text.append(f"- Final answers that pass tests, proved or not: {rate(s['tested_final'], s['n'])}")
    text += ["", "| Difficulty | First try | After retries | Tasks |", "|---|---|---|---|"]
    text += [f"| {level} | {a} | {b} | {n} |" for level, (a, b, n) in s["levels"].items() if n]
    text += ["", "| Why an attempt failed | Attempts |", "|---|---|"] + [f"| {k} | {v} |" for k, v in s["failures"].items()]
    (RUNS / name / "summary.md").write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    return s
