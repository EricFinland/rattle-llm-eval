"""Tests an answer as ordinary Rust, against a hand-written Rust copy of the task's contract.

This is only testing. It's here to measure the gap between code that passes tests and code that can be proved.
"""
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .tasks import read

RUNTIME = read(Path(__file__).with_name("runtime.rs"))


@dataclass(frozen=True)
class Tested:
    # `same`: equals the reference everywhere. `differs`: another answer that the contract also allows.
    # `wrong`: breaks the contract. `slow`: no verdict, since it's stuck or too slow to test. `rejected`: isn't valid Rust.
    outcome: str
    input: str = ""
    got: str = ""
    want: str = ""
    errors: str = ""

    @property
    def passed(self):
        return self.outcome in ("same", "differs")

    def feedback(self):
        if self.outcome == "rejected":
            return "It doesn't compile:\n" + self.errors
        if self.outcome == "slow":
            return f"It is too slow, or it never ends. For the input {self.input} it gives {self.got}. A correct result is {self.want}."
        return f"It breaks the contract. For the input {self.input} it gives {self.got}. A correct result is {self.want}."


def as_rust(source):
    """Drops what Rust doesn't have: the clauses, `prove!` and Rattle's own attributes."""
    source = re.sub(r"^\s+(requires|ensures)\b.*\n", "", source, flags=re.M)
    source = re.sub(r"\bprove!\s*\{[^{}]*\};?", "", source)
    return source.replace('#![targets("x86_64-linux")]', "").replace("#[total]", "")


def program(task, answer):
    modules = "".join(f"\n#[allow(warnings)]\nmod {name} {{\n{as_rust(task.fill(it))}\n}}\n"
                      for name, it in (("reference", task.reference()), ("answer", answer)))
    return f"{read(task.reference_dir / 'oracle.rs')}\n{RUNTIME}\n{modules}"


def test(task, answer, timeout=60):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source, binary = Path(folder, "main.rs"), Path(folder, "main.exe")
        source.write_text(program(task, answer), encoding="utf-8")
        built = subprocess.run(["rustc", "--edition=2021", "-Awarnings", "-Copt-level=1", "-Coverflow-checks=on", "-Cdebuginfo=0", "-o", str(binary), str(source)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        if built.returncode:
            shown = [e for e in re.split(r"\n\n", built.stderr) if e.startswith("error")]
            if not shown or "toolchain" in shown[0]:
                raise RuntimeError(f"rustc itself doesn't work here, which says nothing about the answer:\n{built.stderr}")
            return Tested("rejected", errors="\n\n".join(shown).replace(str(source), "lib.rt")[:1500])
        try:
            run = subprocess.run([str(binary)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return Tested("slow", "some input", "no answer in time", "an answer")
    parts = run.stdout.rstrip("\n").split("\t")
    if len(parts) != 4 or parts[0] not in ("same", "differs", "wrong", "slow"):
        return Tested("wrong", "some input", "a crash", "an answer")
    return Tested(*parts)
