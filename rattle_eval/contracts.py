"""Checks the text of the contracts with AnTT, the proof checker that Rattle uses. It doesn't need Rattle itself.

For each task it writes a small AnTT library that states each clause about plain values, following Rattle's documents.
Rattle's compiler would write its own statement, which may differ. Then it adds examples from the mutation study: the
contract has to hold for the right result, and to fail for a mutant's wrong one. This is how the AnTT text is compared
with its Rust copy. It proves nothing about any program.

It needs RATTLE_DIR, and AnTT built there with `cargo build --release -p antt` in the folder `antt`.
"""
import json
import os
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .tasks import ROOT, read

BASE = {"u8": "ℕ", "u32": "ℕ", "u64": "ℕ", "usize": "ℕ", "i32": "ℤ", "i64": "ℤ", "bool": "Bool", "State": "State", "Event": "Event"}
CONSTRUCTORS = {"State": ["Locked", "Unlocked", "Alarm"], "Event": ["Coin", "Push"]}
PER_TASK = 8
# Wrong results that no mutant gives, so that each part of these contracts has one that breaks it.
EXTRA = [
    {"task": task, "outcome": "wrong", "input": given, "want": want, "got": got}
    for task, given, want, got in (
        ("03_get_or_default", "([5, 6], 1, 9)", "6", "9"),
        ("03_get_or_default", "([5, 6], 2, 9)", "9", "6"),
        ("09_prefix_sums", "[2, 3]", "[2, 5]", "[2]"),
        ("09_prefix_sums", "[3, 2]", "[3, 5]", "[3, 2]"),
        ("09_prefix_sums", "[4, 1]", "[4, 5]", "[4, 5, 5]"),
        ("11_gcd", "(4, 6)", "2", "6"),
        ("11_gcd", "(6, 4)", "2", "6"),
        ("11_gcd", "(12, 18)", "6", "3"),
        ("14_insertion_sort", "[9, 7]", "[7, 9]", "[7, 7]"),
    )
]
PROOF = "first_of (omega, grind)"
REFUTATION = "grind"


def antt_type(rust):
    rust = rust.strip()
    if m := re.fullmatch(r"&(?:mut )?\[(.*)\]|Vec<(.*)>", rust):
        return f"List {atom(antt_type(m.group(1) or m.group(2)))}"
    if m := re.fullmatch(r"Option<(.*)>", rust):
        return f"Option {atom(antt_type(m.group(1)))}"
    if m := re.fullmatch(r"\((.*), (.*)\)", rust):
        return f"{antt_type(m.group(1))} × {antt_type(m.group(2))}"
    return BASE[rust]


def atom(text):
    return f"({text})" if " " in text else text


def signature(task):
    """The parameters as (name, Rust type), and the type of the result."""
    inside, result = re.fullmatch(r"pub fn \w+\((.*)\)(?: -> (.*))?", task.signature).groups()
    return [tuple(p.split(": ")) for p in inside.split(", ")], result


def parse_debug(text):
    """Reads a value as Rust's `{:?}` prints it. Text becomes its bytes, unless it names a variant."""
    text = re.sub(r"\bSome\(", "('Some', ", text)
    text = re.sub(r"\bNone\b", "('None',)", text).replace("true", "True").replace("false", "False")
    return eval(text, {"__builtins__": {}})  # Only this program's own output, never a model's.


def value(x, kind):
    """An AnTT term for a parsed value of an AnTT type."""
    if kind.startswith("List "):
        inner = kind[5:].removeprefix("(").removesuffix(")") if kind[5] == "(" else kind[5:]
        items = list(x.encode()) if isinstance(x, str) else x
        return "[ " + ", ".join(value(i, inner) for i in items) + " ]" if items else "[]"
    if kind.startswith("Option "):
        return "None" if x[0] == "None" else f"(Some {value(x[1], kind[7:])})"
    if " × " in kind:
        return "(" + ", ".join(value(i, k) for i, k in zip(x, kind.split(" × "))) + ")"
    if kind == "ℤ":
        return f"(pos {x})" if x >= 0 else f"(negsuc {-x - 1})"
    return str(x).lower() if kind == "Bool" else str(x)


def statement(task):
    """The task's clauses as AnTT definitions, and what an example has to fill in."""
    params, result = signature(task)
    inputs, output = [], None
    for name, kind in params:
        if kind.startswith("&mut"):
            inputs.append((f"{name}-old", antt_type(kind)))
            output = (f"{name}-new", antt_type(kind))
        else:
            inputs.append((name + ("-now" if kind.startswith("&") else ""), antt_type(kind)))
    output = output or ("result", antt_type(result))
    definitions, names = [], {"requires": [], "ensures": []}
    for n, clause in enumerate(task.clauses):
        kind, text = re.fullmatch(r"(requires|ensures)[^{]*\{ (.*) \}", clause).groups()
        text = re.sub(r"\b(\w+)\.(now|old|new)\b", r"\1-\2", text)
        binders = inputs + ([output] if kind == "ensures" else [])
        names[kind].append(f"clause_{n}")
        definitions.append(f"abbrev pub clause_{n} : " + " → ".join(f"({x} : {t})" for x, t in binders) + f" → Type 0\n"
                           f"clause_{n} {' '.join(x for x, _ in binders)} = {text}\n")
    return "\n".join(definitions), inputs, output, names


def permutation(old, new):
    """A proof that one list is a permutation of another, by swapping neighbors. Equal elements keep their order."""
    if not old:
        return "Perm.nil"
    if old[0] == new[0]:
        return f"Perm.cons _ ({permutation(old[1:], new[1:])})"
    at = old.index(new[0])
    moved = old[:at - 1] + [old[at], old[at - 1]] + old[at + 1:]
    swap = "Perm.swap _ _ _"
    for _ in range(at - 1):
        swap = f"Perm.cons _ ({swap})"
    return f"Perm.trans ({swap}) ({permutation(moved, new)})"


def every_run(name, xs):
    """A proof about every run of a list, with one clause for each start and count, and one for all that lie beyond."""
    def numbers(last, rest):
        return ["zero" if n == 0 else "(suc " * n + "zero" + ")" * n for n in range(last + 1)] + ["(suc " * (last + 1) + rest + ")" * (last + 1)]
    return "\n".join(f"{name} {start} {count} = {PROOF}" for s, start in enumerate(numbers(len(xs), "s")) for count in numbers(max(len(xs) - s, 0), "c"))


def hint(task, name, clause, given, result, wanted):
    """The proof of an example that AnTT's tactics don't find alone, or None. `clause` is None for a refutation."""
    wrong = clause is None
    if task.crate == "binary_search" and wrong:
        xs, key = given
        return f"h1 refl {xs.index(key)} refl" if result[0] == "None" else f"grind (h0 {result[1]} refl)"
    if task.crate == "majority" and wrong:
        return f"grind (h1 refl {wanted[1]})" if result[0] == "None" else f"grind (h0 {result[1]} refl)"
    if task.crate == "gcd" and not wrong:
        a, b = given
        return f"(gcd-dvd_left {a} {b}, gcd-dvd_right {a} {b}, λ c p q. dvd-gcd c {a} {b} p q)"
    if task.crate == "gcd" and wrong and all(x % result == 0 for x in given):
        divides = f"{name.replace('wrong', 'right')}-clause_0"
        return f"grind (h0.2 {wanted} {divides}.0 {divides}.1)"
    if task.crate == "insertion_sort" and clause == 1:
        return permutation(given[0], result)
    if task.crate == "insertion_sort" and wrong:
        for i, x in enumerate(result):
            for j, y in enumerate(result[i + 1:], i + 1):
                if x > y:
                    return f"grind (h0 {i} {j} {x} {y} omega refl refl)"
        lost = next(x for x in given[0] if x not in result)
        proof = "not-mem-nil m"  # The lost element is none of those that are left.
        for _ in result:
            proof = f"Or.elim ⊥_prop (eq-or-mem_of_mem-cons m) (λ e. grind) λ m. {proof}"
        found = "mem-cons_self"
        for x in reversed(given[0][:given[0].index(lost)]):
            found = f"(mem-cons_of_mem {x} {found})"
        return f"(λ (m : Mem {lost} {value(result, 'List ℕ')}). {proof}) (Perm.subset h1 {lost} {found})"
    if task.crate == "max_subarray":
        xs = given[0]
        runs = [(sum(xs[s:s + c]), s, c) for s in range(len(xs) + 1) for c in range(len(xs) - s + 1)]
        total, start, count = max(runs, key=lambda run: run[0])
        if clause == 2:
            return f"({start}, {count}, refl)"
        if wrong and result < total:
            return f"grind (h0 {start} {count})"
        if wrong:
            return f"grind ({name.replace('wrong', 'right')}-clause_1 h1.0 h1.1, h1.2)"
    return None


def examples(task, mutants, inputs, output, names):
    """(name, AnTT text) for right and wrong results, from inputs that broke a mutant."""
    seen, out = set(), []
    opened = {"run_length": "unfolding native.List.replicate\n", "gcd": "unfolding native.Gcd.gcd\n"}.get(task.crate, "")

    def add(name, statement, given=None, clause=None, result=None, wanted=None, binders=""):
        proof = hint(task, name, clause, given, result, wanted) if given else None
        body = f"{name} = {binders}{proof or (REFUTATION if binders else PROOF)}"
        if task.crate == "max_subarray" and clause == 1:
            body = every_run(name, given[0])
        out.append((name, f"{name} : {statement}\n{opened if given else ''}{body}\n"))

    mutants = [*mutants, *(m for m in EXTRA if m not in mutants)]
    # A panic gives no wrong result to refute, so those inputs come last.
    for m in sorted((m for m in mutants if m["task"] == task.id and m["outcome"] == "wrong"), key=lambda m: m["got"] == "a panic"):
        if m["input"] in seen or (len(seen) >= PER_TASK and m not in EXTRA):
            continue
        seen.add(m["input"])
        given = parse_debug(m["input"])
        given = given if len(inputs) > 1 else (given,)
        args = " ".join(value(x, t) for x, (_, t) in zip(given, inputs))
        n, wanted = len(seen), parse_debug(m["want"])
        for name in names["requires"]:
            add(f"input_{n}-{name}", f"{name} {args}")
        for name in names["ensures"]:
            add(f"right_{n}-{name}", f"{name} {args} {value(wanted, output[1])}", given, int(name.split("_")[1]), wanted, wanted)
        if m["got"] == "a panic":
            continue
        got = parse_debug(m["got"])
        parts = [f"{name} {args} {value(got, output[1])}" for name in names["ensures"]]
        add(f"wrong_{n}", " → ".join([*parts, "⊥"]), given, None, got, wanted, f"λ {' '.join(f'h{i}' for i in range(len(parts)))}. ")
    return out


def exports(prelude):
    """The names that Rattle's own prelude gives to clauses."""
    text = re.sub(r"--.*", "", prelude)
    names = [n.split(" as ")[-1].strip() for block in re.findall(r"pub from \S+ use\s+((?:[^,\n]+,\s*)*[^,\n]+)\n", text) for n in block.split(",")]
    return names + re.findall(r"^abbrev pub (\S+) :", text, re.M)


def imports(text, names):
    words = set(re.findall(r"[^\s(),{}λ.]+", text))
    if "[ " in text or "[]" in text:
        words |= {"[]", "∷"}  # What `[ a, b ]` stands for.
    return sorted(n for n in names if n.strip("◌") in words)


def write(task, folder, mutants, rattle):
    """Writes the task's AnTT project, and gives the names of its examples."""
    generated = rattle / "rattle/logic/generated"
    project = json.loads(read(generated / "antt-project.json"))
    mounts = {name: (generated / path).resolve() for name, path in project["mounts"].items()} | {"RattleGenerated": generated}

    def library(name, path, text):
        (path / "src").mkdir(parents=True, exist_ok=True)
        relative = {k: os.path.relpath(v, path) for k, v in mounts.items() if v != path}
        (path / "antt-project.json").write_text(json.dumps({"name": name, "mounts": relative, "native-extensions": project["native-extensions"]}, indent=1), encoding="utf-8")
        (path / "src/Lib.antt").write_text(text, encoding="utf-8", newline="\n")

    header = ""
    if task.types:
        kinds = re.findall(r"pub enum (\w+)", task.types)
        library(f"{task.crate}-types", folder / "types", "\n".join(f"pub data {k} : Type 0 where\n" + "".join(f"  {c} : {k}\n" for c in CONSTRUCTORS[k]) for k in kinds))
        mounts[f"Rattle.{task.crate}.types"] = folder / "types"
        header += f"from Rattle.{task.crate}.types use " + ", ".join(sorted(x for k in kinds for x in [k, *CONSTRUCTORS[k]])) + "\n"
    if task.specs:
        library(f"{task.crate}-specs", folder / "specs", task.specs)
        mounts[f"Rattle.{task.crate}.specs"] = folder / "specs"
        header += f"use Rattle.{task.crate}.specs as specs\n"
    clauses, inputs, output, wanted = statement(task)
    cases = examples(task, mutants, inputs, output, wanted)
    proofs = [text for _, text in cases]
    used = imports("\n".join([clauses, *proofs]), exports(read(generated / "src/Prelude.antt")))
    header += f"from RattleGenerated.Prelude use {', '.join(used)}\n"
    if any("Perm." in text for text in proofs):
        header += "use std.List.Perm\nuse std.Logic.Or\nfrom std.HLevel use ⊥_prop\n"
        header += "from std.List use Mem, eq-or-mem_of_mem-cons, mem-cons_of_mem, mem-cons_self, not-mem-nil\n"
    if any("dvd-gcd" in text for text in proofs):
        header += "from native.Gcd use dvd-gcd, gcd-dvd_left, gcd-dvd_right\n"
    if any("zero" in text for text in proofs):
        header += "from Prim.Native.Nat use suc, zero\n"
    if any("negsuc" in text for text in proofs):
        header += "from RattleIntegers.Integer use negsuc\n"
    library(task.crate, folder / "main", "\n".join([header, clauses, *proofs]))
    return {name for name, _ in cases}


def report(antt, file):
    """AnTT's own report on one file: its verdict and each declaration's."""
    # Each run has a cache of its own, so nothing is taken on trust from an earlier one.
    env = os.environ | {"ANTT_CACHE_DIR": str(file.parents[4] / "cache")}
    ran = subprocess.run([str(antt), "report", str(file)], env=env, capture_output=True, text=True, encoding="utf-8", timeout=600)
    try:
        return json.loads(ran.stdout)
    except ValueError:
        return {"verdict": "no-report", "declarations": [], "stopped": {"message": (ran.stderr or ran.stdout).strip()[:500]}}


def messages(answer):
    """What AnTT refused, as (declaration, first line of the message)."""
    out = [(d["name"], (d.get("errors") or [{"message": d["status"]}])[0]["message"].split("\n")[0]) for d in answer["declarations"] if d["status"] != "admitted"]
    if answer.get("stopped"):
        out.append(("the file", answer["stopped"].get("message", str(answer["stopped"])).split("\n")[0]))
    return out


def examine(task, folder, mutants, rattle):
    """One task's result: whether its text is accepted, and which examples AnTT could prove."""
    antt = rattle / "antt/target/release/antt"
    names = write(task, folder, mutants, rattle)
    refused = []
    if task.specs:
        refused += [("specs: " + name, text) for name, text in messages(report(antt, folder / "specs/src/Lib.antt"))]
    answer = report(antt, folder / "main/src/Lib.antt")
    problems = messages(answer)
    proved = {d["name"] for d in answer["declarations"] if d["status"] == "admitted"} & names
    return {
        "task": task.id,
        "refused": refused + [p for p in problems if p[0] not in names],
        "proved": sorted(proved),
        "unproved": [p for p in problems if p[0] in names],
        "missing": sorted(names - proved - {p[0] for p in problems}),
    }


def run(chosen, rattle):
    mutants = json.loads(read(ROOT / "results/mutants.json"))["mutants"]

    def one(task):
        return examine(task, Path(folder).resolve() / "tasks" / task.crate, mutants, Path(rattle).resolve())
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(max_workers=6) as pool:
        # The first task fills the cache with Rattle's libraries, which the others then share.
        return [one(chosen[0]), *pool.map(one, chosen[1:])]


def passed(result):
    return not (result["refused"] or result["unproved"] or result["missing"])


def save(results):
    file = ROOT / "results/contracts.json"
    about = "What AnTT alone says of the contracts' text. No program was verified."
    file.write_text(json.dumps({"about": about, "rattle_commit": read(ROOT / "RATTLE_COMMIT").strip(), "tasks": results}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return file
