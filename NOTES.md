# Notes

Surprises and failure examples, for the writeup. Newest last.

## 2026-12-20: reading Rattle and drafting the tasks

**Nothing here has been compiled with Rattle yet.** The bootstrap needs x86-64 Linux with 32 GiB of memory and takes 4 to 6 hours. The contracts were written from the docs and from specs in the Rattle repo.

- **The language is probably in no model's training data.** It was released on 2026-12-17. So the benchmark mostly measures how well a model learns a proof language from its documentation. Every model should get the same documents, and the writeup has to say which.
- **Rattle's own skill gives away some answers.** Its worked example proves a linear search (`find`) and a filter (`below`). Both were left out of the tasks.
- **A linear scan meets the binary search contract.** Contracts say nothing about running time, so a model can paste the published `find` and pass. The harness needs a separate check on running time for task 12.
- **"It verified" isn't enough for a pass.** A model that can edit the crate can weaken the contract, add a `requires` that no caller can meet, or set `proved = False`. So the signature, contract, specs and build file are locked.
- **A pattern can match too much without any error.** In `Some LIMIT`, `LIMIT` is a new variable, so the clause accepts any `Some`. The threat model lists this as a known way to write a misleading contract. It is one reason why each task has a broken version that must be refused.
- **The library already has verified solutions** for sorting, binary search and `is_sorted`, so each task lists methods that a model may not use.
- **The `turnstile` task needed a third state.** With only locked and unlocked, the last event alone decides the result, and the loop needs almost no invariant. An alarm that stays on makes the history matter.
- **Tests as Rust:** the 14 reference bodies pass a hand-written Rust copy of their contracts on 20,000 inputs each, and the 14 broken ones fail. This supports the reference code, but it doesn't check the AnTT text of the contracts.

## Open

- Compile every task's contract with Rattle.
- Prove every reference body, and confirm that Rattle refuses every broken one.
- Decide which documents a model gets.
