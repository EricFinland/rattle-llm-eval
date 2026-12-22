"""Estimates what a run on a paid model would cost, before anybody spends anything. It asks no model."""
from . import prompts, tasks

# Characters of Rattle's documents at the pinned commit, so that an estimate needs no clone of Rattle.
DOCS = {"none": 0, "skills": 31187, "full": 74550}
# Contracts are full of symbols, so they take more tokens than prose. Measured: 2.5 to 3.2 characters for each token.
CHARACTERS = 2.5
# Tokens that a model writes for one try, its reasoning included, and tries for each sample. Nobody knows these before a run, so they are a range.
GUESSES = {"low": (3_000, 1.3), "middle": (10_000, 2), "high": (25_000, 3)}


def estimate(chosen, price_in, price_out, price_cached=None, track="proof", docs="full", samples=3, tries=3):
    """Dollars for each guess. Prices are for a million tokens. Without a price for cached text, the documents cost the full price every time."""
    price_cached = price_in if price_cached is None else price_cached
    task = sum(len(prompts.first(t, track)) for t in chosen) / len(chosen) / CHARACTERS
    costs = {}
    for name, (written, used) in GUESSES.items():
        used = min(used, tries)
        asked = len(chosen) * samples * used
        # Each try sends the task again, and on average half of the earlier tries, with about 1,000 tokens of answer and 1,500 of feedback each.
        fresh = task + 2_500 * (used - 1) / 2
        costs[name] = {"requests": round(asked), "dollars": asked * (fresh * price_in + DOCS[docs] / CHARACTERS * price_cached + written * price_out) / 1e6}
    return costs


def show(names=(), **options):
    chosen = tasks.load(names)
    costs = estimate(chosen, **options)
    lines = [f"{len(chosen)} tasks, {options['samples']} samples, track {options['track']}, documents {options['docs']}"]
    lines += [f"{name:7} ${c['dollars']:8.2f}   {c['requests']:4} requests, {GUESSES[name][0]:,} tokens written for each" for name, c in costs.items()]
    return "\n".join(lines + ["How much a model writes is a guess. Run one easy and one hard task first, and scale from the bill."])
