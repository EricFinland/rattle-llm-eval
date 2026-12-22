"""Proves every reference solution with Rattle, and checks that it refuses the broken version with the same proofs."""
import dataclasses
import json
import re
import time

from . import grade_rattle
from .tasks import ROOT

PATH = ROOT / "results/proofs.json"


def timed(task, answer):
    start = time.time()
    verdict = grade_rattle.verify(task, answer, timeout=1800)
    return verdict, round(time.time() - start, 1)


def still_open(output):
    """What Rattle couldn't prove about a broken version, or None if the proofs just didn't fit its code."""
    if not grade_rattle.is_about_meaning(output):
        return None
    goals = re.findall(r"^    goal (\S+), line \d+", output, re.M)
    steps = re.findall(r"^\s*\d+ \|\s+let (\S+) :", output, re.M)
    return ", ".join(goals or steps) or grade_rattle.ERROR.search(output)["message"]


def run(tasks, say=print):
    rows = []
    for task in tasks:
        answer = task.reference()
        good, seconds = timed(task, answer)
        bad, _ = timed(task, dataclasses.replace(answer, body=task.broken().body))
        rows.append({"task": task.id, "reference": good.category, "seconds": seconds, "broken": bad.category, "open": still_open(bad.output),
                     "proof_lines": sum(bool(line.strip()) for text in (answer.invariants, answer.proofs) for line in text.split("\n"))})
        say(f"{task.id:20} reference: {good.category} ({seconds} s)   broken: {bad.category}, {rows[-1]['open']}")
    return rows


def passed(row):
    return row["reference"] == "verified" and row["broken"] != "verified" and row["open"] is not None


def save(rows):
    PATH.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8", newline="\n")
    return PATH
