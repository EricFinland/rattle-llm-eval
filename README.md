# rattle-llm-eval

How well do LLMs write verified code? This benchmark gives a model a function signature and a contract in [Rattle](https://github.com/anthropics/rattle), and asks for an implementation with proofs that the Rattle compiler accepts.

**Status:** the tasks are drafted, but none has been compiled with Rattle yet. The harness isn't written.

## Tasks

| # | Task | Difficulty | What the proof needs |
|---|---|---|---|
| 1 | [`midpoint`](tasks/01_midpoint/src/lib.rt) | easy | overflow |
| 2 | [`clamp`](tasks/02_clamp/src/lib.rt) | easy | branches, signed integers |
| 3 | [`get_or_default`](tasks/03_get_or_default/src/lib.rt) | easy | bounds, branches |
| 4 | [`sum`](tasks/04_sum/src/lib.rt) | easy | loop invariant, overflow |
| 5 | [`max_of`](tasks/05_max_of/src/lib.rt) | medium | loop invariant, induction |
| 6 | [`is_sorted`](tasks/06_is_sorted/src/lib.rt) | medium | loop invariant, induction, both directions of an iff |
| 7 | [`checked_sum`](tasks/07_checked_sum/src/lib.rt) | medium | loop invariant, overflow, early return |
| 8 | [`turnstile`](tasks/08_turnstile/src/lib.rt) | medium | enums, loop invariant |
| 9 | [`prefix_sums`](tasks/09_prefix_sums/src/lib.rt) | medium | loop invariant, induction, building a Vec |
| 10 | [`reverse_in_place`](tasks/10_reverse_in_place/src/lib.rt) | hard | mutation, index loop, loop invariant |
| 11 | [`gcd`](tasks/11_gcd/src/lib.rt) | hard | termination measure, divisibility |
| 12 | [`binary_search`](tasks/12_binary_search/src/lib.rt) | hard | termination measure, quantified invariant, bounds |
| 13 | [`parse_u32`](tasks/13_parse_u32/src/lib.rt) | hard | parsing, overflow, early return, loop invariant |
| 14 | [`insertion_sort`](tasks/14_insertion_sort/src/lib.rt) | hard | nested loops, mutation, permutation |

All of them are `#[total]`, so the code must end and never panic. The contracts are written against Rattle commit `3237c1496bb7`.

## Layout

| Path | Contents |
|---|---|
| `tasks/NN_name/src/lib.rt` | The signature and contract. The model's text replaces the two markers, `HELPERS` and `BODY`. |
| `tasks/NN_name/specs/Lib.antt` | The definitions that the contract uses |
| `tasks/NN_name/BUILD.bazel` | The build rule |
| `tasks/NN_name/task.json` | Difficulty, banned library methods, and what the contract fails to rule out |
| `reference/NN_name/body.rt` | An implementation that should be provable. Never shown to a model. |
| `reference/NN_name/broken.rt` | A wrong implementation that the verifier has to refuse. Never shown to a model. |

## Rules for a valid pass

1. The model supplies only helpers, the body, and files under `proofs/`. The signature, contract, `specs/` and `BUILD.bazel` are restored before every check, since weakening any of them would fake a pass.
2. `bazel build` exits with 0. The faster `.dev` target gives no verdict.
3. The code uses none of the task's `banned_methods`, as in `xs.sort()` or `u32::max(a, b)`. These library functions already solve it. Calling its own function of the same name is fine.

## Checking the tasks without Rattle

```sh
python tools/check_tasks.py
```

This checks each task's structure. It also compiles the reference bodies as Rust, since they stay within the shared subset, and tests them against a Rust copy of each contract. Every reference has to pass and every broken version has to fail. It needs `rustc`, and it says nothing about whether Rattle accepts the contracts or the proofs.
