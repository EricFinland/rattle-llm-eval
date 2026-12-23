"""Sorts every refused proof try by what went wrong first, and writes the table in docs/MISTAKES.md.

It reads the first error that Rattle gave and the line that the error points at. One try has one kind, the first that fits.
"""
import collections
import csv
import re

from .runner import RUNS, read_run
from .tasks import ROOT, read

PATH = ROOT / "docs/MISTAKES.md"
START, END = "<!-- mistakes: written by `python -m rattle_eval site` -->\n", "<!-- end of mistakes -->"
KINDS = {
    "definitions": "Put AnTT definitions in the Rattle file",
    "notation": "Wrote AnTT notation in the program itself",
    "clause": "Wrote a contract or an invariant for a helper that Rattle can't read",
    "proof file": "Wrote something other than AnTT in a proof file",
    "types": "An ordinary type error, such as `&u32` for `u64`",
    "names": "Used a name that isn't there, often one from the contract",
    "result": "Assigned to `result`, or changed a variable without `mut`",
    "goals": "Readable code, but goals without a proof",
    "forbidden": "Used something that this benchmark forbids",
    "other": "Something else",
}
NOTATION = re.compile(r"\b(leb|ltb|get_elem\?|then|larger|length \w|pos \w)|[≤≥≡→∷×ℕℤ]|\.(now|old|new)\b|\bList\b")


def first_error(output):
    """The first error, the file it is in, and the line that it points at."""
    error = re.search(r"error[^\n]*", output)
    if not error:
        return "", "", ""
    place = re.search(r"--> (\S+?):\d+", output[error.end():])
    line = next((m.group(1).strip() for m in re.finditer(r"^ *\d+ *\|(.*)$", output[error.end():], re.M) if m.group(1).strip()), "")
    return error.group(), place.group(1) if place else "", line


def kind(row):
    if row["category"] == "not allowed":
        return "forbidden"
    if row["category"] == "open goal":
        return "goals"
    error, file, line = first_error(row.get("verifier") or "")
    if file.endswith(".antt"):
        return "proof file" if re.match("error: (this is neither a signature|expected|`;` cannot)", error) and "expected type" not in error else "other"
    if line.startswith("abbrev") or re.match(r"(from|unfoldable|data) ", line):
        return "definitions"
    if re.match(r"(requires|ensures|invariant|decreases)\b", line):
        return "clause"
    if "nothing named `result`" in error or "assigned twice" in error:
        return "result"
    if NOTATION.search(line):
        return "notation"
    if "nothing named" in error:
        return "names"
    if row["category"] == "type" and re.search(r"expected `.*found `", error):
        return "types"
    return "other"


def count():
    """For each model, how many tries failed in each way."""
    table = {}
    for folder in sorted(RUNS.glob("*")):
        rows = read_run(folder.name)
        if rows and rows[0]["track"] == "proof" and not folder.name.startswith("_"):
            name = re.sub(r"^\w+:|@.*$", "", rows[0]["model"])
            table[name] = collections.Counter(kind(row) for row in rows if not row["passed"])
    return table


def export():
    """Every try of every run in one file, docs/data/tries.csv."""
    path = ROOT / "docs/data/tries.csv"
    path.parent.mkdir(exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        out = csv.writer(file, lineterminator="\n")
        out.writerow(["run", "model", "track", "docs", "task", "difficulty", "sample", "try", "accepted", "category", "tests", "first_mistake"])
        for folder in sorted(RUNS.glob("*")):
            for row in [] if folder.name.startswith("_") else read_run(folder.name):
                mistake = kind(row) if row["track"] == "proof" and not row["passed"] else ""
                out.writerow([folder.name, *(row[k] for k in ("model", "track", "docs", "task", "difficulty", "sample", "attempt")),
                              str(row["passed"]).lower(), row["category"], row.get("tests") or "", mistake])


def build():
    table = count()
    total = sum(table.values(), collections.Counter())
    order = sorted((k for k in KINDS if k != "other" and total[k]), key=lambda k: -total[k]) + ["other"]
    rows = [f"| What went wrong first | All | {' | '.join(f'`{m}`' for m in table)} |", "|---|---|" + "---|" * len(table)]
    rows += [f"| {KINDS[k]} | {total[k]} | {' | '.join(str(c[k]) for c in table.values())} |" for k in order]
    rows += [f"| **Tries** | **{sum(total.values())}** | {' | '.join(f'**{sum(c.values())}**' for c in table.values())} |"]
    text = read(PATH)
    export()
    PATH.write_text(text[:text.index(START) + len(START)] + "\n".join(rows) + "\n" + text[text.index(END):], encoding="utf-8", newline="\n")
