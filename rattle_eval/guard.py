"""Refuses answers that could fake a pass, before anything compiles them.

The contract is locked, so what is left are tricks that change what it means or what is checked. This is a list
of known tricks, not a sandbox: run untrusted models in a virtual machine.
"""
import re

PAIRS = {")": "(", "]": "[", "}": "{"}
# Names that the signatures and contracts rely on. An answer that declares one could change their meaning.
RESERVED = "Option Some None Vec State Event Result Ok Err Clone Copy Drop specs types contracts u8 u32 u64 usize i32 i64 bool".split()
FORBIDDEN = [
    (r"#!\s*\[", "changes the crate's settings"),
    (r"#\s*\[(?!\s*(total|derive\s*\((\s*(Clone|Copy|Drop)\s*,?)*\))\s*\])", "uses an attribute other than #[total] and #[derive]"),
    (r"\bghost\b", "uses `ghost`, which can rebind the names in the contract"),
    (r"\bunsafe\b", "uses `unsafe`"),
    (r"\bextern\b", "declares foreign code, whose contract would be an axiom"),
    (r"\b(mod|use|type|static|trait|impl)\b", "declares a module, import, alias, static, trait or impl"),
    (r"\b(std|core|alloc|crate|self|super)\s*::(?!\s*mem\b)", "reaches outside of its own function"),
    (r"\b(?!prove\b)[A-Za-z_]\w*\s*!\s*[\(\[{]", "calls a macro other than `prove!`"),
    (rf"\b(struct|enum|fn|const)\s+({'|'.join(RESERVED)})\b", "declares a name that the contract relies on"),
    (r"\{\{", "contains a template marker"),
    (r"\baxiom\b", "declares an axiom"),
]
FORBIDDEN_PROOF = [
    (r"(?<!\S)axiom(?!\S)", "declares an axiom"),
    (r"(?<![\w?])\?\w*", "leaves a hole"),
]


def strip(text):
    """The code without comments and literals, and what is wrong with them."""
    out, i = [], 0
    while i < len(text):
        two = text[i:i + 2]
        if two == "//":
            i = (text.find("\n", i) + 1 or len(text) + 1) - 1
        elif two == "/*":
            depth, i = 1, i + 2
            while depth and i < len(text):
                step = {"/*": 1, "*/": -1}.get(text[i:i + 2], 0)
                depth += step
                i += 2 if step else 1
            if depth:
                return "".join(out), "leaves a comment open, which could swallow the contract"
            out.append(" ")
        elif raw := re.compile(r'\b(r|br|cr)#*"').match(text, i):
            return "".join(out), f"uses a raw string, {raw.group()}, which this check can't read"
        elif text[i] == '"':
            end = re.compile(r'"(\\.|[^"\\])*"', re.S).match(text, i)
            if not end:
                return "".join(out), "leaves a string open, which could swallow the contract"
            out.append('""')
            i = end.end()
        elif text[i] == "'" and (end := re.compile(r"'(\\.[^']*|[^'\\])'").match(text, i)):
            out.append("' '")
            i = end.end()
        else:
            out.append(text[i])
            i += 1
    return "".join(out), None


def balanced(code):
    stack = []
    for c in code:
        if c in "([{":
            stack.append(c)
        elif c in PAIRS and (not stack or stack.pop() != PAIRS[c]):
            return False
    return not stack


def problems(task, answer):
    """Why this answer can't count. An empty list means that it may be graded."""
    found = []
    # In a contract, `specs.sum` is the task's own definition. It could only be a method call if the answer itself declared a `specs`.
    parts = strip(answer.helpers)[0] + "\n" + strip(answer.body)[0]
    own = r"(?<!\bspecs)" if not re.search(r"\bspecs\b(?!\.\w)", parts) else ""
    for name, text in (("helper code", answer.helpers), ("body", answer.body)):
        code, issue = strip(text)
        if issue:
            found.append(f"The {name} {issue}.")
            continue
        if not balanced(code):
            found.append(f"The {name} closes a bracket that it didn't open, or leaves one open.")
        found += [f"The {name} {why}." for pattern, why in FORBIDDEN if re.search(pattern, code)]
        for method in task.banned_methods:
            # Without a call too, since a method can be passed around as a value.
            if re.search(rf"({own}\.|::)\s*{method}\b", code):
                found.append(f"The {name} uses `{method}` from the library, which already solves this task.")
    for name, text in (("invariants", answer.invariants), ("proof", answer.proofs)):
        # A line comment can start inside of a block comment, so with block comments nothing is skipped.
        code = text if "{-" in text else re.sub(r"--.*", "", text)
        found += [f"The {name} file {why}." for pattern, why in FORBIDDEN_PROOF if re.search(pattern, code)]
    if not answer.body.strip():
        found.append("The body is empty.")
    return found
