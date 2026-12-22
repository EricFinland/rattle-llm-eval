"""Builds an answer with Rattle, whose compiler checks the proofs. This is the only grader that proves anything.

It needs Linux, Bazel, and RATTLE_DIR set to a clone of the Rattle repository that has been bootstrapped.
The patterns below come from Rattle's documentation. They haven't been checked against real output yet.
"""
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .tasks import ROOT

# The first match wins, so a parse error is never counted as an open goal that it caused.
CATEGORIES = [
    ("setup", r"no such (package|target)|command not found|Server terminated|RATTLE_DIR"),
    ("syntax", r"\b(Parse|Layout)\b|expected an expression|unexpected token"),
    ("limit", r"ResourceLimit|step or memory limit|stopped at its own limit"),
    ("type", r"TypeMismatch|expected type|mismatched types|borrow|can't be dropped is lost|not in scope|\bScope\b|has no field"),
    ("proof error", r"does not follow|found no proof|KernelRejected|NotStructural|MissingCases|RewriteNoOccurrence"),
    ("open goal", r"(?m)^\s*goal\b|\bopen goals?\b"),
]


@dataclass(frozen=True)
class Verified:
    category: str
    output: str = ""

    @property
    def passed(self):
        return self.category == "verified"

    def feedback(self):
        return f"The Rattle compiler refused it ({self.category}):\n{self.output}"


def is_ready():
    root = os.environ.get("RATTLE_DIR")
    return bool(root and (Path(root) / "rattle/build/rattle").exists() and shutil.which("bazel"))


def classify(output):
    return next((name for name, pattern in CATEGORIES if re.search(pattern, output)), "other")


def write_crate(task, answer, folder):
    """Writes the crate afresh from the locked files, so nothing that an answer did before can stay."""
    shutil.rmtree(folder, ignore_errors=True)
    files = {"BUILD.bazel": task.build, "src/lib.rt": task.fill(answer), "specs/Lib.antt": task.specs,
             "proofs/Invariants.antt": answer.invariants, "proofs/Lib.antt": answer.proofs}
    for name, text in files.items():
        if text.strip():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(text.rstrip("\n") + "\n", encoding="utf-8", newline="\n")


def verify(task, answer, timeout=600):
    space = ROOT / "build/workspace"
    space.mkdir(parents=True, exist_ok=True)
    rattle = Path(os.environ["RATTLE_DIR"]).resolve() / "rattle"
    (space / "MODULE.bazel").write_text(f'bazel_dep(name = "rattle")\nlocal_path_override(module_name = "rattle", path = "{rattle.as_posix()}")\n', encoding="utf-8")
    shutil.copy(rattle / ".bazelversion", space)
    write_crate(task, answer, space / task.crate)
    try:
        run = subprocess.run(["bazel", "build", f"//{task.crate}"], cwd=space, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return Verified("timeout", f"No verdict after {timeout} seconds.")
    if run.returncode == 0:
        return Verified("verified")
    output = (run.stderr + run.stdout).strip()
    return Verified(classify(output), output[:6000])
