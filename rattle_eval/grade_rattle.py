"""Builds an answer with Rattle, whose compiler checks the proofs. This is the only grader that proves anything.

It needs Linux, Bazel, and RATTLE_DIR set to a clone of the Rattle repository that has been bootstrapped.
The categories come from what the compiler really printed for 41 wrong answers.
"""
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

ERROR = re.compile(r"^error: (?P<message>.*)(?:\n\s*--> (?P<file>\S+?):\d)?", re.M)
LIMIT = re.compile(r"stopped at its own limit|step or memory limit|ResourceLimit")
# "expected an expression" or "expected `)`", but not "expected `u32`, found `bool`" or "expected type `A`, but this has type `B`".
SYNTAX = re.compile(r"expected (?!`[\w&(\[*!][^`]*`, found |type `|a type, but )|no token starts|antt text of several lines|reserved word|unexpected|never closed")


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


def clean(output):
    """The compiler's own words, without the lines of Bazel around them, which name folders on this machine."""
    blocks = re.findall(r"^error: .*?^found \d+ errors?$", output, re.M | re.S)
    return "\n\n".join(dict.fromkeys(blocks)) if blocks else output


def classify(output):
    """Names what went wrong first, since a proof file that doesn't parse also leaves goals open."""
    first = ERROR.search(output)
    if not first:
        return "setup"
    message, file = first["message"], first["file"] or ""
    if "has goals that" in message:
        return "open goal"
    if LIMIT.search(output):
        return "limit"
    if file.endswith(".antt"):
        return "proof error"
    return "syntax" if SYNTAX.match(message) else "type"


def is_about_meaning(output):
    """Whether a refusal says that a fact is missing. Otherwise the proofs just didn't fit the code."""
    return bool(re.search(r"has goals that|the goal does not follow|the goal fails", output))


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
    # Bazel is slow on a mounted Windows drive, so the workspace is in the home folder.
    space = Path(os.environ.get("RATTLE_WORKSPACE") or Path.home() / ".cache/rattle-llm-eval/workspace")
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
    output = clean((run.stderr + run.stdout).strip())
    return Verified(classify(output), output[:8000])
