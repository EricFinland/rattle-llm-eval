"""The command line. Run `python -m rattle_eval --help`."""
import argparse
import os
import sys
from pathlib import Path

from . import check, contracts, cost, grade_rattle, models, mutate, paid, prompts, prove, report, rescue, runner, site, tasks


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m rattle_eval", description=__doc__.split(".")[0] + ".")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("check", "check the tasks, references and cheats"), ("mutate", "break every reference in small ways, and see what the contracts catch"), ("contracts", "check the contracts' text with AnTT, on right and wrong results"), ("prove", "prove every reference with Rattle, and check that it refuses the broken ones")):
        commands.add_parser(name, help=text).add_argument("tasks", nargs="*", help="parts of task names")
    go = commands.add_parser("run", help="ask a model")
    go.add_argument("tasks", nargs="*", help="parts of task names")
    go.add_argument("--model", required=True, help="ollama:NAME, claude:MODEL:EFFORT, command:LINE or scripted:broken,reference")
    go.add_argument("--name", required=True, help="the run's folder in results/runs")
    go.add_argument("--track", choices=["code", "proof"], default="code")
    go.add_argument("--docs", choices=list(prompts.DOCS), default="none", help="which of Rattle's documents the model gets")
    go.add_argument("--samples", type=int, default=1)
    go.add_argument("--tries", type=int, default=3)
    go.add_argument("--allow-paid", action="store_true", help="allow a model that may cost money")
    go.add_argument("--max-dollars", type=float, help="for claude: stop before a request that could pass this limit")
    go.add_argument("--input", dest="price_in", type=float, help="for claude: dollars for a million tokens that the model reads")
    go.add_argument("--output", dest="price_out", type=float, help="for claude: dollars for a million tokens that it writes")
    go.add_argument("--cached", dest="price_cached", type=float, help="for claude: dollars for a million tokens that it reads again from a cache")
    price = commands.add_parser("cost", help="estimate what a run on a paid model would cost")
    price.add_argument("tasks", nargs="*", help="parts of task names")
    price.add_argument("--input", dest="price_in", type=float, required=True, help="dollars for a million tokens that the model reads")
    price.add_argument("--output", dest="price_out", type=float, required=True, help="dollars for a million tokens that it writes")
    price.add_argument("--cached", dest="price_cached", type=float, help="dollars for a million tokens that it reads again from a cache")
    price.add_argument("--track", choices=["code", "proof"], default="proof")
    price.add_argument("--docs", choices=list(prompts.DOCS), default="full")
    price.add_argument("--samples", type=int, default=3)
    price.add_argument("--tries", type=int, default=3)
    commands.add_parser("regrade", help="grade a run's saved replies again, without its model").add_argument("name", nargs="*", help="every run, if none is given")
    commands.add_parser("report", help="summarize a run").add_argument("name")
    commands.add_parser("rescue", help="try other proofs on a proof run's answers that pass their tests").add_argument("name")
    commands.add_parser("site", help="rebuild docs/index.html from the results")
    args = parser.parse_args()

    if args.command == "check":
        results = list(check.everything(tasks.load(args.tasks)))
        for passed, text in results:
            if not passed:
                print(f"FAIL  {text}")
        failed = sum(not passed for passed, _ in results)
        print(f"{len(results)} checks, {failed} failed. Rattle itself was not run.")
        return bool(failed)
    if args.command == "mutate":
        chosen = tasks.load(args.tasks)
        rows = mutate.run(chosen)
        for s in mutate.summarize(chosen, rows):
            print(f"{s['task']:20} caught {s['caught']:3}  allowed {s['allowed']:2}  equivalent {s['equivalent']:2}  no answer in time {s['slow']:2}")
        if not args.tasks:
            print("Wrote", mutate.save(chosen, rows))
    if args.command == "contracts":
        if not (Path(os.environ.get("RATTLE_DIR", "/nowhere")) / "antt/target/release/antt").exists():
            raise SystemExit("Set RATTLE_DIR to a clone of Rattle where AnTT is built. The README has the commands.")
        results = contracts.run(tasks.load(args.tasks), os.environ["RATTLE_DIR"])
        for r in results:
            wrong = sum(name.startswith("wrong") for name in r["proved"])
            print(f"{r['task']:20} {'ok  ' if contracts.passed(r) else 'FAIL'} proved {len(r['proved']):3}, of which {wrong} refute a wrong result")
            for name, text in r["refused"] + r["unproved"] + [(name, "no verdict") for name in r["missing"]]:
                print(f"    {name}: {text}")
        if not args.tasks:
            print("Wrote", contracts.save(results))
        return not all(map(contracts.passed, results))
    if args.command in ("prove", "rescue"):
        if not grade_rattle.is_ready():
            raise SystemExit("This needs Linux, Bazel, and RATTLE_DIR set to a bootstrapped clone of Rattle. The README has the commands.")
    if args.command == "cost":
        options = {k: v for k, v in vars(args).items() if k not in ("command", "tasks")}
        print(cost.show(args.tasks, **options))
    if args.command == "regrade":
        failed = 0
        for name in args.name or sorted(p.name for p in runner.RUNS.iterdir() if not p.name.startswith("_")):
            changed = runner.regrade(tasks.load(), name)
            graded = "by tests and Rattle" if grade_rattle.is_ready() and "proof" in {r["track"] for r in runner.read_run(name)} else "by tests"
            print(f"{name:24} {len(runner.read_run(name))} tries graded again {graded}, {len(changed)} with another verdict")
            for row in changed:
                print("   ", row)
            failed += len(changed)
        return bool(failed)
    if args.command == "rescue":
        rescue.run(tasks.load(), args.name)
    if args.command == "prove":
        rows = prove.run(tasks.load(args.tasks))
        if not args.tasks:
            print("Wrote", prove.save(rows))
        return not all(map(prove.passed, rows))
    if args.command == "run":
        limits = (args.max_dollars, args.price_in, args.price_out)
        budget = None if None in limits else paid.Budget(*limits, args.price_cached)
        try:
            runner.run(tasks.load(args.tasks), args.name, args.model, args.track, args.docs, args.samples, args.tries, args.allow_paid, budget=budget)
        except models.NeedsConsent as problem:
            raise SystemExit(str(problem))
        except paid.LimitReached as problem:
            print(f"Stopped. {problem} The same command goes on from here, with a new limit.")
        if budget:
            print(f"Spent ${budget.spent:.2f} of ${budget.limit:.2f}.")
        if runner.read_run(args.name):
            report.write(args.name)
    if args.command == "report":
        print(report.write(args.name))
    if args.command == "site":
        print("Wrote", site.build())
    return 0


if __name__ == "__main__":
    sys.exit(main())
