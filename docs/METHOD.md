# How it works

The full method behind [rattle-llm-eval](../README.md): the tasks, the rules, how the benchmark itself was tested, and the first runs in detail. Surprises and failures are in the [lab notebook](../NOTES.md).

## Tasks

| # | Task | Difficulty | What the proof needs |
|---|---|---|---|
| 1 | [`midpoint`](../tasks/01_midpoint/src/lib.rt) | easy | overflow |
| 2 | [`clamp`](../tasks/02_clamp/src/lib.rt) | easy | branches, signed integers |
| 3 | [`get_or_default`](../tasks/03_get_or_default/src/lib.rt) | easy | bounds, branches |
| 4 | [`sum`](../tasks/04_sum/src/lib.rt) | easy | loop invariant, overflow |
| 5 | [`max_of`](../tasks/05_max_of/src/lib.rt) | medium | loop invariant, induction |
| 6 | [`is_sorted`](../tasks/06_is_sorted/src/lib.rt) | medium | loop invariant, induction, both directions of an iff |
| 7 | [`checked_sum`](../tasks/07_checked_sum/src/lib.rt) | medium | loop invariant, overflow, early return |
| 8 | [`turnstile`](../tasks/08_turnstile/src/lib.rt) | medium | enums, loop invariant |
| 9 | [`prefix_sums`](../tasks/09_prefix_sums/src/lib.rt) | medium | loop invariant, induction, building a Vec |
| 10 | [`reverse_in_place`](../tasks/10_reverse_in_place/src/lib.rt) | hard | mutation, index loop, loop invariant |
| 11 | [`gcd`](../tasks/11_gcd/src/lib.rt) | hard | termination measure, divisibility |
| 12 | [`binary_search`](../tasks/12_binary_search/src/lib.rt) | hard | termination measure, quantified invariant, bounds |
| 13 | [`parse_u32`](../tasks/13_parse_u32/src/lib.rt) | hard | parsing, overflow, early return, loop invariant |
| 14 | [`insertion_sort`](../tasks/14_insertion_sort/src/lib.rt) | hard | nested loops, mutation, permutation |
| 15 | [`isqrt`](../tasks/15_isqrt/src/lib.rt) | boss | nonlinear arithmetic, termination measure, overflow |
| 16 | [`pow_mod`](../tasks/16_pow_mod/src/lib.rt) | boss | nonlinear arithmetic, modular arithmetic, termination measure |
| 17 | [`majority`](../tasks/17_majority/src/lib.rt) | boss | clever invariant, counting, quantified result |
| 18 | [`max_subarray`](../tasks/18_max_subarray/src/lib.rt) | boss | clever invariant, signed integers, existential result |
| 19 | [`run_length`](../tasks/19_run_length/src/lib.rt) | boss | round trip, induction, building a Vec |
| 20 | [`varint`](../tasks/20_varint/src/lib.rt) | boss | round trip, termination measure, bytes |

All of them are `#[total]`, so the code must end and never panic. The contracts are written against Rattle commit `3237c1496bb7`.

## Layout

| Path | Contents |
|---|---|
| `tasks/NN_name/src/lib.rt` | The signature and contract. The model's text replaces the two markers, `HELPERS` and `BODY`. |
| `tasks/NN_name/specs/Lib.antt` | The definitions that the contract uses |
| `tasks/NN_name/BUILD.bazel` | The build rule |
| `tasks/NN_name/task.json` | Difficulty, banned library methods, and what the contract fails to rule out |
| `reference/NN_name/body.rt` | A solution that Rattle has proved. Never shown to a model. |
| `reference/NN_name/proofs/` | Its loop invariants and lemmas |
| `reference/NN_name/broken.rt` | A wrong implementation that the verifier has to refuse. Never shown to a model. |
| `reference/NN_name/oracle.rs` | The contract again, written by hand in Rust, with an input generator |
| `rattle_eval/` | The harness. It needs only Python (tested with 3.14) and `rustc`. |
| `results/` | Rattle's verdicts on the references, the mutation study, and one folder for each run |

## Rules for a valid pass

1. The model supplies only helpers, the body, and files under `proofs/`. The signature, contract, `specs/` and `BUILD.bazel` are restored before every check, since weakening any of them would fake a pass.
2. `bazel build` exits with 0. The faster `.dev` target gives no verdict.
3. The code uses none of the task's `banned_methods`, as in `xs.sort()` or `u32::max(a, b)`. These library functions already solve it. Calling its own function of the same name is fine.

The guard in [`guard.py`](../rattle_eval/guard.py) refuses known ways to get around these rules. [`cheats.py`](../rattle_eval/cheats.py) holds 16 of them, and the tests check that each one is stopped. It is a list of tricks, not a sandbox: the harness compiles and runs what a model writes, so use a virtual machine for models that you don't trust.

## Usage

```sh
python -m rattle_eval check                       # check tasks, references and cheats
python -m rattle_eval mutate                      # break every reference in small ways
python -m rattle_eval contracts                   # check the contracts' text with AnTT (see below)
python -m rattle_eval prove                       # prove the references, refuse the broken ones (see below)
python -m rattle_eval run --model ollama:llama3 --name my-run --samples 3
python -m rattle_eval rescue my-run               # retry a proof run's answers with other proofs (see below)
python -m rattle_eval regrade my-run              # grade its saved replies again, without the model
python -m rattle_eval cost --input 4 --output 20  # estimate a paid run, from dollars for a million tokens
python -m rattle_eval report my-run               # rewrite results.csv and summary.md
python -m rattle_eval site                        # rebuild the page, the chart and the README's table
python -m unittest                                # test the harness
```

A run can be stopped and started again with the same command. It has two tracks:

- `--track code` (the default): the model writes only the code, and tests grade it. After a failure it sees the compiler's error or the smallest counterexample found.
- `--track proof`: the model also writes the proofs, and Rattle grades it. It needs Linux, Bazel, and `RATTLE_DIR` set to a bootstrapped clone. Tests run too, but the model never sees their result, so the difference between the two is the verification gap.

Models are `ollama:NAME` for a free local model, or `command:LINE` for any program that reads a prompt and prints a reply. A command may cost money, so it is refused without `--allow-paid`. `--docs skills` or `--docs full` puts Rattle's own documents in the prompt, about 31,000 or 75,000 characters of them. A prompt that doesn't fit a local model is refused, and never cut.

## Can the tasks be solved at all?

Yes. Each has a reference solution with a proof, and `bazel build` accepts it:

| Reference solutions that Rattle proves | 20 of 20 |
|---|---|
| Broken versions that it refuses, with the same proofs | 20 of 20 |
| Tasks that need no lemma, only the right loop invariant or nothing | 10 of 20 |

A refusal could also mean that the proofs just don't fit the broken code. So [`results/proofs.json`](../results/proofs.json) names the fact that Rattle couldn't prove about each one, and a test fails if there is none. A refusal alone doesn't show that the code is wrong. The counterexample that the tests find for each broken version does.

To repeat it you need Linux or WSL with 16 GiB of memory, and Rattle built from source. Its documents ask for 32 GiB, but with few jobs at a time its bootstrap took about 6 hours on a laptop with 15.5 GiB for WSL. After that, the first proof takes 7 to 10 minutes, since it also checks the standard library. Each later one takes about 7 seconds.

```sh
RATTLE_DIR=~/rattle python3 -m rattle_eval prove
```

## Are the contracts any good?

A proof is only as strong as the contract it proves. `mutate` changes one line of a reference at a time (a comparison, a number, a deleted statement) and tests each result against the contract's Rust copy, on 20,000 inputs:

| Mutants | 289 |
|---|---|
| Caught: a wrong result or a panic | 257 |
| No answer within 1.5 seconds, which only `#[total]` can rule out | 22 |
| No change in any result | 9 |
| Another result that the contract allows | 1 |

The one in the last row is a `binary_search` that finds a different copy of a repeated key, which is fine.

This tests the Rust copies. `contracts` compares them with the AnTT text, on 2 to 8 inputs for each task. AnTT has to prove that the contract holds for the right result, and that it fails for a wrong one:

| Tasks whose text AnTT accepts | 20 of 20 |
|---|---|
| Right results proved to meet every clause | 97 of 97 |
| Wrong results proved to break the contract | 85 of 85 |

These are examples, not a proof that the two always agree. To run it, build AnTT on Linux or WSL, which takes about 25 minutes on a laptop:

```sh
git clone https://github.com/anthropics/rattle ~/rattle
git -C ~/rattle checkout $(cat RATTLE_COMMIT)
(cd ~/rattle/antt && cargo build --release -p antt)
RATTLE_DIR=~/rattle python3 -m rattle_eval contracts
```

## Pilot

Three free models, on a laptop. Each got every task three times on each track, with up to three tries each time and none of Rattle's documents. They are far weaker than the models this benchmark is for, and Rattle was released after they were trained. glm-4.7-flash ran with its reasoning mode off, to keep the runs short, so it isn't at its best here.

| Final answers, of 60 | llama3 8B | qwen2.5vl 7B | glm-4.7-flash 30B |
|---|---|---|---|
| Asked for code only: pass the tests | [26](../results/runs/llama3-code/summary.md) | [16](../results/runs/qwen2.5vl-7b-code/summary.md) | [34](../results/runs/glm-4.7-flash-code/summary.md) |
| Asked for code and proof: pass the tests | [9](../results/runs/llama3-proof/summary.md) | [11](../results/runs/qwen2.5vl-7b-proof/summary.md) | [13](../results/runs/glm-4.7-flash-proof/summary.md) |
| Asked for code and proof: **proved by Rattle** | **0** | **0** | **0** |

On the first try with code only, llama3 and qwen2.5vl got 11 of 60 and glm-4.7-flash got 24. Asked for a proof as well, they got 7, 8 and 8. The final numbers of the two tracks can't be compared directly: with code only, a model is told which input fails, and with proofs it sees only what Rattle says.

**Was the code unprovable, or did the proof files get in the way?** `rescue` keeps a model's code and puts Rattle's one-line default in place of its proof files. This changes no score.

| The 33 final answers that pass the tests | Answers |
|---|---|
| Proved with the default line | 3 |
| Proved with it, once helper functions that the code never calls are removed | 2 |
| Still not proved | 28 |

All five are `clamp` or `get_or_default`, the tasks with neither a loop nor arithmetic. None is from glm-4.7-flash: in 10 of its 13, Rattle refuses the contract of a helper function, which `rescue` leaves alone unless nothing calls it. Of the other 28, 23 are for tasks whose code loops, which need an invariant that no default can supply. No model wrote one.

[What models get wrong](MISTAKES.md) sorts every failed try.

With 60 runs over only 20 tasks, small differences mean little.
