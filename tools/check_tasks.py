"""Checks the tasks without Rattle: their structure, and the reference bodies as Rust.

It can't tell whether Rattle accepts a contract or a proof. Only a build on Linux with Rattle can.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYS = {"id", "crate", "function", "difficulty", "proof_skills", "banned_methods", "contract_gaps", "verified_with_rattle"}


def read(path):
    return path.read_text(encoding="utf-8")


def problems(task):
    info = json.loads(read(task / "task.json"))
    source = read(task / "src/lib.rt")
    if set(info) != KEYS:
        yield f"task.json has the wrong keys: {set(info) ^ KEYS}"
    if info["id"] != task.name:
        yield "the id differs from the folder's name"
    for marker in ("// {{HELPERS}}", "// {{BODY}}"):
        if source.count(marker) != 1:
            yield f"needs exactly one {marker}"
    if "#[total]" not in source or "ensures" not in source:
        yield "has no #[total] or no ensures"
    if f"pub fn {info['function']}(" not in source:
        yield "the function's name differs from task.json"
    build = read(task / "BUILD.bazel")
    if f'name = "{info["crate"]}"' not in build or re.search(r"proved|axioms", build):
        yield "BUILD.bazel has another name, or turns off proofs or adds axioms"
    specs = task / "specs/Lib.antt"
    spec_text = read(specs) if specs.exists() else ""
    for name in set(re.findall(r"\bspecs\.([^\s{}()]+)", source)):
        shown = re.search(rf"^abbrev pub {re.escape(name)} :|^pub from .* use .*(?<!\S){re.escape(name)}(?=,|$)", spec_text, re.M)
        if not shown:
            yield f"specs/Lib.antt doesn't export {name}"
    for text in (source, spec_text):
        for a, b in ("()", "{}", "[]"):
            if text.count(a) != text.count(b):
                yield f"unbalanced {a}{b}"
    for name in ("body.rt", "broken.rt"):
        if not (ROOT / "reference" / task.name / name).exists():
            yield f"has no reference/{name}"


def as_rust(task, body):
    """Puts a body into the task's file, and drops what Rust doesn't have."""
    source = read(task / "src/lib.rt").replace("// {{BODY}}", body).replace("// {{HELPERS}}", "")
    source = re.sub(r"^\s+(requires|ensures)\b.*\n", "", source, flags=re.M)
    return source.replace('#![targets("x86_64-linux")]', "").replace("#[total]", "")


def main():
    tasks = sorted(p for p in (ROOT / "tasks").iterdir() if p.is_dir())
    found = [(t.name, p) for t in tasks for p in problems(t)]
    for name, problem in found:
        print(f"{name}: {problem}")
    if found:
        return 1

    program = [read(ROOT / "reference/oracles.rs")]
    calls = []
    for i, task in enumerate(tasks):
        crate = json.loads(read(task / "task.json"))["crate"]
        for kind in ("body", "broken"):
            text = as_rust(task, read(ROOT / "reference" / task.name / f"{kind}.rt"))
            program.append(f"#[allow(dead_code)]\nmod {kind}_{i} {{\n{text}\n}}")
            calls.append(f'println!("{task.name} {kind} {{}}", std::panic::catch_unwind(|| {crate}!({kind}_{i})).unwrap_or(false));')
    program.append("fn main() {\nstd::panic::set_hook(Box::new(|_| {}));\n" + "\n".join(calls) + "\n}\n")

    with tempfile.TemporaryDirectory() as folder:
        source, binary = pathlib.Path(folder, "check.rs"), pathlib.Path(folder, "check.exe")
        source.write_text("\n".join(program), encoding="utf-8")
        subprocess.run(["rustc", "--edition=2021", "-Awarnings", "-Copt-level=1", "-Coverflow-checks=on", "-o", binary, source], check=True)
        output = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=60).stdout

    wrong = 0
    for line in output.splitlines():
        name, kind, passed = line.split()
        good = (passed == "true") == (kind == "body")
        wrong += not good
        print(f"{'ok  ' if good else 'FAIL'} {name:20} {'reference passes' if kind == 'body' else 'broken version is caught'}{'' if good else ': no'}")
    print(f"{len(tasks)} tasks, {len(calls)} bodies, {wrong} wrong. Rattle itself was not run.")
    return 1 if wrong or len(output.splitlines()) != len(calls) else 0


if __name__ == "__main__":
    sys.exit(main())
