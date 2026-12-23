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

## 2026-12-21: harder tasks, the harness, and attacking my own benchmark

Still no Rattle. Everything here comes from tests against the Rust copies of the contracts.

- **Six harder tasks, where a one or two line contract hides a hard proof.** The best example is `majority`. The code is eight lines, but the reason it works (each vote against a candidate cancels one vote for it) appears nowhere in the code or the contract, so a model has to come up with it.
- **Breaking the references showed that the contracts are tight.** Of 289 one-line changes, 257 broke the contract, 22 gave no answer in time, 9 changed no result, and one gave a different result that the contract allows. That one is a `binary_search` that splits at a third instead of a half, and finds another copy of a repeated key.
- **The first version of that study missed things.** `clamp` got 2 changes, neither of which mattered, because flipping `<` to `<=` can't be seen when the two sides are equal. Swapping `<` with `>` and returning the wrong parameter gave 8 changes that matter. A clean result from a weak test says little.
- **My own guard had holes.** `let f = <[u32]>::sort; f(xs)` never writes a call to `sort`, so the guard let it through and it passed every test. An axiom inside of a `prove!` block and one behind a block comment got through too. All three are fixed, and the first two are now in the list of cheats.
- **A function that never ends meets any contract about its result.** That's why every task is `#[total]`. The 22 changes that gave no answer, such as a deleted `i += 1`, are ruled out by nothing else in the contracts.
- **My tester made a false claim, and a model's answer exposed it.** It called anything slower than 1.5 seconds wrong, and said that it never ends. One such answer was an `isqrt` that counts up from zero, which takes 4 billion steps but does get somewhere. A contract says nothing about speed, and a test can't tell slow from stuck. A proof can. The tester now says "too slow, or it never ends" and counts it apart. The mutation study and the pilot were run again after that.
- **Counterexamples should be small.** The tester reports the shortest failing input, since that text goes back to the model. `[4294967293, 4]` teaches more than a random list of eight numbers.

### The pilot

Two free models ran on a laptop: llama3 (8B) and qwen2.5vl (7B, made for images). Each got every task three times with up to three tries, wrote only code, and was graded by tests. They are far weaker than the models this benchmark is for. The point was to test the harness, and it did.

- **My parser failed a model for its formatting.** In the first run, 61 of qwen's 112 compile errors came from a first line that just said `body`, which went to the compiler as code. That run was thrown away and repeated, and its score on the first try went from 4 to 11 of 60. That is a tie with llama3, where it had looked almost three times worse. Read the failures of a surprising result before believing it.
- **The first answer to the first task overflowed.** llama3 wrote `(a + b) / 2` for `midpoint`. Told that `(2, 4294967295)` panics, it came up with `b - (b - a) / 2` in one run. That can't overflow, but it rounds up: for `(3, 4)` it gives 4, and the contract says 3. Few people would write a test for that.
- **Being told isn't being fixed.** llama3 never got `checked_sum` right in three runs of three tries. It kept checking for an overflow after the addition that overflows.
- **The two models tie on the first try, and differ in what they do with feedback.** Both start at 11 of 60. llama3 gets to 26 and qwen2.5vl to 16, which sent back the same code in 56 of its 95 retries.
- **Models mix up the two languages.** Of qwen's 80 answers that didn't compile, 24 used the notation of the contract as code, such as `x ∷ rest => Some(larger x (maximum rest))`. Rattle's contracts and code look different on purpose, but the prompt shows both.
- **The guard was once too strict.** `(0..n).rev()` on a range is refused in `reverse_in_place`, though it doesn't reverse the slice. The prompt does list `rev` as banned, so the refusal counts.

### The contracts meet AnTT

Rattle needs 32 GiB of memory to build, but AnTT, its proof checker, builds alone on a laptop in 25 minutes. It can't verify a program. It can say whether a contract's text makes sense, and whether it holds for given values.

- **AnTT accepted all 20 contracts as they were written.** Nothing in the tasks had to change. All the refusals came from the examples around them, such as a missing import.
- **Then each contract was tried on right and wrong results.** AnTT proved that 97 right results meet every clause, and that 85 wrong ones don't. So on these inputs the AnTT text agrees with the Rust copy that the tests use.
- **A checker that always says yes looks the same as a good one.** So 14 definitions were broken on purpose. The first try missed the `gcd` one that no longer had to divide `a`, and a later one missed `prefix_sums` without its rule about the length. The contracts were fine, but no example would have noticed. Nine wrong results were added by hand, and now all 14 are caught.
- **The automatic tactics did most of the work.** `omega` and `grind` settled every example of 14 tasks alone. The other six are a preview of the hard part for a model: naming the index that breaks a claim, chaining swaps for a permutation, splitting into cases for a claim about every run, opening `replicate` with an `unfolding` line, and citing a library lemma for the greatest common divisor.
- **The harness's tests pass on Linux too,** with the nightly compiler that Rattle pins.

## 2026-12-22: Rattle proves all 20

Rattle builds on a laptop after all. Its documents ask for 32 GiB of memory. WSL had 15.5, and with few jobs at a time the first four of its six stages took about 6 hours. The last two, which only make the compiler faster and check that it can rebuild itself byte for byte, were skipped. So the compiler here has not passed that last check.

- **Every reference solution is proved, and every broken version is refused.** No contract had to change.
- **Eleven of the first 19 drafts passed at once.** An invariant and Rattle's default tactic were enough. The rest took a few rounds of about 7 seconds each, guided by the messages. `max_subarray` came last and took the most work.
- **My difficulty levels are partly wrong.** `isqrt` and `majority` are marked "boss" and need no lemma, only an invariant. `is_sorted` and `prefix_sums` are "medium" and need three lemmas each. Finding an invariant is hard in another way than proving it, so the levels stay until models have tried.
- **What needs lemmas is data, not control flow.** Appending to a list, swapping two elements and splitting a list at an index each needed an induction, which no tactic does by itself. Nonlinear arithmetic needed them only in `pow_mod`.
- **`max_subarray` has the shortest idea and the longest proof.** The code is 12 lines, and its proof is about 140. The invariant has nine parts, since "the best run so far" needs a run that reaches it and a bound on all others, for the runs that end here and for all of them.
- **"Refused" was not enough.** At first, three broken versions were refused only because their code had another shape, so the proofs named steps that weren't there. That says nothing about the bug. They were replaced by smaller bugs, and now each refusal has to name a fact that is missing.
- **The messages are very good feedback.** They print the goal, all that is known there, and often numbers for which it fails. For the broken `max_subarray`, the proof stops at "the best run that ends here is at least 0", and shows a negative one.
- **The failure categories written from the documents were mostly wrong.** 41 wrong answers were sent to the real compiler. A plain type error came out as "other", and many open goals as "type", because the word `borrow` appears in the names of the facts. The categories now come from the real messages, and those are in the tests.
- **Rattle refuses an axiom and a hole by itself,** so for those two the guard is only a second lock.
- **Raw build output names folders on the machine.** It would have gone into every prompt and every saved run. Now only the compiler's own words do.
- **A dry run of the proof track found two bugs before any model could.** A scripted model that replays the references could never pass, since it left out their proofs. And where `rustc` had no default toolchain, every answer counted as code that doesn't compile. Proved programs that failed all of their tests gave it away. Now a run stops unless the references pass their own tests first.

### The first models write proofs

llama3 (8B) and qwen2.5vl (7B) ran on the proof track, each with every task three times, up to three tries, and none of Rattle's documents.

- **Nothing was proved: 0 of 60 for both.** 10 and 11 of their final answers pass every test. So for these two, on this language, the verification gap is everything they got right.
- **The first round was thrown away, because the benchmark compiled its own words.** The answer form says "helper functions, with contracts of their own" where the helpers go. qwen copied that line in 127 of 180 tries, and it went to the compiler as code. A score of 0 looked just as expected, so only reading the failures showed it. Copied filler now counts as an empty part. The score is still 0, but qwen's answers that pass the tests went from 3 to 11 of 60. The code-only pilot was checked again, and none of its answers read differently.
- **Prose is not an empty file.** Many proof files held a sentence such as "This file is empty, as there are no proofs to write." Rattle tries to parse that, and refuses. The models say the right thing in the wrong place.
- **Five answers were a few lines away from a proof.** With Rattle's one default line in place of the model's proof files, it accepts 3 of the 21 final answers that pass the tests, and 2 more once unused helpers are removed.
- **Extra helpers sank good code.** Those two had a helper function that the code never calls, with a contract that Rattle refuses. llama3 wrote a correct `clamp`, and next to it an unused `within_range`. In three tries it fixed the grammar of that function's contract, which then promised that every number is in range. The compiler was right to refuse that. llama3 never deleted the function.
- **Nobody wrote a loop invariant.** Only 7 of 360 tries have an invariant file of about the right shape. All seven are the template that the compiler prints, with its blanks still in it or with the names of the invariants where their text should be. 15 of the 16 answers that stay unproved are for tasks whose code loops.
- **Asking for more got less.** On the first try, before any feedback, the code passes the tests in 7 and 8 of 60 runs, against 11 and 11 when only code was asked for. That is a hint, not a result, with so few runs.
- **qwen repeats itself here too.** 73 of its 120 retries are the same reply as before, word for word. For llama3 it is 1 of 120.
- **My reference proofs fit no other code.** They were tried on the models' answers first, and failed on every one that the default line hadn't settled. They name the reference's variables, so a loop over `sum` in place of `total` is enough. That swap said nothing about the models, and was dropped.

### Getting ready for other people

- **A local model can lose the start of a long prompt without a word.** Ollama cuts a conversation that doesn't fit, by default. I found this while testing `--docs`. No saved run was affected: the longest conversation was about 6,500 tokens, and the limit was 8,192. Now a prompt that doesn't fit is an error.
- **Rattle's documents don't fit small local models on my laptop.** All five are about 75,000 characters. llama3 can read 8,192 tokens at most, qwen2.5vl ran out of graphics memory with a longer limit, and a 30B model took about 4 minutes for each try. The runs with documents need a better machine or a paid model.
- **Reasoning decides the bill, and nobody knows it in advance.** `cost` gives a range for a run on a paid model, and its two ends are about 17 times apart. Almost all of that is how much the model writes. One easy and one hard task would settle most of it.
- **Saved runs can be checked without the model.** `regrade` grades every reply again. On all four runs, 665 tries, no verdict changed, and the 360 proof tries went through Rattle again.
- **My cheat detector refused honest answers.** It forbids `.sum`, since the library's `sum` solves the task. But a contract may say `specs.sum`, which is my own definition. Such an answer was never tested, and the model was told that it had cheated. It hit 12 tries of 6 samples, all in runs that ask for proofs. The check `regrade` couldn't see it, because it uses the same detector. I found it by reading the failures of a new model. Those samples, and one more whose feedback was half wrong, were run again from the start.
- **After that fix, llama3 has one good answer fewer.** The rerun gives 9 of 60 where the first run gave 10. The numbers further up are from before.

### A bigger model

glm-4.7-flash (30B) ran on both tracks. I turned its reasoning mode off to keep the runs short, so this isn't the model at its best.

- **Better code, same zero.** With code only it passes 34 of 60, the best so far. With proofs it passes 13, and Rattle proves none.
- **On the first try, asking for proofs cost it two thirds of its good answers.** 24 of 60 with code only, 8 of 60 with proofs. For the small models it was 11 to 7 and 11 to 8.
- **Its own helpers sank it.** All 13 good answers have helper functions. In 10 of them, Rattle refuses a contract that the model wrote for one, such as `requires { true }` or `ensures { res == a && res == b }`. So swapping in the default proof rescues none.
- **It put AnTT where Rattle code goes.** In a third of its tries, the helper code defines things in AnTT, so Rattle stops at the first line, with `expected another token`. In 21 of those 60 tries the definitions are copied from the task. The others it made up. In all 20 samples where it did this, it did it on all three tries.
- **It asked to be trusted.** In 2 samples it marked its own helpers `#[trusted]`, a way to skip a proof in some other verifiers. The guard refused it.
- **It gets stuck.** 57 of its 120 retries are the same reply as before, word for word.

## Open

- Give the models Rattle's documents. `--docs` has three choices, and all runs so far used `none`.
- Run strong models on both tracks. That is where the verification gap gets interesting.
