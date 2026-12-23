<p align="center"><a href="https://ericfinland.github.io/rattle-llm-eval/"><img src="docs/art/banner.svg" alt="Passes every test. Still not proved. How well do LLMs write verified code?" width="100%"></a></p>

<p align="center">
<b><a href="https://ericfinland.github.io/rattle-llm-eval/">Play the daily five</a></b> &nbsp;·&nbsp;
<a href="https://ericfinland.github.io/rattle-llm-eval/article.html">Read the story</a> &nbsp;·&nbsp;
<a href="#results">Results</a> &nbsp;·&nbsp;
<a href="CONTRIBUTING.md">Add your model</a> &nbsp;·&nbsp;
<a href="docs/METHOD.md">How it works</a> &nbsp;·&nbsp;
<a href="NOTES.md">Lab notebook</a>
</p>

<p align="center"><a href="https://github.com/EricFinland/rattle-llm-eval/actions/workflows/check.yml"><img src="https://github.com/EricFinland/rattle-llm-eval/actions/workflows/check.yml/badge.svg" alt="Checks"></a></p>

Tests try some inputs. A proof covers all of them.

[Rattle](https://github.com/anthropics/rattle) is a Rust-like language, out since December 17, 2026, whose compiler refuses code until its contract is proved. This benchmark gives a model a signature and a contract, and asks for the code and the proof. Then it measures the **verification gap**: answers that pass every test, but aren't proved.

![Each dot is one final answer. 33 of 180 pass every test, and none is proved.](docs/art/results.svg)

These are three free models that run on a laptop and never saw Rattle's documents, so nobody expected proofs. What's worth a look is why the 33 fell short. [Yours can be next](CONTRIBUTING.md).

## A bug that moves

The task is `midpoint`: the number halfway between `a` and `b`, rounded down, with no overflow. llama3 got three tries, and after each one it was told which input failed. This is what it wrote:

| Try | Code | What happened |
|---|---|---|
| 1 | `(a + b) / 2` | Overflows on `(2, 4294967295)` |
| 2 | `b - (b - a) / 2` | No overflow. Rounds up, so `(3, 4)` gives 4 and not 3 |
| 3 | `a - (a - b) / 2` | Panics on `(3, 4)` |

<sub>Shortened. Its code also has a branch for the other order of `a` and `b`.</sub>

Few people would write a test for the second one. A proof can't miss it.

## Can you do better?

<a href="https://ericfinland.github.io/rattle-llm-eval/"><img src="docs/art/game.gif" alt="The game shows a short program and its promise. You choose whether it keeps the promise or breaks it." width="100%"></a>

Five small programs a day, the same ones for everybody. In about half of them, one line was changed so that the program breaks its promise. **[Play today's five](https://ericfinland.github.io/rattle-llm-eval/)**, no account needed.

## Results

<!-- runs: written by `python -m rattle_eval site` -->
| Model | Asked for | Rattle's documents | Pass the tests, first try | Pass the tests, final | Proved |
|---|---|---|---|---|---|
| [`glm-4.7-flash@no-think`](results/runs/glm-4.7-flash-proof/summary.md) | code and proof | none | 8 of 60 | 13 of 60 | **0 of 60** |
| [`qwen2.5vl:7b`](results/runs/qwen2.5vl-7b-proof/summary.md) | code and proof | none | 8 of 60 | 11 of 60 | **0 of 60** |
| [`llama3`](results/runs/llama3-proof/summary.md) | code and proof | none | 7 of 60 | 9 of 60 | **0 of 60** |
| [`glm-4.7-flash@no-think`](results/runs/glm-4.7-flash-code/summary.md) | code only | none | 24 of 60 | 34 of 60 | not asked |
| [`llama3`](results/runs/llama3-code/summary.md) | code only | none | 11 of 60 | 26 of 60 | not asked |
| [`qwen2.5vl:7b`](results/runs/qwen2.5vl-7b-code/summary.md) | code only | none | 11 of 60 | 16 of 60 | not asked |
<!-- end of runs -->

Each run is 20 tasks, three samples of each, and up to three tries for a sample. The two kinds of runs can't be compared directly: with code only, a model is told which input fails, and with proofs it sees only what Rattle says.

What the first runs show:

- **The best coder tripped over its own helpers.** glm-4.7-flash passes the most tests by far with code only. All 13 of its good answers with proofs split the code into helper functions, and in 10 of them Rattle refuses a contract that the model wrote for one.
- **Models mix up Rattle's two languages.** Programs look like Rust, and contracts and proofs don't. [What models get wrong](docs/MISTAKES.md) sorts all 540 failed tries, with examples.
- **Loops are the next wall.** A proof about a loop needs an invariant, which says what is true each time around. No model wrote a working one. Of the 28 good answers that stayed unproved whatever I did, 23 were for tasks with a loop.
- **Five of the 33 were nearly there.** Rattle accepts them once its one-line default replaces the model's proof files. For two, a helper that nobody calls has to go as well. This changes no score.
- **A score of zero can hide a bug in the benchmark.** Mine once compiled its own instructions as if a model had written them. The score was 0 before the fix and 0 after it, so only reading the failures showed it.

Your model isn't here? [Add it](CONTRIBUTING.md). Local models are free to run, and a run on tests alone needs only Python and `rustc`.

## The tasks

| | |
|---|---|
| **Easy** | [`midpoint`](tasks/01_midpoint/src/lib.rt), [`clamp`](tasks/02_clamp/src/lib.rt), [`get_or_default`](tasks/03_get_or_default/src/lib.rt), [`sum`](tasks/04_sum/src/lib.rt) |
| **Medium** | [`max_of`](tasks/05_max_of/src/lib.rt), [`is_sorted`](tasks/06_is_sorted/src/lib.rt), [`checked_sum`](tasks/07_checked_sum/src/lib.rt), [`turnstile`](tasks/08_turnstile/src/lib.rt), [`prefix_sums`](tasks/09_prefix_sums/src/lib.rt) |
| **Hard** | [`reverse_in_place`](tasks/10_reverse_in_place/src/lib.rt), [`gcd`](tasks/11_gcd/src/lib.rt), [`binary_search`](tasks/12_binary_search/src/lib.rt), [`parse_u32`](tasks/13_parse_u32/src/lib.rt), [`insertion_sort`](tasks/14_insertion_sort/src/lib.rt) |
| **Boss** | [`isqrt`](tasks/15_isqrt/src/lib.rt), [`pow_mod`](tasks/16_pow_mod/src/lib.rt), [`majority`](tasks/17_majority/src/lib.rt), [`max_subarray`](tasks/18_max_subarray/src/lib.rt), [`run_length`](tasks/19_run_length/src/lib.rt), [`varint`](tasks/20_varint/src/lib.rt) |

The contracts are short, and some hide a hard proof. `max_subarray` is 12 lines of code, and its proof is about 140.

## Why trust the benchmark?

I attacked it before any model did.

| Question | Check | Result |
|---|---|---|
| Can the tasks be solved? | Rattle proves a reference solution for each | 20 of 20 |
| Does Rattle catch bugs in them? | It refuses a broken version of each, and names a missing fact | 20 of 20 |
| Do the contracts say enough? | 289 one-line changes to the references | 257 caught, 22 ran out of time, 10 harmless |
| Can a model cheat? | [16 tricks](rattle_eval/cheats.py), such as calling `sort` through a pointer | 16 stopped |
| Can you check my results? | Every reply is saved, and `regrade` grades it again without the model | Try it |

The details, and what these checks don't show, are in [How it works](docs/METHOD.md).

## Run it

You need Python and `rustc`. There is nothing to install.

```sh
git clone https://github.com/EricFinland/rattle-llm-eval && cd rattle-llm-eval
python -m rattle_eval check                                                  # test the benchmark itself
python -m rattle_eval regrade llama3-code                                    # check one of my runs
python -m rattle_eval run --model ollama:llama3 --name my-run --samples 3    # try a local model
```

That grades code by tests. For proofs, add `--track proof`. It needs Linux or WSL and [Rattle built from source](docs/METHOD.md#can-the-tasks-be-solved-at-all), which took my laptop about 6 hours.

A run on a paid model never starts by accident: it needs `--allow-paid`. Estimate it first, with prices for a million tokens:

```sh
python -m rattle_eval cost --input 4 --output 20 --cached 0.2
```

The harness compiles and runs what a model writes. Use a virtual machine for models that you don't trust.

## Related work

Rattle is a week old, and several people had the same idea. Pick the one that asks your question:

| Project | What it asks |
|---|---|
| [proofbench](https://github.com/archit15singh/proofbench) | Can a model fill in one missing proof, and repair it after an error? 100 tasks, with results for strong models. |
| [Rattle-LoRA](https://github.com/JMHenri/rattle-lora) | Can a small model learn Rattle? 100 coding problems, scored by tests and by proofs. The closest to this one. |
| [RattleBench](https://github.com/rattle-stack/rattlebench) | Can an agent fill in a body, review a contract, or fix the callers after a library changes? |
| [proofloop](https://github.com/vpetreski/proofloop) | Can a model write a program and its proof directly in AnTT? |
| [rattle-llm-advantage](https://github.com/ngmisl/rattle-llm-advantage) | Do fewer bugs get through in Rattle than in Rust, when a model writes and reviews everything? |

This one is small, and looks at the gap itself: which answers pass every test, why they aren't proved, and whether the benchmark can be fooled.

## License

[MIT](LICENSE). Rattle is a separate project with its own license, and this one isn't affiliated with it.
