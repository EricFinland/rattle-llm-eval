"""What a model is told, and how its answer is read."""
import os
import re
from pathlib import Path

from .tasks import Answer, read

NOTATION = """How to read a contract:
- `requires` is what every caller promises. `ensures` is what you have to guarantee. `result` is the return value.
- `xs.now` is the list that a `&` slice holds. For a `&mut` slice, `xs.old` is the list before the call and `xs.new` the list after it.
- Numbers in a contract are mathematical, so they never overflow. `≡` means equal, `×` means "and", `→` means "implies", `↔` means "exactly when".
- Functions are applied without parentheses, so `length xs.now` is the length of the slice. `(v : ℕ) → P` means that P holds for every number v."""

RULES = """Rules:
- The function must always end and must never panic. An overflow, a division by zero and an index out of bounds are all failures.
- Use plain code: `let`, `if`, `match`, `while`, `for x in xs`, arithmetic, indexing, `xs.len()`, and `Vec::new()` with `push`.
- No macros, no `use`, no `unsafe`, no iterator chains, and no library function that already solves the task{banned}.
- You can't change the signature or the contract. You write only the text between the function's braces, and helper functions if you need them."""

CODE_FORMAT = """Answer with the function's body in this form, and nothing else:
<body>
the code between the function's braces, without the signature
</body>
If you need helper functions, put them before it, inside of <helpers> and </helpers>."""

PROOF_FORMAT = """Answer in this form, and nothing else. Leave out a part that you don't need.
<helpers>
helper functions, with contracts of their own
</helpers>
<body>
the code between the function's braces, without the signature
</body>
<invariants>
the whole file proofs/Invariants.antt
</invariants>
<proofs>
the whole file proofs/Lib.antt
</proofs>"""

DOCS = {"none": [], "skills": ["skills/rattle/SKILL.md", "skills/antt/SKILL.md"],
        "full": ["rattle/docs/GUIDE.md", "skills/rattle/SKILL.md", "skills/antt/SKILL.md", "skills/rattle/references/errors.md", "skills/rattle/references/lemmas.md"]}


def documents(choice):
    if not DOCS[choice]:
        return ""
    root = Path(os.environ["RATTLE_DIR"])
    return "".join(f'<document name="{name}">\n{read(root / name)}\n</document>\n\n' for name in DOCS[choice])


def first(task, track, docs="none"):
    banned = f" (here: {', '.join(task.banned_methods)})" if task.banned_methods else ""
    goal = ("Write the body of this function so that it meets its contract." if track == "code" else
            "Write the body of this function, and the proofs that make the Rattle compiler accept its contract.")
    specs = f"\nThe contract uses these definitions, from specs/Lib.antt:\n```\n{task.specs.strip()}\n```\n" if task.specs else ""
    source = task.source.replace("// {{HELPERS}}\n\n", "").replace("// {{BODY}}", "// your code")
    return f"""{documents(docs)}{goal} The language is Rattle, which looks like Rust. Its contracts are written in AnTT, a proof assistant.

```
{source.strip()}
```
{specs}
{NOTATION}

{RULES.format(banned=banned)}

{CODE_FORMAT if track == 'code' else PROOF_FORMAT}"""


def retry(feedback, track):
    return f"That answer was refused.\n\n{feedback}\n\nFix it. {CODE_FORMAT if track == 'code' else PROOF_FORMAT}"


# What the answer's form says in place of each part. Some models copy it, and it isn't an answer.
FILLER = {line for line in PROOF_FORMAT.split("\n") if re.match(r"(helper functions|the code|the whole file)\b", line)}


def _unfence(text):
    """Drops a code fence around the text, if there is one, and copied filler."""
    text = "\n".join(line for line in text.split("\n") if re.sub(r"^(//|--)\s*", "", line.strip()) not in FILLER)
    fenced = re.search(r"```[^\n]*\n(.*?)(```|\Z)", text, re.S)
    return (fenced.group(1) if fenced else text).strip("\n")


def _split_function(code, function):
    """Some models repeat the whole function. Gives what is before it, and its body."""
    start = re.search(rf"(#\[total\]\s*)?(pub\s+)?fn\s+{function}\s*\(", code)
    if not start:
        return "", code
    # The body is the last brace that opens at the top level, since clauses have braces too.
    depth, opened, bodies = 0, 0, []
    for i in range(start.end(), len(code)):
        if code[i] == "{":
            opened = i if depth == 0 else opened
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                bodies.append(code[opened + 1:i])
                rest = code[i + 1:].lstrip()
                if not re.match(r"(requires|ensures|\{)", rest):
                    break
    before = re.sub(r"^\s*(///|#!\[).*\n?", "", code[:start.start()], flags=re.M)
    return before.strip(), (bodies[-1].strip("\n") if bodies else code)


def parse(text, function):
    """The answer in a model's reply, or None if there is none."""
    parts = {name: _unfence(m.group(1)) for name in ("helpers", "body", "invariants", "proofs")
             if (m := re.search(rf"<{name}>(.*?)(</{name}>|\Z)", text, re.S | re.I))}
    if "body" not in parts:
        # Some models use code fences in place of the tags, and write the part's name on the first line.
        rest = re.sub(r"<(helpers|invariants|proofs)>.*?</\1>", "", text, flags=re.S | re.I)
        for code in re.findall(r"```[^\n]*\n(.*?)(?:```|\Z)", rest, re.S):
            code = re.sub(r"^\s*</?\w+>\s*$", "", code, flags=re.M).strip("\n")
            label = re.match(r"\s*(helpers|body)[ \t]*(\n|\Z)", code)
            parts.setdefault(label.group(1) if label else "body", code[label.end():] if label else code)
    if not parts.get("body", "").strip():
        return None
    before, parts["body"] = _split_function(parts["body"], function)
    if before and not parts.get("helpers"):
        parts["helpers"] = before
    lines = parts["body"].split("\n")
    indent = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    parts["body"] = "\n".join(l[indent:].rstrip() for l in lines).strip("\n")
    return Answer(**parts)
