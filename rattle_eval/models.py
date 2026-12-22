"""Ways to ask a model. Each is a function from a list of messages to a reply."""
import json
import shlex
import subprocess
import urllib.request


class NeedsConsent(Exception):
    """Asking this model may cost money, and nobody said that it may."""


def ollama(name, seed=0, temperature=0.0, url="http://127.0.0.1:11434"):
    """A free model that runs on this computer."""
    def ask(messages):
        body = {"model": name, "messages": messages, "stream": False,
                "options": {"seed": seed, "temperature": temperature, "num_ctx": 8192, "num_predict": 1500}}
        request = urllib.request.Request(f"{url}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=900) as reply:
            return json.load(reply)["message"]["content"]
    return ask


def command(line):
    """Any program that reads a prompt from its input and prints a reply, such as a vendor's command line tool."""
    def ask(messages):
        prompt = "\n\n".join(f"[{m['role']}]\n{m['content']}" for m in messages) if len(messages) > 1 else messages[0]["content"]
        return subprocess.run(shlex.split(line), input=prompt, capture_output=True, text=True, encoding="utf-8", check=True, timeout=900).stdout
    return ask


def scripted(task, kinds):
    """Replays stored answers, to test the harness itself."""
    def reply(answer):
        parts = {"body": answer.body, "invariants": answer.invariants, "proofs": answer.proofs}
        return "\n".join(f"<{name}>\n{text}\n</{name}>" for name, text in parts.items() if text)

    replies = [reply(getattr(task, kind)()) for kind in kinds]

    def ask(messages):
        return replies[min(len(messages) // 2, len(replies) - 1)]
    return ask


def open_model(spec, task, seed=0, allow_paid=False):
    kind, _, rest = spec.partition(":")
    if kind == "ollama":
        # The first sample is the model's best guess, and later ones vary.
        return ollama(rest, seed, 0.0 if seed == 0 else 0.7)
    if kind == "command":
        if not allow_paid:
            raise NeedsConsent(f"`{rest}` may cost money. Add --allow-paid if that is fine.")
        return command(rest)
    if kind == "scripted":
        return scripted(task, rest.split(","))
    raise ValueError(f"unknown model {spec}. Use ollama:NAME, command:LINE or scripted:broken,reference")
