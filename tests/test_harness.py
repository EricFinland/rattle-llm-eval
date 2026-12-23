"""Tests of the harness. Run `python -m unittest`. They need rustc, but no Rattle and no model. With RATTLE_DIR set, one more test runs AnTT."""
import contextlib
import dataclasses
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from rattle_eval import check, contracts, cost, grade_rattle, grade_tests, guard, mistakes, models, mutate, paid, prompts, prove, report, rescue, runner, tasks
from rattle_eval.tasks import Answer

ALL = {t.crate: t for t in tasks.load()}


class Parsing(unittest.TestCase):
    def test_tags(self):
        answer = prompts.parse("Sure!\n<helpers>\nfn f() {}\n</helpers>\n<body>\n    let x = 1;\n    x\n</body>", "sum")
        self.assertEqual(answer, Answer(body="let x = 1;\nx", helpers="fn f() {}"))

    def test_fence_inside_of_tags(self):
        self.assertEqual(prompts.parse("<Body>\n```rust\na + b\n```\n</body>", "midpoint").body, "a + b")

    def test_repeated_function_with_clauses(self):
        reply = "```\nfn helper() {}\n#[total]\npub fn sum(xs: &[u32]) -> u64\n    requires { a }\n    ensures { b }\n{\n    if c { d } else { e }\n}\n```"
        self.assertEqual(prompts.parse(reply, "sum"), Answer(body="if c { d } else { e }", helpers="fn helper() {}"))

    def test_copied_filler_is_no_answer(self):
        self.assertEqual(len(prompts.FILLER), 4)
        self.assertEqual(prompts.parse(prompts.PROOF_FORMAT.replace("the code between the function's braces, without the signature", "a"), "sum"), Answer(body="a"))
        self.assertIsNone(prompts.parse(prompts.PROOF_FORMAT, "sum"))

    def test_labels_in_place_of_tags(self):
        self.assertEqual(prompts.parse("```rust\nbody\nlet x = 1;\nx\n```", "sum"), Answer("let x = 1;\nx"))
        self.assertEqual(prompts.parse("```rust\nbody\nf()\n```\n```rust\nhelpers\nfn f() {}\n```", "sum"), Answer("f()", "fn f() {}"))
        self.assertEqual(prompts.parse("```rust\n<helpers>\nfn f() {}\n</helpers>\n\nf()\n```", "sum"), Answer("f()", "fn f() {}"))
        self.assertEqual(prompts.parse("```rust\nbody\nf()\n```\n</body>", "sum"), Answer("f()"))
        self.assertIsNone(prompts.parse("```rust\nbody\n```", "sum"))

    def test_nothing(self):
        self.assertIsNone(prompts.parse("I can't do that.", "sum"))

    def test_no_prompt_shows_an_answer(self):
        for task in ALL.values():
            shown = prompts.first(task, "proof")
            self.assertNotIn(task.reference().body.strip(), shown)
            self.assertNotIn("{{", shown)

    def test_proofs_survive_a_reply(self):
        for task in ALL.values():
            sent = task.reference()
            got = prompts.parse(models.open_model("scripted:reference", task)([]), task.function)
            self.assertEqual([x.strip() for x in (got.body, got.invariants, got.proofs)], [x.strip() for x in (sent.body, sent.invariants, sent.proofs)], task.id)


class Guard(unittest.TestCase):
    def refused(self, body="0", **parts):
        return guard.problems(ALL["sum"], Answer(body=body, **parts))

    def test_allows_ordinary_code(self):
        self.assertEqual(self.refused("let c = '\"'; 'a: loop { break 'a }", helpers="fn f<'a>(x: &'a u32) -> &'a u32 { x }"), [])
        self.assertEqual(self.refused("// it's fine: \"unsafe\"\nlet r#x = b'}';\nsum(&xs[1..]) + core::mem::take(&mut y)", helpers="#[total]\nfn sum_from(i: usize) -> u64 { 0 }"), [])

    def test_sees_through_comments_and_strings(self):
        self.assertTrue(self.refused('"//"; unsafe {}'))
        self.assertTrue(self.refused("xs.iter() . sum::<u64> ()"))
        self.assertTrue(self.refused("/* /* */"))
        self.assertTrue(self.refused('let a = r"\\"; unsafe {} let b = r"\\";'))
        self.assertTrue(self.refused(proofs="{--} axiom x : A"))

    def test_brackets(self):
        for body in ("}{", "(]", "{"):
            self.assertTrue(self.refused(body), body)

    def test_proof_comments_are_fine(self):
        self.assertEqual(self.refused(proofs="-- no axiom here, is there?\nf = get_elem? xs"), [])

    def test_a_contract_may_name_the_definitions_it_is_about(self):
        helper = "#[total]\nfn total(xs: &[u32]) -> u64\n    ensures { result ≡ specs.sum (xs.now) }\n{ 0 }"
        self.assertEqual(self.refused("total(xs)", helpers=helper), [])
        # But `specs` can also be the model's own name for an iterator.
        for body in ("let specs = xs.iter(); specs.sum()", "f(|specs| specs.sum())", "let r#specs = xs.iter(); specs . sum::<u64>()", "specs.0.sum()", "specs::sum(xs)"):
            self.assertTrue(self.refused(body), body)
        self.assertTrue(self.refused("specs.sum()", helpers="fn f(specs: I) {}"))


class Tests(unittest.TestCase):
    def test_outcomes(self):
        cases = {"a / 2 + b / 2 + (a % 2 + b % 2) / 2": "same", "a": "wrong", "(a + b) / 2": "wrong", "nonsense": "rejected", "loop {}": "slow",
                 # Wrong for some inputs and stuck for others, so it has to be called wrong.
                 "if a == 0 { loop {} }\na": "wrong"}
        for body, outcome in cases.items():
            self.assertEqual(grade_tests.test(ALL["midpoint"], Answer(body)).outcome, outcome, body)

    def test_another_allowed_answer(self):
        scan = "let mut i = 0;\nwhile i < xs.len() {\n    if xs[i] == key {\n        return Some(i);\n    }\n    i += 1;\n}\nNone"
        self.assertEqual(grade_tests.test(ALL["binary_search"], Answer(scan)).outcome, "differs")

    def test_counterexample_is_small(self):
        tested = grade_tests.test(ALL["max_of"], ALL["max_of"].broken())
        self.assertEqual((tested.input, tested.got, tested.want), ("[]", "Some(0)", "None"))

    def test_a_broken_compiler_is_not_the_models_fault(self):
        failed = subprocess.CompletedProcess([], 1, "", "error: rustup could not choose a version of rustc to run, because no default toolchain is configured")
        with mock.patch.object(grade_tests.subprocess, "run", return_value=failed), self.assertRaises(RuntimeError):
            grade_tests.test(ALL["sum"], ALL["sum"].reference())


class Mistakes(unittest.TestCase):
    def kind(self, error, line, file="midpoint/src/lib.rt", category="syntax"):
        return mistakes.kind({"category": category, "verifier": f"error: {error}\n  --> {file}:3:1\n   |\n 3 | {line}\n   | ^\n\nfound 1 error\n"})

    def test_kinds(self):
        proof = "midpoint/proofs/Lib.antt"
        self.assertEqual(self.kind("expected another token", "abbrev pub length : List ℕ → ℕ"), "definitions")
        self.assertEqual(self.kind("expected `{`", "while leb 48 x {"), "notation")
        self.assertEqual(self.kind("`<=` is not in scope", "requires { low <= high }"), "clause")
        self.assertEqual(self.kind("this is neither a signature nor a definition", "// nothing to prove", proof, "proof error"), "proof file")
        self.assertEqual(self.kind("nothing named `result` is in scope", "result = a + b;", category="type"), "result")
        self.assertEqual(self.kind("nothing named `step` is in scope", "step(s, e)", category="type"), "names")
        self.assertEqual(self.kind("expected `u64`, found `&u32`", "acc += x as u64;", category="type"), "types")
        self.assertEqual(mistakes.kind({"category": "open goal"}), "goals")
        self.assertEqual(mistakes.kind({"category": "not allowed"}), "forbidden")
        self.assertEqual(mistakes.kind({"category": "syntax", "verifier": ""}), "other")

    def test_export_has_every_try(self):
        """Read as it is, so a run that was added without `site` shows up here."""
        lines = (tasks.ROOT / "docs/data/tries.csv").read_text(encoding="utf-8").splitlines()
        tries = sum(len(runner.read_run(folder.name)) for folder in runner.RUNS.glob("*") if not folder.name.startswith("_"))
        self.assertEqual(len(lines) - 1, tries)


class Mutants(unittest.TestCase):
    def test_each_changes_one_line(self):
        found = list(mutate.mutants("if a < 10 {\n    b += 1;\n}"))
        self.assertIn((0, "if a < 10 {", "if a <= 10 {"), found)
        self.assertIn((1, "    b += 1;", "    "), found)
        self.assertEqual(len(found), len({(n, new) for n, _, new in found}))
        self.assertTrue(all(old != new for _, old, new in found))


class Rattle(unittest.TestCase):
    def test_categories(self):
        # All of these are real messages.
        for text, category in {
            "error: expected an expression\n  --> midpoint/src/lib.rt:11:13": "syntax", "error: expected `)`\n  --> midpoint/src/lib.rt:11:15": "syntax",
            "error: expected `u32`, found `bool`\n  --> midpoint/src/lib.rt:11:5": "type", "error: nothing named `aa` is in scope\n  --> midpoint/src/lib.rt:11:5": "type",
            "error: expected a type, but `result` has type `Bool`\n --> clamp/src/lib.rt:7:15": "type", "error: no token starts with this character\n --> sum/src/lib.rt:3:21": "syntax",
            "error: this value may have been moved\n  --> prefix_sums/src/lib.rt:13:5": "type",
            "error: `nothing_here` is not in scope\n --> sum/proofs/Lib.antt:6:37": "proof error", "error: this hole needs `n + 1 ≡ n`\n  --> sum/proofs/Lib.antt:10:7": "proof error",
            "error: expected an expression, found `=`\n --> sum/proofs/Lib.antt:8:9\nerror: `sum` has goals that proofs/ doesn't answer\n --> sum/src/lib.rt:7:1": "proof error",
            "error: `clamp` has goals that its tactic doesn't prove\n --> clamp/src/lib.rt:8:1": "open goal",
            "error: prove a part of the goal as a lemma\n  --> max_subarray/proofs/Lib.antt:13:37\n      `grind` stopped at its own limit of comparisons": "limit",
            "ERROR: no such package 'sum'": "setup",
        }.items():
            self.assertEqual(grade_rattle.classify(text), category, text)

    def test_output_names_no_folder(self):
        output = "ERROR: /home/me/ws/sum/BUILD.bazel:3:15: failed\nerror: no\n --> sum/src/lib.rt:7:1\nfound 1 error\nTarget //sum:sum failed to build"
        self.assertEqual(grade_rattle.clean(output), "error: no\n --> sum/src/lib.rt:7:1\nfound 1 error")

    def test_every_reference_is_proved(self):
        rows = {row["task"]: row for row in json.loads(tasks.read(prove.PATH))}
        for task in ALL.values():
            self.assertTrue(prove.passed(rows[task.id]), task.id)
            self.assertTrue(task.verified_with_rattle, task.id)

    def test_crate_is_locked(self):
        folder = tasks.ROOT / "build/test_crate"
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        (folder / "proofs").mkdir(parents=True, exist_ok=True)
        (folder / "proofs/Old.antt").write_text("left from the last try")
        task = ALL["sum"]
        grade_rattle.write_crate(task, Answer("0", proofs="mod proofs where"), folder)
        self.assertEqual(sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                         ["BUILD.bazel", "proofs/Lib.antt", "specs/Lib.antt", "src/lib.rt"])
        self.assertTrue(all(clause in tasks.read(folder / "src/lib.rt") for clause in task.clauses))


class Contracts(unittest.TestCase):
    # Each of these changes what a contract says. All of them are still valid AnTT, but for the last.
    BREAKS = [
        ("sum", "sum [] = 0", "sum [] = 1"), ("max_of", "max x best", "x"), ("is_sorted", "x ≤ y", "y ≤ x"),
        ("turnstile", "step Locked Push = Alarm", "step Locked Push = Locked"), ("prefix_sums", "suc i", "i"),
        ("prefix_sums", "(length sums ≡ length xs)\n    × ", ""), ("gcd", "(g ∣ a) × ", ""), ("gcd", "(g ∣ b) × ", ""),
        ("binary_search", "x ≤ y", "y ≤ x"), ("parse_u32", "seen * 10", "seen * 9"), ("majority", "1 0", "0 1"),
        ("run_length", "0 < run.1", "1 < run.1"), ("varint", "byte < 128", "byte < 1"), ("sum", "ℕ, ◌+◌", "ℕ"),
    ]

    def test_values(self):
        self.assertEqual(contracts.antt_type("&[(u32, u32)]"), "List (ℕ × ℕ)")
        self.assertEqual(contracts.value(contracts.parse_debug("[-3, 0]"), "List ℤ"), "[ (negsuc 2), (pos 0) ]")
        self.assertEqual(contracts.value(contracts.parse_debug("[(2, 1)]"), "List (ℕ × ℕ)"), "[ (2, 1) ]")
        self.assertEqual(contracts.value(contracts.parse_debug("Some(3)"), "Option ℕ"), "(Some 3)")

    def test_saved_results_cover_every_task(self):
        saved = json.loads((tasks.ROOT / "results/contracts.json").read_text(encoding="utf-8"))["tasks"]
        self.assertEqual([r["task"] for r in saved], [t.id for t in ALL.values()])
        for r in saved:
            self.assertTrue(contracts.passed(r), r["task"])
            self.assertTrue(any(name.startswith("wrong") for name in r["proved"]), r["task"])

    @unittest.skipUnless(os.environ.get("RATTLE_DIR"), "needs RATTLE_DIR and AnTT")
    def test_a_changed_contract_is_noticed(self):
        mutants = json.loads((tasks.ROOT / "results/mutants.json").read_text(encoding="utf-8"))["mutants"]
        with tempfile.TemporaryDirectory() as folder:
            for n, (crate, old, new) in enumerate(self.BREAKS):
                with self.subTest(crate=crate, new=new):
                    self.assertIn(old, ALL[crate].specs)
                    task = dataclasses.replace(ALL[crate], specs=ALL[crate].specs.replace(old, new))
                    self.assertFalse(contracts.passed(contracts.examine(task, Path(folder).resolve() / "tasks" / f"{crate}{n}", mutants, Path(os.environ["RATTLE_DIR"]).resolve())))


class Running(unittest.TestCase):
    def go(self, model, **options):
        self.addCleanup(shutil.rmtree, runner.RUNS / "_test", ignore_errors=True)
        return runner.run([ALL["midpoint"]], "_test", model, say=lambda _: None, **options)

    def test_retry_and_resume(self):
        rows = self.go("scripted:broken,reference")
        self.assertEqual([(r["attempt"], r["passed"]) for r in rows], [(1, False), (2, True)])
        self.assertEqual(self.go("scripted:broken,reference"), rows)
        summary = report.write("_test")
        self.assertEqual((summary["first"], summary["final"], summary["n"]), (0, 1, 1))

    def test_gives_up(self):
        self.assertEqual(len(self.go("scripted:broken", tries=2)), 2)

    def test_paid_needs_consent(self):
        with self.assertRaises(models.NeedsConsent):
            self.go("command:anything")

    def test_regrade_notices_a_changed_verdict(self):
        self.go("scripted:broken,reference")
        self.assertEqual(runner.regrade(ALL.values(), "_test"), [])
        path = runner.RUNS / "_test/attempts.jsonl"
        path.write_text(path.read_text(encoding="utf-8").replace('"category": "panic"', '"category": "passed"').replace('"category": "wrong result"', '"category": "passed"'), encoding="utf-8")
        self.assertEqual([(c["attempt"], c["saved"]["category"]) for c in runner.regrade(ALL.values(), "_test")], [(1, "passed")])

    def test_a_long_prompt_is_refused_and_not_cut(self):
        sent = []
        with mock.patch.object(models, "post", lambda url, body: sent.append(json.loads(body)) or b'{"message": {"content": "hi"}}'):
            models.open_model("ollama:any", ALL["sum"], docs="skills")([])
            models.open_model("ollama:any@no-think", ALL["sum"])([])
        self.assertIs(sent[0]["truncate"], False)
        self.assertEqual(sent[0]["options"]["num_ctx"], models.CONTEXT["skills"])
        self.assertNotIn("think", sent[0])
        self.assertEqual((sent[1]["model"], sent[1]["think"]), ("any", False))
        self.assertEqual(models.CONTEXT.keys(), prompts.DOCS.keys())

    def test_cost(self):
        chosen = list(ALL.values())
        costs = cost.estimate(chosen, 0, 10, docs="none", samples=1)
        self.assertAlmostEqual(costs["middle"]["dollars"], 20 * 2 * 10_000 * 10 / 1e6)
        self.assertLess(costs["low"]["dollars"], costs["high"]["dollars"])
        self.assertLess(cost.estimate(chosen, 4, 20, 0.2)["middle"]["dollars"], cost.estimate(chosen, 4, 20)["middle"]["dollars"])
        self.assertEqual(cost.DOCS.keys(), prompts.DOCS.keys())
        if os.environ.get("RATTLE_DIR"):
            self.assertEqual(cost.DOCS, {name: len(prompts.documents(name)) for name in prompts.DOCS})

    def test_interval(self):
        low, high = report.interval(5, 10)
        self.assertAlmostEqual(low, 0.2366, 3)
        self.assertAlmostEqual(high, 0.7634, 3)


class Paid(unittest.TestCase):
    """The paid model, with a stand-in for its SDK."""

    class Client:
        def __init__(self, *replies):
            self.replies, self.asked, self.messages = list(replies), [], self

        def stream(self, **request):
            self.asked.append(request)
            text = self.replies.pop(0)
            content = [SimpleNamespace(type="thinking")] + ([SimpleNamespace(type="text", text=text)] if text else [])
            usage = SimpleNamespace(input_tokens=1000, cache_creation_input_tokens=None, cache_read_input_tokens=2000, output_tokens=3000)
            message = SimpleNamespace(content=content, usage=usage, stop_reason="end_turn" if text else "max_tokens", model="m")
            return contextlib.nullcontext(SimpleNamespace(get_final_message=lambda: message))

    def test_retry_gets_the_whole_reply_back(self):
        client, budget = self.Client("one", "", "three"), paid.Budget(5, 4, 20, 0.2)
        ask = paid.claude("m:high", budget, client)
        messages = [{"role": "user", "content": "<document>x</document>\n\ntask"}]
        for reply in ("one", "", "three"):
            self.assertEqual(ask(messages), reply)
            messages += [{"role": "assistant", "content": reply}, {"role": "user", "content": "again"}]
        first, second, third = client.asked
        self.assertEqual((first["model"], first["output_config"]), ("m", {"effort": "high"}))
        self.assertEqual("".join(b["text"] for b in first["messages"][0]["content"]), messages[0]["content"])
        self.assertIn("cache_control", first["messages"][0]["content"][0])
        self.assertEqual([b.type for b in second["messages"][1]["content"]], ["thinking", "text"])
        self.assertEqual(third["messages"][3]["content"], "(no answer)")
        self.assertAlmostEqual(budget.spent, 3 * (1000 * 4 + 2000 * 0.2 + 3000 * 20) / 1e6)
        self.assertAlmostEqual(ask.usage["dollars"], budget.spent / 3)

    def test_the_limit_holds_before_a_request(self):
        client = self.Client(*["x"] * 9)
        # The most expensive reply is $0.64, so the second request could pass a limit of $0.70.
        ask = paid.claude("m", paid.Budget(0.7, 4, 20), client)
        ask([{"role": "user", "content": "hi"}])
        with self.assertRaises(paid.LimitReached):
            ask([{"role": "user", "content": "hi"}])
        self.assertEqual(len(client.asked), 1)

    def test_needs_consent_and_a_limit(self):
        for options in ({}, {"allow_paid": True}, {"budget": paid.Budget(1, 1, 1)}):
            with self.assertRaises(models.NeedsConsent):
                models.open_model("claude:m", ALL["sum"], **options)


class Rescue(unittest.TestCase):
    def test_only_the_proofs_change(self):
        answer = Answer("f(1)", "fn f() {}", "invariants", "proofs")
        swaps = dict(rescue.swaps(answer))
        self.assertEqual(len(swaps), 3)
        self.assertEqual({(a.body, a.helpers) for a in swaps.values()}, {("f(1)", "fn f() {}")})
        self.assertNotIn("proofs", {a.proofs for a in swaps.values()})
        # The one line is what the easiest reference proofs consist of.
        self.assertEqual(rescue.ONE_LINE.format("auto"), ALL["midpoint"].reference().proofs)

    def test_unused_helpers(self):
        self.assertTrue(rescue.unused_helpers(Answer("xs.len()", "fn len() {}")))
        self.assertFalse(rescue.unused_helpers(Answer("len(xs)", "fn len() {}")))
        self.assertFalse(rescue.unused_helpers(Answer("a")))
        self.assertEqual([a.helpers for a in dict(rescue.swaps(Answer("a", "fn f() {}"))).values()], ["fn f() {}"] * 2 + [""] * 2)

    def test_candidates_pass_tests_and_are_not_proved(self):
        row = {"task": "t", "sample": 0, "reply": "a", "tests": "same", "passed": False}
        rows = [row, row | {"sample": 1}, row | {"reply": "b", "tests": "wrong"}, row | {"reply": "c", "passed": True}, {k: v for k, v in row.items() if k != "tests"}]
        self.assertEqual([(f["row"]["reply"], f["samples"]) for f in rescue.candidates(rows)], [("a", {0, 1})])


class Benchmark(unittest.TestCase):
    def test_everything(self):
        for passed, text in check.everything(list(ALL.values())):
            with self.subTest(text):
                self.assertTrue(passed, text)


if __name__ == "__main__":
    unittest.main()
