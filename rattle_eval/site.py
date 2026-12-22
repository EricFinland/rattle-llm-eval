"""Builds docs/index.html, one page that holds the tasks, the mutation study, the cheats and every run."""
import json

from . import check, cheats, prove, report, rescue, runner
from .tasks import ROOT, load, read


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
        "verified": sum(map(prove.passed, json.loads(read(prove.PATH)))),
    }


def build():
    data = json.dumps(collect(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    page = read(ROOT / "rattle_eval/site.html").replace("/*DATA*/null", data)
    path = ROOT / "docs/index.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text(page, encoding="utf-8", newline="\n")
    return path
