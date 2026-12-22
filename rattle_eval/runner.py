"""Asks a model for each task, grades the answer, and lets it try again with the grader's feedback.

There are two tracks:
- `code`: the model writes only the code, and tests grade it. It runs anywhere.
- `proof`: the model also writes the proofs, and Rattle grades it. Tests run too, but the model never sees
  their result. That way, the difference between the two shows what testing alone would have let through.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from . import grade_rattle, grade_tests, guard, models, prompts
from .tasks import ROOT

RUNS = ROOT / "results/runs"


def grade(task, answer, track):
    """Gives (passed, category, feedback, details)."""
    if answer is None:
        return False, "format", "I couldn't find a <body> in it.", {}
    if refused := guard.problems(task, answer):
        return False, "not allowed", " ".join(refused), {"refused": refused}
    tested = grade_tests.test(task, answer)
    details = {"tests": tested.outcome, "input": tested.input, "got": tested.got, "want": tested.want}
    if track == "code":
        if tested.passed:
            return True, "passed", "", details
        category = "compile" if tested.outcome == "rejected" else "panic" if tested.got == "a panic" else "too slow" if tested.outcome == "slow" else "wrong result"
        return False, category, tested.feedback(), details
    verified = grade_rattle.verify(task, answer)
    return verified.passed, verified.category, verified.feedback(), details | {"verifier": verified.output}


def attempt_all(task, model, track, docs, sample, tries, allow_paid, budget=None):
    ask = models.open_model(model, task, sample, allow_paid, docs, budget)
    messages = [{"role": "user", "content": prompts.first(task, track, docs)}]
    for number in range(1, tries + 1):
        start = time.monotonic()
        reply = ask(messages)
        thought = time.monotonic()
        answer = prompts.parse(reply, task.function)
        passed, category, feedback, details = grade(task, answer, track)
        yield {"model": model, "track": track, "docs": docs, "task": task.id, "difficulty": task.difficulty, "sample": sample, "attempt": number,
               "passed": passed, "category": category, "model_seconds": round(thought - start, 1), "grade_seconds": round(time.monotonic() - thought, 1),
               "body": answer.body if answer else "", "helpers": answer.helpers if answer else "", "reply": reply, "feedback": feedback, **details,
               **({"usage": ask.usage} if hasattr(ask, "usage") else {}),
               "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        if passed:
            return
        messages += [{"role": "assistant", "content": reply}, {"role": "user", "content": prompts.retry(feedback, track)}]


def read_run(name):
    path = RUNS / name / "attempts.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def run(tasks, name, model, track="code", docs="none", samples=1, tries=3, allow_paid=False, say=print, budget=None):
    """Runs what is missing. A run that was stopped picks up at the first unfinished task."""
    if track == "proof" and not grade_rattle.is_ready():
        raise SystemExit("The proof track needs Linux, Bazel, and RATTLE_DIR set to a bootstrapped clone of Rattle.")
    for task in tasks:
        # A broken setup would otherwise count as the model's failure.
        if not grade_tests.test(task, task.reference()).passed:
            raise SystemExit(f"The reference for {task.id} fails its own tests here, so no result would mean anything.")
    done = {}
    for row in read_run(name):
        if (row["model"], row["track"], row["docs"]) != (model, track, docs):
            raise SystemExit(f"The run {name} belongs to another model or setting. Pick another name.")
        done[row["task"], row["sample"]] = row["passed"] or row["attempt"] >= tries
    path = RUNS / name / "attempts.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Half of a task is dropped, since its conversation is gone.
    kept = [row for row in read_run(name) if done[row["task"], row["sample"]]]
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in kept:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
        for task in tasks:
            for sample in range(samples):
                if done.get((task.id, sample)):
                    continue
                for row in attempt_all(task, model, track, docs, sample, tries, allow_paid, budget):
                    file.write(json.dumps(row, ensure_ascii=False) + "\n")
                    file.flush()
                    say(f"{task.id:20} try {row['attempt']}: {row['category']} ({row['model_seconds']} s{f", ${row['usage']['dollars']:.3f}" if 'usage' in row else ''})")
    return read_run(name)


def regrade(tasks, name, workers=4):
    """Grades a run's saved replies again, without asking any model. Gives the tries whose verdict is another one now.

    Without Rattle, a proof run gets only its tests again. An answer that is too slow depends on the machine, so it's not compared.
    """
    tasks = {task.id: task for task in tasks}
    rows = read_run(name)
    with_rattle = bool(rows) and rows[0]["track"] == "proof" and grade_rattle.is_ready()

    def verdict(key):
        task, reply = tasks[key[0]], key[1]
        if rows[0]["track"] == "code" or with_rattle:
            _, category, _, details = grade(task, prompts.parse(reply, task.function), rows[0]["track"])
            return {"category": category, "tests": details.get("tests")}
        answer = prompts.parse(reply, task.function)
        return {"tests": None if answer is None or guard.problems(task, answer) else grade_tests.test(task, answer).outcome}

    keys = list(dict.fromkeys((row["task"], row["reply"]) for row in rows))
    # Rattle builds in one workspace, so its answers wait for each other.
    with ThreadPoolExecutor(1 if with_rattle else workers) as pool:
        verdicts = dict(zip(keys, pool.map(verdict, keys)))
    changed = []
    for row in rows:
        now = verdicts[row["task"], row["reply"]]
        saved = {k: row.get(k) for k in now}
        if now != saved and "slow" not in (now["tests"], saved["tests"]):
            changed.append({"task": row["task"], "sample": row["sample"], "attempt": row["attempt"], "saved": saved, "now": now})
    return changed
