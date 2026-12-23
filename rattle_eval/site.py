"""Builds docs/index.html, one page that holds the tasks, the mutation study, the cheats and every run."""
import json

from . import art, check, cheats, mistakes, prove, report, rescue, runner
from .tasks import ROOT, load, read


# Real answers that the page shows. Each is a run, a task, a sample, and the first try to show.
EXHIBITS = [
    ("llama3-code", "01_midpoint", 1, 1, "The bug that moves", "The task: the number halfway between `a` and `b`, rounded down, with no overflow. llama3 got three tries, and each time it was told which input failed. It fixed the overflow and broke the rounding, then swapped the two sides and subtracted the wrong way around."),
    ("llama3-proof", "02_clamp", 0, 3, "The right answer, next to a false promise", "The last line is a correct `clamp`. Above it is a helper that nobody calls, which promises that every `x` is in range. Rattle refuses the whole file, and it's right to. Without the helper, it proves the `clamp`."),
    ("qwen2.5vl-7b-proof", "12_binary_search", 0, 3, "A binary search that nobody can vouch for", "It passed 20,000 inputs. But a proof needs an invariant: what is true each time the loop starts. Here, that the key can't be outside of `low..high`. The model never wrote it down, so Rattle can't accept the code, and can't say that it's wrong either."),
]


def exhibit(run, task, sample, start, title, text):
    rows = [r for r in runner.read_run(run) if (r["task"], r["sample"]) == (task, sample) and r["attempt"] >= start]
    return {"task": task, "track": rows[0]["track"], "title": title, "text": text,
            "tries": [{k: r[k] for k in ("body", "helpers", "tests", "input", "got", "want")} for r in rows]}


def collect():
    tasks = load()
    by_id = {t.id: t for t in tasks}
    study = json.loads(read(ROOT / "results/mutants.json"))
    runs = []
    for folder in sorted(runner.RUNS.glob("*")) if runner.RUNS.exists() else []:
        rows = runner.read_run(folder.name)
        if folder.name.startswith("_") or not rows:
            continue
        # For each task, how each sample ended: the attempts it used, the last verdict, and whether it passes tests.
        path = {}
        for row in rows:
            path.setdefault(row["task"], {})[row["sample"]] = [row["attempt"], row["passed"], row["category"], row.get("tests") in ("same", "differs")]
        runs.append({"name": folder.name, "model": rows[0]["model"], "track": rows[0]["track"], **report.summarize(rows), "rescued": rescue.count(folder.name), "path": {k: list(v.values()) for k, v in path.items()}})
    return {
        "tasks": [{"id": t.id, "fn": t.function, "level": t.difficulty, "summary": t.summary, "types": t.types, "signature": t.signature, "clauses": t.clauses,
                   "words": t.contract_in_words, "specs": t.specs, "body": t.reference().body.rstrip("\n"), "proof": "\n".join(x for x in (t.reference().invariants, t.reference().proofs) if x), "skills": t.proof_skills, "gaps": t.contract_gaps} for t in tasks],
        "mutants": study["mutants"],
        "cheats": [{"name": name, "task": by_id[task].function, "how": how, "by": by, "why": why, "code": "\n".join(x for x in (a.helpers, a.body, a.proofs) if x)}
                   for name, task, how, a in cheats.CHEATS for by, why in [check.stopped_by(by_id[task], a)]],
        "runs": runs,
        "exhibits": [exhibit(*it) for it in EXHIBITS],
        "verified": sum(map(prove.passed, json.loads(read(prove.PATH)))),
    }


def build():
    data = json.dumps(collect(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = read(ROOT / "rattle_eval/site.html").replace("<!--SNAKE-->", read(ROOT / "rattle_eval/snake.svg").strip()).replace("/*DATA*/null", data)
    path = ROOT / "docs/index.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(page, encoding="utf-8", newline="\n")
    art.build()
    mistakes.build()
    return path
