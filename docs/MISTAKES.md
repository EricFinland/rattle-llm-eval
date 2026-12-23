# What models get wrong in Rattle

These models had never seen Rattle, and I didn't give them its documents. They got a contract, a short note on how to read it, and three tries. After each try they saw Rattle's own error message.

You'd expect them to fail at the proofs. Most never got that far. Rattle stopped at something simpler, and often it was the same thing: **a Rattle project is written in two languages, and the models mixed them up.** Programs look like Rust. Contracts and proofs are in AnTT, a proof assistant.

<!-- mistakes: written by `python -m rattle_eval site` -->
| What went wrong first | All | `glm-4.7-flash` | `llama3` | `qwen2.5vl:7b` |
|---|---|---|---|---|
| Wrote AnTT notation in the program itself | 95 | 20 | 39 | 36 |
| Wrote something other than AnTT in a proof file | 70 | 16 | 34 | 20 |
| Wrote a contract or an invariant for a helper that Rattle can't read | 69 | 52 | 17 | 0 |
| Readable code, but goals without a proof | 67 | 0 | 14 | 53 |
| Pasted the task's AnTT definitions into the Rattle file | 65 | 60 | 2 | 3 |
| An ordinary type error, such as `&u32` for `u64` | 64 | 5 | 23 | 36 |
| Assigned to `result`, or changed a variable without `mut` | 22 | 1 | 7 | 14 |
| Used a name that isn't there, often one from the contract | 17 | 0 | 8 | 9 |
| Used something that this benchmark forbids | 17 | 6 | 8 | 3 |
| Something else | 54 | 20 | 28 | 6 |
| **Tries** | **540** | **180** | **180** | **180** |
<!-- end of mistakes -->

The largest model, glm-4.7-flash, has a mistake of its own. It likes to split code into helper functions, and in Rattle every helper gets a contract. **All 13 of its final answers that pass the tests have helpers, and in 10 of them Rattle refuses a contract that the model wrote for one.** The code was fine. The promises it made about its own code weren't.

Each try is counted once, by the first error that Rattle gave. The rules are in [`mistakes.py`](../rattle_eval/mistakes.py). They are simple patterns, so read the counts as approximate.

## The common ones

| The model wrote | Rattle said | What's wrong |
|---|---|---|
| `abbrev pub length : List ℕ → ℕ` in `lib.rt` | expected another token | That's AnTT. It belongs in `specs/Lib.antt`, where this one already was. |
| `while leb 48 rest[0] && leb rest[0] 57 {` | expected `{` | `leb` is from the contract. A program compares with `<=`. |
| `let mut max_sum = pos 0;` | expected `;` | `pos` is AnTT too. A program just writes `0`. |
| `// No proofs needed for this function` in `proofs/Lib.antt` | this is neither a signature `f : A` nor a definition `f … = e` | AnTT comments start with `--`. |
| `lemma midpoint_proof : ∀ a, ∀ b, …` in `proofs/Lib.antt` | this is neither a signature `f : A` nor a definition `f … = e` | That looks like Lean, not AnTT. |
| `ensures { result * y + (result % y) = x }` for a helper | expected the end of the term, found `=` | A contract says equal with `≡`. |
| `requires { low <= high }` | `<=` is not in scope; a comparison comes from a library: write `a ≤ b` or `a < b` | The opposite mistake: Rust inside a contract. |
| `result = a + b;` | nothing named `result` is in scope | `result` exists only in the contract. |
| `acc += x as u64;` in `for x in xs` | expected `u64`, found `&u32` | An ordinary Rust slip. It needs `*x`. |

## If you make tools for Rattle

- **Name the language.** For the most common mistakes, the error says which token was missing, but not that the line belongs to the other language. "This is AnTT, and this file is Rattle" would cover several rows of the table.
- **The best messages already do it.** The one for `<=` in a contract says what to write in its place.
- **Watch for a model that's stuck.** In 251 of 360 retries, the next try failed in the same way, and 131 were the same reply word for word. Sending the error back once more won't help there. Checking for a repeated answer is cheap.

## What this doesn't show

- Only small models that run on a laptop. Strong models, or any model with Rattle's documents, will fail in other ways.
- 20 tasks and three samples of each. Tries of one sample aren't independent, since a model often makes the same mistake again.
- A model's first error can hide others.

Every reply and every error is in [`results/runs`](../results/runs), one JSON object per line.
