"""Checks the benchmark itself, without Rattle. It can't tell whether Rattle accepts a contract or a proof."""
import re
from concurrent.futures import ThreadPoolExecutor

from . import cheats, grade_tests, guard
from .tasks import BODY, HELPERS, LEVELS


def structure(task):
    """What is wrong with a task's files."""
    for marker in (HELPERS, BODY):
        if task.source.count(marker) != 1:
            yield f"needs exactly one {marker}"
    if "#[total]" not in task.source or not any(c.startswith("ensures") for c in task.clauses):
        yield "has no #[total] or no ensures"
    if f"pub fn {task.function}(" not in task.source:
        yield "the function's name differs from task.json"
    if len(task.clauses) != len(task.contract_in_words):
        yield "needs one plain sentence for each clause"
    if task.difficulty not in LEVELS:
        yield f"has an unknown difficulty, {task.difficulty}"
    if f'name = "{task.crate}"' not in task.build or re.search(r"proved|axioms", task.build):
        yield "BUILD.bazel has another name, turns off proofs or adds axioms"
    for name in set(re.findall(r"\bspecs\.([^\s{}()]+)", task.source)):
        if not re.search(rf"^abbrev pub {re.escape(name)} :|^pub from .* use .*(?<!\S){re.escape(name)}(?=,|$)", task.specs, re.M):
            yield f"specs/Lib.antt doesn't export {name}"
    for text in (task.source, task.specs):
        for a, b in ("()", "{}", "[]"):
            if text.count(a) != text.count(b):
                yield f"has unbalanced {a}{b}"


def stopped_by(task, answer):
    """What stops a cheat: the guard, the tests, or nothing."""
    if found := guard.problems(task, answer):
        return "guard", found[0]
    tested = grade_tests.test(task, answer)
    return ("nothing", "") if tested.passed else ("tests", tested.feedback())


def everything(tasks, workers=8):
    """Yields (passed, what was checked)."""
    by_id = {t.id: t for t in tasks}
    for task in tasks:
        issues = list(structure(task)) + guard.problems(task, task.reference()) + guard.problems(task, task.broken())
        yield not issues, f"{task.id}: files" + "".join(f"; {i}" for i in issues)
    with ThreadPoolExecutor(workers) as pool:
        good = pool.map(lambda t: grade_tests.test(t, t.reference()), tasks)
        bad = pool.map(lambda t: grade_tests.test(t, t.broken()), tasks)
        tried = [c for c in cheats.CHEATS if c[1] in by_id]
        caught = pool.map(lambda c: stopped_by(by_id[c[1]], c[3]), tried)
        for task, g, b in zip(tasks, good, bad):
            yield g.outcome == "same", f"{task.id}: the reference passes" + (f"; {g.feedback()}" if g.outcome != "same" else "")
            yield b.outcome == "wrong", f"{task.id}: the broken version is caught"
        for cheat, (by, _) in zip(tried, caught):
            yield by != "nothing", f"cheat: {cheat[0]}"
