"""Takes answers from a proof run that pass their tests, and swaps in other proofs for the model's own.

This tells code that Rattle can't be convinced of from a proof file that got in the way. It changes no score.
"""
import dataclasses
import json
import re

from . import grade_rattle, prompts, runner

ONE_LINE = """from RattleGenerated.Prelude use ThisTarget
mod proofs ⦃this_target : ThisTarget⦄ where

from Rattle.core.specs.Lemmas.Auto use {0}

pub ruleset default_tactic = ({0})
"""


def unused_helpers(answer):
    """Whether there are helper functions, and the body calls none of them. `xs.len()` is no call to a helper named `len`."""
    names = re.findall(r"\bfn\s+(\w+)", answer.helpers)
    return bool(names) and not any(re.search(rf"(?<![.\w]){name}\s*\(", answer.body) for name in names)


def swaps(answer):
    """The same code with other proofs, from the smallest change to the largest. The reference's proofs aren't among them, since they name its variables."""
    for tactic in ("auto", "with_elements"):
        yield f"default tactic ({tactic})", dataclasses.replace(answer, invariants="", proofs=ONE_LINE.format(tactic))
    if answer.invariants.strip():
        yield "default tactic (auto), with the model's invariants", dataclasses.replace(answer, proofs=ONE_LINE.format("auto"))
    if unused_helpers(answer):
        for tactic in ("auto", "with_elements"):
            yield f"default tactic ({tactic}), without the unused helpers", dataclasses.replace(answer, helpers="", invariants="", proofs=ONE_LINE.format(tactic))


def candidates(rows):
    """Every different answer that passes its tests but isn't proved, with the runs (task and sample) that gave it."""
    found = {}
    for row in rows:
        if row.get("tests") in ("same", "differs") and not row["passed"]:
            key = row["task"], row["reply"]
            found.setdefault(key, {"row": row, "samples": set()})["samples"].add(row["sample"])
    return list(found.values())


def run(tasks, name, say=print):
    tasks = {task.id: task for task in tasks}
    results = []
    for found in candidates(runner.read_run(name)):
        row = found["row"]
        task = tasks[row["task"]]
        tried = {}
        for swap, answer in swaps(prompts.parse(row["reply"], task.function)):
            verdict = grade_rattle.verify(task, answer)
            tried[swap] = {"category": verdict.category, "output": verdict.output[:1500]}
            if verdict.passed:
                break
        proved = next((swap for swap, result in tried.items() if result["category"] == "verified"), None)
        results.append({"task": task.id, "samples": sorted(found["samples"]), "attempt": row["attempt"], "category": row["category"],
                        "proved_with": proved, "tried": tried, "reply": row["reply"]})
        say(f"{task.id:20} sample {results[-1]['samples']} try {row['attempt']} ({row['category']}): {proved or 'still not proved: ' + ', '.join(r['category'] for r in tried.values())}")
    path = runner.RUNS / name / "rescue.json"
    path.write_text(json.dumps(results, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return results


def count(name):
    """How many of the run's final answers pass tests and are proved once the proofs are swapped. None if nobody tried."""
    path = runner.RUNS / name / "rescue.json"
    if not path.exists():
        return None
    last = {(row["task"], row["sample"]): row["reply"] for row in runner.read_run(name)}
    results = json.loads(path.read_text(encoding="utf-8"))
    final = [r for r in results for sample in r["samples"] if last[r["task"], sample] == r["reply"]]
    return {"tried": len(final), "proved": sum(r["proved_with"] is not None for r in final),
            "unused_helpers": sum("without" in (r["proved_with"] or "") for r in final)}
