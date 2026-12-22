"""Reads the tasks, and puts an answer into a task's locked file."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVELS = ["easy", "medium", "hard", "boss"]
HELPERS, BODY = "// {{HELPERS}}", "// {{BODY}}"


@dataclass(frozen=True)
class Answer:
    """What a model may write. Everything else in a crate is locked."""
    body: str
    helpers: str = ""
    invariants: str = ""
    proofs: str = ""


@dataclass(frozen=True)
class Task:
    id: str
    crate: str
    function: str
    difficulty: str
    proof_skills: list
    banned_methods: list
    contract_gaps: list
    contract_in_words: list
    verified_with_rattle: bool
    source: str = field(repr=False)
    specs: str = field(repr=False)
    build: str = field(repr=False)

    @property
    def reference_dir(self):
        return ROOT / "reference" / self.id

    def reference(self):
        """The solution, with its proofs."""
        proofs = [self.reference_dir / "proofs" / name for name in ("Invariants.antt", "Lib.antt")]
        invariants, lib = (read(path) if path.exists() else "" for path in proofs)
        return Answer(body=read(self.reference_dir / "body.rt"), invariants=invariants, proofs=lib)

    def broken(self):
        return Answer(body=read(self.reference_dir / "broken.rt"))

    @property
    def clauses(self):
        return [line.strip() for line in self.source.split("\n") if re.match(r"\s+(requires|ensures)\b", line)]

    @property
    def summary(self):
        return " ".join(line[3:].strip() for line in self.source.split("\n") if line.startswith("///"))

    @property
    def signature(self):
        return re.search(r"^pub fn .*$", self.source, re.M).group()

    @property
    def types(self):
        """The enums that the task declares, if any."""
        return self.source.split("\n", 1)[1].split(HELPERS)[0].strip()

    def fill(self, answer):
        body = "\n    ".join(answer.body.strip("\n").split("\n"))
        return self.source.replace(HELPERS, answer.helpers.strip()).replace(BODY, body)


def read(path):
    return path.read_text(encoding="utf-8")


def load(names=()):
    """All tasks in order, or those whose id contains one of the names."""
    found = []
    for folder in sorted((ROOT / "tasks").iterdir()):
        if not (folder / "task.json").exists() or (names and not any(n in folder.name for n in names)):
            continue
        specs = folder / "specs/Lib.antt"
        found.append(Task(**json.loads(read(folder / "task.json")), source=read(folder / "src/lib.rt"),
                          specs=read(specs) if specs.exists() else "", build=read(folder / "BUILD.bazel")))
    return found
