"""Breaks each reference body in every small way, and asks whether the contract notices.

A contract is only as good as the wrong programs that it refuses. A mutant that computes something else but still
meets the contract shows a gap, or a freedom that the contract gives on purpose.
"""
import json
import re
from concurrent.futures import ThreadPoolExecutor

from . import grade_tests
from .tasks import ROOT, Answer

SWAPS = [(" < ", " <= "), (" < ", " > "), (" <= ", " < "), (" <= ", " >= "), (" == ", " != "), (" != ", " == "), (" + ", " - "), (" - ", " + "), (" * ", " + "), (" / ", " * "),
         (" % ", " / "), (" += ", " -= "), (" -= ", " += "), (" && ", " || "), (" || ", " && ")]
WORDS = {"true": ["false"], "false": ["true"], "Locked": ["Alarm"], "Unlocked": ["Locked"], "Alarm": ["Unlocked"], "None": ["Some(0)"]}


def mutants(body, parameters=()):
    """Every (line number, old line, new line)."""
    for n, line in enumerate(body.rstrip("\n").split("\n")):
        seen = {line}

        def make(start, end, new):
            changed = line[:start] + new + line[end:]
            if changed not in seen:
                seen.add(changed)
                yield n, line, changed
        for old, new in SWAPS:
            for m in re.finditer(re.escape(old), line):
                yield from make(*m.span(), new)
        for m in re.finditer(r"\b\d+\b", line):
            value = int(m.group())
            for other in {value + 1, max(value - 1, 0)}:
                yield from make(*m.span(), str(other))
        for m in re.finditer(r"\b(" + "|".join(WORDS) + r")\b", line):
            for new in WORDS[m.group()]:
                yield from make(*m.span(), new)
        code = line.strip()
        for other in parameters if code in parameters else ():
            yield from make(len(line) - len(line.lstrip()), len(line), other)
        if code.endswith(";") and not code.startswith("let "):
            yield from make(len(line) - len(line.lstrip()), len(line), "")


def study(task):
    lines = task.reference().body.rstrip("\n").split("\n")
    parameters = re.findall(r"(\w+): (?!&)", task.signature)
    for n, old, new in mutants(task.reference().body, parameters):
        yield {"task": task.id, "line": n, "old": old, "new": new}, Answer("\n".join(lines[:n] + [new] + lines[n + 1:]))


def run(tasks, workers=10):
    jobs = [(task, info, answer) for task in tasks for info, answer in study(task)]
    with ThreadPoolExecutor(workers) as pool:
        results = pool.map(lambda job: grade_tests.test(job[0], job[2]), jobs)
        return [info | {"outcome": r.outcome, "input": r.input, "got": r.got, "want": r.want} for (_, info, _), r in zip(jobs, results)]


def summarize(tasks, rows):
    out = []
    for task in tasks:
        mine = [r["outcome"] for r in rows if r["task"] == task.id]
        caught, allowed, same, slow = (mine.count(k) for k in ("wrong", "differs", "same", "slow"))
        out.append({"task": task.id, "caught": caught, "allowed": allowed, "equivalent": same, "slow": slow, "invalid": mine.count("rejected"),
                    "strength": caught / (caught + allowed) if caught + allowed else None})
    return out


def save(tasks, rows):
    path = ROOT / "results/mutants.json"
    path.parent.mkdir(exist_ok=True)
    data = {"summary": summarize(tasks, rows), "mutants": [r for r in rows if r["outcome"] != "rejected"]}
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return path
