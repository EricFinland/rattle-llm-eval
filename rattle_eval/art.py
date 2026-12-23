"""Draws the results for the README: a chart with one dot for each final answer, and the table of all runs."""
import re
from html import escape

from . import report, runner
from .tasks import ROOT, load, read

FONT = "font-family=\"ui-monospace,'Cascadia Mono',Menlo,Consolas,monospace\""
TESTED = ("same", "differs")
START, END = "<!-- runs: written by `python -m rattle_eval site` -->", "<!-- end of runs -->"


def runs():
    """Every run with its rows, without the harness's own test runs."""
    folders = sorted(runner.RUNS.glob("*")) if runner.RUNS.exists() else []
    return [(f.name, rows) for f in folders if not f.name.startswith("_") and (rows := runner.read_run(f.name))]


def finals(rows):
    """The last try of each task and sample."""
    return {(r["task"], r["sample"]): r for r in rows}


def label(model):
    return re.sub(r"^\w+:", "", model)


def chart(tasks, proof_runs):
    """An SVG with a column for each task and a row for each sample. It has its own background, so it fits light and dark pages."""
    left, step, top, line = 232, 50, 178, 34
    ends = [(name, rows[0]["model"], finals(rows)) for name, rows in proof_runs]
    answers = [r for _, _, last in ends for r in last.values()]
    tested, proved = sum(r["tests"] in TESTED for r in answers if "tests" in r), sum(r["passed"] for r in answers)
    title = f"{len(answers)} final answers. {tested} pass every test. {proved} {'is' if proved == 1 else 'are'} proved."
    out, y = [], top
    for _, model, last in ends:
        samples = sorted({s for _, s in last})
        name, _, mode = label(model).partition("@")
        middle = y + line * (len(samples) - 1) / 2 + 6
        out.append(f'<text x="48" y="{middle:.0f}" fill="#f4effc" font-size="19" font-weight="700">{escape(name)}</text>')
        if mode:
            out.append(f'<text x="48" y="{middle + 22:.0f}" fill="#cfc6e6" font-size="15">{escape(mode)}</text>')
        for sample in samples:
            for i, task in enumerate(tasks):
                row, x = last.get((task.id, sample)), left + i * step
                if row is None:
                    continue
                kind = "proved" if row["passed"] else "tested" if row.get("tests") in TESTED else "failed"
                out.append(f'<circle cx="{x}" cy="{y}" r="{9 if kind == "failed" else 12}" fill="{COLORS[kind]}"><title>{escape(task.function)}, {escape(label(model))}, sample {sample + 1}: {kind if kind != "tested" else "passes the tests, not proved"}</title></circle>')
            y += line
        y += 20
    names = "".join(f'<text transform="translate({left + i * step + 5} {y + 2}) rotate(-52)" text-anchor="end" fill="#cfc6e6" font-size="14.5">{escape(t.function)}</text>' for i, t in enumerate(tasks))
    key, x = [], 48
    for kind, words in (("failed", "fails a test, or isn't valid code"), ("tested", "passes every test, not proved"), ("proved", "proved")):
        key.append(f'<circle cx="{x + 9}" cy="121" r="9" fill="{COLORS[kind]}"/><text x="{x + 27}" y="127" fill="#cfc6e6" font-size="17">{words}</text>')
        x += 60 + 10.2 * len(words)
    width, height = left + step * len(tasks) + 10, y + 128
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}" {FONT}>'
            f'<rect width="{width}" height="{height}" rx="28" fill="#22183a"/><text x="48" y="78" fill="#ffcb3d" font-size="33" font-weight="700" letter-spacing="-.5">{escape(title)}</text>'
            f'{"".join(key)}{"".join(out)}{names}</svg>\n')


COLORS = {"failed": "#544a7d", "tested": "#2fc7b2", "proved": "#ffcb3d"}


def table(all_runs):
    """All runs as Markdown, the most proofs first."""
    lines = ["| Model | Asked for | Rattle's documents | Pass the tests, first try | Pass the tests, final | Proved |", "|---|---|---|---|---|---|"]
    made = []
    for name, rows in all_runs:
        s, r = report.summarize(rows), rows[0]
        proof = r["track"] == "proof"
        made.append(((-s["final"] if proof else 1, r["track"], -s["tested_final"], name),
                     f"| [`{label(r['model'])}`](results/runs/{name}/summary.md) | {'code and proof' if proof else 'code only'} | {r['docs']} | {s['tested_first']} of {s['n']} | {s['tested_final']} of {s['n']} | {f'''**{s['final']} of {s['n']}**''' if proof else 'not asked'} |"))
    return "\n".join(lines + [line for _, line in sorted(made)])


def build():
    everything = runs()
    proof = [(name, rows) for name, rows in everything if rows[0]["track"] == "proof"]
    (ROOT / "docs/art").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/art/results.svg").write_text(chart(load(), proof), encoding="utf-8", newline="\n")
    path = ROOT / "README.md"
    text = read(path)
    if START in text:
        before, rest = text.split(START, 1)
        path.write_text(f"{before}{START}\n{table(everything)}\n{END}{rest.split(END, 1)[1]}", encoding="utf-8", newline="\n")
