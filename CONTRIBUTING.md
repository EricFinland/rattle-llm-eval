# Contributing

Three things help most: a run of another model, a new way to cheat, and a contract that says less than it should.

## Add your model

1. Run it. A local model through [Ollama](https://ollama.com) is the easiest:

   ```sh
   python -m rattle_eval run --model ollama:NAME --name NAME-code --samples 3
   ```

   Any other model works through a program that reads a prompt from its input and prints the reply. It may cost money, so it needs a flag. `python -m rattle_eval cost --help` helps you estimate the bill first.

   ```sh
   python -m rattle_eval run --model "command:my-program --some-flag" --name NAME-code --samples 3 --allow-paid
   ```

   The Claude API is built in (`pip install anthropic`). It needs a spending limit and the prices for a million tokens, and it stops before any request that could pass the limit:

   ```sh
   python -m rattle_eval run --model claude:MODEL:EFFORT --name NAME-code --samples 3 --allow-paid --max-dollars 3 --input 4 --output 20 --cached 0.2
   ```

2. For proofs, add `--track proof` and name the run `NAME-proof`. This needs [Rattle built from source](docs/METHOD.md#can-the-tasks-be-solved-at-all).
3. Check it, and update the page, the chart and the table:

   ```sh
   python -m rattle_eval regrade NAME-code
   python -m rattle_eval site
   ```

4. Open a pull request with the folder in `results/runs/` and the updated files. Say which version of the model you ran, and with which settings.

Every saved reply is graded again by tests on the pull request. I run Rattle on proof runs by hand before I merge them. Please don't edit replies or drop bad samples: a run with a low score is as welcome as one with a high score.

## Break the benchmark

If you get a pass without solving the task, that's the best kind of bug. Add it to [`rattle_eval/cheats.py`](rattle_eval/cheats.py), or open an issue with the answer that got through.

If a contract allows a wrong result, open an issue with the task, an input and the result.

## Before you send code

```sh
python -m unittest
```

The harness has no dependencies, and I'd like to keep it that way.
